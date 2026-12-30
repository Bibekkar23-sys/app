"""Hardened HTTP server entrypoint for Graminova AI (static frontend + REST APIs)."""

import os
import threading
import time
from collections import defaultdict, deque
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from backend import admin_api, db, otp_api, student_api

FRONTEND_DIR = Path(__file__).resolve().parent.parent

# Paths that must never be served as static files
_BLOCKED_PREFIXES = ("/backend", "/.git", "/.vscode", "/.env")
_BLOCKED_EXTENSIONS = (".py", ".pyc", ".db", ".sqlite", ".sqlite3", ".env", ".log", ".bak")

# Simple thread-safe per-IP sliding-window rate limiter
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMITS: dict[str, tuple[int, int]] = {
    "/api/admin/login": (10, 60),
    "/api/auth/login": (10, 60),
    "/api/auth/register": (6, 60),
    "/api/otp/send": (5, 300),
    "/api/otp/verify": (10, 300),
    "/api/student/otp/send": (5, 300),
    "/api/student/otp/verify": (10, 300),
}


def load_dotenv() -> None:
    """Minimal zero-dependency .env loader (does not overwrite existing env vars)."""
    env_path = FRONTEND_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _allowed_origins() -> set[str]:
    raw = os.environ.get("ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000")
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def _is_blocked_static_path(raw_path: str) -> bool:
    clean = unquote(urlparse(raw_path).path).replace("\\", "/").lower()
    if ".." in clean.split("/"):
        return True
    for part in clean.split("/"):
        if part.startswith(".") and part not in ("", "."):
            return True
    if any(clean == p or clean.startswith(p + "/") for p in _BLOCKED_PREFIXES):
        return True
    if clean.endswith(_BLOCKED_EXTENSIONS):
        return True
    return False


def _check_rate_limit(client_ip: str, path: str) -> bool:
    rule = _RATE_LIMITS.get(path)
    if not rule:
        return True
    max_requests, window_sec = rule
    now = time.time()
    key = f"{client_ip}:{path}"
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[key]
        while bucket and bucket[0] <= now - window_sec:
            bucket.popleft()
        if len(bucket) >= max_requests:
            return False
        bucket.append(now)
        return True


class GraminovaHandler(SimpleHTTPRequestHandler):
    """Unified hardened handler for static frontend assets and /api/* endpoints."""

    def end_headers(self) -> None:
        origin = (self.headers.get("Origin") or "").rstrip("/")
        if origin and origin in _allowed_origins():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def _dispatch_api(self, method: str) -> bool:
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            client_ip = self.client_address[0] if self.client_address else "unknown"
            if not _check_rate_limit(client_ip, path):
                admin_api._send_json(
                    self,
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {"error": "Too many requests. Please wait and try again."},
                )
                return True
        if otp_api.handle_api_request(self, method):
            return True
        if student_api.handle_api_request(self, method):
            return True
        if admin_api.handle_api_request(self, method):
            return True
        return False

    def do_GET(self) -> None:
        if self._dispatch_api("GET"):
            return
        if _is_blocked_static_path(self.path):
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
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
    load_dotenv()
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
