"""HTTP server entrypoint for Graminova AI (serves static frontend + REST APIs)."""

import os
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend import admin_api, db, student_api

FRONTEND_DIR = Path(__file__).resolve().parent.parent


class GraminovaHandler(SimpleHTTPRequestHandler):
    """Unified handler for static frontend assets and /api/* endpoints."""

    def end_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def _dispatch_api(self, method: str) -> bool:
        if student_api.handle_api_request(self, method):
            return True
        if admin_api.handle_api_request(self, method):
            return True
        return False

    def do_GET(self) -> None:
        if self._dispatch_api("GET"):
            return
        super().do_GET()

    def do_POST(self) -> None:
        if not self._dispatch_api("POST"):
            admin_api._send_json(self, HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

    def do_PUT(self) -> None:
        if not self._dispatch_api("PUT"):
            admin_api._send_json(self, HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})

    def do_DELETE(self) -> None:
        if not self._dispatch_api("DELETE"):
            admin_api._send_json(self, HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})


def run_server(host: str = "127.0.0.1", port: int | None = None) -> None:
    db.init_db()
    resolved_port = port if port is not None else int(os.environ.get("PORT", "8000"))
    handler_cls = partial(GraminovaHandler, directory=str(FRONTEND_DIR))
    server = ThreadingHTTPServer((host, resolved_port), handler_cls)
    print(f"Graminova AI server running at http://{host}:{resolved_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
