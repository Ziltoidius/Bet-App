"""Serve only the built React assets. All data access goes through Django."""

from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"
PORT = 5173
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("dist/app.js", "text/javascript"),
    "/app.css": ("dist/app.css", "text/css"),
}


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            return self.send_error(403)
        if self.path not in FILES:
            return self.send_error(404)
        path, mime = FILES[self.path]
        body = (ROOT / path).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)
        return None


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.serve_forever()
