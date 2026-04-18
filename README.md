# DocChat — Chat with Documents (RAG System)

A production-ready **Retrieval Augmented Generation** (RAG) application that lets you upload PDF documents and ask questions about their contents. Answers are grounded in your documents with source citations.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         Browser                             │
│   React UI  ─── SSE stream ──► ChatInterface                │
│   FileUpload ──► POST /upload                               │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP / SSE
┌──────────────────────▼──────────────────────────────────────┐
│                    FastAPI Backend                           │
│                                                             │
│  POST /upload                                               │
│    DocumentLoader ──► ChunkingService ──► EmbeddingService  │
│                                      └──► VectorStore(FAISS)│
│                                                             │
│  POST /query  (SSE)                                         │
│    EmbeddingService(query) ──► VectorStore.search()         │
│    ──► RAGPipeline ──► OpenAI GPT-4o (stream)               │
│    ──► SSE: sources + tokens                                │
│                                                             │
│  GET /history/{session_id}                                  │
└─────────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn |
| LLM | OpenAI GPT-4o (streaming) |
| Embeddings | OpenAI text-embedding-3-small |
| Vector DB | FAISS (local, persisted to disk) |
| PDF Parsing | PyPDF |
| Chunking | tiktoken (cl100k_base) |
| Frontend | React 18, SSE Fetch API |
| Containerisation | Docker, Docker Compose |

## Project Structure

```
AI-Chat-with-Documents-RAG-System-/
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI app factory
│   │   ├── config.py             # Pydantic settings (from .env)
│   │   ├── dependencies.py       # DI singletons
│   │   ├── api/
│   │   │   ├── session_store.py  # In-memory session store
│   │   │   └── routes/
│   │   │       ├── documents.py  # POST /upload, GET /upload/documents
│   │   │       ├── chat.py       # POST /query  (SSE)
│   │   │       └── history.py    # GET/DELETE /history/{id}
│   │   ├── services/
│   │   │   ├── document_loader.py   # PDF → RawPage list
│   │   │   ├── chunking_service.py  # Recursive char splitter (tiktoken)
│   │   │   ├── embedding_service.py # OpenAI embeddings (batched)
│   │   │   ├── vector_store.py      # FAISS IndexFlatIP + persistence
│   │   │   └── rag_pipeline.py      # Retrieve → prompt → stream
│   │   ├── models/
│   │   │   └── schemas.py        # Pydantic request/response models
│   │   └── utils/
│   │       └── logger.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css               # Full dark-theme CSS
│   │   ├── components/
│   │   │   ├── ChatInterface.jsx  # Header + messages area + input bar
│   │   │   ├── MessageBubble.jsx  # Markdown + streaming cursor + sources
│   │   │   └── FileUpload.jsx     # Drag-and-drop PDF uploader
│   │   ├── hooks/
│   │   │   ├── useChat.js         # SSE streaming state machine
│   │   │   └── useDocuments.js    # Upload state management
│   │   └── services/
│   │       └── api.js             # All HTTP + SSE calls
│   ├── Dockerfile
│   └── package.json
└── docker-compose.yml
```

## Quick Start — Local Development

### Prerequisites

- Python 3.12+
- Node.js 20+
- An [OpenAI API key](https://platform.openai.com/api-keys)

### 1 — Backend

```bash
cd backend

# Copy and fill in your API key
cp .env.example .env
# Edit .env: set OPENAI_API_KEY=sk-...

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.main:app --reload --port 8000
```

Backend is now running at `http://localhost:8000`.
Interactive docs: `http://localhost:8000/docs`

### 2 — Frontend

```bash
cd frontend
npm install
npm start          # Proxies API requests to localhost:8000 automatically
```

Open `http://localhost:3000`.

## Quick Start — Docker

```bash
# 1. Set your OpenAI key
cp backend/.env.example backend/.env
# Edit backend/.env → OPENAI_API_KEY=sk-...

# 2. Build and run
docker compose up --build

# Frontend → http://localhost:3000
# Backend  → http://localhost:8000
```

FAISS index and uploads are persisted in named Docker volumes (`faiss_data`, `upload_data`).

## API Reference

### `POST /upload`

Upload a PDF document. Returns metadata including `document_id` and chunk count.

```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@my-document.pdf"
```

```json
{
  "document_id": "a1b2c3d4-...",
  "filename": "my-document.pdf",
  "num_chunks": 42,
  "message": "Successfully processed ..."
}
```

### `POST /query`  — SSE Stream

Ask a question. The response is a Server-Sent Events stream.

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"session_id":"abc123","query":"What is the main topic?"}' \
  --no-buffer
```

Event sequence:

```
data: {"type":"sources","data":[{"chunk_id":"...","filename":"doc.pdf","page":3,"text":"...","score":0.91},...]}

data: {"type":"token","data":{"data":"The"}}
data: {"type":"token","data":{"data":" main"}}
data: {"type":"token","data":{"data":" topic"}}
...

data: {"type":"done","data":{}}
```

### `GET /history/{session_id}`

Retrieve full conversation history for a session.

### `DELETE /history/{session_id}`

Clear a session's history.

### `GET /upload/documents`

List all indexed document IDs.

### `GET /health`

```json
{"status": "ok"}
```

## Configuration

All settings are controlled via environment variables in `backend/.env`:

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | **required** | Your OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | Chat model |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `CHUNK_SIZE` | `800` | Max tokens per chunk |
| `CHUNK_OVERLAP` | `150` | Token overlap between chunks |
| `TOP_K_RESULTS` | `5` | Number of chunks retrieved per query |
| `MAX_RESPONSE_TOKENS` | `2048` | Max LLM response length |
| `TEMPERATURE` | `0.1` | LLM temperature (lower = more factual) |
| `SESSION_TTL` | `3600` | Session expiry in seconds |

## Design Decisions

**Cosine similarity via FAISS IndexFlatIP** — Embeddings are L2-normalised before indexing, so inner product equals cosine similarity. This gives better semantic matching than Euclidean distance for embedding vectors.

**RecursiveCharacterTextSplitter** — Splits on `\n\n`, `\n`, `. ` in order, falling back to character-level splitting. Preserves paragraph structure better than fixed-size windows.

**SSE over WebSockets** — Simpler, HTTP-native, no persistent connection management, compatible with load balancers out of the box.

**Sources-first streaming** — Sources are emitted before the first token so the UI can show attribution immediately.

**Session store as module singleton** — Simple and correct for a single-worker deployment. Swap `session_store.py` for a Redis-backed store when scaling horizontally.

## Production Considerations

- **FAISS scaling**: Replace with Qdrant, Pinecone, or pgvector for multi-worker or multi-machine setups.
- **Session store**: Replace in-memory dict with Redis.
- **Auth**: Add an API key middleware or OAuth2 before exposing publicly.
- **Rate limiting**: Add `slowapi` middleware on upload and query routes.
- **File storage**: Move uploaded PDFs to S3/GCS instead of local disk.
- **Observability**: Instrument with OpenTelemetry; FAISS query times and LLM latency are the key metrics.
