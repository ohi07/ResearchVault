import io
import unittest
import zipfile

from reportlab.pdfgen.canvas import Canvas
from core import citation, extract
from review import csv_export, matrix, project, render


def fixture():
    papers, refs = {}, {}
    for key in ("a123", "b456"):
        buf = io.BytesIO()
        canvas = Canvas(buf)
        canvas.setTitle("Research & development")
        canvas.showPage()
        canvas.drawString(50, 700, "Methods use images. Results show 85% accuracy.")
        canvas.save()
        data = buf.getvalue()
        title = "=test_file.pdf"
        papers[key] = [(title, page, text, key) for page, text in extract(data)]
        refs[key] = citation(data, key, title)[1]
    return data, papers, refs


class ReviewTests(unittest.TestCase):
    def test_sources(self):
        _, papers, _ = fixture()
        table, hits = matrix(papers, "accuracy")
        self.assertEqual(len(hits), 2)
        self.assertTrue(table[1]["Focus"].startswith("[2] p. 2"))
        self.assertEqual(table[0]["Limitations"], "No keyword match")
        self.assertIn(b"'=test_file", csv_export(table))

    def test_render(self):
        data, papers, _ = fixture()
        image, found = render(data, 2, papers["a123"][0][2])
        self.assertTrue(found)
        self.assertGreater(image.width, 100)
        self.assertFalse(render(data, 1, "other passage")[1])

    def test_export(self):
        _, papers, refs = fixture()
        with zipfile.ZipFile(io.BytesIO(project(matrix(papers, "")[0], refs))) as archive:
            self.assertEqual(set(archive.namelist()), {"main.tex", "references.bib"})
            self.assertIn(rb"85\%", archive.read("main.tex"))
            for key in refs:
                self.assertIn(("rv"+key).encode(), archive.read("references.bib"))
