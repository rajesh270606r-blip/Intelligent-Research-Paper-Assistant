"""RAGAS faithfulness and context precision, judged by Gemini.

    python eval_ragas.py retrieval_questions.json
This makes several Gemini calls per question, so keep the question list small on the free tier.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from api_client import Client  # noqa: E402


async def evaluate(rows: list[dict]) -> None:
    from ragas.llms import llm_factory
    from ragas.metrics.collections import ContextPrecisionWithoutReference, Faithfulness

    from app.config import get_settings
    from app.services.gemini_service import GeminiService

    settings = get_settings()
    judge = llm_factory(settings.gemini_model, provider="google", client=GeminiService(settings).client())
    metrics = [Faithfulness(llm=judge), ContextPrecisionWithoutReference(llm=judge)]
    totals = {m.name: 0.0 for m in metrics}
    for row in rows:
        values = []
        for metric in metrics:
            result = await metric.ascore(**row)
            totals[metric.name] += result.value
            values.append(f"{metric.name}={result.value:.2f}")
        print(f"{'  '.join(values)}  {row['user_input']}")
    print("Mean:", "  ".join(f"{n}={v / len(rows):.3f}" for n, v in totals.items()))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    questions = json.loads(args.dataset.read_text(encoding="utf-8"))
    client = Client()
    rows, unanswered = [], 0
    for item in questions:
        answer = client.call("/chat", {"question": item["question"]})
        if not answer["sufficient_evidence"]:
            unanswered += 1
            continue
        rows.append(
            {
                "user_input": item["question"],
                "response": " ".join(s["text"] for s in answer["statements"]),
                "retrieved_contexts": [r["text"] for r in answer["retrieved"]],
            }
        )
    print(f"Answered: {len(rows)}   'insufficient evidence': {unanswered}")
    if rows:
        os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")
        asyncio.run(evaluate(rows))


if __name__ == "__main__":
    main()
