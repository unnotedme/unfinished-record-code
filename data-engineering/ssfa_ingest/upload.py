"""Copy bronze originals and their sidecars from <data>/bronze/ to the S3 bucket.

Keys are the paths under the data root (bronze/<source>/<sha[:2]>/<sha>.<ext>), the same
values core.document_files.file_uri holds, so the database points at the bucket unchanged.

Rules (ADR-005):
* Every original is checked against the SHA-256 in its file name before anything is sent;
  one bad file stops the whole upload.
* An object already in the bucket with the same SHA-256 is skipped. A different object under
  the same key is an error: originals are never overwritten.
* Each upload sends its SHA-256 for the store to check, and is read back (size, ETag) after.
* snapshots.jsonl is not uploaded: it is a mutable log, and its contents are in audit tables.
"""
from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from .connectors.base import TransientError

SHA_NAME = re.compile(r"^([0-9a-f]{64})\.[a-z0-9]+$")
CONTENT_TYPES = {".xml": "application/xml", ".json": "application/json", ".html": "text/html", ".pdf": "application/pdf"}


class UploadError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__(f"{len(problems)} problem(s):\n  " + "\n  ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Item:
    key: str
    path: Path
    sha256: str
    content_type: str


@dataclass
class UploadReport:
    uploaded: int = 0
    already_there: int = 0
    bytes_sent: int = 0
    errors: list[str] = field(default_factory=list)


def plan_upload(data: str | Path, sources: list[str] | None = None) -> list[Item]:
    data = Path(data).resolve()
    bronze = data / "bronze"
    if sources is None:
        sources = sorted(p.name for p in bronze.iterdir() if p.is_dir()) if bronze.is_dir() else []
    items, problems = [], []
    for source in sources:
        folder = bronze / source
        if not folder.is_dir():
            problems.append(f"{source}: no bronze folder at {folder}")
            continue
        for path in sorted(folder.glob("*/*")):
            if not path.is_file():
                continue
            content = path.read_bytes()
            actual = hashlib.sha256(content).hexdigest()
            m = SHA_NAME.match(path.name)
            if m:  # an original, named by its own hash
                if m.group(1) != actual:
                    problems.append(f"{path.relative_to(data)}: content hash {actual[:12]} does not match its name")
                    continue
                if path.parent.name != actual[:2]:
                    problems.append(f"{path.relative_to(data)}: in the wrong folder")
                    continue
            elif not (path.name.endswith(".json") and SHA_NAME.match(path.name[:-5])):
                problems.append(f"{path.relative_to(data)}: not an original or a sidecar; refusing to guess")
                continue
            ctype = CONTENT_TYPES.get(path.suffix, "application/octet-stream")
            items.append(Item(path.relative_to(data).as_posix(), path, actual, ctype))
    if problems:
        raise UploadError(problems)
    return items


def upload(client, bucket: str, items: list[Item], attempts: int = 3, sleep=time.sleep) -> UploadReport:
    report = UploadReport()
    for item in items:
        for attempt in range(1, attempts + 1):
            try:
                _upload_one(client, bucket, item, report)
                break
            except TransientError as exc:
                if attempt == attempts:
                    report.errors.append(f"{item.key}: {exc}")
                else:
                    sleep(2 ** (attempt - 1))
            except Exception as exc:
                report.errors.append(f"{item.key}: {exc}")
                break
    return report


def _upload_one(client, bucket: str, item: Item, report: UploadReport) -> None:
    existing = client.head(bucket, item.key)
    if existing is not None:
        if existing.metadata.get("sha256") == item.sha256:
            report.already_there += 1
            return
        raise ValueError(f"a different object already exists at this key (sha256 "
                         f"{existing.metadata.get('sha256', 'unknown')[:12]}); originals are never overwritten")
    body = item.path.read_bytes()
    if hashlib.sha256(body).hexdigest() != item.sha256:  # changed since planning
        raise ValueError("file changed on disk during the upload")
    etag = client.put(bucket, item.key, body, item.content_type, {"sha256": item.sha256})
    md5 = hashlib.md5(body, usedforsecurity=False).hexdigest()
    stored = client.head(bucket, item.key)
    if stored is None or stored.size != len(body) or (etag and etag != md5) or stored.metadata.get("sha256") != item.sha256:
        raise ValueError("stored object does not match the file after upload")
    report.uploaded += 1
    report.bytes_sent += len(body)
