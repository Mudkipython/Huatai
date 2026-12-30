"""Read-only readiness probe behind the Instabox private port."""
import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo


class Probe(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # never log private query strings

    def do_GET(self):
        now = datetime.now(ZoneInfo("Asia/Shanghai"))
        try:
            data = json.loads(Path("state/universe.json").read_text())
            ready = data["date"] == now.date().isoformat() and len(data["codes"]) >= 2600
        except (OSError, ValueError, KeyError, TypeError):
            ready = False
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b"ready" if ready else b"warming")


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 18462), Probe).serve_forever()
