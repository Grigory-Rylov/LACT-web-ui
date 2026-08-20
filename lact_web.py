#!/usr/bin/env python3
"""LACT web bridge: serves a full web GUI and proxies HTTP /api -> LACT daemon JSON API (TCP)."""

import base64
import hmac
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = os.path.join(BASE_DIR, "index.html")

LACT_HOST = os.environ.get("LACT_HOST", "127.0.0.1")
LACT_PORT = int(os.environ.get("LACT_PORT", "12853"))
HTTP_BIND = os.environ.get("LACTWEB_BIND", "0.0.0.0")
HTTP_PORT = int(os.environ.get("LACTWEB_PORT", "8080"))

USER = os.environ.get("LACTWEB_USER", "admin")
PASS = os.environ.get("LACTWEB_PASS", "")
AUTH = os.environ.get("LACTWEB_AUTH", "1") == "1"


def lact_request(payload: dict) -> dict:
    """Send one JSON request over TCP to the LACT daemon and return its response."""
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\n"
    with socket.create_connection((LACT_HOST, LACT_PORT), timeout=10) as sock:
        sock.settimeout(15)
        sock.sendall(data)
        buf = b""
        while b"\n" not in buf:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buf += chunk
    line = buf.split(b"\n", 1)[0]
    return json.loads(line.decode("utf-8"))


class Handler(BaseHTTPRequestHandler):
    server_version = "lact-web/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.client_address[0], fmt % args))

    def _auth_ok(self) -> bool:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            user, _, pw = base64.b64decode(header[6:]).decode("utf-8").partition(":")
        except Exception:
            return False
        return hmac.compare_digest(user, USER) and hmac.compare_digest(pw, PASS)

    def _require_auth(self) -> bool:
        if not AUTH or self._auth_ok():
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="lact"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def _json(self, status: int, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._require_auth():
            return
        if self.path in ("/", "/index.html"):
            try:
                with open(INDEX_FILE, "rb") as f:
                    body = f.read()
            except OSError:
                self._json(500, {"status": "error", "data": "index.html not found"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._json(404, {"status": "error", "data": "not found"})

    def do_POST(self):
        if not self._require_auth():
            return
        if self.path != "/api":
            self._json(404, {"status": "error", "data": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            payload = json.loads(body.decode("utf-8"))
        except Exception as exc:
            self._json(400, {"status": "error", "data": f"bad request: {exc}"})
            return
        try:
            resp = lact_request(payload)
        except Exception as exc:
            self._json(502, {"status": "error", "data": f"lact daemon error: {exc}"})
            return
        self._json(200, resp)


def main():
    if AUTH and not PASS:
        sys.stderr.write("LACTWEB_PASS is empty; set credentials first\n")
        sys.exit(1)
    server = ThreadingHTTPServer((HTTP_BIND, HTTP_PORT), Handler)
    print(f"lact-web listening on {HTTP_BIND}:{HTTP_PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()