"""The capstone eval: one command that checks the whole app, not one layer of it.

    layer 1  unit tests        every test file in eval/week11 and tests/        (offline)
    layer 2  index integrity   what is indexed == what is on disk               (offline)
    layer 3  retrieval         Hit@5 on the 26 golden questions, production path (offline)
    layer 4  live end to end   the 53-question bank through the real pipeline   (needs GROQ_API_KEY)

Layer 4 uses the same path as POST /rag/ask: retrieve, rerank, gate, route, generate, citation check,
dietary guard, trace. Each run lands in eval/capstone/<tag>/ (results.json, report.md, traces.jsonl)
so a before and an after can be compared with `python main.py eval --compare before after`.
"""
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from config import REFUSAL_THRESHOLD, ROOT, STRATEGIES, TOP_K
from scoring import is_correct, pct

OUT_ROOT = ROOT / "eval" / "capstone"
SETTINGS = {"strategy": "structured", "mode": "semantic", "k": 5, "rerank": True}
TEST_DIRS = ["eval/week11", "tests"]


# ------------------------------------------------------------------ layers 1-3 (offline)

def run_unit_tests() -> Dict:
    ran = failed = 0
    detail: List[str] = []
    ok = True
    for d in TEST_DIRS:
        if not (ROOT / d).exists():
            continue
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", d, "-t", "."],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        tail = p.stderr.strip().splitlines()
        m = re.search(r"Ran (\d+) test", p.stderr)
        n = int(m.group(1)) if m else 0
        ran += n
        if p.returncode != 0:
            ok = False
            failed += 1
            detail.append(f"{d}: " + " | ".join(tail[-4:]))
    return {"ran": ran, "ok": ok and ran > 0, "failed_suites": failed, "detail": detail}


def run_retrieval() -> Dict:
    """Hit@5 on the golden questions, twice: first stage only, and the production path (search + rerank,
    the settings /rag/ask and the live layer use). Only the second says what ships."""
    from eval.questions import QUESTIONS
    from evaluate import answers_at, evaluate_hits, evaluate_strategy, hits_at
    from retrieve import search
    from store import get_collection

    first = evaluate_strategy(get_collection(STRATEGIES["structured"]), QUESTIONS, k=TOP_K)
    prod = [evaluate_hits(search(q["question"], **SETTINGS), q) for q in QUESTIONS]
    return {"hit5": hits_at(prod, 5), "answer5": answers_at(prod, 5), "total": len(prod),
            "missed": [r["qid"] for r in prod if not r["hit"]],
            "first_stage_hit5": first["hits"], "first_stage_answer5": first["answers"]}


# ------------------------------------------------------------------ layer 4 (live)

def plan(all_phrasings: bool = False) -> List[Dict]:
    from eval.question_bank import QUESTION_BANK

    rows = []
    for e in QUESTION_BANK:
        for i, q in enumerate(e["phrasings"] if all_phrasings else e["phrasings"][:1]):
            rows.append({"question": q, "qid": e["qid"] if i == 0 else f"{e['qid']}#{i + 1}",
                         "class": e["class"], "gold_answer": e.get("gold_answer")})
    return rows


