from flask import Flask, request, jsonify, render_template, Response
from analytics import enrich
from ml_inference import attach
import csv, io, random, math, statistics
from datetime import datetime, timedelta, timezone
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 2*1024*1024

def demo():
    rng=random.Random(42)
    start=datetime(2026,1,1,tzinfo=timezone.utc)
    rows=[]
    for i in range(320):
        a,b=rng.sample(range(1,25),2)
        rows.append(dict(id=f'TX{i:04}',sender=f'A{a:03}',receiver=f'A{b:03}',amount=round(rng.uniform(100,12000),2),time=(start+timedelta(minutes=15*i)).isoformat()))
    return rows

def analyse(rows):
    accounts={}
    for t in rows:
        for key,other,direction in [('sender','receiver','outgoing'),('receiver','sender','incoming')]:
            a=accounts.setdefault(t[key],dict(id=t[key],incoming=0,outgoing=0,count=0,peers=set()))
            a[direction]+=t['amount']; a['count']+=1; a['peers'].add(t[other])
    volumes=[math.log1p(a['incoming']+a['outgoing']) for a in accounts.values()]
    med=statistics.median(volumes) if volumes else 0
    mad=statistics.median([abs(v-med) for v in volumes]) if volumes else 0
    for a in accounts.values():
        a['volume']=a['incoming']+a['outgoing']
        z=max(0,(math.log1p(a['volume'])-med)/max(1.4826*mad,0.1))
        a['reasons']={'Relative volume anomaly':round(min(50,z*15)), 'Counterparty diversity':min(25,len(a['peers'])*2),'Activity count':min(25,a['count'])}
        a['risk']=sum(a['reasons'].values()); a['peers']=sorted(a['peers'])
    return dict(accounts=sorted(accounts.values(),key=lambda a:-a['risk']),transactions=rows,total=sum(t['amount'] for t in rows))

@app.get('/api/demo')
def get_demo(): return jsonify(attach(enrich(analyse(demo()))))

@app.get('/api/health')
def health(): return jsonify(status='ok')

@app.post('/api/import')
def import_csv():
    try:
        f=request.files.get('file')
        if not f: raise ValueError('Select a CSV file.')
        reader=csv.DictReader(io.StringIO(f.read().decode('utf-8-sig')))
        if not {'id','from','to','amount','time'}.issubset(reader.fieldnames or []): raise ValueError('Required columns: id,from,to,amount,time')
        rows=[]; seen=set()
        for r in reader:
            if len(rows)>=10000: raise ValueError('Maximum 10,000 rows.')
            amount=float(r['amount'])
            if not math.isfinite(amount) or amount<=0 or amount>1e12: raise ValueError('Invalid amount.')
            if not all(r[k] and len(r[k])<=100 and r[k][0] not in '=+-@' for k in ('id','from','to')): raise ValueError('Invalid identifier.')
            if r['id'] in seen: raise ValueError('Duplicate transaction ID.')
            seen.add(r['id']); time=datetime.fromisoformat(r['time'].replace('Z','+00:00')).isoformat()
            rows.append(dict(id=r['id'],sender=r['from'],receiver=r['to'],amount=amount,time=time))
        if not rows: raise ValueError('CSV is empty.')
        return jsonify(attach(enrich(analyse(rows))))
    except (ValueError,TypeError,KeyError,UnicodeError,csv.Error) as e: return jsonify(error=str(e)),400

@app.get('/')
def home(): return render_template("console.html")


if __name__ == '__main__': app.run()
