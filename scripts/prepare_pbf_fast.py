from pathlib import Path
D=Path(__file__).parent;p=D/'decode_pbf_coverage.py';s=p.read_text(encoding='utf8')
a="""  candidates=tree.query(holes,predicate='covered_by')
  areas=shapely.area(shells)
  for hi,si in zip(candidates[0],candidates[1]):
   hi=int(hi);si=int(si)
   if hi not in assigned or areas[si]<areas[assigned[hi]]:assigned[hi]=si
  assert len(assigned)==len(holes),('unmatched holes',len(holes)-len(assigned))"""
b="""  # Evaluate exact coverage with prepared shells; no giant predicate query over all rings.
  areas=shapely.area(shells);shapely.prepare(shells)
  # First test preceding shell (usual Esri ring order); still verify all smaller bbox candidates.
  for start in range(0,len(holes),2000):
   stop=min(start+2000,len(holes));hs=holes[start:stop]
   candidates=tree.query(hs)
   if len(candidates[0]):
    ii,jj=candidates
    keep=shapely.covers(shells[jj],hs[ii])
    ii=ii[keep];jj=jj[keep]
    for hi,si in zip(ii,jj):
     hi=int(hi)+start;si=int(si)
     if hi not in assigned or areas[si]<areas[assigned[hi]]:assigned[hi]=si
   if start%20000==0:print('HOLES',stop,len(holes),len(assigned),flush=True)
  assert len(assigned)==len(holes),('unmatched holes',len(holes)-len(assigned))
  shapely.destroy_prepared(shells)"""
assert a in s;s=s.replace(a,b)
# Keep the existing control, but rerun into a separate output dir for the optimized implementation.
s=s.replace("out=D/'pbf_coverage_communal';","out=D/'pbf_coverage_fast';")
(D/'decode_pbf_coverage_fast.py').write_bytes(s.encode('utf8'))
print('Optimized exact topology checks')
