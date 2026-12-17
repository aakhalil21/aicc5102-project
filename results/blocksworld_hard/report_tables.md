Hard BlocksWorld sample: 100 problems (4-20 blocks, stratified, seed 2026).

| Method | Runs | Valid plans, mean +/- std (95% CI) | Valid and best-known length | Length / best known | LLM calls / problem | Tokens / problem (in + out) | Truncated |
|---|---|---|---|---|---|---|---|
| ToS-paper BFS | 5 | 25.0% +/- 0.0 (+/- 0.0) | 25.0% | 1.00 | 0.00 | 0 | 0.0% |
| ToS-paper GBFS (goal count) | 5 | 80.6% +/- 2.5 (+/- 3.1) | 12.0% | 1.58 | 0.00 | 0 | 0.0% |

ToS-ours calls/tokens are the one-time code generation divided by the 100 problems.

Valid-plan rate by number of blocks:

| Blocks | n | ToS-paper BFS | ToS-paper GBFS (goal count) |
|---|---|---|---|
| 4-6 | 17 | 100.0% | 100.0% |
| 7-10 | 24 | 33.3% | 100.0% |
| 11-15 | 29 | 0.0% | 87.6% |
| 16-20 | 30 | 0.0% | 47.3% |

Previous (502 easy) vs new (hard):

| Method | Dataset | Runs | Problems | Valid, mean +/- std | Length / best | Tokens / problem |
|---|---|---|---|---|---|---|
| ToS-paper BFS | 502 easy (4-5 blocks) | 5 | 502 | 100.0% +/- 0.0 | 1.00 | 0 |
| ToS-paper BFS | 100 hard (4-20 blocks) | 5 | 100 | 25.0% +/- 0.0 | 1.00 | 0 |
| ToS-paper GBFS (goal count) | 100 hard (4-20 blocks) | 5 | 100 | 80.6% +/- 2.5 | 1.58 | 0 |
| ToS-ours BFS | 502 easy (4-5 blocks) | 3 | 502 | 66.7% +/- 57.7 | 1.00 | 0 |
| CoT-0shot | 502 easy (4-5 blocks) | 3 | 502 | 96.5% +/- 0.4 | 1.06 | 486 |
| CoT-4shot | 502 easy (4-5 blocks) | 3 | 502 | 97.1% +/- 0.5 | 1.07 | 1,459 |
| RAP | 502 easy (4-5 blocks) | 1 | 502 | 86.7% +/- 0.0 | 1.08 | 19,973 |


## Comparison with the original papers

A. ToS: original paper vs our reproduction

| row | dataset | model | runs | accuracy | LLM calls per run | total search time, all problems |
|---|---|---|---|---|---|---|
| ToS paper (reported) | 502 (4-5 blocks) | GPT-4 | 5 | 100% (all 5 runs) | 3.8 | 0.56 - 9.7 s |
| ToS-paper BFS (ours) | 100 hard (4-20 blocks) | paper's GPT-4 code | 5 | 25.0% (runs: 25, 25, 25, 25, 25) | 0 (paper's code reused) | 61.8 - 112.5 s |
| ToS-paper GBFS (goal count) (ours) | 100 hard (4-20 blocks) | paper's GPT-4 code | 5 | 80.6% (runs: 77, 83, 83, 80, 80) | 0 (paper's code reused) | 410.9 - 599.6 s |

B. LLM calls needed for the whole dataset (one run)

| method | paper estimate for 502 problems (ToS Table 1) | ours: measured calls per run (100 problems) |
|---|---|---|
| ToS (our model's code) | 3.8 | 8.0 |

C. RAP-paper protocol: success rate by optimal plan length

| method | 4-step | 6-step | 8-12 steps | 13-24 steps | 25+ steps |
|---|---|---|---|---|---|
| CoT (paper, LLaMA-33B, 4-shot) | 0.02 | 0.00 | - | - | - |
| CoT pass@10 (paper, LLaMA-33B) | 0.07 | 0.00 | - | - | - |
| CoT (paper, GPT-4) | 0.63 | 0.40 | - | - | - |
| RAP(10) (paper, LLaMA-33B, 10 iters) | 0.86 | 0.26 | - | - | - |
| RAP(20) (paper, LLaMA-33B, 20 iters) | 0.88 | 0.42 | - | - | - |
| problems per group (paper) | 57 | 114 | - | - | - |
| ToS-paper BFS (ours, mean of 5 runs) | 1.00 | 1.00 | 1.00 | 0.30 | 0.00 |
| ToS-paper GBFS (goal count) (ours, mean of 5 runs) | 1.00 | 1.00 | 1.00 | 0.95 | 0.68 |
| problems per group (ours) | 2 | 3 | 12 | 27 | 56 |
