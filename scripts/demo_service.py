"""Loopback-only demo. A local file requests a graceful, simulated outage."""

import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

data = Path(__file__).resolve().parents[1] / "data"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"infraguard-ok")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 18761), Handler) as server:
        server.timeout = 0.2
        stop = data / "stop"
        stop.unlink(missing_ok=True)
        print("Demo listening at http://127.0.0.1:18761/health", flush=True)
        while not stop.exists():
            server.handle_request()
        stop.unlink(missing_ok=True)
    (data / "failure").write_text(str(time.time()))
