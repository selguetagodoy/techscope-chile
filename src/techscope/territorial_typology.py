"""Territorial typologies: exploratory, not official; complete cases only."""
from collections import Counter
from math import sqrt
from statistics import mean, stdev
from random import Random

VARIABLES=(
    ("union_pop","2025-06","5g",None,"5G poblacion estimada"),
    ("union_pop","2025-06","4g",None,"4G poblacion estimada"),
    ("no_internet","2024",None,None,"Hogares sin internet"),
    ("fixed_internet","2024",None,None,"Hogares con internet fijo"),
    ("mobile_dependence","2024",None,None,"Dependencia movil, proxy CDI"),
    ("download","2026Q3",None,"mobile","Descarga movil observada"),
    ("fixed_per_households","2026m09",None,None,"Conexiones residenciales por 100 hogares"),
    ("complementarity_pop","2025-06","5g",None,"Complementariedad poblacional 5G"),
)
def quantile(values,p):
    a=sorted(values);j=(len(a)-1)*p;i=int(j)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(j-i)
def dist(a,b):return sum((x-y)**2 for x,y in zip(a,b))
def kmeans(z,k,seed=20261204,starts=10):
    rng=Random(seed);best=None
    for _ in range(starts):
        centers=[z[rng.randrange(len(z))]]
        while len(centers)<k:
            w=[min(dist(x,c) for c in centers) for x in z]
            if not sum(w):raise ValueError("insufficient distinct observations")
            centers.append(z[rng.choices(range(len(z)),weights=w,k=1)[0]])
        for it in range(100):
            groups=[min(range(k),key=lambda j:dist(x,centers[j])) for x in z]
            if len(set(groups))!=k:break
            nextc=[tuple(mean(x[h] for x,g in zip(z,groups) if g==j) for h in range(len(z[0]))) for j in range(k)]
            if max(dist(a,b) for a,b in zip(centers,nextc))<1e-12:centers=nextc;break
            centers=nextc
        groups=[min(range(k),key=lambda j:dist(x,centers[j])) for x in z]
        if len(set(groups))!=k:continue
        loss=sum(dist(x,centers[g]) for x,g in zip(z,groups))
        if best is None or loss<best[0]:best=(loss,groups,centers)
    if best is None:raise ValueError("no nonempty partition")
    return best
def adjusted_rand(a,b):
    def c2(x):return x*(x-1)/2
    n=len(a);both=sum(c2(x) for x in Counter(zip(a,b)).values());sa=sum(c2(x) for x in Counter(a).values());sb=sum(c2(x) for x in Counter(b).values())
    expected=sa*sb/c2(n);den=(sa+sb)/2-expected
    return (both-expected)/den if den else None
def analyze(territories,facts):
    idx={(r["indicator"],r["period"],r["technology"],r["network"],r["cut"]):r["value"] for rows in facts.values() for r in rows if r["operator"] is None and r["value"] is not None}
    tests={(r["cut"]):r["value"] for r in facts["performance"] if r["indicator"]=="tests" and r["period"]=="2026Q3" and r["network"]=="mobile"}
    codes=[];matrix=[];missing=Counter()
    for c in sorted(territories):
        row=[idx.get((i,p,t,n,c)) for i,p,t,n,_ in VARIABLES]
        if (tests.get(c) or 0)<100:row[5]=None
        absent=[VARIABLES[i][0]+"/"+str(VARIABLES[i][2] or "") for i,v in enumerate(row) if v is None]
        if absent:missing.update(absent);continue
        codes.append(c);matrix.append(row)
    if len(codes)<30:raise ValueError("insufficient complete cases")
    means=[mean(a) for a in zip(*matrix)];sd=[stdev(a) for a in zip(*matrix)]
    if not all(sd):raise ValueError("constant variable")
    z=[tuple((v-m)/s for v,m,s in zip(row,means,sd)) for row in matrix]
    models={}
    for k in (3,4,5,6):
        loss,groups,centers=kmeans(z,k)
        models[k]=(loss,groups,centers)
    loss,groups,centers=models[4];_,again,_=kmeans(z,4,20261205)
    thresholds=[[(quantile(list(a),p),quantile(list(a),1-p)) for a in zip(*matrix)] for p in (.25,.20,.30)]
    def flags(r,q):
        low=lambda i:r[i]<=q[i][0]
        high=lambda i:r[i]>=q[i][1]
        return [name for name,yes in (
            ("consolidacion_digital",high(0) and low(2) and high(3)),
            ("despliegue_baja_adopcion",high(0) and high(2)),
            ("dependencia_movil",high(4) and low(3)),
            ("rezago_tecnologico",low(0) and low(1)),
            ("baja_diversidad_cobertura_proxy",low(7)),
            ("exclusion_multidimensional",high(2) and low(3) and low(5)),
        ) if yes]
    assignments=[]
    for c,r,g in zip(codes,matrix,groups):
        fs=[flags(r,q) for q in thresholds]
        assignments.append({"cut":c,"cluster":g+1,"hypotheses":fs[0],"threshold_stable":fs[0]==fs[1]==fs[2]})
    # IDs only, never semantic labels for clusters before interpretation.
    return {"n":len(codes),"universe":len(territories),"excluded":len(territories)-len(codes),"missing_by_variable":dict(missing),"variables":[v[4] for v in VARIABLES],"periods":[v[1] for v in VARIABLES],"minimum_ookla_tests":100,"method":"complete cases; standardized Euclidean k-means++; 10 starts; fixed seed; descriptive hypotheses Q25/Q75; not causal or official","k":4,"k_candidates":[{"k":k,"inertia":v[0],"sizes":dict(Counter(g+1 for g in v[1]))} for k,v in models.items()],"seed_stability_ari":adjusted_rand(groups,again),"centers":[{"cluster":i+1,"n":groups.count(i),"z_scores":list(c)} for i,c in enumerate(centers)],"hypothesis_counts":dict(Counter(h for x in assignments for h in x["hypotheses"])),"threshold_stable":sum(x["threshold_stable"] for x in assignments),"assignments":assignments,"publication":"review_required"}
