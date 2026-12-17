# Hard BlocksWorld ToS results: offline rebuild (v1)

**This is a rebuild, not the original result files.** The original per-problem files in `results/blocksworld_hard/` were lost. The searches here were run again on this machine from (1) the notebook's own code, copied verbatim into [`scripts/blocksworld_hard_rebuild/nbcode.py`](../../scripts/blocksworld_hard_rebuild/nbcode.py) and checked statement by statement against the notebook cells by the tests, (2) the model-written code recovered from the saved output of cell 68 ([`results/_derived/blocksworld_hard/recovered_tos_ours/`](../_derived/blocksworld_hard/recovered_tos_ours/)), and (3) the notebook's saved settings. No model or API call was made (network blocked). CoT and RAP are not rebuilt, because they need model calls.

## What was run

- 100 problems: seed 2026, rebuilt with the notebook's cell 14 code; equal to `results/_derived/blocksworld_hard/sample_100.json` and the 9 saved pilot IDs ([`sample_100.json`](sample_100.json)). Data: `data/blocksworld_hard/` (BLR-850, see `data/SOURCES.json`).
- 20 conditions, each through the notebook's own `run_tos` (cell 36): the paper's five published successor/goal pairs (cell 30) and the five model-written attempts, each with BFS and with GBFS.
- Limits (cell 36, unchanged): **BFS 300,000 states / 30 s** per search, and after every problem of one block count fails, larger block counts are skipped; **GBFS 500,000 states / 20 s** per search, with the goal-count heuristic for the published pairs and each attempt's own heuristic for the model-written attempts.
- Every plan is validated from the initial state with the notebook's validator (cell 10) inside `run_tos`; `validate` replays all saved plans again.

## Hash seed and time cap

- Several successor functions iterate Python sets of strings, so their successor order (and GBFS tie-breaking) depends on `PYTHONHASHSEED`, which the original kernel left random. Here every condition runs in its own process with a fixed seed: **main pass seed 0, one condition at a time**; **spread pass seeds 1 and 2** for published pairs 2–5 and attempts 2–4, **4 conditions in parallel**. Attempts 1 and 5 have only the main pass (see the [attempt 1 and 5 check](attempt_1_5_check.md)). Published pair 1 uses dict/list states, so it has no spread run.
- Both time caps are wall-clock limits, so results near the cap depend on the machine and its load. The spread pass runs 4 at a time, so its timings are less comparable than the main pass.
- Time-cap diagnostic: for any condition whose seed-0 count differs from the paper (not attempts 1 and 5), the searches that ended at the time cap are re-run with the time cap raised to 600 s and the state cap unchanged.

## Results (valid plans / 100)

| Condition | Paper | Seed 0 | Seed 1 | Seed 2 | Match | Seed 0: state cap / time cap / skipped | Time-cap diagnostic | Seed 0 with time cap raised |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- | ---: |
| published pair run1 BFS | 25 | 25 | – | – | yes | 10 / 0 / 65 | not needed | – |
| published pair run1 GBFS | 77 | 71 | – | – | no | 0 / 29 / 0 | 29 re-run: 8 solved, 21 state-limited, 0 still time-limited | 79 |
| published pair run2 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| published pair run2 GBFS | 83 | 78 | 75 | 77 | no | 0 / 22 / 0 | 22 re-run: 6 solved, 16 state-limited, 0 still time-limited | 84 |
| published pair run3 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| published pair run3 GBFS | 83 | 74 | 77 | 79 | no | 0 / 26 / 0 | 26 re-run: 8 solved, 18 state-limited, 0 still time-limited | 82 |
| published pair run4 BFS | 25 | 25 | 25 | 25 | yes | 0 / 10 / 65 | not needed | – |
| published pair run4 GBFS | 78 | 72 | 74 | 74 | no | 0 / 28 / 0 | 28 re-run: 14 solved, 14 state-limited, 0 still time-limited | 86 |
| published pair run5 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| published pair run5 GBFS | 83 | 78 | 74 | 78 | no | 0 / 22 / 0 | 22 re-run: 6 solved, 16 state-limited, 0 still time-limited | 84 |
| model-written attempt 1 BFS | 0 | 0 | – | – | yes | 0 / 0 / 95 | not needed | – |
| model-written attempt 1 GBFS | 0 | 0 | – | – | yes | 0 / 77 / 0 | not needed | – |
| model-written attempt 2 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| model-written attempt 2 GBFS | 100 | 100 | 100 | 100 | yes | 0 / 0 / 0 | not needed | – |
| model-written attempt 3 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| model-written attempt 3 GBFS | 100 | 100 | 100 | 100 | yes | 0 / 0 / 0 | not needed | – |
| model-written attempt 4 BFS | 25 | 25 | 25 | 25 | yes | 10 / 0 / 65 | not needed | – |
| model-written attempt 4 GBFS | 100 | 100 | 100 | 100 | yes | 0 / 0 / 0 | not needed | – |
| model-written attempt 5 BFS | 0 | 0 | – | – | yes | 0 / 0 / 95 | not needed | – |
| model-written attempt 5 GBFS | 0 | 0 | – | – | yes | 0 / 77 / 0 | not needed | – |

