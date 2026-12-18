"""Local editor. Only flat, allowlisted media names enter FFmpeg."""
import json
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

VIDEO = {'.mp4', '.mov', '.mkv', '.webm'}
AUDIO = {'.wav', '.mp3', '.m4a', '.aac', '.flac'}
PHOTO = {'.jpg', '.jpeg', '.png', '.webp'}


class Clip(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str
    start: float = Field(default=0, ge=0, le=7200)
    seconds: float = Field(default=4, ge=.5, le=90)


class Cue(BaseModel):
    model_config = ConfigDict(extra='forbid')
    start: float = Field(ge=0, le=90)
    end: float = Field(gt=0, le=90)
    text: str = Field(min_length=1, max_length=110)


class Edit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    clips: list[Clip] = Field(min_length=1, max_length=20)
    captions: list[Cue] = Field(default_factory=list, max_length=50)
    grade: Literal['clean','vivid','mono','warm'] = 'clean'
    soundtrack: str | None = None
    audio_start: float = Field(default=0, ge=0, le=7200)
    source_volume: float = Field(default=1, ge=0, le=1)
    music_volume: float = Field(default=.35, ge=0, le=1)
    snap_cuts: bool = False
    fade: bool = True


def asset(root, name, allowed=VIDEO | PHOTO | AUDIO):
    p = root / name
    if (not re.fullmatch(r'[\w][\w .-]{0,149}', name) or p.suffix.lower() not in allowed
            or p.is_symlink() or not p.is_file() or p.stat().st_size > 1_000_000_000):
        raise ValueError('Use an existing flat media filename under assets (max 1 GB)')
    return p


def execute(args, cwd=None, timeout=180):
    r = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout)
    if r.returncode:
        raise ValueError('Media operation failed. Check codecs, duration and FFmpeg installation. ' +
                         r.stderr.decode(errors='replace')[-350:])
    return r.stdout


def probe(p):
    data = json.loads(execute(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
                               '-show_entries','format=duration:stream=codec_type,codec_name,width,height,duration',
                               '-of','json',str(p)],timeout=20))
    return {'seconds':float(data['format'].get('duration',0)), 'streams':data['streams']}


def ff():
    return ['ffmpeg','-nostdin','-loglevel','error','-filter_complex_threads','2']


def inp(p, start=0):
    return ['-protocol_whitelist','file,pipe','-ss',str(start),'-i',str(p)]


