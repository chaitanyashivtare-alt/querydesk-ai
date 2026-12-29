"""Check how well the FAQ matcher picks the right FAQ.

Run from the repo folder (needs NLTK stopwords, see the FAQ setup steps):
    python -m app.evaluate_faq --questions evaluation\\faq_questions.json --faq faqs\\science.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter

from querydesk.faq.match import DEFAULT_THRESHOLD, FaqIndex, NltkPreprocessor, load_faqs


def classify(expected: str | None, matched: str | None) -> str:
    """Compare the expected FAQ question with the matched one."""
    if expected is None:
        return "correct rejection" if matched is None else "false match"
    if matched is None:
        return "missed"
    return "correct" if matched == expected else "wrong match"


def run(questions_path: str, faq_path: str, threshold: float) -> int:
    cases = json.loads(open(questions_path, encoding="utf-8").read())
    index = FaqIndex(load_faqs(faq_path), preprocess=NltkPreprocessor(), threshold=threshold)
    counts: Counter[str] = Counter()
    for case in cases:
        match = index.best(case["question"])
        matched = match.faq.question if match else None
        outcome = classify(case["expected"], matched)
        counts[outcome] += 1
        if outcome != "correct" and outcome != "correct rejection":
            print(f"{outcome.upper():<16} {case['question']}")
            print(f"    expected: {case['expected']}")
            print(f"    got:      {matched} (score {match.score if match else '-'})")
    total = len(cases)
    print()
    print(f"threshold {threshold}: {total} questions")
    for outcome in ("correct", "correct rejection", "wrong match", "false match", "missed"):
        print(f"  {outcome:<18} {counts[outcome]}")
    answered = counts["correct"] + counts["wrong match"] + counts["false match"]
    if answered:
        print(f"  precision (answers that were right): {counts['correct'] / answered:.0%}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the FAQ matcher.")
    parser.add_argument("--questions", default="evaluation/faq_questions.json")
    parser.add_argument("--faq", default="faqs/science.json")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args()
    return run(args.questions, args.faq, args.threshold)


if __name__ == "__main__":
    raise SystemExit(main())
