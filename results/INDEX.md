# Results index

One row per experiment arm. This is the **single results index** of the repository. Every number comes from the saved files in `results/`, or, where the row says **notebook outputs only**, from the saved outputs of the named notebook. Nothing here was re-run with the API. Last checked against the saved files on 2026-12-17 (`reports/REPOSITORY_CLEANUP.md`).

**Labels** (what kind of experiment)

- **exact reproduction**: the paper's own published code or functions, run unchanged (only our runner/validator around them).
- **adapted**: our own run of a method from a paper (our model GPT-6 Luna, our prompts or our implementation). Not the paper's exact setup.
- **extension**: a new experiment that is not in the ToS paper.
- **post-hoc repair**: a fix of a first run's generated code, made after we saw it fail. The first-run result stays the reported number. The repair is a diagnostic, not a held-out evaluation.

We never put exact and adapted numbers in the same row.

**Run type** (how the saved evidence was made)

- **original**: the first run of the arm; the reported number. Per-problem files are in the folder.
- **recovery**: a second pass over problems that failed for operational reasons, kept in its own folder.
- **repaired**: a post-hoc repair (see above).
- **rebuilt**: the same code re-run later offline (verification re-runs, the hard-set rebuild).
- **notebook outputs only**: the number is in a saved notebook output; its per-problem files are not in the repository.

**API column**: "no" = everything is local (published code, or searches over saved generated functions); "replay: no; new: yes" = the number replays offline from saved replies, and only a *new* generation needs paid Azure calls; "+ archive" = replaying every raw reply also needs our local raw-log archive (not in Git, see `.gitignore` and `reports/evidence_archive_handoff.md`); the summary files are in Git.

Paths are relative to `results/` unless they start with another top-level folder.

