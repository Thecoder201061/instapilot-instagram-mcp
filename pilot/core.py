import os
import json
import hashlib
import re
import time
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from . import media, meta

from .paths import HOME, RESOURCES


class Post(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['reel','story','photo','carousel']
    files: list[str] = Field(min_length=1,max_length=10)
    caption: str = Field(default='',max_length=2200)
    when: str = Field(description='ISO 8601 with UTC offset, or now')


def instant(s):
    if s=='now':
        return time.time()
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        raise ValueError('Include timezone offset, e.g. +05:30')
    return d.timestamp()


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def normalize(s):
    return re.sub(r'[?!.]+$','',' '.join(s.lower().split()))


class Manager:
    def __init__(self,home=HOME):
        self.home = Path(home).resolve()
        self.assets = self.home/'assets'
        self.assets.mkdir(parents=True,exist_ok=True)
        self.live = os.getenv('PILOT_MODE','demo')=='live'
        self.api = meta.Instagram() if self.live else None
        self.account = self.api.uid if self.live else 'demo'
        folder = self.home/'data'
        folder.mkdir(exist_ok=True,mode=0o700)
        self.db = sqlite3.connect(folder/('live_'+self.account+'.db' if self.live else 'demo.db'),
                                  timeout=15,isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, kind TEXT, files TEXT, caption TEXT,
          due REAL, hashes TEXT, fingerprint TEXT UNIQUE, state TEXT, remote TEXT, changed REAL);
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, kind TEXT, sender TEXT, body TEXT,
          received REAL, state TEXT, answer TEXT, changed REAL);
        CREATE TABLE IF NOT EXISTS proposals(event_id TEXT PRIMARY KEY, text TEXT, at REAL);
        CREATE TABLE IF NOT EXISTS log(at REAL, action TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
        CREATE TABLE IF NOT EXISTS stats(id TEXT PRIMARY KEY, payload TEXT);
        """)
        self.q = self.db.execute
        self.brand = json.loads((self.home/'brand.json' if (self.home/'brand.json').exists()
                                 else RESOURCES/'brand.example.json').read_text(encoding='utf8'))
        self.zone = ZoneInfo(self.brand['timezone'])

    def rows(self,sql,*args):
        return [dict(r) for r in self.q(sql,args)]

    def log(self,action,detail):
        self.q('INSERT INTO log VALUES(?,?,?)',(time.time(),action,str(detail)))

    def stamp(self,t):
        return datetime.fromtimestamp(t,self.zone).isoformat(timespec='seconds')

    def paused(self):
        return bool(self.rows("SELECT 1 FROM settings WHERE k='paused'"))

    def pause(self,on):
        if on:
            self.q("INSERT OR REPLACE INTO settings VALUES('paused','1')")
        else:
            self.q("DELETE FROM settings WHERE k='paused'")
        self.log('paused',on)
        return {'paused':self.paused()}

    def guard(self):
        if self.paused():
            raise RuntimeError('Manager paused')
        if self.live and not (self.home/'brand.json').exists() and self.brand.get('auto_faq'):
            raise RuntimeError('Set up brand.json before enabling auto replies')
        if self.live and os.getenv('IG_ENABLE_WRITES')!='YES':
            raise RuntimeError('Live writes are disabled')

    def prepare(self,p):
        if (p.kind=='carousel') != (len(p.files)>1):
            raise ValueError('Carousels need 2–10 files. Other posts need one.')
        if p.kind=='story' and p.caption:
            raise ValueError('Render Story text into the visual')
        hashes = []
        for name in p.files:
            path = media.asset(self.assets,name,{'.jpg','.jpeg','.mp4'})
            video = path.suffix.lower()=='.mp4'
            if (p.kind=='reel' and not video) or (p.kind=='photo' and video):
                raise ValueError('Reels require MP4. Photos require JPEG.')
            if video:
                info = media.probe(path)
                if not any(s['codec_name'] in ('h264','hevc') for s in info['streams']):
                    raise ValueError('Render as H.264 first')
                if p.kind=='reel' and info['seconds'] < 3:
                    raise ValueError('Use a Reel at least 3s long')
            else:
                with media.Image.open(path) as im:
                    if im.format!='JPEG':
                        raise ValueError('Invalid JPEG')
                    im.verify()
            hashes.append(digest(path))
        due = instant(p.when)
        key = hashlib.sha256(json.dumps([p.kind,hashes,p.caption,p.when if p.when=='now' else due]).encode()).hexdigest()
        return p.kind,json.dumps(p.files),p.caption,due,json.dumps(hashes),key

    def schedule(self,posts):
        if not 1<=len(posts)<=31:
            raise ValueError('Use 1–31 posts per batch')
        prepared = [self.prepare(p) for p in posts]
        self.q('BEGIN IMMEDIATE')
        try:
            ids = []
            for data in prepared:
                self.q('INSERT OR IGNORE INTO jobs(kind,files,caption,due,hashes,fingerprint,state,changed) VALUES(?,?,?,?,?,?,?,?)',
                       (*data,'draft' if self.live else 'queued',time.time()))
                ids.append(self.rows('SELECT id,state FROM jobs WHERE fingerprint=?',data[-1])[0])
            self.log('schedule',ids)
            self.q('COMMIT')
            return ids
        except Exception:
            self.q('ROLLBACK')
            raise

    def jobs(self):
        out = self.rows('SELECT * FROM jobs ORDER BY due DESC LIMIT 200')
        for j in out:
            j['files'] = json.loads(j['files'])
            j['scheduled'] = self.stamp(j['due'])
        return out

    def approve(self,jid):
        # Operator only. No MCP tool can grant publishing rights.
        if self.live:
            self.api.verify()
        if not self.q("UPDATE jobs SET state='queued' WHERE id=? AND state='draft'",(jid,)).rowcount:
            raise ValueError('Expected draft')
        self.log('approved',jid)

    def cancel(self,jid):
        ok = self.q("UPDATE jobs SET state='cancelled' WHERE id=? AND state IN ('draft','queued')",(jid,)).rowcount
        self.log('cancel requested',jid)
        return bool(ok)

    def midnight(self):
        return datetime.now(self.zone).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()

    def claim(self):
        self.q('BEGIN IMMEDIATE')
        try:
            now = time.time()
            self.q("UPDATE jobs SET state='check_remote' WHERE state='running' AND changed<?",(now-3600,))
            self.q("UPDATE jobs SET state='missed' WHERE state='queued' AND due<?",(now-7200,))
            count = self.q("SELECT COUNT(*) FROM jobs WHERE state IN ('running','published','simulated','check_remote') AND changed>=?",(self.midnight(),)).fetchone()[0]
            found = self.rows("SELECT * FROM jobs WHERE state='queued' AND due<=? ORDER BY due,id LIMIT 1",now)
            if found and count<int(self.brand['max_posts_day']):
                job = found[0]
                self.q("UPDATE jobs SET state='running',changed=? WHERE id=?",(now,job['id']))
                job['files'] = json.loads(job['files'])
                return job
        finally:
            self.q('COMMIT')

    def tick(self):
        self.guard()
        job = self.claim()
        if not job:
            return {'status':'idle'}
        jid = job['id']
        def checkpoint(action,cid):
            self.log(action,f'{jid} / {cid}')
            self.q('UPDATE jobs SET changed=? WHERE id=?',(time.time(),jid))
        remote = None
        try:
            if [digest(media.asset(self.assets,f)) for f in job['files']] != json.loads(job['hashes']):
                raise ValueError('File changed since scheduling')
            if self.live:
                self.api.verify()
                self.guard()
                import tempfile
                import shutil
                with tempfile.TemporaryDirectory() as tmp:
                    for f,h in zip(job['files'],json.loads(job['hashes'])):
                        dst = Path(tmp)/f
                        shutil.copyfile(self.assets/f,dst)
                        if digest(dst)!=h:
                            raise ValueError('File changed during staging')
                    urls = meta.stage(Path(tmp),job['files'])
                remote = self.api.publish(job,urls,checkpoint,self.guard)
                state = 'published'
            else:
                state,remote = 'simulated',f'demo-{jid}'
        except Exception as e:
            state = 'check_remote'
            self.log('failure',f'{jid} '+(str(e) if isinstance(e,(ValueError,RuntimeError)) else type(e).__name__))
        self.q('UPDATE jobs SET state=?,remote=?,changed=? WHERE id=?',(state,remote,time.time(),jid))
        self.log(state,jid)
        return {'job':jid,'status':state,'remote':remote}

    def receive(self,kind,eid,sender,body,received):
        if not body or not sender or sender==self.account:
            return
        answer = {normalize(k):v for k,v in self.brand['faq'].items()}.get(normalize(body))
        self.q('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?)',
               (kind+'_'+str(eid),kind,str(sender),body,received,'faq' if answer else 'review',answer,time.time()))

    def sync(self):
        if not self.live:
            self.receive('comment','1','visitor01','Is there a size chart?',time.time())
            self.receive('dm','2','visitor02','I need help with a return',time.time())
            return self.inbox()
        me = self.api.verify()
        own = {str(me.get(k)) for k in ('id','user_id')}
        if os.getenv('IG_COMMENTS')=='YES':
            for post in self.api.posts(5):
                for c in self.api.comments(post['id']):
                    sender = c.get('from',{}).get('id')
                    if sender in own or c.get('hidden') or any(r.get('from',{}).get('id') in own for r in c.get('replies',{}).get('data',[])):
                        self.q("UPDATE events SET state='closed' WHERE id=? AND state IN ('review','faq')",('comment_'+c['id'],))
                        continue
                    self.receive('comment',c['id'],sender,c.get('text'),instant(c['timestamp']))
        if os.getenv('IG_DMS')=='YES':
            for conv in self.api.conversations():
                messages = self.api.messages(conv['id'])
                if messages:
                    m = max(messages,key=lambda m:instant(m['created_time']))
                    for old in messages:
                        if old['id']!=m['id']:
                            self.q("UPDATE events SET state='closed' WHERE id=? AND state IN ('review','faq')",('dm_'+old['id'],))
                    if m['from']['id'] not in own:
                        self.receive('dm',m['id'],m['from']['id'],m.get('message'),instant(m['created_time']))
        return self.inbox()

    def inbox(self):
        return self.rows('SELECT events.*,proposals.text AS draft FROM events LEFT JOIN proposals ON events.id=proposals.event_id ORDER BY received DESC LIMIT 100')

    def draft(self,eid,text):
        if not text.strip() or len(text)>900:
            raise ValueError('Use 1–900 characters')
        if not self.rows("SELECT 1 FROM events WHERE id=? AND state='review'",eid):
            raise ValueError('Drafts require an open review item')
        self.q('INSERT OR REPLACE INTO proposals VALUES(?,?,?)',(eid,text,time.time()))
        self.log('reply drafted',eid)
        return {'event':eid,'sent':False,'draft':text}

    def reply(self,eid,text=None):
        self.guard()
        self.q('BEGIN IMMEDIATE')
        try:
            matches = self.rows('SELECT * FROM events WHERE id=?',eid)
            if not matches:
                raise ValueError('Unknown event')
            e = matches[0]
            if e['state'] not in ('faq','review') or not 0<=time.time()-e['received']<23*3600:
                raise ValueError('Already handled or outside local reply window')
            if text is None:
                if e['state']!='faq' or not self.brand['auto_faq']:
                    raise ValueError('FAQ automation disabled or unmatched')
                text = {normalize(k):v for k,v in self.brand['faq'].items()}.get(normalize(e['body']))
            if not text or not text.strip() or len(text)>900:
                raise ValueError('Invalid response')
            n = self.q("SELECT COUNT(*) FROM events WHERE changed>=? AND state IN ('sending','sent','simulated','check_remote')",(self.midnight(),)).fetchone()[0]
            if n>=self.brand['max_replies_day'] or self.rows("SELECT 1 FROM events WHERE sender=? AND state IN ('sent','sending','simulated','check_remote') AND changed>?",e['sender'],time.time()-3600):
                raise ValueError('Daily limit or sender cooldown')
            self.q("UPDATE events SET state='sending',answer=?,changed=? WHERE id=?",(text,time.time(),eid))
        finally:
            self.q('COMMIT')
        try:
            if self.live:
                self.api.verify()
                self.guard()
                self.api.reply(dict(e,id=eid.split('_',1)[1]),text)
            status = 'sent' if self.live else 'simulated'
        except Exception:
            status = 'check_remote'
        self.q('UPDATE events SET state=? WHERE id=?',(status,eid))
        self.log('reply '+status,eid)
        return status

    def autopilot(self):
        if self.paused():
            return {'status':'paused'}
        post = self.tick()
        if self.brand['auto_faq']:
            for e in self.sync():
                if e['state']=='faq':
                    try:
                        self.reply(e['id'])
                    except ValueError:
                        continue
        return post
