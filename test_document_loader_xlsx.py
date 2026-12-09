import unittest
from unittest.mock import patch

from engine.extraction import document_loader


class FakeCell:
    def __init__(self, value):
        self.value = value


class FakeSheet:
    def __init__(self, title, rows, max_row=None, max_column=None):
        self.title = title
        self.rows = rows
        self.max_row = max_row if max_row is not None else len(rows)
        self.max_column = max_column if max_column is not None else max(
            (len(row) for row in rows), default=0
        )
        self.iter_calls = 0

    def iter_rows(self, values_only=False):
        self.iter_calls += 1
        for row in self.rows:
            if values_only:
                yield tuple(cell.value for cell in row)
            else:
                yield row


class FakeWorkbook:
    def __init__(self, sheet):
        self.worksheets = [sheet]
        self.sheetnames = [sheet.title]
        self.closed = False

    def __getitem__(self, name):
        if name != self.sheetnames[0]:
            raise KeyError(name)
        return self.worksheets[0]

    def close(self):
        self.closed = True


class DocumentLoaderXlsxTests(unittest.TestCase):
    def test_xlsx_reads_formula_and_cached_rows_with_single_sequential_pass(self):
        source_sheet = FakeSheet("Data", [
            [FakeCell("Name"), FakeCell("Value")],
            [FakeCell("sample"), FakeCell("=SUM(1,2)")],
        ])
        cached_sheet = FakeSheet("Data", [
            [FakeCell("Name"), FakeCell("Value")],
            [FakeCell("sample"), FakeCell(3)],
        ])
        source_workbook = FakeWorkbook(source_sheet)
        cached_workbook = FakeWorkbook(cached_sheet)

        with patch(
            "openpyxl.load_workbook",
            side_effect=[source_workbook, cached_workbook],
        ) as load_workbook:
            segments = document_loader._load_xlsx(b"test-xlsx")

        self.assertEqual(load_workbook.call_count, 2)
        self.assertEqual(source_sheet.iter_calls, 1)
        self.assertEqual(cached_sheet.iter_calls, 1)
        self.assertTrue(source_workbook.closed)
        self.assertTrue(cached_workbook.closed)
        self.assertEqual(len(segments), 2)
        self.assertIn("=SUM(1,2) [cached result: 3]", segments[1]["text"])

    def test_xlsx_closes_source_workbook_if_cached_read_fails(self):
        source_sheet = FakeSheet("Data", [[FakeCell("Name")]])
        source_workbook = FakeWorkbook(source_sheet)

        with patch(
            "openpyxl.load_workbook",
            side_effect=[source_workbook, RuntimeError("cached read failed")],
        ):
            with self.assertRaisesRegex(RuntimeError, "cached read failed"):
                document_loader._load_xlsx(b"test-xlsx")

        self.assertTrue(source_workbook.closed)

    def test_xlsx_rejects_excessive_sheet_rows_before_iteration(self):
        source_sheet = FakeSheet("Oversized", [], max_row=3, max_column=1)
        cached_sheet = FakeSheet("Oversized", [], max_row=3, max_column=1)
        source_workbook = FakeWorkbook(source_sheet)
        cached_workbook = FakeWorkbook(cached_sheet)

        with (
            patch.object(document_loader, "MAX_XLSX_ROWS_PER_SHEET", 2),
            patch(
                "openpyxl.load_workbook",
                side_effect=[source_workbook, cached_workbook],
            ),
        ):
            with self.assertRaisesRegex(ValueError, "row safety limit"):
                document_loader._load_xlsx(b"test-xlsx")

        self.assertEqual(source_sheet.iter_calls, 0)
        self.assertTrue(source_workbook.closed)
        self.assertTrue(cached_workbook.closed)

    def test_xlsx_rejects_excessive_estimated_cell_count(self):
        source_sheet = FakeSheet("Oversized", [], max_row=100, max_column=100)
        cached_sheet = FakeSheet("Oversized", [], max_row=100, max_column=100)
        with (
            patch.object(document_loader, "MAX_XLSX_CELLS_PER_SHEET", 500),
            patch(
                "openpyxl.load_workbook",
                side_effect=[FakeWorkbook(source_sheet), FakeWorkbook(cached_sheet)],
            ),
        ):
            with self.assertRaisesRegex(ValueError, "cell safety limit"):
                document_loader._load_xlsx(b"test-xlsx")

    def test_invalid_ocr_language_code_is_rejected_before_file_parsing(self):
        with self.assertRaisesRegex(ValueError, "invalid language code"):
            document_loader.load_document(
                b"plain text", "note.txt", ocr_languages="eng;--config"
            )

    def test_multiple_valid_ocr_languages_are_accepted(self):
        document_loader._validate_ocr_options("eng+fra", 300)
        document_loader._validate_ocr_options("script/Latin", 300)

    def test_ocr_dpi_must_be_bounded_integer(self):
        for dpi in (0, 71, 601, -300, True, 300.5):
            with self.subTest(dpi=dpi):
                with self.assertRaisesRegex(ValueError, "OCR DPI"):
                    document_loader.load_document(
                        b"plain text", "note.txt", ocr_dpi=dpi
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
