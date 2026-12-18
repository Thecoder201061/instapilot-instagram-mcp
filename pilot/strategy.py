from datetime import datetime, date, timedelta
from collections import defaultdict
from statistics import median
import json
from .core import instant


def refresh(m,limit):
    if m.live:
        m.api.verify()
        rows = m.api.posts(limit)
        for r in rows:
            try:
                r.update(m.api.insights(r['id']))
            except RuntimeError:
                r['insights_unavailable']=True
    else:
        rows = []
        for i in range(12):
            stamp = (datetime.now(m.zone)-timedelta(days=i+1)).replace(hour=[12,19,16][i%3],minute=0)
            rows.append(dict(id=f'demo{i}',media_type=['IMAGE','VIDEO','CAROUSEL_ALBUM'][i%3],
                             timestamp=stamp.isoformat(),reach=500+17*i,like_count=[22,58,35][i%3]+i,
                             comments_count=i+2,shares=i+3,saved=10+i))
    for row in rows:
        m.q('INSERT OR REPLACE INTO stats VALUES(?,?)',(row['id'],json.dumps(row)))
    return report(m)


def report(m):
    buckets = defaultdict(list)
    formats = defaultdict(list)
    samples = sorted([json.loads(x['payload']) for x in m.rows('SELECT payload FROM stats')],
                     key=lambda r:instant(r['timestamp']),reverse=True)[:100]
    ranked = []
    for r in samples:
        if not r.get('reach') or any(r.get(k) is None for k in ('like_count','comments_count','saved','shares')):
            continue
        score = round(100*sum(r[k] for k in ('like_count','comments_count','saved','shares'))/r['reach'],2)
        hour = datetime.fromtimestamp(instant(r['timestamp']),m.zone).hour
        buckets[hour].append(score)
        formats[r['media_type']].append(score)
        ranked.append(dict(id=r['id'],rate=score,hour=hour,reach=r['reach']))
    def summary(groups):
        return sorted([{'key':key,'n':len(v),'median_pct':round(median(v),2)} for key,v in groups.items()],
                      key=lambda x:-x['median_pct'])
    hours = summary(buckets)
    best = next((x['key'] for x in hours if x['n']>=3),None)
    return {'simulated':not m.live,'timezone':str(m.zone),'measured':len(ranked),'excluded':len(samples)-len(ranked),
            'test_hour':best,'hours':hours,'formats':summary(formats),'top':sorted(ranked,key=lambda x:-x['rate'])[:5]}


def plan(m,start,days):
    first = date.fromisoformat(start)
    info = report(m)
    hour = info['test_hour'] if info['test_hour'] is not None else 18
    pillars = m.brand['pillars']
    result = []
    for i in range(days):
        day = first+timedelta(days=i)
        when = datetime(day.year,day.month,day.day,hour if i%4!=3 else (hour+3)%24,tzinfo=m.zone)
        result.append({'when':when.isoformat(),'pillar':pillars[i%len(pillars)],
                       'kind':['reel','carousel','story','photo'][i%4],
                       'brief':['Show the result first, then reveal how it was made.',
                                'Explain one choice in three visual steps.',
                                'Ask followers which detail they would change.',
                                'Show scale or texture in natural light.'][(i+i//4)%4]})
    return result
