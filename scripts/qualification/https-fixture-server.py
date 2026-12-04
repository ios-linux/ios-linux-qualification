"""Serve one deterministic iOS qualification payload over runner-local TLS."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import ssl
import sys


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/synthetic":
            self.send_error(404)
            return
        body = b"synthetic-qualification-response\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(f"fixture_response status=200 tls={self.connection.version()} bytes={len(body)}", flush=True)


directory = Path(sys.argv[1])
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.minimum_version = ssl.TLSVersion.TLSv1_2
context.load_cert_chain(directory / "server.pem", directory / "server.key")
with HTTPServer(("127.0.0.1", 0), FixtureHandler) as server:
    server.socket = context.wrap_socket(server.socket, server_side=True)
    (directory / "port").write_text(f"{server.server_address[1]}\n")
    server.serve_forever()
