"""Media storage port (FR-CONT-5, SEC-8).

Local disk in development/tests; a Supabase Storage adapter implements the
same protocol at deployment (M12). Files are never served with session auth
(<img> tags can't send Bearer tokens) — instead every URL carries a
short-lived HMAC token, mirroring production signed-URL semantics.
"""

import hashlib
import hmac
import time
import uuid
from pathlib import Path
from typing import BinaryIO, Protocol

from app.core.settings import settings

ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


class StoragePort(Protocol):
    def save(self, key: str, stream: BinaryIO) -> None: ...
    def open(self, key: str) -> BinaryIO: ...
    def delete(self, key: str) -> None: ...


class LocalDiskStorage:
    def __init__(self, root: str) -> None:
        self._root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root.resolve()):
            raise ValueError("Invalid storage key")
        return path

    def save(self, key: str, stream: BinaryIO) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as target:
            while chunk := stream.read(1024 * 1024):
                target.write(chunk)

    def open(self, key: str) -> BinaryIO:
        return self._path(key).open("rb")

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


storage: StoragePort = LocalDiskStorage(settings.media_root)


def get_storage() -> StoragePort:
    return storage


def build_storage_key(brand_id: uuid.UUID, mime_type: str) -> str:
    return f"{brand_id}/{uuid.uuid4()}{ALLOWED_IMAGE_TYPES[mime_type]}"


# ---------------------------------------------------------------- signed URLs

def _signature(attachment_id: uuid.UUID, expires: int) -> str:
    payload = f"media:{attachment_id}:{expires}".encode()
    return hmac.new(settings.jwt_secret.encode(), payload, hashlib.sha256).hexdigest()


def signed_media_url(attachment_id: uuid.UUID) -> str:
    """Relative URL valid for media_token_expire_minutes."""
    expires = int(time.time()) + settings.media_token_expire_minutes * 60
    return f"/api/v1/media/{attachment_id}?exp={expires}&sig={_signature(attachment_id, expires)}"


def verify_media_token(attachment_id: uuid.UUID, expires: int, signature: str) -> bool:
    if expires < int(time.time()):
        return False
    return hmac.compare_digest(_signature(attachment_id, expires), signature)