## Game of 24 (1,362 puzzles; comparison IDs 901–1000)

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Published ToS functions, runs 1–5 | BFS (paper Appendix A) | 5 published GPT-4 pairs | exact reproduction | original | 1362, 1362, 1361, 1361, 1361 /1362 valid (ID 1350 `[3, 3, 8, 8]` missed by runs 3–5: exact float equality in the goal test) | `game24/tos_run{1..5}_all1362.csv`, `game24/tos_published_variants_summary.csv`, `game24/tos_goal_test_diagnostic_1350.csv` | `01_awwab_game24_crosswords.ipynb` | no |
| Fresh ToS, attempts 1–5 | BFS | GPT-6 Luna | adapted | original | 1362/1362 valid for each attempt; 100/100 each on IDs 901–1000 | `game24/fresh_tos/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| Appendix A verification (published and fresh functions) | corrected Appendix A BFS | saved functions above | exact reproduction (published) / adapted (fresh) | rebuilt | published 1362, 1362, 1361, 1361, 1361; fresh 1362 × 5; all ten re-runs match the historical statuses and state counts | `game24/tos_appendix_a_verification_2026_11_02/` | `01_awwab_game24_crosswords.ipynb` | no |
| Seeded ToS, seeds 11/22/33 | BFS | GPT-6 Luna, seeded requests | adapted | original | 1362/1362 valid for each seed | `game24/tos_seeded_v1/`, `game24/seed_compatibility/` | `01_awwab_game24_crosswords.ipynb`, `scripts/seeded_tos_runner.py show game24` | replay: no; new: yes |
| CoT, single sample, audited | none (one call per puzzle) | GPT-6 Luna | adapted | original | 96/100 valid top answer (IDs 901–1000) | `game24/cot/comparison_tot100_v1/`, `game24/comparison_901_1000/method_comparison.csv` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes; + archive (raw replies) |
| ToT, pinned original code (v5 Azure boundary) | ToT BFS (pinned `8050e67`) | GPT-6 Luna | adapted (original code; `temperature` and token cap removed because Azure rejected them) | original | **0/100 valid** (94 completed, 6 operational failures). Zero-score diagnosis: `reports/game24_tot_v5_offline_diagnosis.md`. Earlier boundary attempts v1–v4 are kept as development records in `game24/tot/upstream_reproduction_v{1..4}*/` | `game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/` | `01_awwab_game24_crosswords.ipynb`, `scripts/game24_tot_upstream/` | replay: no; new: yes; + archive (full request/result records) |
| ToT, adapted runner, initial | ToT beam search (our runner) | GPT-6 Luna | adapted | original | 84/100 valid top answer | `game24/tot/comparison_tot100_v2/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes; + archive (raw replies) |
| ToT, adapted runner, after one recovery pass | same | GPT-6 Luna | adapted | recovery | 94/100 valid top answer | `game24/tot/comparison_tot100_recovery_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| Numerical precision (published run 5 functions) | BFS | published run 5 pair | extension | original | float exact 1361/1362; float tolerance 1362/1362; rational exact 1362/1362 | `game24/extension/numerical_precision_run5_v1/` | `01_awwab_game24_crosswords.ipynb`, `scripts/game24_precision_extension.py` | no |

## Mini Crosswords (20 puzzles, IDs 0–19)

Clue-only and candidate-list experiments are separate arms and are never merged.

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Data audit | — | — | check | original | 20 puzzles, 10 candidates per clue, all reference answers present; wrong-length and duplicate entries counted | `crosswords/data_audit/data_audit.json` | `01_awwab_game24_crosswords.ipynb` | no |
| Fresh ToS, project prompt (candidate lists), attempts 1–5 | DFS | GPT-6 Luna | adapted | original | 20/20 exact boards for each attempt | `crosswords/fresh_tos/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| Paper-prompt ToS (Appendix B.2 prompts), attempts 1–5 | paper Appendix A DFS | GPT-6 Luna | adapted (paper prompts, different model) | original | 20/20 exact boards for each attempt | `crosswords/tos_paper_reproduction_v1/attempt_0{1..5}/` | `01_awwab_game24_crosswords.ipynb`, `scripts/crossword_tos_paper/` | replay: no; new: yes |
| Attempt 5 successor defect: feedback revision (one extra request) | paper Appendix A DFS | GPT-6 Luna | post-hoc repair | repaired | corrected successor 20/20 exact boards; the original attempt 5 also 20/20 (its defect was in intermediate successor legality, `reports/crossword_tos_attempt5_diagnostic.md`) | `crosswords/tos_paper_reproduction_v1/attempt_05_feedback_revision_01/` (original kept in `attempt_05/`) | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| Seeded ToS, seeds 11/22/33 | DFS | GPT-6 Luna, seeded requests | adapted | original | 20/20 valid for each seed; **seed 22 failed the semantic check** (`changes_filled_letter`, `rejects_valid_one_cell_completion`) but still solved 20/20 | `crosswords/tos_seeded_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| CoT, shared candidates | none | GPT-6 Luna | adapted | original | 20/20 exact boards | `crosswords/cot/shared_candidates_v1/`, `crosswords/comparison_shared_candidates_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| ToT, adapted beam search | ToT beam (our runner) | GPT-6 Luna | adapted | original | 19/20 exact boards | `crosswords/tot/shared_beam_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| ToT, pinned original-code DFS | ToT DFS (pinned `8050e67`) | GPT-6 Luna | adapted (original code, Azure boundary) | original | **batch never started**: the ID 0 pilot was blocked by the systematic-format gate (`reports/crossword_tot_pilot_format_diagnosis.md`) | `crosswords/tot/upstream_dfs_reproduction_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes |
| ToT, original-code DFS with value-format adaptation | ToT DFS | GPT-6 Luna | adapted | original | 6/20 exact boards (10 completed) | `crosswords/tot/upstream_dfs_value_format_v1/` | `01_awwab_game24_crosswords.ipynb` | replay: no; new: yes; + archive |
| Same, recovery | ToT DFS | GPT-6 Luna | adapted | recovery | 7/20 exact boards (12 completed) | `crosswords/tot/upstream_dfs_value_format_recovery_v1/` | `01_awwab_game24_crosswords.ipynb`, `reports/crossword_tot_format_recovery.md` | replay: no; new: yes; + archive |
| Candidate removal: original / control / missing answer | ToS DFS; CoT; adapted ToT | saved fresh ToS functions; GPT-6 Luna | extension | original | ToS (each of 5): 20/20, 20/20, 0/20 (all `SEARCH_EXHAUSTED`); CoT: 20/20, 20/20, 0/20 (partial boards + no-solution claims); adapted ToT: 19/20, 20/20, 0/20 | `crosswords/extension/candidate_removal_v1/` | `01_awwab_game24_crosswords.ipynb` | ToS: no; CoT/ToT replay: no; new: yes |

## PrOntoQA (4,000 examples; comparison sets of 100)

