"""Small authenticated survey API. Only the local ROS input may supply measurements."""

import gzip
import hmac
import json
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shared.link.protocol import MAX_CONTROL, encode


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        if self.server.tls:
            self.request = self.server.tls.wrap_socket(self.request, server_side=True)
        super().setup()

    def reply(self, status, content, compressed=False):
        data = gzip.compress(content, compresslevel=3) if compressed else encode(content)
        self.send_response(status)
        self.send_header("Content-Type", "application/gzip" if compressed else "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_api(self):
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), self.server.auth):
            return self.reply(401, {"error": "Authentication required"})
        survey = self.server.survey
        parts = self.path.split("/")
        try:
            if self.command == "GET":
                if self.path == "/v1/status":
                    return self.reply(200, survey.status())
                if self.path == "/v1/reports":
                    return self.reply(200, survey.state["finals"])
                if len(parts) == 4 and parts[1:3] == ["v1", "reports"]:
                    _, path = survey.final(parts[3])
                    return self.reply(200, path.read_bytes(), compressed=True)
            elif self.command == "POST":
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_CONTROL:
                    return self.reply(413, {"error": "Expected a bounded JSON request"})
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("Incomplete request")
                value = json.loads(raw)
                if not isinstance(value, dict):
                    raise ValueError("Object required")
                if self.path == "/v1/commands":
                    return self.reply(200, survey.command(value))
                if self.path == "/v1/ack":
                    item, _ = survey.final(value["transfer_id"])
                    if any(
                        value[k] != item[k] for k in ("run_id", "survey_id", "revision", "size", "sha256")
                    ):
                        raise ValueError("Receipt mismatch")
                    return self.reply(200, survey.final(item["transfer_id"], ack=True)[0])
            self.reply(404, {"error": "Unknown endpoint"})
        except (ValueError, KeyError, TypeError, RecursionError) as exc:
            self.reply(409, {"error": str(exc)[:200]})
        except OSError:
            self.reply(503, {"error": "Drone storage unavailable"})

    do_GET = do_POST = handle_api


def server(survey, host, port, token, cert=None, key=None):
    if len(token) < 32 or not token.isascii():
        raise ValueError("Supply a private token of at least 32 ASCII characters")
    tls = None
    if cert and key:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
    elif host != "127.0.0.1":
        raise ValueError("Remote listeners require a certificate and key")
    http = ThreadingHTTPServer((host, port), Handler)
    http.auth = ("Bearer " + token).encode()
    http.survey, http.tls = survey, tls
    return http
