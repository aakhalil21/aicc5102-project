# Repair report, 2026-11-25: final code ZIP preparation

Done with Claude Code. No API calls were made: `RUN_PAID` and `RERUN_LOCAL` stayed `False`, no notebook was executed, and no number was changed anywhere. No file under `results/` was edited or regenerated, except `results/INDEX.md` (wording and labels only, task 3) and the duplicate-folder removal in task 2.

## 1. README.md

- Added a block under the title with the team (names, student IDs), course, section, instructor and the reproduced paper (Katz, Kokel, Srinivas and Sohrabi, NeurIPS 2024, arXiv 2404.11833).
- Fixed the intro: "two extensions (Boxoban and SATLIB)" is now a list of the five extensions (crossword candidate removal, Game of 24 numerical precision, Boxoban, SATLIB with BFS/DFS/DPLL/CDCL, hard BlocksWorld with 100 problems and 4–20 blocks).
- Replaced the "Who did what" table with the contribution text from the paper's Contributions section, plus "All members reviewed results and the paper."
- Added the section "Commands to reproduce the paper's numbers (offline, no API key)" right after Setup. It has one `jupyter nbconvert --to notebook --execute <nb> --output-dir _replay --ExecutePreprocessor.timeout=1800` line per notebook (all except `00_test_azure_api.ipynb`), plus `python scripts/verify_datasets.py` and `python scripts/rebuild_blocksworld_summary.py`, and a table that maps each notebook to Table 1, Table 2, Section 4.2, Table 3 or Appendix B.
  - **Check:** the paper draft is not in the repo, so the mapping was inferred from what each notebook runs. The Appendix B entries (seeded/paper-prompt ToS runs in notebook 01, the reachable-state soundness check in notebook 03) are the least certain and should be checked against the paper.
- Replaced the "not in Git yet / until Haleema pushes them" wording (in the `%%needs_saved` bullet and in the "Notebook order" table) with: the hard-set per-problem result files are not included; its numbers come from the saved outputs of the executed notebook, and the `%%needs_saved` cells are skipped with a message.
- AI use: added Codex (used by Awwab for code changes from written specifications, with the diffs reviewed), Claude (used to review the repository and draft the paper text, tables and figures from our saved result files, with every number checked against those files), and a pointer to this report.

## .gitignore

- Added `_replay/` (output folder of the replay commands).

## 2. Duplicate folder `results/blocksworld 1/`

**Not removed. Nothing was moved or deleted.** The rule was to remove the folder only if every shared file is byte-identical, and 18 are not.

Recursive SHA-256 comparison of `results/blocksworld/` and `results/blocksworld 1/` (working-tree bytes):

- `results/blocksworld/`: 21,142 files; `results/blocksworld 1/`: 21,149 files; shared: 21,142.
- Shared files with a different SHA-256: **18**. Each one is the same after CRLF -> LF normalisation (**line endings only**; the copy has LF, the original has CRLF in this checkout):
  `comparison_by_plan_length.csv`, `comparison_per_problem.csv`, `run_settings.jsonl`, `tos_summary.csv`, `fresh_tos/attempt_0{1,2,3}/{conversation.json, goal_final.py, successor_final.py}`, `mock/{comparison_by_plan_length.csv, comparison_per_problem.csv, comparison_summary.csv, report_tables.md, run_settings.jsonl}`.
- Only in the copy (7 files): `comparison_summary.csv`, `report_tables.md`, `plots/{by_plan_length, cost, per_problem, plan_length, valid_rate}.png`.
- Only in the original: none.
- The copy is tracked by Git (all 21,149 files, last added in commit `07438ce5f` "blocks csv", 2026-11-25).

Decision for the team: the content matches apart from line endings, so removing the copy looks safe. If you agree, run:

```
mkdir -p archive/blocksworld_duplicate_2026-11-25
git mv "results/blocksworld 1/comparison_summary.csv" "results/blocksworld 1/report_tables.md" "results/blocksworld 1/plots" archive/blocksworld_duplicate_2026-11-25/
git rm -r "results/blocksworld 1"
```

## 3. results/INDEX.md

- Heading "BlocksWorld hard set (100 problems, 4–20 blocks) — preliminary" is now without "— preliminary".
- The paragraph "The result files ... are not in the repo yet ... become final only when ..." is replaced with the same neutral sentence as in the README.
- In the hard-set table header, "Result folder (when pushed)" is now "Result folder (not included)" and "Headline number (preliminary)" is now "Headline number". No numbers or rows were changed.
- All six RAP rows (PrOntoQA RAP-MCTS runs 1–2, BlocksWorld RAP runs 1–2, hard-set RAP runs 0–1 and run 2) are now labelled "adapted (our own adaptation, no token probabilities)". They were already "adapted"; only the explanation was added.
- Left as is (not in scope, flag only): the hard-set RAP run 2 row still says "exact count when the checkpoint is pushed", and the "RAP run 2 note (2026-11-21)" paragraph under BlocksWorld still says "until her new cache files ... are in the repo". Both contain or concern reported numbers, so they were not reworded.

## 4. notebooks/02_maryam_prontoqa.ipynb (extra request)

Two markdown cells still named ToT, but this notebook compares ToS, CoT and RAP with MCTS:

- cell 11: "Use the same problem IDs for ToS, ToT and CoT." -> "... for ToS, RAP-MCTS and CoT."
- cell 76: "### Select 100 fixed questions for CoT and ToT" -> "... for CoT and RAP-MCTS"

Edited as a byte-level text replace (CRLF formatting and cell outputs unchanged); code cells were not touched.