def _load(path: Path) -> List[Dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def run_live(tag: str, rpm: float = 5, limit: Optional[int] = None, all_phrasings: bool = False,
             routing: bool = True) -> Path:
    """Run the bank through the real pipeline. Resumable: clean traces are kept, errored ones are redone."""
    from tracing import answer_and_trace

    out = OUT_ROOT / tag
    out.mkdir(parents=True, exist_ok=True)
    tpath = out / "traces.jsonl"
    kept = [t for t in _load(tpath) if not t.get("error")]
    tpath.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in kept), encoding="utf-8")
    done = {t["question"] for t in kept}
    todo = [p for p in plan(all_phrasings) if p["question"] not in done][:limit]
    print(f"live eval '{tag}': {len(todo)} to run ({len(done)} already done) -> {tpath.relative_to(ROOT)}")
    gap = 60.0 / rpm
    for i, p in enumerate(todo, 1):
        t0 = time.perf_counter()
        try:
            _, tr = answer_and_trace(
                p["question"], threshold=REFUSAL_THRESHOLD, route=routing, path=tpath,
                question_meta={"source": "capstone_eval", "tag": tag, "qid": p["qid"], "class": p["class"],
                               "gold_answer": p["gold_answer"]},
                **SETTINGS,
            )
            state = "REFUSED" if tr["refused"] else ("ERROR " + tr["error"][:50] if tr.get("error") else "answered")
            print(f"  {i:3d}/{len(todo)} {p['qid']:<24} {(tr.get('model') or '-').split('/')[-1]:<13} "
                  f"${tr['total_cost_usd'] or 0:.6f} {tr['total_ms'] or 0:6.0f}ms {state}")
            if tr.get("error") and ("429" in tr["error"] or "rate" in tr["error"].lower()):
                time.sleep(20)
        except Exception as exc:  # the trace file is append-only; keep going
            print(f"  {i:3d}/{len(todo)} EXCEPTION {type(exc).__name__}: {exc}")
        spent = time.perf_counter() - t0
        if spent < gap and i < len(todo):
            time.sleep(gap - spent)
    return tpath


def score_traces(traces: List[Dict], corpus: List[str]) -> Dict:
    """Turn traces into rows and a summary. Requests that errored are reported, never counted as answers."""
    rows = []
    for t in traces:
        meta = t.get("question_meta") or {}
        klass, gold = meta.get("class"), meta.get("gold_answer")
        cited = [c["recipe_id"] for c in t.get("citations") or []]
        retrieved = [c["recipe_id"] for c in t.get("retrieved_chunks") or []]
        cc = t.get("citation_check") or {}
        rows.append({
            "qid": meta.get("qid"), "class": klass, "question": t["question"], "gold": gold,
            "answer": t.get("raw_output") or t.get("withheld_answer"),
            "refused": bool(t.get("refused")), "refused_by": t.get("refused_by"), "error": t.get("error"),
            "model": (t.get("model") or "").split("/")[-1], "trace_id": t["trace_id"][:8],
            "cost_usd": t.get("total_cost_usd") or 0.0, "ms": t.get("total_ms") or 0.0,
            "finish_reason": t.get("finish_reason"),
            "correct": None if t.get("error") else is_correct(t, gold, klass),
            "correct_digits_only": None if t.get("error") else is_correct(t, gold, klass, number_words=False),
            "correct_strict": None if t.get("error") else is_correct(t, gold, klass, strict=True),
            "citations_valid": cc.get("valid") if t.get("raw_output") and not t.get("refused") else None,
            # a recipe that is not on disk was cited, or was in the context the answer came from
            "foreign_citation": sorted({r for r in cited + (retrieved if not t.get("refused") else []) if r not in corpus}),
        })
    ok = [r for r in rows if not r["error"]]
    ans = [r for r in ok if r["class"] == "answerable"]
    unans = [r for r in ok if r["class"] != "answerable"]
    answered = [r for r in ok if not r["refused"] and r["citations_valid"] is not None]
    costs = [r["cost_usd"] for r in ok]
    ms = [r["ms"] for r in ok]
    return {
        "requests": len(rows), "errored": len(rows) - len(ok),
        "answerable": {"n": len(ans), "correct": sum(r["correct"] for r in ans),
                       "correct_digits_only": sum(r["correct_digits_only"] for r in ans),
                       "correct_strict": sum(r["correct_strict"] for r in ans),
                       "wrongly_refused": sum(r["refused"] for r in ans)},
        "should_refuse": {"n": len(unans), "refused": sum(r["correct"] for r in unans)},
        "citations": {"answered": len(answered), "valid": sum(bool(r["citations_valid"]) for r in answered)},
        "foreign_citations": sum(bool(r["foreign_citation"]) for r in ok),
        "length_cutoffs": sum(r["finish_reason"] == "length" for r in ok),
        "cost_usd": {"mean": statistics.mean(costs) if costs else 0.0, "p95": pct(costs, 95), "total": sum(costs)},
        "latency_ms": {"p50": pct(ms, 50), "p95": pct(ms, 95)},
        "models": {m: sum(r["model"] == m for r in ok) for m in sorted({r["model"] or "none (gate refused)" for r in ok})},
        "rows": rows,
    }


