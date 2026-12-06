import os
from pathlib import Path
from typing import Tuple
import uuid
import httpx

from app.core.config import get_settings

settings = get_settings()


async def upload_file_to_storage(
    bucket: str,
    file_bytes: bytes,
    original_filename: str,
    content_type: str = "application/octet-stream",
) -> Tuple[str, str]:
    """
    Upload file to Supabase Storage bucket when service role key is present,
    falling back seamlessly to local backend/uploads/ served via FastAPI static files.
    Returns (public_url, storage_path).
    """
    ext = Path(original_filename).suffix or ".bin"
    object_path = f"{uuid.uuid4().hex}{ext}"

    # Always write local copy for reliable offline/demo rendering
    local_dir = Path(settings.LOCAL_UPLOAD_DIR) / bucket
    local_dir.mkdir(parents=True, exist_ok=True)
    local_file = local_dir / object_path
    local_file.write_bytes(file_bytes)
    local_url = f"/uploads/{bucket}/{object_path}"

    api_key = settings.SUPABASE_SERVICE_ROLE_KEY or settings.SUPABASE_KEY
    if settings.SUPABASE_URL and api_key and settings.SUPABASE_SERVICE_ROLE_KEY:
        upload_endpoint = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{bucket}/{object_path}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "apikey": api_key,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(upload_endpoint, content=file_bytes, headers=headers)
                if resp.status_code in (200, 201):
                    public_url = (
                        f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/public/{bucket}/{object_path}"
                    )
                    return public_url, f"{bucket}/{object_path}"
        except Exception:
            pass

    return local_url, f"{bucket}/{object_path}"
