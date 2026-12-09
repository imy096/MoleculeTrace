import io
import unittest
import zipfile
from unittest.mock import patch

from engine.extraction import document_loader


def make_zip(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries:
            archive.writestr(name, payload)
    return buffer.getvalue()


class DocumentLoaderSecurityTests(unittest.TestCase):
    def test_direct_document_size_limit_is_enforced(self):
        with patch.object(document_loader, "MAX_DOCUMENT_BYTES", 3):
            with self.assertRaisesRegex(ValueError, "3 MB upload safety limit"):
                document_loader.load_document(b"1234", "note.txt")

    def test_office_archive_accepts_a_small_valid_container(self):
        payload = make_zip([("word/document.xml", b"<document>safe</document>")])
        document_loader._validate_office_archive(payload)

    def test_office_archive_rejects_parent_path_traversal(self):
        payload = make_zip([
            ("word/document.xml", b"<document>safe</document>"),
            ("../outside.xml", b"not safe"),
        ])
        with self.assertRaisesRegex(ValueError, "unsafe member path"):
            document_loader._validate_office_archive(payload)

    def test_office_archive_rejects_windows_style_paths(self):
        payload = make_zip([("..\\outside.xml", b"not safe")])
        with self.assertRaisesRegex(ValueError, "unsafe member path"):
            document_loader._validate_office_archive(payload)

    def test_office_archive_rejects_drive_qualified_paths(self):
        payload = make_zip([("C:/outside.xml", b"not safe")])
        with self.assertRaisesRegex(ValueError, "unsafe member path"):
            document_loader._validate_office_archive(payload)

    def test_office_archive_rejects_duplicate_member_paths(self):
        payload = make_zip([
            ("word/document.xml", b"<document>one</document>"),
            ("word/document.xml", b"<document>two</document>"),
        ])
        with self.assertRaisesRegex(ValueError, "duplicate member paths"):
            document_loader._validate_office_archive(payload)

    def test_office_archive_enforces_member_size_limit(self):
        payload = make_zip([("word/document.xml", b"12345")])
        with patch.object(document_loader, "MAX_OFFICE_ARCHIVE_MEMBER_BYTES", 4):
            with self.assertRaisesRegex(ValueError, "40 MB safety limit"):
                document_loader._validate_office_archive(payload)

    def test_office_archive_enforces_total_uncompressed_size_limit(self):
        payload = make_zip([
            ("word/a.xml", b"123"),
            ("word/b.xml", b"456"),
        ])
        with patch.object(document_loader, "MAX_OFFICE_ARCHIVE_TOTAL_BYTES", 5):
            with self.assertRaisesRegex(ValueError, "100 MB uncompressed safety limit"):
                document_loader._validate_office_archive(payload)

    def test_office_archive_enforces_member_count_limit(self):
        payload = make_zip([
            ("word/a.xml", b"a"),
            ("word/b.xml", b"b"),
        ])
        with patch.object(document_loader, "MAX_OFFICE_ARCHIVE_ENTRIES", 1):
            with self.assertRaisesRegex(ValueError, "too many files"):
                document_loader._validate_office_archive(payload)

    def test_pdf_page_count_limit_is_enforced(self):
        import pymupdf

        document = pymupdf.open()
        document.new_page()
        document.new_page()
        payload = document.tobytes()
        document.close()

        with patch.object(document_loader, "MAX_PDF_PAGES", 1):
            with self.assertRaisesRegex(ValueError, "safety limit is 1"):
                document_loader.load_document(payload, "many-pages.pdf", ocr_fallback=False)

    def test_image_pixel_limit_is_enforced_before_ocr(self):
        from PIL import Image

        image = Image.new("RGB", (3, 2), "white")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")

        with patch.object(document_loader, "MAX_IMAGE_PIXELS", 5):
            with self.assertRaisesRegex(ValueError, "pixel safety limit"):
                document_loader.load_document(buffer.getvalue(), "large-image.png")

    def test_zip_member_path_traversal_is_ignored_without_writing_files(self):
        payload = make_zip([
            ("safe.txt", b"Safe document text."),
            ("../outside.txt", b"Must never be surfaced."),
        ])
        segments = document_loader.load_document(payload, "bundle.zip", ocr_fallback=False)
        combined = " ".join(segment["text"] for segment in segments)
        self.assertIn("Safe document text.", combined)
        self.assertNotIn("Must never be surfaced.", combined)
        self.assertTrue(all("archive_member" in segment for segment in segments))


if __name__ == "__main__":
    unittest.main(verbosity=2)
