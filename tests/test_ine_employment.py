import unittest
from techscope.connectors.ine_employment import parse_article,article_links
URL="https://www.ine.gob.cl/sala-de-prensa/prensa/general/noticia/2026/11/27/la-tasa-de-desocupacion-nacional"
class EneTest(unittest.TestCase):
    def test_national_not_regional(self):
        body='<h1>La tasa de desocupación nacional fue 10,0% en el trimestre agosto – octubre de 2026</h1><p>Según sector económico, la contracción de la población ocupada fue influida por información y comunicaciones (-18,9%).</p><p>Según sector económico, la población ocupada fue incidida por información y comunicaciones (-23,5%).</p>'
        self.assertEqual(parse_article(body,URL)["value"],-18.9)
        self.assertEqual(parse_article(body,URL)["period"],"2026-10")
    def test_no_inference(self):
        body='<h1>La tasa de desocupación nacional fue 10,0% en el trimestre agosto – octubre de 2026</h1><p>Según sector económico, la población ocupada bajó en comercio.</p><p>Según sector económico, la población ocupada fue incidida por información y comunicaciones (-23,5%).</p>'
        self.assertIsNone(parse_article(body,URL))
    def test_index_allowlist(self):
        body=f'<a href="{URL}">La tasa de desocupación nacional fue 10% en el trimestre</a><a href="https://otro.cl/noticia/2026/11/27/la-tasa-de-desocupacion">Desocupación nacional trimestre</a>'
        self.assertEqual(article_links(body,URL),[URL])
