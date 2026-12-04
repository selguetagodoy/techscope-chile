from pathlib import Path
import json,hashlib,subprocess
root=Path('data/rnc/research-warehouse');p=root/'manifest.json';m=json.loads(p.read_bytes())
for x in m['datasets']:
 f=root/x['file'];raw=f.read_bytes();canonical=subprocess.check_output(['git','show',':'+f.as_posix()])
 if raw!=canonical:
  assert raw.replace(b'\r\n',b'\n')==canonical,f
  x['sha256_before_line_ending_normalization']=hashlib.sha256(raw).hexdigest()
  f.write_bytes(canonical)
 x['sha256']=hashlib.sha256(canonical).hexdigest();x['bytes']=len(canonical)
p.write_bytes((json.dumps(m,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
print('Normalized only line endings, original source hashes preserved.')
