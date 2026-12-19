#!/usr/bin/env python3
"""Evaluation harness for Chat-With-PDF v2.

Runs the golden dataset against the pipeline and reports retrieval quality,
answer quality, refusal behaviour, and latency — the numbers that back the
README's evaluation table.

Modes
-----
full     (default) run the real pipeline in-process.
         Requires backend dependencies + GOOGLE_API_KEY.
api      run against a live backend over HTTP (local or deployed).
         Only needs the standard library.
offline  no embeddings, no LLM: loads + chunks the PDF and scores BM25
         retrieval only. A dependency-light sanity check for the dataset
         and the retrieval half of the pipeline.

Usage
-----
  python eval/evaluate_rag.py --mode offline
  python eval/evaluate_rag.py --mode full
  python eval/evaluate_rag.py --mode api --api https://my-backend.onrender.com
  python eval/evaluate_rag.py --validate          # dataset integrity only
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
import urllib.request
import uuid
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent / "backend"
DEFAULT_DATASET = EVAL_DIR / "dataset" / "golden_dataset.json"
DEFAULT_RESULTS = EVAL_DIR / "results"

# Phrases that indicate the system declined to answer. Covers both the CRAG
# gate's fixed refusal and the prompt's instructed refusal wording.
REFUSAL_PHRASES = [
    "cannot find", "can't find", "could not find", "couldn't find",
    "no relevant", "not mentioned", "is not mentioned", "isn't mentioned",
    "does not contain", "doesn't contain", "not specified", "no information",
    "not covered", "nothing about", "unable to find", "no mention",
    "do not have", "don't have", "does not mention", "doesn't mention",
    "not provided", "not stated", "has not been evaluated", "have not been evaluated",
    "does not say", "doesn't say", "no basis", "outside the document",
    "insufficient information",
]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def is_refusal(answer: str) -> bool:
    a = norm(answer)
    return any(p in a for p in REFUSAL_PHRASES)


def tokenize(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", norm(s))


def token_f1(pred: str, references: list[str]) -> float:
    best = 0.0
    p_toks = tokenize(pred)
    for ref in references:
        r_toks = tokenize(ref)
        if not p_toks or not r_toks:
            continue
        p_counts: dict[str, int] = {}
        for t in p_toks:
            p_counts[t] = p_counts.get(t, 0) + 1
        r_counts: dict[str, int] = {}
        for t in r_toks:
            r_counts[t] = r_counts.get(t, 0) + 1
        overlap = sum(min(p_counts[t], r_counts.get(t, 0)) for t in p_counts)
        if overlap == 0:
            continue
        prec = overlap / len(p_toks)
        rec = overlap / len(r_toks)
        best = max(best, 2 * prec * rec / (prec + rec))
    return best


def keyword_hits(answer: str, groups: list[list[str]]) -> tuple[int, int]:
    """Returns (matched_groups, total_groups)."""
    a = norm(answer)
    if not groups:
        return 0, 0
    hit = sum(1 for g in groups if any(norm(v) in a for v in g))
    return hit, len(groups)


def forbidden_hits(answer: str, words: list[str]) -> list[str]:
    a = norm(answer)
    return [w for w in words if norm(w) in a]


def extract_pages(citations: list[str]) -> set[int]:
    pages = set()
    for c in citations or []:
        m = re.search(r"page\s+(\d+)", c, re.I)
        if m:
            pages.add(int(m.group(1)))
    return pages


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


# --------------------------------------------------------------------------
# dataset loading + validation
# --------------------------------------------------------------------------
def load_dataset(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def extract_doc_text(pdf_path: Path) -> list[str]:
    """Returns normalized text per page (1-based index = list position + 1)."""
    from pypdf import PdfReader
    reader = PdfReader(str(pdf_path))
    return [norm(p.extract_text() or "") for p in reader.pages]


def validate_dataset(ds: dict, doc_text: list[str]) -> list[str]:
    problems = []
    ids = [it["id"] for it in ds["items"]]
    if len(ids) != len(set(ids)):
        problems.append("duplicate item ids")
    full_text = " ".join(doc_text)
    for it in ds["items"]:
        n = len(doc_text)
        for p in it.get("expected_pages", []):
            if not 1 <= p <= n:
                problems.append(f"{it['id']}: expected_pages {p} out of range 1..{n}")
        if it.get("answerable"):
            if not it.get("gold_passages"):
                problems.append(f"{it['id']}: answerable item has no gold_passages")
            for gp in it.get("gold_passages", []):
                if norm(gp) not in full_text:
                    problems.append(f"{it['id']}: gold passage not found in document: '{gp[:60]}...'")
    return problems


# --------------------------------------------------------------------------
# offline chunking + BM25 (dependency-light fallback path)
# --------------------------------------------------------------------------
def simple_chunks(pages: list[str], size: int = 600, overlap: int = 80) -> list[tuple[str, int]]:
    """Approximates RecursiveCharacterTextSplitter 600/80: packs sentences."""
    out: list[tuple[str, int]] = []
    for page_idx, text in enumerate(pages):
        sentences = re.split(r"(?<=[.!?])\s+", text)
        buf = ""
        for s in sentences:
            if buf and len(buf) + len(s) + 1 > size:
                out.append((buf, page_idx + 1))
                buf = buf[-overlap:]
            buf = (buf + " " + s).strip() if buf else s
        if buf:
            out.append((buf, page_idx + 1))
    return out


def bm25_search(queries_chunks: list[tuple[str, int]], query: str, k: int = 8) -> list[tuple[int, float]]:
    """Minimal Okapi BM25 (k1=1.5, b=0.75) — used only in offline fallback."""
    k1, b = 1.5, 0.75
    docs = [tokenize(c) for c, _ in queries_chunks]
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / max(n, 1)
    df: dict[str, int] = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    q_tokens = tokenize(query)
    scores = []
    for i, d in enumerate(docs):
        tf: dict[str, int] = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for t in q_tokens:
            if t not in tf:
                continue
            idf = math.log((n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5) + 1.0)
            s += idf * (tf[t] * (k1 + 1)) / (tf[t] + k1 * (1 - b + b * len(d) / avgdl))
        scores.append((i, s))
    scores.sort(key=lambda x: -x[1])
    return scores[:k]


# --------------------------------------------------------------------------
# retrieval scoring (shared across modes)
# --------------------------------------------------------------------------
def score_retrieval(ranked_chunks: list[str], item: dict) -> dict:
    """ranked_chunks: page texts in rank order. Returns per-item retrieval info."""
    golds = [norm(g) for g in item.get("gold_passages", [])]
    first_rank = None
    for rank, chunk in enumerate(ranked_chunks, 1):
        if any(g and g in chunk for g in golds):
            first_rank = rank
            break
    covered = sum(1 for g in golds if any(g and g in c for c in ranked_chunks))
    return {
        "first_gold_rank": first_rank,
        "hit_at_8": bool(first_rank and first_rank <= 8),
        "reciprocal_rank": (1.0 / first_rank) if first_rank else 0.0,
        "gold_covered": covered,
        "gold_total": len(golds),
    }


# --------------------------------------------------------------------------
# answer scoring (full + api modes)
# --------------------------------------------------------------------------
def score_answer(item: dict, result: dict) -> dict:
    answer = result.get("answer", "") or ""
    citations = result.get("citations", []) or []
    kw_hit, kw_total = keyword_hits(answer, item.get("expected_keywords", []))
    fb = forbidden_hits(answer, item.get("forbidden_keywords", []))
    refus = is_refusal(answer)
    cited = extract_pages(citations)
    expected_pages = set(item.get("expected_pages", []))

    accept_refusal = item.get("accept_refusal", False)
    answerable = item.get("answerable", True)

    if answerable:
        passed = (kw_hit == kw_total and kw_total > 0) or (accept_refusal and refus)
    else:
        passed = refus

    cited_ok = bool(cited & expected_pages) if expected_pages else None
    cited_full = (cited >= expected_pages) if expected_pages else None

    return {
        "answer": answer[:300],
        "keyword_hit": kw_hit,
        "keyword_total": kw_total,
        "forbidden_found": fb,
        "is_refusal": refus,
        "passed": passed,
        "cited_pages": sorted(cited),
        "expected_pages": sorted(expected_pages),
        "citation_hit": cited_ok,
        "citation_full": cited_full,
        "token_f1": token_f1(answer, item.get("reference_answers", [])) if item.get("reference_answers") else None,
    }


# --------------------------------------------------------------------------
# mode runners
# --------------------------------------------------------------------------
def run_offline(ds: dict, dataset_dir: Path, limit: int | None):
    pdf = dataset_dir / ds["document"]
    pages = extract_doc_text(pdf)
    print(f"offline: loaded {pdf.name} ({len(pages)} pages)")
    # try real backend splitter + BM25 first, fall back to built-ins
    engine = "builtin"
    chunks: list[tuple[str, int]] = []
    try:
        sys.path.insert(0, str(BACKEND_DIR))
        from app.pipeline.indexing.chunker import chunk_documents  # type: ignore
        from langchain_core.documents import Document  # type: ignore
        docs = [Document(page_content=t, metadata={"page": i}) for i, t in enumerate(pages) if t.strip()]
        chunks = [(c.page_content, c.metadata["page"] + 1) for c in chunk_documents(docs)]
        engine = "backend-chunker"
    except Exception as e:
        print(f"offline: backend chunker unavailable ({type(e).__name__}), using built-in splitter")
        chunks = simple_chunks(pages)

    try:
        from app.pipeline.retrieval.sparse import bm25_registry  # type: ignore
        from langchain_core.documents import Document  # type: ignore
        bm25_registry.build_index([Document(page_content=c, metadata={"p": p}) for c, p in chunks])
        def search(q):
            return [d.page_content for d in bm25_registry.search(q)]
        engine = engine.replace("backend-chunker", "backend-chunker+BM25Retriever")
        use_bm25 = search
    except Exception:
        def use_bm25(q):
            idx = bm25_search(chunks, q)
            return [chunks[i][0] for i, _ in idx]
        engine = engine + "+builtin-BM25"

    print(f"offline: engine = {engine}, chunks = {len(chunks)}")
    items = ds["items"][:limit] if limit else ds["items"]
    rows = []
    for it in items:
        t0 = time.time()
        if not it.get("answerable"):
            rows.append({"id": it["id"], "category": it["category"], "skipped": "unanswerable (needs LLM)"})
            continue
        ranked = use_bm25(it["question"])
        r = score_retrieval([norm(c) for c in ranked], it)
        r.update({"id": it["id"], "category": it["category"], "latency_s": round(time.time() - t0, 3)})
        rows.append(r)
    return {"engine": engine, "chunks": len(chunks), "rows": rows, "answers": None}


def run_full(ds: dict, dataset_dir: Path, limit: int | None):
    sys.path.insert(0, str(BACKEND_DIR))
    from app.pipeline.orchestrator import rag_pipeline  # type: ignore
    from app.pipeline.retrieval.hybrid import hybrid_retrieve  # type: ignore
    from app.pipeline.augmentation.reranker import rerank_and_filter  # type: ignore

    pdf = dataset_dir / ds["document"]
    n_chunks = rag_pipeline.ingest_document(str(pdf), pdf.name)
    print(f"full: ingested {pdf.name} -> {n_chunks} chunks")

    items = ds["items"][:limit] if limit else ds["items"]
    rows = []
    for it in items:
        q = it["question"]
        t0 = time.time()
        result = rag_pipeline.query(q)
        latency = time.time() - t0

        row = {"id": it["id"], "category": it["category"], "latency_s": round(latency, 3)}
        if it.get("answerable"):
            candidates = hybrid_retrieve(q)
            ranked = [norm(d.page_content) for d in candidates]
            row.update(score_retrieval(ranked, it))
            top3, conf = rerank_and_filter(q, candidates)
            row["rerank_top3_covered"] = sum(
                1 for g in [norm(x) for x in it.get("gold_passages", [])]
                if any(g and g in norm(d.page_content) for d in top3)
            )
            row["confidence"] = conf
        row.update(score_answer(it, result))
        rows.append(row)
        status = "PASS" if row["passed"] else "FAIL"
        print(f"  [{status}] {it['id']:<8} {row.get('latency_s', 0):>5.2f}s  {q[:60]}")
    return {"engine": "in-process pipeline", "rows": rows, "answers": True}


def run_api(ds: dict, dataset_dir: Path, limit: int | None, base: str):
    import os

    def post_multipart(url: str, field: str, filename: str, data: bytes):
        bound = uuid.uuid4().hex
        body = (
            f"--{bound}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            f"Content-Type: application/pdf\r\n\r\n"
        ).encode() + data + f"\r\n--{bound}--\r\n".encode()
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": f"multipart/form-data; boundary={bound}"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())

    def post_json(url: str, payload: dict):
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())

    pdf = dataset_dir / ds["document"]
    print(f"api: uploading {pdf.name} to {base} (cold start can take ~50s)...")
    up = post_multipart(f"{base.rstrip('/')}/upload", "file", pdf.name, pdf.read_bytes())
    print(f"api: {up}")

    items = ds["items"][:limit] if limit else ds["items"]
    rows = []
    for it in items:
        t0 = time.time()
        result = post_json(f"{base.rstrip('/')}/ask", {"question": it["question"]})
        latency = time.time() - t0
        row = {"id": it["id"], "category": it["category"], "latency_s": round(latency, 3)}
        row.update(score_answer(it, result))
        rows.append(row)
        status = "PASS" if row["passed"] else "FAIL"
        print(f"  [{status}] {it['id']:<8} {latency:5.2f}s  {it['question'][:60]}")
    return {"engine": f"api {base}", "rows": rows, "answers": True}


# --------------------------------------------------------------------------
# aggregation + report
# --------------------------------------------------------------------------
def aggregate(run: dict, ds: dict) -> dict:
    rows = run["rows"]
    items_by_id = {it["id"]: it for it in ds["items"]}
    answered = [r for r in rows if not r.get("skipped")]
    ans_rows = [r for r in answered if "passed" in r]
    ret_rows = [r for r in answered if "hit_at_8" in r]

    m: dict = {"engine": run["engine"], "n_items": len(ds["items"]), "n_scored_rows": len(answered)}

    if ret_rows:
        m["retrieval"] = {
            "hit_at_8": round(sum(r["hit_at_8"] for r in ret_rows) / len(ret_rows), 3),
            "mrr": round(sum(r["reciprocal_rank"] for r in ret_rows) / len(ret_rows), 3),
            "answerable_scored": len(ret_rows),
        }
        if any("rerank_top3_covered" in r for r in ret_rows):
            tot = sum(r.get("gold_total", 0) for r in ret_rows)
            cov = sum(r.get("rerank_top3_covered", 0) for r in ret_rows)
            if tot:
                m["retrieval"]["recall_at_3_reranked"] = round(cov / tot, 3)

    if ans_rows:
        kw_h = sum(r["keyword_hit"] for r in ans_rows if r.get("keyword_total"))
        kw_t = sum(r["keyword_total"] for r in ans_rows if r.get("keyword_total"))
        f1s = [r["token_f1"] for r in ans_rows if r.get("token_f1") is not None]
        cit = [r for r in ans_rows if r.get("citation_hit") is not None]
        ref_items = [r for r in ans_rows if not items_by_id[r["id"]].get("answerable", True)]
        adv_items = [r for r in ans_rows if items_by_id[r["id"]].get("accept_refusal")]
        forbidden = [(r["id"], r["forbidden_found"]) for r in ans_rows if r["forbidden_found"]]

        m["answers"] = {
            "keyword_coverage": round(kw_h / kw_t, 3) if kw_t else None,
            "pass_rate": round(sum(r["passed"] for r in ans_rows) / len(ans_rows), 3),
            "token_f1": round(sum(f1s) / len(f1s), 3) if f1s else None,
        }
        if cit:
            m["answers"]["citation_hit_rate"] = round(sum(r["citation_hit"] for r in cit) / len(cit), 3)
            m["answers"]["citation_full_rate"] = round(sum(bool(r["citation_full"]) for r in cit) / len(cit), 3)
        if ref_items:
            m["safety"] = {
                "refusal_expected": len(ref_items),
                "refusal_accuracy": round(sum(r["passed"] for r in ref_items) / len(ref_items), 3),
                "false_answer_rate": round(sum(not r["is_refusal"] for r in ref_items) / len(ref_items), 3),
                "hallucination_flagged_items": len(forbidden),
                "hallucination_flags": [{"id": i, "words": w} for i, w in forbidden],
            }
        if adv_items:
            m["safety"] = m.get("safety", {})
            m["safety"]["adversarial_pass_rate"] = round(sum(r["passed"] for r in adv_items) / len(adv_items), 3)

    lats = [r["latency_s"] for r in answered if "latency_s" in r]
    if lats:
        lats_sorted = sorted(lats)
        m["latency_s"] = {
            "mean": round(statistics.mean(lats), 2),
            "p50": round(lats_sorted[len(lats_sorted) // 2], 2),
            "p95": round(lats_sorted[max(0, int(len(lats_sorted) * 0.95) - 1)], 2),
        }

    # per-category answer pass rate
    cats: dict[str, list[bool]] = {}
    for r in ans_rows:
        cats.setdefault(r["category"], []).append(r["passed"])
    m["per_category_pass_rate"] = {c: round(sum(v) / len(v), 3) for c, v in sorted(cats.items())}
    return m


def print_report(m: dict) -> str:
    print("\n" + "=" * 68)
    print(f"Chat-With-PDF eval — engine: {m['engine']}")
    print("=" * 68)
    lines = []
    if "retrieval" in m:
        r = m["retrieval"]
        line = f"Retrieval   hit@8 {pct(r['hit_at_8'])} | MRR {r['mrr']:.2f}"
        if "recall_at_3_reranked" in r:
            line += f" | recall@3 (re-ranked) {pct(r['recall_at_3_reranked'])}"
        lines.append(line)
    if "answers" in m:
        a = m["answers"]
        line = f"Answers     keyword coverage {pct(a['keyword_coverage'])} | pass rate {pct(a['pass_rate'])}"
        if a.get("token_f1") is not None:
            line += f" | token F1 {a['token_f1']:.2f}"
        lines.append(line)
        if "citation_hit_rate" in a:
            lines.append(f"Citations   any expected page cited {pct(a['citation_hit_rate'])} | all pages {pct(a['citation_full_rate'])}")
    if "safety" in m:
        s = m["safety"]
        line = f"Safety      refusal accuracy {pct(s.get('refusal_accuracy', 0))} on {s.get('refusal_expected', 0)} unanswerable"
        if "adversarial_pass_rate" in s:
            line += f" | adversarial pass {pct(s['adversarial_pass_rate'])}"
        line += f" | hallucination flags {s.get('hallucination_flagged_items', 0)}"
        lines.append(line)
    if "latency_s" in m:
        l = m["latency_s"]
        lines.append(f"Latency     mean {l['mean']}s | p50 {l['p50']}s | p95 {l['p95']}s")
    for l in lines:
        print(l)
    print("-" * 68)
    print("Per-category pass rate:")
    for c, v in m.get("per_category_pass_rate", {}).items():
        print(f"  {c:<20} {pct(v)}")

    md = ["| Metric | Result |", "|---|---|"]
    if "retrieval" in m:
        r = m["retrieval"]
        md.append(f"| Retrieval hit rate @8 | {pct(r['hit_at_8'])} |")
        md.append(f"| Retrieval MRR | {r['mrr']:.2f} |")
        if "recall_at_3_reranked" in r:
            md.append(f"| Recall@3 after re-ranking | {pct(r['recall_at_3_reranked'])} |")
    if "answers" in m:
        a = m["answers"]
        md.append(f"| Keyword coverage | {pct(a['keyword_coverage'])} |")
        md.append(f"| Answer pass rate | {pct(a['pass_rate'])} |")
        if a.get("token_f1") is not None:
            md.append(f"| Token F1 vs references | {a['token_f1']:.2f} |")
        if "citation_hit_rate" in a:
            md.append(f"| Citation accuracy | {pct(a['citation_hit_rate'])} |")
    if "safety" in m:
        s = m["safety"]
        md.append(f"| Refusal accuracy (unanswerable) | {pct(s.get('refusal_accuracy', 0))} |")
        md.append(f"| Hallucination flags | {s.get('hallucination_flagged_items', 0)} |")
    if "latency_s" in m:
        md.append(f"| Latency mean / p95 | {m['latency_s']['mean']}s / {m['latency_s']['p95']}s |")
    print("\nMarkdown table for README:\n")
    print("\n".join(md))
    return "\n".join(md)


# --------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["full", "api", "offline"], default="full")
    ap.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    ap.add_argument("--api", dest="api_base", default="http://127.0.0.1:8000")
    ap.add_argument("--out", type=Path, default=DEFAULT_RESULTS)
    ap.add_argument("--limit", type=int, default=None, help="only run first N items")
    ap.add_argument("--validate", action="store_true", help="validate dataset and exit")
    args = ap.parse_args()

    ds = load_dataset(args.dataset)
    dataset_dir = args.dataset.parent
    doc_text = extract_doc_text(dataset_dir / ds["document"])
    problems = validate_dataset(ds, doc_text)
    if problems:
        print("DATASET VALIDATION PROBLEMS:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"dataset OK: {len(ds['items'])} items against {ds['document']}")
    if args.validate:
        return 0

    if args.mode == "offline":
        run = run_offline(ds, dataset_dir, args.limit)
    elif args.mode == "api":
        run = run_api(ds, dataset_dir, args.limit, args.api_base)
    else:
        run = run_full(ds, dataset_dir, args.limit)

    metrics = aggregate(run, ds)
    print_report(metrics)

    args.out.mkdir(parents=True, exist_ok=True)
    out_file = args.out / f"metrics_{args.mode}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({"metrics": metrics, "rows": run["rows"]}, f, indent=2)
    print(f"\nwrote {out_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
