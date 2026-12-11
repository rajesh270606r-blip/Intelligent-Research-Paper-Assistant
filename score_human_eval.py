"""Average the human ratings.   python score_human_eval.py my_ratings.csv"""
import csv
import sys
from statistics import mean

COLUMNS = ["correctness_1to5", "faithfulness_1to5", "usefulness_1to5"]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    with open(sys.argv[1], newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise SystemExit("The file has no ratings yet.")
    for column in COLUMNS:
        values = [int(r[column]) for r in rows if r[column].strip()]
        if any(not 1 <= v <= 5 for v in values):
            raise SystemExit(f"{column} must be between 1 and 5.")
        print(f"{column}: {mean(values):.2f} (n={len(values)})" if values else f"{column}: no data")
    marks = [r["citation_correct_yes_no"].strip().lower() for r in rows if r["citation_correct_yes_no"].strip()]
    if marks:
        print(f"citation accuracy: {marks.count('yes') / len(marks):.1%} (n={len(marks)})")


if __name__ == "__main__":
    main()
