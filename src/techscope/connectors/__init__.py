from . import (
    anci, bcn, camara, camara_agenda, censo2024, chilecompra, diario_oficial, subtel_consultations,
    science, subtel_traffic, mop_dpa, rss, senado, subtel_statistics, world_bank,
)

CONNECTORS = {
    "science": science.fetch,
    "anci": anci.fetch,
    "bcn": bcn.fetch,
    "camara": camara.fetch,
    "diario_oficial": diario_oficial.fetch,
    "rss": rss.fetch,
    "senado": senado.fetch,
    "camara_agenda": camara_agenda.fetch,
    "chilecompra": chilecompra.fetch,
    "subtel_consultations": subtel_consultations.fetch,
}

DATASET_CONNECTORS = {
    "subtel_traffic": subtel_traffic.fetch,
    "censo2024": censo2024.fetch,
    "mop_dpa": mop_dpa.fetch,
    "subtel_statistics": subtel_statistics.fetch,
    "world_bank": world_bank.fetch,
}
