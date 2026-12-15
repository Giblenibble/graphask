from math import log2

import pytest

from graphask.eval.metrics import mrr, ndcg_at_k, recall_at_k, reciprocal_rank


def test_list_recall_uses_required_papers_only():
    ranked = ["optional", "a", "a", "b"]
    required = {"a", "b"}
    assert recall_at_k(ranked, required, 3) == 0.5
    assert recall_at_k(ranked, required, 4) == 1


def test_duplicate_does_not_earn_gain_or_promote_later_results():
    score = ndcg_at_k(["a", "a", "b"], {"a", "b"}, 3)
    assert score == pytest.approx((1 + 0.5) / (1 + 1 / log2(3)))


def test_ideal_gain_respects_cutoff():
    assert ndcg_at_k(["b"], {"a", "b"}, 1) == 1
    assert ndcg_at_k(["x", "b"], {"b"}, 1) == 0


def test_mrr_includes_misses():
    assert reciprocal_rank(["x", "a", "b"], {"a", "b"}) == 0.5
    assert mrr([(["x", "a"], {"a"}), ([], {"b"})]) == 0.25


@pytest.mark.parametrize("metric", [recall_at_k, ndcg_at_k])
def test_empty_ranking_and_invalid_inputs(metric):
    assert metric([], {"a"}, 5) == 0
    with pytest.raises(ValueError):
        metric(["a"], {"a"}, 0)
    with pytest.raises(ValueError):
        metric(["a"], set(), 1)


def test_mrr_rejects_undefined_inputs():
    with pytest.raises(ValueError):
        mrr([])
    with pytest.raises(ValueError):
        mrr([(["a"], set())])
