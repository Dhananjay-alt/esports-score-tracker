"""Storage backend factory."""

from functools import lru_cache

from app.config import settings
from app.storage.base import StorageBackend, StoredFile
from app.storage.local import LocalStorage
from app.storage.supabase import SupabaseStorage

__all__ = ["StorageBackend", "StoredFile", "get_storage"]


@lru_cache
def get_storage() -> StorageBackend:
    if settings.storage_backend == "supabase":
        return SupabaseStorage(
            url=settings.supabase_url,
            key=settings.supabase_key,
            bucket=settings.supabase_storage_bucket,
        )
    return LocalStorage(root=settings.local_storage_dir)
