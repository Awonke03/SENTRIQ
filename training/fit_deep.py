import numpy as np
import torch
from collections import defaultdict, deque
from training.deep import GraphEdgeClassifier, SequenceClassifier, Autoencoder
from sklearn.metrics import average_precision_score

def fit_graph(rows,X,y,tr,va,te,kind='sage',epochs=20,hidden=64,device=None):
    # Snapshot protocol: each split uses only earlier split edges.
    # Within-split history is intentionally frozen for graph topology.
    device=device or ('cuda' if torch.cuda.is_available() else 'cpu')
    ids={k:i for i,k in enumerate(sorted({r[c] for r in rows for c in ('sender','receiver')}))}
    edges=torch.tensor([[ids[r['sender']] for r in rows],[ids[r['receiver']] for r in rows]],device=device)
    x=torch.tensor(X,dtype=torch.float32,device=device); target=torch.tensor(y,dtype=torch.float32,device=device)
    masks=[torch.as_tensor(m,device=device) for m in (tr,va,te)]
    # Training query edges are excluded from message passing; use earlier
    # chronological prefix as context, with no label-derived node features.
    train_idx=np.flatnonzero(tr); cut=len(train_idx)//3
    assert cut>0
    # Do not split identical timestamps across context/query.
    boundary=rows[train_idx[cut]]['time']
    context=np.array([bool(tr[i]) and r['time']<boundary for i,r in enumerate(rows)])
    query=tr & ~context
    assert len(np.unique(y[query]))==2
    def graph(mask):
        e=edges[:,torch.as_tensor(mask,device=device)]
        node=torch.zeros((len(ids),2),device=device)
        ones=torch.ones(e.shape[1],device=device)
        node[:,0].index_add_(0,e[0],ones);node[:,1].index_add_(0,e[1],ones)
        return node.log1p(),e
    model=GraphEdgeClassifier(2,X.shape[1],hidden,kind).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    q=torch.as_tensor(query,device=device); v=masks[1]
    weight=torch.tensor(float((y[query]==0).sum()/max(1,(y[query]==1).sum())),device=device)
    loss=torch.nn.BCEWithLogitsLoss(pos_weight=weight)
    n,e=graph(context); nv,ev=graph(tr)
    best=-1; state=None
    for epoch in range(epochs):
        model.train();opt.zero_grad();l=loss(model(n,e,edges[:,q],x[q]),target[q]);l.backward();opt.step()
        model.eval()
        with torch.no_grad(): p=model(nv,ev,edges[:,v],x[v]).sigmoid().cpu().numpy()
        score=average_precision_score(y[va],p)
        if score>best: best=score;state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
    model.load_state_dict(state);model.eval();nt,et=graph(tr|va)
    with torch.no_grad():
        pv=model(nv,ev,edges[:,v],x[v]).sigmoid().cpu().numpy()
        pt=model(nt,et,edges[:,masks[2]],x[masks[2]]).sigmoid().cpu().numpy()
    return model,pv,pt

def sequences(rows,X,length=16):
    from itertools import groupby
    history=defaultdict(lambda:deque(maxlen=length-1))
    out=np.zeros((len(rows),length,X.shape[1]),dtype=np.float32)
    pad=np.ones((len(rows),length),dtype=bool)
    for _,group in groupby(range(len(rows)),key=lambda i:rows[i]['time']):
        batch=list(group)
        for i in batch:
            seq=list(history[rows[i]['sender']])+[X[i]]
            out[i,-len(seq):]=seq;pad[i,-len(seq):]=False
        for i in batch: history[rows[i]['sender']].append(X[i])
    return out,pad

def fit_sequence(rows,X,y,tr,va,te,epochs=15,device=None):
    device=device or ('cuda' if torch.cuda.is_available() else 'cpu')
    seq,pad=sequences(rows,X); model=SequenceClassifier(X.shape[1]).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=.001)
    loss=torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(float((y[tr]==0).sum()/max(1,(y[tr]==1).sum())),device=device))
    def batch(i):
        return torch.tensor(seq[i],device=device),torch.tensor(pad[i],device=device)
    def predict(mask):
        model.eval(); result=[]
        with torch.no_grad():
            for i in np.array_split(np.flatnonzero(mask),max(1,int(mask.sum()/256)+1)):
                a,b=batch(i);result.extend(model(a,b).sigmoid().cpu().numpy())
        return np.array(result)
    best=-1;state=None
    for _ in range(epochs):
        model.train()
        for i in np.array_split(np.random.permutation(np.flatnonzero(tr)),max(1,int(tr.sum()/256)+1)):
            a,b=batch(i);opt.zero_grad();l=loss(model(a,b),torch.tensor(y[i],dtype=torch.float32,device=device));l.backward();opt.step()
        score=average_precision_score(y[va],predict(va))
        if score>best:best=score;state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
    model.load_state_dict(state)
    return model,predict(va),predict(te)
