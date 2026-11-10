"""Run the demo on your own machine, with the same /api routes Vercel uses.

    pip install -r requirements.txt
    python dev_server.py            # then open http://localhost:8000

Put ANTHROPIC_API_KEY (and optionally DEMO_ACCESS_CODE) in a .env.local file next to this one,
or export them in your shell. Without a key the app still runs, with recorded readings.
"""
import importlib.util
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))


def load_env_file(path):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_api(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "api", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


load_env_file(os.path.join(ROOT, ".env.local"))
APIS = {name: load_api(name) for name in ("health", "extract", "narrate")}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def _api(self, method):
        name = self.path.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
        mod = APIS.get(name)
        if not mod:
            return self.send_error(404)
        body = self.rfile.read(int(self.headers.get("content-length") or 0)) if method == "POST" else b""
        status, payload = mod.handle(method, self.headers, body)
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._api("GET")
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._api("POST")
        self.send_error(405)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    key = "set" if os.environ.get("ANTHROPIC_API_KEY") else "NOT set (replay mode)"
    print(f"Surveyor.ai demo on http://localhost:{port}  ·  ANTHROPIC_API_KEY {key}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