Frozen question selections: set A = `prontoqa/comparison_ids_seed42.json` (seed 42); sets B and C = `prontoqa/cot_additional_sets_seed43.json` (seed 43).

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Published GPT-4 ToS functions, runs 1–5 | BFS | 5 published pairs | exact reproduction | original | 4000/4000 correct for each run | `prontoqa/tos_published_gpt4/run0{1..5}/` | `02_maryam_prontoqa_tos.ipynb` | no |
| Fresh ToS, attempts 1–5 | own BFS and the shared BFS | GPT-6 Luna | adapted | original | 4000/4000 correct for each attempt, with both searches; proofs saved (`*_proofs.json`) | `prontoqa/tos_attempt0{1..5}_all4000.csv`, `prontoqa/tos_generation/`, `prontoqa/tos_gpt6_same_bfs/` | `02_maryam_prontoqa_tos.ipynb` | replay: no; new: yes |
| Structured CoT, set A, runs 1–3 | none | GPT-6 Luna | adapted | original | answers 100/100 each run; valid proofs 88, 88, 88 /100 | `prontoqa/cot_comparison_seed42*/` | `02_maryam_prontoqa_cot.ipynb` | replay: no; new: yes |
| Structured CoT, set B, runs 1–3 | none | GPT-6 Luna | adapted | original | answers 100/100 each run; valid proofs 89, 89, 90 /100 | `prontoqa/cot_additional_set_b*/` | `02_maryam_prontoqa_cot.ipynb` | replay: no; new: yes |
| Structured CoT, set C, runs 1–3 | none | GPT-6 Luna | adapted | original | answers 100/100 each run; valid proofs 94, 93, 93 /100 | `prontoqa/cot_additional_set_c*/` | `02_maryam_prontoqa_cot.ipynb` | replay: no; new: yes |
| CoT pilots | none | GPT-6 Luna | adapted | original | pilot records only (not reported as results) | `prontoqa/cot_pilot/`, `prontoqa/cot_structured_pilot/` | `02_maryam_prontoqa_cot.ipynb` | replay: no; new: yes |
| RAP-MCTS v2, set A, run 1 | MCTS | GPT-6 Luna, our adaptation (no token probabilities) | adapted | original | 93/100 correct (93 valid proofs) | `prontoqa/rap_mcts_set_a_run01/` (frozen code: `prontoqa/rap_mcts_v2_frozen/`; development: `prontoqa/rap_mcts_development/`) | `02_maryam_prontoqa.ipynb` | replay: no; new: yes |
| RAP-MCTS v2, set A, run 2 | MCTS | same | adapted | original | 97/100 correct (97 valid proofs) | `prontoqa/rap_mcts_set_a_run02/` | `02_maryam_prontoqa.ipynb` | replay: no; new: yes |

