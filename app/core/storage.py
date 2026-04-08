"""
BPK Hub — S3-compatible storage client (Cloudflare R2 / AWS S3).
Provides async-ready upload/download/delete for file management.
"""
import logging
import mimetypes
from typing import BinaryIO

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from app.core.config import get_settings

logger = logging.getLogger("bpk.storage")

_client = None


def get_s3_client():
    """Lazy-init S3 client singleton."""
    global _client
    settings = get_settings()

    if not settings.S3_ENDPOINT_URL:
        logger.warning("S3_ENDPOINT_URL not configured — storage disabled")
        return None

    if _client is None:
        _client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
            region_name=settings.S3_REGION,
            config=BotoConfig(
                signature_version="s3v4",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
        logger.info("S3 client initialized → %s", settings.S3_ENDPOINT_URL)

    return _client


def upload_file(file_obj: BinaryIO, key: str, content_type: str | None = None) -> str:
    """Upload a file to S3 bucket. Returns the public URL."""
    settings = get_settings()
    client = get_s3_client()
    if client is None:
        raise RuntimeError("S3 storage is not configured")

    if content_type is None:
        content_type = mimetypes.guess_type(key)[0] or "application/octet-stream"

    try:
        client.upload_fileobj(
            file_obj,
            settings.S3_BUCKET_NAME,
            key,
            ExtraArgs={"ContentType": content_type},
        )
        public_url = f"{settings.S3_PUBLIC_URL}/{key}" if settings.S3_PUBLIC_URL else key
        logger.info("Uploaded %s → %s", key, public_url)
        return public_url
    except ClientError as e:
        logger.error("S3 upload failed for %s: %s", key, e)
        raise


def delete_file(key: str) -> bool:
    """Delete a file from S3 bucket."""
    settings = get_settings()
    client = get_s3_client()
    if client is None:
        return False

    try:
        client.delete_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
        logger.info("Deleted %s from S3", key)
        return True
    except ClientError as e:
        logger.error("S3 delete failed for %s: %s", key, e)
        return False


def generate_presigned_url(key: str, expires_in: int = 3600) -> str | None:
    """Generate a presigned URL for temporary access."""
    settings = get_settings()
    client = get_s3_client()
    if client is None:
        return None

    try:
        url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.S3_BUCKET_NAME, "Key": key},
            ExpiresIn=expires_in,
        )
        return url
    except ClientError as e:
        logger.error("Presigned URL generation failed for %s: %s", key, e)
        return None
