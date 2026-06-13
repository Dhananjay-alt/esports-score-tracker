"""Supabase Storage backend (REST, no SDK dependency).

Uploads via the Storage API. Server-side uploads use the ``service_role`` secret
key, which bypasses Row-Level Security and can also create the bucket. With only
a publishable/anon key, the bucket must already exist with an anon INSERT policy
(and be public for reads), otherwise uploads return 403/404.
"""

import httpx

from app.storage.base import StoredFile


class SupabaseStorageError(RuntimeError):
    pass


class SupabaseStorage:
    def __init__(self, url: str, key: str, bucket: str):
        if not url or not key:
            raise SupabaseStorageError("SUPABASE_URL and SUPABASE_KEY are required")
        self.base = url.rstrip("/")
        self.key = key
        self.bucket = bucket
        self._bucket_ready = False

    @property
    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.key}", "apikey": self.key}

    def _ensure_bucket(self) -> None:
        """Create the bucket (public) if missing. Idempotent; no-op once ready."""
        if self._bucket_ready:
            return
        resp = httpx.post(
            f"{self.base}/storage/v1/bucket",
            headers={**self._headers, "Content-Type": "application/json"},
            json={"id": self.bucket, "name": self.bucket, "public": True},
            timeout=30.0,
        )
        # 200/201 = created; 409 (or 400 "already exists") = fine.
        if resp.status_code in (200, 201, 409) or "already exists" in resp.text.lower():
            self._bucket_ready = True
            return
        raise SupabaseStorageError(
            f"Could not ensure bucket '{self.bucket}' ({resp.status_code}): {resp.text}"
        )

    def save(self, key: str, data: bytes, content_type: str) -> StoredFile:
        self._ensure_bucket()
        endpoint = f"{self.base}/storage/v1/object/{self.bucket}/{key}"
        resp = httpx.post(
            endpoint,
            headers={**self._headers, "Content-Type": content_type, "x-upsert": "true"},
            content=data,
            timeout=30.0,
        )
        if resp.status_code not in (200, 201):
            raise SupabaseStorageError(
                f"Supabase upload failed ({resp.status_code}): {resp.text}"
            )
        return StoredFile(storage_path=key, url=self.url_for(key))

    def url_for(self, key: str) -> str:
        return f"{self.base}/storage/v1/object/public/{self.bucket}/{key}"

    def read(self, key: str) -> bytes:
        # Authenticated fetch so it works regardless of bucket public/private.
        endpoint = f"{self.base}/storage/v1/object/{self.bucket}/{key}"
        resp = httpx.get(endpoint, headers=self._headers, timeout=30.0)
        if resp.status_code != 200:
            raise SupabaseStorageError(
                f"Supabase read failed ({resp.status_code}): {resp.text}"
            )
        return resp.content
