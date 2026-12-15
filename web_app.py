import json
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


class OfferServer(ThreadingHTTPServer):
    def __init__(self, port, store_path):
        self.store = OfferStore(store_path)
        super().__init__(("127.0.0.1", port), OfferHandler)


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

    def local_request(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            hosts.update(("127.0.0.1", "localhost"))
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host in hosts and (origin is None or origin == f"http://{host}"):
            return True
        self.json_response(HTTPStatus.FORBIDDEN, {"error": "Open the local address printed by the app."})
        return False

    def do_GET(self):
        if not self.local_request():
            return
        path = urlsplit(self.path).path
        if path == "/api/offers":
            try:
                offers = self.server.store.list_offers()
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
            data = json.loads(body)
            offer = self.server.store.add_offer(data)
        except OfferLimitError as error:
            self.json_response(HTTPStatus.CONFLICT, {"error": str(error)})
        except (OfferStoreDataError, OSError) as error:
            self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not save the offer: {error}"})
        except (ValueError, RecursionError) as error:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        else:
            self.json_response(HTTPStatus.CREATED, asdict(offer))


def run_web(port=8000, store_path=DEFAULT_STORE):
    with OfferServer(port, store_path) as server:
        print(f"Open http://127.0.0.1:{server.server_port} to manage saved offers.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass



def _delete_offer(self):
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
    try:
        offer = self.server.store.delete_offer(int(raw_index))
    except IndexError:
        self.json_response(HTTPStatus.NOT_FOUND, {"error": "Saved offer not found."})
    except (OfferStoreDataError, OSError) as error:
        self.json_response(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not delete the offer: {error}"})
    else:
        self.json_response(HTTPStatus.OK, asdict(offer))


OfferHandler.do_DELETE = _delete_offer
