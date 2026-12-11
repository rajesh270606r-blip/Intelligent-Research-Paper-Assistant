"""ROUGE (and optionally BERTScore) against summaries YOU wrote.

    python eval_summaries.py summary_pairs.json [--bertscore]
File format: [{"id": "paper1", "reference": "human text", "candidate": "app text"}]
"""
import argparse
import json
from pathlib import Path

from rouge_score import rouge_scorer


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pairs", type=Path)
    parser.add_argument("--bertscore", action="store_true")
    args = parser.parse_args()
    pairs = json.loads(args.pairs.read_text(encoding="utf-8"))
    if not pairs or any(not p.get("reference") or not p.get("candidate") for p in pairs):
        raise SystemExit("Every entry needs a non-empty 'reference' and 'candidate'.")

    scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    totals: dict[str, float] = {}
    for pair in pairs:
        scores = scorer.score(pair["reference"], pair["candidate"])
        line = "  ".join(f"{name}={value.fmeasure:.3f}" for name, value in scores.items())
        print(f"{pair['id']}: {line}")
        for name, value in scores.items():
            totals[name] = totals.get(name, 0) + value.fmeasure
    print("Mean:", "  ".join(f"{n}={v / len(pairs):.3f}" for n, v in totals.items()))

    if args.bertscore:
        from bert_score import score  # downloads a large model the first time

        _, _, f1 = score([p["candidate"] for p in pairs], [p["reference"] for p in pairs], lang="en")
        print(f"BERTScore F1 mean: {f1.mean().item():.3f}")


if __name__ == "__main__":
    main()
