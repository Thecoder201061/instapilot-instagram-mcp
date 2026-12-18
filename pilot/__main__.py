import argparse
import os
import json
import time
from pathlib import Path
from .core import Manager, Post
from .dashboard import snapshot
from . import strategy,media,studio


def show(data):
    print(json.dumps(data,indent=2,ensure_ascii=False))


def dashboard(m):
    out = m.home/('overview-'+m.account+'.html')
    out.write_text(snapshot(m),encoding='utf8')
    print(out)


def worker(m):
    """One poller per account. Keep the publication and analytics clocks independent."""
    from threading import Thread
    def renderer():
        separate = Manager(m.home)
        while True:
            try:
                studio.process_releases(separate)
            except Exception as error:
                separate.log('renderer error',type(error).__name__)
            time.sleep(30)
    Thread(target=renderer,daemon=True).start()
    next_inbox = next_metrics = 0
    while True:
        if not m.paused():
            try:
                status = m.tick()
                if status['status']!='idle':
                    show(status)
            except Exception as error:
                print('Queue:',type(error).__name__,flush=True)
            if time.monotonic()>=next_inbox:
                next_inbox = time.monotonic()+300
                try:
                    for entry in m.sync():
                        if m.brand['auto_faq'] and entry['state']=='faq':
                            try:
                                m.reply(entry['id'])
                            except ValueError:
                                continue
                except Exception as error:
                    m.log('inbox sync failed',type(error).__name__)
            if time.monotonic()>=next_metrics:
                next_metrics = time.monotonic()+86400
                try:
                    strategy.refresh(m,12)
                except Exception as error:
                    m.log('metric sync failed',type(error).__name__)
        time.sleep(30)


def main():
    import sys
    if len(sys.argv)==1 or sys.argv[1]=='serve':
        from .server import app
        return app.run(transport='stdio')
    parser = argparse.ArgumentParser(description='InstaPilot local operator console')
    commands = parser.add_subparsers(dest='command',required=True)
    for name in ['connect','disconnect','demo','doctor','status','studio','worker','tick','pause','resume','dashboard','queue','sync','analytics','log']:
        commands.add_parser(name)
    release = commands.add_parser('release')
    release.add_argument('brief',type=Path)
    release.add_argument('--rights-cleared',action='store_true',required=True,
                         help='Authorize this automatic edit and publication including all music rights')
    commands.add_parser('campaign').add_argument('manifest',type=Path)
    commands.add_parser('render').add_argument('timeline',type=Path)
    approve = commands.add_parser('approve')
    approve.add_argument('ids',type=int,nargs='+')
    approve.add_argument('--rights-cleared',action='store_true',required=True,
                         help='I authorize Instagram publication and have rights for all assets, including recordings and compositions')
    commands.add_parser('cancel').add_argument('id',type=int)
    commands.add_parser('send-draft').add_argument('event_id')
    reply = commands.add_parser('reply')
    reply.add_argument('event_id')
    reply.add_argument('text')
    for name in ['hide','unhide']:
        commands.add_parser(name).add_argument('event_id')
    reconcile = commands.add_parser('reconcile')
    reconcile.add_argument('id',type=int)
    reconcile.add_argument('result',help='Verified remote media ID, or absent to close the job')
    args = parser.parse_args()
    if args.command in ('connect','disconnect'):
        from .login import connect,cache
        if args.command=='connect':
            connect()
        else:
            cache().unlink(missing_ok=True)
            print('Saved login removed. Stop running processes and revoke access on Instagram.')
        return
    if args.command=='doctor':
        from .doctor import inspect
        show(inspect())
        return
    m = Manager()
    cmd = args.command
    if cmd=='status':
        show({'account':m.api.verify() if m.live else 'demo','writes_enabled':m.live and os.getenv('IG_ENABLE_WRITES')=='YES',
              'paused':m.paused(),'brand':m.brand['name'],'timezone':str(m.zone)})
    elif cmd=='demo':
        from .demo import demo
        show(demo(m))
        dashboard(m)
    elif cmd=='dashboard':
        dashboard(m)
    elif cmd=='studio':
        show(studio.process_releases(m))
    elif cmd=='worker':
        worker(m)
    elif cmd=='tick':
        show(studio.process_releases(m))
        show(m.autopilot())
    elif cmd in ['pause','resume']:
        show(m.pause(cmd=='pause'))
    elif cmd=='queue':
        show(m.jobs())
    elif cmd=='release':
        print(studio.release(m,args.brief))
    elif cmd=='campaign':
        show(m.schedule([Post.model_validate(p) for p in json.loads(args.manifest.read_text(encoding='utf8'))]))
    elif cmd=='render':
        show(media.render(m.assets,media.Edit.model_validate_json(args.timeline.read_text(encoding='utf8'))))
    elif cmd=='approve':
        if m.live and not (m.home/'brand.json').is_file():
            parser.error('Configure your own brand.json first')
        for jid in args.ids:
            m.approve(jid)
            print('Queued',jid)
    elif cmd=='cancel':
        show(m.cancel(args.id))
    elif cmd=='sync':
        show(m.sync())
    elif cmd=='send-draft':
        found = m.rows('SELECT text FROM proposals WHERE event_id=?',args.event_id)
        if not found:
            parser.error('Unknown proposal')
        text = found[0]['text']
        show({'event_id':args.event_id,'text':text})
        if input('Type SEND to confirm this exact reply: ')=='SEND':
            show(m.reply(args.event_id,text))
    elif cmd=='reply':
        show(m.reply(args.event_id,args.text))
    elif cmd in ['hide','unhide']:
        m.guard()
        if not m.rows("SELECT 1 FROM events WHERE id=? AND kind='comment'",args.event_id):
            parser.error('Expected an incoming comment ID from sync')
        if m.live:
            m.api.verify()
            show(m.api.hide(args.event_id.split('_',1)[1],cmd=='hide'))
        m.log(cmd,args.event_id)
    elif cmd=='analytics':
        show(strategy.refresh(m,12))
    elif cmd=='log':
        show(m.rows('SELECT * FROM log ORDER BY at DESC LIMIT 100'))
    elif cmd=='reconcile':
        remote = None if args.result=='absent' else args.result
        if remote and not remote.isdecimal():
            parser.error('Expected a numeric media ID or absent')
        if not m.q("UPDATE jobs SET state=?,remote=? WHERE id=? AND state='check_remote'",
                   ('published' if remote else 'cancelled',remote,args.id)).rowcount:
            parser.error('Expected a check_remote job')
        m.log('manual reconciliation',args.id)


if __name__=='__main__':
    main()
