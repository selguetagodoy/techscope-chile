"""Research-only PCA, multiple regression, and sensitivity. Standard library."""
from math import sqrt,atan2,cos,sin
from statistics import mean,stdev,median
from .territorial_typology import VARIABLES,kmeans,adjusted_rand,quantile

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def transpose(a):return list(zip(*a))
def matvec(a,b):return [dot(x,b) for x in a]
def eigen(a):
    """Symmetric Jacobi eigensystem; convergence and orthogonality checked."""
    n=len(a);orig=[list(x) for x in a];a=[list(x) for x in a]
    v=[[float(i==j) for j in range(n)] for i in range(n)]
    for _ in range(100*n*n):
        p,q=max(((i,j) for i in range(n) for j in range(i+1,n)),key=lambda z:abs(a[z[0]][z[1]]))
        if abs(a[p][q])<1e-12:break
        t=.5*atan2(2*a[p][q],a[q][q]-a[p][p]);c,s=cos(t),sin(t)
        app,aqq,apq=a[p][p],a[q][q],a[p][q]
        for j in range(n):
            if j in (p,q):continue
            x,y=a[p][j],a[q][j];a[p][j]=a[j][p]=c*x-s*y;a[q][j]=a[j][q]=s*x+c*y
        a[p][p]=c*c*app-2*s*c*apq+s*s*aqq;a[q][q]=s*s*app+2*s*c*apq+c*c*aqq;a[p][q]=a[q][p]=0
        for j in range(n):
            x,y=v[j][p],v[j][q];v[j][p]=c*x-s*y;v[j][q]=s*x+c*y
    else:raise ArithmeticError("Jacobi did not converge")
    out=[]
    for j in sorted(range(n),key=lambda j:a[j][j],reverse=True):
        vec=[v[i][j] for i in range(n)]
        if vec[max(range(n),key=lambda i:abs(vec[i]))]<0:vec=[-x for x in vec]
        val=a[j][j]
        assert max(abs(x-val*y) for x,y in zip(matvec(orig,vec),vec))<1e-8
        assert val>-1e-9
        out.append((max(0,val),vec))
    assert max(abs(dot(x[1],y[1])-float(i==j)) for i,x in enumerate(out) for j,y in enumerate(out))<1e-8
    return out

def ols(x,y):
    """Modified Gram-Schmidt QR with reorthogonalization. No silent singular fit."""
    cols=[list(c) for c in transpose(x)];n=len(y);p=len(cols);q=[];r=[[0.]*p for _ in range(p)]
    for j,col in enumerate(cols):
        w=col[:]
        for _ in range(2):
            for i,qi in enumerate(q):
                a=dot(qi,w);r[i][j]+=a;w=[u-a*v for u,v in zip(w,qi)]
        r[j][j]=sqrt(dot(w,w))
        if r[j][j]<1e-10*sqrt(dot(col,col)):raise ValueError("rank-deficient predictors")
        q.append([u/r[j][j] for u in w])
    beta=[0.]*p;qty=[dot(qi,y) for qi in q]
    for i in range(p-1,-1,-1):beta[i]=(qty[i]-sum(r[i][j]*beta[j] for j in range(i+1,p)))/r[i][i]
    fitted=matvec(x,beta);res=[a-b for a,b in zip(y,fitted)]
    sse=dot(res,res);sst=sum((v-mean(y))**2 for v in y)
    if sst<=0:raise ValueError("constant outcome")
    assert max(abs(dot(c,res)) for c in cols)<1e-6
    r2=1-sse/sst
    return beta,fitted,res,r2,1-(1-r2)*(n-1)/(n-p),sqrt(sse/(n-p))

def advanced(territories,facts,base):
    idx={(r["indicator"],r["period"],r["technology"],r["network"],r["cut"]):r["value"] for rows in facts.values() for r in rows if r["operator"] is None and r["value"] is not None}
    codes=sorted(a["cut"] for a in base["assignments"]);mat=[[idx[i,p,t,n,c] for i,p,t,n,_ in VARIABLES] for c in codes]
    cols=transpose(mat);mu=[mean(c) for c in cols];sd=[stdev(c) for c in cols]
    z=[[(x-m)/s for x,m,s in zip(r,mu,sd)] for r in mat]
    zc=transpose(z);n=len(z)
    eig=eigen([[dot(a,b)/(n-1) for b in zc] for a in zc])
    total=sum(v for v,_ in eig);assert abs(total-len(VARIABLES))<1e-8
    pca=[{"component":i+1,"eigenvalue":val,"explained_pct":100*val/total,"loadings":[v*sqrt(val) for v in vec]} for i,(val,vec) in enumerate(eig)]
    points=[{"cut":c,"pc1":dot(row,eig[0][1]),"pc2":dot(row,eig[1][1])} for c,row in zip(codes,z)]
    # Outcome fixed to no-internet 2024; avoid near-complement fixed internet and mobile dependence.
    # Later predictors are cross-period descriptive associations, not temporal predictors.
    pred=[0,1,5,6,7];yi=2;x=[[1.]+[row[i] for i in pred] for row in z];y=[row[yi] for row in z]
    beta,fit,res,r2,adj,rmse=ols(x,y)
    vif=[]
    for j,i in enumerate(pred):
        other=[[1.]+[r[k] for k in pred if k!=i] for r in z]
        rr=ols(other,[r[i] for r in z])[3];vif.append(1/(1-rr) if rr<1-1e-12 else None)
    # Robust scaling: median/IQR, no imputation; near-zero IQR variables use SD fallback, reported.
    med=[median(c) for c in cols];iqr=[quantile(c,.75)-quantile(c,.25) for c in cols]
    fallback=[i for i,s in enumerate(iqr) if s<=1e-12]
    robust=[[(v-m)/(s if s>1e-12 else sd[i]) for i,(v,m,s) in enumerate(zip(row,med,iqr))] for row in mat]
    _,grp,_=kmeans(robust,4);ref={a["cut"]:a["cluster"] for a in base["assignments"]}
    return {"n":n,"publication":"review_required","labels":base["variables"],"pca":pca,"scores":points,"regression":{"outcome":base["variables"][yi],"predictors":[{"label":base["variables"][i],"beta":beta[j+1],"vif":vif[j]} for j,i in enumerate(pred)],"intercept":beta[0],"r2":r2,"adjusted_r2":adj,"residual_sd":rmse,"residuals":[{"cut":c,"fitted":f,"residual":e} for c,f,e in zip(codes,fit,res)],"method":"standardized cross-period OLS, descriptive only; no causal, temporal prediction or independent-error inference; outcome-related household variables excluded to reduce mechanical associations"},"robust_scaling":{"ari":adjusted_rand([ref[c] for c in codes],grp),"sd_fallback":[base["variables"][i] for i in fallback]}}
