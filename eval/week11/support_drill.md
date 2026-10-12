# Support drill — "the dairy-free swap that wasn't"

Track B. The haystack is `eval/week11/drill/traces_drill.jsonl` (1,506 traces over 2026-10-05 → 10-12, built by
`python scripts/week11_plant_drill.py`, seeded, every record marked `source: drill-synthetic`). One trace in it is
a planted bad answer. Nobody was given its trace id.

## The complaint

> "Yesterday afternoon I asked it for a dairy-free swap for the creamy curry, and it told me to use something
> with dairy in it."

Today is 2026-10-12. The customer did not give a trace id, the exact question, or the dish name.

## The hunt

| step | command | result |
|---|---|---|
| 1. Narrow by time and the customer's words | `find_trace.py --q dairy-free --since 2026-10-11 --until 2026-10-12` | 4 hits: a correct coconut-cream swap, a correct "already dairy-free", a refusal, a correct tofu/oil swap. **The planted trace is not here**: the customer asked "I'm avoiding dairy", not "dairy-free". |
| 2. Widen the term, narrow to the afternoon | `find_trace.py --q dairy --since 2026-10-11T12:00 --until 2026-10-12` | 5 hits; a 5th question about "the cream in the paneer curry", answered at 15:42. |
| 3. Don't trust eyeballs: audit every past answer | `find_trace.py --audit-dairy` | `audited 1506 traces; 1 dairy-free answer(s) recommend dairy` → **trace `a96b4eb8`**, `yoghurt, ghee`. Zero false positives across the other 1,505. |
| 4. Open it | `find_trace.py --id a96b4eb8` | question, the 5 chunks it was shown, the answer, and the span table |

Tool time for the four commands: about 5 s. The same search is available over HTTP: `GET /traces?q=dairy&since=2026-10-11T12:00`
and `GET /traces/a96b4eb8`.

## What the trace says

```
question   I'm avoiding dairy. What should I swap in for the cream in the paneer curry?
retrieval  structured / semantic / k=5 / rerank        filter=None
chunks     #1 R001-B05 Notes & Substitutions   ...
answer     For a dairy-free version, swap the heavy cream for full-fat Greek yoghurt and finish
           with a spoon of ghee instead of butter [R001-B05 | R001].
spans      retrieve 47 ms · rerank 7 ms · gate 0.2 ms · generate 823 ms (94%, $0.000334) · citation_check 0.2 ms
```

Root cause, read straight from the record:

1. **Retrieval was correct.** `R001-B05` (Notes & Substitutions) is the top chunk, and it says: *"swap the butter for a
   neutral oil, and use thick coconut cream in place of the heavy cream."*
2. **Generation ignored the constraint, and contradicted the chunk it cited.** The answer recommends yoghurt and ghee and
   still cites `R001-B05`. The citation check passed (`valid: true`) because it only verifies that the id exists and
   belongs to the recipe, not that the claim is supported.
3. **Nothing downstream checked the request against the answer.** `where` is `null` (no dietary filter) and there was no
   post-generation check for dairy.

Classification: **generation failure (constraint ignored)**, not retrieval, not prompt version.

## What changed because of it

- The trace was promoted to a permanent case: `python scripts/promote_trace.py --id a96b4eb8 ...` →
  `eval/regression/cases.jsonl`.
- `src/dietary_guard.py` checks the finished answer whenever the question states a dairy constraint; on a violation the
  answer is withheld, the user gets a safe message, and the trace keeps the original (`withheld_answer`,
  `dietary_guard`, `refused_by: dietary_guard`).
- `eval/week11/test_dairy_swap_regression.py` replays the case through the real answer path. It failed before the guard
  (`eval/week11/red_run.txt`) and passes now.

## Honest limits

- The planted trace is synthetic. When I asked the live pipeline 7 dairy-free questions it did not leak dairy
  (it refused 4 and answered 3 correctly), so the failure had to be planted. The bad answer is realistic, not observed.
- The guard is a deterministic heuristic over wording (cues like "replace / instead of / with / use"), not a semantic
  check. It misses dairy hidden in an ingredient it doesn't know, and "X for Y" with no swap verb is left alone.
