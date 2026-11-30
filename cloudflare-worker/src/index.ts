const SITE="https://selguetagodoy.github.io/techscope-chile/";
const WORKFLOW="https://github.com/selguetagodoy/techscope-chile/actions/workflows/automation.yml";
const API="https://api.github.com/repos/selguetagodoy/techscope-chile/actions/workflows/automation.yml";
interface Env { GITHUB_ACTIONS_TOKEN?:string; OPERATOR_TOKEN?:string }
const headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Access-Control-Allow-Origin":"https://selguetagodoy.github.io"};
const json=(body:unknown,status=200)=>Response.json(body,{status,headers});
async function match(a:string,b:string){const enc=new TextEncoder();const [x,y]=await Promise.all([crypto.subtle.digest("SHA-256",enc.encode(a)),crypto.subtle.digest("SHA-256",enc.encode(b))]);const p=new Uint8Array(x),q=new Uint8Array(y);let d=0;for(let i=0;i<p.length;i++)d|=p[i]^q[i];return d===0}
export default {async fetch(req:Request,env:Env){
 const path=new URL(req.url).pathname;
 if(req.method==="GET"&&path==="/health")return json({service:"TechScope Chile",status:"ok",dispatchConfigured:Boolean(env.GITHUB_ACTIONS_TOKEN&&env.OPERATOR_TOKEN)});
 if(req.method==="GET"&&path==="/status"){
  try{const r=await fetch(SITE+"data/source_status.json",{headers:{Accept:"application/json"}});if(!r.ok)return json({error:"status_unavailable"},502);
  const data=await r.json() as {generated_at?:string;overall?:string;sources?:Array<{id:string;name:string;status:string;last_success_at?:string;items_seen?:number}>};const sources=data.sources??[];return json({generated_at:data.generated_at,overall:data.overall,total:sources.length,operational:sources.filter(x=>x.status==="ok").length,sources:sources.map(({id,name,status,last_success_at,items_seen})=>({id,name,status,last_success_at,items_seen}))})}catch{return json({error:"status_unavailable"},502)}
 }
 if(req.method==="GET"&&path==="/runs"){
  try{const r=await fetch(API+"/runs?per_page=5",{headers:{Accept:"application/vnd.github+json","User-Agent":"TechScope-Cloudflare","X-GitHub-Api-Version":"2022-11-28"}});if(!r.ok)return json({error:"github_unavailable",upstream_status:r.status},502);const d=await r.json() as {workflow_runs?:Array<{id:number;status:string;conclusion:string;created_at:string;updated_at:string;html_url:string}>};return json({runs:(d.workflow_runs??[]).map(({id,status,conclusion,created_at,updated_at,html_url})=>({id,status,conclusion,created_at,updated_at,html_url}))})}catch{return json({error:"github_unavailable"},502)}
 }
 if(req.method==="GET"&&path==="/refresh")return Response.redirect(WORKFLOW,303);
 if(req.method==="POST"&&path==="/refresh"){
  if(!env.GITHUB_ACTIONS_TOKEN||!env.OPERATOR_TOKEN)return json({error:"dispatch_not_configured",manual:WORKFLOW},503);
  const auth=req.headers.get("Authorization")??"";
  if(!auth.startsWith("Bearer ")||!(await match(auth.slice(7),env.OPERATOR_TOKEN)))return json({error:"unauthorized"},401);
  try{const r=await fetch(API+"/dispatches",{method:"POST",headers:{Authorization:"Bearer "+env.GITHUB_ACTIONS_TOKEN,"Content-Type":"application/json",Accept:"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"TechScope-Cloudflare"},body:JSON.stringify({ref:"main"})});return r.ok?json({status:"accepted",workflow:WORKFLOW},202):json({error:"github_dispatch_failed",upstream_status:r.status},502)}catch{return json({error:"github_unavailable"},502)}
 }
 if(req.method==="GET"&&path==="/")return json({service:"TechScope Chile",site:SITE,status:"/status",runs:"/runs",health:"/health",refresh:"/refresh"});
 return json({error:"not_found"},404)
}};