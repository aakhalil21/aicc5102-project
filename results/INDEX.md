# Results index

One row per experiment. Every number comes from the saved files in `results/` (or the report linked in the folder). Nothing here was re-run with the API.

**Labels**

- **exact reproduction**: the paper's own published code or functions, run unchanged (only our runner/validator around them).
- **adapted**: our own run of a method from a paper (our model GPT-6 Luna, our prompts or our implementation). Not the paper's exact setup.
- **extension**: a new experiment that is not in the ToS paper.
- **post-hoc repair**: a fix of a first run's generated code, made after we saw it fail. The first-run result stays the reported number. The repair is a diagnostic, not a held-out evaluation.

We never put exact and adapted numbers in the same row. "Notebook" means the cell section in that notebook replays the saved result with `RUN_PAID = False`.

## Game of 24

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| Game24 | Published ToS functions, runs 1–5 | exact reproduction | `game24/tos_run{1..5}_all1362.csv`, `game24/tos_published_variants_summary.csv` | 1362/1362, 1362/1362, 1361/1362, 1361/1362, 1361/1362 valid (ID 1350 missed by runs 3–5, float rounding) | `01_awwab_game24_crosswords.ipynb` |
| Game24 | Fresh ToS (GPT-6 Luna), attempts 1–5 | adapted | `game24/fresh_tos/` | 1362/1362 valid for each attempt; 100/100 each on comparison IDs 901–1000 | `01_awwab_game24_crosswords.ipynb` |
| Game24 | Seeded ToS, seeds 11/22/33 | adapted | `game24/tos_seeded_v1/` | 1362/1362 valid for each seed | `01_awwab_game24_crosswords.ipynb`, `scripts/seeded_tos_runner.py show game24` |
| Game24 | CoT, single sample, audited | adapted | `game24/cot/comparison_tot100_v1/`, `game24/comparison_901_1000/method_comparison.csv` | 96/100 valid top answer (IDs 901–1000) | `01_awwab_game24_crosswords.ipynb` (raw responses need the local archive) |
| Game24 | ToT, pinned original code (v5 Azure boundary) | adapted (original code; temperature and token cap removed because Azure rejected them) | `game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/` | 0/100 valid (94 completed, 6 operational failures); see `reports/game24_tot_v5_offline_diagnosis.md` | `01_awwab_game24_crosswords.ipynb` |
| Game24 | ToT, adapted runner, initial | adapted | `game24/tot/comparison_tot100_v2/` | 84/100 valid top answer | `01_awwab_game24_crosswords.ipynb` (raw responses need the local archive) |
| Game24 | ToT, adapted runner, after one recovery pass | adapted | `game24/tot/comparison_tot100_recovery_v1/` | 94/100 valid top answer | `01_awwab_game24_crosswords.ipynb` |
| Game24 | Numerical precision (published run 5 functions) | extension | `game24/extension/numerical_precision_run5_v1/` | float exact 1361/1362; float tolerance 1362/1362; rational exact 1362/1362 | `01_awwab_game24_crosswords.ipynb`, `scripts/game24_precision_extension.py` |

## Mini Crosswords (20 puzzles, IDs 0–19)

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| Crosswords | Fresh ToS (GPT-6 Luna, candidate-list prompt), attempts 1–5 | adapted | `crosswords/fresh_tos/` | 20/20 exact boards for each attempt | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | Paper-prompt ToS (Appendix B.2 prompts, GPT-6 Luna), attempts 1–5 | adapted (paper prompts, different model) | `crosswords/tos_paper_reproduction_v1/attempt_0{1..5}/` | 20/20 exact boards for each attempt | `01_awwab_game24_crosswords.ipynb`, `scripts/crossword_tos_paper/` |
| Crosswords | Attempt 5 feedback revision (one extra request) | adapted | `crosswords/tos_paper_reproduction_v1/attempt_05_feedback_revision_01/` (original attempt 5 is kept separately in `attempt_05/`) | corrected successor: 20/20 exact boards; original attempt 5 also 20/20 (its defect was in intermediate successor legality) | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | Seeded ToS, seeds 11/22/33 | adapted | `crosswords/tos_seeded_v1/` | 20/20 valid for each seed (seed 22 failed the semantic check but still solved 20/20) | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | CoT, shared candidates | adapted | `crosswords/cot/shared_candidates_v1/` | 20/20 exact boards | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | ToT, adapted beam search | adapted | `crosswords/tot/shared_beam_v1/` | 19/20 exact boards | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | ToT, pinned original-code DFS | adapted (original code, Azure boundary) | `crosswords/tot/upstream_dfs_reproduction_v1/` | batch not run: the ID 0 pilot was blocked by the systematic-format gate | `01_awwab_game24_crosswords.ipynb` |
| Crosswords | ToT, original-code DFS with value-format adaptation | adapted | `crosswords/tot/upstream_dfs_value_format_v1/`, `..._recovery_v1/` | initial 6/20 exact boards (10 completed); after recovery 7/20 (12 completed) | `01_awwab_game24_crosswords.ipynb` (needs the local archive) |
| Crosswords | Candidate removal: original / control / missing answer | extension | `crosswords/extension/candidate_removal_v1/` | ToS (each of 5): 20/20, 20/20, 0/20 (all `SEARCH_EXHAUSTED`); CoT: 20/20, 20/20, 0/20 (partial boards + no-solution claims); adapted ToT: 19/20, 20/20, 0/20 | `01_awwab_game24_crosswords.ipynb` |

