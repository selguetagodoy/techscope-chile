"""Exploratory spatial maximum likelihood, public CDI only. Requires NumPy, Shapely."""
import argparse,csv,json,math
import numpy as np
from shapely.geometry import shape
from shapely.ops import transform

Y="hogares_sin_internet_pct"
X=("hogares_rurales_pct","subtel_fixed_residential_per_100_censo_households_2026m09","ookla_mobile_download_mbps_2026q3")
T="ookla_mobile_tests_2026q3"
def val(r,k):
    try:return float(r[k])
    except (ValueError,TypeError,KeyError):return math.nan
def point(g):
    # Same equal-area cylindrical approximation as prior JS: largest polygon.
    a=transform(lambda x,y,z=None:(np.radians(x),np.sin(np.radians(y))),shape(g))
    if a.geom_type=="MultiPolygon":a=max(a.geoms,key=lambda p:p.area)
    p=a.centroid
    return [p.x,math.asin(max(-1,min(1,p.y)))]
def weights(p,k):
    p=np.asarray(p);dl=p[:,0,None]-p[None,:,0];dp=p[:,1,None]-p[None,:,1]
    d=np.sin(dp/2)**2+np.cos(p[:,1,None])*np.cos(p[None,:,1])*np.sin(dl/2)**2
    np.fill_diagonal(d,np.inf)
    a=np.zeros_like(d)
    for i,js in enumerate(np.argsort(d,axis=1,kind="stable")[:,:k]):a[i,js]=1
    a=np.maximum(a,a.T);degree=a.sum(1);w=a/degree[:,None]
    sym=a/np.sqrt(degree[:,None]*degree[None,:])
    return w,np.linalg.eigvalsh(sym)
def moran(e,w):
    z=e-e.mean();return float(z@(w@z)/(z@z))
def least(x,y):
    beta,_,rank,_=np.linalg.lstsq(x,y,rcond=None)
    if rank!=x.shape[1]:raise ValueError("rank deficient")
    return beta,y-x@beta
def model(y,x,w,eigs,kind):
    n=len(y);wy=w@y;wx=w@x
    def evaluate(t):
        yt=y-t*wy
        xt=x-t*wx if kind=="SEM" else x
        beta,e=least(xt,yt);s2=float(e@e/n)
        ll=float(np.log1p(-t*eigs).sum()-n/2*(math.log(2*math.pi*s2)+1))
        return ll,beta,e
    if kind=="OLS":t=0.
    else:
        # Restrict to common stable parameter range; profile search with grid and refinement.
        grid=np.linspace(-.98,.98,99);i=max(range(len(grid)),key=lambda i:evaluate(grid[i])[0])
        lo,hi=grid[max(0,i-1)],grid[min(len(grid)-1,i+1)]
        for _ in range(32):
            a=lo+(hi-lo)/3;b=hi-(hi-lo)/3
            if evaluate(a)[0]<evaluate(b)[0]:lo=a
            else:hi=b
        t=max([grid[i],lo,hi,(lo+hi)/2],key=lambda t:evaluate(t)[0])
    ll,b,e=evaluate(t);p=x.shape[1]+1+(kind!="OLS")
    return dict(model=kind,parameter=None if kind=="OLS" else float(t),log_likelihood=ll,aic=2*p-2*ll,innovation_moran=moran(e,w),innovation_rmse=float(np.sqrt(np.mean(e**2))),boundary_optimum=bool(kind!="OLS" and abs(t)>.979),coefficients=b.tolist())
def analyze(rows,geo):
    pts={str(f["properties"]["commune_code"]).zfill(5):point(f["geometry"]) for f in geo["features"]}
    code=lambda r:str(r["comuna"]).zfill(5)
    if len(set(map(code,rows)))!=len(rows):raise ValueError("duplicate communes")
    out=[]
    for threshold in (50,100,200):
        r=sorted([r for r in rows if code(r) in pts and all(math.isfinite(val(r,k)) for k in (Y,*X,T)) and val(r,T)>=threshold],key=code)
        y=np.array([val(a,Y) for a in r]);x=np.array([[val(a,k) for k in X] for a in r]);x=np.column_stack([np.ones(len(y)),(x-x.mean(0))/x.std(0)])
        for k in (4,6,8):
            w,eigs=weights([pts[code(a)] for a in r],k)
            models=[model(y,x,w,eigs,m) for m in ("OLS","SAR","SEM")]
            out.append(dict(threshold=threshold,k=k,n=len(y),raw_moran=moran(y,w),models=models))
    return dict(method="Gaussian profile ML; symmetric union kNN then row standardization; common sample per threshold; fixed stable search interval [-0.98,0.98]; AIC within same sample and weights; innovations, not prediction errors. No formal inference, independent implementation cross-check pending. Cross-period descriptive association only; SAR coefficients not marginal effects. No private RNC inputs.",predictors=list(X),outcome=Y,results=out)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("csv");p.add_argument("geo");a=p.parse_args()
    with open(a.csv,encoding="utf-8-sig",newline="") as f:r=list(csv.DictReader(f))
    with open(a.geo,encoding="utf8") as f:g=json.load(f)
    print(json.dumps(analyze(r,g),indent=2,allow_nan=False))
