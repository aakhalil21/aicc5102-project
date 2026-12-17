# Hard BlocksWorld: goal-test repair for model-written attempts 1 and 5 (v1)

**Post-hoc repair (adapted run).** A goal unit test was added to code generation. The original pipeline (notebook 04, cell 40, `tos_generate`) unit-tests the successor function and the heuristic but never the goal test. This is not part of the ToS paper's protocol.

**The original attempts 1 and 5 scored 0/100 with BFS and with GBFS.** Those results stay as they are; see the offline rebuild in [`../blocksworld_hard_rebuild_v1/`](../blocksworld_hard_rebuild_v1/) (and its [attempt 1 and 5 check](../blocksworld_hard_rebuild_v1/attempt_1_5_check.md)). Their goal test was `return state == goal_state`, which can never be true because a full state always has more facts than the goal's `on` facts.

## What changed

- **Only the goal test.** For each attempt, `successor.py` and `heuristic.py` are byte copies of the recovered code (`results/_derived/blocksworld_hard/recovered_tos_ours/`); only `goal.py` is new.
- **Goal unit tests** ([`goal_tests_recovered.md`](goal_tests_recovered.md), `scripts/blocksworld_hard_rebuild/goal_tests.py`): a subset check, the notebook's own `goal_subset`. Accept 20 final states of validated plans (must be True), reject the 20 states one action earlier (must be False), and agree with the subset check on all 100 initial states. The cases use the rebuild's attempt 2 GBFS plans on the same 100 problems. On the recovered code, attempts 2-4 pass and attempts 1 and 5 fail (0/20 accepted). The unit-test states come from the same 100 problems that are evaluated (accept: final states of validated plans; reject: the state one action earlier; plus all 100 initial states), so this repair is a diagnostic, not a held-out evaluation.
- **Feedback** (`scripts/blocksworld_hard_rebuild/goal_repair_generate.py`): a new conversation per attempt. Message 1 = the state-format sentence of cell 40's successor prompt (up to the example) + cell 40's goal prompt. Message 2 = the attempt's recovered goal code as the assistant turn (the original answer text was not saved). Message 3 = `FEEDBACK: <first failing test> Please rewrite the goal test function. Provide only the python code.`, the notebook's feedback style. At most 2 rounds per attempt; code extracted with cell 40's `tos_extract_python`.
- **Model:** deployment `gpt-6-luna-2` from `.env` (the same as the original runs), answers from `gpt-6-luna-2026-09-22`, `max_completion_tokens` 16384, nothing else sent (cell 20 and 22 settings), no retries.
- **Cost:** 2 requests (limit 10): 408 input, 100 output (39 of them reasoning) tokens in total. Every request and response is in [`calls_log.jsonl`](calls_log.jsonl).

## Results (100 problems, seed 2026 sample, PYTHONHASHSEED=0)

| Attempt | Stage | Goal test | Goal tests | Heuristic test (cell 40) | BFS solved | GBFS solved | Model calls (total) | Tokens in / out / reasoning |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |
| 1 | before (original generation, rebuild seed 0) | `return state == goal_state` | fail | fail | 0/100 | 0/100 | 5 (5) | not saved / not saved / not saved |
| 1 | after (goal-test repair, seed 0) | `return goal_state.issubset(state)` | pass | pass | 25/100 | 86/100 | 1 (6) | 204 / 58 / 26 |
| 5 | before (original generation, rebuild seed 0) | `return state == goal_state` | fail | fail | 0/100 | 0/100 | 5 (5) | not saved / not saved / not saved |
| 5 | after (goal-test repair, seed 0) | `return goal_state <= state` | pass | pass | 25/100 | 95/100 | 1 (6) | 204 / 42 / 13 |

For comparison, attempts 2-4 (correct goal test from the start), rebuild seed 0: attempt 2 BFS 25/100, GBFS 100/100; attempt 3 BFS 25/100, GBFS 100/100; attempt 4 BFS 25/100, GBFS 100/100.

Heuristic test with the repaired goal test and the unchanged heuristic: attempt 1 pass; attempt 5 pass. With the original goal test the same heuristics failed it (rebuild check: `greedy best-first search with your heuristic did not solve 10 of 10 small test problems within 5 seconds`). So the failure of these final heuristics came from the goal-test bug, not from the heuristics. Only the final heuristic of each attempt is known; the two earlier ones (before the two heuristic feedback rounds) were never printed, so whether they were also fine cannot be tested.

Limits (cell 36, unchanged): BFS 300,000 states / 30 s per search, skipping larger sizes after a whole size fails; GBFS 500,000 states / 20 s with the attempt's own heuristic. One search at a time. Every plan is validated from the initial state (cell 10) inside `run_tos` and again by `validate`: {'ours01_bfs': 25, 'ours01_gbfs': 86, 'ours05_bfs': 25, 'ours05_gbfs': 95}. Worker seconds: ours01_bfs 147 s, ours01_gbfs 346 s, ours05_bfs 147 s, ours05_gbfs 235 s.

## Files

- `attempt_0N/`: `successor.py`, `heuristic.py` (unchanged), `goal.py` (repaired), `conversation.json` (messages and goal-test history), `usage.csv` (per call), `result.json` (hashes, calls, tokens).
- `calls_log.jsonl` (append-only request/response log), `goal_tests_recovered.{md,json}`, `heuristic_test.json`, `runs/*.jsonl` (one record per problem), `csv/` (the CSVs `run_tos` wrote), `manifest.json`, `summary.csv`.

## Commands

```powershell
python -m scripts.blocksworld_hard_rebuild.goal_tests                     # step 1, no API
python -m scripts.blocksworld_hard_rebuild.goal_repair_generate --dry-run # print the first request, no API
python -m scripts.blocksworld_hard_rebuild.goal_repair_generate           # step 2, PAID (skips attempts already done)
python -m scripts.blocksworld_hard_rebuild.goal_repair heuristic          # step 3, no API
python -m scripts.blocksworld_hard_rebuild.goal_repair search
python -m scripts.blocksworld_hard_rebuild.goal_repair summary
python -m unittest scripts.blocksworld_hard_rebuild.test_goal_repair_offline
```
