"""Локальный просмотр данных и пересчёт без записи в репозиторий."""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .model import Config, simulate


ASSETS = {
    "index.html": "text/html",
    "app.js": "text/javascript",
    "data.js": "text/javascript",
    "general.js": "text/javascript",
    "style.css": "text/css",
    "station.svg": "image/svg+xml",
    "icon.svg": "image/svg+xml",
}


class Handler(BaseHTTPRequestHandler):
    def respond(self, body: bytes, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name = urlsplit(self.path).path.removeprefix("/") or "index.html"
        if name == "mode.js":
            self.respond(b"window.LOCAL_MODEL = true;", "text/javascript")
        elif name in ASSETS:
            path = Path(__file__).resolve().parents[1] / "docs" / name
            self.respond(path.read_bytes(), ASSETS[name])
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/simulate":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            params = json.loads(self.rfile.read(size))
            if not isinstance(params, dict):
                raise ValueError
            config = Config(**params)
        except (TypeError, ValueError, RecursionError):
            self.respond(b'{"error":"invalid parameters"}', status=400)
            return
        result = simulate(config)
        self.respond(json.dumps(result, separators=(",", ":")).encode())


def serve(port, open_browser=False):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Откройте {url}   Остановка — Ctrl+C", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