def transients(p, start, duration):
    raw = execute(ff()+inp(p,start)+['-t',str(duration),'-ac','1','-ar','8000','-f','f32le','-'])
    samples = np.frombuffer(raw,dtype='<f4')
    energy = np.sqrt(np.mean(samples[:len(samples)//160*160].reshape(-1,160)**2,axis=1))
    rise = np.diff(energy,prepend=0)
    hits = []
    for i in range(2,len(rise)-2):
        if rise[i] > max(.01,np.std(rise)*1.5) and rise[i] == max(rise[i-2:i+3]):
            if not hits or i/50-hits[-1] >= .24:
                hits.append(i/50)
    return hits


def render(root, edit):
    args, filters, pairs, lengths = ff(), [], [], []
    total = sum(c.seconds for c in edit.clips)
    if total > 90:
        raise ValueError('Maximum timeline is 90 seconds')
    audio = asset(root,edit.soundtrack,AUDIO) if edit.soundtrack else None
    if edit.snap_cuts and not audio:
        raise ValueError('Cut alignment needs an uploaded soundtrack')
    hits = transients(audio,edit.audio_start,total) if edit.snap_cuts else []
    grade = {'clean':'null','vivid':'eq=contrast=1.06:saturation=1.22',
             'mono':'hue=s=0','warm':'colorbalance=rs=.08:bs=-.06'}[edit.grade]
    for i,c in enumerate(edit.clips):
        p = asset(root,c.name,VIDEO | PHOTO)
        still = p.suffix.lower() in PHOTO
        info = {} if still else probe(p)
        duration = c.seconds
        if i < len(edit.clips)-1:
            duration = max([h-sum(lengths) for h in hits if duration-.22 <= h-sum(lengths) <= duration
                            and h-sum(lengths) >= .5], default=duration)
        if not still:
            vs = next(s for s in info['streams'] if s['codec_type']=='video')
            if c.start+duration > float(vs.get('duration',info['seconds']))+.035:
                raise ValueError(f'Clip exceeds video duration: {c.name}')
        lengths.append(duration)
        args += (['-loop','1'] if still else []) + inp(p,0 if still else c.start)
        filters.append(f'[{i}:v]trim=duration={duration},setpts=PTS-STARTPTS,fps=30,'
                       'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,'
                       f'setsar=1,format=yuv420p,{grade}[v{i}]')
        source = f'[{i}:a]aresample=48000' if any(s['codec_type']=='audio' for s in info.get('streams',[])) else 'anullsrc=r=48000:cl=stereo'
        filters.append(f'{source},aformat=channel_layouts=stereo,apad,atrim=duration={duration},asetpts=PTS-STARTPTS[a{i}]')
        pairs.append(f'[v{i}][a{i}]')
    n = len(pairs)
    total = round(sum(lengths),3)
    filters.append(''.join(pairs)+f'concat=n={n}:v=1:a=1[base][sound]')
    filters.append(f'[sound]volume={edit.source_volume}[orig]')
    outaudio = '[orig]'
    if audio:
        if edit.audio_start >= probe(audio)['seconds']:
            raise ValueError('Audio offset exceeds recording')
        args += inp(audio,edit.audio_start)
        filters += [f'[{n}:a]atrim=duration={total},asetpts=PTS-STARTPTS,volume={edit.music_volume}[track]',
                    '[orig][track]amix=inputs=2:duration=first:normalize=0,alimiter=limit=.96[mix]']
        outaudio = '[mix]'
    name = 'reel_'+uuid.uuid4().hex[:12]+'.mp4'
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        effects = ['null']
        for i,cue in enumerate(edit.captions):
            if cue.start >= cue.end or cue.end > total+.01:
                raise ValueError(f'Caption outside timeline of {total}s')
            import textwrap
            lines = textwrap.wrap(cue.text,21)
            Path(tmp,f'{i}.txt').write_text('\n'.join(lines),encoding='utf8')
            effects.append(f"drawtext=textfile={i}.txt:expansion=none:fontsize=44:fontcolor=white:"
                           "box=1:boxcolor=black@0.7:boxborderw=18:x=(w-text_w)/2:y=h*.72-text_h/2:"
                           f"enable='between(t,{cue.start},{cue.end})'")
        if edit.fade:
            effects += ['fade=in:d=0.18',f'fade=out:st={total-.22}:d=0.22']
        filters.append('[base]'+','.join(effects)+'[out]')
        execute(args+['-filter_complex',';'.join(filters),'-map','[out]','-map',outaudio,'-t',str(total),
                      '-c:v','libx264','-threads','3','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',
                      '-movflags','+faststart','-c:a','aac','-b:a','128k',name],tmp,900)
        Path(tmp,name).replace(root/name)
    return {'asset':name,'timeline_seconds':total,'clip_lengths':lengths,**probe(root/name)}


def cover(root,name,seconds=0,title=''):
    p = asset(root,name,VIDEO | PHOTO)
    if p.suffix.lower() in VIDEO:
        import io
        im = Image.open(io.BytesIO(execute(ff()+inp(p,seconds)+['-frames:v','1','-f','image2pipe','-vcodec','png','-'])))
    else:
        im = Image.open(p)
    im = ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(1080,1350))
    if title:
        import textwrap
        draw = ImageDraw.Draw(im,'RGBA')
        draw.rectangle((0,720,1080,1350),fill=(0,0,0,175))
        draw.multiline_text((62,785),'\n'.join(textwrap.wrap(title,18)),fill='white',font=ImageFont.load_default(size=54),spacing=12)
    out = 'cover_'+uuid.uuid4().hex[:12]+'.jpg'
    im.save(root/out,quality=94)
    return out


def speech_cuts(root,name,threshold_db=-38,minimum_silence=.55):
    """Return proposed trim ranges only. The user can inspect the edit before rendering."""
    p = asset(root,name,VIDEO)
    info = probe(p)
    if not any(s['codec_type']=='audio' for s in info['streams']):
        raise ValueError('This clip has no audio stream')
    length = min(180,info['seconds'])
    raw = execute(ff()+inp(p)+['-t',str(length),'-ac','1','-ar','8000','-f','f32le','-'])
    samples = np.frombuffer(raw,dtype='<f4')
    blocks = samples[:len(samples)//160*160].reshape(-1,160)
    rms = np.sqrt(np.mean(blocks**2,axis=1))
    active = np.flatnonzero(rms>10**(threshold_db/20))
    if not len(active):
        return []
    sections = np.split(active,np.where(np.diff(active)>minimum_silence*50)[0]+1)
    cuts = []
    for section in sections:
        start = max(0,section[0]/50-.14)
        end = min(length,(section[-1]+1)/50+.19)
        duration = min(end-start,90-sum(c['seconds'] for c in cuts))
        if duration>=.5:
            cuts.append({'name':name,'start':round(float(start),3),'seconds':round(float(duration),3)})
        if len(cuts)>=20:
            break
    return cuts
