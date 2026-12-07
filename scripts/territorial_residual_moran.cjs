/* Public CDI-only residual spatial diagnostic. No RNC or local assignments. */
const {centroid,knn,moran}=require("./territorial_spatial_statistics.cjs");
function ols(y,x){
 const n=y.length,p=x[0].length+1;
 if(n<=p||x.length!==n||!y.every(Number.isFinite)||x.some(r=>r.length!==p-1||!r.every(Number.isFinite)))throw Error("invalid design");
 const cols=[Array(n).fill(1),...x[0].map((_,j)=>x.map(r=>r[j]))],q=[];
 const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
 for(const c of cols){let v=c.slice();for(let pass=0;pass<2;pass++)for(const u of q){const d=dot(v,u);v=v.map((a,i)=>a-d*u[i]);}const norm=Math.sqrt(dot(v,v));if(norm<1e-10*Math.sqrt(dot(c,c)))throw Error("rank deficient");q.push(v.map(a=>a/norm));}
 const fitted=Array(n).fill(0);for(const u of q){const d=dot(y,u);u.forEach((v,i)=>fitted[i]+=d*v);}
 const residuals=y.map((v,i)=>v-fitted[i]),avg=y.reduce((a,b)=>a+b,0)/n,sse=dot(residuals,residuals),sst=y.reduce((s,v)=>s+(v-avg)**2,0);
 if(!sst||sse<1e-20*sst)throw Error("degenerate residual variance");
 return {residuals,r2:1-sse/sst,adjusted_r2:1-(sse/(n-p))/(sst/(n-1)),n,p};
}
function diagnose(rows,geo,{permutations=999}={}){
 const pts=new Map();for(const f of geo.features){const k=String(f.properties.commune_code).padStart(5,"0");if(pts.has(k))throw Error("duplicate geometry");pts.set(k,centroid(f));}
 const code=r=>String(r.comuna).padStart(5,"0"),num=v=>v==null||String(v).trim()===""?NaN:Number(v);
 if(new Set(rows.map(code)).size!==rows.length)throw Error("duplicate commune");
 const outcome="hogares_sin_internet_pct",base=["hogares_rurales_pct","hogares_con_internet_fija_pct"],speed="ookla_mobile_download_mbps_2026q3",tests="ookla_mobile_tests_2026q3";
 const results=[];
 for(const threshold of [30,50,100,200]){
 const sample=rows.filter(r=>pts.has(code(r))&&[outcome,...base,speed,tests].every(f=>Number.isFinite(num(r[f])))&&num(r[tests])>=threshold).sort((a,b)=>code(a).localeCompare(code(b)));
 const y=sample.map(r=>num(r[outcome])),points=sample.map(r=>pts.get(code(r)));
 for(const predictors of [base,[...base,speed]]){
 const fit=ols(y,sample.map(r=>predictors.map(f=>num(r[f]))));
 for(const k of [4,6,8]){const w=knn(points,k),raw=moran(y,w,{permutations,local:false}),res=moran(fit.residuals,w,{permutations,local:false});results.push({threshold,predictors,k,n:fit.n,excluded:rows.length-fit.n,r2:fit.r2,adjusted_r2:fit.adjusted_r2,raw_I:raw.I,residual_I:res.I,residual_permutation_p_exploratory:res.p});}
 }}
 return {method:"OLS projection via reorthogonalized Gram-Schmidt; same complete-case sample for nested models and raw Moran; residual shuffle p is exploratory, not calibrated regression-residual inference; no causal claim. Fixed internet and no internet are compositionally related. No RNC inputs or commune-level output.",permutations,results};
}
module.exports={ols,diagnose};
if(require.main===module){
 const fs=require("node:fs"),[csv,geo]=process.argv.slice(2);
 if(!csv||!geo)throw Error("CSV and GeoJSON required");
 const parse=t=>{let rows=[],r=[],v="",q=false;for(let i=0;i<t.length;i++){let c=t[i];if(q){if(c==='"'&&t[i+1]==='"'){v+='"';i++;}else if(c==='"')q=false;else v+=c;}else if(c==='"'&&!v)q=true;else if(c===','){r.push(v);v="";}else if(c==='\n'){r.push(v.replace(/\r$/,""));rows.push(r);r=[];v="";}else v+=c;}if(q)throw Error("unclosed quote");if(r.length||v){r.push(v.replace(/\r$/,""));rows.push(r);}const h=rows.shift();return rows.filter(r=>r.some(Boolean)).map(r=>{if(r.length!==h.length)throw Error("CSV width");return Object.fromEntries(h.map((k,i)=>[k,r[i]]));});};
 console.log(JSON.stringify(diagnose(parse(fs.readFileSync(csv,"utf8").replace(/^\uFEFF/,"")),JSON.parse(fs.readFileSync(geo,"utf8"))),null,2));
}
