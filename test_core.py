import io
import unittest
from unittest.mock import patch
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas
from core import answer, extract, retrieve


class Tests(unittest.TestCase):
    def test_blank(self):
        pdf = PdfWriter()
        pdf.add_blank_page(100, 100)
        data = io.BytesIO()
        pdf.write(data)
        with self.assertRaises(ValueError):
            extract(data.getvalue())

    def test_page(self):
        data = io.BytesIO()
        pdf = Canvas(data)
        pdf.showPage()
        pdf.drawString(50, 700, "Results")
        pdf.save()
        self.assertEqual(extract(data.getvalue()), [(2, "Results")])

    def test_rank(self):
        rows = [("A", 1, "MAE"), ("B", 2, "MAE InfoNCE")]
        self.assertEqual(retrieve("MAE InfoNCE", rows)[0], rows[1])
        self.assertFalse(retrieve("unrelated", rows))

    @patch("core.urllib.request.urlopen")
    def test_citation(self, call):
        call.side_effect = [io.BytesIO(b'{"response":"Yes [2]"}'),
                            io.BytesIO(b'{"response":"Yes [1]"}')]
        hits = [("A", 1, "Yes")]
        self.assertIn("No reliable", answer("Yes?", hits))
        self.assertEqual(answer("Yes?", hits), "Yes [1]")


class ResearchTests(unittest.TestCase):
    def test_citation(self):
        from core import citation
        data = io.BytesIO()
        pdf = Canvas(data)
        pdf.setTitle("A & B")
        pdf.drawString(50, 700, "DOI: 10.1234/Example.")
        pdf.save()
        doi, bib = citation(data.getvalue(), "123", "test.pdf")
        self.assertEqual(doi, "10.1234/Example")
        self.assertIn(r"A \& B", bib)

    def test_sampling(self):
        from core import sample
        self.assertEqual(sample([]), [])
        self.assertEqual(sample([1]), [1])
        self.assertEqual(sample(range(13)), list(range(0, 13, 2)))

    @patch("core.urllib.request.urlopen")
    def test_vector_shape(self, call):
        import json
        from core import embed
        call.side_effect = [io.BytesIO(json.dumps({"embeddings": [v]}).encode())
                            for v in ([1], [1]*768)]
        with self.assertRaises(ValueError):
            embed(["test"])
        self.assertEqual(len(json.loads(embed(["test"])[0])), 768)
