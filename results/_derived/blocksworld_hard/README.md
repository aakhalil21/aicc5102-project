# Derived files for the hard BlocksWorld set

## GBFS expansion comparison

- `gbfs_expansion_compare.csv`: one row per problem that all five ToS attempts solved with GBFS (status `GOAL_FOUND` and a valid plan). Columns: problem ID, number of blocks, states expanded by attempts 1–5.
- `gbfs_expansion_compare.json`: the problem IDs and count, total and mean expansions per attempt, the denominator (mean of the attempt 2–4 totals), the two ratios, and the source files with their SHA-256.

Attempts 1 and 5 are the runs after the post-hoc goal-test repair (`results/blocksworld_hard_goal_repair_v1/runs/`). Attempts 2–4 are the offline rebuild, seed 0 (`results/blocksworld_hard_rebuild_v1/runs/main_seed0/`). Result: 83 common problems. Attempts 1 and 5 expanded 36.7 and 104.3 times as many states as the mean of attempts 2–4 (154,260 and 438,767 against 4,208).

The script only reads the saved run files. It runs no search and makes no API calls. To regenerate and test:

```powershell
python -m scripts.blocksworld_hard_rebuild.expansion_compare
python -m unittest scripts.blocksworld_hard_rebuild.test_expansion_compare_offline
```
