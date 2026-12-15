import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app
from test_review import fixture


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, headers={"X-Vault": "local"})
        self.data, self.papers, _ = fixture()

    @patch("workspace.connect")
    def test_duplicate_pdf_is_not_indexed_twice(self, connect):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchone.side_effect = [("id",), None]
        files = {"file": ("research.pdf", self.data, "application/pdf")}
        first = self.client.post("/api/upload", files=files).json()
        second = self.client.post("/api/upload", files=files).json()
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        self.assertEqual(first["id"], second["id"])
        db.cursor.return_value.executemany.assert_called_once()

    def test_invalid_file(self):
        response = self.client.post("/api/upload", files={"file": ("bad.pdf", b"test")})
        self.assertEqual(response.status_code, 422)

    @patch("workspace.paper")
    def test_preview(self, paper):
        paper.return_value = ("test.pdf", self.data)
        result = self.client.post("/api/preview", json={"key": "a123", "page": 2,
                                                        "text": self.papers["a123"][0][2]})
        self.assertEqual(result.headers["x-match"], "1")
        self.assertTrue(result.content.startswith(b"\x89PNG"))

    @patch("workspace.passages")
    def test_matrix(self, passages):
        passages.side_effect = self.papers.__getitem__
        result = self.client.post("/api/compare", json={"keys": list(self.papers)})
        self.assertEqual(len(result.json()["table"]), 2)
        duplicate = self.client.post("/api/compare", json={"keys": ["a", "a"]})
        self.assertEqual(duplicate.status_code, 422)

    @patch("workspace.connect")
    @patch("api.search")
    @patch("workspace.generate")
    def test_follow_up_uses_scoped_history(self, generate, search, connect):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchall.return_value = [
            (7, "What method?", "Method [1]", self.papers["a123"])]
        db.execute.return_value.fetchone.return_value = (8,)
        search.return_value = {"hits": []}
        generate.return_value = "Images [1]"
        result = self.client.post("/api/chat", json={"key":"a123","text":"What data?"})
        self.assertEqual(db.execute.call_args_list[0].args[1][0], "a123")
        self.assertIn("What method?", generate.call_args.args[0])
        self.assertEqual(result.json()["hits"][0][-1], "a123")
        self.assertEqual(db.execute.call_args.args[1][0], "a123")
        self.assertEqual(result.json()["id"], 8)

    @patch("workspace.history", return_value=[])
    @patch("api.search", return_value={"hits":[]})
    @patch("workspace.generate")
    def test_no_evidence_no_answer(self, generate, search, history):
        result = self.client.post("/api/chat", json={"key":"b456","text":"What data?"})
        self.assertEqual(result.status_code, 422)
        history.assert_called_once_with("b456")
        generate.assert_not_called()
