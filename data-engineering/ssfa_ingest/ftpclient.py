"""Minimal anonymous FTP client (stdlib) with the same error split as HttpClient.

Keeps one connection open across calls and reconnects after a failure, so a run of
hundreds of small files does not log in hundreds of times.
"""
from __future__ import annotations

import ftplib
import socket

from .connectors.base import TransientError
from .httpclient import PermanentFetchError


class FtpClient:
    def __init__(self, host: str, timeout: float = 60.0):
        self.host = host
        self.timeout = timeout
        self._ftp: ftplib.FTP | None = None

    def _conn(self) -> ftplib.FTP:
        if self._ftp is None:
            ftp = ftplib.FTP(self.host, timeout=self.timeout)
            ftp.login()  # anonymous
            self._ftp = ftp
        return self._ftp

    def _reset(self) -> None:
        if self._ftp is not None:
            try:
                self._ftp.close()
            finally:
                self._ftp = None

    def _call(self, what: str, fn):
        try:
            return fn(self._conn())
        except ftplib.error_perm as exc:
            # 550: no such file or folder. Other 5xx replies are not worth retrying either.
            raise PermanentFetchError(f"FTP {str(exc)[:3]} for {what}: {exc}") from exc
        except (ftplib.error_temp, ftplib.error_reply, ftplib.error_proto, EOFError,
                ConnectionError, socket.timeout, OSError) as exc:
            self._reset()
            raise TransientError(f"FTP error for {what}: {exc}") from exc

    def list(self, path: str) -> list[str]:
        """Names (not paths) in a folder."""
        names = self._call(path, lambda ftp: ftp.nlst(path))
        return sorted({n.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] for n in names})

    def get(self, path: str) -> bytes:
        chunks: list[bytes] = []
        self._call(path, lambda ftp: ftp.retrbinary(f"RETR {path}", chunks.append))
        return b"".join(chunks)

    def close(self) -> None:
        if self._ftp is not None:
            try:
                self._ftp.quit()
            except (ftplib.all_errors):
                pass
            self._ftp = None
