"""Minimal S3 client (stdlib): HEAD and PUT with AWS Signature Version 4, path-style URLs.

Enough for uploading bronze originals to any S3-compatible store (SeaweedFS locally,
ADR-012) without adding a dependency. Uses only the standard S3 API.
"""
from __future__ import annotations

import hashlib
import hmac
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit

from .connectors.base import TransientError
from .httpclient import PermanentFetchError

EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()
RETRYABLE = {408, 429, 500, 502, 503, 504}


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sign(method: str, host: str, path: str, query: str, headers: dict[str, str], payload_sha256: str,
         access_key: str, secret_key: str, region: str, now: datetime, service: str = "s3") -> dict[str, str]:
    """Return headers including Authorization for one request (AWS SigV4)."""
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    day = now.strftime("%Y%m%d")
    all_headers = {k.lower(): " ".join(str(v).split()) for k, v in headers.items()}
    all_headers.update({"host": host, "x-amz-content-sha256": payload_sha256, "x-amz-date": amz_date})
    names = sorted(all_headers)
    canonical = "\n".join([
        method,
        quote(path, safe="/-_.~"),
        query,
        "".join(f"{n}:{all_headers[n]}\n" for n in names),
        ";".join(names),
        payload_sha256,
    ])
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret_key).encode(), day), region), service), "aws4_request")
    signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    all_headers["authorization"] = (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
                                    f"SignedHeaders={';'.join(names)}, Signature={signature}")
    del all_headers["host"]  # urllib sets it from the URL, identically
    return all_headers


@dataclass(frozen=True)
class ObjectInfo:
    size: int
    etag: str
    metadata: dict[str, str]


class S3Client:
    def __init__(self, endpoint: str, access_key: str, secret_key: str, region: str = "us-east-1",
                 timeout: float = 60.0):
        parts = urlsplit(endpoint)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError(f"bad S3 endpoint: {endpoint!r}")
        self.endpoint = f"{parts.scheme}://{parts.netloc}"
        self.host = parts.netloc
        self.access_key, self.secret_key, self.region, self.timeout = access_key, secret_key, region, timeout

    def _request(self, method: str, bucket: str, key: str, body: bytes = b"", headers: dict | None = None,
                 payload_sha256: str | None = None):
        path = f"/{bucket}/{key}"
        signed = sign(method, self.host, path, "", headers or {}, payload_sha256 or hashlib.sha256(body).hexdigest(),
                      self.access_key, self.secret_key, self.region, datetime.now(timezone.utc))
        req = urllib.request.Request(self.endpoint + quote(path, safe="/-_.~"), data=body if method == "PUT" else None,
                                     method=method, headers=signed)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, dict(resp.headers.items())
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code == 404:
                return 404, {}
            detail = exc.read()[:300].decode("utf-8", "replace") if method != "HEAD" else ""
            err = f"S3 {method} {key}: HTTP {exc.code} {detail}".strip()
            raise (TransientError if exc.code in RETRYABLE else PermanentFetchError)(err) from exc
        except (urllib.error.URLError, socket.timeout, ConnectionError) as exc:
            raise TransientError(f"S3 {method} {key}: {exc}") from exc

    def head(self, bucket: str, key: str) -> ObjectInfo | None:
        status, h = self._request("HEAD", bucket, key, payload_sha256=EMPTY_SHA256)
        if status == 404:
            return None
        h = {k.lower(): v for k, v in h.items()}
        meta = {k[len("x-amz-meta-"):]: v for k, v in h.items() if k.startswith("x-amz-meta-")}
        return ObjectInfo(int(h.get("content-length", 0)), h.get("etag", "").strip('"'), meta)

    def put(self, bucket: str, key: str, body: bytes, content_type: str, metadata: dict[str, str]) -> str:
        """Upload; the store checks the body against its SHA-256. Returns the ETag."""
        headers = {"content-type": content_type, "content-length": str(len(body))}
        headers.update({f"x-amz-meta-{k}": v for k, v in metadata.items()})
        _, h = self._request("PUT", bucket, key, body, headers)
        return {k.lower(): v for k, v in h.items()}.get("etag", "").strip('"')
