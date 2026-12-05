"""Clustering diagnostics without heavyweight runtime dependencies."""
from math import sqrt
from statistics import mean,stdev
from .territorial_typology import dist,kmeans,adjusted_rand,VARIABLES

def scores(z,groups,centers):
    k=len(centers);n=len(z);members=[[i for i,g in enumerate(groups) if g==j] for j in range(k)]
    distances=[[sqrt(dist(a,b)) for b in z] for a in z]
    sil=[]
    for i,g in enumerate(groups):
        own=members[g]
        if len(own)==1:sil.append(0.);continue
        a=sum(distances[i][j] for j in own)/(len(own)-1)
        b=min(mean(distances[i][j] for j in other) for h,other in enumerate(members) if h!=g)
        sil.append((b-a)/max(a,b) if max(a,b) else 0.)
    within=sum(dist(x,centers[g]) for x,g in zip(z,groups))
    grand=tuple(mean(a) for a in zip(*z))
    between=sum(len(members[j])*dist(c,grand) for j,c in enumerate(centers))
    scatter=[mean(sqrt(dist(z[i],centers[j])) for i in members[j]) for j in range(k)]
    db=mean(max((scatter[i]+scatter[j])/sqrt(dist(centers[i],centers[j])) for j in range(k) if i!=j) for i in range(k))
    return {"silhouette":mean(sil),"davies_bouldin":db,"calinski_harabasz":(between/(k-1))/(within/(n-k)) if within else None}

def pearson(a,b):
    ma,mb=mean(a),mean(b);da=[x-ma for x in a];db=[x-mb for x in b]
    den=sqrt(sum(x*x for x in da)*sum(x*x for x in db))
    return sum(x*y for x,y in zip(da,db))/den if den else None
def ranks(a):
    out=[0.]*len(a);order=sorted(range(len(a)),key=a.__getitem__);i=0
    while i<len(a):
        j=i+1
        while j<len(a) and a[order[i]]==a[order[j]]:j+=1
        for h in order[i:j]:out[h]=(i+j+1)/2
        i=j
    return out
def ward(z,k):
    # Deterministic Ward minimum-variance agglomeration.
    import heapq
    active={i:(1,x,[i]) for i,x in enumerate(z)}
    def cost(a,b):return a[0]*b[0]/(a[0]+b[0])*dist(a[1],b[1])
    heap=[(cost(active[i],active[j]),i,j) for i in active for j in range(i+1,len(z))]
    heapq.heapify(heap);uid=len(z)
    while len(active)>k:
        _,i,j=heapq.heappop(heap)
        if i not in active or j not in active:continue
        ni,ci,mi=active.pop(i);nj,cj,mj=active.pop(j);n=ni+nj
        merged=(n,tuple((ni*x+nj*y)/n for x,y in zip(ci,cj)),mi+mj)
        for h,g in active.items():heapq.heappush(heap,(cost(g,merged),h,uid))
        active[uid]=merged;uid+=1
    groups=[0]*len(z);centers=[]
    for g,(_,c,members) in enumerate(active.values()):
        centers.append(c)
        for i in members:groups[i]=g
    return groups,centers
def diagnostics(territories,facts,base):
    idx={(r["indicator"],r["period"],r["technology"],r["network"],r["cut"]):r["value"] for rows in facts.values() for r in rows if r["operator"] is None and r["value"] is not None}
    tests={r["cut"]:r["value"] for r in facts["performance"] if r["indicator"]=="tests" and r["period"]=="2026Q3" and r["network"]=="mobile"}
    candidates={}
    for c in sorted(territories):
        vals=[idx.get((i,p,t,n,c)) for i,p,t,n,_ in VARIABLES]
        if None not in vals:candidates[c]=vals
    def fit(threshold):
        codes=[c for c in candidates if (tests.get(c) or 0)>=threshold];matrix=[candidates[c] for c in codes]
        mu=[mean(v) for v in zip(*matrix)];sd=[stdev(v) for v in zip(*matrix)]
        z=[tuple((v-m)/s for v,m,s in zip(r,mu,sd)) for r in matrix]
        return codes,matrix,z
    codes,mat,z=fit(100)
    reference={a["cut"]:a["cluster"] for a in base["assignments"]}
    result={"n":len(codes),"labels":base["variables"],"publication":"review_required","method":"complete case national descriptive comparison; standardized Euclidean distance; Ward minimum variance"}
    cols=list(zip(*mat));ranked=[ranks(a) for a in cols]
    result["pearson"]=[[pearson(a,b) for b in cols] for a in cols]
    result["spearman"]=[[pearson(a,b) for b in ranked] for a in ranked]
    # Refit for each k, validate alternative seeds separately from threshold comparisons.
    result["k_diagnostics"]=[]
    for k in (3,4,5,6):
        _,g,c=kmeans(z,k);result["k_diagnostics"].append({"k":k,**scores(z,g,c)})
    g,c=ward(z,4)
    result["ward"]={**scores(z,g,c),"ari_against_kmeans":adjusted_rand([reference[x] for x in codes],g)}
    result["thresholds"]=[]
    for threshold in (30,50,100,200):
        codes2,_,z2=fit(threshold);_,g,c=kmeans(z2,4)
        overlap=[(reference[x],y) for x,y in zip(codes2,g) if x in reference]
        result["thresholds"].append({"minimum_tests":threshold,"n":len(codes2),"excluded":len(territories)-len(codes2),"overlap_n":len(overlap),"ari_against_100":adjusted_rand(*zip(*overlap)),**scores(z2,g,c)})
    return result
