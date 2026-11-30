"""Generate a public, versioned data dictionary from the current published snapshot."""
from collections import Counter
from html import escape
from .storage import atomic_json, atomic_text

FIELDS = [
 ("id","Identificador estable del registro","texto","No es el número de ley ni de boletín."),
 ("source_id","Identificador del conector","texto","Relaciona el registro con sources.json."),
 ("external_id","Identificador de la fuente original","texto","Puede faltar; no se inventa."),
 ("title","Título original o editorial","texto","Conservar el sentido del documento."),
 ("summary","Extracto o síntesis","texto","No reemplaza el original."),
 ("record_type","Tipo documental","texto","Norma, proyecto, consulta, alerta, noticia, evento, licitación o dictamen."),
 ("organization","Organismo o entidad emisora","texto","No necesariamente coincide con el medio de publicación."),
 ("published_at","Fecha de publicación confirmada","ISO 8601","Nulo si no se acredita. No equivale a fecha de emisión."),
 ("document_date","Fecha del documento o acto","ISO 8601","No implica publicación ni vigencia."),
 ("date_basis","Evidencia o criterio de datación","texto","Explica la fecha cuando la fuente la declara."),
 ("first_seen_at","Primera detección por TechScope","ISO 8601","Fecha de captura, no de publicación."),
 ("last_seen_at","Última detección","ISO 8601","No confirma cambios materiales."),
 ("last_change_at","Último cambio detectado","ISO 8601","No es una fecha legal."),
 ("event_date","Fecha de actividad institucional","ISO 8601","Puede ser futura; confirmar en la fuente."),
 ("closing_at","Fecha de cierre","ISO 8601","Confirmar hora y condiciones oficiales."),
 ("validity_start","Inicio de vigencia informado","ISO 8601","No deducirlo de la fecha de publicación."),
 ("url","Enlace al original","URL","Consultar el texto oficial."),
 ("detail_url","Ficha interna","URL relativa","Ruta permanente del registro."),
 ("editorial_status","Estado de revisión","texto","reviewed: revisión editorial; source_validated: validación documental automática; pending_review: revisión pendiente."),
 ("content_hash","Huella del contenido","texto","Permite detectar cambios; no certifica autenticidad."),
 ("capture_method","Método de captura","texto","Identifica el mecanismo cuando está informado."),
 ("bulletin","Boletín legislativo","texto","Referencias del mismo expediente pueden coexistir."),
 ("instrument_number","Número de instrumento","texto","Interpretar junto con tipo y organismo."),
 ("cve","Código de verificación del Diario Oficial","texto","Identificador documental cuando existe."),
 ("procurement_code","Código de compra pública","texto","Verificar etapa y vigencia en Mercado Público."),
 ("category_ids","Categorías temáticas","lista","Clasificación del observatorio, no oficial salvo indicación."),
]
DATASETS=[
 ("records.json","Archivo documental","Registro individual; conserva referencias y versiones."),
 ("statistics.json","Series y datos territoriales","Indicador, unidad, frecuencia, fuente, período y observaciones; sin imputación."),
 ("source_status.json","Estado de capturas","Fuente y resultado del último intento; no implica cobertura exhaustiva."),
 ("regulatory-library.json","Biblioteca normativa","Instrumentos y antecedentes jurídicos."),
 ("cyber-obligations.json","Obligaciones de ciberseguridad","Obligación, sujeto, base jurídica y plazo."),
 ("oiv-register.json","Operadores de importancia vital","Entradas y resoluciones registradas; consultar actos originales."),
 ("regulatory-calendar.json","Calendario","Hitos y fechas con evidencia y distinción de estado."),
 ("data-centers-seia.json","Proyectos de centros de datos","Expedientes ambientales registrados; no equivale a capacidad instalada."),
 ("purchases.json","Compras públicas","Registros de licitación y estado conocido al corte."),
 ("events.json","Agenda","Actividades y consultas futuras registradas."),
 ("home.json","Portada ligera","Selección editorial y métricas resumidas; no es el archivo completo."),
 ("weekly.json","Selección semanal","Publicaciones de la ventana temporal indicada."),
 ("digital-inclusion.json","Atlas integrado","Indicadores comunales de fuentes y años distintos; no sustituye cobertura medida."),
]
def build_dictionary(site,records,stats,status):
    n=len(records)
    fields=[{"field":key,"definition":definition,"type":kind,"caution":note,"present":sum(r.get(key) not in (None,"",[]) for r in records)} for key,definition,kind,note in FIELDS]
    observed=sorted(set().union(*(r.keys() for r in records)) if records else set())
    datasets=[{"file":name,"title":title,"scope":scope} for name,title,scope in DATASETS if (site/"data"/name).exists()]
    payload={"schema":1,"cut":status.get("generated_at"),"record_count":n,"record_types":dict(Counter(r.get("record_type") or "sin_tipo" for r in records)),"fields":fields,"other_fields":sorted(set(observed)-{f["field"] for f in fields}),"datasets":datasets,"indicators":[{k:i.get(k) for k in ("id","title","unit","frequency","source","source_url","period_start","period_end","territorial_level")} for i in stats.get("indicators",[])]}
    atomic_json(site/"data/dictionary.json",payload)
    e=lambda x:escape(str(x if x is not None else "No informado"),quote=True)
    dataset_rows="".join(f'<tr><td><a href="../data/{e(d["file"])}" download>{e(d["title"])} (JSON)</a></td><td>{e(d["scope"])}</td></tr>' for d in datasets)
    field_rows="".join(f'<tr><th scope="row"><code>{e(f["field"])}</code></th><td>{e(f["definition"])}</td><td>{e(f["type"])}</td><td>{e(f["present"])}/{n}</td><td>{e(f["caution"])}</td></tr>' for f in fields)
    stat_rows="".join(f'<tr><th scope="row">{e(i["title"])}</th><td>{e(i["unit"])}</td><td>{e(i["frequency"])}</td><td>{e(i["period_start"])} a {e(i["period_end"])}</td><td>{e(i["source"])}</td></tr>' for i in payload["indicators"])
    html=f'''<!doctype html><html lang="es-CL"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Diccionario de datos | TechScope Chile</title><meta name="description" content="Definiciones, trazabilidad y cobertura de datos de TechScope Chile."><link rel="stylesheet" href="../assets/styles.css"><link rel="canonical" href="https://selguetagodoy.github.io/techscope-chile/metodologia/"></head><body><main id="main" class="wrap sector-main"><div class="sector-intro"><div class="eyebrow">TRANSPARENCIA Y REPRODUCIBILIDAD</div><h1>Diccionario de datos</h1><p>Definiciones de campos, conjuntos publicados y metadatos estadísticos.</p><p>Corte de fuentes: {e(payload["cut"])} · {n} registros · {len(payload["indicators"])} series.</p><a class="quiet-button" href="../data/dictionary.json" download>Descargar diccionario JSON</a></div><section class="section"><h2>Conjuntos públicos</h2><div class="table-scroll" tabindex="0" role="region" aria-label="Conjuntos públicos"><table class="data-table"><thead><tr><th>Conjunto</th><th>Alcance</th></tr></thead><tbody>{dataset_rows}</tbody></table></div></section><section class="section"><h2>Campos principales del archivo documental</h2><p>Presencia indica valores informados, no calidad ni exactitud confirmada. Los campos opcionales varían por tipo documental.</p><div class="table-scroll" tabindex="0" role="region" aria-label="Campos documentales"><table class="data-table"><thead><tr><th>Campo</th><th>Definición</th><th>Tipo</th><th>Presencia</th><th>Precaución</th></tr></thead><tbody>{field_rows}</tbody></table></div></section><section class="section"><h2>Catálogo de indicadores</h2><div class="table-scroll" tabindex="0" role="region" aria-label="Indicadores"><table class="data-table"><thead><tr><th>Indicador</th><th>Unidad</th><th>Frecuencia</th><th>Período</th><th>Fuente</th></tr></thead><tbody>{stat_rows}</tbody></table></div><p>El número de observaciones no equivale a continuidad temporal. Las series y datos comunales conservan sus unidades y períodos de referencia.</p><a href="../fuentes/">Estado de fuentes y metodología de captura →</a></section></main></body></html>'''
    atomic_text(site/"metodologia/index.html",html)
    return payload
