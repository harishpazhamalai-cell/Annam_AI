import base64
import hashlib
import time
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile, status

from app.config.settings import settings
from app.utils.helpers import new_id

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
ALLOWED_DOC_TYPES = ALLOWED_IMAGE_TYPES | {"application/pdf"}


async def save_uploaded_file(
    upload: UploadFile,
    folder: str = "donations",
    allow_pdf: bool = False,
) -> dict[str, Any]:
    allowed = ALLOWED_DOC_TYPES if allow_pdf else ALLOWED_IMAGE_TYPES
    content_type = (upload.content_type or "").lower()
    if content_type not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{content_type}'. Allowed: {', '.join(sorted(allowed))}",
        )

    raw_bytes = await upload.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB}MB size limit.",
        )

    ext_map = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "application/pdf": ".pdf",
    }
    ext = ext_map.get(content_type, ".bin")
    filename = f"{new_id('file')}{ext}"

    # 1. Primary: Supabase Storage Bucket
    if settings.SUPABASE_URL and settings.SUPABASE_SECRET_KEY and settings.APP_ENV != "test":
        try:
            base = settings.SUPABASE_URL.rstrip("/")
            bucket = settings.SUPABASE_STORAGE_BUCKET or "annam-uploads"
            object_path = f"{folder}/{filename}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{base}/storage/v1/object/{bucket}/{object_path}",
                    content=raw_bytes,
                    headers={
                        "apikey": settings.SUPABASE_SECRET_KEY,
                        "User-Agent": "AnnamAI-Backend/1.1",
                        "Content-Type": content_type,
                        "x-upsert": "true",
                    },
                )
                if resp.status_code in (200, 201):
                    public_url = f"{base}/storage/v1/object/public/{bucket}/{object_path}"
                    return {
                        "url": public_url,
                        "provider": "supabase_storage",
                        "size_bytes": len(raw_bytes),
                        "content_type": content_type,
                    }
        except Exception:
            pass

    # 2. Optional Cloudinary
    if (
        settings.CLOUDINARY_CLOUD_NAME
        and settings.CLOUDINARY_API_KEY
        and settings.CLOUDINARY_API_SECRET
    ):
        try:
            ts = int(time.time())
            folder_name = f"annam_ai/{folder}"
            sig_base = f"folder={folder_name}&timestamp={ts}{settings.CLOUDINARY_API_SECRET}"
            signature = hashlib.sha1(sig_base.encode("utf-8")).hexdigest()
            b64_data = f"data:{content_type};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/auto/upload",
                    data={
                        "file": b64_data,
                        "api_key": settings.CLOUDINARY_API_KEY,
                        "timestamp": ts,
                        "folder": folder_name,
                        "signature": signature,
                    },
                )
                if resp.status_code == 200:
                    res = resp.json()
                    return {
                        "url": res["secure_url"],
                        "provider": "cloudinary",
                        "size_bytes": len(raw_bytes),
                        "content_type": content_type,
                    }
        except Exception:
            pass

    # 3. Local Fallback
    target_dir = Path(settings.UPLOAD_DIR) / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / filename
    file_path.write_bytes(raw_bytes)

    return {
        "url": f"/uploads/{folder}/{filename}",
        "local_path": str(file_path),
        "provider": "local_uploads_fallback",
        "size_bytes": len(raw_bytes),
        "content_type": content_type,
    }
