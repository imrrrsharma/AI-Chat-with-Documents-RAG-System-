"""
Backend integration test — run with:  python test_backend.py
Requires:
  - Backend running on localhost:8000
  - ANTHROPIC_API_KEY set in .env with credits
  - sentence-transformers installed (pip install sentence-transformers)
"""
import json
import sys
import uuid

import requests

BASE = "http://localhost:8000"
SESSION_ID = str(uuid.uuid4())

PASS = "\033[92m PASS\033[0m"
FAIL = "\033[91m FAIL\033[0m"


def section(title):
    print(f"\n{'─'*60}")
    print(f"  {title}")
    print('─'*60)


# ── 1. Health ─────────────────────────────────────────────────────────────────
section("1. Health check")
r = requests.get(f"{BASE}/health", timeout=5)
assert r.status_code == 200 and r.json() == {"status": "ok"}, r.text
print(f"{PASS}  GET /health → {r.json()}")


# ── 2. Upload PDF ─────────────────────────────────────────────────────────────
section("2. Upload demo PDF")

try:
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Test Document — RAG Demo", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)

    content = [
        ("Python", "Python is a high-level, interpreted programming language known for simplicity. It supports multiple programming paradigms including procedural, object-oriented and functional programming."),
        ("FastAPI", "FastAPI is a modern, high-performance web framework for building APIs with Python based on standard type hints. It is one of the fastest Python frameworks available."),
        ("FAISS", "FAISS (Facebook AI Similarity Search) is a library for efficient similarity search and clustering of dense vectors, widely used for nearest neighbor search in machine learning applications."),
        ("RAG Pipeline", "A RAG pipeline works in two phases: indexing (chunking documents, embedding chunks, storing in vector DB) and retrieval (embedding the query, finding top-k similar chunks, prompting the LLM with context)."),
        ("Claude", "Claude is an AI assistant made by Anthropic. It is designed to be helpful, harmless and honest. Claude can answer questions, write code, summarize documents and engage in nuanced conversation."),
    ]
    for title, body in content:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, body)
        pdf.ln(3)

    pdf.output("_test_doc.pdf")
    pdf_path = "_test_doc.pdf"
    print(f"  Created {pdf_path}")
except ImportError:
    pdf_path = "demo.pdf"
    print(f"  fpdf2 not found — using {pdf_path}")

with open(pdf_path, "rb") as f:
    r = requests.post(
        f"{BASE}/upload",
        files={"file": (pdf_path, f, "application/pdf")},
        timeout=300,  # first run may download embedding model (~90 MB)
    )

if r.status_code != 201:
    print(f"{FAIL}  Upload failed {r.status_code}: {r.text}")
    sys.exit(1)

data = r.json()
DOC_ID = data["document_id"]
print(f"{PASS}  POST /upload")
print(f"       document_id = {DOC_ID}")
print(f"       num_chunks  = {data['num_chunks']}")


# ── 3. List documents ─────────────────────────────────────────────────────────
section("3. List indexed documents")
r = requests.get(f"{BASE}/upload/documents", timeout=10)
assert r.status_code == 200
docs = r.json()
assert DOC_ID in docs
print(f"{PASS}  GET /upload/documents → {docs}")


# ── 4. Query (streaming SSE via Claude) ───────────────────────────────────────
section("4. Query — streaming SSE (Claude)")

QUERY = "What is FastAPI and why is it fast?"
body = json.dumps({"session_id": SESSION_ID, "query": QUERY, "document_ids": [DOC_ID]})

print(f"  Query: \"{QUERY}\"")
print(f"  Session: {SESSION_ID[:8]}...")
print()

r = requests.post(
    f"{BASE}/query",
    data=body,
    headers={"Content-Type": "application/json"},
    stream=True,
    timeout=60,
)
assert r.status_code == 200, f"Query failed: {r.status_code} {r.text}"

sources_received = False
tokens = []

for raw_line in r.iter_lines():
    if not raw_line:
        continue
    line = raw_line.decode("utf-8")
    if not line.startswith("data: "):
        continue
    try:
        payload = json.loads(line[6:])
    except json.JSONDecodeError:
        continue

    if payload["type"] == "sources":
        sources_received = True
        srcs = payload["data"]
        print(f"  Sources ({len(srcs)}):")
        for s in srcs:
            print(f"    [{s['filename']} p.{s['page']}]  score={s.get('score','?')}  \"{s['text'][:80]}...\"")
        print()
        print("  Answer: ", end="", flush=True)

    elif payload["type"] == "token":
        tok = payload["data"]["data"]
        tokens.append(tok)
        print(tok, end="", flush=True)

    elif payload["type"] == "done":
        print()
        break

    elif payload["type"] == "error":
        print(f"\n{FAIL}  SSE error: {payload['data']['message']}")
        sys.exit(1)

full_answer = "".join(tokens)
assert sources_received, "No sources event received"
assert len(full_answer) > 20, "Answer too short"
print(f"\n{PASS}  Streaming complete ({len(tokens)} tokens, {len(srcs)} sources)")


# ── 5. History ────────────────────────────────────────────────────────────────
section("5. Chat history")
r = requests.get(f"{BASE}/history/{SESSION_ID}", timeout=10)
assert r.status_code == 200
msgs = r.json()["messages"]
assert len(msgs) == 2
print(f"{PASS}  GET /history → {len(msgs)} messages (user + assistant)")
print(f"       Sources stored in history: {len(msgs[1].get('sources') or [])}")


# ── 6. Clear history ──────────────────────────────────────────────────────────
section("6. Clear history")
r = requests.delete(f"{BASE}/history/{SESSION_ID}", timeout=10)
assert r.status_code == 204
assert requests.get(f"{BASE}/history/{SESSION_ID}", timeout=10).json()["messages"] == []
print(f"{PASS}  DELETE /history → cleared")


# ── 7. Error handling ─────────────────────────────────────────────────────────
section("7. Error handling")
r = requests.post(f"{BASE}/upload", files={"file": ("t.txt", b"hi", "text/plain")}, timeout=10)
assert r.status_code == 415
print(f"{PASS}  Non-PDF → 415")

r = requests.post(f"{BASE}/query", json={"session_id": "x", "query": ""}, timeout=10)
assert r.status_code == 422
print(f"{PASS}  Empty query → 422")


section("ALL TESTS PASSED ✓")
print("  Backend + Claude LLM + local embeddings: fully operational.\n")
