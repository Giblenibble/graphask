"""Binary retrieval metrics for answerable questions.

Use the same identifier granularity on both sides. For list questions, pass
ranked paper IDs and the required paper set. Repeated IDs occupy ranks but
only earn credit once. Evaluate unanswerable questions separately.
"""

from collections.abc import Iterable, Sequence, Set
from math import log2
from statistics import fmean


def _hits(ranked: Sequence[str], relevant: Set[str], k: int) -> list[int]:
    if k < 1:
        raise ValueError("k must be positive")
    if not relevant:
        raise ValueError("expected at least one relevant ID")
    seen: set[str] = set()
    ranks = []
    for rank, item in enumerate(ranked[:k], start=1):
        if item in relevant and item not in seen:
            ranks.append(rank)
            seen.add(item)
    return ranks


def recall_at_k(ranked: Sequence[str], relevant: Set[str], k: int) -> float:
    """Fraction of distinct relevant IDs found in the first k results."""
    return len(_hits(ranked, relevant, k)) / len(relevant)


def ndcg_at_k(ranked: Sequence[str], relevant: Set[str], k: int) -> float:
    """Binary discounted gain relative to an ideal ranking at the same cutoff."""
    hits = _hits(ranked, relevant, k)
    ideal = range(1, min(k, len(relevant)) + 1)
    return sum(1 / log2(r + 1) for r in hits) / sum(1 / log2(r + 1) for r in ideal)


def reciprocal_rank(ranked: Sequence[str], relevant: Set[str]) -> float:
    """Reciprocal of the first relevant rank, or zero for a miss."""
    if not relevant:
        raise ValueError("expected at least one relevant ID")
    return next((1 / r for r, item in enumerate(ranked, 1) if item in relevant), 0.0)


def mrr(queries: Iterable[tuple[Sequence[str], Set[str]]]) -> float:
    """Average reciprocal rank across a nonempty iterable of (ranking, gold) pairs."""
    return fmean(reciprocal_rank(ranked, relevant) for ranked, relevant in queries)
