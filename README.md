# GraphAsk

Cited answers about graph neural networks (GNN) research, built as a retrieval-augmenented question-answering system over arXiv papers, with an evaluation harness that measures every change.

**Status:** in development (Phase 1: ingestion). No live demo yet.

## Problem

ML students and researchers who read GNN papers need to compare methods, find limitations, and locate the source paper quickly. GraphAsk answers questions with citations to the paper andpage, and says so when the corpus does not contain an answer.

## Planned approach

```
fetch -> extract -> clean/filter -> chunk -> embed ->store ->retrieve (hybrid + rerank) -> generate -> cite
```

- Corpus: 300 to 600 arXiv papers on GNNs, fetched with a script (PDFs are not redistributed).
- Retrieval: Postgres with pgvector, then BM25 hybrid search and a reranker, compared in an ablation table.
- Evaluation: a hand-verified benchmark with single-paper, multi-paper, list, and unanswerable questions, run in CI.

See [docs/design.md](docs/design.md) for the full design, including PDF extraction findings and bechmark rules.

## Development

```bash
uv sync ---all-extras --dev
uv run pytest
uv run ruff check .
```

On Windows, if 'uv' is not on your PATH, prefix commands with 'py -m'.