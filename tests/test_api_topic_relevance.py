"""Regression tests for thematic API selection; source archive remains unchanged."""
import unittest
from techscope.api_export import matches_topic

class TopicTests(unittest.TestCase):
    terms = ("ciberseguridad", "cibersegur", "operadores de importancia vital")
    def test_incidental_market_news_is_not_regulatory_evidence(self):
        row = {"title": "Dólar sube a niveles de $1.030 tras un indicador de servicios y temores globales de ciberseguridad",
               "summary": "El peso chileno se depreciaba", "tags": ["ciberseguridad"], "editorial_status": "attributed_media"}
        self.assertFalse(matches_topic(row, self.terms))
    def test_tag_alone_not_enough(self):
        self.assertFalse(matches_topic({"title":"Resultados del trimestre","tags":["ciberseguridad"]}, self.terms))
    def test_official_alert_and_actual_regulation_retained(self):
        self.assertTrue(matches_topic({"title":"Starlink - Campaña Fraudulenta","summary":"Alerta pública de ciberseguridad","editorial_status":"source_validated"}, self.terms))
        self.assertTrue(matches_topic({"title":"Publicación del reglamento de ciberseguridad","editorial_status":"attributed_media"}, self.terms))
        self.assertTrue(matches_topic({"title":"Bolsa de Santiago cae tras ciberataque","summary":"Incidente de ciberseguridad","editorial_status":"attributed_media"}, self.terms))
    def test_accent_normalization(self):
        self.assertTrue(matches_topic({"title":"Proyecto sobre protección de datos personales"}, ("proteccion de datos",)))

if __name__ == "__main__":
    unittest.main()
