# Evaluation

A golden-dataset eval for the RAG pipeline — the numbers behind the README's
evaluation table.

```
eval/
├── dataset/
│   ├── sample_document.pdf    6-page synthetic report with planted facts
│   ├── make_sample_document.py  regenerates the PDF (source of truth)
│   └── golden_dataset.json    32 questions + expected answers, pages, passages
├── evaluate_rag.py            harness: full / api / offline modes
└── results/                   metrics_<mode>.json written per run
```

## Why a synthetic document?

Real documents have no ground truth. The sample report plants every evaluable
fact on a known page (throughput figures on page 1, definitions on page 2,
hyperparameters on page 3, results on page 4, the Cascade-7 internals on page 5)
and deliberately **omits** other facts (authors, funding, costs, outdoor
results). That makes every score deterministic and every failure diagnosable.

## What each category tests

| Category | n | Pipeline aspect under test |
|---|---|---|
| `factual_lookup` | 4 | basic retrieval + grounded generation |
| `numeric_detail` | 4 | exact figures — the classic hallucination trap |
| `keyword_precision` | 3 | BM25 (rare identifiers: `Cascade-7`, `MILL-19`, `G2`) |
| `paraphrase` | 3 | dense retrieval (questions with no keyword overlap) |
| `definition` | 3 | definitional passages |
| `multi_hop` | 3 | synthesis across passages/pages through the re-rank top-3 |
| `list_enumeration` | 2 | complete lists — every member must appear |
| `citation_grounding` | 3 | page-level citation metadata |
| `out_of_scope` | 4 | the corrective gate must refuse |
| `adversarial` | 3 | false premises — refuse or correct, never agree |

## Metrics

- **hit@8 / MRR** — is a gold passage among the retrieved candidates, and how early
- **recall@3 (re-ranked)** — do the passages that survive the FlashRank gate cover the gold facts
- **keyword coverage** — fraction of expected fact groups present in the answer
- **token F1** — token overlap with the reference answer
- **citation accuracy** — do the returned citations point at the expected pages
- **refusal accuracy** — unanswerable questions correctly refused
- **hallucination flags** — forbidden fabricated facts that appear in answers

## Running

```bash
python eval/evaluate_rag.py --validate             # dataset integrity only

python eval/evaluate_rag.py --mode offline         # no keys needed: chunking +
                                                   # BM25 retrieval sanity check

python eval/evaluate_rag.py --mode full            # real pipeline in-process
                                                   # (backend venv + GOOGLE_API_KEY)

python eval/evaluate_rag.py --mode api \
  --api https://your-backend.onrender.com          # against a live deployment
```

Results land in `eval/results/metrics_<mode>.json` and a markdown table is
printed for pasting into the README.

## Latest results — `--mode api` against the deployed pipeline (v2.0.0)

| Metric | Result |
|---|---|
| Answer pass rate | 84% |
| Keyword coverage | 83% |
| Citation accuracy | 85% (all expected pages: 81%) |
| Refusal accuracy on unanswerable | 100% (6/6) |
| Adversarial false-premise pass | 100% (3/3) |
| Hallucination flags | 0 |
| Latency mean / p50 / p95 | 2.77s / 2.58s / 5.33s |

Per-category pass rate:

| adversarial | citation | definition | factual | keyword | list | multi_hop | numeric | out_of_scope | paraphrase |
|---|---|---|---|---|---|---|---|---|---|
| 100% | 100% | 100% | 75% | 67% | 100% | 67% | 100% | 100% | 33% |

**What the failures say.** The five misses are informative, not random:

- 4 × **over-refusal** — the relevance gate rejected the correct passage for
  vague or paraphrased questions ("How accurate is the detector?"), returning
  its grounded refusal. The gate trades recall for precision: that same
  conservatism is why unanswerable questions are refused 100% of the time.
- 1 × **multi-hop** — the model computed the F1 difference correctly
  (93.0 − 81.5 = 11.5) from page 4 but only 3 passages survive re-ranking, so
  the page-5 passage describing Stage 2 never made it into context.

Tuning `RELEVANCE_THRESHOLD` (0.25) or `TOP_N_RERANK` (3) targets exactly
these two failure modes — which is the point of having the eval.

## Adding your own document

1. Write `my_doc.pdf` and a `my_doc_golden.json` in the same schema
   (see `dataset/golden_dataset.json` for the item format).
2. `python eval/evaluate_rag.py --dataset dataset/my_doc_golden.json --mode full`

Items need `gold_passages` as verbatim substrings of the document — the
harness validates this before running.