## BlocksWorld (502 problems)

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Published ToS functions, runs 1–5 | BFS | 5 published pairs | exact reproduction | original | 502/502 valid for each run | `blocksworld/tos_run{1..5}_all502.csv` | `03_haleema_blocksworld_completed_v6.ipynb` | no |
| Reachable-state soundness check of the published successors | exhaustive | 5 published successors | exact reproduction (check) | notebook outputs only | 0 unsound, 0 missing transitions for runs 1–5 over 991 (objects, state) pairs; 125 / 866 reachable states for 4 / 5 blocks (as in the paper) | saved output of the cross-check cell | `03_haleema_blocksworld_completed_v6.ipynb` | no |
| Fresh ToS, attempts 1–3 | BFS | GPT-6 Luna | adapted | original | per attempt (not a mean): 502/502, **0/502**, 502/502 (attempt 2 goal test `state == goal_state` is wrong; `_derived/blocksworld/fresh_goal_check.csv`) | `blocksworld/tos_fresh0{1,2,3}_all502.csv`, `blocksworld/fresh_tos/` | `03_haleema_blocksworld_completed_v6.ipynb`, `scripts/check_blocksworld_fresh_goal.py` | replay: no; new: yes |
| Fresh ToS attempt 2: goal unit test + one feedback message on the goal test, continuing its saved conversation (successor unchanged), 1 paid call; seed 0. The repair unit tests used states from the evaluated 502 problems, so this is a diagnostic, not a held-out evaluation | BFS | GPT-6 Luna | post-hoc repair | repaired | 502/502 valid, 502/502 shortest (originally 0/502; attempts 1 and 3: 502/502) | `blocksworld_goal_repair_502_v1/` | `python -m scripts.blocksworld_goal_repair_502.repair summary` | replay: no; new: yes |
| CoT zero-shot, repeats 1–3 | none | GPT-6 Luna | adapted | original | 485, 482, 486 /502 = **96.5% ± 0.4** (mean 484.33, sample SD 2.08) | `blocksworld/cot0_s{0,1,2}_results.csv` | `03_haleema_blocksworld_completed_v6.ipynb`, `scripts/rebuild_blocksworld_summary.py` | replay: no; new: yes |
| CoT 4-shot, repeats 1–3 | none | GPT-6 Luna | adapted | original | 490, 486, 486 /502 = **97.1% ± 0.5** (mean 487.33, sample SD 2.31) | `blocksworld/cot4_s{0,1,2}_results.csv` | same | replay: no; new: yes |
| RAP, run 1 (complete) | MCTS | GPT-6 Luna, our adaptation (no token probabilities) | adapted | original | **435/502** | `blocksworld/rap_s0_results.csv`, `blocksworld/rap_s0/` | same | replay: no; new: yes |
| RAP, run 2 (partial, stopped by keyboard interrupt) | MCTS | same | adapted | original (incomplete) | 283/325 on the 325 problems it finished (found by `scripts/replay_blocksworld_rap.py`); on the same 325 IDs: published ToS 325, RAP run 1 284, CoT0 318/317/317, CoT4 315/313/316 | `blocksworld/rap_s1/` (cache only), `_derived/blocksworld/rap_run2_*` | `scripts/replay_blocksworld_rap.py`, `scripts/rebuild_blocksworld_summary.py` | no (cache replay) |
| Dry-run ("mock") outputs | — | scripted fake model | — | not results | never reported | `blocksworld/mock/`, `blocksworld/tos_mock_fresh02_all502.csv` | `USE_MOCK = True` in the notebook | no |

**Token accounting (RAP, 502 set).** The RAP run 1 CSV counts 20,464 calls and 10.03M tokens, but these include repeated prompts served from the cache: these meter totals are **not** real usage. The real paid usage is the saved responses: **10,205 unique responses, 5,745,189 tokens, 44,937 s (12.48 h) of summed successful request time** (`_derived/blocksworld_usage_audit.csv`; seconds summed from the `seconds` field of `blocksworld/rap_s0/*.json`). RAP run 2 is incomplete and separate: **6,238 responses, 3,718,184 tokens, 35,109 s (9.75 h)**. Failed retries are not saved, so their usage is unknown. The notebook labels the CSV numbers "method calls (incl. cache reuse)" and shows the paid responses next to them.

RAP run 2 note (2026-11-21): Haleema's v6 notebook shows that RAP run 2 was resumed with paid calls **after** the repair (`349 problems already done (checkpoint), 153 to go`, then at least `[360/502]` before another stop). Her laptop has 6,923 `rap_s1` cache files; the repo has 6,238. Until her new cache files and `checkpoints/rap_s1.jsonl` are in the repo, **283/325 stays the reported number** (it is also the number in the paper and slides). See `reports/REPAIR_REPORT_2026-11-21.md`.

## BlocksWorld hard set (100 problems, 4–20 blocks)

Data: `data/blocksworld_hard/` (850 problems, 50 per size; checked by `scripts/verify_datasets.py`; source: BLR-850 on Zenodo, BlocksWorld part, cited as v2, DOI 10.5281/zenodo.23014070, byte-identical to v1, DOI 10.5281/zenodo.20094411, CC BY 4.0). Sample: 100 problems, seed 2026. Notebook: `notebooks/04_haleema_blocksworld_hard100.ipynb`. Original runs: Haleema's macOS laptop (Apple M1).

**Provenance (read first): `blocksworld_hard/PROVENANCE.md`.** The per-problem files of the paper's hard-set run were never committed. Its numbers come from the saved outputs of the notebook. The `tos_run*_*_results.csv` files that are now in `blocksworld_hard/` come from a **second execution** (published-function GBFS 77, 83, 83, 80, 80; mean 80.6). Recomputing from them gives 80.6; that is expected and is not an error in the paper (80.8). A further execution is in `archive/blocksworld_hard_other_execution_2/` (mean 78.2). In every execution all misses are time or state limits and no plan is invalid, so the counts differ through the wall-clock caps, machine load, hash seeds and successor order. They are not a hardware effect alone, and the highest numbers must not be picked.

