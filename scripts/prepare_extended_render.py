from pathlib import Path
D=Path(__file__).parent
p=D/'render_coverage_groups.py';s=p.read_text(encoding='utf8')
s=s.replace("groups=[]\nfor reg", "done_codes={r['codigo_comuna'] for p in OUT.glob('*.json') for r in json.loads(p.read_bytes())['rows']}\ngroups=[]\nfor reg")
s=s.replace("if c[:2]==reg),key", "if c[:2]==reg and c not in done_codes),key")
s=s.replace("<=160000", "<=320000")
s=s.replace("assert len(set(c for _,g in groups for c in g))==345", "assert len(set(c for _,g in groups for c in g))==345-len(done_codes)")
s=s.replace("groups.sort(key=lambda g:(0 if g[0].startswith('13_') else 1 if g[0].startswith('05_') else 2 if g[0].startswith('01_') else 3,g[0]))","groups.sort(key=lambda g:(-len(g[1]),g[0]))")
s=s.replace("limit=int(sys.argv[1]) if len(sys.argv)>1 else 3","limit=int(sys.argv[1]) if len(sys.argv)>1 else 100")
(D/'render_coverage_groups_extended.py').write_bytes(s.encode('utf8'))
print('Prepared extended groups')
