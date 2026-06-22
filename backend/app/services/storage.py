from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

import boto3
from botocore.client import Config

from ..config import settings


@dataclass(frozen=True)
class StoredObject:
    bucket: str
    object_key: str
    stored_filename: str
    url: str
    etag: str | None


def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4"),
    )


def _safe_extension(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if len(suffix) > 16:
        return ""
    return suffix


def upload_video_object(
    *,
    fileobj: BinaryIO,
    original_filename: str,
    content_type: str,
    size_bytes: int,
) -> StoredObject:
    stored_filename = f"{uuid.uuid4().hex}{_safe_extension(original_filename)}"
    object_key = f"videos/{stored_filename}"
    bucket = settings.s3_bucket_videos

    response = _s3_client().put_object(
        Bucket=bucket,
        Key=object_key,
        Body=fileobj,
        ContentType=content_type,
        Metadata={
            "original-filename": original_filename.encode("utf-8", errors="ignore").decode("utf-8"),
            "size-bytes": str(size_bytes),
        },
    )
    public_base = settings.s3_public_base_url.rstrip("/")
    return StoredObject(
        bucket=bucket,
        object_key=object_key,
        stored_filename=stored_filename,
        url=f"{public_base}/{bucket}/{object_key}",
        etag=(response.get("ETag") or "").strip('"') or None,
    )

