import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[2] / "research" / "evaluation"))
metrics = pytest.importorskip("metrics")


def test_retrieval_metrics():
    retrieved, relevant = ["a", "x", "b", "a"], {"a", "b"}
    assert metrics.precision_at_k(retrieved, relevant, 2) == 0.5
    assert metrics.recall_at_k(retrieved, relevant, 3) == 1.0
    assert metrics.ndcg_at_k(["a", "b"], relevant, 5) == pytest.approx(1.0)
    assert 0 < metrics.ndcg_at_k(retrieved, relevant, 3) < 1