## Reading the results

- 15 of 20 conditions give the paper's count on every seed run: published pair run1 BFS, published pair run2 BFS, published pair run3 BFS, published pair run4 BFS, published pair run5 BFS, model-written attempt 1 BFS, model-written attempt 1 GBFS, model-written attempt 2 BFS, model-written attempt 2 GBFS, model-written attempt 3 BFS, model-written attempt 3 GBFS, model-written attempt 4 BFS, model-written attempt 4 GBFS, model-written attempt 5 BFS, model-written attempt 5 GBFS.
- 5 conditions differ: published pair run1 GBFS paper 77, rebuilt 71/–/–; published pair run2 GBFS paper 83, rebuilt 78/75/77; published pair run3 GBFS paper 83, rebuilt 74/77/79; published pair run4 GBFS paper 78, rebuilt 72/74/74; published pair run5 GBFS paper 83, rebuilt 78/74/78 (seeds 0/1/2).
- Every unsolved problem in those conditions at seed 0 ended as: {'TIME_LIMIT': 127}. So the difference is in searches stopped by the wall-clock cap, not in wrong plans or failed code.
- With the time cap raised to 600 s (state cap unchanged), seed 0 would give run1 79 (paper 77); run2 84 (paper 83); run3 82 (paper 83); run4 86 (paper 78); run5 84 (paper 83). Re-run searches still stopped by the raised cap: 0; the others that were not solved stopped at the state cap.
- Speed: the BFS conditions with a saved original run time (their counts match) took paper_run1_bfs 252 s vs 103 s saved, paper_run2_bfs 162 s vs 75 s saved, paper_run3_bfs 175 s vs 72 s saved, paper_run4_bfs 347 s vs 100 s saved, ours02_bfs 164 s vs 71 s saved, ours03_bfs 144 s vs 63 s saved, ours04_bfs 147 s vs 65 s saved here, so this machine searched slower than the original one, and a 20 s GBFS search here covers fewer states.

Plans that pass the cell 10 validator, per pass: {'main_seed0': 873, 'spread_seed1': 775, 'spread_seed2': 783, 'timecap_seed0': 42}. Worker wall seconds per pass: {'main_seed0': 8304.0, 'spread_seed1': 3891.9, 'spread_seed2': 3786.4}.

Machine: 13th Gen Intel(R) Core(TM) i5-13400F, 10 cores / 16 threads, 31.82 GiB RAM, Windows-11-10.0.26300-SP0, Python 3.12.10 ([`environment.json`](environment.json)). The original machine is not recorded (the notebook's saved paths are macOS-style, `/Users/...`); its saved run times are in the notebook (cells 38 and 68).

## Commands

```powershell
python -m scripts.blocksworld_hard_rebuild.rebuild prepare     # verify data, recovered code and sample; write manifest
python -m scripts.blocksworld_hard_rebuild.rebuild evaluate    # main pass, time-cap diagnostic (if needed), spread pass
python -m scripts.blocksworld_hard_rebuild.rebuild validate    # replay every saved plan with the cell 10 validator
python -m scripts.blocksworld_hard_rebuild.rebuild summary     # summary.csv, aggregate.json, this README
python -m scripts.blocksworld_hard_rebuild.attempt_1_5_check   # Part 3: static proof, heuristic test, calls per attempt
python -m unittest scripts.blocksworld_hard_rebuild.test_rebuild_offline
```

Files: `manifest.json` (hashes of the notebook, the copied code and every copied statement, the data, the sample and the recovered code), `runs/<pass>/<condition>.jsonl` (one record per problem, append-only; `conditions.jsonl` per pass), `csv/<pass>/` (the CSV that `run_tos` itself wrote), `summary.csv`, `aggregate.json`, `environment.json`. `evaluate` reuses every complete saved condition whose manifest hash matches and stops on a mismatch; the resume unit is one condition because `run_tos`'s skip rule spans a whole condition.
