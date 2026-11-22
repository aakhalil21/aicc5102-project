# Thought of Search: reproduction and comparison with CoT, ToT and RAP

Group project for **AICC5102 Principles of AI**. We reproduce *Thought of Search* (ToS, Katz et al., NeurIPS 2024) and compare it with Chain of Thought (CoT), Tree of Thoughts (ToT) and RAP. Our model is Azure **GPT-6 Luna**.

- ToS: the LLM writes a successor function and a goal test once; a normal search (BFS/DFS) then solves every problem with no more LLM calls.
- CoT, ToT and RAP call the LLM for every problem (CoT once, ToT and RAP many times).

We ran the four domains of the paper (Game of 24, Mini Crosswords, PrOntoQA, BlocksWorld) and two extensions (Boxoban and SATLIB). **All results are listed in [results/INDEX.md](results/INDEX.md)**, with the folder and the notebook that replays each one.

Paper: [Thought of Search](https://arxiv.org/abs/2404.11833) · [AutoToS code](https://github.com/IBM/AutoToS) · [Tree of Thoughts](https://arxiv.org/abs/2305.10601) ([code](https://github.com/princeton-nlp/tree-of-thought-llm)) · [RAP](https://arxiv.org/abs/2305.14992)

## Who did what

| Member | Work |
| --- | --- |
| Awwab Khalil | Game of 24 and Mini Crosswords (ToS, CoT, ToT), the crossword candidate-removal and Game24 precision extensions, and the Boxoban extension |
| Maryam Alsendi | PrOntoQA (ToS, CoT, RAP), the SATLIB extension, and the shared setup (Azure connection, `.env` handling) |
| Haleema Sadia | BlocksWorld (ToS, CoT, RAP) and the combined results |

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
- Cells starting with `%%needs_saved` (hard-set notebook only) need saved result files that are not in Git yet. They are skipped with a message until those files are in the repo.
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
| 3b | `04_haleema_blocksworld_hard100.ipynb` | `data/blocksworld_hard/` (850 problems, 4-20 blocks) | Data in Git (source and citation still a TODO, see `data/SOURCES.json`). Results (`results/blocksworld_hard/`) are **not in Git yet**: until Haleema pushes them, the results cells are skipped. |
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

## AI use

We used ChatGPT Astra to help plan the comparison, revise the proposal and README, and prepare scripts. The offline-reproducibility repair on 2026-11-16 (offline mode, line endings, rebuilt summaries, this README) was done with Claude Code; every change is listed in `REPAIR_REPORT_2026-11-16.md`. Merging Haleema's v6 and hard-set notebooks on 2026-11-21 was also done with Claude Code (`REPAIR_REPORT_2026-11-21.md`). We ran the experiments ourselves and kept every saved output.
