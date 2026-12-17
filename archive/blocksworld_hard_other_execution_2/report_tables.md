Hard BlocksWorld sample: 100 problems (4-20 blocks, stratified, seed 2026).

| Method | Runs | Valid plans, mean +/- std (95% CI) | Valid and best-known length | Length / best known | LLM calls / problem | Tokens / problem (in + out) | Truncated |
|---|---|---|---|---|---|---|---|
| ToS-paper BFS | 5 | 25.0% +/- 0.0 (+/- 0.0) | 25.0% | 1.00 | 0.00 | 0 | 0.0% |
| ToS-paper GBFS (goal count) | 5 | 78.2% +/- 3.3 (+/- 4.1) | 13.6% | 1.55 | 0.00 | 0 | 0.0% |

ToS-ours calls/tokens are the one-time code generation divided by the 100 problems.

Valid-plan rate by number of blocks:

| Blocks | n | ToS-paper BFS | ToS-paper GBFS (goal count) |
|---|---|---|---|
| 4-6 | 17 | 100.0% | 100.0% |
| 7-10 | 24 | 33.3% | 100.0% |
| 11-15 | 29 | 0.0% | 83.4% |
| 16-20 | 30 | 0.0% | 43.3% |