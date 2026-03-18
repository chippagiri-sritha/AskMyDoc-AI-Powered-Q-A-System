from groq import Groq
from typing import AsyncGenerator, List, Dict, Optional
from typing import Iterator, Any ,cast
import re

from app.core.config import get_settings
from app.services.evaluation_service import precision_at_k
from app.services.retrieval_service import hybrid_retrieve

settings = get_settings()
groq_client: Any = Groq(api_key=settings.groq_api_key)

RAG_SYSTEM_PROMPT = """
You are an AI assistant answering questions from private documents.

Rules:
- Use only the provided context.
- If information is missing say: "I couldn't find this in your documents."
- Format answers clearly using bullet points or headings.
- Keep answers concise and structured.
"""

def clean_llm_output(text: str) -> str:
    # Remove ANSI escape sequences
    text = re.sub(r'\x1B[@-_][0-?]*[ -/]*[@-~]', '', text)

    # Remove all non-printable control characters (except newline and tab)
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)

    return text.strip()

async def rewrite_query(question: str) -> str:
    prompt = f"""
Rewrite the user question to improve document retrieval.

Rules:
- Keep the meaning the same
- Expand keywords if useful
- Keep it short

Question:
{question}
"""

    response = groq_client.chat.completions.create(
        model=settings.groq_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=60,
    )

    return response.choices[0].message.content.strip()

def build_rag_prompt(question: str, chunks: list[dict]) -> str:
    """
    Build prompt including chunk ids so the model can cite sources.
    """

    context_parts = []

    for c in chunks:
        context_parts.append(
            f"[Document {c.get('doc_id')} | Chunk {c.get('chunk_id')}]\n{c.get('text')}"
        )

    context_text = "\n\n---\n\n".join(context_parts)

    return f"""
Context from user's private documents:

{context_text}

Question: {question}

Instructions:
- Answer using ONLY the provided context.
- When referencing information, cite the chunk number like [Chunk 2].
- If the answer is not present, say you couldn't find it.
"""

async def generate_answer(
    question: str,
    session_history: Optional[List[Dict]] = None
) -> Dict[str, Any]:
    """Non-streaming RAG answer with citations."""

    better_query = await rewrite_query(question)
    chunks = hybrid_retrieve(better_query)

    if chunks:
        precision = precision_at_k(chunks, [chunks[0]["doc_id"]], k=5)
        print("Precision@5:", precision)

    messages = [{"role": "system", "content": RAG_SYSTEM_PROMPT}]

    # Inject past conversation
    if session_history:
        messages.extend(session_history[-6:])

    messages.append({
        "role": "user",
        "content": build_rag_prompt(question, chunks)
    })

    try:
        print("Retrieved chunks:", chunks)

        response = groq_client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,
            temperature=0.2,
            max_tokens=1024,
        )

        print("Raw model output:", response.choices[0].message.content)

        raw_answer = response.choices[0].message.content or ""
        clean_answer = clean_llm_output(raw_answer).strip()

        # Build citation sources
        sources = []

        for c in chunks:
            chunk_id = c.get("chunk_id")
            score = c.get("score")

            sources.append({
                "document": str(c.get("file_name")),
                "chunk": int(chunk_id) if chunk_id is not None else None,
                "score": float(score) if score is not None else None
            })

        return {
            "answer": clean_answer,
            "sources": sources
        }

    except Exception as e:
        # Prevent internal server crash
        return {
            "answer": f"LLM Error: {str(e)}",
            "sources": []
        }


async def stream_answer(
    question: str,
    session_history: Optional[List[Dict]] = None
) -> AsyncGenerator[str, None]:
    """Streaming RAG answer (yields text tokens)."""
    chunks = hybrid_retrieve(question)

    messages = [{"role": "system", "content": RAG_SYSTEM_PROMPT}]

    if session_history:
        messages.extend(session_history[-6:])

    messages.append({
        "role": "user",
        "content": build_rag_prompt(question, chunks)
    })

    try:
        stream_response = groq_client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,
            temperature=0.2,
            max_tokens=1024,
            stream=True,
        )

        # Explicitly cast to iterable to satisfy Pyright
        stream = cast(Iterator[Any], stream_response)

        for chunk in stream:
            token = chunk.choices[0].delta.content or ""
            if token:
                clean_token = clean_llm_output(token)
                yield clean_token

    except Exception as e:
        yield f"\n[Streaming Error: {str(e)}]"