import json, math
from pathlib import Path
from ml_features import FEATURES, features
def load_model():
    p=Path(__file__).parent/'models'/'model.json'
    if not p.exists(): return None
    m=json.loads(p.read_text())
    if m['features']!=FEATURES: raise ValueError('Model schema mismatch')
    return m
def predict(m,x):
    z=m['intercept']+sum(w*(v-u)/s for w,v,u,s in zip(m['coef'],x,m['mean'],m['scale']))
    return 1/(1+math.exp(-max(-700,min(700,z))))
def attach(data):
    m=load_model()
    data['model']={'status':'untrained'} if m is None else {'status':'trained','metrics':m['metrics'],'threshold':m['threshold'],'dataset':m['dataset'],'validation':m['validation']}
    if m:
        for r,x in features(data['transactions']):
            p=predict(m,x); r['model_score']=p; r['model_alert']=p>=m['threshold']
    return data
