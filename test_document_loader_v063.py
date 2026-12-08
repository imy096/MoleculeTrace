import unittest

import pymupdf

from engine.extraction.document_loader import load_document


class TwoColumnPDFReadingOrderTests(unittest.TestCase):
    def test_two_column_pdf_is_reconstructed_left_column_then_right_column(self):
        document = pymupdf.open()
        page = document.new_page()

        left_blocks = [
            (70, "Results and discussion"),
            (130, "The reaction mechanism was investigated with a radical scavenger and spectroscopy."),
            (220, "Further discussion of substrate scope and reaction pathways."),
        ]
        right_blocks = [
            (70, "Conclusions"),
            (110, "The study provides a photocatalytic method for sulfinamide preparation."),
            (200, "Experimental"),
            (235, (
                "A test tube equipped with a magnetic stirrer was charged with potassium "
                "trifluoro(organo)borates 1 (0.2 mmol, 1 equiv.) and N-thionylaniline "
                "(0.2 mmol, 1 equiv.) followed by Mes-Acr+ (0.002 mmol, 0.01 equiv.) "
                "and 1,2-dichloroethane (2 mL) in air; the tube was sealed and three "
                "vacuum/argon cycles were run. The mixture was irradiated with a 12 W "
                "white LED tube and stirred at room temperature for 12 hours. The mixture "
                "was concentrated under vacuum and purified by column chromatography "
                "(petrol ether/EtOAc = 5:1)."
            )),
            (450, "Conflicts of interest"),
            (485, "There are no conflicts to declare."),
        ]

        for y, text in left_blocks:
            page.insert_textbox(pymupdf.Rect(50, y, 280, y + 45), text, fontsize=9)
        for y, text in right_blocks:
            height = 180 if y == 235 else 40
            page.insert_textbox(pymupdf.Rect(310, y, 550, y + height), text, fontsize=8)

        pdf_bytes = document.tobytes()
        document.close()

        segments = load_document(pdf_bytes, "two_column_scientific_article.pdf", ocr_fallback=False)
        self.assertEqual(len(segments), 1)
        segment = segments[0]

        self.assertEqual(segment.get("reading_order_method"), "two_column_left_to_right")
        self.assertTrue(segment.get("native_text"))
        self.assertLess(segment["text"].index("Further discussion"), segment["text"].index("Conclusions"))
        self.assertLess(segment["text"].index("Conclusions"), segment["text"].index("Experimental"))
        self.assertIn("three vacuum/argon cycles", segment["text"])
        self.assertIn("12 W white LED", segment["text"])
        self.assertIn("Conflicts of interest", segment["text"])
        self.assertNotEqual(segment["text"], segment["native_text"])


if __name__ == "__main__":
    unittest.main()
