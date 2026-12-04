import requests,re,json,hashlib
from pathlib import Path
D=Path(__file__).parent
b='https://licancabur.subtel.gob.cl/server/rest/services'
s=requests.Session();s.headers['User-Agent']='TechScope-Chile public research'
root=s.get(b,params={'f':'json'},timeout=30).json()
matches=[x for x in root['services'] if re.search(r'internet|fibra|fijo|factib|ofert|comercial|ftth|acceso|movil|móvil|operador|antena|estacion|estación|redes|rnc|cobertura|of214',x['name'],re.I)]
print('CANDIDATES',len(matches))
for x in matches:
 if x['type']=='MapServer':print(x['name'])
(D/'rnc_extended_catalog.json').write_text(json.dumps(matches,ensure_ascii=False,indent=2),encoding='utf8')
