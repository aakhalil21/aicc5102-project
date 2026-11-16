# BlocksWorld summary (rebuilt 2026-11-16)

Made by `scripts/rebuild_blocksworld_summary.py` from the saved final per-run CSVs only
(no mock, pilot or dry-run files, no new API calls). Shortest plan length comes from the
BFS oracle reference (`tos_oracle_reference_all502.csv`).

Labels: **exact reproduction** = the paper's published ToS functions; **adapted** = our own
runs with GPT-6 Luna (fresh ToS, CoT, RAP).

## Valid plans per run

| method | run | label | source | valid | denominator | valid_rate |
|---|---|---|---|---|---|---|
| ToS published functions | run 1 | exact reproduction | tos_run1_all502.csv | 502 | 502 | 1.0 |
| ToS published functions | run 2 | exact reproduction | tos_run2_all502.csv | 502 | 502 | 1.0 |
| ToS published functions | run 3 | exact reproduction | tos_run3_all502.csv | 502 | 502 | 1.0 |
| ToS published functions | run 4 | exact reproduction | tos_run4_all502.csv | 502 | 502 | 1.0 |
| ToS published functions | run 5 | exact reproduction | tos_run5_all502.csv | 502 | 502 | 1.0 |
| ToS fresh (GPT-6 Luna) | attempt 1 | adapted | tos_fresh01_all502.csv | 502 | 502 | 1.0 |
| ToS fresh (GPT-6 Luna) | attempt 2 | adapted | tos_fresh02_all502.csv | 0 | 502 | 0.0 |
| ToS fresh (GPT-6 Luna) | attempt 3 | adapted | tos_fresh03_all502.csv | 502 | 502 | 1.0 |
| CoT zero-shot | repeat 1 | adapted | cot0_s0_results.csv | 485 | 502 | 0.9661 |
| CoT zero-shot | repeat 2 | adapted | cot0_s1_results.csv | 482 | 502 | 0.9602 |
| CoT zero-shot | repeat 3 | adapted | cot0_s2_results.csv | 486 | 502 | 0.9681 |
| CoT 4-shot | repeat 1 | adapted | cot4_s0_results.csv | 490 | 502 | 0.9761 |
| CoT 4-shot | repeat 2 | adapted | cot4_s1_results.csv | 486 | 502 | 0.9681 |
| CoT 4-shot | repeat 3 | adapted | cot4_s2_results.csv | 486 | 502 | 0.9681 |
| RAP | run 1 (complete) | adapted | rap_s0_results.csv | 435 | 502 | 0.8665 |
| RAP | run 2 (partial) | adapted | rap_s1/ via rap_run2_replay.csv | 283 | 325 | 0.8708 |

## Repeated runs (mean and sample SD, ddof=1)

| method | runs | valid_counts | denominator | mean_valid | sample_sd_valid | mean_rate | sample_sd_rate | note |
|---|---|---|---|---|---|---|---|---|
| ToS published functions | 5 | 502 / 502 / 502 / 502 / 502 | 502 | 502 | 0.0 | 1.0 | 0.0 | SD is the sample SD (ddof=1) |
| ToS fresh (GPT-6 Luna) | 3 | 502 / 0 / 502 | 502 | 334.67 | 289.83 | 0.6667 | 0.5774 | SD is the sample SD (ddof=1) |
| CoT zero-shot | 3 | 485 / 482 / 486 | 502 | 484.33 | 2.08 | 0.9648 | 0.0041 | SD is the sample SD (ddof=1) |
| CoT 4-shot | 3 | 490 / 486 / 486 | 502 | 487.33 | 2.31 | 0.9708 | 0.0046 | SD is the sample SD (ddof=1) |
| RAP | 2 | 435 / 283 | 502 / 325 |  |  |  |  | Not averaged: run 1 is complete (502), run 2 is partial (different denominator) |

## Valid plans by shortest-plan length

| method | run | len_2 | len_4 | len_6 | len_8 | len_10 | len_12 | len_14 | len_16 |
|---|---|---|---|---|---|---|---|---|---|
| ToS published functions | run 1 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS published functions | run 2 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS published functions | run 3 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS published functions | run 4 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS published functions | run 5 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS fresh (GPT-6 Luna) | attempt 1 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| ToS fresh (GPT-6 Luna) | attempt 2 | 0/30 | 0/57 | 0/114 | 0/139 | 0/114 | 0/46 | 0/1 | 0/1 |
| ToS fresh (GPT-6 Luna) | attempt 3 | 30/30 | 57/57 | 114/114 | 139/139 | 114/114 | 46/46 | 1/1 | 1/1 |
| CoT zero-shot | repeat 1 | 30/30 | 57/57 | 111/114 | 132/139 | 108/114 | 45/46 | 1/1 | 1/1 |
| CoT zero-shot | repeat 2 | 30/30 | 56/57 | 108/114 | 136/139 | 108/114 | 42/46 | 1/1 | 1/1 |
| CoT zero-shot | repeat 3 | 30/30 | 57/57 | 109/114 | 135/139 | 108/114 | 45/46 | 1/1 | 1/1 |
| CoT 4-shot | repeat 1 | 30/30 | 57/57 | 113/114 | 134/139 | 109/114 | 45/46 | 1/1 | 1/1 |
| CoT 4-shot | repeat 2 | 28/30 | 55/57 | 110/114 | 134/139 | 111/114 | 46/46 | 1/1 | 1/1 |
| CoT 4-shot | repeat 3 | 29/30 | 56/57 | 105/114 | 137/139 | 112/114 | 45/46 | 1/1 | 1/1 |
| RAP | run 1 (complete) | 30/30 | 55/57 | 106/114 | 120/139 | 91/114 | 31/46 | 1/1 | 1/1 |
| RAP | run 2 (partial) | 23/23 | 36/37 | 68/75 | 83/93 | 54/69 | 19/28 | 0/0 | 0/0 |

## Same problem IDs as RAP run 2 (325 problems)

RAP run 2 is partial (stopped by keyboard interrupt); reduced RAP scope was approved by the
instructor because ToS is the main method. Its completed IDs were found by replaying the saved
cache offline (`scripts/replay_blocksworld_rap.py`; the same replay reproduces all 502 rows of
RAP run 1 exactly). Only problems with every model reply saved are counted.

| method | run | label | valid_on_rap_run2_ids | denominator |
|---|---|---|---|---|
| ToS published functions | run 1 | exact reproduction | 325 | 325 |
| ToS published functions | run 2 | exact reproduction | 325 | 325 |
| ToS published functions | run 3 | exact reproduction | 325 | 325 |
| ToS published functions | run 4 | exact reproduction | 325 | 325 |
| ToS published functions | run 5 | exact reproduction | 325 | 325 |
| ToS fresh (GPT-6 Luna) | attempt 1 | adapted | 325 | 325 |
| ToS fresh (GPT-6 Luna) | attempt 2 | adapted | 0 | 325 |
| ToS fresh (GPT-6 Luna) | attempt 3 | adapted | 325 | 325 |
| CoT zero-shot | repeat 1 | adapted | 318 | 325 |
| CoT zero-shot | repeat 2 | adapted | 317 | 325 |
| CoT zero-shot | repeat 3 | adapted | 317 | 325 |
| CoT 4-shot | repeat 1 | adapted | 315 | 325 |
| CoT 4-shot | repeat 2 | adapted | 313 | 325 |
| CoT 4-shot | repeat 3 | adapted | 316 | 325 |
| RAP | run 1 (complete) | adapted | 284 | 325 |
| RAP | run 2 (partial) | adapted | 283 | 325 |