## PrOntoQA

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| PrOntoQA | Published GPT-4 ToS functions, runs 1–5 | exact reproduction | `prontoqa/tos_published_gpt4/run0{1..5}/` | 4000/4000 correct for each run | `02_maryam_prontoqa_tos.ipynb` |
| PrOntoQA | Fresh ToS (GPT-6 Luna), attempts 1–5 | adapted | `prontoqa/tos_attempt0{1..5}_all4000.csv`, `prontoqa/tos_gpt6_same_bfs/` | 4000/4000 correct for each attempt (own BFS and the shared BFS) | `02_maryam_prontoqa_tos.ipynb` |
| PrOntoQA | Structured CoT, set A, runs 1–3 | adapted | `prontoqa/cot_comparison_seed42*/` | answers 100/100 each run; valid proofs 88, 88, 88 /100 | `02_maryam_prontoqa_cot.ipynb` |
| PrOntoQA | Structured CoT, set B, runs 1–3 | adapted | `prontoqa/cot_additional_set_b*/` | answers 100/100 each run; valid proofs 89, 89, 90 /100 | `02_maryam_prontoqa_cot.ipynb` |
| PrOntoQA | Structured CoT, set C, runs 1–3 | adapted | `prontoqa/cot_additional_set_c*/` | answers 100/100 each run; valid proofs 94, 93, 93 /100 | `02_maryam_prontoqa_cot.ipynb` |
| PrOntoQA | RAP-MCTS v2, set A, run 1 | adapted (our own adaptation, no token probabilities) | `prontoqa/rap_mcts_set_a_run01/` | 93/100 correct (93 valid proofs) | `02_maryam_prontoqa.ipynb` |
| PrOntoQA | RAP-MCTS v2, set A, run 2 | adapted (our own adaptation, no token probabilities) | `prontoqa/rap_mcts_set_a_run02/` | 97/100 correct (97 valid proofs) | `02_maryam_prontoqa.ipynb` |

## BlocksWorld (502 problems)

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| BlocksWorld | Published ToS functions, runs 1–5 | exact reproduction | `blocksworld/tos_run{1..5}_all502.csv` | 502/502 valid for each run | `03_haleema_blocksworld_completed_v6.ipynb` |
| BlocksWorld | Reachable-state soundness check of the published successors | exact reproduction (check) | saved notebook output (cross-check cell) | 0 unsound, 0 missing transitions for runs 1–5 over 991 (objects, state) pairs; 125 / 866 reachable states for 4 / 5 blocks (as in the paper) | `03_haleema_blocksworld_completed_v6.ipynb` |
| BlocksWorld | Fresh ToS (GPT-6 Luna), attempts 1–3 | adapted | `blocksworld/tos_fresh0{1,2,3}_all502.csv`, `blocksworld/fresh_tos/` | per attempt (not a mean): 502/502, 0/502, 502/502 (attempt 2 goal test `state == goal_state` is wrong; see `_derived/blocksworld/fresh_goal_check.csv`) | `03_haleema_blocksworld_completed_v6.ipynb`, `scripts/check_blocksworld_fresh_goal.py` |
| BlocksWorld | Fresh ToS attempt 2: goal unit test + one feedback message on the goal test, continuing its saved conversation (successor unchanged), 1 paid call; BFS on all 502, seed 0. The repair unit tests used states from the evaluated 502 problems, so this is a diagnostic, not a held-out evaluation | Post-hoc repair (goal test, 502 set) | `blocksworld_goal_repair_502_v1/` | 502/502 valid, 502/502 shortest (originally 0/502; attempts 1 and 3: 502/502) | `python -m scripts.blocksworld_goal_repair_502.repair summary` |
| BlocksWorld | CoT zero-shot, repeats 1–3 | adapted | `blocksworld/cot0_s{0,1,2}_results.csv` | 485, 482, 486 /502 (mean 484.33, sample SD 2.08) | `03_haleema_blocksworld_completed_v6.ipynb`, `scripts/rebuild_blocksworld_summary.py` |
| BlocksWorld | CoT 4-shot, repeats 1–3 | adapted | `blocksworld/cot4_s{0,1,2}_results.csv` | 490, 486, 486 /502 (mean 487.33, sample SD 2.31) | same |
| BlocksWorld | RAP, run 1 (complete) | adapted (our own adaptation, no token probabilities) | `blocksworld/rap_s0_results.csv` | 435/502 | same |
| BlocksWorld | RAP, run 2 (partial, stopped by keyboard interrupt) | adapted (our own adaptation, no token probabilities) | `blocksworld/rap_s1/` (cache only), `_derived/blocksworld/rap_run2_*` | 283/325 on the 325 problems it finished (found by `scripts/replay_blocksworld_rap.py`); on the same 325 IDs: published ToS 325, RAP run 1 284, CoT0 318/317/317, CoT4 315/313/316 | `scripts/replay_blocksworld_rap.py`, `scripts/rebuild_blocksworld_summary.py` |

