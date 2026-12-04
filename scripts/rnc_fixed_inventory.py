from pathlib import Path
import requests,json,concurrent.futures,re
D=Path(__file__).parent
B='https://licancabur.subtel.gob.cl/server/rest/services'
names=['Of468_Claro_RedAcceso_HFC','Of468_Claro_RedAcceso','Of468_CTR_RedAcceso','Of468_Entel_RedAcceso_distribucion','Of468_Entel_RedAcceso_primarias','Of468_GTD_RED_ACCESO_CN','Of468_GTD_RED_ACCESO_TS','Of468_Infraco_RedAcceso','Of468_Mundo_RedAcceso','Of468_VTR_RedAcceso_FTTH','Red_Acceso_ClaroVTR','Estaciones_Base_Claro','Estaciones_Base_Entel','Estaciones_Base_Movistar','Estaciones_Base_Wom','Estaciones_CRM_Julio2025_dpa','Coberturas_dic_2023']
def get(u,p):
 r=requests.get(u,params=p,timeout=40);r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j
def inspect(name):
 out=[]
 try:
  u=f'{B}/{name}/MapServer';m=get(u,{'f':'json'})
  for l in m.get('layers',[]):
   if l.get('subLayerIds'):continue
   v=u+'/'+str(l['id']);md=get(v,{'f':'json'})
   c=get(v+'/query',{'where':'1=1','returnCountOnly':'true','f':'json'}).get('count')
   fields=[{'name':f['name'],'alias':f.get('alias'),'type':f['type']} for f in md.get('fields',[])]
   row={'service':name,'layer':l['id'],'name':md.get('name'),'url':v,'geometry_type':md.get('geometryType'),'count':c,'fields':fields,'description':md.get('description'),'copyright':md.get('copyrightText'),'max_record_count':md.get('maxRecordCount')}
   out.append(row)
   print('LAYER',name,l['id'],row['geometry_type'],c,[(f['name'],f['alias']) for f in fields if re.search('comun|region|regi.n|tecn|operad|empresa|long|tipo|fecha|period|cut|cod',f['name']+' '+str(f['alias']),re.I)][:35],flush=True)
 except Exception as e:print('FAILED',name,type(e).__name__,str(e)[:200],flush=True)
 return out
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as e:
 a=[r for g in e.map(inspect,names) for r in g]
(D/'rnc_fixed_access_inventory.json').write_text(json.dumps(a,ensure_ascii=False,indent=2),encoding='utf8')
print('DONE',len(a),flush=True)
