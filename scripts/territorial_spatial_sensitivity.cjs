/* node scripts/territorial_spatial_sensitivity.cjs <CDI.csv> <communes.geojson> */
function cappedGraph(points,k,cap,spatial){
 const full=spatial.knn(points,k);
 const filtered=full.map((ns,i)=>ns.filter(j=>spatial.km(points[i],points[j])<=cap));
 const retained=filtered.map((ns,i)=>ns.length?i:null).filter(i=>i!==null);
 const index=new Map(retained.map((i,j)=>[i,j]));
 const neighbors=retained.map(i=>filtered[i].map(j=>index.get(j)));
 if(neighbors.some(ns=>!ns.length||ns.some(j=>j===undefined)))throw Error("invalid induced graph");
 return {retained,neighbors,isolates:points.length-retained.length};
}
function sensitivity(rows,geo,spatial){
 const pts=new Map(geo.features.map(f=>[String(f.properties.commune_code).padStart(5,"0"),spatial.centroid(f)]));
 const fields=[["no_internet","hogares_sin_internet_pct",0],["rural_households","hogares_rurales_pct",0],["fixed_internet","hogares_con_internet_fija_pct",0],["mobile_download_q3_min50","ookla_mobile_download_mbps_2026q3",50],["mobile_download_q3_min100","ookla_mobile_download_mbps_2026q3",100]];
 const num=x=>x==null||String(x).trim()===""?null:Number.isFinite(+x)?+x:null;
 const result=[];
 for(const [id,field,min] of fields){
 const r=rows.map(x=>({cut:String(x.comuna).padStart(5,"0"),v:num(x[field]),tests:num(x.ookla_mobile_tests_2026q3)})).filter(x=>pts.has(x.cut)&&x.v!==null&&(!min||x.tests!==null&&x.tests>=min)).sort((a,b)=>a.cut.localeCompare(b.cut));
 const points=r.map(x=>pts.get(x.cut));
 for(const cap of [100,200,500]){
 const g=cappedGraph(points,6,cap,spatial);
 const v=g.retained.map(i=>r[i].v);
 const m=spatial.moran(v,g.neighbors,{permutations:999,seed:20261206,local:false});
 const distances=g.neighbors.flatMap((ns,i)=>ns.map(j=>spatial.km(points[g.retained[i]],points[g.retained[j]])));
 result.push({indicator:id,k:6,cap_km:cap,n:m.n,excluded_without_observation_or_geometry:rows.length-r.length,excluded_isolates:g.isolates,I:m.I,expected:m.expected,p:m.p,max_edge_km:Math.max(...distances),degree_min:Math.min(...g.neighbors.map(x=>x.length))});
 }}
 return {method:"Symmetric 6-nearest graph built on observed cases, links above cap removed in both directions, newly isolated cases explicitly excluded, remaining links row-standardized. 999 two-sided global permutations. No local significance estimated. Compare with uncapped graph; distance caps are sensitivity specifications, not an administrative adjacency definition.",results:result};
}
module.exports={cappedGraph,sensitivity};
if(require.main===module){const fs=require("fs"),spatial=require("./territorial_spatial_statistics.cjs"),{parseCSV}=require("./audit_cdi_denominators.cjs");const [csv,geo]=process.argv.slice(2);if(!csv||!geo)throw Error("CSV and GeoJSON paths required");console.log(JSON.stringify(sensitivity(parseCSV(fs.readFileSync(csv,"utf8").replace(/^\uFEFF/,"")),JSON.parse(fs.readFileSync(geo,"utf8")),spatial),null,2));}