Only **ToS-paper BFS** is close to the paper. Every other row is **adapted** (GBFS, the LLM heuristic, the new CoT examples, and the RAP time cap, depth, token limit and reasoning effort are ours).

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Published ToS functions + BFS, runs 1–5 (= the 5 published function pairs, not 5 repeats) | BFS (300k states / 30 s) | 5 published pairs | exact reproduction | notebook outputs only (paper run) | 25/100 for each run; nothing above 8 blocks solved. The second execution and the rebuild give the same 25 each | saved outputs of the notebook (cells 38 and 67); same numbers in `blocksworld_hard/tos_run{1..5}_bfs_results.csv` (second execution) | `04_haleema_blocksworld_hard100.ipynb` | no |
| Published ToS functions + GBFS (goal-count heuristic), runs 1–5 — **paper run** | GBFS (500k states / 20 s) | 5 published pairs | adapted (GBFS is our extension) | **notebook outputs only** | **77, 83, 83, 78, 83 /100 (mean 80.8)** | saved outputs of the notebook: cell 38 (runs 1–3), cell 67 "reusing" lines (runs 4–5) | `04_haleema_blocksworld_hard100.ipynb` | no (local search, time-limited) |
| Same, **second execution** | GBFS (500k / 20 s) | 5 published pairs | adapted | original (another execution) | 77, 83, 83, 80, 80 /100 (mean 80.6) | `blocksworld_hard/tos_run{1..5}_gbfs_results.csv` (and the tables and plots in that folder) | outputs in `archive/haleema_2026-12-01_second_execution/` | no |
| Same, **other execution 2** | GBFS (500k / 20 s) | 5 published pairs | adapted | original (another execution) | 73, 80, 81, 77, 80 /100 (mean 78.2); BFS 25 each | `archive/blocksworld_hard_other_execution_2/` | none (no notebook output refers to it) | no |
| ToS with our model (successor, goal test, heuristic), attempts 1–5, BFS | BFS | GPT-6 Luna | adapted | notebook outputs only | per attempt: 0, 25, 25, 25, 0 /100 (cell 68) | saved outputs of the notebook; functions recovered from the printed code in `_derived/blocksworld_hard/recovered_tos_ours/` | same, `scripts/check_blocksworld_hard_ours_goal.py` | no (search); new: yes |
| Same, GBFS with the LLM heuristic | GBFS | GPT-6 Luna | adapted | notebook outputs only | per attempt: 0, 100, 100, 100, 0 /100 (cell 68). Attempts 1 and 5 use `state == goal_state` (`_derived/blocksworld_hard/ours_goal_check.csv`) | same | same | no (search); new: yes |
| Offline rebuild (no API) of published ToS functions + BFS, runs 1–5: same code, sample and limits; seed 0 for runs 1–5, seeds 1–2 for runs 2–5 | BFS | 5 published pairs | exact reproduction | rebuilt | 25/100 for each run on every seed (paper 25/100 each) | `blocksworld_hard_rebuild_v1/` | `python -m scripts.blocksworld_hard_rebuild.rebuild summary` | no |
| Offline rebuild (no API) of published ToS functions + GBFS (goal count) and of ToS with our model, attempts 1–5, BFS and GBFS: same code, sample and limits; seed 0 for all, seeds 1–2 for pairs 2–5 and attempts 2–4. Awwab's Windows desktop (i5-13400F, 32 GB, Python 3.12.10) | BFS, GBFS | published pairs; recovered model-written functions | adapted | rebuilt | Ours BFS 0, 25, 25, 25, 0 and ours GBFS 0, 100, 100, 100, 0 on every seed (= paper). Published GBFS is lower: seed 0 **71, 78, 74, 72, 78** (paper 77, 83, 83, 78, 83). Every miss stopped at the 20 s time cap; with the cap raised to 600 s, seed 0 gives **79, 84, 82, 86, 84** | `blocksworld_hard_rebuild_v1/` | same | no |
| ToS with our model, attempts 1 and 5: goal unit test + model feedback on the goal test only (successor and heuristic unchanged), 2 paid calls; BFS and GBFS, seed 0. The repair unit tests used states from the evaluated 100 problems, so this is a diagnostic, not a held-out evaluation. Awwab's Windows desktop | BFS, GBFS | GPT-6 Luna | post-hoc repair | repaired | BFS 25/100 and 25/100, GBFS **86/100 and 95/100** (originally 0/100 for all four; attempts 2–4: BFS 25, GBFS 100). Every GBFS miss stopped at the 20 s time cap. Expansions vs attempts 2–4: 36.7× and 104.3× (`_derived/blocksworld_hard/gbfs_expansion_compare.json`) | `blocksworld_hard_goal_repair_v1/` | `python -m scripts.blocksworld_hard_rebuild.goal_repair summary` | replay: no; new: yes |
| CoT zero-shot, runs 1–5 | none | GPT-6 Luna | adapted | **notebook outputs only** | 87, 90, 81, 85, 87 /100 (mean **86.0**) | saved outputs of the notebook (cell 70) | `04_haleema_blocksworld_hard100.ipynb` | yes (per-problem files not in the repository) |
| CoT 4-shot (new examples, blocks u–z), runs 1–5 | none | GPT-6 Luna | adapted | **notebook outputs only** | 93, 92, 89, 91, 92 /100 (mean **91.4**) | saved outputs of the notebook (cell 71) | same | yes |
| CoT zero-shot, dataset text (colour names), runs 1–5 | none | GPT-6 Luna | adapted | **notebook outputs only** | 88, 80, 85, 72, 81 /100 (mean **81.2**) | saved outputs of the notebook (cell 74) | same | yes |
| RAP, runs 0 and 1 (complete) | MCTS | GPT-6 Luna, our adaptation (no token probabilities) | adapted | **notebook outputs only** | **30/100, 31/100** (many failures stop at the 1,200 s cap) | saved outputs of the notebook (cell 72) | same | yes |
| RAP, run 2 (partial, stopped by keyboard interrupt) | MCTS | same | adapted | notebook outputs only (incomplete) | not counted as a run; about 30 problems finished (exact count when the checkpoint is pushed) | `checkpoints/rap_s2.jsonl` on Haleema's laptop (not in the repository) | same | yes |

