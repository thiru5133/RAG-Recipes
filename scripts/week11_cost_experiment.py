"""week11_cost_experiment.py — measure cost per request, change ONE thing, measure again.

Both arms answer the same questions (the first phrasing of every question-bank
entry: 42 answerable, 7 unanswerable, 4 off-topic) through the real pipeline with
the same retrieval settings. The only difference is model routing:

    baseline   every request goes to openai/gpt-oss-120b
    routed     single-fact lookups go to openai/gpt-oss-20b; allergy / diet /
               substitution / scaling questions stay on 120b  (src/router.py)

Traces land in eval/week11/cost/{baseline,routed}_traces.jsonl (schema v3, per-span
cost). Quality is scored so a saving cannot hide a regression:
  answerable   "key fact": it answered (no refusal) AND the first number in the gold answer
               appears in it (400 g paneer -> "400"); with no number, at least half of the
               gold keywords do.  "strict": EVERY number in the gold answer appears in it
               (also demands "cut into 2 cm cubes"), so terser answers score lower.
  unanswerable / off-topic   passes only if it refused
Arms are compared on the requests that succeeded in BOTH (a provider 429 is not an answer).

    python scripts/week11_cost_experiment.py --arm baseline
    python scripts/week11_cost_experiment.py --arm routed
    python scripts/week11_cost_experiment.py --report          # writes the comparison
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from config import REFUSAL_THRESHOLD  # noqa: E402
from eval.question_bank import QUESTION_BANK  # noqa: E402
from tracing import answer_and_trace  # noqa: E402
from trace_store import load_traces  # noqa: E402

OUT_DIR = ROOT / "eval" / "week11" / "cost"
SETTINGS = {"strategy": "structured", "mode": "semantic", "k": 5, "rerank": True}
_STOP = set("a an the of in on and or to for with per each is are at by from it its be as".split())


def plan():
    return [
        {"question": e["phrasings"][0], "qid": e["qid"], "class": e["class"], "gold_answer": e.get("gold_answer")}
        for e in QUESTION_BANK
    ]


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").lower().replace("‑", "-").replace(",", ""))


def is_correct(trace, gold, klass, strict=False):
    if klass != "answerable":
        return bool(trace.get("refused"))
    if trace.get("refused") or trace.get("error"):
        return False
    ans = _norm(trace.get("raw_output"))
    g = _norm(gold)
    numbers = re.findall(r"\d+(?:\.\d+)?", g)
    if numbers:
        found = re.findall(r"\d+(?:\.\d+)?", ans)
        return all(n in found for n in numbers) if strict else numbers[0] in found
    words = [w for w in re.findall(r"[a-z]+", g) if w not in _STOP]
    return bool(words) and sum(w in ans for w in words) / len(words) >= 0.5


def run_arm(arm, rpm, limit):
    route = arm == "routed"
    out = OUT_DIR / f"{arm}_traces.jsonl"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Resume: keep clean traces, drop (and redo) any that failed, e.g. on a provider 429.
    kept = [t for t in load_traces(out) if not t.get("error")]
    if out.exists():
        out.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in kept), encoding="utf-8")
    done = {t["question"] for t in kept}
    todo = [p for p in plan() if p["question"] not in done][:limit]
    print(f"arm={arm} route={route} to run={len(todo)} (already {len(done)}) -> {out}")
    gap = 60.0 / rpm
    for i, p in enumerate(todo, 1):
        t0 = time.perf_counter()
        try:
            _, tr = answer_and_trace(
                p["question"],
                threshold=REFUSAL_THRESHOLD,
                route=route,
                path=out,
                question_meta={
                    "source": "week11_cost_experiment",
                    "arm": arm,
                    "qid": p["qid"],
                    "class": p["class"],
                    "gold_answer": p["gold_answer"],
                },
                **SETTINGS,
            )
            model = (tr.get("model") or "-").split("/")[-1]
            flag = "REFUSED" if tr["refused"] else "answered"
            err = ("  ERROR " + tr["error"][:60]) if tr.get("error") else ""
            print(f"  {i:3d}/{len(todo)} {p['qid']:<22} {model:<14} ${tr['total_cost_usd']:.6f} {tr['total_ms']:.0f}ms {flag}{err}")
            if tr.get("error") and ("429" in tr["error"] or "rate" in tr["error"].lower()):
                time.sleep(20)
        except Exception as exc:  # keep going; the trace file is append-only
            print(f"  {i:3d}/{len(todo)} EXCEPTION {type(exc).__name__}: {exc}")
        spent = time.perf_counter() - t0
        if spent < gap and i < len(todo):
            time.sleep(gap - spent)


def pct(values, p):
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, max(0, round(p / 100 * (len(values) - 1))))]


def _qid(t):
    return t["question_meta"]["qid"]


def matched_qids():
    ok = []
    for arm in ("baseline", "routed"):
        ok.append({_qid(t) for t in load_traces(OUT_DIR / f"{arm}_traces.jsonl") if not t.get("error")})
    return ok[0] & ok[1]


def summarise(arm):
    keep = matched_qids()
    traces = [t for t in load_traces(OUT_DIR / f"{arm}_traces.jsonl") if not t.get("error") and _qid(t) in keep]
    costs = [t["total_cost_usd"] for t in traces]
    ms = [t["total_ms"] for t in traces]
    by_span = {}
    by_model = {}
    for t in traces:
        for s in t["spans"]:
            d = by_span.setdefault(s["name"], {"ms": 0.0, "cost": 0.0})
            d["ms"] += s["duration_ms"]
            d["cost"] += s.get("cost_usd", 0.0)
        key = "none (gate refused)" if t.get("refused_by") == "score_threshold" else (t.get("model") or "none")
        m = by_model.setdefault(key, {"requests": 0, "cost": 0.0})
        m["requests"] += 1
        m["cost"] += t["total_cost_usd"]
    correct = [is_correct(t, t["question_meta"].get("gold_answer"), t["question_meta"]["class"]) for t in traces]
    strict = [is_correct(t, t["question_meta"].get("gold_answer"), t["question_meta"]["class"], strict=True) for t in traces]
    answered = [t for t in traces if not t["refused"]]
    cites = [bool((t.get("citation_check") or {}).get("valid")) for t in answered]
    n = len(traces)
    return {
        "arm": arm,
        "requests": n,
        "cost_per_request_usd": {
            "mean": round(statistics.mean(costs), 8),
            "p50": pct(costs, 50),
            "p95": pct(costs, 95),
            "total": round(sum(costs), 8),
        },
        "latency_ms": {"mean": round(statistics.mean(ms), 1), "p50": pct(ms, 50), "p95": pct(ms, 95)},
        "quality": {
            "correct_key_fact": f"{sum(correct)}/{n}",
            "correct_strict": f"{sum(strict)}/{n}",
            "correct_rate": round(sum(correct) / n, 3),
            "citations_valid_of_answered": f"{sum(cites)}/{len(cites)}",
        },
        "by_span": {k: {"avg_ms": round(v["ms"] / n, 1), "avg_cost_usd": round(v["cost"] / n, 8)} for k, v in by_span.items()},
        "by_model": {k: {"requests": v["requests"], "cost_usd": round(v["cost"], 8)} for k, v in by_model.items()},
        "wrong": [_qid(t) for t, ok in zip(traces, correct) if not ok],
        "wrong_strict_only": [_qid(t) for t, ok, st in zip(traces, correct, strict) if ok and not st],
    }


def report():
    base, after = summarise("baseline"), summarise("routed")
    b, a = base["cost_per_request_usd"]["mean"], after["cost_per_request_usd"]["mean"]
    saving = 100 * (b - a) / b if b else 0.0
    (OUT_DIR / "cost_report.json").write_text(
        json.dumps({"baseline": base, "routed": after, "saving_pct_mean_cost": round(saving, 1)}, indent=2),
        encoding="utf-8",
    )

    def row(label, f):
        return f"| {label} | {f(base)} | {f(after)} |"

    lines = [
        "# Week 11 — cost per request, before and after",
        "",
        f"Matched set: the same {base['requests']} questions in both arms (requests that failed on a provider 429 in either arm are excluded), "
        "same retrieval settings; only model routing differs.",
        "",
        "| metric | baseline (all 120b) | routed (cheap for lookups) |",
        "|---|---|---|",
        row("cost / request, mean (USD)", lambda s: f"{s['cost_per_request_usd']['mean']:.6f}"),
        row("cost / request, p50", lambda s: f"{s['cost_per_request_usd']['p50']:.6f}"),
        row("cost / request, p95", lambda s: f"{s['cost_per_request_usd']['p95']:.6f}"),
        row("total cost (USD)", lambda s: f"{s['cost_per_request_usd']['total']:.6f}"),
        row("latency p50 / mean / p95 (ms)", lambda s: f"{s['latency_ms']['p50']:.0f} / {s['latency_ms']['mean']:.0f} / {s['latency_ms']['p95']:.0f}"),
        row("quality: correct, key fact", lambda s: s["quality"]["correct_key_fact"]),
        row("quality: correct, strict (every detail)", lambda s: s["quality"]["correct_strict"]),
        row("citations valid (answered)", lambda s: s["quality"]["citations_valid_of_answered"]),
        "",
        f"**Mean cost per request changed by {-saving:+.1f}%.**",
        "",
        "## Where the money goes (average per request)",
        "",
        "| step | baseline cost | baseline ms | routed cost | routed ms |",
        "|---|---|---|---|---|",
    ]
    for name, bs in base["by_span"].items():
        rs = after["by_span"].get(name, {"avg_cost_usd": 0, "avg_ms": 0})
        lines.append(f"| {name} | {bs['avg_cost_usd']:.6f} | {bs['avg_ms']} | {rs['avg_cost_usd']:.6f} | {rs['avg_ms']} |")
    lines += ["", "## Requests by model", "", "| arm | model | requests | cost (USD) |", "|---|---|---|---|"]
    for s in (base, after):
        for m, v in s["by_model"].items():
            lines.append(f"| {s['arm']} | {m} | {v['requests']} | {v['cost_usd']:.6f} |")
    lines += [
        "",
        f"Incorrect (key fact) in baseline: {base['wrong'] or 'none'}",
        f"Incorrect (key fact) in routed: {after['wrong'] or 'none'}",
        f"Right answer but fewer details than the gold card (strict only) — baseline: {base['wrong_strict_only'] or 'none'}",
        f"Right answer but fewer details than the gold card (strict only) — routed: {after['wrong_strict_only'] or 'none'}",
        "",
    ]
    keep = matched_qids()
    slow = [
        f"{arm}/{_qid(t)} ({(t.get('model') or '').split('/')[-1]}, {t['total_ms'] / 1000:.0f} s)"
        for arm in ("baseline", "routed")
        for t in load_traces(OUT_DIR / f"{arm}_traces.jsonl")
        if not t.get("error") and _qid(t) in keep and t["total_ms"] > 10000
    ]
    lines += [
        "## Notes",
        "",
        "- Compare latency on p50. Any request over 10 s waited on a provider rate-limit retry (Groq's 200k tokens/day cap on "
        f"gpt-oss-120b was exhausted while measuring), not on the model: {', '.join(slow) or 'none'}.",
        "- Dollar amounts are list prices (`GROQ_PRICES` in `src/config.py`) times the token counts the provider returned.",
        "",
    ]
    (OUT_DIR / "cost_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["baseline", "routed"])
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--rpm", type=float, default=6.0, help="6 keeps gpt-oss-120b under its tokens-per-minute cap")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.arm:
        run_arm(args.arm, args.rpm, args.limit)
    if args.report:
        report()


if __name__ == "__main__":
    main()
