import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user
from app.core.config import get_settings
from app.db.database import get_db
from app.models.models import Document, User
from app.services.document_service import ingest_document

router = APIRouter(prefix="/documents", tags=["Documents"])
settings = get_settings()

UPLOAD_DIR = Path("./storage/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # ── Validate extension ────────────────────────────────────────────────────
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename missing")

    filename = file.filename
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in settings.allowed_ext_list:
        raise HTTPException(
            status_code=400,
            detail=f"File type '.{ext}' not allowed. Allowed: {settings.allowed_extensions}",
        )

    # ── Validate size ─────────────────────────────────────────────────────────
    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.max_upload_size_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Max: {settings.max_upload_size_mb} MB",
        )

    # ── Save to disk ──────────────────────────────────────────────────────────
    doc_id = str(uuid.uuid4())
    save_path = UPLOAD_DIR / f"{doc_id}.{ext}"
    with open(save_path, "wb") as f:
        f.write(contents)

    # ── Ingest into FAISS + BM25 ──────────────────────────────────────────────
    try:
        chunk_count = await ingest_document(str(save_path), ext, doc_id)
    except Exception as e:
        os.remove(save_path)
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

    # ── Persist metadata to DB ────────────────────────────────────────────────
    doc = Document(
        id=uuid.UUID(doc_id),
        user_id=current_user.id,
        filename=file.filename,
        file_type=ext,
        chunk_count=chunk_count,
        faiss_index_id=doc_id,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    return JSONResponse(
        status_code=201,
        content={
            "doc_id": str(doc.id),
            "filename": doc.filename,
            "chunk_count": chunk_count,
            "message": "Document ingested successfully.",
        },
    )


@router.get("/")
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Document)
        .where(Document.user_id == current_user.id)
        .order_by(Document.uploaded_at.desc())
    )
    docs = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "file_type": d.file_type,
            "chunk_count": d.chunk_count,
            "uploaded_at": d.uploaded_at.isoformat(),
        }
        for d in docs
    ]


@router.delete("/{doc_id}", status_code=204)
async def delete_doc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Check ownership
    result = await db.execute(
        select(Document).where(
            Document.id == uuid.UUID(doc_id),
            Document.user_id == current_user.id
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    # Delete from DB
    await db.delete(doc)
    await db.commit()

    # Soft delete chunks from in-memory store
    from app.services.document_service import delete_document
    await delete_document(doc_id)

    # Attempt file deletion
    try:
        ext = doc.file_type
        file_path = UPLOAD_DIR / f"{doc_id}.{ext}"
        if file_path.exists():
            os.remove(file_path)
    except Exception as e:
        print("Failed to delete file from disk:", e)

    return None
