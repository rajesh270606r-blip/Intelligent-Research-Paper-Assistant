"""Precision@K, Recall@K and nDCG@K for semantic search.

    python eval_retrieval.py retrieval_questions.json --k 5
Relevant items are (file name, page) pairs that YOU labelled by reading the papers.
"""
import argparse
import json
from pathlib import Path

from api_client import Client
from metrics import ndcg_at_k, precision_at_k, recall_at_k


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--k", type=int, default=5, choices=range(1, 31), metavar="1..30")
    args = parser.parse_args()
    questions = json.loads(args.dataset.read_text(encoding="utf-8"))

    client = Client()
    papers = client.call("/papers?page_size=100&status=ready")["items"]
    names = {p["id"]: p["filename"] for p in papers}

    totals = [0.0, 0.0, 0.0]
    for item in questions:
        relevant = {(r["file"], r["page"]) for r in item["relevant"]}
        missing = {file for file, _ in relevant} - set(names.values())
        if missing:
            raise SystemExit(f"Upload these papers first: {', '.join(sorted(missing))}")
        # Ask for the maximum, because several chunks can share one page.
        hits = client.call("/search", {"question": item["question"], "limit": 30})["results"]
        retrieved = [(names.get(h["paper_id"]), h["page"]) for h in hits]
        scores = [f(retrieved, relevant, args.k) for f in (precision_at_k, recall_at_k, ndcg_at_k)]
        totals = [t + s for t, s in zip(totals, scores)]
        print("P={:.2f} R={:.2f} nDCG={:.2f}  {}".format(*scores, item["question"]))

    count = len(questions) or 1
    print("\nMean over {} questions at k={}:".format(len(questions), args.k))
    print("Precision={:.3f}  Recall={:.3f}  nDCG={:.3f}".format(*(t / count for t in totals)))


if __name__ == "__main__":
    main()
