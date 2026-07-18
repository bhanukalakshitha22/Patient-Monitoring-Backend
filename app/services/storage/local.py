import asyncio
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.core.encryption import decrypt_bytes, encrypt_bytes


class LocalDiskStorage:
    def __init__(self, base_dir: str | None = None) -> None:
        self._base_dir = Path(base_dir or get_settings().upload_dir)
        self._base_dir.mkdir(parents=True, exist_ok=True)

    async def save(self, key: str, data: bytes) -> str:
        safe_key = Path(key).name
        filename = f"{uuid.uuid4()}_{safe_key}"
        path = self._base_dir / filename
        encrypted = encrypt_bytes(data)
        await asyncio.to_thread(path.write_bytes, encrypted)
        return str(path)

    async def read(self, storage_path: str) -> bytes:
        encrypted = await asyncio.to_thread(Path(storage_path).read_bytes)
        return decrypt_bytes(encrypted)

    async def delete(self, storage_path: str) -> None:
        path = Path(storage_path)
        if path.exists():
            await asyncio.to_thread(path.unlink)
