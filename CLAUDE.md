# DocChat — RAG System: Project Context for Claude

## What this project is

A production-ready **Chat with Documents** web app using Retrieval Augmented Generation (RAG).
Users upload PDFs, embeddings are stored in FAISS, and questions are answered by Claude grounded in the document chunks.

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.13, FastAPI, Uvicorn |
| LLM | Anthropic Claude (`claude-sonnet-4-6`) via streaming |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` — **local, free, no API key** (384-dim) |
| Vector DB | FAISS `IndexFlatIP` (cosine via L2-normalised inner product) |
| PDF parsing | PyPDF |
| Chunking | tiktoken `cl100k_base`, recursive char splitter |
| Frontend | React 18, SSE Fetch API, react-markdown |
| Container | Docker + Docker Compose |

## How to run locally

```bash
# Backend — from /backend
cp .env.example .env      # set ANTHROPIC_API_KEY
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend — from /frontend
npm install
npm start                  # proxies /upload /query /history → localhost:8000
```

## Key files

```
backend/app/
  main.py               FastAPI app factory, CORS, global exception handler
  config.py             Pydantic settings (ANTHROPIC_API_KEY, EMBEDDING_MODEL, etc.)
  dependencies.py       @lru_cache singletons wired via FastAPI Depends()
  api/
    session_store.py    In-memory session store with TTL eviction
    routes/
      documents.py      POST /upload  (PDF → chunks → local embeddings → FAISS)
      chat.py           POST /query   (SSE stream: sources then Claude tokens)
      history.py        GET/DELETE /history/{session_id}
  services/
    document_loader.py   PDF bytes → list of RawPage (text per page)
    chunking_service.py  Recursive split on \n\n / \n / ". " / " " / char
    embedding_service.py sentence-transformers, async via run_in_executor
    vector_store.py      FAISS IndexFlatIP + pickle metadata, persists to disk
    rag_pipeline.py      retrieve() → _build_context() → stream Claude → SSE
```

## API endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/upload` | Upload PDF; returns document_id + num_chunks |
| GET | `/upload/documents` | List all indexed document IDs |
| POST | `/query` | SSE stream; body: `{session_id, query, document_ids?}` |
| GET | `/history/{session_id}` | Full chat history for session |
| DELETE | `/history/{session_id}` | Clear session history |
| GET | `/health` | Health check |

## SSE event format (POST /query)

```
data: {"type":"sources","data":[{chunk_id, filename, page, text, score}, ...]}
data: {"type":"token","data":{"data":"word"}}
data: {"type":"done","data":{}}
data: {"type":"error","data":{"message":"..."}}
```

## Environment variables (backend/.env)

```
ANTHROPIC_API_KEY=sk-ant-...    # from console.anthropic.com/settings/keys
ANTHROPIC_MODEL=claude-sonnet-4-6
EMBEDDING_MODEL=all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384
CHUNK_SIZE=800
CHUNK_OVERLAP=150
TOP_K_RESULTS=5
MAX_RESPONSE_TOKENS=2048
TEMPERATURE=0.1
UPLOAD_DIR=uploads
FAISS_INDEX_DIR=faiss_index
CORS_ORIGINS=["http://localhost:3000"]
SESSION_TTL=3600
```

## Known issues & fixes applied

| Issue | Fix |
|---|---|
| `numpy 1.26` segfault on Python 3.13 + Windows | Upgraded to `numpy>=2.1.0` in requirements.txt |
| Upload Axios 30s timeout | `/upload` now uses 180s timeout in `frontend/src/services/api.js` |
| Windows User env var overriding `.env` | Must clear: `[System.Environment]::SetEnvironmentVariable('OPENAI_API_KEY', $null, 'User')` |
| Switched from OpenAI → Anthropic LLM | `rag_pipeline.py` uses `anthropic.AsyncAnthropic().messages.stream()` |
| Switched from OpenAI → local embeddings | `embedding_service.py` uses `sentence-transformers` (384-dim, free) |
| Old 1536-dim FAISS index deleted | Must re-upload documents after this switch |

## Architecture notes

- **Embeddings are local**: `sentence-transformers` runs on CPU (or GPU), no API calls, instant.
  First run downloads the model (~90 MB) to `~/.cache/torch/sentence_transformers/`.
- **Claude streaming**: `anthropic.AsyncAnthropic().messages.stream()` async context manager;
  `system` prompt is a separate parameter (not a role in the messages array).
- **Anthropic message format**: No `system` role in messages list — passed as `system=` kwarg.
  Messages must alternate user/assistant; first must be user.
- **Cosine similarity**: FAISS `IndexFlatIP` + `faiss.normalize_L2()` → inner product = cosine.
- **FAISS dimension**: 384 (all-MiniLM-L6-v2). Old 1536-dim OpenAI indexes are incompatible — delete `faiss_index/` folder when switching models.
- **DI pattern**: All services are `@lru_cache` singletons injected via FastAPI `Depends()`.

## Testing

```bash
cd backend
python test_backend.py   # full end-to-end: upload → query → history → error cases
```

## IDE venv note

The IDE uses `d:\Download\Antigravity Project\.venv` for type checking.
The backend runs from the system Python (`C:\Users\rishu\AppData\Local\Programs\Python\Python313`).
Install packages in both to silence IDE warnings:
```bash
"d:/Download/Antigravity Project/.venv/Scripts/pip.exe" install -r backend/requirements.txt
```
