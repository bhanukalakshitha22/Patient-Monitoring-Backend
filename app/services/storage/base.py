from typing import Protocol


class StorageBackend(Protocol):
    async def save(self, key: str, data: bytes) -> str:
        """Persist data under key, return the storage path/identifier used to read it back."""

    async def read(self, storage_path: str) -> bytes:
        """Read back the raw (decrypted) bytes for a previously saved file."""

    async def delete(self, storage_path: str) -> None:
        """Remove a stored file, if present."""
