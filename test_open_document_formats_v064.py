import io
import zipfile
import unittest
from engine.extraction.document_loader import SUPPORTED_EXTENSIONS, load_document


class OpenDocumentAndArchiveTests(unittest.TestCase):
    def _odf(self, xml):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("mimetype", "application/vnd.oasis.opendocument.text")
            archive.writestr("content.xml", xml)
        return stream.getvalue()

    def test_odt_paragraphs_are_extracted(self):
        xml = b'''<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text><text:h>Experimental</text:h><text:p>Stirred at 25 C for 2 h.</text:p></office:text></office:body></office:document-content>'''
        segments = load_document(self._odf(xml), "methods.odt")
        self.assertEqual(len(segments), 2)
        self.assertIn("Experimental", segments[0]["text"])
        self.assertIn("25 C", segments[1]["text"])

    def test_ods_rows_are_extracted(self):
        xml = b'''<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet><table:table table:name="Reagents"><table:table-row><table:table-cell><text:p>Reagent A</text:p></table:table-cell><table:table-cell><text:p>0.2 mmol</text:p></table:table-cell></table:table-row></table:table></office:spreadsheet></office:body></office:document-content>'''
        segments = load_document(self._odf(xml), "reagents.ods")
        self.assertEqual(len(segments), 1)
        self.assertIn("Reagent A | 0.2 mmol", segments[0]["text"])
        self.assertIn("ODS sheet Reagents, row 1", segments[0]["location"])

    def test_odp_slide_text_is_extracted(self):
        xml = b'''<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:presentation><presentation:page><text:h>Reaction setup</text:h><text:p>Stir at room temperature.</text:p></presentation:page></office:presentation></office:body></office:document-content>'''
        segments = load_document(self._odf(xml), "slides.odp")
        self.assertEqual(len(segments), 1)
        self.assertIn("Reaction setup", segments[0]["text"])
        self.assertIn("room temperature", segments[0]["text"])
        self.assertEqual(segments[0]["location"], "ODP slide 1")

    def test_zip_archive_processes_supported_documents_and_preserves_member(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("paper/methods.txt", "Experimental procedure. The mixture was stirred for 2 h.")
            archive.writestr("../escape.txt", "must not be processed")
            archive.writestr("notes.bin", b"not supported")
        segments = load_document(stream.getvalue(), "research_bundle.zip")
        self.assertEqual(len(segments), 1)
        self.assertEqual(segments[0]["archive_member"], "paper/methods.txt")
        self.assertIn("ZIP paper/methods.txt", segments[0]["location"])
        self.assertNotIn("must not be processed", segments[0]["text"])

    def test_new_extensions_are_advertised(self):
        for extension in ("odt", "ods", "odp", "zip"):
            self.assertIn(extension, SUPPORTED_EXTENSIONS)


if __name__ == "__main__":
    unittest.main()
