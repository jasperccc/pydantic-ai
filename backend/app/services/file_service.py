import hashlib
import io
import mimetypes
import re
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import FileRecord
from app.services import workspace_service

ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx", ".txt", ".md", ".png", ".jpg", ".jpeg"}
MAX_OUTPUT_BYTES = 100 * 1024 * 1024
_UNSAFE_CHARS = re.compile(r'[\x00-\x1f<>:"/\\|?*]+')


def guess_mime(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".md":
        return "text/markdown; charset=utf-8"
    if ext in {".csv", ".txt"}:
        return "text/plain; charset=utf-8"
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"


def sanitize_filename(name: str) -> str:
    base = Path(name or "file").name
    base = _UNSAFE_CHARS.sub("_", base).strip(" .")
    if not base:
        base = "file"
    if len(base) > 80:
        ext = Path(base).suffix[:10]
        base = base[: 80 - len(ext)] + ext
    return base


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


async def save_upload(session: AsyncSession, conversation_id: uuid.UUID, upload: UploadFile) -> FileRecord:
    original = sanitize_filename(upload.filename or "file")
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"不支持的文件类型 {ext or '(无后缀)'}，支持：{' '.join(sorted(ALLOWED_EXTENSIONS))}")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = bytearray()
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > max_bytes:
            raise ValueError(f"文件超过 {settings.max_upload_mb}MB 上限")

    cid = str(conversation_id)
    root = workspace_service.ensure_workspace(cid)
    inputs = root / "inputs"

    existing = (await session.execute(select(FileRecord).where(FileRecord.conversation_id == conversation_id, FileRecord.kind == "input"))).scalars().all()
    if len(existing) >= settings.max_files_per_conversation:
        raise ValueError(f"每个会话最多上传 {settings.max_files_per_conversation} 个文件")
    total_bytes = sum(f.size_bytes for f in existing) + len(data)
    if total_bytes > settings.max_total_upload_mb * 1024 * 1024:
        raise ValueError(f"每个会话上传总大小不能超过 {settings.max_total_upload_mb}MB")

    stem, suffix = Path(original).stem, Path(original).suffix
    candidate = original
    n = 2
    while (inputs / candidate).exists() or any(f.path == f"inputs/{candidate}" for f in existing):
        candidate = f"{stem}-{n}{suffix}"
        n += 1

    target = inputs / candidate
    target.write_bytes(bytes(data))
    rel_path = f"inputs/{candidate}"

    row = next((f for f in existing if f.path == rel_path), None)
    if row is None:
        row = FileRecord(id=uuid.uuid4(), conversation_id=conversation_id, kind="input", path=rel_path, filename=candidate)
        session.add(row)
    row.size_bytes = len(data)
    row.mime = guess_mime(candidate)
    row.sha256 = hashlib.sha256(data).hexdigest()
    row.updated_at = None  # 交给 onupdate
    await session.commit()
    await session.refresh(row)
    return row


async def scan_outputs(session: AsyncSession, conversation_id: uuid.UUID, run_id: uuid.UUID | None = None) -> list[FileRecord]:
    """扫描 workspace 的 outputs/，与 files 表对账（递归、忽略隐藏文件、单文件 ≤100MB）。"""
    cid = str(conversation_id)
    root = workspace_service.ensure_workspace(cid)
    outputs = root / "outputs"

    found: dict[str, tuple[Path, int]] = {}
    for p in sorted(outputs.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        size = p.stat().st_size
        if size > MAX_OUTPUT_BYTES:
            continue
        found[p.relative_to(root).as_posix()] = (p, size)

    existing = (await session.execute(select(FileRecord).where(FileRecord.conversation_id == conversation_id, FileRecord.kind == "output"))).scalars().all()
    by_path = {f.path: f for f in existing}

    for rel_path, (path, size) in found.items():
        row = by_path.pop(rel_path, None)
        if row is None:
            row = FileRecord(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                run_id=run_id,
                kind="output",
                path=rel_path,
                filename=path.name,
                mime=guess_mime(path.name),
                size_bytes=size,
                sha256=_sha256(path),
            )
            session.add(row)
        else:
            row.filename = path.name
            row.mime = guess_mime(path.name)
            row.size_bytes = size
            row.sha256 = _sha256(path)
            if run_id is not None:
                row.run_id = run_id

    for stale in by_path.values():
        await session.delete(stale)

    await session.commit()
    rows = (await session.execute(select(FileRecord).where(FileRecord.conversation_id == conversation_id, FileRecord.kind == "output").order_by(FileRecord.path))).scalars().all()
    return list(rows)


async def list_files(session: AsyncSession, conversation_id: uuid.UUID, kind: str | None = None) -> list[FileRecord]:
    stmt = select(FileRecord).where(FileRecord.conversation_id == conversation_id)
    if kind:
        stmt = stmt.where(FileRecord.kind == kind)
    stmt = stmt.order_by(FileRecord.kind, FileRecord.path)
    return list((await session.execute(stmt)).scalars().all())


async def get_file(session: AsyncSession, file_id: uuid.UUID) -> FileRecord | None:
    return await session.get(FileRecord, file_id)


def build_zip(conversation_id: uuid.UUID, files: list[FileRecord]) -> bytes:
    buf = io.BytesIO()
    used: set[str] = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            if f.kind != "output":
                continue
            path = workspace_service.safe_resolve(str(conversation_id), f.path)
            if not path.is_file():
                continue
            name = f.filename
            n = 2
            while name in used:
                p = Path(f.filename)
                name = f"{p.stem}-{n}{p.suffix}"
                n += 1
            used.add(name)
            zf.write(path, arcname=name)
    return buf.getvalue()
