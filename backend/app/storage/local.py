"""Local filesystem storage backend.

Files are written under ``settings.local_storage_dir`` and served by the API at
``/media/{key}`` (see main.py StaticFiles mount). Good for dev; swap to the
Supabase backend by setting ``STORAGE_BACKEND=supabase``.
"""

from pathlib import Path

from app.storage.base import StoredFile


class LocalStorage:
    def __init__(self, root: str, url_prefix: str = "/media"):
        self.root = Path(root)
        self.url_prefix = url_prefix.rstrip("/")

    def save(self, key: str, data: bytes, content_type: str) -> StoredFile:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return StoredFile(storage_path=key, url=self.url_for(key))

    def url_for(self, key: str) -> str:
        return f"{self.url_prefix}/{key}"

    def read(self, key: str) -> bytes:
        return (self.root / key).read_bytes()
