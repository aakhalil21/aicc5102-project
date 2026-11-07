# Game24 ToS Appendix A verification

Source: https://arxiv.org/html/2404.11833v3, Appendices A and B.1. Saved GPT-6 functions and published replay variants were run with the notebook's corrected Appendix A BFS. Search timing excludes reconstruction and independent exact-arithmetic validation. All 1,362 source IDs remain in each denominator. No model request was made. Historical files were read only.

`summary.csv` gives the full dataset and shared ID 901–1000 results. Each per-puzzle CSV records search status, exact validation, expression, expanded and generated states, BFS-only runtime, and the historical status and counts. `request_and_function_audit.csv` records the prompt and conversation checks. `offline_checks.csv` covers repeated numbers, zero divisors, fractional solutions, input mutation, and an unsolvable example.

| Functions | Runs 1–5, exact validated / 1,362 | Runs 1–5, shared validated / 100 |
| --- | --- | --- |
| Fresh GPT-6 ToS | 1362, 1362, 1362, 1362, 1362 | 100, 100, 100, 100, 100 |
| Published-function replay | 1362, 1362, 1361, 1361, 1361 | 100, 100, 100, 100, 100 |

Published runs 3–5 fail to find a goal for ID 1350, `[3, 3, 8, 8]`, because their unchanged floating-point goal tests use exact equality. All ten reruns match historical validation statuses and expanded/generated counts. Runtime measurements differ between executions. The published BFS and prompts are reused; the fresh functions retain their GPT-6-generated arithmetic, duplicate handling, and goal tests. All five fresh executable function bodies match the saved model replies and reviewed function files.
