# Attempts 1 and 5: why they solve 0/100 (offline check)

Rebuild Part 3. No model or API call. Details: [`attempt_1_5_check.json`](attempt_1_5_check.json).

## 1. Static proof: `state == goal_state` is never true

Result: **proved** for all 100 sampled problems.

1. The goal test compares the encoded state with the encoded goal (cell 32 adapter `_str_set`). All 100 sampled goals contain only `on` facts, so the encoded goal contains only `on x y` strings (True).
2. Every sampled initial state contains `handempty` (True), encoded as `arm-empty`. The initial state is therefore not equal to the goal.
3. Every state the search reaches after that is produced by the attempt's own successor function. In both functions, every successor appended to the result list has, as its last hand-related operation, `add("arm-empty")` or `add(f"holding {block}")` (AST check: attempt 1 True, attempt 5 True; every `append` is listed in the JSON). Decoding and encoding keep these facts (`arm-empty` <-> `handempty`, `holding x` <-> `holding x`).
4. So every state the search can test contains a non-`on` string, while the goal contains only `on` strings: the two sets are never equal, on any of the 100 problems and at any depth. The same holds under the domain rules (cell 10): after each action the state holds exactly one hand fact ({'pick-up a': ['holding a'], 'unstack a b': ['holding a'], 'put-down a': ['handempty'], 'stack a b': ['handempty']}).

This also explains the saved BFS line `0s`: on the five 4-block problems BFS exhausts all 125 reachable states without a goal, the whole size fails, and run_tos skips every larger size.

## 2. Was the heuristic feedback misdirected?

The notebook's heuristic unit test (`tos_heuristic_test`, cell 40) was run offline on the recovered code, PYTHONHASHSEED=0. Variant (b) replaces only the goal test, with attempt 2's model-written subset test (`return set(goal_state).issubset(state)`).

| Attempt | (a) as generated | (b) goal test replaced |
| --- | --- | --- |
| 1 | fails: 'greedy best-first search with your heuristic did not solve 10 of 10 small test problems within 5 seconds' | passes |
| 5 | fails: 'greedy best-first search with your heuristic did not solve 10 of 10 small test problems within 5 seconds' | passes |

Only the final heuristic of each attempt is known (printed in cell 68); the two earlier heuristics that also failed were not printed, so they cannot be tested.

## 3. Model calls per attempt

The `meter.call` lines in `tos_generate` (cell 40):

- successor prompt (once): `r = meter.call(msgs, tag, sample, ov); succ_code = tos_extract_python(r["text"])`
- goal-test prompt (once): `r = meter.call(msgs, tag, sample, ov); goal_code = tos_extract_python(r["text"])`
- successor feedback (once per round, inside the successor `while True` loop): `r = meter.call(msgs, tag, sample, ov); msgs.append({"role": "assistant", "content": r["text"]}); succ_code = tos_extract_python(r["text"])`
- heuristic prompt (once): `r = meter.call(msgs, tag, sample, ov); msgs.append({"role": "assistant", "content": r["text"]}); h_code = tos_extract_python(r["text"])`
- heuristic feedback (once per round, inside the heuristic `while True` loop): `r = meter.call(msgs, tag, sample, ov); msgs.append({"role": "assistant", "content": r["text"]}); h_code = tos_extract_python(r["text"])`

Rule: 2 calls (successor, goal) + 1 per successor feedback round + 1 heuristic call + 1 per heuristic feedback round = 3 + rounds.

| Attempt | Successor feedback rounds | Heuristic feedback rounds | Model calls |
| --- | ---: | ---: | ---: |
| 1 | 0 | 2 | 5 |
| 2 | 0 | 0 | 3 |
| 3 | 0 | 0 | 3 |
| 4 | 0 | 0 | 3 |
| 5 | 0 | 2 | 5 |
