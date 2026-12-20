import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from techscope.reports import _regulatory_in_window


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class RegulatoryViewsTests(unittest.TestCase):
    def test_oiv_registry_matches_final_lists_and_keeps_provenance(self):
        data = load_json("site/data/oiv-register.json")
        rows = data["items"]
        self.assertEqual(data["record_count"], 1154)
        self.assertEqual(data["unique_names"], 1147)
        self.assertEqual(data["stage_counts"], {"1": 915, "2": 239})
        self.assertEqual(len(rows), 1154)
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        self.assertTrue(all(row.get("name") and row.get("resolution_url") and row.get("source_page") for row in rows))
        self.assertFalse(any(any(key in row for key in ("rut", "tax_id", "address", "domicilio")) for row in rows))

    def test_obligations_separate_general_and_oiv_scope(self):
        data = load_json("site/data/cyber-obligations.json")
        rows = {row["id"]: row for row in data["items"]}
        self.assertEqual(data["item_count"], 19)
        self.assertIn("artículo 9", rows["ley-21663-art9-a-alerta"]["legal_basis"].lower())
        self.assertIn("tres horas", rows["ley-21663-art9-a-alerta"]["deadline"].lower())
        update = rows["ley-21663-art9-b-actualizacion"]
        self.assertIn("72 horas", update["deadline"])
        self.assertIn("24 horas", update["deadline"])
        self.assertIn("OIV", update["subjects"])
        self.assertIn("siete días", rows["ley-21663-art9-plan-oiv"]["deadline"])
        self.assertTrue(all(row["source_url"].startswith("https://www.bcn.cl/") for row in rows.values()))

    def test_calendar_includes_calculated_consultation_and_dated_events(self):
        active = load_json("site/data/regulatory-calendar.json")
        history = load_json("site/data/regulatory-calendar-history.json")
        deadline = "2026-12-19"

        def mfa_items(calendar):
            return [
                row for row in calendar["items"]
                if row["date"] == deadline and "multifactor" in (row.get("title") or "").lower()
            ]

        active_mfa, archived_mfa = mfa_items(active), mfa_items(history)
        expected = archived_mfa if active["generated_at"][:10] > deadline else active_mfa
        unexpected = active_mfa if expected is archived_mfa else archived_mfa
        self.assertEqual(len(expected), 1)
        self.assertFalse(unexpected)
        self.assertEqual(expected[0]["date_basis"], "calculated")
        ics = (ROOT / "site/plazos.ics").read_text(encoding="utf-8")
        events = ics.split("BEGIN:VEVENT\n")[1:]
        mfa_events = [event for event in events if "multifactor" in event.lower()]
        if active_mfa:
            self.assertEqual(len(mfa_events), 1)
            self.assertIn("DTSTART;VALUE=DATE:20261219", mfa_events[0])
        else:
            self.assertFalse(mfa_events)
        for page in ("biblioteca", "obligaciones", "oiv", "calendario"):
            self.assertTrue((ROOT / "site" / page / "index.html").is_file())
        sitemap = (ROOT / "site/sitemap.xml").read_text(encoding="utf-8")
        self.assertTrue(all(f"techscope-chile/{page}/" in sitemap for page in ("biblioteca", "obligaciones", "oiv", "calendario")))

    def test_report_includes_only_verified_diario_oficial_publications(self):
        items = load_json("data/curated/regulatory_framework.json")
        start = datetime(2026, 11, 20, 3, 0, tzinfo=timezone.utc)
        end = datetime(2026, 11, 29, 2, 59, tzinfo=timezone.utc)
        selected = _regulatory_in_window(items, start, end, "America/Santiago")
        ids = {row["id"] for row in selected}
        self.assertIn("Ley 21.855", ids)
        self.assertNotIn("MFA – 2026", ids)
        self.assertNotIn("16821-19 / 15869-19", ids)
        self.assertTrue(all(row["source_date_basis"].startswith("Publicación en Diario Oficial") for row in selected))


if __name__ == "__main__":
    unittest.main()
