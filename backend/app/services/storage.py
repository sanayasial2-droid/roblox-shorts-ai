"""Pluggable zero-cost media storage (Local, Cloudinary 25GB Free, Google Drive 15GB Free)."""

from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path
from typing import Literal

import httpx

from app.config import settings


class StorageManager:
    """Uploads rendered videos, thumbnails, and metadata backups to free remote storage."""

    def __init__(self, provider: Literal["local", "cloudinary", "gdrive"] | None = None) -> None:
        self.provider = provider or settings.storage_provider

    def upload_file(self, local_path: Path, folder: str = "roblox-shorts-ai", resource_type: str = "auto") -> str:
        """Upload a file to configured free storage; falls back gracefully to local export path."""
        if not local_path.exists():
            raise FileNotFoundError(f"Cannot store missing file: {local_path}")

        if self.provider == "cloudinary" and self._cloudinary_ready():
            try:
                return self._upload_cloudinary(local_path, folder=folder, resource_type=resource_type)
            except Exception:
                pass

        if self.provider == "gdrive" and self._gdrive_ready():
            try:
                return self._upload_gdrive(local_path)
            except Exception:
                pass

        # Safe local export backup (zero data loss if remote is unconfigured)
        dest = settings.export_dir / folder / local_path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if local_path.resolve() != dest.resolve():
            shutil.copy2(local_path, dest)
        return str(dest)

    def _cloudinary_ready(self) -> bool:
        return bool(
            settings.cloudinary_cloud_name
            and settings.cloudinary_api_key
            and settings.cloudinary_api_secret
        )

    def _upload_cloudinary(self, local_path: Path, folder: str, resource_type: str) -> str:
        timestamp = str(int(time.time()))
        params_to_sign = f"folder={folder}&timestamp={timestamp}{settings.cloudinary_api_secret}"
        signature = hashlib.sha1(params_to_sign.encode("utf-8")).hexdigest()
        url = f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/{resource_type}/upload"

        with open(local_path, "rb") as f:
            files = {"file": (local_path.name, f)}
            data = {
                "api_key": settings.cloudinary_api_key,
                "timestamp": timestamp,
                "folder": folder,
                "signature": signature,
            }
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(url, data=data, files=files)
                resp.raise_for_status()
                return resp.json()["secure_url"]

    def _gdrive_ready(self) -> bool:
        return bool(
            settings.youtube_client_id
            and settings.youtube_client_secret
            and settings.youtube_refresh_token
        )

    def _upload_gdrive(self, local_path: Path) -> str:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        creds = Credentials(
            token=None,
            refresh_token=settings.youtube_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.youtube_client_id,
            client_secret=settings.youtube_client_secret,
            scopes=["https://www.googleapis.com/auth/drive.file"],
        )
        service = build("drive", "v3", credentials=creds, cache_discovery=False)
        metadata: dict = {"name": local_path.name}
        if settings.gdrive_folder_id:
            metadata["parents"] = [settings.gdrive_folder_id]
        media = MediaFileUpload(str(local_path), resumable=True)
        created = service.files().create(body=metadata, media_body=media, fields="id,webViewLink").execute()
        return created.get("webViewLink") or f"gdrive://{created['id']}"
