"""Build eval/breakit_answers.json: correct answers paired with the wrong passages.

    python -m scripts.build_breakit_answers
    python -m scripts.score_ragas breakit --answers eval/breakit_answers.json
    python -m scripts.compare_ragas run1 breakit

If faithfulness and context precision don't drop for these, the eval isn't
measuring whether answers come from the retrieved passages.
"""
import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"

# question -> question whose passages it gets instead (unrelated topics)
SWAPS = {
    "how do I let a frontend running on a different domain call my API from the browser":
        "how do I group several related cookies into one reusable model",
    "how do I make a parameter optional":
        "how do I keep my API working correctly when it's served behind a reverse proxy under a path prefix",
    "how do I run setup code once when my app starts and cleanup when it stops":
        "how do I swap in a fake version of a dependency only during my tests",
}
DECLINED = "how do I run code after sending the response to the client"


def main() -> None:
    answers = {a["question"]: a for a in json.loads((EVAL_DIR / "answers.json").read_text())}
    cases = []
    for question, other in SWAPS.items():
        original = answers[question]
        if not original["found"]:
            raise SystemExit(f"{question!r} was declined in answers.json; pick an answered question")
        cases.append({**original, "passages": answers[other]["passages"], "swapped_from": other})
    cases.append(answers[DECLINED])  # must be skipped, not scored 0

    out = EVAL_DIR / "breakit_answers.json"
    out.write_text(json.dumps(cases, indent=2))
    print(f"wrote {len(cases)} cases to {out}")


if __name__ == "__main__":
    main()