**Token use, hard set.** Full token usage of the hard-set CoT and RAP runs was not saved in this repository (the response cache `blocksworld_hard/llm_cache/` is not committed). Do not present the mock, pilot or projected numbers in `blocksworld_hard/` (for example `mock/`, the `*_pilot_results.csv` files or cell 48's per-call estimates) as actual costs. The second execution's pilot and ToS-ours rows record 0 tokens because every call failed.

## Boxoban (extension, 60 held-out boards)

Dataset: DeepMind `boxoban-levels`, commit `78011d8`; file checksums in `data/boxoban/file_manifest.json` and `data/boxoban/audit.json`; the 60-board selection is `boxoban/tos_seeded_v1/selection.json`. Every run folder has its own `environment.json` and `manifest.json`.

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ToS, reference + seeds 11/22/33, 100,000-state limit | BFS (100k states, 30 s, 1 GiB) | independent reference rules (`scripts/boxoban_tos/core.py`); GPT-6 Luna seeds 11/22/33 | extension | original | 13/60 valid for each implementation (47 stopped by the state limit) | `boxoban/tos_seeded_v1/` | `04_boxoban_tos_extension.ipynb` | replay: no; new: yes |
| Same boards, 500,000-state limit | BFS (500k, 30 s, 1 GiB) | same saved functions | extension | original | 38/60 valid for each implementation (13 solved at both, 25 newly solved, 22 still limited) | `boxoban/tos_state_budget_500k_v1/` | `04_boxoban_tos_extension.ipynb` | no |
| Same boards, 1,000,000 and 3,000,000-state limits | BFS (900 s, 8 GiB) | same saved functions | extension | original | 49/60 at 1M and 60/60 at 3M valid for each implementation (no time/memory limits hit; seeds identical to reference); hardest board 2,498,917 discovered states | `boxoban/tos_state_budget_large_v1/` | `04_boxoban_tos_extension.ipynb` (cells J–L) | no |

## SATLIB (extension, 100 instances)

Sample: `satlib_tos/satlib_sample_seed42.json` (seed 42), from the SATLIB archives in `data/satlib/`.

| Arm | Search | Functions / method | Label | Run type | Main result | Authoritative path | Notebook / script | API |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ToS BFS, attempts 1–5 (10,000 expansions) | BFS | GPT-6 Luna, 5 attempts (`satlib_tos/tos_generation/`) | extension | original | correct 47, 47, 47, 59, 47 /100 (no wrong answers; the rest unknown) | `satlib_tos/tos_attempt0{1..5}_evaluation100.json` (pilots: `*_pilot10.json`) | `02_maryam_satlib_tos.ipynb` | replay: no; new: yes |
| DFS with attempt 4 functions (10,000 expansions) | DFS | attempt 4 | extension | original | 61/100 correct, 39 unknown | `satlib_tos/tos_attempt04_dfs_evaluation100.json` | `02_maryam_satlib_tos.ipynb` | no |
| DFS, 25,000 expansions / 40 s | DFS | attempt 4 | extension | original | 62/100 correct, 38 unknown | `satlib_tos/tos_attempt04_dfs_evaluation100_25000_40s.json` | `02_maryam_satlib_tos.ipynb` | no |
| DPLL, 25,000 / 40 s | DPLL | attempt 4 | extension | original | 87/100 correct, 13 unknown | `satlib_tos/tos_attempt04_dpll_evaluation100_25000_40s.json` | `02_maryam_satlib_tos.ipynb` | no |
| CDCL, 25,000 / 40 s | CDCL | attempt 4 | extension | original | 98/100 correct, 2 unknown (time limit); 0 incorrect | `satlib_tos/tos_attempt04_cdcl_evaluation100_25000_40s.json` | `02_maryam_satlib_tos.ipynb` | no |
| Retries of the 39 instances DFS left unknown at 10,000 expansions | DFS (25,000 / 20 s and / 40 s), DPLL, CDCL (25,000 / 40 s) | attempt 4 | extension | original | DFS 0/39 (20 s) and 1/39 (40 s), DPLL 27/39, CDCL 39/39 correct; 0 incorrect | `satlib_tos/tos_attempt04_*_retry_unknown_*.json` | `02_maryam_satlib_tos.ipynb` | no |

"Needs the local archive" (+ archive) means some raw API logs for that run are kept out of Git (see `.gitignore`); the summary files are in Git, but the cells that re-read every raw reply are skipped on a fresh clone.

## Paper headline numbers and where they are checked

| Paper number | Source |
| --- | --- |
| 15 published + 29 generated function pairs; 40/44 solve their full benchmark | published: Game of 24 5, PrOntoQA 5, BlocksWorld 5 (12/15 full: Game of 24 runs 3–5 miss ID 1350). Generated: Game of 24 5 fresh + 3 seeded, Crosswords 5 fresh + 5 paper-prompt + 3 seeded, PrOntoQA 5, BlocksWorld 3 (28/29 full: BlocksWorld fresh attempt 2 0/502). Rows above |
| Game of 24 published runs 3–5: 1,361/1,362 (puzzle 1350) | `game24/tos_published_variants_summary.csv` |
| Hard BlocksWorld published GBFS 77, 83, 83, 78, 83 (80.8) | notebook outputs only (see the hard-set section) |
| Hard BlocksWorld BFS 25 each | notebook outputs; second execution CSVs; rebuild |
| Hard BlocksWorld generated, first run: GBFS 0, 100, 100, 100, 0; after the goal-test repair 86 and 95 | notebook cell 68; `blocksworld_hard_goal_repair_v1/` |
| Hard BlocksWorld CoT 4-shot 91.4, zero-shot 86.0, dataset text 81.2; RAP 30 and 31 | notebook outputs only (cells 70–72, 74) |
| Hard BlocksWorld rebuild: GBFS 71, 78, 74, 72, 78; with a 600 s cap 79, 84, 82, 86, 84 | `blocksworld_hard_rebuild_v1/summary.csv` |
| Boxoban 13, 38, 49, 60 of 60 | `boxoban/*/runs/*.jsonl` |
| SATLIB BFS 47, 47, 47, 59, 47; attempt 4 DFS 62, DPLL 87, CDCL 98; 0 incorrect | `satlib_tos/*.json` (`status` vs `reference_status`) |
| BlocksWorld 502 CoT 96.5 ± 0.4 / 97.1 ± 0.5 (3 runs); RAP run 1 435/502 | `blocksworld/cot{0,4}_s*_results.csv`, `blocksworld/rap_s0_results.csv` |
