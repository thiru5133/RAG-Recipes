"""capstone_demo.py — the four-part demo.

    python main.py demo                 all four parts (part 1 makes one live model call)
    python main.py demo --offline       no API calls: part 1 opens a saved trace instead
    python main.py demo --part 3        one part;  add --pause to step through

  1  A real run        one question through the whole pipeline, with time and cost per step
  2  A real failure    what the capstone eval caught, the trace, and how it is handled now
  3  A number that improved   before vs after, from two saved eval runs
  4  What's next       the weak spots that are still open, straight from the latest run
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

PY = sys.executable
RUNS = ROOT / "eval" / "capstone"
PAUSE = False
Q = "How much heavy cream does the paneer butter masala need?"


def banner(text):
    print("\n" + "=" * 96 + f"\n  {text}\n" + "=" * 96)


def say(text):
    print(f"\n> {text}")


def run(*args):
    print("\n$ python " + " ".join(str(a) for a in args))
    if PAUSE:
        input("  [Enter to run] ")
    subprocess.run([PY, *map(str, args)], cwd=ROOT)


def load(tag):
    p = RUNS / tag / "results.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def trace_of(tag, qid):
    p = RUNS / tag / "traces.jsonl"
    if not p.exists():
        return None
    for line in p.read_text(encoding="utf-8").splitlines():
        t = json.loads(line)
        if (t.get("question_meta") or {}).get("qid") == qid:
            return t
    return None


def part1(offline):
    banner("PART 1 · A REAL RUN — question in, grounded cited answer out, every step timed and costed")
    if offline:
        say("Offline: opening a saved trace from the latest eval run.")
        t = trace_of("after", "R001-cream")
        if t:
            run("scripts/find_trace.py", "--file", RUNS / "after" / "traces.jsonl", "--id", t["trace_id"][:8])
        return
    say(f"Live: {Q!r}. Watch the router pick a model and the span table show where the time and money went.")
    run("main.py", "ask", Q)
    say("The same pipeline is the HTTP API: python main.py serve, then POST /rag/ask; every call returns a trace_id.")


def part2():
    banner("PART 2 · A REAL FAILURE — found by the full eval, not hand-picked")
    b, a = load("before"), load("after")
    if not b:
        say("No saved 'before' run. Run: python main.py eval --tag before")
        return
    rows = b["live"]["rows"]
    leaks = [r for r in rows if r["finish_reason"] == "length"]
    exposed = [r for r in rows if r["foreign_citation"]]
    say(f"The first full run (before any capstone fix): {len(leaks)} answers were cut off by the token limit, and {len(exposed)} had a document in")
    print("  their context that is not in data/recipes. The report lists them; here are the cut-off ones, as the user would have seen them:")
    for r in leaks:
        print(f"\n  {r['qid']}  (trace {r['trace_id']}, {r['model']}, finish_reason={r['finish_reason']})")
        print(f"  Q: {r['question']}\n  A: {(r['answer'] or '')[:300]}")
    say("Two root causes, both read off the traces:")
    print("  1. gpt-oss spends part of max_tokens on hidden reasoning. At 400 tokens it ran out, and the old code showed the reasoning")
    print("     (or half an answer) as the answer. The week 11 scorer even counted one of these 'correct' because the reasoning held the numbers.")
    print("  2. The live index held 254 chunks of 'global_recipes_volume_2', a document that is not in data/recipes (most likely a UI upload or --append run; the source file is gone).")
    print("     Most answers were still right, but AMB-kcal answered from it. `main.py doctor` now catches this; `main.py setup` repairs it.")
    say("Handling: one retry with a bigger budget (usage summed, so cost stays honest), reasoning never shown as an answer,")
    print("  and tests that replay these failures:")
    run("-m", "unittest", "tests.test_capstone")
    if a:
        for r in leaks:
            t = next((x for x in a["live"]["rows"] if x["qid"] == r["qid"]), None)
            if t:
                print(f"\n  AFTER  {t['qid']}: {(t['answer'] or t['error'] or '')[:300]}")


def part3():
    banner("PART 3 · A NUMBER THAT IMPROVED — two saved runs, same 53 questions")
    b, a = load("before"), load("after")
    if not (b and a):
        say("Need eval/capstone/before and eval/capstone/after. Run: python main.py eval --tag before / --tag after")
        return
    run("main.py", "eval", "--compare", "before", "after")
    say("Read it honestly. What improved: answers built on a recipe that is not on disk, answers cut off by the token limit, and")
    print("  citation validity. What did NOT improve: answer accuracy. Key fact is 41 -> 40 of 42: one terse answer lost its '2 tbsp' and")
    print("  one ambiguous question is now refused instead of guessed. On 42 questions that is within noise; I do not claim a gain.")
    print("  Latency p50 also dropped, but that is the eval pacing (token-per-minute cap), not the app; see docs/KNOWN_WEAK_SPOTS.md.")
    say("Earlier in the project (week 11): model routing cut mean cost per request by 45% with the same key-fact score;")
    print("  see eval/week11/cost/cost_report.md for the matched 42-question comparison and the strict-score trade-off.")


def part4():
    banner("PART 4 · WHAT'S NEXT — the open weak spots, from the latest run")
    a = load("after") or load("before")
    if not a or not a.get("live"):
        say("No live run saved.")
        return
    live = a["live"]
    bad = [r for r in live["rows"] if not r["error"] and (r["correct"] is False or r["citations_valid"] is False)]
    print(f"\n  Still failing in run '{a['tag']}': {len(bad)}")
    for r in bad:
        print(f"   - {r['qid']}: {r['question']}  ->  {(r['answer'] or '')[:120]!r}")
    print(f"\n  Strict score (every detail): {live['answerable']['correct_strict']}/{live['answerable']['n']} — terse answers drop details like '2 cm cubes'.")
    print("  Ambiguous questions (no dish named) are answered from guesses or listed, not clarified.")
    print("  Throughput: both Groq models are capped at 8,000 tokens/min here, about 6 requests/min. That is the first thing to break.")
    print("  Full list with evidence: docs/KNOWN_WEAK_SPOTS.md   ·   10x plan: eval/week11/ten_x_plan.md")


def main():
    global PAUSE
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--pause", action="store_true")
    args = ap.parse_args()
    PAUSE = args.pause
    for n, fn in ((1, lambda: part1(args.offline)), (2, part2), (3, part3), (4, part4)):
        if args.part in (None, n):
            fn()


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    main()
