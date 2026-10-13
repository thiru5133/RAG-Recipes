"""find_trace.py — the support-drill tool: find one past answer in the trace log.

    # search (every filter is ANDed)
    python scripts/find_trace.py --q "dairy-free" --since 2026-10-11 --until 2026-10-12
    python scripts/find_trace.py --a ghee --recipe R001
    python scripts/find_trace.py --min-cost 0.0004 --min-ms 3000
    python scripts/find_trace.py --audit-dairy          # re-check every past dairy-free answer

    # open one trace: question, answer, retrieved chunks, and the span table
    python scripts/find_trace.py --id 4f1c9a2e

    --file PATH   trace file to search (default: traces/traces.jsonl)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from tracing import TRACES_FILE  # noqa: E402
from trace_store import get_trace, load_traces, search_traces, span_table  # noqa: E402


def _clip(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def print_rows(rows):
    if not rows:
        print("no traces match")
        return
    print(f"{'trace_id':<9} {'timestamp':<19} {'model':<12} {'ms':>6} {'cost_usd':>10}  question  ->  answer")
    for t in rows:
        model = (t.get("model") or "-").split("/")[-1][:12]
        ms = t.get("total_ms") or t.get("latency_ms") or 0
        cost = t.get("total_cost_usd")
        cost_s = f"{cost:.6f}" if cost is not None else "-"
        answer = t.get("raw_output") or t.get("withheld_answer") or ("(error)" if t.get("error") else "")
        flag = " [GUARDED]" if t.get("dietary_guard") else ""
        print(
            f"{t['trace_id'][:8]:<9} {t['timestamp']:<19} {model:<12} {ms:>6.0f} {cost_s:>10}  "
            f"{_clip(t['question'], 60)}  ->  {_clip(answer, 70)}{flag}"
        )
    print(f"\n{len(rows)} trace(s)")


def show_trace(t):
    print(f"trace_id   {t['trace_id']}")
    print(f"when       {t['timestamp']}   schema v{t.get('trace_schema_version')}   source {(t.get('question_meta') or {}).get('source')}")
    print(f"question   {t['question']}")
    print(f"model      {t.get('model')}  params={t.get('model_params')}  prompt={t.get('prompt_version')}")
    route = t.get("route")
    if route:
        print(f"route      {route['tier']} ({route['reason']})")
    fb = t.get("fallback")
    if fb:
        print(f"FALLBACK   {fb['from']} -> {fb['to']} (recovered={fb['recovered']}): {fb['error'][:90]}")
    print(f"retrieval  strategy={t.get('strategy')} mode={t.get('mode')} k={t.get('k')} rerank={t.get('rerank')} filter={t.get('where')}")
    print("chunks")
    for c in t.get("retrieved_chunks", []):
        print(f"  #{c['rank']} {c['chunk_id']:<14} {c.get('section') or '':<12} score={c['score']}")
    print(f"answer     {t.get('raw_output')}")
    if t.get("withheld_answer"):
        print(f"WITHHELD   {t['withheld_answer']}")
        print(f"guard      {t.get('dietary_guard')}")
    print(f"refused={t.get('refused')} by={t.get('refused_by')} top_score={t.get('top_score')} citations_valid={(t.get('citation_check') or {}).get('valid')}")
    rows = span_table(t)
    if rows:
        print("\nspans (time and cost per step)")
        print(f"  {'step':<16}{'start_ms':>9}{'dur_ms':>9}{'ms%':>6}  {'model':<14}{'in':>6}{'out':>6}{'cost_usd':>11}{'cost%':>7}")
        for r in rows:
            print(
                f"  {r['step']:<16}{r['start_ms']:>9.1f}{r['duration_ms']:>9.1f}{r['ms_share']:>6.1f}  "
                f"{(r['model'] or '').split('/')[-1]:<14}{r['in_tok'] or '':>6}{r['out_tok'] or '':>6}"
                f"{r['cost_usd']:>11.6f}{r['cost_share']:>7.1f}{'' if r['status'] == 'ok' else '  <- ' + str(r['status'])}"
            )
        print(f"  {'TOTAL':<16}{'':>9}{t.get('total_ms') or 0:>9.1f}{'':>6}  {'':<14}{'':>6}{'':>6}{t.get('total_cost_usd') or 0:>11.6f}")
    else:
        print("\n(no spans: this trace predates schema v3)")


def audit_dairy(traces):
    """Re-run the dairy-free check over answers that were already served."""
    from dietary_guard import check_answer

    hits = []
    for t in traces:
        answer = t.get("raw_output") or ""
        verdict = check_answer(t.get("question") or "", answer)
        if verdict["violation"]:
            hits.append((t, verdict))
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", type=Path, default=TRACES_FILE)
    ap.add_argument("--id", help="trace id or unique prefix: open the full record")
    ap.add_argument("--q", help="text in the question")
    ap.add_argument("--a", help="text in the answer")
    ap.add_argument("--since", help="ISO time, e.g. 2026-10-11 or 2026-10-11T14:00")
    ap.add_argument("--until")
    ap.add_argument("--recipe", help="a recipe id among the retrieved chunks, e.g. R001")
    ap.add_argument("--refused", choices=["yes", "no"])
    ap.add_argument("--guarded", action="store_true", help="only traces the dietary guard acted on")
    ap.add_argument("--min-cost", type=float, help="total cost in USD at or above")
    ap.add_argument("--min-ms", type=float, help="total time in ms at or above")
    ap.add_argument("--model")
    ap.add_argument("--errors", action="store_true")
    ap.add_argument("--audit-dairy", action="store_true", help="find answers to dairy-free questions that recommend dairy")
    ap.add_argument("--json", action="store_true", help="print matching traces as JSON lines")
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    traces = load_traces(args.file)
    if not traces:
        sys.exit(f"no traces in {args.file}")

    if args.id:
        t = get_trace(traces, args.id)
        if t is None:
            sys.exit(f"no unique trace matches {args.id!r}")
        print(json.dumps(t, ensure_ascii=False, indent=2)) if args.json else show_trace(t)
        return

    rows = search_traces(
        traces,
        q=args.q,
        a=args.a,
        since=args.since,
        until=args.until,
        recipe=args.recipe,
        refused=None if args.refused is None else args.refused == "yes",
        guarded=True if args.guarded else None,
        min_cost=args.min_cost,
        min_ms=args.min_ms,
        model=args.model,
        errors=args.errors,
    )
    if args.audit_dairy:
        bad = audit_dairy(rows)
        print(f"audited {len(rows)} traces; {len(bad)} dairy-free answer(s) recommend dairy\n")
        rows = [t for t, _ in bad]
        for t, v in bad:
            print(f"  {t['trace_id'][:8]}  dairy recommended: {', '.join(v['terms'])}")
        print()
    rows = rows[-args.limit:]
    if args.json:
        for t in rows:
            print(json.dumps(t, ensure_ascii=False))
    else:
        print_rows(rows)


if __name__ == "__main__":
    main()
