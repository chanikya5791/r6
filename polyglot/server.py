"""ShopLite customer delivery profiles backed by SQLite."""
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

DB = os.environ.get("PROFILES_DB", "profiles.sqlite3")


class Profiles(BaseHTTPRequestHandler):
    def respond(self, status, body=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Request-Id", self.headers.get("X-Request-Id", ""))
        self.end_headers()
        if body is not None:
            self.wfile.write(json.dumps(body).encode())

    def dispatch(self):
        path = urlsplit(self.path).path
        if path == "/health" and self.command == "GET":
            return self.respond(200, {"status": "ok"})
        if not path.startswith("/profiles/") or path.count("/") != 2:
            return self.respond(404, {"error": "not_found"})
        customer = path.rsplit("/", 1)[1]
        if not customer or len(customer) > 64:
            return self.respond(400, {"error": "invalid_customer"})
        with sqlite3.connect(DB, timeout=5) as db:
            if self.command == "PUT":
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= size <= 8192:
                        raise ValueError()
                    profile = json.loads(self.rfile.read(size))
                    channels = profile["channels"]
                    if not isinstance(channels, list) or len(channels) > 2 or any(c not in ("email", "sms") for c in channels) or len(set(channels)) != len(channels):
                        raise ValueError()
                except (KeyError, ValueError, TypeError):
                    return self.respond(400, {"error": "invalid_channels"})
                db.execute("INSERT INTO profiles VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET channels=excluded.channels",
                           (customer, json.dumps(channels)))
                db.commit()
            elif self.command == "DELETE":
                db.execute("DELETE FROM profiles WHERE id=?", (customer,))
                db.commit()
                return self.respond(204)
            row = db.execute("SELECT channels FROM profiles WHERE id=?", (customer,)).fetchone()
            return self.respond(200, {"customerId": customer, "channels": json.loads(row[0]) if row else []})

    do_GET = do_PUT = do_DELETE = dispatch


if __name__ == "__main__":
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, channels TEXT NOT NULL)")
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PROFILES_PORT", "18106"))), Profiles).serve_forever()
