# Provenance of `results/blocksworld_hard/` (hard BlocksWorld, 100 problems)

Written 2026-12-17 during the repository clean-up (`reports/REPOSITORY_CLEANUP.md`). No file in this folder was changed; this note only says where each file comes from.

## Short version

- **The paper's published-function GBFS result (77, 83, 83, 78, 83; mean 80.8) is not in the CSVs of this folder.** It comes from the saved outputs of `notebooks/04_haleema_blocksworld_hard100.ipynb`: cell 38 runs runs 1–3 (77, 83, 83) and the "reusing" lines of cell 67 give runs 4–5 (78, 83). The per-problem CSVs that match those outputs were never committed. They are not in Git history either (the old `results/blocksworld_hard.zip`, commit `c518800a1`, held only the inputs listed below).
- **The `tos_run*_gbfs_results.csv` files here come from a second execution**: GBFS 77, 83, 83, **80, 80** (mean **80.6**). If you recompute from these CSVs you get 80.6. That is expected and is not an error in the paper.
- All other hard-set numbers that come from the API (CoT 4-shot, CoT zero-shot, CoT with dataset text, RAP) are **notebook outputs only**. Their per-problem CSVs are not in the repository.

## Which files belong to which execution

| Files | Origin | Used by |
| --- | --- | --- |
| `domain_bw.pddl`, `ground_truth/` (850 files), `prompts.json`, `manifest_sha256.json` | Inputs. Committed 2026-11-25 (`822f24d19`, "results blocks"). Byte-identical to `data/blocksworld_hard/` (BLR-850, see `data/SOURCES.json`). | Read by `04_haleema_blocksworld_hard100.ipynb` (data manifest, prompts, ground truth). Keep in place. |
| `tos_run{1..5}_bfs_results.csv`, `tos_run{1..5}_gbfs_results.csv` | **Second execution.** Added 2026-12-03 (`14e91d5b9`, "blocksworld results", Haleema). BFS 25 each; GBFS 77, 83, 83, 80, 80. | Matches the "reusing" lines of cells 36 and 62 of `archive/haleema_2026-12-01_second_execution/04_haleema_blocksworld 1_hard100.ipynb`. The CSVs carry no timestamps, so the date of the searches themselves is not recorded. |
| `comparison_summary.csv`, `comparison_per_problem.csv`, `comparison_by_blocks.csv`, `comparison_old_vs_new.csv`, `paper_comparison_{A,B,C}.csv`, `report_tables.md`, `settings_table.md`, `plots/` | Second execution: tables and plots made from the CSVs above (GBFS 80.6 %). **Not the paper's run.** | — |
| `sample_100.json`, `reference_100.json` | Second execution. `sample_100.json` lists the same 100 IDs (seed 2026) as the rebuild. `reference_100.json` holds time-limited A* reference plans (56 proven optimal). | Guard file of the `%%needs_saved` cells (see below). |
| `run_settings.jsonl` (13 entries, 2026-12-01 02:17–04:28 UTC), `cot0_pilot_results.csv`, `cot4_pilot_results.csv`, `rap_pilot_results.csv`, `tos_ours_codegen_costs.csv`, `tos_ours/attempt_01/` | Second execution, model part. **No call succeeded**: every row has `llm_errors` equal to `llm_calls`, 0 tokens and an empty `model` field (CoT pilots: `FileNotFoundError`). `tos_ours/attempt_01/*_final.py` are empty files for the same reason. Not results, and not API usage. | — |
| `mock/` (2,824 files) | Second execution with `USE_MOCK = True`, the notebook's scripted fake model. **Never results.** | The notebook writes here when `USE_MOCK = True`. Kept. |

## Other executions of the same 100 problems

All misses in every execution are `TIME_LIMIT` or `STATE_LIMIT` (`SEARCH_EXHAUSTED` only for model-written attempts 1 and 5, whose goal test is wrong). No execution produced an invalid plan. The differences come from the wall-clock caps (GBFS 20 s, BFS 30 s per problem), machine load, the Python hash seed (`PYTHONHASHSEED` was random in the original kernel) and successor order. Do not attribute them to hardware alone, and do not pick the highest numbers.

| Execution | Where | Published-function GBFS, runs 1–5 | Mean |
| --- | --- | --- | ---: |
| Paper run (Haleema's macOS laptop, Apple M1) | saved outputs of `notebooks/04_haleema_blocksworld_hard100.ipynb`, cells 38 and 67 | 77, 83, 83, 78, 83 | 80.8 |
| Second execution | this folder; outputs in `archive/haleema_2026-12-01_second_execution/` | 77, 83, 83, 80, 80 | 80.6 |
| Other execution 2 | `archive/blocksworld_hard_other_execution_2/` (see its `PROVENANCE.md`) | 73, 80, 81, 77, 80 | 78.2 |
| Offline rebuild, seed 0 (Awwab's Windows desktop: i5-13400F, 32 GB, Python 3.12.10) | `results/blocksworld_hard_rebuild_v1/` | 71, 78, 74, 72, 78 | 74.6 |
| Same rebuild, time-limited searches re-run with a 600 s cap | `results/blocksworld_hard_rebuild_v1/` | 79, 84, 82, 86, 84 | 83.0 |

The paper states that CSVs from two other executions "are kept separately": these are this folder (second execution) and `archive/blocksworld_hard_other_execution_2/`.

`results/blocksworld_hard_rebuild_v1/README.md` is generated and says the original per-problem files "were lost". It was written on 2026-12-15 (file date on the desktop) from a checkout that did not yet contain the 2026-12-03 commit (merged into `main` on 2026-12-17, `721173af5`). The statement is still true for the **paper's** execution: its per-problem files were never committed. The CSVs that are here now belong to the second execution. The generated README was not edited.

## Effect on an offline replay of the main notebook

The seven `%%needs_saved` cells of `notebooks/04_haleema_blocksworld_hard100.ipynb` run only if their guard file exists (`reference_100.json`, `run_settings.jsonl`). Before 2026-12-03 these files were missing, so a replay skipped the cells. Now they exist, so a replay runs them on the **second-execution** CSVs. It writes its tables to `results/_derived/blocksworld_hard/notebook/` (never into this folder, which is read-only offline) and shows GBFS 80.6 there. The notebook's own saved outputs in `notebooks/` still show the paper's 80.8. The CoT and RAP per-problem CSVs are not in this folder, so those cells have less to read than in the original run. We did not run the notebook during the clean-up (no notebook was executed), so how each of these cells behaves on a replay has not been checked.
