/* Audit pinned CDI source: node scripts/audit_cdi_denominators.cjs <csv> */
function parseCSV(t){
 const rows=[];let row=[],field="",quoted=false;
 for(let i=0;i<t.length;i++){const c=t[i];if(quoted){if(c==='"'&&t[i+1]==='"'){field+='"';i++;}else if(c==='"')quoted=false;else field+=c;}else if(c==='"'&&field==="")quoted=true;else if(c===','){row.push(field);field="";}else if(c==='\n'){row.push(field.replace(/\r$/,""));rows.push(row);row=[];field="";}else field+=c;}
 if(quoted)throw Error("unclosed CSV quote");if(field||row.length){row.push(field);rows.push(row);}
 const header=rows.shift();if(new Set(header).size!==header.length)throw Error("duplicate header");
 return rows.filter(r=>r.some(Boolean)).map(r=>{if(r.length!==header.length)throw Error("CSV width");return Object.fromEntries(header.map((h,i)=>[h,r[i]]));});
}
function audit(rows){
 const num=x=>x==null||String(x).trim()===""?null:Number.isFinite(Number(x))?Number(x):null;
 const cut=x=>String(x).padStart(5,"0");
 const sum=a=>a.reduce((s,x)=>s+x,0);
 const mean=a=>a.length?sum(a)/a.length:null;
 if(new Set(rows.map(r=>cut(r.comuna))).size!==rows.length)throw Error("duplicate CUT");
 const rules=[
 ["no_internet","hogares_sin_internet_pct","hogares_sin_internet_n","hogares_validos_internet"],
 ["mobile_dependence","hogares_trampa_movil_pct","hogares_trampa_movil_n","hogares_validos_internet"],
 ["fixed_internet","hogares_con_internet_fija_pct","hogares_con_internet_fija_n","hogares_total"],
 ["mobile_internet","hogares_con_internet_movil_pct","hogares_con_internet_movil_n","hogares_total"],
 ["computer","hogares_con_computador_pct","hogares_con_computador_n","hogares_total"],
 ["rural_households","hogares_rurales_pct","hogares_rurales_n","hogares_total"],
 ["urban_households","hogares_urbanos_pct","hogares_urbanos_n","hogares_total"],
 ...["2026m03","2026m06","2026m09"].map(p=>["fixed_per_households_"+p,"subtel_fixed_residential_per_100_censo_households_"+p,"subtel_fixed_connections_residential_"+p,"hogares_total"])
 ];
 const denominatorChecks=rules.map(([indicator,v,n,d])=>{
 let compared=0,missing=0,invalid=0,nonmatching=0,maxError=0,examples=[];
 for(const r of rows){const x=num(r[v]),a=num(r[n]),b=num(r[d]);if(x===null||a===null||b===null||b===0){missing++;continue;}
 if(a<0||b<0||x<0||(!indicator.startsWith("fixed_per_households")&&(a>b||x>100.0001))){invalid++;continue;}
 const e=Math.abs(x-100*a/b);compared++;maxError=Math.max(maxError,e);if(e>0.000051){nonmatching++;if(examples.length<5)examples.push(cut(r.comuna));}}
 return {indicator,denominator:d,compared,missing,invalid,nonmatching,max_absolute_error_pp:maxError,examples,arithmetically_consistent:compared>0&&invalid===0&&nonmatching===0};
 });
 const weighted=(rr,n,d)=>{const valid=rr.filter(r=>num(r[n])!==null&&num(r[d])!==null&&num(r[d])>0&&num(r[n])>=0&&num(r[n])<=num(r[d]));const den=sum(valid.map(r=>num(r[d])));return {n:valid.length,denominator:den,value:den?100*sum(valid.map(r=>num(r[n])))/den:null};};
 const summarize=rr=>({communes:rr.length,no_internet_weighted:weighted(rr,"hogares_sin_internet_n","hogares_validos_internet"),no_internet_commune_mean:mean(rr.map(r=>num(r.hogares_sin_internet_pct)).filter(x=>x!==null)),rural_household_share:weighted(rr,"hogares_rurales_n","hogares_total"),regions:new Set(rr.map(r=>r.region)).size});
 const sample=[0,30,50,100,200].map(threshold=>{const included=rows.filter(r=>num(r.ookla_mobile_tests_2026q3)!==null&&num(r.ookla_mobile_tests_2026q3)>=threshold&&num(r.ookla_mobile_download_mbps_2026q3)!==null);const ids=new Set(included.map(r=>cut(r.comuna)));return {threshold,included:summarize(included),excluded:summarize(rows.filter(r=>!ids.has(cut(r.comuna))))};});
 const regions=[...new Set(rows.map(r=>r.region))].sort((a,b)=>+a-+b).map(k=>({region:k,name:rows.find(r=>r.region===k).region_nombre,...summarize(rows.filter(r=>r.region===k))}));
 return {communes:rows.length,regions:regions.length,denominatorChecks,national:summarize(rows),sample,regional:regions,limitations:["Arithmetic agreement does not independently establish semantic provenance or reuse permission.","Sample test thresholds refer only to observed Q3 mobile tests, not eight-variable complete cases.","Households and tests are distinct universes; no causal or representative sampling inference."]};
}
module.exports={parseCSV,audit};
if(require.main===module){const fs=require("fs");const file=process.argv[2];if(!file)throw Error("CSV path required");const r=audit(parseCSV(fs.readFileSync(file,"utf8").replace(/^\uFEFF/,"")));console.log(JSON.stringify(r,null,2));}
