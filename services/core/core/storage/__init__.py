from core.config import get_settings
from core.storage.base import StorageBackend
from core.storage.local import LocalStorage


def get_storage() -> StorageBackend:
    return LocalStorage(get_settings().storage_root)
