| Method | n | Valid plans, mean +/- sample SD (ddof=1) | Valid and shortest | Method calls / problem (incl. cache reuse) | Tokens / problem (in + out, incl. cache reuse) | Model seconds / problem |
|---|---|---|---|---|---|---|
| ToS (paper code) | 5 | 100.0% +/- 0.0 | 100.0% | 0.0 | 0 | 0.0 |
| ToS (our model's code), attempt 1 | 1 | 100.0% | 100.0% | 0.0 | 0 | 0.0 |
| ToS (our model's code), attempt 2 | 1 | 0.0% | - | 0.0 | 0 | 0.0 |
| ToS (our model's code), attempt 3 | 1 | 100.0% | 100.0% | 0.0 | 0 | 0.0 |
| CoT-0shot | 3 | 96.5% +/- 0.4 | 85.1% | 1.0 | 486 | 4.7 |
| CoT-4shot | 3 | 97.1% +/- 0.5 | 82.1% | 1.0 | 1,459 | 4.7 |
| RAP | 1 | 86.7% | 79.1% | 40.8 | 19,973 | 159.2 |

ToS with our model is reported per attempt (all-or-nothing: 502, 0, 502). Attempt 2's goal test is `state == goal_state`.

API usage per run. Method calls include repeated prompts served from the cache; paid responses are the unique saved answers (`results/_derived/blocksworld_usage_audit.csv`).

| Method | Run | Method calls (incl. cache reuse) | Paid responses (unique saved) | Tokens in CSV (incl. cache reuse) | Tokens in paid responses |
|---|---|---|---|---|---|
| CoT-0shot | cot0_s0 | 502 | 502 | 241343 | 241343 |
| CoT-0shot | cot0_s1 | 502 | 502 | 245616 | 245616 |
| CoT-0shot | cot0_s2 | 502 | 502 | 245528 | 245528 |
| CoT-4shot | cot4_s0 | 502 | 502 | 735181 | 735181 |
| CoT-4shot | cot4_s1 | 502 | 502 | 731936 | 731936 |
| CoT-4shot | cot4_s2 | 502 | 502 | 730529 | 730529 |
| RAP | rap_s0 | 20464 | 10205 | 10026268 | 5745189 |
| RAP | rap_s1 | unknown | 6238 | unknown | 3718184 |

Failures by reason:

| Method | Reason | Runs |
|---|---|---|
| CoT-0shot | goal not satisfied | 18 |
| CoT-0shot | illegal action (precondition failed) | 35 |
| CoT-4shot | goal not satisfied | 15 |
| CoT-4shot | illegal action (precondition failed) | 13 |
| CoT-4shot | no plan parsed (finish_reason=stop) | 16 |
| RAP | goal not satisfied | 67 |
| ToS (our model's code), attempt 2 | no plan | 502 |

## Comparison with the original papers

A. ToS: original paper vs our reproduction

| row | dataset | model | runs | accuracy | LLM calls per run | total search time, all problems |
|---|---|---|---|---|---|---|
| ToS paper (reported) | 502 (4-5 blocks) | GPT-4 | 5 | 100% (all 5 runs) | 3.8 | 0.56 - 9.7 s |
| ToS (paper code) (ours) | 502 (4-5 blocks) | paper's GPT-4 code | 5 | 100.0% (runs: 100, 100, 100, 100, 100) | 0 (paper's code reused) | 0.7 - 0.9 s |
| ToS (our model's code), attempt 1 (ours) | 502 (4-5 blocks) | ours (Azure) | 1 | 100.0% (runs: 100) | 2 (incl. unit-test feedback) | 1.0 - 1.0 s |
| ToS (our model's code), attempt 2 (ours) | 502 (4-5 blocks) | ours (Azure) | 1 | 0.0% (runs: 0) | 2 (incl. unit-test feedback) | 1.6 - 1.6 s |
| ToS (our model's code), attempt 3 (ours) | 502 (4-5 blocks) | ours (Azure) | 1 | 100.0% (runs: 100) | 2 (incl. unit-test feedback) | 1.1 - 1.1 s |

B. LLM calls needed for the whole dataset (one run). Method calls count repeated prompts served from the cache; paid responses are the unique saved answers

| method | paper estimate for 502 problems (ToS Table 1) | ours: method calls (incl. cache reuse) per run (502 problems) | ours: paid responses (unique saved) per run |
|---|---|---|---|
| CoT-4shot | 502 | 502 | 502 |
| CoT-0shot | 502 | 502 | 502 |
| RAP | 482,000 | 20,464 | 10,205 (run 1) |
| ToS (our model's code) | 3.8 | 2.0 (mean over 3 attempts) | 2.0 (mean over 3 attempts) |

C. RAP-paper protocol: success rate by optimal plan length

| method | 2-step | 4-step | 6-step | 8-12 steps | 13-24 steps |
|---|---|---|---|---|---|
| CoT (paper, LLaMA-33B, 4-shot) | 0.17 | 0.02 | 0.00 | - | - |
| CoT pass@10 (paper, LLaMA-33B) | 0.23 | 0.07 | 0.00 | - | - |
| CoT (paper, GPT-4) | 0.50 | 0.63 | 0.40 | - | - |
| RAP(10) (paper, LLaMA-33B, 10 iters) | 1.00 | 0.86 | 0.26 | - | - |
| RAP(20) (paper, LLaMA-33B, 20 iters) | 1.00 | 0.88 | 0.42 | - | - |
| problems per group (paper) | 30 | 57 | 114 | - | - |
| CoT-4shot (ours, mean of 3 runs) | 0.97 | 0.98 | 0.96 | 0.97 | 1.00 |
| CoT-0shot (ours, mean of 3 runs) | 1.00 | 0.99 | 0.96 | 0.96 | 1.00 |
| RAP (ours, 1 run) | 1.00 | 0.96 | 0.93 | 0.81 | 1.00 |
| ToS (paper code) (ours, mean of 5 runs) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ToS (our model's code), attempt 1 (ours, 1 run) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ToS (our model's code), attempt 2 (ours, 1 run) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ToS (our model's code), attempt 3 (ours, 1 run) | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| problems per group (ours) | 30 | 57 | 114 | 299 | 2 |