API use note: the RAP run 1 CSV counts 20,464 calls and 10.03M tokens, but these include repeated prompts served from the cache. There are 10,205 unique saved responses with 5.75M tokens (`_derived/blocksworld_usage_audit.csv`). The notebook now labels the CSV numbers "method calls (incl. cache reuse)" and shows the paid responses next to them.

RAP run 2 note (2026-11-21): Haleema's v6 notebook shows that RAP run 2 was resumed with paid calls **after** the repair (`349 problems already done (checkpoint), 153 to go`, then at least `[360/502]` before another stop). Her laptop has 6,923 `rap_s1` cache files; the repo has 6,238. Until her new cache files and `checkpoints/rap_s1.jsonl` are in the repo, **283/325 stays the reported number** (it is also the number in the paper and slides). See `REPAIR_REPORT_2026-11-21.md`.

## BlocksWorld hard set (100 problems, 4–20 blocks)

Data: `data/blocksworld_hard/` (850 problems, 50 per size; checked by `scripts/verify_datasets.py`; source: BLR-850 on Zenodo, BlocksWorld part, cited as v2, DOI 10.5281/zenodo.23014070, byte-identical to v1, CC BY 4.0). Sample: 100 problems, seed 2026. Notebook: `04_haleema_blocksworld_hard100.ipynb`.

The original hard-set per-problem result files were not kept. The original numbers come from the saved outputs of the executed notebook, and the `%%needs_saved` cells are skipped with a message. The ToS search runs (not the paid CoT and RAP runs) were rebuilt offline in `blocksworld_hard_rebuild_v1/` from the generated code printed in the notebook.

Only **ToS-paper BFS** is close to the paper. Every other row is **adapted** (GBFS, the LLM heuristic, the new CoT examples, and the RAP time cap, depth, token limit and reasoning effort are ours).

