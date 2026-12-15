from intelligence import temporal, graph_metrics
from collections import defaultdict, deque

def enrich(data):
    edges={}
    incoming=defaultdict(set); outgoing=defaultdict(set); daily=defaultdict(lambda:dict(count=0,amount=0))
    for t in data['transactions']:
        a,b=t['sender'],t['receiver']
        e=edges.setdefault((a,b),dict(source=a,target=b,amount=0,count=0))
        e['amount']+=t['amount']; e['count']+=1
        incoming[b].add(a); outgoing[a].add(b)
        d=daily[t['time'][:10]]; d['count']+=1; d['amount']+=t['amount']
    alerts=[]
    for a in data['accounts']:
        k=a['id']; a['in_degree']=len(incoming[k]); a['out_degree']=len(outgoing[k])
        for kind,peers in [('Fan-in',incoming[k]),('Fan-out',outgoing[k]),('Reciprocal transfers',incoming[k]&outgoing[k])]:
            threshold=3 if kind=='Reciprocal transfers' else 8
            if len(peers)>=threshold: alerts.append(dict(account=k,kind=kind,count=len(peers),evidence=sorted(peers)))
    # Bounded directed triangle search; structural motifs, not chronological fund tracing.
    triangles=set(); checks=0; truncated=False
    for a,b in edges:
        if a==b: continue
        for c in outgoing[b]:
            checks+=1
            if checks>200000: truncated=True; break
            if c not in (a,b) and (c,a) in edges:
                cycle=(a,b,c); triangles.add(min(cycle,cycle[1:]+cycle[:1],cycle[2:]+cycle[:2]))
            if len(triangles)>=500: truncated=True; break
        if truncated: break
    for a,b,c in sorted(triangles):
        alerts.append(dict(account=a,kind='Directed triangle',count=3,evidence=[a,b,c,a]))
    data.update(edges=list(edges.values()),daily=[dict(date=k,**v) for k,v in sorted(daily.items())],alerts=alerts,cycle_search_truncated=truncated)
    return graph_metrics(temporal(data))
