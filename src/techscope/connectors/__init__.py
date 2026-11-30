from . import media_metadata, ine_employment
from . import (
    anci, bcn, bcn_open_data, camara, camara_agenda, censo2024, chilecompra, diario_oficial, subtel_consultations,
    nic_domains, tdlc_news, science, anci_norms, bcch_online, gobierno_digital, subtel_traffic, mop_dpa, rss, senado, subtel_statistics, world_bank,
)

from . import camara_sessions, official_dated, csirt_alerts, cmf_regulatory, sea_coeva, sea_e_seia, sec_protocols

from . import senado_documents, camara_votes, senado_agenda, official_channels, cgr_dictamenes, browser_snapshot

CONNECTORS = {
    "media_metadata": media_metadata.fetch,
    "senado_documents": senado_documents.fetch,
    "camara_votes": camara_votes.fetch,
    "cgr_dictamenes": cgr_dictamenes.fetch,
    "official_channels": official_channels.fetch,
    "browser_snapshot": browser_snapshot.fetch,
    "senado_agenda": senado_agenda.fetch,
    "camara_sessions": camara_sessions.fetch,
    "sec_protocols": sec_protocols.fetch,
    "official_dated": official_dated.fetch,
    "cmf_regulatory": cmf_regulatory.fetch,
    "csirt_alerts": csirt_alerts.fetch,
    "tdlc_news": tdlc_news.fetch,
    "anci_norms": anci_norms.fetch,
    "science": science.fetch,
    "anci": anci.fetch,
    "bcn": bcn.fetch,
    "bcn_open_data": bcn_open_data.fetch,
    "camara": camara.fetch,
    "diario_oficial": diario_oficial.fetch,
    "rss": rss.fetch,
    "senado": senado.fetch,
    "camara_agenda": camara_agenda.fetch,
    "chilecompra": chilecompra.fetch,
    "subtel_consultations": subtel_consultations.fetch,
}

DATASET_CONNECTORS = {
    "ine_employment": ine_employment.fetch,
    "sea_coeva": sea_coeva.fetch,
    "sea_e_seia": sea_e_seia.fetch,
    "nic_domains": nic_domains.fetch,
    "bcch_online": bcch_online.fetch,
    "gobierno_digital": gobierno_digital.fetch,
    "subtel_traffic": subtel_traffic.fetch,
    "censo2024": censo2024.fetch,
    "mop_dpa": mop_dpa.fetch,
    "subtel_statistics": subtel_statistics.fetch,
    "world_bank": world_bank.fetch,
}