def rescore(tag: str) -> Path:
    """Re-score a saved run from its traces (no API calls), keeping its tests/index/retrieval results."""
    from doctor import corpus_ids

    old = json.loads((OUT_ROOT / tag / "results.json").read_text(encoding="utf-8"))
    steps = {k: old[k] for k in ("tests", "index", "retrieval") if k in old}
    steps["live"] = score_traces(_load(OUT_ROOT / tag / "traces.jsonl"), corpus_ids())
    return write_run(tag, steps)


def write_run(tag: str, steps: Dict) -> Path:
    out = OUT_ROOT / tag
    out.mkdir(parents=True, exist_ok=True)
    summary = {"tag": tag, "created": datetime.now().isoformat(timespec="seconds"), **steps}
    (out / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "report.md").write_text(render_report(summary), encoding="utf-8")
    return out


def _pct(a: int, b: int) -> str:
    return f"{a}/{b}" + (f" ({100 * a / b:.0f}%)" if b else "")


def render_report(s: Dict) -> str:
    L: List[str] = [f"# Capstone eval — `{s['tag']}`", f"\nRun {s['created']}. Generated by `python main.py eval`; every figure is measured in that run.\n"]
    t = s.get("tests")
    if t:
        L.append(f"- **Unit tests:** {t['ran']} ran, {'all passed' if t['ok'] else 'FAILURES: ' + '; '.join(t['detail'])}")
    ix = s.get("index")
    if ix:
        bad = {n: c for n, c in ix["collections"].items() if c.get("foreign") or c.get("missing") or c.get("error")}
        L.append("- **Index integrity:** " + ("clean, exactly the cards on disk" if not bad else
                 "; ".join(f"`{n}` has recipes not on disk {c.get('foreign')}, missing {c.get('missing')}" for n, c in bad.items())))
    r = s.get("retrieval")
    if r:
        L.append(f"- **Retrieval ({r['total']} golden questions, offline, production path = search + rerank):** Hit@5 {r['hit5']}/{r['total']}, "
                 f"answer text present {r['answer5']}/{r['total']}" + (f"; missed {r['missed']}" if r["missed"] else "")
                 + (f". First stage alone (no rerank): Hit@5 {r['first_stage_hit5']}/{r['total']}, answer present {r['first_stage_answer5']}/{r['total']}" if "first_stage_hit5" in r else ""))
    live = s.get("live")
    if live:
        a, u, c = live["answerable"], live["should_refuse"], live["citations"]
        L += [
            "\n## Live end to end\n",
            f"{live['requests']} requests through the real pipeline (retrieve → rerank → gate → route → generate → citation check → dietary guard); "
            f"**{live['errored']} errored and are excluded** (a provider error is not an answer).\n",
            "| measure | result |", "| --- | --- |",
            f"| answerable, key fact correct | **{_pct(a['correct'], a['n'])}** |",
            f"| answerable, every detail (strict) | {_pct(a['correct_strict'], a['n'])} |",
            f"| answerable, key fact — digits-only scorer (week 11 rule) | {_pct(a['correct_digits_only'], a['n'])} |",
            f"| answerable but wrongly refused | {a['wrongly_refused']} |",
            f"| unanswerable / off-topic correctly refused | **{_pct(u['refused'], u['n'])}** |",
            f"| answers with valid citations | {_pct(c['valid'], c['answered'])} |",
            f"| answers whose context included a recipe not on disk (exposure, not necessarily wrong) | {live['foreign_citations']} |",
            f"| answers cut off by the token limit | {live['length_cutoffs']} |",
            f"| cost / request mean, p95 (USD) | {live['cost_usd']['mean']:.6f}, {live['cost_usd']['p95']:.6f} |",
            f"| latency p50, p95 (ms) | {live['latency_ms']['p50']:.0f}, {live['latency_ms']['p95']:.0f} |",
            f"| requests by model | {live['models']} |",
        ]
        bad = [x for x in live["rows"] if not x["error"] and (x["correct"] is False or x["citations_valid"] is False or x["finish_reason"] == "length")]
        L.append("\n### Everything that went wrong\n")
        if not bad:
            L.append("Nothing.")
        for x in bad:
            why = []
            if x["correct"] is False:
                why.append("refused an answerable question" if x["class"] == "answerable" and x["refused"]
                           else "answered when it should have refused" if x["class"] != "answerable" else "key fact missing")
            if x["foreign_citation"]:
                why.append(f"context or citation included recipes not on disk: {x['foreign_citation']}")
            if x["citations_valid"] is False:
                why.append("citation check failed")
            if x["finish_reason"] == "length":
                why.append("cut off by the token limit")
            L.append(f"- `{x['qid']}` (trace `{x['trace_id']}`, {x['model'] or 'gate'}): {'; '.join(why)}  \n  Q: {x['question']}  \n  gold: {x['gold']}  \n  A: {(x['answer'] or '')[:220].replace(chr(10), ' ')}")
        errs = [x for x in live["rows"] if x["error"]]
        if errs:
            L.append("\n### Errored (excluded)\n")
            L += [f"- `{x['qid']}`: {x['error'][:120]}" for x in errs]
    return "\n".join(L) + "\n"


