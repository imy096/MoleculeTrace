import unittest
from engine.extraction.universal_loader import load_scientific_document


class UniversalLoaderTests(unittest.TestCase):
    def test_text_and_markdown(self):
        for name in ("paper.txt", "notes.md"):
            pages = load_scientific_document(name, b"General synthesis procedure")
            self.assertEqual(pages[0]["text"], "General synthesis procedure")

    def test_html_removes_script_and_keeps_body_text(self):
        html = b"<html><body><h1>Experimental</h1><p>Stirred for 2 hours.</p><script>secret()</script></body></html>"
        text = load_scientific_document("paper.html", html)[0]["text"]
        self.assertIn("Experimental", text)
        self.assertIn("2 hours", text)
        self.assertNotIn("secret", text)

    def test_xml_text(self):
        xml = b"<article><title>Experimental section</title><p>14 bar</p></article>"
        text = load_scientific_document("paper.xml", xml)[0]["text"]
        self.assertIn("Experimental section", text)
        self.assertIn("14 bar", text)

    def test_csv_and_tsv(self):
        csv_text = load_scientific_document("table.csv", b"compound,yield\n2a,93%")[0]["text"]
        tsv_text = load_scientific_document("table.tsv", b"compound\tyield\n2a\t93%")[0]["text"]
        self.assertIn("93%", csv_text)
        self.assertIn("93%", tsv_text)

    def test_unsupported_extension_is_explicit(self):
        with self.assertRaises(ValueError):
            load_scientific_document("paper.pptx", b"data")


if __name__ == "__main__":
    unittest.main(verbosity=2)
