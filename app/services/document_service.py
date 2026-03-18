import os
import uuid
from pathlib import Path
from typing import Any, cast

import cohere
import faiss
import numpy as np
from pypdf import PdfReader
from rank_bm25 import BM25Okapi

from app.core.config import get_settings
from docx import Document
from pypdf import PdfReader

settings = get_settings()

# ── Globals (in production, wrap in a proper store/registry) ──────────────────
_faiss_index: faiss.IndexFlatIP | None = None
_bm25_corpus: list[list[str]] = []        # tokenised chunks for BM25
_chunk_store: list[dict[str, Any]] = []   # raw text + metadata per chunk

cohere_client = cohere.Client(settings.cohere_api_key)


# ─── FAISS helpers ────────────────────────────────────────────────────────────

def _get_or_create_index(dim: int = 1024) -> faiss.IndexFlatIP:
    global _faiss_index
    if _faiss_index is None:
        _faiss_index = faiss.IndexFlatIP(dim)  # Inner Product (cosine after norm)
    return _faiss_index


def _save_index():
    path = Path(settings.faiss_index_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(_faiss_index, str(path))


def _load_index():
    global _faiss_index
    path = Path(settings.faiss_index_path)
    if path.exists():
        _faiss_index = faiss.read_index(str(path))


# ─── Text extraction ──────────────────────────────────────────────────────────

def extract_text(file_path: str, file_type: str) -> str:
    if file_type == "pdf":
        reader = PdfReader(file_path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif file_type == "docx":
        doc = Document(file_path)
        return "\n".join(para.text for para in doc.paragraphs)

    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()


# ─── Chunking ─────────────────────────────────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """Simple sliding-window chunker."""
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunk = " ".join(words[i: i + chunk_size])
        chunks.append(chunk)
        i += chunk_size - overlap
    return chunks


# ─── Embedding via Cohere ─────────────────────────────────────────────────────

def embed_texts(texts: list[str]) -> np.ndarray:
    response = cohere_client.embed(
        texts=texts,
        model="embed-english-v3.0",
        input_type="search_document",
    )
    vectors = np.array(response.embeddings, dtype="float32")
    # L2-normalise for cosine similarity with IndexFlatIP
    faiss.normalize_L2(vectors)
    return vectors


# ─── Main ingest pipeline ─────────────────────────────────────────────────────

async def ingest_document(file_path: str, file_type: str, doc_id: str) -> int:
    global _bm25_corpus, _chunk_store

    text = extract_text(file_path, file_type)

    if not text or not text.strip():
        print("⚠️ Extracted text is empty.")
        return 0

    print("Extracted text preview:", text[:300])

    chunks = chunk_text(text)
    chunks = [c.strip() for c in chunks if c.strip()]

    if not chunks:
        print("⚠️ No valid chunks created.")
        return 0

    print("Number of chunks:", len(chunks))
    print("First chunk preview:", chunks[0][:200])

    # Embed and add to FAISS
    vectors = embed_texts(chunks)
    index = cast(faiss.Index, _get_or_create_index(dim=vectors.shape[1]))
    index.add(vectors)
    _save_index()

    # Track chunks for BM25 and retrieval
    for chunk in chunks:
        tokens = chunk.lower().split()
        _bm25_corpus.append(tokens)
        _chunk_store.append({
            "doc_id": doc_id,
            "file_name": os.path.basename(file_path),
            "text": chunk
        })

    return len(chunks)


async def delete_document(doc_id: str):
    """Marks chunks as deleted in memory so they are ignored during retrieval."""
    global _chunk_store
    count = 0
    for chunk in _chunk_store:
        if chunk.get("doc_id") == doc_id:
            chunk["deleted"] = True
            count += 1
    print(f"Soft-deleted {count} chunks for doc_id: {doc_id}")