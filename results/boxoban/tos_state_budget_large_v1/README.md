# Boxoban ToS large state-budget follow-up (1M and 3M states)

This directory is separate from the [100k baseline](../tos_seeded_v1/README.md) and the [500k follow-up](../tos_state_budget_500k_v1/README.md); both are read only. It reuses the same frozen 60 boards (same order and board hashes) and the same four saved component sets (reference, seed_11, seed_22, seed_33). It makes **no Azure calls**: every search is local BFS, one at a time.

## What changed

- Discovered-state cap: 1,000,000 (`budget_1000k/`) and 3,000,000 (`budget_3000k/`), each with its own `manifest.json` and `runs/<implementation>.jsonl`.
- Wall time per search: **900 s** (was 30 s at 100k and 500k).
- Worker process memory cap (Windows Job Object): **8 GiB** (was 1 GiB). Rule: 8 GiB, or 50% of physical RAM if that is smaller; this machine has 31.82 GiB.
- Search, components, action order, validation and boards are unchanged. No retries.

Machine: 13th Gen Intel(R) Core(TM) i5-13400F, 10 cores / 16 threads, 31.82 GiB RAM, Windows-11-10.0.26300-SP0, Python 3.12.10 ([`environment.json`](environment.json)). Times in this README are from this machine.

## Commands

```powershell
python -m scripts.boxoban_tos.state_budget_large prepare      # offline hash/config verification
python -m scripts.boxoban_tos.state_budget_large evaluate     # local 2 x 240 searches, 1M then 3M; saved outcomes reused
python -m scripts.boxoban_tos.state_budget_large validate     # independent replay of saved solutions
python -m scripts.boxoban_tos.state_budget_large_summary      # saved-only tables, figure and this README
```

Or use cells J–L in [the notebook](../../../notebooks/04_boxoban_tos_extension.ipynb).

## Results (solved / 60, independently replayed)

| Implementation | 100k | 500k | 1M | 3M |
| --- | ---: | ---: | ---: | ---: |
| reference | 13 | 38 | 49 | 60 |
| seed_11 | 13 | 38 | 49 | 60 |
| seed_22 | 13 | 38 | 49 | 60 |
| seed_33 | 13 | 38 | 49 | 60 |

| Reference, by budget | Unfiltered /20 | Medium /20 | Hard /20 | State-limited | Time-limited | Memory-limited | Errors | Summed search s | Max worker wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100k | 3 | 6 | 4 | 47 | 0 | 0 | 0 | 63.5 | 1.5 |
| 500k | 9 | 14 | 15 | 22 | 0 | 0 | 0 | 241.7 | 7.7 |
| 1M | 13 | 17 | 19 | 11 | 0 | 0 | 0 | 503.7 | 29.6 |
| 3M | 20 | 20 | 20 | 0 | 0 | 0 | 0 | 500.6 | 40.1 |

Generated seeds vs reference at 1M and 3M (status, discovered/expanded counts, solution length, plan): **identical on all 60 boards for all three seeds**.
Independently replayed valid solutions: 1M **196**, 3M **240** (over 4 x 60 searches each).
Hardest solved board: `hard/all/001.txt:660` (hard), 2,498,917 discovered states (first solved at 3M).

Files: `budget_sweep.csv`, `paired_puzzles_large.csv`, `reference_vs_generated_large.csv`, `aggregate.json`, `environment.json`, `success_by_budget_large.png`. A state limit means unresolved at that budget, not unsolvable.
