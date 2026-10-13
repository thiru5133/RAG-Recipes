# Week 11 — cost per request, before and after

Matched set: the same 42 questions in both arms (requests that failed on a provider 429 in either arm are excluded), same retrieval settings; only model routing differs.

| metric | baseline (all 120b) | routed (cheap for lookups) |
|---|---|---|
| cost / request, mean (USD) | 0.000255 | 0.000140 |
| cost / request, p50 | 0.000248 | 0.000129 |
| cost / request, p95 | 0.000352 | 0.000232 |
| total cost (USD) | 0.010718 | 0.005894 |
| latency p50 / mean / p95 (ms) | 1219 / 1284 / 1822 | 1106 / 4242 / 42153 |
| quality: correct, key fact | 40/42 | 40/42 |
| quality: correct, strict (every detail) | 36/42 | 32/42 |
| citations valid (answered) | 36/36 | 35/36 |

**Mean cost per request changed by -45.0%.**

## Where the money goes (average per request)

| step | baseline cost | baseline ms | routed cost | routed ms |
|---|---|---|---|---|
| retrieve | 0.000000 | 199.7 | 0.000000 | 199.4 |
| rerank | 0.000000 | 2.3 | 0.000000 | 2.3 |
| threshold_gate | 0.000000 | 0.0 | 0.000000 | 0.0 |
| generate | 0.000255 | 1081.1 | 0.000140 | 4039.4 |
| citation_check | 0.000000 | 0.0 | 0.000000 | 0.0 |
| dietary_guard | 0.000000 | 0.0 | 0.000000 | 0.0 |

## Requests by model

| arm | model | requests | cost (USD) |
|---|---|---|---|
| baseline | openai/gpt-oss-120b | 41 | 0.010718 |
| baseline | none (gate refused) | 1 | 0.000000 |
| routed | openai/gpt-oss-20b | 38 | 0.005159 |
| routed | openai/gpt-oss-120b | 3 | 0.000735 |
| routed | none (gate refused) | 1 | 0.000000 |

Incorrect (key fact) in baseline: ['R006-eggs', 'AMB-kcal']
Incorrect (key fact) in routed: ['R006-eggs', 'AMB-kcal']
Right answer but fewer details than the gold card (strict only) — baseline: ['R002-chickpeas', 'R003-water', 'R004-unfamiliar-paste', 'R005-fish-sauce-sub']
Right answer but fewer details than the gold card (strict only) — routed: ['R001-paneer', 'R002-chickpeas', 'R003-mozzarella', 'R003-water', 'R004-paste', 'R004-unfamiliar-paste', 'R005-fish-sauce-sub', 'AMB-paste']

## Notes

- Compare latency on p50. Any request over 10 s waited on a provider rate-limit retry (Groq's 200k tokens/day cap on gpt-oss-120b was exhausted while measuring), not on the model: routed/R005-press (gpt-oss-120b, 44 s), routed/R005-fish-sauce-sub (gpt-oss-120b, 49 s), routed/R005-kcal (gpt-oss-120b, 42 s).
- Dollar amounts are list prices (`GROQ_PRICES` in `src/config.py`) times the token counts the provider returned.
