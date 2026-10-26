"""The single entry point for the Recipe RAG app.

    python main.py doctor                   is this machine and index ready?
    python main.py setup                    build the index from data/recipes (drops and rebuilds)
    python main.py ask "how much cream does the paneer curry need?"
    python main.py ask --agent "Scale the paneer butter masala to 8 servings. No swaps."
    python main.py serve                    HTTP API + docs at http://127.0.0.1:8000/docs
    python main.py ui                       Streamlit UI at http://localhost:8501
    python main.py test                     unit tests only (no network, no key)
    python main.py eval                     offline layers + the live 53-question run  -> eval/capstone/<tag>/
    python main.py eval --offline           tests + index + retrieval only (no key, no cost)
    python main.py eval --compare before after
    python main.py eval --rescore before     re-score a saved run from its traces (no API calls)
    python main.py demo                     the four-part demo
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")


def _utf8() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def cmd_doctor(_args) -> int:
    import doctor

    checks = doctor.check_all()
    for c in checks:
        print(f"[{'ok' if c['ok'] else 'FAIL'}] {c['name']}: {c['detail']}")
        if not c["ok"] and c["fix"]:
            print(f"       fix: {c['fix']}")
    bad = [c for c in checks if not c["ok"]]
    print("\nready" if not bad else f"\n{len(bad)} problem(s) above")
    return 1 if bad else 0


def cmd_setup(_args) -> int:
    code = subprocess.run([sys.executable, str(ROOT / "scripts" / "ingest.py")], cwd=ROOT).returncode
    if code:
        return code
    print()
    return cmd_doctor(_args)


def cmd_ask(args) -> int:
    question = " ".join(args.question)
    if not os.environ.get("GROQ_API_KEY"):
        print("GROQ_API_KEY is not set. Copy .env.example to .env and add a free Groq key.", file=sys.stderr)
        return 2
    if args.agent:
        from agent.loop import run_agent
        from config import WEEK8_MODEL

        out = run_agent(question, model=WEEK8_MODEL)
        out.pop("messages", None)
        print(json.dumps({k: out[k] for k in ("result", "stopped_by", "laps", "tokens", "cost_usd", "latency_ms")}, indent=2, ensure_ascii=False, default=str))
        return 0

    import doctor
    from trace_store import span_table
    from tracing import answer_and_trace

    bad = [c for c in doctor.check_all() if not c["ok"] and c["name"].startswith("index")]
    if bad:
        print("warning: " + bad[0]["detail"] + "\n         " + bad[0]["fix"] + "\n", file=sys.stderr)
    try:
        result, trace = answer_and_trace(question, strategy="structured", mode="semantic", k=5, rerank=True,
                                         question_meta={"source": "main.py ask"})
    except Exception as exc:
        print(f"retrieval failed ({type(exc).__name__}: {exc}). Build the index first: python main.py setup", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({k: trace[k] for k in ("trace_id", "question", "raw_output", "refused", "refused_by", "model", "total_ms", "total_cost_usd")}, indent=2, ensure_ascii=False))
        return 0
    print(result["answer"] if result["answer"] else f"ERROR: {result['error']}")
    if trace["refused"]:
        print(f"\n(refused by {trace['refused_by']})")
    print(f"\ntrace {trace['trace_id'][:8]}  model {trace['model']}  route {trace['route']['reason']}  "
          f"{trace['total_ms']:.0f} ms  ${trace['total_cost_usd']:.6f}")
    for r in span_table(trace):
        print(f"  {r['step']:<18}{r['duration_ms']:>8.1f} ms   ${r['cost_usd']:.6f}   {r['status']}")
    return 0 if not result["error"] else 1


def cmd_serve(args) -> int:
    import uvicorn

    uvicorn.run("api:app", host=args.host, port=args.port)
    return 0


def cmd_ui(_args) -> int:
    return subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"], cwd=ROOT).returncode


def cmd_test(_args) -> int:
    import capstone_eval

    r = capstone_eval.run_unit_tests()
    print(f"{r['ran']} tests, {'all passed' if r['ok'] else 'FAILED: ' + '; '.join(r['detail'])}")
    return 0 if r["ok"] else 1


def cmd_eval(args) -> int:
    import capstone_eval as ce
    import doctor

    if args.compare:
        print(ce.compare(*args.compare))
        return 0
    if args.rescore:
        print(f"re-scored {ce.rescore(args.rescore).relative_to(ROOT)} from its saved traces (no API calls)")
        return 0
    steps = {"tests": ce.run_unit_tests(), "index": doctor.index_report(), "retrieval": ce.run_retrieval()}
    print(f"tests: {steps['tests']['ran']} ran, {'ok' if steps['tests']['ok'] else 'FAILED'}")
    print(f"index: " + ("clean" if not any(c.get("foreign") or c.get("missing") for c in steps["index"]["collections"].values()) else "DOES NOT MATCH data/recipes (see report)"))
    print(f"retrieval: Hit@5 {steps['retrieval']['hit5']}/{steps['retrieval']['total']}")
    if not args.offline:
        if not os.environ.get("GROQ_API_KEY"):
            print("GROQ_API_KEY is not set; skipping the live layer. Use --offline to silence this.", file=sys.stderr)
        else:
            tpath = ce.run_live(args.tag, rpm=args.rpm, limit=args.limit, all_phrasings=args.all_phrasings, routing=not args.no_routing)
            traces = ce._load(tpath)
            steps["live"] = ce.score_traces(traces, doctor.corpus_ids())
    out = ce.write_run(args.tag, steps)
    print(f"\nreport: {(out / 'report.md').relative_to(ROOT)}")
    print((out / "report.md").read_text(encoding="utf-8"))
    return 0 if steps["tests"]["ok"] else 1


def cmd_demo(args) -> int:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "capstone_demo.py"), *args.rest], cwd=ROOT).returncode


def main(argv=None) -> int:
    _utf8()
    p = argparse.ArgumentParser(prog="main.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="check key, recipe cards and index").set_defaults(fn=cmd_doctor)
    sub.add_parser("setup", help="rebuild the index from data/recipes").set_defaults(fn=cmd_setup)
    a = sub.add_parser("ask", help="ask one question")
    a.add_argument("question", nargs="+")
    a.add_argument("--agent", action="store_true", help="use the tool-using agent (weeks 7-8) instead of RAG")
    a.add_argument("--json", action="store_true")
    a.set_defaults(fn=cmd_ask)
    s = sub.add_parser("serve", help="HTTP API")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.set_defaults(fn=cmd_serve)
    sub.add_parser("ui", help="Streamlit UI").set_defaults(fn=cmd_ui)
    sub.add_parser("test", help="unit tests").set_defaults(fn=cmd_test)
    e = sub.add_parser("eval", help="full eval suite")
    e.add_argument("--tag", default="latest")
    e.add_argument("--offline", action="store_true", help="skip the live layer")
    e.add_argument("--limit", type=int, default=None, help="max live requests (for a quick smoke run)")
    e.add_argument("--rpm", type=float, default=5)
    e.add_argument("--all-phrasings", action="store_true", help="every phrasing (106 requests) instead of the first of each (53)")
    e.add_argument("--no-routing", action="store_true")
    e.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    e.add_argument("--rescore", metavar="TAG", help="re-score a saved run from its traces (no API calls)")
    e.set_defaults(fn=cmd_eval)
    d = sub.add_parser("demo", help="four-part demo")
    d.set_defaults(fn=cmd_demo)
    args, extra = p.parse_known_args(argv)  # demo forwards --part/--offline/--pause to scripts/capstone_demo.py
    if extra and args.cmd != "demo":
        p.error("unrecognized arguments: " + " ".join(extra))
    args.rest = extra
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
