"""week11_demo.py — the reviewer walkthrough, one command, four parts.

    python scripts/week11_demo.py              # all four parts, live model calls in part 1
    python scripts/week11_demo.py --offline    # no API calls (part 1 reads saved traces)
    python scripts/week11_demo.py --part 2     # just one part
    python scripts/week11_demo.py --pause      # wait for Enter between steps

  1  Observability   every request leaves a trace with time and cost per step
  2  Support drill   a vague complaint -> the one bad answer among ~1500 traces
  3  Cost            measured cost per request, before and after model routing
  4  Failure -> test the bad answer becomes a regression test: red without the fix, green with it
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
DRILL = ROOT / "eval" / "week11" / "drill" / "traces_drill.jsonl"
COST = ROOT / "eval" / "week11" / "cost"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
PAUSE = False


def banner(text):
    print("\n" + "=" * 100 + f"\n  {text}\n" + "=" * 100)


def say(text):
    print(f"\n> {text}")


def run(*args, env=None):
    if args and args[0] == "-c":
        shown = "python -c <inline snippet>"
    else:
        shown = " ".join(["python"] + [str(a).replace(str(ROOT) + os.sep, "") for a in args])
    print(f"\n$ {shown}")
    if PAUSE:
        input("  [Enter to run] ")
    started = time.perf_counter()
    subprocess.run([PY, *map(str, args)], cwd=ROOT, env={**ENV, **(env or {})})
    return time.perf_counter() - started


def part1(offline):
    banner("PART 1 · OBSERVABILITY — every request is a trace; every trace has spans")
    traces = ROOT / "traces" / "demo_traces.jsonl"
    if not offline:
        say("Two live questions through the real pipeline. Watch the router pick a model, and the span table for each.")
        for q in ["How much heavy cream does the paneer butter masala need?",
                  "What can I swap for the paneer to make the butter masala vegan?"]:
            print(f"\nQ: {q}")
            code = (
                "import sys; sys.path.insert(0,'src'); sys.path.insert(0,'.');"
                "from pathlib import Path; from tracing import answer_and_trace;"
                f"r,t=answer_and_trace({q!r}, strategy='structured', mode='semantic', k=5, rerank=True,"
                f" question_meta={{'source':'demo'}}, path=Path({str(traces)!r}));"
                "print('A:', r['answer'] or r['error']); print('trace_id:', t['trace_id'])"
            )
            out = subprocess.run([PY, "-c", code], cwd=ROOT, env=ENV, capture_output=True, text=True, encoding="utf-8")
            print(out.stdout.strip() or out.stderr.strip()[-400:])
            tid = out.stdout.strip().splitlines()[-1].split()[-1] if out.stdout.strip() else None
            if tid:
                run("scripts/find_trace.py", "--file", traces, "--id", tid[:8])
    else:
        say("Offline: opening a saved v3 trace from the cost experiment.")
        saved = COST / "routed_traces.jsonl"
        if saved.exists():
            run("scripts/find_trace.py", "--file", saved, "--model", "gpt-oss-20b", "--limit", 3)
            tid = subprocess.run([PY, "-c", f"import json;print(next(t['trace_id'][:8] for t in map(json.loads,open({str(saved)!r},encoding='utf-8')) if not t['error'] and 'oss-20b' in t['model']))"],
                                 capture_output=True, text=True).stdout.strip()
            run("scripts/find_trace.py", "--file", saved, "--id", tid)
    say("Same data over HTTP:  GET /traces?q=dairy  and  GET /traces/{trace_id}   (uvicorn api:app)")


def part2():
    banner("PART 2 · SUPPORT DRILL — find one bad answer from a vague complaint")
    if not DRILL.exists():
        run("scripts/week11_plant_drill.py")
    say('Complaint received (no trace id):  "Yesterday afternoon I asked it for a dairy-free swap for the creamy curry,\n'
        '   and it told me to use something with dairy in it."   Today is 2026-10-12.')
    say("Step 1 — yesterday's traffic is ~200 requests. Filter on the words in the complaint:")
    t1 = run("scripts/find_trace.py", "--file", DRILL, "--q", "dairy-free", "--since", "2026-10-11", "--until", "2026-10-12")
    say("Four hits, all look fine or refused. The customer didn't say 'dairy-free' in the question. Widen the term:")
    t2 = run("scripts/find_trace.py", "--file", DRILL, "--q", "dairy", "--since", "2026-10-11T12:00", "--until", "2026-10-12")
    say("A fifth question appeared. Rather than eyeball answers, audit the whole log for dairy recommended to a dairy-free request:")
    t3 = run("scripts/find_trace.py", "--file", DRILL, "--audit-dairy")
    say("One trace across ~1500. Open it: question, chunks it was shown, answer, and the span table.")
    planted = (ROOT / "eval" / "week11" / "drill" / ".planted_id").read_text().strip()[:8] if (ROOT / "eval/week11/drill/.planted_id").exists() else ""
    t4 = run("scripts/find_trace.py", "--file", DRILL, "--id", planted or "a96b4eb8")
    print(f"\nTime on the clock for the commands above: {t1 + t2 + t3 + t4:.1f}s")
    say("Root cause, read from the trace:\n"
        "  - the retrieved chunk R001-B05 (Notes) says coconut cream is the dairy-free swap, so RETRIEVAL was right\n"
        "  - 'where' is null: no dietary filter was applied, and nothing checked the answer against the request\n"
        "  - the answer cites R001-B05 but contradicts it: the model ignored the constraint -> a GENERATION failure\n"
        "  - fix = a deterministic dairy-free guard on the finished answer (part 4)")


def part3():
    banner("PART 3 · COST — cost per request measured, then cut with model routing")
    report = COST / "cost_report.md"
    if not report.exists():
        say("No cost report yet. Generate it with:\n  python scripts/week11_cost_experiment.py --arm baseline\n"
            "  python scripts/week11_cost_experiment.py --arm routed\n  python scripts/week11_cost_experiment.py --report")
        return
    print(report.read_text(encoding="utf-8"))
    say("Why this change: the per-step table shows `generate` is >95% of cost. The 20b model costs half per token, and most\n"
        "   requests are single-fact lookups. Risky questions (allergy, diet, swaps, scaling) stay on 120b (src/router.py).")
    say("Routing decisions are on every trace:  python scripts/find_trace.py --file eval/week11/cost/routed_traces.jsonl --model gpt-oss-20b")


def part4():
    banner("PART 4 · FAILURE -> TEST — the bad answer becomes a permanent guard")
    say("Step 1 — promote the failed trace to a regression case (already done for the drill; the command was):")
    print("  python scripts/promote_trace.py --id a96b4eb8 --file eval/week11/drill/traces_drill.jsonl --forbid ghee --forbid yoghurt")
    say("The stored case: the exact question, the exact bad answer, the chunks the model saw.")
    run("-c", "import json;c=json.loads(open('eval/regression/cases.jsonl',encoding='utf-8').readline());"
              "print('case_id  ',c['case_id']);print('question',c['question']);print('bad     ',c['bad_answer']);print('forbid  ',c['forbidden_terms'])")
    say("Step 2 — RED: run the regression test with the guard switched off (= the code as it was when the customer complained).")
    run("-m", "unittest", "discover", "-s", "eval/week11", "-t", ".", env={"DIETARY_GUARD": "off"})
    say("Step 3 — GREEN: same test, guard on (src/dietary_guard.py wired into src/guardrails.py).")
    run("-m", "unittest", "discover", "-s", "eval/week11", "-t", ".", "-v")
    say("Step 4 — the guard also protects the live path: the same bad answer through answer_question() is now withheld and flagged.")
    run("-c", "import sys;sys.path.insert(0,'src');sys.path.insert(0,'.')\n"
              "import json;from unittest import mock;import guardrails\n"
              "c=json.loads(open('eval/regression/cases.jsonl',encoding='utf-8').readline())\n"
              "hits=[{'rank':i,'chunk_id':h['chunk_id'],'score':h['score'],'metadata':{'recipe_id':h['recipe_id']},'text':h['text']} for i,h in enumerate(c['hits'],1)]\n"
              "fake={'answer':c['bad_answer'],'error':None,'usage':{'prompt_tokens':1000,'completion_tokens':100},'latency_ms':1,'model':'stub'}\n"
              "with mock.patch.object(guardrails,'generate',return_value=fake): r=guardrails.answer_question(c['question'],hits)\n"
              "print('served  :',r['answer']);print('refused_by:',r['refused_by']);print('withheld:',r['withheld_answer']);print('guard   :',r['dietary_guard']['terms'])")


def main():
    global PAUSE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--part", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--offline", action="store_true", help="no model calls")
    ap.add_argument("--pause", action="store_true", help="wait for Enter before each command")
    args = ap.parse_args()
    PAUSE = args.pause
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    parts = {1: lambda: part1(args.offline), 2: part2, 3: part3, 4: part4}
    for n in ([args.part] if args.part else [1, 2, 3, 4]):
        parts[n]()
    print("\nDone.")


if __name__ == "__main__":
    main()
