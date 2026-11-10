"""GET /api/health — tells the page whether live AI is set up (never reveals the key)."""
import json
import os
from http.server import BaseHTTPRequestHandler


def handle(method, headers, body: bytes):
    return 200, {
        "ok": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "needs_code": bool(os.environ.get("DEMO_ACCESS_CODE")),
        "fast_model": os.environ.get("FAST_MODEL", "claude-haiku-5-5"),
        "strong_model": os.environ.get("STRONG_MODEL", "claude-sonnet-5-5"),
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, payload = handle("GET", self.headers, b"")
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("cache-control", "no-store")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
