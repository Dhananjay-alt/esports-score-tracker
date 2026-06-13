"""Storage backend interface.

A backend persists raw screenshot bytes and returns a stable ``storage_path``
(stored on ``match_uploads.storage_path``) plus a ``url`` the frontend can load.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class StoredFile:
    storage_path: str  # backend-relative key, persisted in the DB
    url: str  # URL the frontend can use as an <img> src


class StorageBackend(Protocol):
    def save(self, key: str, data: bytes, content_type: str) -> StoredFile:
        """Persist ``data`` under ``key`` and return its path + URL."""
        ...

    def url_for(self, key: str) -> str:
        """Return the URL for an already-stored ``key``."""
        ...

    def read(self, key: str) -> bytes:
        """Return the raw bytes previously stored under ``key``."""
        ...
