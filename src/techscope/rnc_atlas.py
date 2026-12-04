"""Versioned integrated research atlas. Builds during the native connectivity deployment."""
from pathlib import Path
import csv, json, hashlib, math, shutil
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[2]
def read_csv(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def number(v):
    try:
        n=float(v)
        return n if math.isfinite(n) else None
    except (TypeError,ValueError):return None
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write_csv(p,rows):
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def indexed(rows,key='codigo_comuna'):
    d={str(r[key]).zfill(5):r for r in rows}
    assert len(d)==len(rows),key
    return d

def integrate(dest):
    src=ROOT/'data/rnc'
    target=dest/'data/rnc'
    census_dir=src/'census-research'
    recon=census_dir/'censo2024_reconciliacion_comunal.csv'
    recon_meta=json.loads((census_dir/'censo2024_reconciliacion_comunal.metadata.json').read_text(encoding='utf-8'))
    assert sha(recon)==recon_meta['output_sha256']
    audit=json.loads((census_dir/'census_unique_key_audit.json').read_text(encoding='utf-8'))
    assert audit['unique_union']==196647 and audit['cross_layer_duplicate_keys']==0
    primary=json.loads((census_dir/'ine_primary_grouped.json').read_text(encoding='utf-8'))
    assert len(primary)==345 and sum(r['n'] for r in primary)==244756
    assert sum(r['pop'] or 0 for r in primary)==18226208 and sum(r['viv'] or 0 for r in primary)==7540110
    primary={str(r['CUT']).zfill(5):r for r in primary}
    census=indexed(read_csv(recon))
    assert len(census)==346 and set(census)-set(primary)=={'12202'}
    siet=indexed(read_csv(src/'siet_cobertura_viviendas_2024.csv'))
    diversity=indexed(read_csv(src/'diversidad_empresas_comunal.csv'))
    master_path=dest/'data/communal_master/chile_digital_inclusion_communes_2026_integrated.csv'
    master=indexed(read_csv(master_path),'comuna')
    spatial=read_csv(src/'cobertura_territorial_2025_06.csv')
    spatial_index={(r['codigo_comuna'],r['operador'].lower(),r['tecnologia'].lower()):r for r in spatial}
    assert len(spatial_index)==2768 and set(census)==set(master)==set(diversity)
    assert len(siet)==345
    cols={}
    def metric(key,label,unit,source,period,note):
        cols[key]={'label':label,'unit':unit,'source':source,'period':period,'note':note}
    metric('poblacion_ine','Población censada','personas','INE','2024','Total oficial de la comuna.')
    metric('viviendas_ine','Viviendas censadas','viviendas','INE','2024','Total oficial de viviendas, no solo particulares.')
    metric('hogares_ine','Hogares censados','hogares','INE','2024','Total oficial de hogares.')
    metric('poblacion_tabulada','Población en cartografía tabulada','personas','INE manzana-entidad','2024','Total de unidades publicadas; no equivale al total comunal.')
    metric('representacion_poblacional','Representación censal','%','INE','2024','Población tabulada / población oficial. No es cobertura móvil.')
    metric('unidades_tabuladas','Unidades censales tabuladas','unidades','INE','2024','Manzanas y entidades con datos tabulados.')
    for k in ('3g','4g','5g'):
        metric('siet_'+k,'Viviendas con cobertura '+k.upper(),'%','SIET','2024','Porcentaje de viviendas particulares, no desagregado por operador.')
    metric('siet_fijas','Conexiones fijas por 100 viviendas','tasa','SIET','2024','Tasa, puede superar 100.')
    metric('hogares_sin_internet_pct','Hogares sin internet','%','Censo 2024 / TechScope','2024','Denominador de hogares con respuesta válida.')
    metric('hogares_sin_internet_n','Hogares sin internet (número)','hogares','Censo 2024 / TechScope','2024','No extrapolar a hogares sin respuesta.')
    metric('hogares_rurales_pct','Hogares rurales','%','Censo 2024 / TechScope','2024','Según maestro comunal.')
    metric('empresas_union','Empresas con accesos reportados','empresas','SUBTEL accesos','No acreditado','Nombres distintos de empresas; no mide disponibilidad ni competencia.')
    metric('empresas_manzanas','Empresas reportadas en manzanas','empresas','SUBTEL accesos','No acreditado','Conteo de nombres originales con accesos positivos.')
    metric('empresas_entidades','Empresas reportadas en entidades','empresas','SUBTEL accesos','No acreditado','No sumar con manzanas.')
    metric('ookla_movil','Descarga móvil observada','Mbps','Ookla','2026 Q3','Media ponderada por tests; no representa a toda la población.')
    metric('ookla_fija','Descarga fija observada','Mbps','Ookla','2026 Q3','Media ponderada por tests; no representa a toda la población.')
    metric('subtel_fijas','Conexiones fijas residenciales','conexiones','SUBTEL','2026-09','Conexiones, no hogares únicos.')
    metric('subtel_fijas_tasa','Conexiones residenciales por 100 hogares Censo','tasa','SUBTEL / Censo','2026-09 / 2024','Distintos períodos, tasa de conexiones, puede superar 100.')
    for op in ('claro','entel','movistar','wom'):
        for t in ('4g','5g'):
            metric(f'area_{op}_{t}',f'Superficie cubierta {op.title()} {t.upper()}','%','SUBTEL polígonos simplificados','2025-06 nominal','Estimación preliminar de polígonos simplificados; auditoría detectó alta sensibilidad a la generalización. No usar como medida definitiva de cobertura, población o disponibilidad comercial.')
    # Original public geometry, distinct from the server-generalized research series.
    exp=src/'rnc-original'
    expansion=json.loads((exp/'manifest.json').read_text(encoding='utf8'))
    for item in expansion['files']:
        assert sha(exp/item['path'])==item['sha256'],item['path']
    originals={(r['codigo_comuna'],r['operador'].lower()):r for r in read_csv(exp/'cobertura_5g_geometria_original.csv')}
    pilot={(r['codigo_comuna'],r['operador'].lower()):r for r in read_csv(exp/'piloto_poblacional_5g.csv')}
    stations={(r['codigo_comuna'],r['operador'].lower()):r for r in read_csv(exp/'rnc_estaciones_base_comunal.csv')}
    assert len(originals)==1384 and len(pilot)==96 and len(stations)==1384
    for op in ('claro','entel','movistar','wom'):
        metric(f'original_area_{op}_5g',f'Superficie {op.title()} 5G · geometría original','%','SUBTEL respuesta original','2025-06 nominal','Sin simplificación solicitada. Alcance y vigencia no acreditados; no mide disponibilidad comercial.')
        metric(f'pilot_pop_{op}_5g',f'Población tabulada estimada {op.title()} 5G · piloto','%','INE / SUBTEL','2024 / 2025-06 nominal','Piloto no representativo de 24 comunas; asignación uniforme por área dentro de cada unidad censal. Nulo fuera de muestra.')
        metric(f'pilot_viv_{op}_5g',f'Viviendas particulares estimadas {op.title()} 5G · piloto','%','INE / SUBTEL','2024 / 2025-06 nominal','Piloto no representativo de 24 comunas; no es cobertura oficial ni factibilidad comercial.')
        metric(f'stations_{op}',f'Registros de estaciones base {op.title()}','registros','SUBTEL inventario público','No acreditado','No son sitios físicos únicos ni estaciones activas verificadas. Cero significa ausencia de registros asignados.')
    fx=src/'rnc-fixed'
    fixed_manifest=json.loads((fx/'manifest.json').read_text(encoding='utf8'))
    for item in fixed_manifest['files']:
        assert sha(fx/item['path'])==item['sha256'],item['path']
    infraco=indexed(read_csv(fx/'infraco_registros_gpon_comunal.csv'))
    claro4=indexed(read_csv(fx/'cobertura_claro_4g_original.csv'))
    claro4pilot=indexed(read_csv(fx/'piloto_claro_4g.csv'))
    assert len(infraco)==99 and sum(number(x['registros_red']) for x in infraco.values())==311419
    assert len(claro4)==346 and len(claro4pilot)==24
    metric('infraco_gpon_registros','Registros de red GPON · InfraCo','registros','SUBTEL Of468 InfraCo','No acreditado','Segmentos registrados, no longitud, cobertura ni hogares conectados. Nulo fuera de las 99 comunas reportadas.')
    metric('original_area_claro_4g','Superficie Claro 4G · geometría original','%','SUBTEL respuesta original','2025-06 nominal','Sin simplificación solicitada. Alcance y vigencia no acreditados.')
    metric('pilot_pop_claro_4g','Población tabulada estimada Claro 4G · piloto','%','INE / SUBTEL','2024 / 2025-06 nominal','Asignación uniforme por área; 24 comunas no representativas. Nulo fuera del piloto.')
    metric('pilot_viv_claro_4g','Viviendas particulares estimadas Claro 4G · piloto','%','INE / SUBTEL','2024 / 2025-06 nominal','Asignación uniforme por área; no es factibilidad comercial.')
    lh=src/'rnc-length-history'
    lh_manifest=json.loads((lh/'manifest.json').read_text(encoding='utf8'))
    for item in lh_manifest['files']:
        assert sha(lh/item['path'])==item['sha256'],item['path']
    lengths=indexed(read_csv(lh/'infraco_longitud_gpon_comunal.csv'))
    history=indexed(read_csv(lh/'wom_5g_dic2023_territorial.csv'))
    bounds=indexed(read_csv(lh/'cobertura_5g_limites_superposicion.csv'))
    assert len(lengths)==99 and len(history)==len(bounds)==346
    assert sum(number(r['registros_gpon']) for r in lengths.values())==311419
    metric('infraco_gpon_km_projected','Longitud GPON InfraCo · proyectada','km','SUBTEL Of468 / EPSG:3857','No acreditado','Suma de segmentos proyectados; NO distancia terrestre ni red única.')
    metric('infraco_gpon_km_estimated','Longitud GPON InfraCo · estimación terrestre','km','SUBTEL Of468 / corrección WGS84','No acreditado','Corrección por latitud comunal; no medición geodésica de toda la red. Suma de segmentos, no rutas únicas.')
    metric('infraco_gpon_km_lower','Longitud GPON · escenario inferior','km','SUBTEL Of468 / corrección WGS84','No acreditado','Condicionado a segmentos dentro de la comuna atribuida; no intervalo estadístico.')
    metric('infraco_gpon_km_upper','Longitud GPON · escenario superior','km','SUBTEL Of468 / corrección WGS84','No acreditado','Condicionado a segmentos dentro de la comuna atribuida; no intervalo estadístico.')
    metric('history_wom_5g_2023','Superficie WOM 5G · diciembre 2023','%','SUBTEL capa histórica 44','2023-12 nominal','Alcance histórico no homologado a junio 2025. No inferir cambio temporal causal ni factibilidad comercial.')
    for key,label in [('union_lower','Superficie 5G de al menos un operador · mínimo'),('union_upper','Superficie 5G de al menos un operador · máximo'),('intersection_lower','Superficie 5G de los cuatro operadores · mínimo'),('intersection_upper','Superficie 5G de los cuatro operadores · máximo')]:
        metric('bounds_5g_'+key,label,'%','SUBTEL geometrías originales / límites de Fréchet','2025-06 nominal','Límite matemático condicionado a las cuatro capas y la misma comuna; no intersección geométrica calculada ni cobertura poblacional.')
    rows=[]
    for code,c in sorted(census.items()):
        m=master[code];s=siet.get(code,{});d=diversity[code]
        p=primary.get(code)
        if p:
            assert number(c['poblacion_tabulada'])==p['pop'] and number(c['viviendas_tabuladas'])==p['viv'] and number(c['unidades_geograficas'])==p['n']
        r={'codigo_comuna':code,'comuna':c['comuna'],'region':c['region'],'pndr':s.get('clasificacion_pndr_2024') or None,
           'poblacion_ine':number(c['poblacion_oficial_ine']),'viviendas_ine':number(c['viviendas_oficial_ine']),'hogares_ine':number(c['hogares_oficial_ine']),
           'poblacion_tabulada':number(c['poblacion_tabulada']),'representacion_poblacional':number(c['poblacion_representacion_pct']),'unidades_tabuladas':number(c['unidades_tabuladas']),
           'siet_3g':number(s.get('SOC_22')),'siet_4g':number(s.get('SOC_23')),'siet_5g':number(s.get('SOC_24')),'siet_fijas':number(s.get('SOC_25')),
           'hogares_sin_internet_pct':number(m.get('hogares_sin_internet_pct')),'hogares_sin_internet_n':number(m.get('hogares_sin_internet_n')),'hogares_rurales_pct':number(m.get('hogares_rurales_pct')),
           'hogares_validos_internet':number(m.get('hogares_validos_internet')),
           'empresas_union':number(d['empresas_distintas_union_nominal']),'empresas_manzanas':number(d['empresas_reportadas_manzanas']),'empresas_entidades':number(d['empresas_reportadas_entidades']),
           'ookla_movil':number(m.get('ookla_mobile_download_mbps_2026q3')),'ookla_fija':number(m.get('ookla_fixed_download_mbps_2026q3')),
           'subtel_fijas':number(m.get('subtel_fixed_connections_residential_2026m09')),'subtel_fijas_tasa':number(m.get('subtel_fixed_residential_per_100_censo_households_2026m09'))}
        for op in ('claro','entel','movistar','wom'):
            for t in ('4g','5g'):
                r[f'area_{op}_{t}']=number(spatial_index[(code,op,t)]['cobertura_territorial_pct'])
        for op in ('claro','entel','movistar','wom'):
            r[f'original_area_{op}_5g']=number(originals[(code,op)]['cobertura_territorial_pct'])
            sample=pilot.get((code,op),{})
            r[f'pilot_pop_{op}_5g']=number(sample.get('area_pop_pct'))
            r[f'pilot_viv_{op}_5g']=number(sample.get('area_viv_pct'))
            r[f'stations_{op}']=number(stations[(code,op)]['registros_estaciones_base'])
        r['infraco_gpon_registros']=number(infraco.get(code,{}).get('registros_red'))
        r['original_area_claro_4g']=number(claro4[code]['cobertura_territorial_pct'])
        r['pilot_pop_claro_4g']=number(claro4pilot.get(code,{}).get('area_pop_pct'))
        r['pilot_viv_claro_4g']=number(claro4pilot.get(code,{}).get('area_viv_pct'))
        le=lengths.get(code,{})
        for k,f in [('projected','longitud_proyectada_3857_km'),('estimated','longitud_terrestre_estimada_km'),('lower','escenario_inferior_km'),('upper','escenario_superior_km')]:
            r['infraco_gpon_km_'+k]=number(le.get(f))
        r['history_wom_5g_2023']=number(history[code]['cobertura_territorial_pct'])
        for k,f in [('union_lower','limite_inferior_union_territorial_pct'),('union_upper','limite_superior_union_territorial_pct'),('intersection_lower','limite_inferior_interseccion_cuatro_pct'),('intersection_upper','limite_superior_interseccion_cuatro_pct')]:
            r['bounds_5g_'+k]=number(bounds[code][f])
        rows.append(r)
    assert len(rows)==346 and sum(r['poblacion_ine'] for r in rows)==18480432
    assert sum(r['poblacion_tabulada'] or 0 for r in rows)==18226208
    assert sum(r['siet_5g'] is not None for r in rows)==345
    for key in cols:
        assert all(key in r for r in rows)
    for key,val in cols.items():
        if val['unit']=='%':
            assert all(r[key] is None or 0<=r[key]<=100.00001 for r in rows),key
    # Regional denominators are additive only for disjoint commune-level counts.
    regions=[]
    groups=defaultdict(list)
    for r in rows:groups[r['region']].append(r)
    for reg,a in sorted(groups.items()):
        valid=[r for r in a if r['hogares_validos_internet'] is not None and r['hogares_sin_internet_n'] is not None]
        sv=[r['siet_5g'] for r in a if r['siet_5g'] is not None]
        den=sum(r['hogares_validos_internet'] for r in valid)
        pop=sum(r['poblacion_ine'] for r in a)
        observed=sum(r['poblacion_tabulada'] or 0 for r in a)
        regions.append({'region':reg,'comunas':len(a),'poblacion_ine':pop,'viviendas_ine':sum(r['viviendas_ine'] for r in a),'hogares_ine':sum(r['hogares_ine'] for r in a),
          'poblacion_tabulada':observed,'representacion_poblacional_pct':100*observed/pop if pop else None,'comunas_siet':len(sv),'siet_5g_promedio_simple_comunal_pct':sum(sv)/len(sv) if sv else None,
          'comunas_hogares_internet':len(valid),'hogares_validos_internet':den,'hogares_sin_internet_n':sum(r['hogares_sin_internet_n'] for r in valid),'hogares_sin_internet_pct':100*sum(r['hogares_sin_internet_n'] for r in valid)/den if den else None})
    assert len(regions)==16
    write_csv(target/'atlas_comunal_integrado.csv',rows)
    write_csv(target/'atlas_regional_integrado.csv',regions)
    payload={'metrics':cols,'rows':rows,'regions':regions}
    (target/'atlas_comunal_integrado.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    write_csv(target/'atlas_diccionario.csv',[{'variable':k,**v} for k,v in cols.items()])
    names=['atlas_comunal_integrado.csv','atlas_regional_integrado.csv','atlas_comunal_integrado.json','atlas_diccionario.csv']
    for n in ('censo2024_reconciliacion_comunal.csv','censo2024_reconciliacion_comunal.metadata.json','census_unique_key_audit.json','ine_primary_grouped.json','piloto_censo_cobertura.json','census_sensitivity.csv','census_sensitivity.json'):
        shutil.copyfile(census_dir/n,target/n);names.append(n)
    for item in expansion['files']:
        n=item['path'];shutil.copyfile(exp/n,target/n);names.append(n)
    shutil.copyfile(exp/'manifest.json',target/'rnc_original_manifest.json');names.append('rnc_original_manifest.json')
    for item in fixed_manifest['files']:
        n=item['path'];shutil.copyfile(fx/n,target/n);names.append(n)
    shutil.copyfile(fx/'manifest.json',target/'rnc_fixed_manifest.json');names.append('rnc_fixed_manifest.json')
    for item in lh_manifest['files']:
        n=item['path'];shutil.copyfile(lh/n,target/n);names.append(n)
    shutil.copyfile(lh/'manifest.json',target/'rnc_length_history_manifest.json');names.append('rnc_length_history_manifest.json')
    shutil.copyfile(ROOT/'data/rnc/atlas.js',dest/'assets/rnc-atlas.js')
    shutil.copyfile(ROOT/'data/rnc/atlas.css',dest/'assets/rnc-atlas.css')
    manifest={'communes':346,'regions':16,'metrics':len(cols),'sources':{'ine_primary_subcommunal':'https://services5.arcgis.com/hUyD8u3TeZLKPe4T/ArcGIS/rest/services/Censo2024_v2/FeatureServer/5','ine_commune':recon_meta['source'],'siet':'https://www.siet-chile.cl/descargables/','coverage':'data/rnc/cobertura_territorial_2025_06.metadata.json','master':str(master_path.relative_to(dest))},'upstream_master_sha256':sha(master_path),'limitations':'Mixed periods and denominators. Missing is null. Estimated lengths and set-theoretic bounds are explicitly labelled. Coverage polygons are preliminary; population pilot not nationally representative. Verify original data reuse terms.','files':[{'path':n,'sha256':sha(target/n),'bytes':(target/n).stat().st_size} for n in names]}
    (target/'atlas_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');names.append('atlas_manifest.json')
    html=f"""<section id="atlas-integrado" class="panel detail" aria-labelledby="atlas-title">
<link rel="stylesheet" href="assets/rnc-atlas.css?v={sha(dest/'assets/rnc-atlas.css')[:12]}">
<p class="eyebrow">Atlas de investigación · INE / SUBTEL / SIET / Ookla</p>
<h2 id="atlas-title">Atlas comunal integrado de conectividad</h2>
<p>346 comunas, 16 regiones y {len(cols)} indicadores comparables dentro de cada variable. Explora el mapa, ordena territorios y descarga la matriz completa o la selección. Los períodos y universos varían; las estimaciones se identifican por separado y los faltantes quedan nulos.</p>
<div class="atlas-summary"><div><span>Comunas</span><strong>346</strong></div><div><span>Personas censadas</span><strong>18.480.432</strong></div><div><span>Unidades tabuladas</span><strong>196.647</strong></div><div><span>Identificadores duplicados</span><strong>0</strong></div></div>
<div class="quick-actions"><button id="atlas-open" type="button">Explorar atlas integrado</button></div>
<div id="atlas-workspace" hidden>
<div class="atlas-controls"><div><label for="atlas-metric">Indicador</label><select id="atlas-metric"></select></div><div><label for="atlas-region">Región</label><select id="atlas-region"></select></div><div><label for="atlas-search">Buscar comuna</label><input id="atlas-search" type="search" placeholder="Nombre o CUT"></div><div><label for="atlas-order">Orden</label><select id="atlas-order"><option value="desc">Mayor a menor</option><option value="asc">Menor a mayor</option></select></div></div>
<p id="atlas-note" class="atlas-note"></p><div class="atlas-summary" id="atlas-selection"></div>
<div class="atlas-layout"><div><div id="atlas-map" aria-label="Mapa comunal del indicador"></div><p id="atlas-legend"></p></div><div><h3>Ranking territorial</h3><div class="atlas-table-scroll"><table id="atlas-ranking"><thead><tr><th>Comuna</th><th>Valor</th></tr></thead><tbody></tbody></table></div><p id="atlas-count" role="status"></p></div></div>
<div id="atlas-detail" class="atlas-detail" aria-live="polite"><p>Selecciona una comuna en el mapa o la tabla para consultar su ficha.</p></div>
<div class="quick-actions"><button type="button" id="atlas-export">Exportar selección CSV</button></div>
</div>
<h3>Centro de datos de investigación</h3>
<p><a href="data/rnc/atlas_comunal_integrado.csv" download>Maestro comunal integrado</a> · <a href="data/rnc/atlas_regional_integrado.csv" download>Resumen regional</a> · <a href="data/rnc/atlas_diccionario.csv" download>Diccionario de indicadores</a> · <a href="data/rnc/atlas_manifest.json">Procedencia y hashes</a></p>
<p><a href="data/rnc/censo2024_reconciliacion_comunal.csv" download>Conciliación Censo 2024</a> · <a href="data/rnc/censo2024_reconciliacion_comunal.metadata.json">Metadatos censales</a> · <a href="data/rnc/census_unique_key_audit.json">Auditoría de unicidad</a> · <a href="data/rnc/ine_primary_grouped.json">Control fuente primaria INE</a> · <a href="data/rnc/piloto_censo_cobertura.json">Piloto experimental de tres comunas</a>.</p>
<p><a href="data/rnc/cobertura_5g_geometria_original.csv" download>Superficie 5G por operador, geometría original (CSV)</a> · <a href="data/rnc/piloto_poblacional_5g.csv" download>Piloto poblacional 24 comunas / cuatro operadores (CSV)</a> · <a href="data/rnc/rnc_estaciones_base_comunal.csv" download>Registros de estaciones base (CSV)</a> · <a href="data/rnc/rnc_original_manifest.json">Trazabilidad de nuevas fuentes</a> · <a href="data/rnc/catalogo_servicios_publicos.json">Catálogo de servicios candidatos</a></p><p><a href="data/rnc/infraco_registros_gpon_comunal.csv" download>InfraCo GPON por comuna (CSV)</a> · <a href="data/rnc/inventario_redes_fijas.csv" download>Inventario de redes fijas (CSV)</a> · <a href="data/rnc/historico_rnc_2016_2022_catalogo.csv" download>Catálogo histórico 2016–2022 (CSV)</a> · <a href="data/rnc/catalogo_cobertura_historica_dic2023.csv" download>Catálogo histórico diciembre 2023 (CSV)</a> · <a href="data/rnc/cobertura_claro_4g_original.csv" download>Superficie Claro 4G original (CSV)</a> · <a href="data/rnc/piloto_claro_4g.csv" download>Piloto Claro 4G (CSV)</a> · <a href="data/rnc/rnc_fixed_manifest.json">Metadatos de redes e históricos</a>.</p><p class="atlas-note">Los 311.419 registros GPON de InfraCo abarcan 99 comunas reportadas, no hogares ni kilómetros de red. El inventario histórico describe capas, no una serie de cobertura comparable. </p><p><a href="data/rnc/infraco_longitud_gpon_comunal.csv" download>Longitudes GPON observadas en proyección y estimadas en terreno (CSV)</a> · <a href="data/rnc/infraco_longitud_gpon_comunal.metadata.json">Auditoría de 100 registros y metodología</a> · <a href="data/rnc/wom_5g_dic2023_territorial.csv" download>Superficie WOM 5G diciembre 2023 (CSV)</a> · <a href="data/rnc/wom_5g_dic2023_territorial.metadata.json">Trazabilidad histórica</a> · <a href="data/rnc/cobertura_5g_limites_superposicion.csv" download>Límites de superposición 5G (CSV)</a> · <a href="data/rnc/cobertura_5g_limites_superposicion.metadata.json">Método de límites</a>.</p><p class="atlas-note">Las longitudes terrestres GPON son estimaciones corregidas por latitud, no rutas únicas; los límites de superposición no son un cálculo geométrico de la unión real.</p><p class="atlas-note">El piloto inicial utiliza una capa original Claro 5G y tres comunas; el ampliado incluye 24 comunas y cuatro operadores 5G. Ambos son experimentales. La auditoría de sensibilidad en seis comunas detectó que la generalización puede alterar materialmente los resultados: en Santiago la estimación por área censal cambia de 56,39% a 100,00%. No se publica una estimación poblacional nacional derivada de estas geometrías simplificadas. <a href="data/rnc/census_sensitivity.csv" download>Comparación original/simplificada (CSV)</a> · <a href="data/rnc/census_sensitivity.json">Resultados y hashes</a>. La cobertura territorial de junio de 2025 nominal no mide disponibilidad comercial. Antártica tiene denominadores oficiales pero no geometría en este atlas. Fuente primaria: <a href="https://visualizador.ine.gob.cl/">Visualizador Geográfico INE</a>.</p>
<script src="assets/rnc-atlas.js?v={sha(dest/'assets/rnc-atlas.js')[:12]}" defer></script></section>"""
    return html,[{'path':'data/rnc/'+n,'bytes':(target/n).stat().st_size,'sha256':sha(target/n)} for n in names]
