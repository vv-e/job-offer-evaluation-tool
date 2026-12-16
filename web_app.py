import json
import ipaddress
import os
import re
import socket
import shutil
from threading import Lock
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from comparison import ApiValidationError, compare_payload, parse_compare_body
from offer_store import OfferLimitError, OfferStore, OfferStoreDataError


PROJECT_DIR = Path(__file__).resolve().parent
ASSETS = {
    "/": ("static/index.html", "text/html; charset=utf-8"),
    "/style.css": ("static/style.css", "text/css; charset=utf-8"),
    "/app.js": ("static/app.js", "text/javascript; charset=utf-8"),
    "/weights": ("frontend/index.html", "text/html; charset=utf-8"),
    "/weights.js": ("frontend/weights.js", "text/javascript; charset=utf-8"),
}
DEFAULT_STORE = Path.home() / ".local" / "share" / "job-offer-evaluation-tool" / "offers.json"
PRIVATE_NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def is_private_lan_address(address):
    return address.version == 4 and any(address in network for network in PRIVATE_NETWORKS)


class OfferServer(ThreadingHTTPServer):
    def __init__(self, port, store_path, host="127.0.0.1"):
        self.store = OfferStore(store_path)
        if host not in {"127.0.0.1", "0.0.0.0"}:
            raise ValueError("Host must be 127.0.0.1 or 0.0.0.0.")
        super().__init__((host, port), OfferHandler)
        self.store_path = Path(store_path)
        self.client_stores = self.store_path.parent / "offer_clients"
        self.legacy_owner_file = self.client_stores / "legacy_owner.txt"
        self.store_setup_lock = Lock()

    def store_for_client(self, client_id):
        if not re.fullmatch(r"[a-f0-9]{32}", client_id or ""):
            raise ValueError("This browser has an invalid local device ID. Reload the page to create a new one.")
        self.client_stores.mkdir(parents=True, exist_ok=True)
        client_path = self.client_stores / f"{client_id}.json"
        with self.store_setup_lock:
            if not self.legacy_owner_file.exists():
                if self.store_path.exists() and not client_path.exists():
                    shutil.copy2(self.store_path, client_path)
                self.legacy_owner_file.write_text(client_id, encoding="ascii")
        return OfferStore(client_path)


