from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

from app.domain.repositories import BaseFileStorage


class LocalFileStorageService(BaseFileStorage):
    """Persists uploaded meal images into a Docker-mounted local directory."""

    def __init__(self, upload_dir: str) -> None:
        self._root = Path(upload_dir)
        self._root.mkdir(parents=True, exist_ok=True)

    async def save_image(self, user_id: UUID, filename: str, content: bytes) -> str:
        suffix = Path(filename).suffix.lower() or ".jpg"
        if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
            suffix = ".jpg"
        user_dir = self._root / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid4().hex}{suffix}"
        target = user_dir / stored_name
        target.write_bytes(content)
        return f"/uploads/{user_id}/{stored_name}"
