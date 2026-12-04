"""Integrate versioned research instruments into the existing connectivity route."""
import json
import csv
from collections import defaultdict
import shutil
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
def integrate(dest):
    source=ROOT/'data/rnc'
    target=dest/'data/rnc'
    target.mkdir(parents=True,exist_ok=True)
    names=('accesos_entidades.csv','accesos_manzanas.csv','universo_comunal.csv','siet_cobertura_viviendas_2024.csv','instrumentos.json','metadata.json','diversidad_empresas_comunal.csv')
    meta=json.loads((source/'metadata.json').read_text(encoding='utf-8'))
    for item in meta['archivos']:
        if hashlib.sha256((source/item['path']).read_bytes()).hexdigest()!=item['sha256']:
            raise RuntimeError('RNC integrity check failed: '+item['path'])
    for n in names:shutil.copyfile(source/n,target/n)
    # Validate the derived matrix against its underlying versioned records.
    raw=json.loads((source/'instrumentos.json').read_text(encoding='utf-8'))
    grouped=defaultdict(lambda: defaultdict(set))
    for row in raw['accesos']:
        try:
            positive=float(row.get('total_accesos') or 0)>0
        except (ValueError,TypeError):
            positive=False
        nameset=grouped[row['codigo_comuna']][row['fuente']]
        if positive and row.get('operador_original'):
            nameset.add(row['operador_original'])
    with (source/'diversidad_empresas_comunal.csv').open(encoding='utf-8-sig',newline='') as handle:
        diversity=list(csv.DictReader(handle))
    assert len(diversity)==346 and len({r['codigo_comuna'] for r in diversity})==346
    assert {r['codigo_comuna'] for r in diversity}=={r['codigo_comuna'] for r in raw['universo']}
    for row in diversity:
        groups=grouped.get(row['codigo_comuna'],{})
        a=groups.get('Of214_Accesos_Manzanas')
        b=groups.get('Of214_Accesos_Entidades')
        checks=[('empresas_reportadas_manzanas',len(a) if a is not None else None),('empresas_reportadas_entidades',len(b) if b is not None else None),('empresas_distintas_union_nominal',len((a or set())|(b or set())) if groups else None)]
        for key,expected in checks:
            value=int(row[key]) if row[key] else None
            assert value==expected,(row['codigo_comuna'],key,value,expected)
            row[key]=value
        for key in ('cobertura_5g_viviendas_siet_2024_pct','conexiones_fijas_siet_2024_por_100_viviendas'):
            row[key]=float(row[key]) if row[key] else None
    (target/'diversidad_empresas_comunal.json').write_text(json.dumps(diversity,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    names+=('diversidad_empresas_comunal.json',)
    shutil.copyfile(ROOT/'data/rnc/instruments.js',dest/'assets/rnc-instruments.js')
    html="""<section id="instrumentos-rnc" class="panel detail" aria-labelledby="rnc-title">
    <p class="eyebrow">Instrumentos de investigación · SUBTEL / SIET-Chile</p>
    <h2 id="rnc-title">Cobertura y accesos por territorio</h2>
    <p>Consulta 4.201 combinaciones comuna–empresa–tecnología de accesos reportados en dos fuentes censales, y porcentajes de cobertura de viviendas 3G, 4G y 5G del SIET para 2024. Universo: 346 comunas; 345 con datos en la unión de accesos y en SIET.</p>
    <p><strong>Advertencia metodológica:</strong> los accesos de manzanas y entidades no se suman entre sí. Su período no está acreditado. No representan disponibilidad comercial, cobertura territorial ni usuarios únicos. SIET mide cobertura de viviendas, no cobertura por operador. La tasa fija puede superar 100. Antártica no tiene datos en estos conjuntos. Licencia específica no acreditada: verificar condiciones de las fuentes originales antes de reutilizar.</p>
    <div class="quick-actions"><button type="button" id="rnc-load">Abrir instrumento de consulta</button></div>
    <div id="rnc-tool" hidden><div class="toolbar toolbar-group">
    <div><label for="rnc-kind">Instrumento</label><select id="rnc-kind"><option value="Of214_Accesos_Manzanas">Accesos · manzanas</option><option value="Of214_Accesos_Entidades">Accesos · entidades</option><option value="siet">SIET · cobertura viviendas 2024</option><option value="diversidad">Diversidad de empresas reportadas</option></select></div>
    <div><label for="rnc-commune">Comuna</label><select id="rnc-commune"><option value="">Todas</option></select></div>
    <div><label for="rnc-operator">Empresa</label><select id="rnc-operator"><option value="">Todas</option></select></div>
    <div><label for="rnc-tech">Tecnología</label><select id="rnc-tech"><option value="">Todas</option></select></div>
    </div><p id="rnc-status" role="status"></p><button type="button" id="rnc-export">Descargar selección CSV</button><div style="overflow:auto;max-height:430px"><table id="rnc-table" style="width:100%;font-size:13px;border-collapse:collapse"></table></div>
    <div class="quick-actions"><button type="button" id="rnc-prev">Anterior</button><button type="button" id="rnc-next">Siguiente</button></div></div>
    <p><a href="data/rnc/accesos_manzanas.csv" download>Accesos manzanas (CSV)</a> · <a href="data/rnc/accesos_entidades.csv" download>Accesos entidades (CSV)</a> · <a href="data/rnc/siet_cobertura_viviendas_2024.csv" download>SIET cobertura 2024 (CSV)</a> · <a href="data/rnc/universo_comunal.csv" download>Universo comunal (CSV)</a> · <a href="data/rnc/metadata.json">Metadatos y hashes</a>.</p>
    <p><a href="data/rnc/diversidad_empresas_comunal.csv" download>Diversidad territorial de empresas (CSV)</a>. Conteo de nombres originales con accesos positivos, sin homologar grupos económicos; la unión cuenta nombres distintos y no suma accesos. No mide proveedores disponibles, concentración ni monopolios. Cruce exploratorio con SIET 2024; períodos no necesariamente comparables.</p><p>Fuentes: <a href="https://licancabur.subtel.gob.cl/server/rest/services/Of214_Accesos_Manzanas/MapServer/0">SUBTEL manzanas</a> · <a href="https://licancabur.subtel.gob.cl/server/rest/services/Of214_Accesos_Entidades/MapServer/0">SUBTEL entidades</a> · <a href="https://www.siet-chile.cl/descargables/">SIET-Chile, línea de base</a>.</p>
    <script src="assets/rnc-instruments.js" defer></script></section>"""
    # A spatial dataset is only exposed once all eight source artifacts are consolidated.
    spatial=source/'cobertura_territorial_2025_06.csv'
    spatial_meta=source/'cobertura_territorial_2025_06.metadata.json'
    if spatial.exists() or spatial_meta.exists():
        manifest=json.loads(spatial_meta.read_text(encoding='utf-8'))
        assert manifest['status']=='preliminary_simplified' and manifest['rows']==2768
        assert hashlib.sha256(spatial.read_bytes()).hexdigest()==manifest['csv_sha256']
        with spatial.open(encoding='utf-8',newline='') as f:
            coverage=list(csv.DictReader(f))
        assert len(coverage)==2768 and len({(x['codigo_comuna'],x['operador'],x['tecnologia']) for x in coverage})==2768
        for row in coverage:
            for key in ('superficie_comunal_km2','superficie_cubierta_km2','cobertura_territorial_pct'):
                row[key]=float(row[key]) if row[key] else None
            row['operador_original']=row['operador']
            row['tecnologia_original']=row['tecnologia']
        assert sum(x['cobertura_territorial_pct'] is None for x in coverage)==8
        assert all(x['cobertura_territorial_pct'] is None or 0<=x['cobertura_territorial_pct']<=100 for x in coverage)
        for p in (spatial,spatial_meta):
            shutil.copyfile(p,target/p.name)
        (target/'cobertura_territorial_2025_06.json').write_text(json.dumps(coverage,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        names+=(spatial.name,spatial_meta.name,'cobertura_territorial_2025_06.json')
        html=html.replace('<option value="diversidad">Diversidad de empresas reportadas</option>','<option value="diversidad">Diversidad de empresas reportadas</option><option value="territorial">Superficie cubierta por operador · junio 2025</option>')
        html=html.replace('<p>Fuentes:', '<p><strong>Investigación geoespacial preliminar:</strong> 2.768 filas (2.760 con geometría), polígonos SUBTEL de fecha nominal junio 2025 simplificados a 0,001 grados. La superficie cubierta no mide cobertura de viviendas, población ni disponibilidad comercial. Cero significa ausencia de intersección en esa capa; no ausencia de servicio. Alcance y vigencia de las capas no acreditados. La simplificación puede alterar materialmente la superficie; consultar la auditoría de sensibilidad del atlas integrado. No sumar áreas de operadores.</p><p><a href="data/rnc/cobertura_territorial_2025_06.csv" download>Cobertura territorial por operador (CSV)</a> · <a href="data/rnc/cobertura_territorial_2025_06.metadata.json">Metadatos geoespaciales y trazabilidad</a></p><p>Fuentes:')
    files=[{'path':'data/rnc/'+n,'bytes':(target/n).stat().st_size,'sha256':hashlib.sha256((target/n).read_bytes()).hexdigest()} for n in names]
    return html,files
