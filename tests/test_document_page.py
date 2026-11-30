import unittest
from techscope.document_page import render_record,safe_url

class DocumentPageTest(unittest.TestCase):
    def test_metadata_and_source(self):
        r={"title":"Ley de prueba <texto>","organization":"Organismo","record_type":"norma","url":"https://example.org/doc","first_seen_at":"2026-11-29T10:00:00Z","editorial_status":"source_validated","attachments":[{"title":"Archivo","url":"https://example.org/a"},{"title":"Duplicado","url":"https://example.org/a"}],"bulletin":"12345-06"}
        html=render_record(r,"abcd","https://example.org/")
        for text in ("Ley de prueba &lt;texto&gt;","Sin fecha confirmada","2026-11-29","12345-06","Documento detectado automáticamente","https://example.org/registro/abcd/","unified-nav"):
            self.assertIn(text,html)
        self.assertEqual(html.count('href="https://example.org/a"'),1)
        self.assertNotIn("Duplicado",html)

    def test_reject_unsafe_links(self):
        self.assertEqual(safe_url("javascript:alert(1)"),"")
        html=render_record({"title":"Test","url":"javascript:alert(1)","attachments":[{"url":"file:///tmp/a"}]},"a","https://example.org/")
        self.assertNotIn("javascript:",html)
        self.assertNotIn("file://",html)
        self.assertIn("Enlace original no disponible",html)
