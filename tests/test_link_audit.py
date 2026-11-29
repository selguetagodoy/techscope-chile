from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from techscope.link_audit import audit

class LinkAuditTest(unittest.TestCase):
    def test_base_and_missing_assets(self):
        with TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / 'index.html').write_text('<a href="sub/">Open</a>', encoding='utf-8')
            (site / 'sub').mkdir()
            (site / 'assets').mkdir()
            (site / 'assets' / 'style.css').touch()
            (site / 'sub' / 'index.html').write_text(
                '<base href="../"><link href="assets/style.css?v=1"><a href="missing/">Missing</a>'
                '<a href="https://example.org/unverified">External</a>', encoding='utf-8')
            result = audit(site)
            self.assertEqual(result['pages'], 2)
            self.assertEqual(result['references'], 3)
            self.assertEqual(result['broken'], {'missing/': 1})
