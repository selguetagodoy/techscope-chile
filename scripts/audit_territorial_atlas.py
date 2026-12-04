"""Read-only audit of pinned RNC and CDI sources; no raw source rows are exported."""
import csv, hashlib, io, json, re, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CDI = ROOT.parent / "techscope-dark-signal-upstream"
RNC = "67bd402d4616e6e32bbcde871aae2adaacf1ea4a"
UP = "d371c94288ad5e5f40424fefa5abf6685dac9196"
BASE = "4d7fcbdb5d7797a487849ed0456ece007bff6c91"
PREFIX = "data/rnc/research-warehouse/"
REQUIRED = """cobertura_actual_4g_5g_matriz_completa.csv
cobertura_actual_4g_5g_agregados_regionales.csv
cobertura_actual_comparacion_4g_5g_comunal.csv
poblacion_4g_operador_comunal.csv
poblacion_5g_operador_comunal.csv
poblacion_4g_agregados_avance.csv
poblacion_5g_operador_agregados.csv
union_4g_poblacion_comunal.csv
union_5g_original_comunal.csv
union_5g_poblacion_avance_comunal.csv
estaciones_long_2024_2025.csv
estaciones_tasa_registros_comunal.csv
estaciones_region_empresa_tecnologia_2024_2025.csv
upstream_commune_fixed_access_linework.csv
upstream_commune_operator_linework.csv
redes_fijas_clasificacion_multidimensional.csv
cobertura_historica_original_por_capa.csv
siet_2025_variables_comunales.csv
registro_estado_capas_historicas.csv
auditoria_completitud_rnc.csv
manifest.json""".splitlines()
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args])
def blob(repo,ref,path):
    return git(repo,"show",ref+":"+path)
def sha(b): return hashlib.sha256(b).hexdigest()
def parse(b):
    reader=csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
    rows=list(reader)
    return reader.fieldnames or [],rows
def inspect(b, expected=None):
    fields,rows=parse(b)
    cuts=[k for k in fields if k.lower() in ("cut","comuna","cut_com","codigo_comuna","commune_code","cut_comuna")]
    stats={}
    for k in cuts:
        vals=[str(r[k] or "").strip() for r in rows]
        numeric=[v.zfill(5) for v in vals if re.fullmatch(r"\d{1,5}",v)]
        stats[k]={"distinct_numeric":len(set(numeric)),"invalid_or_empty":len(vals)-len(numeric),"antartica":"12202" in numeric}
    return {"bytes":len(b),"sha256":sha(b),"rows":len(rows),"columns":fields,"cut_profile":stats,
      "manifest_hash_match":expected.get("sha256")==sha(b) if expected else None,
      "manifest_rows_match":expected.get("rows")==len(rows) if expected and "rows" in expected else None}
def tree(repo,ref):
    return git(repo,"ls-tree","-r","--name-only",ref).decode().splitlines()
def main():
    manifest_bytes=blob(ROOT,RNC,PREFIX+"manifest.json")
    manifest=json.loads(manifest_bytes)
    entries={d["file"]:d for d in manifest["datasets"]}
    result={"pins":{"techscope":BASE,"rnc":RNC,"digital_inclusion":UP},"rnc_manifest_sha256":sha(manifest_bytes),"rnc":{},"upstream":{},"branches":{}}
    for name in REQUIRED:
        b=blob(ROOT,RNC,PREFIX+name)
        result["rnc"][name]={"bytes":len(b),"sha256":sha(b),"publication":"review_required"} if name.endswith(".json") else {**inspect(b,entries.get(name)),"publication":"review_required"}
    for p in tree(CDI,UP):
        if p.endswith(".csv") and (p.startswith(("data/communal_master/","data/censo_2024/","data/ookla/territorial/","data/fixed_infrastructure_2026/","data/metadata/"))):
            result["upstream"][p]=inspect(blob(CDI,UP,p))
    for repo,label in [(ROOT,"techscope"),(CDI,"digital_inclusion")]:
        refs=git(repo,"for-each-ref","--format=%(refname:short) %(objectname)","refs/remotes/origin").decode().splitlines()
        result["branches"][label]=[]
        for line in refs:
            ref,commit=line.split(" ",1)
            if ref=="origin/HEAD": continue
            paths=tree(repo,commit)
            result["branches"][label].append({"ref":ref,"commit":commit,"tracked_files":len(paths),"csv_files":sum(p.endswith(".csv") for p in paths),"rnc_files":sum(p.startswith("data/rnc/") for p in paths)})
    dest=ROOT/"qa"/"territorial-atlas-inventory.json"
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("RNC required:",len(result["rnc"]),"CSV hash matches:",sum(x.get("manifest_hash_match") is True for x in result["rnc"].values()),"row matches:",sum(x.get("manifest_rows_match") is True for x in result["rnc"].values()))
    print("CDI audited:",len(result["upstream"]),"branches:",{k:len(v) for k,v in result["branches"].items()})
    for n,x in result["rnc"].items():
        print(n,x.get("rows"),x.get("manifest_hash_match"),x.get("manifest_rows_match"),x.get("cut_profile"))
    print("Evidence:",dest)
if __name__=="__main__": main()
