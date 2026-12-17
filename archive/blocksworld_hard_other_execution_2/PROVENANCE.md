# Hard BlocksWorld: other execution 2 (published functions, BFS and GBFS)

Moved here on 2026-12-17 from `results/blocksworld_hard 2/` during the repository clean-up (`reports/REPOSITORY_CLEANUP.md`). The file contents are unchanged (SHA-256 list below).

**This is not the paper's run.** The paper's published-function GBFS result (77, 83, 83, 78, 83; mean 80.8) comes from the saved outputs of `notebooks/04_haleema_blocksworld_hard100.ipynb`. See `results/blocksworld_hard/PROVENANCE.md` for all executions of this set.

## What it is

- The paper's five published successor/goal pairs on the same 100 hard problems (seed 2026; `sample_100.json` is byte-identical to `results/blocksworld_hard/sample_100.json`), with BFS and with GBFS (goal-count heuristic). There are no model calls in this execution (`settings_table.md`: 0 logged runs).
- BFS: 25/100 for each pair. **GBFS: 73, 80, 81, 77, 80 (mean 78.2).** Every GBFS miss is `TIME_LIMIT`; no plan is invalid.
- `reference_100.json` holds time-limited A* reference plans for the sample (54 proven optimal, against 56 in `results/blocksworld_hard/`). Both A* runs are cut by the same wall-clock limit, so the counts differ between executions.

## Where it came from

- `git log --follow -- "results/blocksworld_hard 2"`: a single commit, `14e91d5b9`, 2026-12-03 07:13 +0300, author `haleemasadiakk-stack` (Haleema), message "blocksworld results". The same commit added `results/blocksworld 2/` and `results/blocksworld 1 2/` (exact copies, removed on 2026-12-17), the second-execution files in `results/blocksworld_hard/` and `notebooks/04_haleema_blocksworld 1_hard100.ipynb` (now in `archive/haleema_2026-12-01_second_execution/`).
- No notebook output, report or script refers to this folder or to its numbers. The machine and date of the searches are not recorded in the files.
- The paper says that CSVs from two other executions "are kept separately": this folder is one of them; the other is the second execution in `results/blocksworld_hard/`.

## What was not moved

The folder also held `domain_bw.pddl` and `ground_truth/` (850 files). All 851 were byte-identical (SHA-256) to `data/blocksworld_hard/` and to `results/blocksworld_hard/`, and nothing referred to them, so they were removed as exact duplicates. The backup made before the clean-up keeps the full original folder.

## SHA-256 of the files in this folder

```
21fe2f171e9bc12fafa165203060ce5e23756b8d78c5252b5a4972d015bcbdc2  comparison_by_blocks.csv
825380236d6777df136285db844464b388dc00c02e3adfcb0cfc9e4c147728e4  comparison_per_problem.csv
61c3fe638ffce511269bea138d1782b629c68b775e0c866933258d974c8b99ed  comparison_summary.csv
cb984137f6a7d96490f5e19a8225ebf2b4967e540220a3dffb5ee47c0658526b  plots/plan_length.png
531c4a452ce3bc8f685cf0935ab2283c2fdf92fd1d4c2744d115b1d2cbb842d8  plots/valid_by_blocks.png
f8585074541b06612d75e556e869441bb142ce94776944e14830cfadc16b502e  plots/valid_rate.png
fa4d552b345d0536ecf22a0ab8317d896fd2bc232327c0625752c22661d0537e  reference_100.json
39287d9ec1e16c415c54a04e67590819beb44c041684c9e6184f99b8189a17f4  report_tables.md
cb413aeb0a1a3c84dda2b33853787cd5a784ccdb86ea7b693e5d1b8fed2e73e9  sample_100.json
e1417fabf64b4c5dd3a06f141024bc6316636ab8467becb003cbade586f93175  settings_table.md
b827727fa94456bf461bcf254a69e1df44dcbb744d516c129f7ad05fca4d3081  tos_run1_bfs_results.csv
cd2b04d4163edb85abbb0352cbf5be5fe48aeceb3352e5300b20cdde21d34231  tos_run1_gbfs_results.csv
a4e85d558b1d2ffaceb75ea61b1d03a09b66eb48732fce663561db1fc37ced7e  tos_run2_bfs_results.csv
54405140a589a3c833ba4637fefa543f4fdb091c0552e0bb952092776e2dd23c  tos_run2_gbfs_results.csv
5d1fa8ce17d21eb33e049eb8fb7080856ad90992c453c2a8a36a59ad7efbda9d  tos_run3_bfs_results.csv
ed6b77fede89e82fc2169b9093e2bbe4ece54d33ae99a91fbc2ad28dcda77317  tos_run3_gbfs_results.csv
ef59550d46a99ecdec0d1f4934bde61a82ed622d85ac5498be4436fd611fe4c2  tos_run4_bfs_results.csv
2e692933393921c22302669f86442e0f85362d2e8bc297df453bcdfefba786da  tos_run4_gbfs_results.csv
189201c5a36e96ed7d1c812849e9dabf0dd8f32c12e97bd489e82721e2c599dd  tos_run5_bfs_results.csv
1624dc4a9e072b3c725a0e1002b265cd10a41650f8d2c14946e20c3480df84c7  tos_run5_gbfs_results.csv
```
