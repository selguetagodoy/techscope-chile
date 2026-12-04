from pathlib import Path,PurePosixPath
import csv,json,hashlib,subprocess,zipfile,io
D=Path(__file__).parent;R=D/'techscope-census-research';U=D/'connectivity-upstream'
root=R/'data/rnc/research-warehouse';p=root/'catalogo_fuentes_upstream.csv'
def sha(b):return hashlib.sha256(b).hexdigest()
with p.open(encoding='utf8',newline='') as f:rows=list(csv.DictReader(f))
assert len(rows)==155 and len({r['ruta'] for r in rows})==155
revs={r['revision'] for r in rows};assert len(revs)==1
rev=revs.pop();archive=root/'fuentes_complementarias_versionadas.zip'
def add(z,name,raw):
 i=zipfile.ZipInfo(name,(2026,12,4,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o644<<16;z.writestr(i,raw)
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for row in rows:
  path=PurePosixPath(row['ruta']);assert path.parts[0]=='data' and '..' not in path.parts and path.suffix in ('.csv','.json')
  raw=subprocess.check_output(['git','-C',str(U),'show',rev+':'+str(path)])
  # Prior catalog describes checkout bytes; preserve it if CRLF differed from Git.
  if sha(raw)!=row['sha256']:
   local=(U/Path(*path.parts)).read_bytes()
   assert sha(local)==row['sha256'] and local.replace(b'\r\n',b'\n')==raw,path
   row['sha256_checkout_original']=row['sha256']
  else:row['sha256_checkout_original']=''
  row['sha256']=sha(raw);row['bytes']=len(raw)
  row['url_versionada']='https://raw.githubusercontent.com/selguetagodoy/Chile-Digital-Inclusion/'+rev+'/'+str(path)
  add(z,str(path),raw)
 buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);catalog=buf.getvalue().encode('utf8')
 add(z,'catalogo_fuentes_upstream.csv',catalog)
p.write_bytes(catalog)
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==156
 for r in rows:assert sha(z.read(r['ruta']))==r['sha256']
mfile=root/'manifest.json';m=json.loads(mfile.read_bytes());m['datasets']=[x for x in m['datasets'] if x['file'] not in (p.name,archive.name)]
m['datasets'] += [{'file':p.name,'bytes':p.stat().st_size,'sha256':sha(p.read_bytes()),'rows':len(rows)},{'file':archive.name,'bytes':archive.stat().st_size,'sha256':sha(archive.read_bytes()),'entries':156}]
m['datasets'].sort(key=lambda x:x['file']);mfile.write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('UPSTREAM_ARCHIVE',len(rows),archive.stat().st_size,rev,flush=True)
