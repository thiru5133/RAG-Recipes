# Capstone — `before` vs `after`

| measure | before | after |
| --- | --- | --- |
| index | 2 foreign recipe ids across collections | clean |
| answerable: key fact | 41/42 (98%) | 40/42 (95%) |
| answerable: strict | 35/42 (83%) | 35/42 (83%) |
| should-refuse: refused | 11/11 (100%) | 11/11 (100%) |
| citations valid | 40/42 (95%) | 41/41 (100%) |
| answers with a recipe-not-on-disk in context | 13 | 0 |
| length cut-offs | 2 | 0 |
| cost / request mean (USD) | 0.000158 | 0.000146 |
| latency p50 (ms) | 8336 | 1126 |
| errored requests (excluded) | 0 | 0 |

Fixed between runs: none
Broke between runs: ['R005-fish-sauce-sub']
