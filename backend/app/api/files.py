import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.db import get_session
from app.models import User
from app.schemas import FileOut
from app.services import conversation_service, file_service, workspace_service

router = APIRouter(tags=["files"])


def _conv_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail={"code": "conversation_not_found", "message": "会话不存在"})


@router.post("/conversations/{conversation_id}/files", response_model=FileOut, status_code=201)
async def upload_file(
    conversation_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _conv_not_found()
    try:
        row = await file_service.save_upload(session, conversation_id, file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_file", "message": str(exc)}) from exc
    return row


@router.get("/conversations/{conversation_id}/files", response_model=list[FileOut])
async def list_files(
    conversation_id: uuid.UUID,
    kind: str | None = None,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _conv_not_found()
    return await file_service.list_files(session, conversation_id, kind=kind)


@router.get("/conversations/{conversation_id}/files.zip")
async def download_outputs_zip(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    conv = await conversation_service.get_conversation(session, conversation_id, user.id)
    if conv is None:
        raise _conv_not_found()
    rows = await file_service.list_files(session, conversation_id, kind="output")
    data = file_service.build_zip(conversation_id, rows)
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="outputs-{conversation_id}.zip"'},
    )


@router.get("/files/{file_id}/content")
async def file_content(
    file_id: uuid.UUID,
    download: bool = False,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
):
    row = await file_service.get_file(session, file_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "file_not_found", "message": "文件不存在"})
    conv = await conversation_service.get_conversation(session, row.conversation_id, user.id)
    if conv is None:
        raise HTTPException(status_code=404, detail={"code": "file_not_found", "message": "文件不存在"})
    try:
        path = workspace_service.safe_resolve(str(row.conversation_id), row.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "invalid_path", "message": "非法文件路径"}) from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail={"code": "file_missing", "message": "文件已不存在"})
    return FileResponse(
        path,
        media_type=row.mime,
        filename=row.filename,
        content_disposition_type="attachment" if download else "inline",
    )
