<div align="center">

# Chat-With-PDF

**Upload a PDF, ask questions, and get answers grounded strictly in the document — with page citations and a confidence score. If the answer isn't in the file, it says so instead of inventing one.**

![version](https://img.shields.io/badge/version-2.0.0-2ea44f?style=flat-square)
![python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![license](https://img.shields.io/badge/license-MIT-yellow?style=flat-square)

<p align="center">
  <a href="Chat-With-PDF-Demo-FINAL.mp4">
    <img src="chat-with-pdf-demo.gif" alt="Chat-With-PDF demo: PDF indexed, grounded answer with page citations and confidence score, Cascade-7 answer at 100% confidence, and the app refusing to answer a question not in the PDF" width="900">
  </a>
</p>
<p align="center">
  <strong>▶ <a href="Chat-With-PDF-Demo-FINAL.mp4">Watch the full 2:23 demo</a> · <a href="https://chat-with-pdf-swart.vercel.app/">Live app</a></strong>
</p>

**[Live app](https://chat-with-pdf-swart.vercel.app/)** · **[API docs](https://chat-with-pdf-2-832a.onrender.com/docs)**

<sub>Free-tier hosting — the first request after inactivity takes ~50 s while the backend wakes.</sub>

</div>

## What's new in v2.0.0

v1 was a traditional RAG pipeline — `RecursiveCharacterTextSplitter`, dense-only similarity search, one LLM call, basic UI. v2 keeps the idea but rebuilds the retrieval core on LangChain's LCEL:

- **Hybrid retrieval** — dense vectors (Chroma) plus keyword search (BM25), merged and deduplicated.
- **Cross-encoder re-ranking** — FlashRank re-scores every passage; only the top 3 above a 0.25 threshold survive.
- **Refusal over hallucination** — if the evidence is weak, the API refuses instead of making something up.
- **LCEL generation** — `prompt | model | parser` with automatic fallback across four Gemini models.
- **Modular backend** — indexing / retrieval / augmentation / generation packages behind a thin orchestrator.
- **UI refresh** — drag-and-drop upload, citation chips, confidence meter, toasts, backend status pill.

## Architecture

![Architecture](architecture.svg)

Upload path: PDF → `PyPDFLoader` → `RecursiveCharacterTextSplitter` (600 chars, 80 overlap) → `gemini-embedding-2` → Chroma + BM25.

Question path: hybrid search (k = 8 from each retriever) → FlashRank re-rank → relevance gate → LCEL chain → answer with `[Page N]` citations and a confidence score. The gate is the interesting bit: passages scoring below 0.25 are dropped, and if nothing survives the API returns a grounded refusal without ever calling the LLM.

The generation chain itself is one LCEL expression:

```python
generation_chain = rag_prompt_template | llm_with_fallbacks | StrOutputParser()
```

`llm_with_fallbacks` is `gemini-3.1-flash-lite` with three fallback models, so an overloaded API degrades instead of failing.

## API

| Method | Endpoint | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | — | status + version |
| `POST` | `/upload` | multipart `file` (PDF) | `status`, `message`, `chunks_indexed` |
| `POST` | `/ask` | `{"question": "..."}` | `answer`, `citations`, `confidence_score` |

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What dataset did they use?"}'
```

Each upload replaces the previous index — one document at a time.

## Running locally

Backend (Python 3.10+, a [Gemini API key](https://aistudio.google.com/apikey)):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
echo "GOOGLE_API_KEY=your_key" > .env
uvicorn main:app --reload --port 8000
```

Frontend (Node 18+):

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

## Evaluation

`eval/` ships a golden dataset — a synthetic 6-page report with facts planted on known pages, plus 32 questions covering keyword lookup, paraphrase, multi-hop reasoning, citations, and trap questions — and a harness that scores retrieval, answers, and refusal behaviour:

```bash
python eval/evaluate_rag.py --mode full                       # in-process pipeline
python eval/evaluate_rag.py --mode api --api <backend-url>    # against a live deployment
```

Latest run against the deployed pipeline ([full report](eval/README.md)):

| Metric | Result |
|---|---|
| Answer pass rate | 84% |
| Citation accuracy | 85% |
| Refusal accuracy on unanswerable questions | 100% |
| Adversarial false-premise pass rate | 100% |
| Hallucination flags (forbidden facts in answers) | 0 |
| Latency mean / p95 | 2.77s / 5.33s |

The failure analysis is the useful half: the misses are the relevance gate over-refusing on vague paraphrases, and one multi-hop question that needs two pages but only three passages survive re-ranking — two knobs the eval lets you tune deliberately.

## Tech stack

React 19 · Vite · FastAPI · LangChain (LCEL) · ChromaDB · BM25 (`rank-bm25`) · FlashRank · Gemini (`gemini-embedding-2`, `gemini-3.1-flash-lite`)

## Limitations

- Scanned PDFs need OCR, which isn't implemented — text-less files are rejected with a clear error.
- One document at a time: a new upload replaces the index (BM25 is in-memory and rebuilt per upload).
- On the free tier, vectors don't survive redeploys and cold starts take ~50 s.
- No auth, and no automated tests yet.

## What's next

- Streamed responses
- Follow-up questions (conversation memory)
- Multi-document sessions
- OCR for scanned PDFs
- Persistent vector store
- An eval set, so chunking and retrieval changes are measured instead of guessed

## License

[MIT](LICENSE)
