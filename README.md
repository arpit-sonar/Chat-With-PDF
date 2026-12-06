# Chat-With-PDF : Full Stack RAG Document Assistant

A document question-answering service. Upload a PDF, ask questions about it, and get answers drawn only from that document. When the answer isn't in the file, it says so instead of generating something plausible.

- **Live app:** https://chat-with-pdf-swart.vercel.app
- **API docs:** https://chat-with-pdf-2-832a.onrender.com/docs

Free-tier hosting, so the first request after inactivity takes roughly 50 seconds while the backend wakes.

---

## How it works

```
PDF ──► PyPDFLoader ──► RecursiveCharacterTextSplitter (1000 / 200)
                              │
                              ▼
                   Google text-embedding-004
                              │
                              ▼
                        ChromaDB
                              │
question ──► embed ──► similarity search, k=3, filtered to the active document
                              │
                              ▼
                   Gemini 3.8 Flash, grounded to retrieved context
                              │
                              ▼
                   Markdown / KaTeX response
```

Each chunk is stored with its source filename as metadata, and retrieval filters on that value so a query only searches the document currently selected.

**Stack:** React, Vite, FastAPI, LangChain, ChromaDB, Gemini, Google Embeddings. Frontend on Vercel, backend on Render.

---

## Running locally

Requirements: Python 3.10+, Node 18+, and a Gemini API key from https://aistudio.google.com/apikey

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```
GOOGLE_API_KEY=your_key_here
ALLOWED_ORIGINS=http://localhost:5173
```

```bash
uvicorn main:app --reload --port 8000
```

Confirm http://localhost:8000/docs loads. Embeddings are persisted to `backend/chroma_db/`, which is gitignored.

### Frontend

```bash
cd frontend
npm install
```

Create `frontend/.env.local`:

```
VITE_BACKEND_URL=http://localhost:8000
```

```bash
npm run dev
```

The app runs at http://localhost:5173.

---

## API

| Method | Endpoint | Body | Response |
|---|---|---|---|
| `POST` | `/upload` | multipart form, field `file` | `{"filename", "message", "chunks"}` |
| `POST` | `/ask` | `{"question", "document_id"}` | `{"answer"}` |

`document_id` is the filename returned by `/upload`.

```bash
curl -X POST http://localhost:8000/upload -F "file=@paper.pdf"

curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What dataset did they use?","document_id":"paper.pdf"}'
```

---

## Design notes

Three choices shape the behaviour of the system.

**Chunking at 1,000 characters with 200 overlap.** Shorter chunks fragment sentences and retrieval returns partial statements that are difficult to answer from. Longer chunks average several topics into one embedding, so a relevant passage scores weakly. The overlap keeps a sentence that falls on a boundary intact in the adjacent chunk.

**Retrieval restricted to the active document.** Without the metadata filter, every uploaded file shares one vector space and answers draw from whichever document ranks highest, regardless of which one the user selected. The filter is what makes multi-document upload usable.

**Refusal over generation.** If retrieval returns nothing, `/ask` returns "No relevant information found in the selected document" without calling the model. Otherwise the prompt instructs the model to state when the retrieved context does not contain the answer.

**Embeddings moved from a local model to an API.** The first version ran `all-MiniLM-L6-v2` in-process. It worked locally but exceeded the memory available on a Render free instance, and the process was killed on the first query after each start. Replacing it with Google's embedding API removed that memory cost. See commit `263abfa`.

---

## Limitations

- **PDFs without selectable text are not supported.** Scans and PDFs exported with CJK fonts lacking Unicode mappings yield no extractable characters. The endpoint returns a clear error; OCR is not implemented.
- **Vectors do not survive a restart on the free tier.** `chroma_db/` is written to ephemeral disk on Render, so uploaded documents are lost when the service sleeps or redeploys.
- **Cold starts take about 50 seconds.** The frontend shows no loading state during that window.
- **No authentication.** Upload is open to anyone with the URL.
- **No tests.** Chunking and retrieval are untested, and they are the parts most likely to regress.
- **Uploads are buffered fully in memory** before parsing.

---

## Planned work

1. Managed vector store, so uploads persist across restarts
2. OCR fallback ahead of the loader, to support scanned documents
3. An evaluation set of question/answer pairs, so chunking changes are measured rather than assumed
4. Streamed responses
5. Authentication and per-user document history

---

## Layout

```
backend/
  main.py             FastAPI app : /upload and /ask
  requirements.txt
frontend/
  src/App.jsx         upload, document selection, question input, answer view
  package.json
```

---

## License

MIT
