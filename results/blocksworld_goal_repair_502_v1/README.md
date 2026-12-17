# BlocksWorld 502: goal-test repair for fresh ToS attempt 2 (v1)

**This is a post-hoc repair (adapted run).** We added a goal unit test to code generation. The original pipeline (notebook 03, cell 52, `tos_generate`) tests only the successor function. It never tests the goal test.

**The original attempt 2 scored 0/502.** That result stays as it is: `results/blocksworld/tos_fresh02_all502.csv` and `results/blocksworld/fresh_tos/attempt_02/`. Its goal test was `return state == goal_state`. A full state always has more facts than the goal's `on` facts, so the test is never true. BFS then searched the whole state space and stopped with `SEARCH_EXHAUSTED` on every problem.

## What changed

- Only the goal test. `attempt_02/successor_final.py` is a byte copy of the saved successor.
- Goal unit tests (`scripts/blocksworld_goal_repair_502/goal_tests.py`): accept 26 final states of validated plans, reject the state one action earlier, and agree with the subset check on all 502 initial states. Attempts 1 and 3 pass. Attempt 2 fails. The unit-test states come from the same 502 problems that are evaluated (accept: final states of fresh attempt 1's validated plans; reject: the state one action earlier; plus all 502 initial states), so this repair is a diagnostic, not a held-out evaluation.
- Feedback (`scripts/blocksworld_goal_repair_502/generate.py`): we continued attempt 2's saved conversation. The 4 saved messages are unchanged. We added one message in notebook 03's feedback style: `FEEDBACK: <failing test> Please rewrite the goal test function. Provide only the python code.` The answer was parsed with cell 52's `tos_extract_python`.
- Model: deployment `gpt-6-luna-2` from `.env`, as in notebook 03. Answers came from `gpt-6-luna-2026-09-22`. Only `max_completion_tokens` 16384 was sent. No retries.
- Cost: 1 call(s) (limit 2), 1035 input and 45 output tokens (17 reasoning), 2.4 s. Every request and response is in `calls_log.jsonl` (no key, endpoint or headers).

## Results (502 problems, notebook 03 BFS: 500,000 states / 60 s, PYTHONHASHSEED=0)

| Stage | Goal test | Goal tests | BFS solved | Valid | Shortest | Model calls (total) | Tokens in / out / reasoning |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| before (original generation; Step 1 re-run = saved CSV) | `return state == goal_state` | fail | 0/502 | 0/502 | 0/502 | 2 (2) | 1297 / 920 / 408 |
| after (goal-test repair) | `return goal_state.issubset(state)` | pass | 502/502 | 502/502 | 502/502 | 1 (3) | 1035 / 45 / 17 |

Shortest = the plan has the same length as the oracle BFS plan in `results/blocksworld/tos_oracle_reference_all502.csv` (the reference notebook 03 uses in cell 50). Every plan was checked from the initial state with cell 19's validator, inside `run_variant` and again after the run.

For comparison, fresh attempts 1 and 3 (correct goal test from the start), re-run in Step 1: attempt 1: 502/502 valid, 502/502 shortest; attempt 3: 502/502 valid, 502/502 shortest.

Step 1 re-ran attempts 1-3 as saved and matched the saved CSVs (`harness_check.json`). Search statuses after the repair: {'GOAL_FOUND': 502}.

## Files

- `attempt_02/`: `conversation.json` (the 4 saved messages plus the new ones, and the goal-test history), `goal.py` (repaired), `successor_final.py` (unchanged byte copy), `usage.csv`, `result.json`.
- `calls_log.jsonl`, `harness_check.json`, `goal_tests_saved.json`, `search_counts.json`, `summary.csv`, `runs/*.jsonl` (one record per problem), `csv/` (the CSVs `run_variant` wrote).

## Commands

```powershell
python -m scripts.blocksworld_goal_repair_502.repair harness
python -m scripts.blocksworld_goal_repair_502.repair goal-tests
python -m scripts.blocksworld_goal_repair_502.generate --dry-run   # print the request, no call
python -m scripts.blocksworld_goal_repair_502.generate             # PAID, at most 2 calls; skips if done
python -m scripts.blocksworld_goal_repair_502.repair search
python -m scripts.blocksworld_goal_repair_502.repair summary
python -m unittest scripts.blocksworld_goal_repair_502.test_repair_offline
```
