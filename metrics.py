"""Retrieval metrics. `retrieved` is a ranked list; `relevant` is the set of correct items."""
import math


def _unique(items: list) -> list:
    return list(dict.fromkeys(items))


def precision_at_k(retrieved: list, relevant: set, k: int) -> float:
    """Of the k results shown, what fraction are correct?"""
    if k <= 0:
        raise ValueError("k must be positive")
    return sum(item in relevant for item in _unique(retrieved)[:k]) / k


def recall_at_k(retrieved: list, relevant: set, k: int) -> float:
    """Of all correct items, what fraction appear in the top k?"""
    if not relevant:
        raise ValueError("relevant must not be empty")
    return sum(item in relevant for item in _unique(retrieved)[:k]) / len(relevant)


def ndcg_at_k(retrieved: list, relevant: set, k: int) -> float:
    """Like precision, but correct results near the top are worth more (1.0 is perfect)."""
    if not relevant:
        raise ValueError("relevant must not be empty")
    gain = sum(
        1 / math.log2(rank + 2) for rank, item in enumerate(_unique(retrieved)[:k]) if item in relevant
    )
    ideal = sum(1 / math.log2(rank + 2) for rank in range(min(len(relevant), k)))
    return gain / ideal if ideal else 0.0
