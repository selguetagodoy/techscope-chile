"""Public CDI-only leave-one-region-out OLS validation; no RNC or assignments."""
import argparse,csv,json,math
from collections import defaultdict
import numpy as np

Y="hogares_sin_internet_pct"
R="hogares_rurales_pct"
F="hogares_con_internet_fija_pct"
S="ookla_mobile_download_mbps_2026q3"
T="ookla_mobile_tests_2026q3"
def value(r,k):
    try: return float(r[k])
    except (ValueError,TypeError,KeyError): return math.nan
def fit(x,y,xt):
    mu=x.mean(axis=0); sd=x.std(axis=0)
    if np.any(sd==0): raise ValueError("constant predictor")
    a=np.column_stack([np.ones(len(x)),(x-mu)/sd])
    b=np.column_stack([np.ones(len(xt)),(xt-mu)/sd])
    beta,_,rank,_=np.linalg.lstsq(a,y,rcond=None)
    if rank!=a.shape[1]: raise ValueError("rank deficient")
    return b@beta
def evaluate(rows):
    codes=[str(r["comuna"]).zfill(5) for r in rows]
    if len(set(codes))!=len(codes): raise ValueError("duplicate communes")
    out=[]
    for threshold in (30,50,100,200):
        selected=[(c,r) for c,r in zip(codes,rows) if all(math.isfinite(value(r,k)) for k in (Y,R,F,S,T)) and value(r,T)>=threshold]
        region=np.array([c[:2] for c,r in selected])
        y=np.array([value(r,Y) for c,r in selected])
        for fields in ((R,),(R,S),(R,F),(R,F,S)):
            x=np.array([[value(r,k) for k in fields] for c,r in selected]);pred=np.empty(len(y));baseline=np.empty(len(y));folds=[]
            for reg in sorted(set(region)):
                test=region==reg;train=~test
                pred[test]=fit(x[train],y[train],x[test]);baseline[test]=y[train].mean()
                folds.append(int(test.sum()))
            err=y-pred; mse=float(np.mean(err**2));base=float(np.mean((y-baseline)**2))
            out.append(dict(threshold=threshold,predictors=fields,n=len(y),regions=len(folds),fold_min=min(folds),fold_max=max(folds),rmse=math.sqrt(mse),mae=float(np.mean(abs(err))),skill_vs_training_mean=1-mse/base))
    return {"method":"Leave-one-region-out, unweighted commune estimand, scaling and mean baseline fitted on training folds only; same complete-case sample across nested models. Cross-period descriptive geographic transfer, not prospective prediction. Fixed internet is compositionally related to outcome; regional boundaries do not guarantee separation from nearby training communes.", "results":out}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("csv");a=p.parse_args()
    with open(a.csv,encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    print(json.dumps(evaluate(rows),indent=2,allow_nan=False))
