import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.dependencies.auth import current_user
from app.dependencies.services import get_file_service
from app.models import User
from app.schemas.file import FileOut, SignedDownloadOut
from app.services.file_service import FileService

router = APIRouter(tags=["files"])


def _content_disposition(disposition: str, filename: str) -> str:
    ascii_name = filename.encode("ascii", "ignore").decode() or "file"
    return (
        f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"
    )


@router.post(
    "/conversations/{conversation_id}/files", response_model=FileOut, status_code=201
)
async def upload_file(
    conversation_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    return await service.save_upload(
        conversation_id, user.id, file.filename or "file", file.read
    )


@router.get("/conversations/{conversation_id}/files", response_model=list[FileOut])
async def list_files(
    conversation_id: uuid.UUID,
    kind: str | None = None,
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    return await service.list(conversation_id, user.id, kind=kind)


@router.get("/conversations/{conversation_id}/files.zip")
async def download_outputs_zip(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    data = await service.build_outputs_zip(conversation_id, user.id)
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": _content_disposition(
                "attachment", f"outputs-{conversation_id}.zip"
            )
        },
    )


@router.delete("/files/{file_id}", status_code=204)
async def delete_file(
    file_id: uuid.UUID,
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    await service.delete_input(file_id, user.id)
    return Response(status_code=204)


@router.post("/files/{file_id}/download-url", response_model=SignedDownloadOut)
async def create_download_url(
    file_id: uuid.UUID,
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    return await service.create_download_url(file_id, user.id)


@router.get("/downloads/{file_id}")
async def signed_download(
    file_id: uuid.UUID,
    expires: int,
    sig: str,
    service: FileService = Depends(get_file_service),
):
    row, data = await service.read_signed(file_id, expires, sig)
    return Response(
        content=data,
        media_type=row.mime,
        headers={
            "Content-Disposition": _content_disposition("attachment", row.filename)
        },
    )


@router.get("/files/{file_id}/content")
async def file_content(
    file_id: uuid.UUID,
    download: bool = False,
    user: User = Depends(current_user),
    service: FileService = Depends(get_file_service),
):
    row, data = await service.read_owned(file_id, user.id)
    disposition = "attachment" if download else "inline"
    return Response(
        content=data,
        media_type=row.mime,
        headers={
            "Content-Disposition": _content_disposition(disposition, row.filename)
        },
    )
