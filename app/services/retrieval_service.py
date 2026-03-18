from typing import Any, cast

import logging
import cohere
import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from app.core.config import get_settings
from app.services.document_service import (
    _bm25_corpus,
    _chunk_store,
    _get_or_create_index,
)

settings = get_settings()
cohere_client = cohere.Client(settings.cohere_api_key)


def embed_query(query: str) -> np.ndarray:
    """
    Convert user query into embedding vector using Cohere.
    """
    response = cohere_client.embed(
        texts=[query],
        model="embed-english-v3.0",
        input_type="search_query",
    )

    vec = np.array(response.embeddings, dtype="float32")

    # Normalize vector so cosine similarity works correctly
    faiss.normalize_L2(vec)

    return vec

def rerank_chunks(query: str, chunks: list[dict], top_n: int = 5) -> list[dict]:
    """
    Use Cohere Rerank model to reorder retrieved chunks.
    """

    docs = [c["text"] for c in chunks]

    response = cohere_client.rerank(
        model="rerank-english-v3.0",
        query=query,
        documents=docs,
        top_n=top_n,
    )

    reranked = []

    for r in response.results:
        chunk = chunks[r.index].copy()
        chunk["rerank_score"] = r.relevance_score
        reranked.append(chunk)

    return reranked

def hybrid_retrieve(query: str, top_k: int | None = None) -> list[dict[str, Any]]:
    """
    Hybrid Retrieval = FAISS semantic search + BM25 keyword search
    followed by Cohere Re-Ranking.
    """

    k = top_k or settings.top_k_results
    total = len(_chunk_store)

    if total == 0:
        return []

    # Retrieve extra candidates for reranking
    candidate_k = min(k * 4, total)

    # ─────────────────────────────────────────
    # 1️⃣ FAISS Semantic Search
    # ─────────────────────────────────────────

    index = cast(faiss.Index, _get_or_create_index())
    query_vec = embed_query(query)

    distances, indices = index.search(query_vec, candidate_k)

    faiss_scores: dict[int, float] = {}

    for dist, idx in zip(distances[0], indices[0]):
        if idx != -1:
            faiss_scores[idx] = float(dist)

    # ─────────────────────────────────────────
    # 2️⃣ BM25 Keyword Search
    # ─────────────────────────────────────────

    bm25 = BM25Okapi(_bm25_corpus)

    bm25_raw = bm25.get_scores(query.lower().split())

    max_bm25 = bm25_raw.max() or 1.0
    bm25_norm = bm25_raw / max_bm25

    # ─────────────────────────────────────────
    # 3️⃣ Fuse Scores
    # ─────────────────────────────────────────

    candidate_ids = set(faiss_scores.keys()) | set(
        np.argsort(bm25_norm)[-candidate_k:].tolist()
    )

    scored: list[tuple[float, int]] = []

    vw = settings.vector_weight
    bw = settings.bm25_weight

    for idx in candidate_ids:

        vscore = faiss_scores.get(idx, 0.0)
        bscore = float(bm25_norm[idx]) if idx < len(bm25_norm) else 0.0

        fused_score = vw * vscore + bw * bscore

        scored.append((fused_score, idx))

    scored.sort(reverse=True)

    # Select candidates for reranking
    top_candidates = scored[:candidate_k]

    # ─────────────────────────────────────────
    # 4️⃣ Build Candidate Chunk List
    # ─────────────────────────────────────────

    results: list[dict[str, Any]] = []

    for score, idx in top_candidates:

        chunk = _chunk_store[idx].copy()
        if chunk.get("deleted"):
            continue

        chunk["chunk_id"] = int(idx)
        chunk["score"] = float(round(score, 4))

        results.append(chunk)

    # ─────────────────────────────────────────
    # 5️⃣ RAG Re-Ranking
    # ─────────────────────────────────────────

    reranked_results = rerank_chunks(query, results, top_n=k)

    # Debug logs
    print("Hybrid retrieved:", len(results))
    print("After rerank:", len(reranked_results))

    return reranked_results