class OfferHandler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body, *, inline_styles=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        if inline_styles:
            policy += "; style-src 'self' 'unsafe-inline'"
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def json_response(self, status, payload):
        self.respond(status, "application/json", json.dumps(payload).encode("utf-8"))

    def client_store(self):
        try:
            return self.server.store_for_client(self.headers.get("X-Offer-Client-ID", ""))
        except ValueError as error:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return None

    def local_request(self):
        port = self.server.server_port
        host_header = self.headers.get("Host", "")
        try:
            parsed_host = urlsplit(f"//{host_header}")
            hostname = parsed_host.hostname
            valid_port = parsed_host.port == port
            if hostname in {"localhost", "127.0.0.1"}:
                valid_host = valid_port
            else:
                address = ipaddress.ip_address(hostname or "")
                valid_host = valid_port and is_private_lan_address(address)
        except ValueError:
            valid_host = False

        try:
            client = ipaddress.ip_address(self.client_address[0])
            local_client = client.is_loopback or is_private_lan_address(client)
        except ValueError:
            local_client = False

        origin = self.headers.get("Origin")
        if valid_host and local_client and (origin is None or origin == f"http://{host_header}"):
            return True
        self.json_response(HTTPStatus.FORBIDDEN, {"error": "Open this app from localhost or a private local network address."})
        return False

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path == "/api/offers":
            store = self.client_store()
            if store is None:
                return
            try:
                offers = store.list_offers()
            except (OSError, ValueError) as error:
                self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not read saved offers: {error}"})
                return
            self.json_response(HTTPStatus.OK, [asdict(offer) for offer in offers])
            return
        if path not in ASSETS:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        name, content_type = ASSETS[path]
        self.respond(HTTPStatus.OK, content_type, (PROJECT_DIR / name).read_bytes(), inline_styles=path == "/weights")

    def do_POST(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path not in ("/api/offers", "/api/compare"):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if path == "/api/offers" and self.headers.get_content_type() != "application/json":
            self.json_response(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Send the offer as JSON."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if path == "/api/offers" and length <= 0:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": "The offer is empty."})
            return
        if length > 1024 * 1024:
            error = {"error": "This offer exceeds the 1 MiB request limit."}
            if path == "/api/compare":
                error = {"error": "PAYLOAD_TOO_LARGE", "message": "This comparison exceeds the 1 MiB request limit.", "details": {}}
            self.json_response(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, error)
            return
        body = self.rfile.read(max(0, length))
        if path == "/api/compare":
            try:
                result = compare_payload(parse_compare_body(body))
            except ApiValidationError as error:
                self.json_response(HTTPStatus.BAD_REQUEST, error.payload())
            else:
                self.json_response(HTTPStatus.OK, result)
            return
        try:
            store = self.client_store()
            if store is None:
                return
            data = json.loads(body)
            offer = store.add_offer(data)
        except OfferLimitError as error:
            self.json_response(HTTPStatus.CONFLICT, {"error": str(error)})
        except (OfferStoreDataError, OSError) as error:
            self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not save the offer: {error}"})
        except (ValueError, RecursionError) as error:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        else:
            self.json_response(HTTPStatus.CREATED, asdict(offer))

    def do_DELETE(self):
        if not self.local_request():
            return
        prefix = "/api/offers/"
        path = urlsplit(self.path).path
        if not path.startswith(prefix):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        raw_index = path[len(prefix):]
        if not raw_index.isdecimal():
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": "Offer index must be a non-negative integer."})
            return
        store = self.client_store()
        if store is None:
            return
        try:
            offer = store.delete_offer(int(raw_index))
        except IndexError:
            self.json_response(HTTPStatus.NOT_FOUND, {"error": "Saved offer not found."})
        except (OfferStoreDataError, OSError) as error:
            self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not delete the offer: {error}"})
        else:
            self.json_response(HTTPStatus.OK, asdict(offer))

    def do_PUT(self):
        if not self.local_request():
            return
        prefix = "/api/offers/"
        path = urlsplit(self.path).path
        if not path.startswith(prefix):
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        raw_index = path[len(prefix):]
        if not raw_index.isdecimal():
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": "Offer index must be a non-negative integer."})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_response(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Send the offer as JSON."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": "The offer is empty."})
            return
        if length > 1024 * 1024:
            self.json_response(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "This offer exceeds the 1 MiB request limit."})
            return
        try:
            store = self.client_store()
            if store is None:
                return
            data = json.loads(self.rfile.read(length))
            offer = store.update_offer(int(raw_index), data)
        except IndexError:
            self.json_response(HTTPStatus.NOT_FOUND, {"error": "Saved offer not found."})
        except (OfferStoreDataError, OSError) as error:
            self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not update the offer: {error}"})
        except (ValueError, RecursionError) as error:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        else:
            self.json_response(HTTPStatus.OK, asdict(offer))


def run_web(port=8000, store_path=DEFAULT_STORE, host=None):
    host = host or os.environ.get("JOB_OFFER_HOST", "127.0.0.1")
    with OfferServer(port, store_path, host=host) as server:
        print(f"Open http://127.0.0.1:{server.server_port} to manage saved offers.", flush=True)
        if host == "0.0.0.0":
            addresses = set()
            try:
                for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM):
                    address = ipaddress.IPv4Address(result[4][0])
                    if address.is_private and not address.is_loopback:
                        addresses.add(str(address))
            except OSError:
                pass
            for address in sorted(addresses):
                print(f"Phone access (same Wi-Fi): http://{address}:{server.server_port}", flush=True)
            if not addresses:
                print("For phone access, run 'ipconfig' and use the computer's IPv4 address with this port.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
