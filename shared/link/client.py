"""Bounded direct requests. Never forward tokens via redirects or environment proxies."""

import gzip
import http.client
import io
import json
import ssl
from urllib.parse import urlsplit

from .protocol import MAX_REPORT, encode, sha


class Client:
    def __init__(self, url, token, ca=None):
        target = urlsplit(url)
        if (
            target.path not in ("", "/")
            or target.query
            or target.fragment
            or target.username
            or not target.hostname
        ):
            raise ValueError("Expected drone origin")
        if len(token) < 32 or not token.isascii():
            raise ValueError("Missing drone token")
        self.host = target.hostname
        self.port = target.port
        self.context = None
        if target.scheme == "https":
            self.context = ssl.create_default_context(cafile=ca)
        elif target.scheme != "http" or self.host != "127.0.0.1":
            raise ValueError("Remote drone requests require HTTPS")
        self.headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}

    def call(self, path, body=None, *, binary=False):
        if self.context:
            conn = http.client.HTTPSConnection(self.host, self.port, timeout=15, context=self.context)
        else:
            conn = http.client.HTTPConnection(self.host, self.port, timeout=15)
        try:
            conn.request(
                "GET" if body is None else "POST",
                "/v1/" + path,
                None if body is None else encode(body),
                self.headers,
            )
            response = conn.getresponse()
            limit = MAX_REPORT + 65536 if binary else 1024**2
            data = response.read(limit + 1)
            if len(data) > limit or int(response.getheader("Content-Length", "-1")) != len(data):
                raise ValueError("Incomplete or oversized drone response")
            if response.status != 200:
                raise ValueError(json.loads(data)["error"])
            return data if binary else json.loads(data)
        finally:
            conn.close()

    def download(self, item):
        if not 0 < item["size"] <= MAX_REPORT:
            raise ValueError("Invalid report length")
        blob = self.call("reports/" + item["transfer_id"], binary=True)
        with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
            data = stream.read(MAX_REPORT + 1)
        if len(data) != item["size"] or sha(data) != item["sha256"]:
            raise ValueError("Report integrity failure")
        return data
