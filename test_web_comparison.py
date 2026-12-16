import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from web_app import OfferServer
from offer_store import OfferStore


CLIENT_ID = "a" * 32


class LocalComparisonTests(unittest.TestCase):
    def test_saved_offers_are_separate_per_browser_client(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        store_path = Path(directory.name) / "offers.json"
        server = OfferServer(0, store_path)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        legacy_offer = {"Company_name": "Existing offer", "Base_pay": 100000,
                        "Bonus": 0, "Equity_value": 0, "Remote_policy": "remote"}
        OfferStore(store_path).add_offer(legacy_offer)

        def request(client_id, method, path, payload=None):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                body = json.dumps(payload) if payload is not None else None
                headers = {"X-Offer-Client-ID": client_id}
                if payload is not None:
                    headers["Content-Type"] = "application/json"
                connection.request(method, path, body, headers)
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        first_id = "a" * 32
        second_id = "b" * 32
        status, first_offers = request(first_id, "GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in first_offers], ["Existing offer"])

        second_offer = {**legacy_offer, "Company_name": "Second browser offer"}
        status, _ = request(second_id, "POST", "/api/offers", second_offer)
        self.assertEqual(status, 201)
        status, first_offers = request(first_id, "GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in first_offers], ["Existing offer"])
        status, second_offers = request(second_id, "GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in second_offers], ["Second browser offer"])

    def test_private_lan_host_is_allowed_only_for_local_requests(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        server = OfferServer(0, Path(directory.name) / "offers.json", host="0.0.0.0")
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(host_header, origin=None):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                headers = {"Host": host_header, "X-Offer-Client-ID": CLIENT_ID}
                if origin is not None:
                    headers["Origin"] = origin
                connection.request("GET", "/api/offers", headers=headers)
                response = connection.getresponse()
                return response.status
            finally:
                connection.close()

        lan_host = f"192.168.1.25:{server.server_port}"
        self.assertEqual(request(lan_host, f"http://{lan_host}"), 200)
        self.assertEqual(request(f"198.51.100.25:{server.server_port}"), 403)
        self.assertEqual(request(lan_host, "http://attacker.example"), 403)

    def test_update_saved_offer_through_local_server(self):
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
                connection.request(method, path, body, {
                    "Content-Type": "application/json", "X-Offer-Client-ID": CLIENT_ID,
                })
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        original = {"Company_name": "Amazon", "Base_pay": 150000, "Bonus": 10000,
                    "Equity_value": 5000, "Remote_policy": "hybrid"}
        status, _ = request("POST", "/api/offers", original)
        self.assertEqual(status, 201)
        status, _ = request("POST", "/api/offers", {
            "Company_name": "Google", "Base_pay": 120000, "Bonus": 0,
            "Equity_value": 0, "Remote_policy": "remote",
        })
        self.assertEqual(status, 201)

        status, updated = request("PUT", "/api/offers/0", {
            **original, "Company_name": "Amazon Updated", "Base_pay": 180000,
        })
        self.assertEqual(status, 200)
        self.assertEqual(updated["Company_name"], "Amazon Updated")
        self.assertEqual(updated["Base_pay"], 180000)
        status, remaining = request("GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in remaining], ["Amazon Updated", "Google"])
        status, error = request("PUT", "/api/offers/9", original)
        self.assertEqual(status, 404)

    def test_delete_selected_offer_through_local_server(self):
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
                connection.request(method, path, body, {
                    "Content-Type": "application/json", "X-Offer-Client-ID": CLIENT_ID,
                })
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()

        for name in ["Amazon", "Google"]:
            status, _ = request("POST", "/api/offers", {
                "Company_name": name, "Base_pay": 100000, "Bonus": 0,
                "Equity_value": 0, "Remote_policy": "remote",
            })
            self.assertEqual(status, 201)

        status, deleted = request("DELETE", "/api/offers/0")
        self.assertEqual(status, 200)
        self.assertEqual(deleted["Company_name"], "Amazon")
        status, remaining = request("GET", "/api/offers")
        self.assertEqual(status, 200)
        self.assertEqual([offer["Company_name"] for offer in remaining], ["Google"])
        status, error = request("DELETE", "/api/offers/9")
        self.assertEqual(status, 404)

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
                connection.request(method, path, body, {
                    "Content-Type": "application/json", "X-Offer-Client-ID": CLIENT_ID,
                })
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
