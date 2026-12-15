import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app, fuse, library, metadata


class DiscoveryTests(unittest.TestCase):
    def test_fusion_rewards_agreement(self):
        self.assertEqual(fuse(["a", "b"], ["c", "b"]), ["b", "a", "c"])
        self.assertEqual(fuse(["x", "x"]), ["x"])

    def test_only_confirmed_references(self):
        rows = [("a", "A", {"refs": ["10.1234/b"]}, ""),
                ("b", "B", {"doi": "10.1234/b"}, ""),
                ("c", "C", None, "doi 10.1234/b.")]
        a, b, c = library(rows)
        self.assertEqual(a["links"], ["b"])
        self.assertEqual(c["guess"], "10.1234/b")
        self.assertFalse(b["links"])

    @patch("api.fetch")
    def test_provider_fallback(self, fetch):
        fetch.side_effect = [{"message": {"reference": [{"DOI": "10.1234/X"}]}}, OSError()]
        result = metadata("10.1234/test")
        self.assertEqual(result["refs"], ["10.1234/x"])
        self.assertEqual(result["sources"], ["Crossref"])

    def test_origin_and_input(self):
        client = TestClient(app)
        self.assertEqual(client.post("/api/search", json={"text":"x"}).status_code, 403)
        self.assertEqual(client.get("/api/papers", headers={"Origin":"https://example.org"}).status_code, 403)
        self.assertEqual(client.post("/api/papers/a", headers={"X-Vault":"local"},
                                     json={"doi":"invalid"}).status_code, 422)

    @patch("api.semantic", side_effect=OSError())
    @patch("api.connect")
    def test_offline_search(self, connect, semantic):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchall.return_value = [("A", 4, "sample dataset", "key")]
        response = TestClient(app).post("/api/search", headers={"X-Vault":"local"},
                                        json={"text":"dataset"})
        self.assertEqual(response.json()["hits"][0][1], 4)
        self.assertIn("Keyword", response.json()["mode"])