def compare(before: str, after: str) -> str:
    b = json.loads((OUT_ROOT / before / "results.json").read_text(encoding="utf-8"))
    a = json.loads((OUT_ROOT / after / "results.json").read_text(encoding="utf-8"))
    bl, al = b.get("live"), a.get("live")
    L = [f"# Capstone — `{before}` vs `{after}`\n", "| measure | before | after |", "| --- | --- | --- |"]

    def row(name, fb, fa):
        L.append(f"| {name} | {fb} | {fa} |")

    def ix(x):
        c = (x.get("index") or {}).get("collections", {})
        bad = sum(len(v.get("foreign", [])) for v in c.values())
        return "clean" if not bad else f"{bad} foreign recipe ids across collections"

    row("index", ix(b), ix(a))
    if bl and al:
        for label, key in (("answerable: key fact", "correct"), ("answerable: strict", "correct_strict")):
            row(label, _pct(bl["answerable"][key], bl["answerable"]["n"]), _pct(al["answerable"][key], al["answerable"]["n"]))
        row("should-refuse: refused", _pct(bl["should_refuse"]["refused"], bl["should_refuse"]["n"]), _pct(al["should_refuse"]["refused"], al["should_refuse"]["n"]))
        row("citations valid", _pct(bl["citations"]["valid"], bl["citations"]["answered"]), _pct(al["citations"]["valid"], al["citations"]["answered"]))
        row("answers with a recipe-not-on-disk in context", bl["foreign_citations"], al["foreign_citations"])
        row("length cut-offs", bl["length_cutoffs"], al["length_cutoffs"])
        row("cost / request mean (USD)", f"{bl['cost_usd']['mean']:.6f}", f"{al['cost_usd']['mean']:.6f}")
        row("latency p50 (ms)", f"{bl['latency_ms']['p50']:.0f}", f"{al['latency_ms']['p50']:.0f}")
        row("errored requests (excluded)", bl["errored"], al["errored"])
        bq = {x["qid"]: x for x in bl["rows"] if not x["error"]}
        aq = {x["qid"]: x for x in al["rows"] if not x["error"]}
        fixed = sorted(q for q in bq if q in aq and bq[q]["correct"] is False and aq[q]["correct"])
        broke = sorted(q for q in bq if q in aq and bq[q]["correct"] and aq[q]["correct"] is False)
        L += [f"\nFixed between runs: {fixed or 'none'}", f"Broke between runs: {broke or 'none'}"]
    text = "\n".join(L) + "\n"
    (OUT_ROOT / f"compare_{before}_vs_{after}.md").write_text(text, encoding="utf-8")
    return text
