/* node scripts/territorial_spatial_statistics.cjs <CDI master.csv> <communes.geojson> [--local]
   Default output excludes commune-level local assignments. Research diagnostics only. */
function centroid(feature){
 const g=feature.geometry,polys=g.type==="Polygon"?[g.coordinates]:g.type==="MultiPolygon"?g.coordinates:null;
 if(!polys)throw Error("unsupported geometry");
 const rad=Math.PI/180;
 function ring(r){let a=0,x=0,y=0;for(let i=0;i<r.length-1;i++){const [l1,b1]=r[i],[l2,b2]=r[i+1],u=l1*rad,v=Math.sin(b1*rad),w=l2*rad,z=Math.sin(b2*rad),c=u*z-w*v;a+=c;x+=(u+w)*c;y+=(v+z)*c;}if(Math.abs(a)<1e-20)return {a:0,x:0,y:0};return {a:Math.abs(a)/2,x:x/(3*a),y:y/(3*a)};}
 const parts=polys.map(p=>{const o=ring(p[0]);let a=o.a,x=o.x*a,y=o.y*a;for(const h of p.slice(1)){const v=ring(h);a-=v.a;x-=v.a*v.x;y-=v.a*v.y;}return {a,x:x/a,y:y/a};}).filter(p=>p.a>0&&Number.isFinite(p.x)&&Number.isFinite(p.y));
 if(!parts.length)throw Error("empty geometry");
 const p=parts.sort((a,b)=>b.a-a.a)[0];return [p.x/rad,Math.asin(Math.max(-1,Math.min(1,p.y)))/rad];
}
function km(a,b){const r=Math.PI/180,dl=(b[0]-a[0])*r,dp=(b[1]-a[1])*r,h=Math.sin(dp/2)**2+Math.cos(a[1]*r)*Math.cos(b[1]*r)*Math.sin(dl/2)**2;return 6371.0088*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))));}
function knn(points,k){
 if(!Number.isInteger(k)||k<1||k>=points.length)throw Error("invalid k");
 const sets=points.map((p,i)=>new Set(points.map((q,j)=>[j,km(p,q)]).filter(([j])=>j!==i).sort((a,b)=>a[1]-b[1]||a[0]-b[0]).slice(0,k).map(x=>x[0])));
 for(let i=0;i<sets.length;i++)for(const j of sets[i])sets[j].add(i);
 return sets.map(s=>[...s].sort((a,b)=>a-b));
}
function rng(seed){let x=seed>>>0;return ()=>{x=(Math.imul(1664525,x)+1013904223)>>>0;return x/4294967296;};}
function moran(values,neighbors,{permutations=999,seed=20261206,local=true}={}){
 const n=values.length;if(n<3||neighbors.length!==n||!values.every(Number.isFinite)||!Number.isInteger(permutations)||permutations<1)throw Error("invalid sample");
 for(let i=0;i<n;i++){const ns=neighbors[i];if(!ns.length||new Set(ns).size!==ns.length||ns.some(j=>j===i||!Number.isInteger(j)||j<0||j>=n))throw Error("invalid weights");}
 const mean=values.reduce((s,x)=>s+x,0)/n,z=values.map(x=>x-mean),ss=z.reduce((s,x)=>s+x*x,0);if(!ss)throw Error("constant variable");
 const lag=(a,i)=>neighbors[i].reduce((s,j)=>s+a[j],0)/neighbors[i].length;
 const stat=a=>a.reduce((s,x,i)=>s+x*lag(a,i),0)/ss;
 const observed=stat(z),expected=-1/(n-1),random=rng(seed),sim=[];
 for(let p=0;p<permutations;p++){const a=z.slice();for(let i=n-1;i>0;i--){const j=Math.floor(random()*(i+1));[a[i],a[j]]=[a[j],a[i]];}sim.push(stat(a));}
 const globalP=(1+sim.filter(x=>Math.abs(x-expected)>=Math.abs(observed-expected)-1e-12).length)/(permutations+1);
 let locals=[];
 if(local){
 const m2=ss/n;
 for(let i=0;i<n;i++){
  const zi=z[i],l=lag(z,i),obs=zi*l/m2,ex=-zi*zi/(m2*(n-1)),indices=Array.from({length:n},(_,j)=>j).filter(j=>j!==i),k=neighbors[i].length;let extreme=0;
  for(let p=0;p<permutations;p++){const a=indices.slice();let s=0;for(let h=0;h<k;h++){const j=h+Math.floor(random()*(a.length-h));[a[h],a[j]]=[a[j],a[h]];s+=z[a[h]];}const v=zi*s/(k*m2);if(Math.abs(v-ex)>=Math.abs(obs-ex)-1e-12)extreme++;}
  locals.push({index:i,I:obs,p:(extreme+1)/(permutations+1),quadrant:zi>0&&l>0?"HH":zi<0&&l<0?"LL":zi>0&&l<0?"HL":zi<0&&l>0?"LH":"zero"});
 }
 let prev=1;const ordered=[...locals].sort((a,b)=>a.p-b.p);for(let i=n-1;i>=0;i--){prev=Math.min(prev,ordered[i].p*n/(i+1));ordered[i].q=prev;}
 }
 return {n,I:observed,expected,p:globalP,permutations,seed,local:locals,local_summary:local?Object.fromEntries(["HH","LL","HL","LH"].map(k=>[k,locals.filter(x=>x.q<=.05&&x.quadrant===k).length])):null};
}
function parseCSV(t){const rows=[];let row=[],field="",q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c==='"'&&t[i+1]==='"'){field+='"';i++;}else if(c==='"')q=false;else field+=c;}else if(c==='"'&&field==="")q=true;else if(c===','){row.push(field);field="";}else if(c==='\n'){row.push(field.replace(/\r$/,""));rows.push(row);row=[];field="";}else field+=c;}if(q)throw Error("CSV quote");if(field||row.length){row.push(field);rows.push(row);}const h=rows.shift();return rows.filter(r=>r.some(Boolean)).map(r=>{if(r.length!==h.length)throw Error("CSV width");return Object.fromEntries(h.map((v,i)=>[v,r[i]]));});}
function analyze(csv,geo,{permutations=999,local=true}={}){
 const pts=new Map();for(const f of geo.features){const c=String(f.properties.commune_code).padStart(5,"0");if(pts.has(c))throw Error("duplicate geometry");pts.set(c,centroid(f));}
 const num=x=>x==null||String(x).trim()===""?null:Number.isFinite(+x)?+x:null;
 const rows=parseCSV(csv).sort((a,b)=>String(a.comuna).padStart(5,"0").localeCompare(String(b.comuna).padStart(5,"0")));if(new Set(rows.map(r=>r.comuna)).size!==rows.length)throw Error("duplicate commune");
 const specs=[["no_internet","hogares_sin_internet_pct",0],["rural_households","hogares_rurales_pct",0],["fixed_internet","hogares_con_internet_fija_pct",0],["mobile_download_q3_min50","ookla_mobile_download_mbps_2026q3",50],["mobile_download_q3_min100","ookla_mobile_download_mbps_2026q3",100]];
 const output=[];
 for(const [id,field,minimum] of specs){const valid=rows.map(r=>({cut:String(r.comuna).padStart(5,"0"),v:num(r[field]),tests:num(r.ookla_mobile_tests_2026q3)})).filter(r=>pts.has(r.cut)&&r.v!==null&&(!minimum||r.tests!==null&&r.tests>=minimum));
 const points=valid.map(r=>pts.get(r.cut)),values=valid.map(r=>r.v);
 for(const k of [4,6,8]){const neighbors=knn(points,k),a=moran(values,neighbors,{permutations,seed:20261206,local:local&&k===6});const distances=neighbors.flatMap((ns,i)=>ns.map(j=>km(points[i],points[j]))).sort((a,b)=>a-b);
 output.push({indicator:id,k,n:a.n,excluded:rows.length-a.n,I:a.I,expected:a.expected,p:a.p,permutations:a.permutations,local_summary:a.local_summary,degree_min:Math.min(...neighbors.map(n=>n.length)),degree_max:Math.max(...neighbors.map(n=>n.length)),distance_median_km:distances[Math.floor(distances.length/2)],distance_max_km:distances.at(-1),local:a.local.map(x=>({...x,cut:valid[x.index].cut}))});}
 }
 return {geometries:pts.size,communes:rows.length,method:"Approximate spherical cylindrical equal-area centroid of largest polygon (subtract holes); haversine distances; symmetric union k-nearest neighbors then row standardization; observed-subset weights recomputed; fixed-seed two-sided permutation tests centered on randomization expectation; local conditional randomization with BH adjusted q within each k=6 indicator. Geographic proximity, NOT administrative contiguity. Island distances may be large. Local q exploratory, spatial dependence may affect FDR control; cross-indicator multiplicity not adjusted.",results:output};
}
module.exports={centroid,km,knn,moran,analyze};
if(require.main===module){const fs=require("fs");const [csv,geo]=process.argv.slice(2);if(!csv||!geo)throw Error("CSV and GeoJSON paths required");const result=analyze(fs.readFileSync(csv,"utf8").replace(/^\uFEFF/,""),JSON.parse(fs.readFileSync(geo,"utf8")));if(!process.argv.includes("--local"))result.results=result.results.map(({local,...x})=>x);console.log(JSON.stringify(result,null,2));}
