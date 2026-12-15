"""Bounded temporal evidence and graph analytics. Indicators are not criminal findings."""
from collections import defaultdict, deque
from datetime import datetime, timezone
from bisect import bisect_right
import math, statistics

def stamp(t):
    d=datetime.fromisoformat(t.replace('Z','+00:00'))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()

def temporal(data):
    rows=sorted(data['transactions'],key=lambda t:stamp(t['time']))
    inbound=defaultdict(list); outbound=defaultdict(list)
    for t in rows:
        inbound[t['receiver']].append(t); outbound[t['sender']].append(t)
    alerts=[]
    for a in data['accounts']:
        k=a['id']; ins=inbound[k]; outs=outbound[k]
        times=[stamp(t['time']) for t in outs]
        matched=0; evidence=[]
        for t in ins:
            ts=stamp(t['time']); i=bisect_right(times,ts)
            if i<len(outs) and times[i]-ts<=3600:
                o=outs[i]
                if o['receiver']!=t['sender'] and 0.8<=o['amount']/t['amount']<=1.2:
                    matched+=1
                    if len(evidence)<20: evidence.extend([t['id'],o['id']])
        a['rapid_pairs']=matched
        if matched: alerts.append(dict(account=k,kind='Rapid similar-value onward transfer',count=matched,evidence=evidence))
        for seq,kind,peer in [(ins,'Hourly fan-in','sender'),(outs,'Hourly fan-out','receiver')]:
            window=deque(); counts=defaultdict(int); best=[]
            for t in seq:
                ts=stamp(t['time']); window.append(t); counts[t[peer]]+=1
                while window and ts-stamp(window[0]['time'])>3600:
                    old=window.popleft(); counts[old[peer]]-=1
                    if not counts[old[peer]]: del counts[old[peer]]
                if len(counts)>=5 and len(counts)>len(best): best=list(counts)
            if best: alerts.append(dict(account=k,kind=kind,count=len(best),evidence=best[:50]))
    data['alerts'].extend(alerts)
    data['temporal_alert_count']=len(alerts)
    return data

def graph_metrics(data):
    ids=[a['id'] for a in data['accounts']]; n=len(ids)
    out=defaultdict(list); adj=defaultdict(set)
    for e in data['edges']:
        u,v=e['source'],e['target']; out[u].append((v,e['amount'])); adj[u].add(v); adj[v].add(u)
    rank={k:1/max(n,1) for k in ids}
    totals={k:sum(w for _,w in out[k]) for k in ids}
    for _ in range(25):
        dangling=sum(rank[k] for k in ids if not totals[k])
        nxt={k:(.15+.85*dangling)/max(n,1) for k in ids}
        for k in ids:
            if totals[k]:
                for v,w in out[k]: nxt[v]+=.85*rank[k]*w/totals[k]
        rank=nxt
    visited=set(); components=[]
    for k in ids:
        if k in visited: continue
        q=[k]; visited.add(k); group=[]
        while q:
            u=q.pop(); group.append(u)
            for v in adj[u]:
                if v not in visited: visited.add(v); q.append(v)
        components.append(group)
    lookup={k:i+1 for i,g in enumerate(components) for k in g}
    for a in data['accounts']:
        a['pagerank']=rank[a['id']]; a['component']=lookup[a['id']]
    data['components']=[dict(id=i+1,size=len(g)) for i,g in enumerate(components)]
    return data
