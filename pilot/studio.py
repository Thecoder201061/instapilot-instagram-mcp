"""Automatic shot selection and operator-controlled batch production."""
from datetime import datetime, timedelta
from pathlib import Path
import json
import re
import shutil
import tempfile
import hashlib
import numpy as np
from pydantic import BaseModel,Field,ConfigDict
from . import media, strategy
from .core import Post,digest


def highlights(root,name,seconds=3.0):
    """Score overlapping windows by detail, midtones and bounded motion."""
    p = media.asset(root,name,media.VIDEO)
    info = media.probe(p)
    stream = next((s for s in info['streams'] if s['codec_type']=='video'),None)
    if not stream:
        raise ValueError('No video stream')
    length = min(180,float(stream.get('duration',info['seconds'])))
    if length<seconds:
        raise ValueError(f'{name} must be at least {seconds} seconds')
    raw = media.execute(media.ff()+media.inp(p)+['-t',str(length),'-vf',
        'fps=4,scale=72:128:force_original_aspect_ratio=increase,crop=72:128,format=gray',
        '-f','rawvideo','-'])
    frames = np.frombuffer(raw,dtype='uint8').reshape(-1,128,72).astype('float32')/255
    if not len(frames):
        raise ValueError('No decodable frames')
    detail = np.mean(abs(np.diff(frames,axis=2)),axis=(1,2))
    exposure = np.mean((frames>.07)&(frames<.93),axis=(1,2))
    motion = np.mean(abs(np.diff(frames,axis=0,prepend=frames[:1])),axis=(1,2))
    scores = np.clip(detail*7,0,.45)+.35*exposure+np.minimum(motion*2,.2)-.35*(motion>.32)
    width = min(len(frames),max(1,round(seconds*4)))
    windows = np.convolve(scores,np.ones(width)/width,'valid')
    choices = []
    for i in np.argsort(-windows):
        start = round(min(float(i)/4,length-seconds),3)
        if all(abs(c['start']-start)>=seconds for c in choices):
            choices.append({'start':start,'seconds':seconds,'score':round(float(windows[i]),4)})
            if len(choices)==3:
                break
    return choices


class Brief(BaseModel):
    model_config = ConfigDict(extra='forbid')
    clips: list[str] = Field(min_length=1,max_length=10)
    seconds_each: float = Field(default=3,ge=3,le=9)
    hook: str = Field(min_length=1,max_length=75)
    caption: str = Field(min_length=1,max_length=2200)
    soundtrack: str | None = None
    mute_camera: bool = False
    grade: str = 'clean'
    when: str = 'next_slot'


def produce(m,brief,source=None):
    source = source or m.assets
    cuts = [media.Clip(name=name,start=highlights(source,name,brief.seconds_each)[0]['start'],
                       seconds=brief.seconds_each) for name in brief.clips]
    edit = media.Edit(clips=cuts,grade=brief.grade,soundtrack=brief.soundtrack,
                      snap_cuts=bool(brief.soundtrack),source_volume=0 if brief.mute_camera else 1,
                      captions=[media.Cue(start=.12,end=2.65,text=brief.hook)])
    result = media.render(source,edit)
    if source!=m.assets:
        shutil.move(source/result['asset'],m.assets/result['asset'])
    result['shots']=[c.model_dump() for c in cuts]
    return result


def next_slot(m):
    now = datetime.now(m.zone)
    hour = strategy.report(m)['test_hour']
    hour = 18 if hour is None else hour
    busy = {datetime.fromtimestamp(r['due'],m.zone).date() for r in
            m.rows("SELECT due FROM jobs WHERE state NOT IN ('cancelled','missed') AND due>?",now.timestamp()-86400)}
    for offset in range(366):
        slot = (now+timedelta(days=offset)).replace(hour=hour,minute=0,second=0,microsecond=0)
        if slot > now+timedelta(minutes=15) and slot.date() not in busy:
            return slot.isoformat()
    raise ValueError('No free day in the next year')


def ingest(m,path):
    """Only the operator can install a signed-off recipe. MCP tools cannot write to releases."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size>100_000:
        raise ValueError('Invalid release')
    data = json.loads(path.read_text(encoding='utf8'))
    if data.get('account')!=m.account or data.get('rights_cleared') is not True:
        raise ValueError('Account or publishing authorization missing')
    brief = Brief.model_validate(data['brief'])
    key = 'release:'+hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    if not m.q("INSERT OR IGNORE INTO settings VALUES(?,'processing')",(key,)).rowcount:
        return None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in brief.clips+([brief.soundtrack] if brief.soundtrack else []):
                src = media.asset(m.assets,name,media.VIDEO|media.AUDIO)
                dst = folder/name
                shutil.copyfile(src,dst)
                if digest(dst)!=data['sha256'][name]:
                    raise ValueError('Release source changed')
            result = produce(m,brief,folder)
        when = next_slot(m) if brief.when=='next_slot' else brief.when
        job = m.schedule([Post(kind='reel',caption=brief.caption,files=[result['asset']],when=when)])[0]
        if m.live:
            m.approve(job['id'])
        m.q('UPDATE settings SET v=? WHERE k=?',(str(job['id']),key))
        m.log('release queued',job['id'])
        return job['id']
    except Exception:
        m.q("UPDATE settings SET v='failed' WHERE k=?",(key,))
        m.log('release failed',path.name)
        raise


def release(m,path):
    """CLI only. Freeze exact sources, recipe and destination for one future post."""
    brief = Brief.model_validate_json(path.read_text(encoding='utf8'))
    if m.live:
        if not (m.home/'brand.json').exists():
            raise ValueError('Configure brand.json first')
        m.api.verify()
    names = brief.clips+([brief.soundtrack] if brief.soundtrack else [])
    data = dict(account=m.account,rights_cleared=True,brief=brief.model_dump(),
                sha256={n:digest(media.asset(m.assets,n,media.VIDEO|media.AUDIO)) for n in names})
    folder = m.home/'data'/('releases-'+m.account)
    folder.mkdir(exist_ok=True,mode=0o700)
    raw = json.dumps(data,sort_keys=True)
    dest = folder/(hashlib.sha256(raw.encode()).hexdigest()+'.json')
    with tempfile.NamedTemporaryFile(mode='w',dir=folder,delete=False,encoding='utf8') as f:
        f.write(raw)
    Path(f.name).replace(dest)
    return dest


def process_releases(m):
    folder = m.home/'data'/('releases-'+m.account)
    if m.paused() or not folder.exists():
        return []
    result = []
    for path in sorted(folder.glob('*.json'),key=lambda p:p.stat().st_mtime):
        if m.paused():
            break
        try:
            jid = ingest(m,path)
            if jid:
                result.append(jid)
            path.replace(path.with_suffix('.processed'))
        except Exception as exc:
            m.log('release requires review',type(exc).__name__)
            if path.exists():
                path.replace(path.with_suffix('.failed'))
    return result


def parse_srt(text):
    def seconds(ts):
        hour,minute,sec,ms = map(int,re.split('[:,.]',ts))
        return hour*3600+minute*60+sec+ms/1000
    cues = []
    for chunk in re.split(r'\n\s*\n',text.replace('\r','').strip()):
        lines = chunk.splitlines()
        if lines and lines[0].strip().isdigit():
            lines.pop(0)
        if len(lines)<2:
            raise ValueError('Expected SRT timestamps and text')
        start,end = lines[0].split('-->')
        cues.append(media.Cue(start=seconds(start.strip()),end=seconds(end.strip()),text=' '.join(lines[1:])))
    if len(cues)>50:
        raise ValueError('Use 50 cues or fewer')
    return cues
