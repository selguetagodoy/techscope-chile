"""Publish the verified RNC research warehouse without changing atlas indicators."""
from pathlib import Path, PurePosixPath
from html import escape
from urllib.parse import quote
import csv, hashlib, json, shutil, zipfile

ROOT=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest_entry(dest,p):
    return {'path':p.relative_to(dest).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)}
def integrate(dest):
    src=ROOT/'data/rnc/research-warehouse'
    target=dest/'data/rnc/research-warehouse'
    target.mkdir(parents=True,exist_ok=True)
    m=json.loads((src/'manifest.json').read_text(encoding='utf-8'))
    files=[]
    for item in m['datasets']:
        n=item['file']
        assert PurePosixPath(n).name==n
        p=src/n
        assert p.stat().st_size==item['bytes'] and sha(p)==item['sha256'],n
        shutil.copyfile(p,target/n);files.append(target/n)
    shutil.copyfile(src/'manifest.json',target/'manifest.json');files.append(target/'manifest.json')
    shutil.copyfile(ROOT/'docs/rnc_research_warehouse.md',target/'metodologia.md');files.append(target/'metodologia.md')
    with (target/'catalogo_fuentes_upstream.csv').open(encoding='utf-8',newline='') as h:
        catalog=list(csv.DictReader(h))
    assert len(catalog)==155 and len({r['ruta'] for r in catalog})==155
    # Extract only the exact reviewed, version-pinned files; no network during build.
    with zipfile.ZipFile(target/'fuentes_complementarias_versionadas.zip') as z:
        assert set(z.namelist())=={r['ruta'] for r in catalog}|{'catalogo_fuentes_upstream.csv'}
        assert z.read('catalogo_fuentes_upstream.csv')==(target/'catalogo_fuentes_upstream.csv').read_bytes()
        for r in catalog:
            path=PurePosixPath(r['ruta'])
            assert path.parts[0]=='data' and '..' not in path.parts and not path.is_absolute()
            b=z.read(str(path))
            assert len(b)==int(r['bytes']) and hashlib.sha256(b).hexdigest()==r['sha256']
            p=target/'upstream'/Path(*path.parts);p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b);files.append(p)
    # One download for all RNC matrices, excluding the separately downloadable upstream archive.
    bundle=target/'rnc_matrices_completas.zip'
    rnc_root=dest/'data/rnc'
    pack=[p for p in sorted(rnc_root.iterdir()) if p.is_file()]
    pack.extend(p for p in sorted(target.iterdir()) if p.is_file() and p.suffix!='.zip')
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in pack:
            name=p.relative_to(rnc_root).as_posix()
            info=zipfile.ZipInfo(name,(2026,12,4,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,p.read_bytes())
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and len(z.namelist())==len(pack)
    files.append(bundle)
    base='data/rnc/research-warehouse/'
    def link(n,label=None):
        return f'<a href="{base}{quote(n)}" download>{escape(label or n)}</a>'
    names={x['file'] for x in m['datasets']}
    rows=sum(x.get('rows',0) for x in m['datasets'])
    main_links=[('estaciones_long_2024_2025.csv','Estaciones por comuna, empresa, tecnología y período'),('cobertura_territorial_original_long.csv','Cobertura territorial original · series 2022–2025'),('siet_2025_variables_comunales.csv','SIET · variables comunales'),('siet_2025_variables_provinciales.csv','SIET · variables provinciales'),('upstream_commune_operator_linework.csv','Redes fijas · longitudes por comuna y operador'),('registro_estado_capas_historicas.csv','Registro de procesamiento de capas históricas')]
    assert {n for n,l in main_links}<=names
    html=f"""<section id="rnc-almacen-datos" class="panel detail" aria-labelledby="rnc-almacen-title">
    <h2 id="rnc-almacen-title">Almacén de datos RNC y conectividad</h2>
    <p>Descarga las matrices de investigación, metadatos y fuentes complementarias sin depender del visualizador. Incluye {rows:,} filas CSV (tablas originales, derivadas y auditorías; no observaciones independientes), y 155 archivos complementarios de la versión registrada del repositorio científico.</p>
    <p><strong>{link(bundle.name,'Descargar todas las matrices RNC (ZIP)')}</strong> · <strong>{link('fuentes_complementarias_versionadas.zip','Descargar 155 fuentes complementarias (ZIP)')}</strong> · {link('manifest.json','Manifiesto de investigación')} · {link('metodologia.md','Metodología y límites')}</p>
    <ul>{''.join('<li>'+link(n,l)+'</li>' for n,l in main_links)}</ul>
    <details><summary>Todos los archivos de investigación y control ({len(names)})</summary><ul>{''.join('<li>'+link(n)+'</li>' for n in sorted(names))}</ul></details>
    <details><summary>Archivos complementarios versionados (155)</summary><ul>{''.join('<li>'+link('upstream/'+r['ruta'],r['ruta'])+'</li>' for r in catalog)}</ul></details>
    <p>Los períodos, métodos y universos no son necesariamente comparables. La cobertura comercial por dirección no está recuperada; la cobertura poblacional continúa siendo un piloto. Los inventarios de registros no equivalen a estaciones únicas. No se incluyen microdatos censales ni coordenadas de infraestructura individual en las matrices RNC; las teselas agregadas públicas de Ookla conservan su formato original.</p>
    </section>"""
    assert len({p.relative_to(dest).as_posix() for p in files})==len(files)
    return html,[manifest_entry(dest,p) for p in files]
