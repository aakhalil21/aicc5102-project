# Thought of Search: reproduction and comparison with CoT, ToT and RAP

- **Team:** Awwab Khalil (60105648), Maryam Alsendi (60322591), Haleema Sadia (60328150).
- **Course:** AICC5102 Principles of AI, Section 3, Fall 2026. Instructor: Dr. Elyor Kodirov.
- **Paper reproduced:** Katz, Kokel, Srinivas and Sohrabi, *Thought of Search: Planning with Language Models Through the Lens of Efficiency*, NeurIPS 2024 ([arXiv 2404.11833](https://arxiv.org/abs/2404.11833)).

Group project for **AICC5102 Principles of AI**. We reproduce *Thought of Search* (ToS, Katz et al., NeurIPS 2024) and compare it with Chain of Thought (CoT), Tree of Thoughts (ToT) and RAP. Our model is Azure **GPT-6 Luna**.

- ToS: the LLM writes a successor function and a goal test once; a normal search (BFS/DFS) then solves every problem with no more LLM calls.
- CoT, ToT and RAP call the LLM for every problem (CoT once, ToT and RAP many times).

We ran the four domains of the paper (Game of 24, Mini Crosswords, PrOntoQA, BlocksWorld) and five extensions:

- crossword candidate removal;
- Game of 24 numerical precision;
- Boxoban;
- SATLIB, with BFS, DFS, DPLL and CDCL over the same generated functions;
- harder BlocksWorld (100 problems, 4–20 blocks).

**All results are listed in [results/INDEX.md](results/INDEX.md)**, with the folder and the notebook that replays each one.

Paper: [Thought of Search](https://arxiv.org/abs/2404.11833) · [AutoToS code](https://github.com/IBM/AutoToS) · [Tree of Thoughts](https://arxiv.org/abs/2305.10601) ([code](https://github.com/princeton-nlp/tree-of-thought-llm)) · [RAP](https://arxiv.org/abs/2305.14992)

## Who did what

- **Awwab Khalil:** Game of 24 and Mini Crosswords (ToS, CoT, both ToT versions), the crossword candidate-removal and numerical-precision experiments, the Boxoban extension, seeded ToS runs, and paper integration.
- **Maryam Alsendi:** PrOntoQA (published and fresh ToS, structured CoT on three question sets, RAP), the SATLIB extension, and shared setup.
- **Haleema Sadia:** BlocksWorld (published ToS, the reachable-state soundness check, CoT zero- and four-shot, RAP), the hard BlocksWorld extension (ToS with BFS, GBFS and model-written heuristics, CoT, RAP) and combined results.

All members reviewed results and the paper.

## Exact reproduction vs adapted runs (labelling rule)

- **Exact reproduction** = the paper's own published code or functions run unchanged.
- **Adapted** = our own run of a method (our model, prompts or implementation).
- **Extension** = a new experiment that is not in the paper.

We never mix exact and adapted numbers in one table row without a label. `results/INDEX.md` gives the label of every run.

## Folder layout

| Folder | What is in it |
| --- | --- |
| `notebooks/` | One notebook per person/domain (see the order below). |
| `scripts/` | Runners, validators, audits and offline checks used by the notebooks. |
| `data/` | Datasets (with SHA-256 values in `data/SOURCES.json`). |
| `results/` | Saved evidence: every model reply, result CSV and manifest. **Treat as read-only.** |
| `results/_derived/` | Tables we rebuilt later from the saved files (for example the BlocksWorld summary). The hard-set tables, plots and settings table go to `results/_derived/blocksworld_hard/`. |
| `results/INDEX.md` | One table with every experiment and its headline number. |
| `reports/` | Markdown reports with the details of each part. |
| `docs & reports/` | PDF reports and the task plan; `drafts/` has an old Word draft. |
| `third_party/` | Pinned copies of the upstream code we used (ToT, AutoToS, RAP licences). |
| `archive/` | Old notebooks and stale derived files (kept for the record, not used). |

## Setup

Tested on Windows with Python 3.12.10.

```powershell
git clone https://github.com/aakhalil21/aicc5102-project.git
cd aicc5102-project
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
python scripts/verify_datasets.py        # checks the dataset SHA-256 values
```

On macOS/Linux use `source .venv/bin/activate` and `python -m pip install -r requirements.txt`.

You **do not need an API key** to replay our results. Only for new paid calls: copy `.env.example` to `.env` and fill in the four values. `.env` is ignored by Git; never commit it.

Line endings: `.gitattributes` keeps the exact bytes of data and evidence files, so the SHA-256 checks pass on Windows, macOS and Linux.

## Commands to reproduce the paper's numbers (offline, no API key)

Run from the repository root with the virtual environment active. Each command executes a notebook with `RUN_PAID = False` and `RERUN_LOCAL = False` (the defaults), so it only replays saved results. The executed copies go to `_replay/` (ignored by Git); the originals in `notebooks/` are not changed.

```powershell
python scripts/verify_datasets.py                 # dataset SHA-256 checks
python scripts/rebuild_blocksworld_summary.py     # BlocksWorld summary tables (Table 1, Table 3)

jupyter nbconvert --to notebook --execute notebooks/01_awwab_game24_crosswords.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/02_maryam_prontoqa_tos.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/02_maryam_prontoqa_cot.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/02_maryam_prontoqa.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/02_maryam_satlib_tos.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/03_haleema_blocksworld_completed_v6.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/04_haleema_blocksworld_hard100.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
jupyter nbconvert --to notebook --execute notebooks/04_boxoban_tos_extension.ipynb --output-dir _replay --ExecutePreprocessor.timeout=1800
```

`00_test_azure_api.ipynb` is left out: it only tests the Azure connection and every cell is paid.

| Notebook | Paper table / section it reproduces |
| --- | --- |
| `01_awwab_game24_crosswords.ipynb` | Table 1 (Game of 24, Mini Crosswords), Table 2 (code defects), Section 4.2 (crossword candidate removal, Game of 24 numerical precision), Table 3 (CoT, both ToT versions), Appendix B (seeded and paper-prompt ToS runs) |
| `02_maryam_prontoqa_tos.ipynb` | Table 1 (PrOntoQA ToS), Table 2 (code defects) |
| `02_maryam_prontoqa_cot.ipynb` | Table 3 (structured CoT, sets A–C) |
| `02_maryam_prontoqa.ipynb` | Table 1 and Table 3 (full PrOntoQA notebook: ToS, CoT, RAP) |
| `02_maryam_satlib_tos.ipynb` | Section 4.2 (SATLIB: BFS, DFS, DPLL, CDCL) |
| `03_haleema_blocksworld_completed_v6.ipynb` | Table 1 (BlocksWorld ToS), Table 2 (code defects), Table 3 (CoT, RAP), Appendix B (reachable-state soundness check) |
| `04_haleema_blocksworld_hard100.ipynb` | Section 4.2 (hard BlocksWorld) |
| `04_boxoban_tos_extension.ipynb` | Section 4.2 (Boxoban) |

`scripts/verify_datasets.py` checks the inputs of every table; `scripts/rebuild_blocksworld_summary.py` rebuilds the BlocksWorld rows of Table 1 and Table 3 in `results/_derived/blocksworld/`.

## Offline mode: `RUN_PAID = False`

The first code cell of every notebook sets:

```python
RUN_PAID = False      # set True only to make new API calls
RERUN_LOCAL = False   # set True only to re-run local searches whose results are already saved
```

With both `False` (the default), **Restart & Run All replays the saved results only**:

- Cells starting with `%%paid` can call the Azure API (or need the key). They are skipped.
- Cells starting with `%%rerun` would re-run a local search and rewrite saved files. They are skipped.
- Cells starting with `%%needs_local_archive` need raw API logs that we keep out of Git (they are large). On a fresh clone they are skipped with a message; the summary files they produced are in Git.
- Cells starting with `%%needs_saved` (hard-set notebook only) need the hard-set per-problem result files, which are not included. They are skipped with a message; the hard-set numbers come from the saved outputs of the executed notebook.
- `results/` is read-only for the notebook while offline (only `results/_derived/` can be written), so a replay can never overwrite evidence.

| Notebook | `%%paid` cells | `%%rerun` cells | `%%needs_local_archive` cells |
| --- | ---: | ---: | ---: |
| `00_test_azure_api.ipynb` | 3 | 0 | 0 |
| `01_awwab_game24_crosswords.ipynb` | 48 | 31 | 7 |
| `02_maryam_prontoqa.ipynb` | 25 | 7 | 0 |
| `02_maryam_prontoqa_cot.ipynb` | 12 | 0 | 0 |
| `02_maryam_prontoqa_tos.ipynb` | 7 | 16 | 0 |
| `02_maryam_satlib_tos.ipynb` | 6 | 15 | 0 |
| `03_haleema_blocksworld_completed_v6.ipynb` | 11 | 3 | 1 |
| `04_haleema_blocksworld_hard100.ipynb` | 9 | 2 | 0 (+7 `%%needs_saved`) |
| `04_boxoban_tos_extension.ipynb` | 1 | 0 | 0 |

The code for this is in `scripts/offline_mode.py`. We checked that all eight notebooks run from a fresh kernel with no `.env` and no errors (see `REPAIR_REPORT_2026-11-16.md`). On 2026-11-21 we checked the two BlocksWorld notebooks again in the same way, with `openai` blocked (see `REPAIR_REPORT_2026-11-21.md`).

## Notebook order and the data each one needs

| # | Notebook | Data | How to get the data |
| --- | --- | --- | --- |
| 0 | `00_test_azure_api.ipynb` | none | Only tests the Azure connection (all cells are paid). |
| 1 | `01_awwab_game24_crosswords.ipynb` | `data/game24/24.csv`, `data/crosswords/` | In Git. Optional: the ToS paper source for two crossword tests (`third_party/tos_paper/SOURCES.md`). |
| 2a | `02_maryam_prontoqa_tos.ipynb` | `data/prontoqa/example_pool.json` | In Git. |
| 2b | `02_maryam_prontoqa_cot.ipynb` | same | In Git. |
| 2c | `02_maryam_prontoqa.ipynb` | same | In Git. This is the full PrOntoQA notebook (ToS + CoT + RAP); 2a and 2b are its ToS and CoT parts. |
| 2d | `02_maryam_satlib_tos.ipynb` | `data/satlib/*.tar.gz` | In Git. If an archive is missing, run `python scripts/fetch_satlib.py` (downloads from the official SATLIB page and checks the SHA-256 against our manifest). |
| 3 | `03_haleema_blocksworld_completed_v6.ipynb` | `data/blocksworld/` | In Git. (The repaired v5 is in `archive/blocksworld_v5_repaired/`; Haleema's original v6 is in `archive/haleema_2026-11-21/`.) |
| 3b | `04_haleema_blocksworld_hard100.ipynb` | `data/blocksworld_hard/` (850 problems, 4-20 blocks) | Data in Git (source and citation still a TODO, see `data/SOURCES.json`). The hard-set per-problem result files are not included; its numbers come from the saved outputs of the executed notebook, and the `%%needs_saved` cells are skipped with a message. |
| 4 | `04_boxoban_tos_extension.ipynb` | `data/boxoban/raw/`, `data/boxoban/audit.sqlite` | Not in Git (about 365 MB). The section A cell downloads the pinned DeepMind archive and checks every file hash (free, no API). |

## Useful scripts

| Script | What it does (all offline, no API) |
| --- | --- |
| `scripts/verify_datasets.py` | Checks every dataset file against `data/SOURCES.json`. |
| `scripts/fetch_satlib.py` | Downloads missing SATLIB archives and checks their SHA-256. |
| `scripts/rebuild_blocksworld_summary.py` | Rebuilds the BlocksWorld summary tables in `results/_derived/blocksworld/`. |
| `scripts/replay_blocksworld_rap.py` | Replays RAP from the saved cache to find which problems RAP run 2 finished. |
| `scripts/audit_blocksworld_usage.py` | Compares BlocksWorld call/token counts with the saved responses. |
| `scripts/check_blocksworld_fresh_goal.py` | Tests the three saved fresh BlocksWorld goal functions. |
| `scripts/check_blocksworld_hard_ours_goal.py` | Same goal-function test for the 5 ToS-ours attempts on the hard set. |
| `scripts/audit_blocksworld_hard_usage.py` | Paid usage of the hard set from its response cache (run it where `results/blocksworld_hard/llm_cache/` is). |

### Boxoban state-budget follow-ups (local BFS, no API)

Same 60 boards and saved components as `results/boxoban/tos_seeded_v1/` (100k states). `evaluate` reuses matching saved records, so on a full clone it runs no new search.

```powershell
# 500k states (results/boxoban/tos_state_budget_500k_v1/; notebook cells G–I)
python -m scripts.boxoban_tos.state_budget prepare
python -m scripts.boxoban_tos.state_budget evaluate
python -m scripts.boxoban_tos.state_budget validate
python -m scripts.boxoban_tos.state_budget_summary

# 1M and 3M states, 900 s and 8 GiB per search (results/boxoban/tos_state_budget_large_v1/; notebook cells J–L)
python -m scripts.boxoban_tos.state_budget_large prepare
python -m scripts.boxoban_tos.state_budget_large evaluate     # 1M then 3M; about an hour if nothing is saved
python -m scripts.boxoban_tos.state_budget_large validate
python -m scripts.boxoban_tos.state_budget_large_summary
```

### Hard BlocksWorld ToS rebuild (local search, no API)

Re-runs the hard-set ToS conditions (published pairs 1–5 and model-written attempts 1–5, BFS and GBFS) with the notebook's own code, copied verbatim into `scripts/blocksworld_hard_rebuild/nbcode.py`. Results go to `results/blocksworld_hard_rebuild_v1/`. `evaluate` reuses matching saved conditions, so on a full clone it runs no new search; from nothing it takes about 4 hours.

```powershell
python -m scripts.blocksworld_hard_rebuild.rebuild prepare     # verify data, recovered code and sample; write manifest
python -m scripts.blocksworld_hard_rebuild.rebuild evaluate    # main pass (seed 0), time-cap diagnostic, spread pass (seeds 1, 2)
python -m scripts.blocksworld_hard_rebuild.rebuild validate
python -m scripts.blocksworld_hard_rebuild.rebuild summary     # summary.csv, aggregate.json, README.md
python -m scripts.blocksworld_hard_rebuild.attempt_1_5_check   # why attempts 1 and 5 solve 0/100
python -m unittest scripts.blocksworld_hard_rebuild.test_rebuild_offline
```

Goal-test repair for model-written attempts 1 and 5 (post-hoc repair; `results/blocksworld_hard_goal_repair_v1/`). Only `goal_repair_generate` calls the model (2 calls were made; it skips attempts that are already done):

```powershell
python -m scripts.blocksworld_hard_rebuild.goal_tests                      # goal unit tests on the 5 recovered goal tests
python -m scripts.blocksworld_hard_rebuild.goal_repair_generate --dry-run  # print the feedback request, no call
python -m scripts.blocksworld_hard_rebuild.goal_repair heuristic           # cell 40 heuristic test with the repaired goal test
python -m scripts.blocksworld_hard_rebuild.goal_repair search              # BFS + GBFS, PYTHONHASHSEED=0, one at a time
python -m scripts.blocksworld_hard_rebuild.goal_repair summary
python -m unittest scripts.blocksworld_hard_rebuild.test_goal_repair_offline
```

GBFS expansions of attempts 1 and 5 (after the repair) against attempts 2–4, on the 83 problems all five solved (`results/_derived/blocksworld_hard/gbfs_expansion_compare.{csv,json}`). It only reads the saved run files; no search:

```powershell
python -m scripts.blocksworld_hard_rebuild.expansion_compare                          # 83 problems; ratios 36.7 and 104.3
python -m unittest scripts.blocksworld_hard_rebuild.test_expansion_compare_offline
```

### BlocksWorld 502: goal-test repair of fresh attempt 2 (post-hoc repair)

Results go to `results/blocksworld_goal_repair_502_v1/`. Only `generate` calls the model (1 call was made; it skips if done). The searches run locally; `harness` and `search` reuse saved runs.

```powershell
python -m scripts.blocksworld_goal_repair_502.repair harness       # attempts 1-3 as saved vs the saved CSVs
python -m scripts.blocksworld_goal_repair_502.repair goal-tests
python -m scripts.blocksworld_goal_repair_502.generate --dry-run   # needs .env (reads the deployment name); no call
python -m scripts.blocksworld_goal_repair_502.generate             # PAID, needs .env and Azure; at most 2 calls; skips if done
python -m scripts.blocksworld_goal_repair_502.repair search
python -m scripts.blocksworld_goal_repair_502.repair summary
python -m unittest scripts.blocksworld_goal_repair_502.test_repair_offline
```

### Crossword ToT offline tests (mocked API, no calls)

```powershell
python -m unittest discover -s scripts/crossword_tot_upstream -p "test_*.py"
```

29 tests. On a fresh clone, 6 of them skip with "needs local archive" (they read `cache_after.json` files that are kept out of Git; see `reports/evidence_archive_handoff.md`). With the local raw-log archive, all 29 run.

## AI use

We used ChatGPT Astra to help plan the comparison, revise the proposal and README, and prepare scripts. The offline-reproducibility repair on 2026-11-16 (offline mode, line endings, rebuilt summaries, this README) was done with Claude Code; every change is listed in `REPAIR_REPORT_2026-11-16.md`. Merging Haleema's v6 and hard-set notebooks on 2026-11-21 was also done with Claude Code (`REPAIR_REPORT_2026-11-21.md`), as was the final submission clean-up on 2026-11-25 (`REPAIR_REPORT_2026-11-25.md`). Awwab used Codex for code changes from written specifications, and reviewed the diffs. Claude was used to review the repository and to draft the paper text, tables and figures from our saved result files; every number was checked against those files. We ran the experiments ourselves and kept every saved output.
