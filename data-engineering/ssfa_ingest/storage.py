"""Immutable, content-addressed bronze storage (ADR-005).

Local filesystem implementation; an S3 implementation (SeaweedFS locally) will expose the same methods.
Layout: <root>/<source_id>/<sha[:2]>/<sha>.<ext> with a JSON sidecar, plus an
append-only snapshots.jsonl per source used for change detection.
"""
from __future__ import annotations

import json
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path

from .models import FetchedDocument

EXTENSIONS = {"application/json": ".json", "application/xml": ".xml", "text/xml": ".xml", "text/html": ".html", "application/pdf": ".pdf"}


@dataclass(frozen=True)
class StoreResult:
    outcome: str   # "new" | "changed" | "duplicate"
    uri: str
    checksum: str


class BronzeStore:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root).resolve()

    def _path(self, source_id: str, checksum: str, mime_type: str) -> Path:
        ext = EXTENSIONS.get(mime_type) or mimetypes.guess_extension(mime_type) or ".bin"
        return self.root / source_id / checksum[:2] / f"{checksum}{ext}"

    def uri_for(self, source_id: str, checksum: str, mime_type: str) -> str:
        return self._path(source_id, checksum, mime_type).as_uri()

    def _snapshot_log(self, source_id: str) -> Path:
        return self.root / source_id / "snapshots.jsonl"

    def history(self, source_id: str, source_identifier: str) -> list[dict]:
        log = self._snapshot_log(source_id)
        if not log.exists():
            return []
        with open(log, encoding="utf-8") as fh:
            entries = [json.loads(line) for line in fh if line.strip()]
        return [e for e in entries if e["source_identifier"] == source_identifier]

    def put(self, doc: FetchedDocument) -> StoreResult:
        checksum = doc.checksum
        path = self._path(doc.ref.source_id, checksum, doc.mime_type)
        previous = self.history(doc.ref.source_id, doc.ref.source_identifier)

        if previous and previous[-1]["checksum"] == checksum:
            return StoreResult("duplicate", path.as_uri(), checksum)

        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            # "x" mode: refuse to overwrite even under a race.
            with open(path, "xb") as fh:
                fh.write(doc.content)
            sidecar = {
                "source_id": doc.ref.source_id,
                "source_identifier": doc.ref.source_identifier,
                "url": doc.ref.url,
                "mime_type": doc.mime_type,
                "size": len(doc.content),
                "retrieved_at": doc.retrieved_at.isoformat(),
            }
            path.with_suffix(path.suffix + ".json").write_text(json.dumps(sidecar, indent=2), encoding="utf-8")

        with open(self._snapshot_log(doc.ref.source_id), "a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "source_identifier": doc.ref.source_identifier,
                "checksum": checksum,
                "retrieved_at": doc.retrieved_at.isoformat(),
            }) + "\n")

        return StoreResult("changed" if previous else "new", path.as_uri(), checksum)

    def archive(self, doc: FetchedDocument) -> StoreResult:
        """Store a historical copy without touching the snapshot log.

        The log records what the source serves now and drives change detection; a file
        recovered from the source's history must not look like the latest observation.
        Returns "new" if the file was written, "existing" if bronze already had it.
        """
        checksum = doc.checksum
        path = self._path(doc.ref.source_id, checksum, doc.mime_type)
        if path.exists():
            return StoreResult("existing", path.as_uri(), checksum)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as fh:
            fh.write(doc.content)
        sidecar = {
            "source_id": doc.ref.source_id,
            "source_identifier": doc.ref.source_identifier,
            "url": doc.ref.url,
            "mime_type": doc.mime_type,
            "size": len(doc.content),
            "retrieved_at": doc.retrieved_at.isoformat(),
            "historical": True,
        }
        path.with_suffix(path.suffix + ".json").write_text(json.dumps(sidecar, indent=2), encoding="utf-8")
        return StoreResult("new", path.as_uri(), checksum)

    def read(self, uri: str) -> bytes:
        from urllib.parse import urlparse
        from urllib.request import url2pathname
        return Path(url2pathname(urlparse(uri).path)).read_bytes()
