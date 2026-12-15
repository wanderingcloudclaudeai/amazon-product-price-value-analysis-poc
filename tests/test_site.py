# =============================================================================
# File:     tests/test_site.py
# Version:  1.0.0
# Created:  2026-12-14T22:46:19-04:00
# Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
# Version history:
#   1.0.0  2026-12-14T22:46:19-04:00  First release of the automated checks run before every upload.
# Run:      python3 -m unittest discover -s tests -v
# Checks:   data rules from the brief (categories, interfaces), 0-10 scores, file names,
#           version headers, ISO timestamps at start and end, copyright, accessibility basics,
#           and that the generated site matches the generator (no hand edits).
# =============================================================================
import json                                   # read products.json
import re                                     # patterns for names and timestamps
import subprocess                             # run the generator
import sys                                    # current Python interpreter
import unittest                               # standard test framework
from pathlib import Path                      # paths

ROOT = Path(__file__).resolve().parent.parent                       # repository root
SITE = ROOT / "site"                                                # generated site
VERSION = json.loads((ROOT / "version.json").read_text())           # version record
ISO = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}"          # ISO 8601 with offset
COPYRIGHT = VERSION["copyright"]                                    # label from brief section 10.1


class TestData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_site.py")], check=True, capture_output=True)  # fresh build
        cls.data = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))

    def test_data_format_version(self):
        self.assertEqual(self.data["data_format_version"], VERSION["data_format_version"])  # brief 4.10

    def test_categories(self):
        cats = {p["category"] for p in self.data["products"]}
        self.assertEqual(cats, {"SSD", "GPU"})                       # brief section 6 only

    def test_ssd_types_allowed(self):
        ok = ("SATA", "PCIe", "USB")                                 # SATA, SATA M.2, PCIe M.2, USB external
        for p in self.data["products"]:
            if p["category"] == "SSD":
                self.assertTrue(p["interface"].startswith(ok), p["id"])
                for bad in ("flash drive", "microsd", "micro sd"):  # brief 6.1 excludes these
                    self.assertNotIn(bad, p["title"].lower(), p["id"])

    def test_gpu_pcie_x16(self):
        for p in self.data["products"]:
            if p["category"] == "GPU":
                self.assertIn("PCIe", p["interface"], p["id"])       # brief 6.2: PCIe x16 only
                self.assertIn("x16", p["interface"], p["id"])
                self.assertNotIn("AGP", p["title"], p["id"])

    def test_scores_in_range(self):
        for p in self.data["products"]:
            for k, v in p["scores"].items():
                if v is not None:
                    self.assertGreaterEqual(v, 0, (p["id"], k))
                    self.assertLessEqual(v, 10, (p["id"], k))

    def test_each_category_has_best_and_worst(self):
        for cat, params in self.data["params"].items():
            group = [p for p in self.data["products"] if p["category"] == cat]
            for prm in params:
                vals = [p["scores"][prm["key"]] for p in group if p["scores"][prm["key"]] is not None]
                if len(set(vals)) > 1:
                    self.assertEqual(max(vals), 10.0, prm["key"])
                    self.assertEqual(min(vals), 0.0, prm["key"])

    def test_one_year_low_not_above_current(self):
        for p in self.data["products"]:
            w = p["window_1y"]
            if w.get("n"):
                self.assertLessEqual(w["low"], w["high"], p["id"])
                self.assertLessEqual(w["low"], p["measures"]["price_usd"] + 0.001, p["id"])

    def test_expected_price_not_below_year_low(self):
        for p in self.data["products"]:
            o, w = p["outlook"], p["window_1y"]
            if o["expected_price"] is not None and w.get("low"):
                self.assertGreaterEqual(o["expected_price"], w["low"] - 0.001, p["id"])

    def test_sources_recorded(self):
        for p in self.data["products"]:
            self.assertTrue(p["price_source_url"].startswith("https://"), p["id"])
            self.assertTrue(p["spec_source"], p["id"])


class TestFiles(unittest.TestCase):
    def files(self):
        return [f for f in SITE.rglob("*") if f.suffix in (".html", ".js", ".css")]

    def test_page_names(self):
        for f in SITE.glob("product_comparison_*.html"):
            self.assertRegex(f.name, r"^product_comparison_\d{3}_(SSD|GPU)\.html$")   # brief 1.10

    def test_windows_safe_names(self):
        for f in ROOT.rglob("*"):
            if ".git" in f.parts:
                continue
            self.assertIsNone(re.search(r'[<>:"|?*]', f.name), f)  # no characters Windows forbids

    def test_headers_and_footers(self):
        for f in self.files() + [ROOT / "tools" / "build_site.py", ROOT / "tests" / "test_site.py"]:
            text = f.read_text(encoding="utf-8")
            head, tail = text[:1500], text[-400:]
            self.assertIn("Version", head, f)                         # brief 4.4 version and history
            self.assertIn("Version history", head, f)
            self.assertRegex(head, ISO, f)                             # ISO time at the start
            self.assertRegex(tail, ISO, f)                             # ISO time at the end
            self.assertIn(COPYRIGHT, head, f)                          # brief 10.2 at the start
            self.assertIn(COPYRIGHT, tail, f)                          # brief 10.2 at the end

    def test_html_accessibility_basics(self):
        for f in SITE.glob("*.html"):
            t = f.read_text(encoding="utf-8")
            self.assertIn('<html lang="en">', t, f)
            self.assertIn('name="viewport"', t, f)                     # phone friendly
            self.assertIn('href="#main"', t, f)                        # skip link
            self.assertIn('<footer class="site"><p>' + COPYRIGHT.replace("&", "&amp;"), t, f)  # brief 10.3
            for img in re.findall(r"<img [^>]*>", t):
                self.assertIn("alt=", img, f)

    def test_build_is_up_to_date(self):
        before = {f: f.read_bytes() for f in SITE.rglob("*") if f.is_file()}
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_site.py")], check=True, capture_output=True)
        after = {f: f.read_bytes() for f in SITE.rglob("*") if f.is_file()}
        self.assertEqual(before, after)                                # generator gives the same output


if __name__ == "__main__":
    unittest.main()

# =============================================================================
# Last updated: 2026-12-14T22:46:19-04:00
# Copyright 2026 Naresh Seegobin www.nareshseegobin.com (ClaudeAI assisted created)
# =============================================================================
