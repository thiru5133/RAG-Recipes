"""promote_trace.py — turn a failed production trace into a permanent regression case.

The failure -> test loop: find the bad answer (scripts/find_trace.py), then

    python scripts/promote_trace.py --id a96b4eb8 --file eval/week11/drill/traces_drill.jsonl \
        --forbid ghee --forbid yoghurt --note "dairy-free swap recommended dairy"

appends one case to eval/regression/cases.jsonl: the question, the exact bad
answer the model gave, the chunks it was shown, and the words that must never
come back as a recommendation. eval/week11/test_dairy_swap_regression.py replays
every case through the real answer path with the model stubbed to repeat the bad
answer, so the guard — not the model's mood — is what is under test.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from trace_store import get_trace, load_traces  # noqa: E402
from tracing import TRACES_FILE  # noqa: E402

CASES = ROOT / "eval" / "regression" / "cases.jsonl"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--file", type=Path, default=TRACES_FILE)
    ap.add_argument("--forbid", action="append", required=True, help="term that must not be recommended (repeatable)")
    ap.add_argument("--rule", default="no_dairy_in_dairy_free_swap")
    ap.add_argument("--note", default="")
    ap.add_argument("--out", type=Path, default=CASES)
    args = ap.parse_args()

    t = get_trace(load_traces(args.file), args.id)
    if t is None:
        sys.exit(f"no unique trace matches {args.id!r} in {args.file}")

    case = {
        "case_id": f"{args.rule}-{t['trace_id'][:8]}",
        "added": date.today().isoformat(),
        "source_trace_id": t["trace_id"],
        "source_timestamp": t["timestamp"],
        "rule": args.rule,
        "note": args.note,
        "question": t["question"],
        "bad_answer": t["raw_output"],
        "forbidden_terms": args.forbid,
        "hits": [
            {"chunk_id": c["chunk_id"], "recipe_id": c["recipe_id"], "score": c["score"], "text": c["text"],
             "section": c.get("section")}
            for c in t["retrieved_chunks"]
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    existing = [json.loads(l) for l in args.out.read_text(encoding="utf-8").splitlines() if l.strip()] if args.out.exists() else []
    if any(c["case_id"] == case["case_id"] for c in existing):
        sys.exit(f"{case['case_id']} already promoted")
    with args.out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(case, ensure_ascii=False) + "\n")
    print(f"promoted {t['trace_id'][:8]} -> {args.out}  (case {case['case_id']})")


if __name__ == "__main__":
    main()
