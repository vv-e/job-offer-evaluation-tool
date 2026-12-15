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


        status, deleted = request("DELETE", "/api/offers/0")
        self.assertEqual(status, 200)
        self.assertEqual(deleted["Company_name"], "First")
        status, remaining = request("GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in remaining], ["Second"])
        status, error = request("DELETE", "/api/offers/9")
        self.assertEqual(status, 404)
