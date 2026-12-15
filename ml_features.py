import math
from collections import defaultdict
from datetime import datetime, timezone

FEATURES=['log_amount','hour_sin','hour_cos','log_prior_sender_count','log_prior_receiver_count','log_prior_sender_mean','log_prior_pair_count']
def timestamp(t):
    d=datetime.fromisoformat(t.replace('Z','+00:00'))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()

def features(rows):
    ordered=sorted(rows,key=lambda r:timestamp(r['time']))
    sent=defaultdict(int); received=defaultdict(int); sums=defaultdict(float); pairs=defaultdict(int)
    from itertools import groupby
    for ts,group in groupby(ordered,key=lambda r:timestamp(r['time'])):
        batch=list(group)
        for r in batch:
            a,b=r['sender'],r['receiver']; h=ts%86400/86400*2*math.pi
            yield r,[math.log1p(r['amount']),math.sin(h),math.cos(h),math.log1p(sent[a]),math.log1p(received[b]),math.log1p(sums[a]/max(1,sent[a])),math.log1p(pairs[a,b])]
        for r in batch:
            a,b=r['sender'],r['receiver']; sent[a]+=1; received[b]+=1; sums[a]+=r['amount']; pairs[a,b]+=1
