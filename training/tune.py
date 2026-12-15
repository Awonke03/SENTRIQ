"""Offline tuning. Run from repository root."""
import numpy as np
import optuna
from sklearn.metrics import average_precision_score
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from catboost import CatBoostClassifier

def tune(X,y,V,z,trials=40,seed=42):
    ratio=float((y==0).sum()/max(1,(y==1).sum()))
    def build(t):
        kind=t.suggest_categorical('kind',['logistic','forest','extra','xgb','lgbm','cat'])
        if kind=='logistic': return LogisticRegression(C=t.suggest_float('C',1e-3,100,log=True),class_weight='balanced',max_iter=2000)
        depth=t.suggest_int('depth',3,10); n=t.suggest_int('trees',100,500)
        if kind in ('forest','extra'):
            return (RandomForestClassifier if kind=='forest' else ExtraTreesClassifier)(n_estimators=n,max_depth=depth,class_weight='balanced',n_jobs=-1,random_state=seed)
        lr=t.suggest_float('lr',.01,.2,log=True)
        if kind=='xgb': return XGBClassifier(n_estimators=n,max_depth=depth,learning_rate=lr,scale_pos_weight=ratio,random_state=seed,n_jobs=4)
        if kind=='lgbm': return LGBMClassifier(n_estimators=n,max_depth=depth,learning_rate=lr,scale_pos_weight=ratio,random_state=seed,verbosity=-1,n_jobs=4)
        return CatBoostClassifier(iterations=n,depth=depth,learning_rate=lr,scale_pos_weight=ratio,verbose=False,random_seed=seed,thread_count=4)
    def objective(t):
        m=build(t); m.fit(X,y)
        return average_precision_score(z,m.predict_proba(V)[:,1])
    study=optuna.create_study(direction='maximize',sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective,n_trials=trials)
    m=build(optuna.trial.FixedTrial(study.best_params)); m.fit(X,y)
    return m,study
