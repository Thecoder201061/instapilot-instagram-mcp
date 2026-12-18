"""Portable read-only snapshot. No message bodies, tokens or remote dependencies."""
from html import escape
from datetime import datetime
from .strategy import report


def snapshot(m):
    info = report(m)
    jobs = sorted(m.jobs(),key=lambda x:x['due'])
    mode = 'LIVE ACCOUNT' if m.live else 'DEMO  /  SIMULATED DATA'
    e = lambda x:escape(str(x),quote=True)
    state = 'Paused' if m.paused() else 'Enabled'
    metrics = [('Upcoming',sum(j['state']=='queued' for j in jobs)),
               ('Needs review',sum(j['state'] in ['draft','check_remote','missed'] for j in jobs)),
               ('Open enquiries',sum(r['state'] in ['faq','review'] for r in m.inbox())),
               ('Posts measured',info['measured'])]
    cards = ''.join(f'<div><small>{e(k)}</small><strong>{v:02}</strong></div>' for k,v in metrics)
    rows = ''
    for j in jobs:
        when = datetime.fromtimestamp(j['due'],m.zone)
        title = j['caption'] or 'Story · '+j['files'][0]
        rows += f"""<article data-state="{e(j['state'])}"><time>{when:%d %b}<br><b>{when:%H:%M}</b></time>
        <div><small>{e(j['kind'].upper())} &nbsp; / &nbsp; #{j['id']}</small><p>{e(title[:100])}</p></div>
        <i>{e(j['state'])}</i></article>"""
    bars = ''
    for row in info['hours']:
        width = row['median_pct']/max(1,info['hours'][0]['median_pct'])*100
        bars += f"""<div class="bar"><b>{row['key']:02}:00</b><span>{row['median_pct']:.1f}% · n={row['n']}</span></div>
        <section><div style="width:{width:.2f}%"></div></section>"""
    hour = info['test_hour']
    recommendation = f'Test {hour:02}:00' if hour is not None else 'Collect more data'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>InstaPilot • Overview</title>
    <style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f5f5ef;color:#192b27;font:15px system-ui,sans-serif}}
    main{{max-width:1180px;margin:auto;padding:0 32px 56px}}
    header,.bar,nav{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
    header{{padding:24px 0;border-bottom:1px solid #cbd2c9}}header b{{font-size:23px;letter-spacing:-1px}}
    .mark{{display:inline-block;background:#153e34;color:#daff78;border-radius:12px;padding:3px 10px;margin-right:10px}}
    h1{{font-size:clamp(34px,5vw,56px);letter-spacing:-.055em;margin:28px 0 5px}}h2{{font-size:21px;letter-spacing:-.04em;margin:0}}
    small,span,footer,time{{font-size:13px;color:#576862}}small{{font-weight:600;letter-spacing:.04em}}
    .stats,.grid{{display:grid;gap:16px;margin-top:24px;grid-template-columns:repeat(4,1fr)}}
    .stats>div,aside,.queue{{background:white;border-radius:19px;padding:24px;border:1px solid #e4e6dc}}
    .stats>div:first-child{{background:#d5fb83}}strong{{display:block;font-size:42px;margin-top:8px;letter-spacing:-.06em}}
    .grid{{grid-template-columns:1.85fr 1fr;align-items:start}}aside{{background:#133c33;color:white}}
    aside span,aside p{{color:#c1d7ce;font-size:13px}}aside h2{{margin-bottom:22px}}
    section{{height:9px;border-radius:10px;background:#35584f;margin:9px 0 24px}}section div{{height:100%;border-radius:10px;background:#d5fb83}}
    .tip{{border-top:1px solid #477266;padding-top:20px;color:#d5fb83;font-size:20px}}
    select,i{{font:inherit;font-size:12px;border-radius:20px;padding:7px 12px;background:#eff1ec;border:none;color:inherit}}
    article{{display:grid;grid-template-columns:64px 1fr auto;gap:12px;align-items:center;border-top:1px solid #e1e6df;padding:20px 0;margin-top:14px}}
    article[hidden]{{display:none}}article p{{margin:4px 0;overflow-wrap:anywhere}}article[data-state="queued"] i{{background:#e8f8c5}}
    time b{{font-size:17px;color:#192b27}}footer{{margin-top:24px;line-height:1.7}}
    @media(max-width:760px){{main{{padding:0 14px 32px}}.grid{{grid-template-columns:1fr}}.stats{{grid-template-columns:1fr 1fr}}
    .stats>div,aside,.queue{{padding:16px}}article{{grid-template-columns:52px 1fr}}i{{grid-column:2;justify-self:start}}}}
    </style><main><header><b><span class="mark">↗</span>InstaPilot</b><small>{mode}</small></header>
    <h1>{e(m.brand['name'])}</h1><span>{e(str(m.zone))} &nbsp; · &nbsp; Automation {state.lower()} &nbsp; · &nbsp; Snapshot {datetime.now(m.zone):%d %b %Y, %H:%M}</span>
    <div class="stats">{cards}</div><div class="grid"><div class="queue"><nav><h2>Publishing calendar</h2>
    <select aria-label="Filter calendar" onchange="document.querySelectorAll('article').forEach(a=>a.hidden=!!this.value &amp;&amp; a.dataset.state!==this.value)">
    <option value="">All statuses</option>{''.join('<option>'+e(s)+'</option>' for s in sorted(set(j['state'] for j in jobs)))}</select></nav>
    {rows or '<p>No scheduled posts.</p>'}</div><aside><h2>Engagement by hour</h2>{bars}
    <div class="tip">{recommendation}</div><p>Median interactions divided by reach. A time slot needs three posts before we suggest testing it.</p></aside></div>
    <footer>Read-only snapshot · Last 200 calendar entries and 100 inbox items at most. Regenerate with <code>python -m pilot dashboard</code>.<br>
    Enabled means the queue is unpaused. Keep the worker running to process it.</footer></main></html>"""