| Domain | Run | Label | Result folder (not included) | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| BW hard | Published ToS functions + BFS, runs 1–5 (= the 5 published function pairs, not 5 repeats) | exact reproduction | `blocksworld_hard/tos_run{1..5}_bfs_results.csv` | 25/100 for each run; nothing above 8 blocks solved | `04_haleema_blocksworld_hard100.ipynb` |
| BW hard | Published ToS functions + GBFS (goal-count heuristic), runs 1–5 | adapted (GBFS is our extension) | `blocksworld_hard/tos_run{1..5}_gbfs_results.csv` | 77, 83, 83, 78, 83 /100 | same |
| BW hard | ToS with our model (successor, goal test, heuristic), attempts 1–5, BFS | adapted | `blocksworld_hard/tos_ours0{1..5}_bfs_results.csv` | per attempt: 0, 25, 25, 25, 0 /100 | same |
| BW hard | Same, GBFS with the LLM heuristic | adapted | `blocksworld_hard/tos_ours0{1..5}_gbfs_results.csv` | per attempt: 0, 100, 100, 100, 0 /100. Attempts 1 and 5 use `state == goal_state` (`_derived/blocksworld_hard/ours_goal_check.csv`) | same, `scripts/check_blocksworld_hard_ours_goal.py` |
| BW hard | Offline rebuild (no API) of published ToS functions + BFS, runs 1–5: same code, sample and limits; seed 0 for runs 1–5, seeds 1–2 for runs 2–5 | exact reproduction | `blocksworld_hard_rebuild_v1/` (included) | 25/100 for each run on every seed (paper 25/100 each) | `python -m scripts.blocksworld_hard_rebuild.rebuild summary` |
| BW hard | Offline rebuild (no API) of published ToS functions + GBFS (goal count) and of ToS with our model, attempts 1–5, BFS and GBFS: same code, sample and limits; seed 0 for all, seeds 1–2 for pairs 2–5 and attempts 2–4 | adapted | `blocksworld_hard_rebuild_v1/` (included) | Ours BFS 0, 25, 25, 25, 0 and ours GBFS 0, 100, 100, 100, 0 on every seed (= paper). Published GBFS is lower: seed 0 71, 78, 74, 72, 78 (paper 77, 83, 83, 78, 83). Every miss stopped at the 20 s time cap; with the cap raised to 600 s, seed 0 gives 79, 84, 82, 86, 84 | same |
| BW hard | ToS with our model, attempts 1 and 5: goal unit test + model feedback on the goal test only (successor and heuristic unchanged), 2 paid calls; BFS and GBFS, seed 0. The repair unit tests used states from the evaluated 100 problems, so this is a diagnostic, not a held-out evaluation | Post-hoc repair (goal test) | `blocksworld_hard_goal_repair_v1/` (included) | BFS 25/100 and 25/100, GBFS 86/100 and 95/100 (originally 0/100 for all four; attempts 2–4: BFS 25, GBFS 100). Every GBFS miss stopped at the 20 s time cap | `python -m scripts.blocksworld_hard_rebuild.goal_repair summary` |
| BW hard | CoT zero-shot, runs 1–5 | adapted | `blocksworld_hard/cot0_s{0..4}_results.csv` | 87, 90, 81, 85, 87 /100 | same |
| BW hard | CoT 4-shot (new examples, blocks u–z), runs 1–5 | adapted | `blocksworld_hard/cot4_s{0..4}_results.csv` | 93, 92, 89, 91, 92 /100 | same |
| BW hard | CoT zero-shot, dataset text (colour names), runs 1–5 | adapted | `blocksworld_hard/cotnl_s{0..4}_results.csv` | 88, 80, 85, 72, 81 /100 | same |
| BW hard | RAP, runs 0 and 1 (complete) | adapted (our own adaptation, no token probabilities) | `blocksworld_hard/rap_s{0,1}_results.csv` | 30/100, 31/100 (many failures stop at the 1,200 s cap) | same |
| BW hard | RAP, run 2 (partial, stopped by keyboard interrupt) | adapted (our own adaptation, no token probabilities) | `blocksworld_hard/checkpoints/rap_s2.jsonl` | not counted as a run; about 30 problems finished (exact count when the checkpoint is pushed) | same |

## Boxoban (extension, 60 held-out boards)

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| Boxoban | ToS, reference + seeds 11/22/33, 100,000-state limit | extension | `boxoban/tos_seeded_v1/` | 13/60 valid for each implementation (47 stopped by the state limit) | `04_boxoban_tos_extension.ipynb` |
| Boxoban | Same boards, 500,000-state limit | extension | `boxoban/tos_state_budget_500k_v1/` | 38/60 valid for each implementation (13 solved at both, 25 newly solved, 22 still limited) | `04_boxoban_tos_extension.ipynb` |
| Boxoban | Same boards, 1,000,000 and 3,000,000-state limits (900 s, 8 GiB per search) | Extension | `boxoban/tos_state_budget_large_v1/` | 49/60 at 1M and 60/60 at 3M valid for each implementation (no time/memory limits; seeds identical to reference); hardest board 2,498,917 discovered states | `04_boxoban_tos_extension.ipynb` (cells J–L) |

## SATLIB (extension, 100 instances)

| Domain | Run | Label | Result folder | Headline number | Replay |
| --- | --- | --- | --- | --- | --- |
| SATLIB | ToS BFS, attempts 1–5 (10,000 expansions) | extension | `satlib_tos/tos_attempt0{1..5}_evaluation100.json` | correct 47, 47, 47, 59, 47 /100 (no wrong answers; the rest unknown) | `02_maryam_satlib_tos.ipynb` |
| SATLIB | DFS with attempt 4 functions (10,000 expansions) | extension | `satlib_tos/tos_attempt04_dfs_evaluation100.json` | 61/100 correct, 39 unknown | `02_maryam_satlib_tos.ipynb` |
| SATLIB | DFS, 25,000 expansions / 40 s | extension | `satlib_tos/tos_attempt04_dfs_evaluation100_25000_40s.json` | 62/100 correct, 38 unknown | `02_maryam_satlib_tos.ipynb` |
| SATLIB | DPLL, 25,000 / 40 s | extension | `satlib_tos/tos_attempt04_dpll_evaluation100_25000_40s.json` | 87/100 correct, 13 unknown | `02_maryam_satlib_tos.ipynb` |
| SATLIB | CDCL, 25,000 / 40 s | extension | `satlib_tos/tos_attempt04_cdcl_evaluation100_25000_40s.json` | 98/100 correct, 2 unknown (time limit) | `02_maryam_satlib_tos.ipynb` |

"Needs the local archive" means some raw API logs for that run are kept out of Git (see `.gitignore`); the summary files are in Git, but the cells that re-read every raw reply are skipped on a fresh clone.
