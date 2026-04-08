"""
BPK Hub — File Upload API
POST /api/files/upload — multipart/form-data file upload
"""
import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File as FastAPIFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.limiter import limiter
from app.middleware.auth import get_current_user
from app.models.enums import FileTargetType
from app.models.models import File
from app.schemas.community import FileUploadResponse
from app.schemas.common import SuccessResponse

logger = logging.getLogger("bpk.files.api")

router = APIRouter(prefix="/api/files", tags=["Files"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_MIME_PREFIXES = ("image/", "application/pdf")


@router.post(
    "/upload",
    response_model=SuccessResponse[FileUploadResponse],
    status_code=201,
    summary="파일 업로드",
    description="JWT 필수. 최대 10MB, 이미지(image/*) 또는 PDF만 허용. 분당 20회 제한.",
)
@limiter.limit("20/minute")
async def upload_file(
    request: Request,
    file: UploadFile = FastAPIFile(...),
    current_user: Annotated[dict, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    # Validate MIME type
    content_type = file.content_type or ""
    if not any(content_type.startswith(prefix) for prefix in ALLOWED_MIME_PREFIXES):
        raise HTTPException(
            status_code=400,
            detail=f"허용되지 않는 파일 형식입니다: {content_type}. 이미지 또는 PDF만 업로드 가능합니다.",
        )

    # Read file content
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"파일 크기가 제한을 초과합니다. 최대 {MAX_FILE_SIZE // (1024 * 1024)}MB까지 허용됩니다.",
        )

    # Try S3 upload
    try:
        from app.core.storage import upload_file as s3_upload
        import io

        ext = (file.filename or "file").rsplit(".", 1)[-1] if "." in (file.filename or "") else "bin"
        stored_name = f"uploads/{uuid.uuid4().hex}.{ext}"
        url = s3_upload(io.BytesIO(content), stored_name, content_type)
    except RuntimeError:
        # S3 not configured — return 503
        raise HTTPException(
            status_code=503,
            detail="파일 저장소가 설정되지 않았습니다. 관리자에게 문의하세요.",
        )

    # Create File record
    file_record = File(
        target_type=FileTargetType.POST,
        original_name=file.filename or "unnamed",
        stored_name=stored_name,
        mime_type=content_type,
        size=len(content),
        url=url,
        uploader_id=current_user["id"],
    )
    db.add(file_record)
    await db.flush()

    return SuccessResponse(
        data=FileUploadResponse(
            id=file_record.id,
            url=file_record.url,
            original_name=file_record.original_name,
            mime_type=file_record.mime_type,
            size=file_record.size,
        )
    )
