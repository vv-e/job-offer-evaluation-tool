import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from web_app import OfferServer


class LocalComparisonTests(unittest.TestCase):
    def test_rank_saved_offers_through_the_local_server(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        server = OfferServer(0, Path(directory.name) / "offers.json")
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(method, path, payload=None):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                body = json.dumps(payload) if payload is not None else None
                connection.request(method, path, body, {"Content-Type": "application/json"})
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        for name, salary, remote in [("First", 150000, "onsite"), ("Second", 80000, "remote")]:
            status, _ = request("POST", "/api/offers", {
                "Company_name": name, "Base_pay": salary, "Bonus": 0,
                "Equity_value": 0, "Remote_policy": remote,
            })
            self.assertEqual(status, 201)

        status, offers = request("GET", "/api/offers")
        self.assertEqual(status, 200)
        for weight, expected in [("Base_pay", "First"), ("Remote_policy", "Second")]:
            with self.subTest(weight=weight):
                status, result = request("POST", "/api/compare", {
                    "offers": offers, "weights": {weight: 100},
                })
                self.assertEqual(status, 200)
                self.assertEqual(result["results"][0]["Company_name"], expected)
                self.assertEqual(result["results"][0]["score_float"], 100)

        status, error = request("POST", "/api/compare", {"offers": []})
        self.assertEqual(status, 400)
        self.assertEqual(error["error"], "EMPTY_OFFERS")
        self.assertEqual(error["details"]["min_allowed"], 1)

        def text(path):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                return response.read().decode()
            finally:
                connection.close()

        html = text("/weights")
        source = text("/weights.js")
        self.assertIn("rank-chart", html)
        self.assertIn("mobile-cards", html)
        for marker in ("category_breakdown", "normalized_values", "rankedChart", "score_float"):
            self.assertIn(marker, source)
