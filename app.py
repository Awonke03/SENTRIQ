from flask import Flask, request, jsonify, render_template_string, Response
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
def get_demo(): return jsonify(analyse(demo()))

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
        return jsonify(analyse(rows))
    except (ValueError,TypeError,KeyError,UnicodeError,csv.Error) as e: return jsonify(error=str(e)),400

@app.get('/')
def home(): return render_template_string(PAGE)

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SENTRIQ | Financial Intelligence</title><style>
*{box-sizing:border-box}body{margin:0;background:#09131e;color:#e4edf5;font:15px system-ui,sans-serif}aside{padding:28px;background:#101f2c}h1{color:#2dd4bf;letter-spacing:4px}main{max-width:1400px;margin:auto;padding:24px}small{color:#9ab1c2}button,input{background:#172c3b;color:#e4edf5;border:1px solid #355062;border-radius:7px;padding:10px}button{cursor:pointer}button:hover{background:#185e61}section{background:#101f2c;border:1px solid #263c4c;border-radius:12px;padding:20px;min-width:0}.metrics,.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0}.grid{grid-template-columns:1.5fr 1fr}.notice{color:#f2cf91;background:#30291d;padding:12px;border-radius:8px}svg{width:100%;max-height:360px}table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:12px;border-bottom:1px solid #263c4c}.scroll{overflow:auto;max-height:480px}.high{color:#ffad86}progress{width:100%;accent-color:#2dd4bf}.controls{display:flex;gap:10px;flex-wrap:wrap;margin:15px 0}@media(max-width:800px){.metrics{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}}
</style></head><body><aside><h1>◈ SENTRIQ</h1><small>FINANCIAL CRIME INTELLIGENCE / INVESTIGATION WORKSPACE</small></aside><main><p class="notice">Research prototype. Risk indicators are not fraud probabilities. Upload synthetic or authorised non-sensitive data only; imports are processed on the server.</p><div class="controls"><button id="reset">Load demo</button><label>Import CSV <input id="file" type="file" accept=".csv"></label><button id="export">Export CSV</button></div><p id="status" role="status"></p><div class="metrics" id="metrics"></div><div class="grid"><section><h2>Account network</h2><small>Direct counterparties, select a node to investigate</small><svg id="graph" viewBox="0 0 500 340" aria-label="Account network"></svg></section><section><h2>Risk evidence</h2><div id="evidence"></div></section></div><section><div class="controls"><button id="accounts">Accounts</button><button id="transactions">Transactions</button><input id="search" placeholder="Search"></div><div class="scroll"><table id="table"></table></div></section></main><script>
let data=null,selected='',mode='accounts';const $=id=>document.getElementById(id);const money=n=>new Intl.NumberFormat('en-ZA',{style:'currency',currency:'ZAR'}).format(n);
function el(tag,text,parent){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e}
async function load(url,opts){$('status').textContent='Loading…';try{const r=await fetch(url,opts);const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');data=d;selected=d.accounts[0]?.id;render();$('status').textContent='Loaded '+d.transactions.length+' transactions'}catch(e){$('status').textContent=e.message}}
function render(){if(!data)return;const m=$('metrics');m.replaceChildren();for(const [k,v] of [['Transactions',data.transactions.length],['Accounts',data.accounts.length],['Transfer volume',money(data.total)],['Priority accounts',data.accounts.filter(a=>a.risk>=70).length]]){const s=el('section','',m);el('small',k,s);el('h2',v,s)}const a=data.accounts.find(a=>a.id===selected);const ev=$('evidence');ev.replaceChildren();const g=$('graph');g.replaceChildren();if(a){el('h3',a.id+' · '+a.risk+'/100',ev);for(const [k,v] of Object.entries(a.reasons)){el('p',k+' · '+v+' points',ev);const p=el('progress','',ev);p.max=50;p.value=v}el('p','Incoming: '+money(a.incoming),ev);el('p','Outgoing: '+money(a.outgoing),ev);const svg=(tag,attrs,text)=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text)n.textContent=text;g.append(n);return n};const peers=a.peers.slice(0,20);peers.forEach((p,i)=>{const angle=i*2*Math.PI/peers.length,x=250+145*Math.cos(angle),y=170+125*Math.sin(angle);svg('line',{x1:250,y1:170,x2:x,y2:y,stroke:'#426375'});const n=svg('circle',{cx:x,cy:y,r:18,fill:'#185e61',tabindex:0});n.style.cursor='pointer';n.onclick=()=>{selected=p;render()};n.onkeydown=e=>{if(e.key==='Enter'){selected=p;render()}};svg('text',{x,y:y+4,fill:'white','text-anchor':'middle','font-size':10,'pointer-events':'none'},p)});svg('circle',{cx:250,cy:170,r:30,fill:'#13b8a6'});svg('text',{x:250,y:174,fill:'#052a29','text-anchor':'middle'},a.id)}renderTable()}
function renderTable(){if(!data)return;const t=$('table');t.replaceChildren();const head=el('thead','',t),hr=el('tr','',head);const cols=mode==='accounts'?['Account','Volume','Counterparties','Risk']:['ID','Sender','Receiver','Amount','Time'];cols.forEach(c=>el('th',c,hr));const body=el('tbody','',t),q=$('search').value.toLowerCase();for(const a of data[mode]){const vals=mode==='accounts'?[a.id,money(a.volume),a.peers.length,a.risk]:[a.id,a.sender,a.receiver,money(a.amount),a.time];if(!vals.join(' ').toLowerCase().includes(q))continue;const tr=el('tr','',body);vals.forEach((v,i)=>{const td=el('td','',tr);if(mode==='accounts'&&i===0){const b=el('button',v,td);b.onclick=()=>{selected=a.id;render()}}else td.textContent=v})}}
$('reset').onclick=()=>load('/api/demo');$('file').onchange=()=>{const f=$('file').files[0];if(f){const fd=new FormData();fd.append('file',f);load('/api/import',{method:'POST',body:fd})}};$('accounts').onclick=()=>{mode='accounts';renderTable()};$('transactions').onclick=()=>{mode='transactions';renderTable()};$('search').oninput=renderTable;$('export').onclick=()=>{if(!data)return;const quote=v=>'"'+String(v).replaceAll('"','""')+'"';const csv=['id,from,to,amount,time',...data.transactions.map(t=>[t.id,t.sender,t.receiver,t.amount,t.time].map(quote).join(','))].join('\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));const a=document.createElement('a');a.href=url;a.download='sentriq.csv';a.click();URL.revokeObjectURL(url)};load('/api/demo');
</script></body></html>"""
if __name__=='__main__': app.run()
