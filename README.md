# AI Hybrid RAG Search Engine

A full-stack Retrieval-Augmented Generation (RAG) search engine that lets users upload private documents and ask natural language questions about them. The backend combines FAISS vector search, BM25 keyword search, and Cohere reranking to retrieve the most relevant document chunks, then uses Groq LLM to generate grounded answers with source citations.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Features](#features)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [Frontend](#frontend)
- [Configuration](#configuration)
- [License](#license)

---

## Architecture Overview

### RAG Workflow Diagram

```mermaid
flowchart TD
    %% Global Style Definitions
    classDef userObj fill:#3b82f6,stroke:#2563eb,stroke-width:2px,color:#fff
    classDef react fill:#fde047,stroke:#eab308,stroke-width:2px,color:#854d0e
    classDef fast fill:#4ade80,stroke:#16a34a,stroke-width:2px,color:#064e3b
    classDef pg fill:#a855f7,stroke:#7e22ce,stroke-width:2px,color:#fff
    classDef redis fill:#f87171,stroke:#dc2626,stroke-width:2px,color:#fff
    classDef component fill:#334155,stroke:#475569,stroke-width:2px,color:#f8fafc
    classDef model fill:#f472b6,stroke:#db2777,stroke-width:2px,color:#fff

    %% Nodes
    User(("👤<br/>User")):::userObj
    React(["React Frontend"]):::react
    FastAPI(["FastAPI Backend"]):::fast
    
    subgraph Storage [Data & Session]
        direction LR
        PG[("PostgreSQL")]:::pg
        Redis[("Redis Cache")]:::redis
    end

    subgraph Ingestion [Data Ingestion Workflow]
        direction TB
        Extractor["📄 Text Extractor & Splitter"]:::component
        Embed["📊 Cohere Embed v3"]:::model
        FAISS[("FAISS Index")]:::pg
        BM25[("📑 BM25 Corpus")]:::pg
    end

    subgraph RAG [RAG Retrieval & Generation]
        direction TB
        Fusion["⚖️ Weighted Score Fusion"]:::component
        Rerank["🏅 Cohere Rerank v3"]:::model
        Groq["🤖 Groq LLM (Llama 3)"]:::model
    end

    %% Flow Connections
    User <-->|Interact| React
    React <-->|API Requests| FastAPI
    
    FastAPI <-->|Metadata| PG
    FastAPI <-->|Cache| Redis
    
    %% Ingestion Flow
    FastAPI -->|Upload| Extractor
    Extractor --> Embed -->|Vectors| FAISS
    Extractor -->|Tokens| BM25
    
    %% Retrieval Flow
    FastAPI -->|Query| FAISS
    FastAPI -->|Query| BM25
    
    FAISS -->|Candidates| Fusion
    BM25 -->|Candidates| Fusion
    
    %% Generation Flow
    Fusion -->|Hybrid Results| Rerank
    Rerank -->|Top Context| Groq
    Groq -->|Grounded Answer| FastAPI

    %% Subgraph Styling (Better Colors)
    style Ingestion fill:#1e293b,stroke:#334155,stroke-width:2px,color:#fff
    style RAG fill:#1e293b,stroke:#334155,stroke-width:2px,color:#fff
    style Storage fill:none,stroke:none
```

The system follows a hybrid retrieval approach:

1. Uploaded documents are chunked and embedded using Cohere Embed v3.
2. Chunks are stored in a FAISS inner-product index and a BM25 corpus.
3. At query time, both FAISS and BM25 retrieve candidates.
4. Candidate scores are fused using weighted combination.
5. Cohere Rerank v3 reorders the fused candidates.
6. Groq LLM generates a grounded answer using the top chunks as context.

---

## Tech Stack

### Backend
| Component         | Technology                        |
|-------------------|-----------------------------------|
| Web Framework     | FastAPI                           |
| Database          | PostgreSQL 16 (via SQLAlchemy)    |
| Async DB Driver   | asyncpg                           |
| Vector Index      | FAISS (faiss-cpu)                 |
| Keyword Search    | BM25 (rank-bm25)                 |
| Embeddings        | Cohere Embed English v3.0        |
| Reranking         | Cohere Rerank English v3.0       |
| LLM               | Groq (Llama 3 8B / Mixtral)      |
| Auth              | JWT (python-jose + passlib)      |
| Caching           | Redis 7                           |
| Containerization  | Docker + Docker Compose           |

### Frontend
| Component         | Technology                        |
|-------------------|-----------------------------------|
| Framework         | React 19 (Vite)                   |
| Markdown Render   | react-markdown + remark-gfm      |
| Styling           | Vanilla CSS (custom design system)|
| API Comm          | Native fetch API                  |

---

## Features

- Upload PDF, TXT, Markdown, DOCX, and code files
- Hybrid search combining semantic (FAISS) and keyword (BM25) retrieval
- Cohere-powered reranking for precision
- Contextual Q&A with source citations
- Streaming and non-streaming answer modes
- Chat session history persisted in PostgreSQL
- JWT-based user authentication (register / login)
- Document management (upload, list, delete)
- Responsive dark-mode UI with glassmorphism design
- Markdown-formatted AI responses (headings, lists, code blocks, tables)

---

## Project Structure

```
ai-search-engine/
|-- app/
|   |-- api/
|   |   |-- routes/
|   |       |-- auth.py          # Register, login, JWT verification
|   |       |-- chat.py          # Query endpoint, session management
|   |       |-- documents.py     # Upload, list, delete documents
|   |-- core/
|   |   |-- config.py            # Pydantic settings from .env
|   |-- db/
|   |   |-- database.py          # Async SQLAlchemy engine and session
|   |-- models/
|   |   |-- models.py            # ORM models (User, Document, ChatSession, ChatMessage)
|   |-- services/
|   |   |-- document_service.py  # Text extraction, chunking, FAISS ingestion
|   |   |-- retrieval_service.py # Hybrid FAISS+BM25 retrieval, Cohere reranking
|   |   |-- llm_service.py       # Groq LLM prompt building and answer generation
|   |   |-- evaluation_service.py# Precision@K metric
|   |-- main.py                  # FastAPI app entry point
|
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |   |-- Auth.jsx         # Login and registration form
|   |   |   |-- ChatInterface.jsx# Chat UI with document management
|   |   |-- App.jsx              # Root component with auth routing
|   |   |-- App.css              # Application styles
|   |   |-- index.css            # Global design system tokens
|   |   |-- main.jsx             # React entry point
|   |-- vite.config.js           # Vite dev server with API proxy
|   |-- package.json
|
|-- docker-compose.yml           # API + PostgreSQL + Redis services
|-- Dockerfile                   # Python 3.11 slim image
|-- requirements.txt             # Python dependencies
|-- .env.example                 # Template for environment variables
|-- .dockerignore
|-- .gitignore
```

---

## Prerequisites

- Docker Desktop (for running the backend stack)
- Node.js 18+ and npm (for the frontend)
- A Cohere API key (free tier available at https://dashboard.cohere.com/api-keys)
- A Groq API key (free tier available at https://console.groq.com/keys)

---

## Getting Started

### 1. Clone the repository

```bash
git clone <repository-url>
cd ai-search-engine
```

### 2. Set up environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your API keys:

```
COHERE_API_KEY=your-cohere-api-key
GROQ_API_KEY=your-groq-api-key
SECRET_KEY=a-random-secret-string
```

### 3. Start the backend

```bash
docker compose up --build -d
```

This starts three containers:
- **api** -- FastAPI application on port 8000
- **postgres** -- PostgreSQL 16 on port 5432
- **redis** -- Redis 7 on port 6379

Verify the backend is running:

```bash
curl http://localhost:8000/docs
```

### 4. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend starts on http://localhost:5173 (or the next available port).

### 5. Use the application

1. Open the frontend URL in your browser.
2. Register a new account with your email and password.
3. Log in with your credentials.
4. Upload documents using the attachment icon in the chat input bar.
5. Ask questions about your uploaded documents in the chat.

---

## Environment Variables

| Variable             | Description                                      | Default                        |
|----------------------|--------------------------------------------------|--------------------------------|
| `APP_ENV`            | Application environment                          | `development`                  |
| `SECRET_KEY`         | JWT signing secret                               | (must be set)                  |
| `DATABASE_URL`       | PostgreSQL connection string                     | (set in docker-compose)        |
| `REDIS_URL`          | Redis connection string                          | `redis://localhost:6379`       |
| `COHERE_API_KEY`     | Cohere API key for embeddings and reranking      | (must be set)                  |
| `GROQ_API_KEY`       | Groq API key for LLM inference                   | (must be set)                  |
| `GROQ_MODEL`         | Groq model identifier                            | `llama3-8b-8192`               |
| `VECTOR_WEIGHT`      | Weight for vector search in fusion                | `0.7`                          |
| `BM25_WEIGHT`        | Weight for BM25 search in fusion                  | `0.3`                          |
| `TOP_K_RESULTS`      | Number of top results to return                   | `5`                            |
| `FAISS_INDEX_PATH`   | File path for persisted FAISS index               | `./storage/faiss_index`        |
| `MAX_UPLOAD_SIZE_MB` | Maximum upload file size in megabytes             | `20`                           |
| `ALLOWED_EXTENSIONS` | Comma-separated allowed file extensions           | `pdf,txt,md,py,js,ts,docx,xlsx`|

---

## API Reference

All endpoints are prefixed with `/api/v1`.

### Authentication

| Method | Endpoint           | Description                    | Auth Required |
|--------|--------------------|--------------------------------|---------------|
| POST   | `/auth/register`   | Create a new user account      | No            |
| POST   | `/auth/login`      | Login and receive JWT token    | No            |
| GET    | `/auth/me`         | Get current user info          | Yes           |

### Documents

| Method | Endpoint               | Description                    | Auth Required |
|--------|------------------------|--------------------------------|---------------|
| POST   | `/documents/upload`    | Upload and ingest a document   | Yes           |
| GET    | `/documents/`          | List all user documents        | Yes           |
| DELETE | `/documents/{doc_id}`  | Delete a document              | Yes           |

### Chat

| Method | Endpoint                          | Description                    | Auth Required |
|--------|-----------------------------------|--------------------------------|---------------|
| POST   | `/chat/query`                     | Ask a question (RAG pipeline)  | Yes           |
| GET    | `/chat/sessions`                  | List chat sessions             | Yes           |
| GET    | `/chat/sessions/{id}/history`     | Get messages for a session     | Yes           |

Interactive API documentation is available at http://localhost:8000/docs (Swagger UI).

---

## Frontend

The frontend is a single-page React application with a ChatGPT-inspired interface.

### Key Design Decisions

- **Unified chat layout** -- No sidebar. Documents are managed inline via an attachment icon and context pills above the input bar.
- **Markdown rendering** -- AI responses are rendered with full Markdown support including headings, bold, lists, code blocks, and tables.
- **JWT auth flow** -- Tokens are stored in localStorage and attached as Bearer tokens to all API requests. Expired tokens trigger automatic logout.
- **Error boundary** -- A React ErrorBoundary catches rendering crashes and displays a recovery button.

### Development

```bash
cd frontend
npm install
npm run dev
```

### Production Build

```bash
npm run build
```

The output is written to `frontend/dist/`.

---

## Configuration

### Hybrid Search Weights

The retrieval system fuses FAISS semantic scores and BM25 keyword scores using configurable weights:

```
fused_score = VECTOR_WEIGHT * faiss_score + BM25_WEIGHT * bm25_score
```

Adjust `VECTOR_WEIGHT` and `BM25_WEIGHT` in `.env` to tune the balance between semantic understanding and keyword matching.

### Supported File Types

By default, the following file types can be uploaded: PDF, TXT, Markdown, Python, JavaScript, TypeScript, DOCX, and XLSX. Modify the `ALLOWED_EXTENSIONS` variable to add or remove types.

### Chunk Settings

Document text is split using a sliding window with 500-word chunks and 100-word overlap. These values can be adjusted in `app/services/document_service.py`.

---

## License

This project is provided as-is for educational and personal use.
