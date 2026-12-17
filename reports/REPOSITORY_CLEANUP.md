# Repository clean-up before publication (2026-12-17)

Branch `cleanup/pre-publication`, created from `main` at `721173af5`. Nothing was staged, committed or pushed. No API call, model generation, experiment, notebook run or result generator was run. No historical result, notebook output, pinned file, paper file or `third_party/` file was changed.

Backup made before any change: `..\aicc5102-project_backup_20261217_1853` (robocopy `/E /COPY:DAT`, including `.git`, untracked and ignored files). It has 128,876 files and 842.57 MB. The file lists and sizes are identical to the original. 600 SHA-256 spot checks matched, with 0 mismatches: 400 random files, 150 ignored raw-log files and 50 `.git` files.

## 1. Counts and sizes

| | Before | After |
| --- | ---: | ---: |
| Files in the working tree (without `.git`) | 127,506 | 105,382 |
| Working-tree size (without `.git`) | 786,974,536 B (750.5 MiB) | 761,253,600 B (726.0 MiB) |
| Tracked files present on disk | 77,822 (77,823 index entries; 1 PDF was already deleted) | 55,748 now; **55,778 once the changes are committed** |
| Untracked, not ignored | 0 | 30 (new files: see §2.3) |
| Ignored (`git status --ignored`) | 49,684 | 49,604 (80 `__pycache__` files removed) |
| Shown as deleted in `git status` | 1 | 22,075 |
| `.git` | 96,533,275 B, 1,370 files | 96,533,805 B, 1,372 files (one new branch ref) |

`.git` does not shrink. All removed files stay in Git history, and history was not rewritten. The size listed for `results/blocksworld 2/` in the 17 Dec snapshot (about 89 MB) is the space it takes on disk: 21,142 small files in 4 KiB clusters. Its content is 20,572,939 B.

## 2. What changed

### 2.1 Removals, with hash evidence

| Removed | Files | Evidence |
| --- | ---: | --- |
| `results/blocksworld 2/` | 21,142 | Every relative path exists in `results/blocksworld/`. The SHA-256 of every file equals the SHA-256 of the committed blob `HEAD:results/blocksworld/<same path>`. No file in either folder is untracked or ignored. No notebook, script, test, doc or manifest refers to `blocksworld 2`. **Note:** 18 files of the `results/blocksworld/` *working copy* differ from the copy byte for byte. This is only because they are CRLF on this disk while Git (and the copy) hold LF (a stale index, see §6.3). Their committed content is identical, so the removal goes ahead. To undo it: `git restore "results/blocksworld 2"`. |
| `results/blocksworld 1 2/` | 60 | 53 files equal the committed blobs in `results/blocksworld/`. The other 7 (`comparison_summary.csv`, `report_tables.md`, `plots/{by_plan_length,cost,per_problem,plan_length,valid_rate}.png`) are byte-identical to the files already archived on 2026-11-16 in `archive/stale_derived/results/blocksworld/`. That archive has a README that describes them as the stale ToS-only summary. SHA-256 prefixes: 77c39d10a29ad7ab, 77c65795686ec812, 07ef4f00bbf26e55, b28c58ab4a6e3f05, 8bb8c9409a22772f, 7a7c4e7921ae1f09, 346674b98e83aecf. **They were therefore not copied to a new `archive/blocksworld_old_summary/`, which would have been a third copy.** |
| `results/blocksworld_hard 2/` inputs | 851 | `ground_truth/` (850 files) and `domain_bw.pddl` are SHA-256-identical to `data/blocksworld_hard/` and `results/blocksworld_hard/`. The 20 execution files were moved (see §2.2). The folder no longer exists. |
| `notebooks/04_haleema_blocksworld 1_hard100.ipynb` | 1 | Moved, not lost (see §2.2). |
| `Claude outputs/AIIT2027_ToS_IEEE_anonymous.pdf` | 1 | Already deleted from the working tree before the clean-up started. Restored to the archive from the committed blob (see §2.2). The `Claude outputs/` folder no longer exists. |
| `__pycache__/` (7 under `scripts/`, 4 under `third_party/tree_of_thought_llm_8050e67/src/tot/`) | 80 | Only `.pyc` files, untracked and ignored. |

No `.ipynb_checkpoints/`, `.DS_Store`, `__MACOSX/`, `Thumbs.db` or `~$*` files were present. No zip copies of result folders were present. The old `results/*.zip` files were deleted on `main` in `2fd138b31`. The hard-set zip in history (`c518800a1`) held only inputs.

### 2.2 Moves (old path → new path)

| Old path | New path | How |
| --- | --- | --- |
| `results/blocksworld_hard 2/` (20 execution files: `tos_run{1..5}_{bfs,gbfs}_results.csv`, `comparison_{summary,per_problem,by_blocks}.csv`, `report_tables.md`, `settings_table.md`, `sample_100.json`, `reference_100.json`, `plots/{plan_length,valid_by_blocks,valid_rate}.png`) | `archive/blocksworld_hard_other_execution_2/` | Moved. The SHA-256 of every file was checked after the move and is listed in its `PROVENANCE.md`. |
| `notebooks/04_haleema_blocksworld 1_hard100.ipynb` | `archive/haleema_2026-12-01_second_execution/04_haleema_blocksworld 1_hard100.ipynb` | Written from `git show HEAD:` (blob `d1f034424974…`, SHA-256 `d12f524dcfa4…`), so it holds the exact committed bytes. |
| `Claude outputs/AIIT2027_ToS_IEEE_anonymous.pdf` | `archive/paper_drafts/AIIT2027_ToS_IEEE_anonymous.pdf` | Written from the committed blob (`646c007…`, SHA-256 `cde6e4a3…`). |
| `REPAIR_REPORT_2026-11-16.md`, `REPAIR_REPORT_2026-11-21.md`, `REPAIR_REPORT_2026-11-25.md` (repository root, deleted on `main` in `2fd138b31`, 2026-12-17) | `reports/` | Restored from `2fd138b31^` with their original bytes. `.gitattributes` and the README point to them. |

Two `-text` rules were added to `.gitattributes` for the two new archive folders, so Git keeps their exact bytes, as it does for the other evidence folders.

### 2.3 New files (30)

- `reports/REPOSITORY_CLEANUP.md` (this file);
- the 3 restored REPAIR_REPORTs;
- `results/blocksworld_hard/PROVENANCE.md`;
- `archive/blocksworld_hard_other_execution_2/PROVENANCE.md` and its 20 moved files;
- `archive/haleema_2026-12-01_second_execution/README.md` and the notebook;
- `archive/paper_drafts/README.md` and the PDF.

### 2.4 Kept because they hold unique evidence (or are separate records)

- **`results/blocksworld_hard/`:** kept in place. The main hard notebook reads its inputs and guard files. See its new `PROVENANCE.md`.
- **The 20 files of the third hard execution:** kept in `archive/blocksworld_hard_other_execution_2/`. The paper says CSVs from two other executions "are kept separately".
- **The second-execution notebook:** archived, not deleted. Its outputs are the only record of the 80.6 execution.
- **Exact duplicates that are separate records, all kept:**
  - PrOntoQA RAP run 01/02 (2,123 identical groups);
  - repeated CoT sets;
  - identical generated code across attempts;
  - `proofs` files;
  - rebuild and repair copies of functions (byte copies are checked by tests);
  - `data/blocksworld_hard/` ↔ `results/blocksworld_hard/` inputs, which the notebook reads;
  - the `third_party/` copies.

  Each belongs to its own arm, or is read by a test or notebook.
- **Mock and pilot outputs:**
  - `results/blocksworld/mock/` and `results/blocksworld_hard/mock/` are written when `USE_MOCK = True` and are referenced by the notebooks and `results/INDEX.md`;
  - the other pilot folders are indexed as pilots.

  All were kept and none are results.
- **`results/prontoqa/cot_comparison_seed42_run02/cot_run02_results.csv.tmp`:** tracked, although `*.tmp` is ignored. It differs from its sibling CSV, so it was kept unclassified.
- **Every experiment arm listed in the brief (Game of 24, Crosswords, PrOntoQA, SATLIB, Boxoban, `_derived`) is unchanged.** Phase 3 found no exact duplicate that was both unreferenced and not a separate record.

## 3. Notebooks and provenance

### 3.1 Duplicate notebooks

| Notebook | Decision |
| --- | --- |
| `notebooks/03_haleema_blocksworld_completed_v6.ipynb` | Authoritative (502 set). Unchanged. |
| `notebooks/04_haleema_blocksworld_hard100.ipynb` | Authoritative (hard set). Unchanged. Its outputs are the only source of the paper's 80.8 and of the hard-set CoT and RAP numbers. |
| `notebooks/04_haleema_blocksworld 1_hard100.ipynb` | A second execution (2026-12-01; kernel Python 3.14.10). Its sources are identical to `archive/haleema_2026-11-21/04_haleema_blocksworld_hard100.ipynb`. Moved to `archive/haleema_2026-12-01_second_execution/` with a README. |
| `archive/haleema_2026-11-21/*`, `archive/blocksworld_v5_repaired/*`, `archive/initial_tests/*` | Older copies. Left as they were. |

All 16 notebooks parse as JSON. `ast.parse` succeeds on all 773 code cells (after IPython magics are masked), with one exception: `cd ..` (IPython automagic) in the upstream notebook under `third_party/`, which is expected.

### 3.2 BlocksWorld provenance findings

The full detail is in `results/blocksworld_hard/PROVENANCE.md` and `archive/blocksworld_hard_other_execution_2/PROVENANCE.md`. In short:

| Execution | Source | Published-function GBFS (runs 1–5) | Mean |
| --- | --- | --- | ---: |
| Paper run (Haleema's macOS laptop, Apple M1) | outputs of `notebooks/04_haleema_blocksworld_hard100.ipynb` (cell 38: runs 1–3; cell 67 "reusing" lines: runs 4–5) | 77, 83, 83, 78, 83 | 80.8 |
| Second execution, 2026-12-01 | `results/blocksworld_hard/tos_run*_gbfs_results.csv`; outputs of the archived notebook | 77, 83, 83, 80, 80 | 80.6 |
| Other execution 2 | `archive/blocksworld_hard_other_execution_2/` | 73, 80, 81, 77, 80 | 78.2 |
| Offline rebuild, seed 0 (Windows desktop, i5-13400F, 32 GB, Python 3.12.10) | `results/blocksworld_hard_rebuild_v1/` | 71, 78, 74, 72, 78 | 74.6 |
| Same rebuild, 600 s cap | `results/blocksworld_hard_rebuild_v1/` | 79, 84, 82, 86, 84 | 83.0 |

- **BFS:** 25 in every execution.
- **Misses:** in every execution, every miss is `TIME_LIMIT` or `STATE_LIMIT` (and `SEARCH_EXHAUSTED` only for the model-written attempts whose goal test is wrong). No plan is invalid. The differences come from the wall-clock caps, machine load, the hash seed and successor order, not from hardware alone.
- **`git log --follow` for `results/blocksworld_hard 2/`:** a single commit, `14e91d5b9`, 2026-12-03 07:13:51 +0300, author `haleemasadiakk-stack`, message "blocksworld results". The same commit added the second-execution CSVs to `results/blocksworld_hard/` and the second-execution notebook. Nothing in the repository refers to the folder, and no notebook output shows its numbers.
- **Model calls in the second execution:** every model call in the second execution failed (`llm_errors` = `llm_calls`, 0 tokens, `FileNotFoundError`). Its model-side files are therefore neither results nor usage.
- **`results/blocksworld_hard_rebuild_v1/README.md`:** it says the original files "were lost". It was generated on 2026-12-15 from a checkout without the 2026-12-03 commit, which was merged on 2026-12-17 (`721173af5`). For the paper's execution the statement is still true. The generated README was not edited; the clarification is in `PROVENANCE.md`.
- **Effect on an offline replay:** the guard files of the `%%needs_saved` cells now exist, so an offline replay of the main hard notebook would use the **second-execution** CSVs (80.6) and write to `results/_derived/blocksworld_hard/notebook/`. This was not run.
- **Token accounting:** unchanged. `results/_derived/blocksworld_usage_audit.csv` and the two `scripts/audit_*_usage.py` were kept.
  - RAP run 1 (502): 10,205 responses, 5,745,189 tokens, 44,937.2 s (12.48 h) of summed successful request time.
  - RAP run 2: 6,238 responses, 3,718,184 tokens, 35,108.5 s (9.75 h). It is incomplete and separate.
  - The meter totals (20,464 calls, 10.0M tokens) are not real usage.
  - For the hard set, full token usage of the CoT and RAP runs was not saved.

## 4. Fixes

### 4.1 `README.md` (updated in place, not rewritten)

New sections:
- research goal and paper title;
- where the data comes from;
- what runs offline and what needs the API or the local archive;
- where the authoritative results are;
- regenerating tables and figures;
- original runs, repairs, recovery runs and rebuilds;
- time-limited and machine-dependent results;
- differences from the paper's implementations;
- third-party code;
- known fresh-clone limitation;
- this clean-up.

The folder table was extended (`Presentation/`, `docs & reports/`, archive subfolders, `reports/`).

Stale statements fixed:
- **BLR-850 citation:** it is no longer a "TODO". BLR-850 on Zenodo, DOI 10.5281/zenodo.23014070 (v1 10.5281/zenodo.20094411), CC BY 4.0. This was checked against `data/SOURCES.json` and `scripts/verify_datasets.py`.
- **Hard-set per-problem files:** the README no longer says they "are not included". It now says that the files matching the paper's numbers were never committed, while CSVs from two other executions are kept.
- **REPAIR_REPORT paths** now point to `reports/`.
- **The `%%needs_saved` description** now says the guard files exist.

### 4.2 `results/INDEX.md` (extended, still the single source of truth)

- **Every row now gives:**
  - arm and dataset;
  - search;
  - origin of the functions or method;
  - number of instances;
  - main result;
  - run type (original / recovery / repaired / rebuilt / notebook outputs only);
  - authoritative path;
  - notebook or script;
  - whether reproducing it needs API calls.
- **Rows added:**
  - Game of 24: Appendix A verification, development history, the puzzle-1350 diagnostic;
  - Crosswords: data audit, seed 22 defect;
  - PrOntoQA: frozen ID files (seed 42 and 43), CoT pilots, RAP folders;
  - BlocksWorld 502: mock outputs, token accounting;
  - hard set: the three executions;
  - SATLIB: retry files;
  - Boxoban: checksums and selection.
- **A "paper headline numbers" table** was added, listing where each number is checked.

`reports/RESULTS_INDEX.md` was not created, so there is only one index.

### 4.3 `.gitattributes`

- **Comment fixed:** the comment now points to `reports/REPAIR_REPORT_2026-11-16.md`, which exists again.
- **Existing rules unchanged:** no existing rule was changed.
- **Rules added (only adds attributes):**
  - `-text` for `archive/haleema_2026-12-01_second_execution/**` and `archive/blocksworld_hard_other_execution_2/**`;
  - `text eol=crlf` for 8 files whose **CRLF** bytes are pinned by SHA-256 or compared byte for byte by a test, while Git stores them as LF (see §6.3):
    - `results/blocksworld/fresh_tos/attempt_0{1,2,3}/successor_final.py`
    - `results/boxoban/tos_state_budget_500k_v1/manifest.json`
    - `results/boxoban/tos_state_budget_500k_v1/runs/{reference,seed_11,seed_22,seed_33}.jsonl`
- **Effect of the `text eol=crlf` rules:**
  - The committed blobs and the bytes on this disk do not change, and `git status` shows these files as clean.
  - A fresh clone now checks them out with the pinned bytes. Without these lines, 4 tests fail on a fresh clone (§7).
  - To undo them, delete the last block of `.gitattributes`.

### 4.4 `.gitignore`

- **Added:** `Thumbs.db`, `desktop.ini`, `~$*` and `__MACOSX/`.
- **Already ignored:**
  - `.env` and `.env.*` (but not `.env.example`);
  - virtual environments, caches and `.ipynb_checkpoints`;
  - `.DS_Store`, `*.bak`, `_replay/`;
  - `data/boxoban/raw/`;
  - the key file named in the brief.
- **`git check-ignore -v` over `results/`, `data/`, `scripts/` and `notebooks/`:**
  - every ignored file is matched by a deliberate rule: the raw-log archive (Game of 24 ToT, crossword DFS, Game of 24 CoT), `data/boxoban/raw/` (1,506 files), `audit.sqlite`, the arXiv `.bin` and `__pycache__`;
  - **no evidence file is hidden by a template pattern** (`*.log`, `lib/`, `var/`, `build/`, `downloads/`, `parts/`, `*.manifest`, `*.spec`, `.cache`);
  - the deliberate `!` exceptions are tracked.
- **Not ignored as a whole:** `results/`, `*.json` and `*.csv`.

### 4.5 Links and paths

All 63 Markdown files were link-checked.

Fixed:
- the README REPAIR_REPORT links;
- the README line that pointed to the deleted `blocksworld 1` folder.

The remaining unresolved targets are deliberate:
- historical paths quoted in the restored REPAIR_REPORTs (e.g. `results/combined_overview.csv`, `results/blocksworld 1/`);
- external files (`345hop_random_true.json`, `instances.csv`);
- `results/_derived/blocksworld_hard/notebook/`, which is created on replay;
- `llm_cache/`, which the README describes as not in the repository;
- a command quoted as a path.

No absolute personal path appears in code (`.py` files or notebook cell sources).

### 4.6 Dependencies

`requirements.txt` is complete for the offline code. Installed versions match it exactly. `backoff`, which is needed by upstream `tot.models`, is not required, because the runners replace `tot.models`.

## 5. Security

- **Secrets:** scanned for keys, tokens, passwords, `Authorization` headers and Azure keys.
  - In the tracked tree: 0 findings.
  - In the full history (45,530 text blobs on all refs; binary PDF, DOCX and PNG skipped): 0 findings.
  - Long hex strings are labelled MD5 or SHA-256 checksums. Long base64 strings are inside PNG outputs.
  - The tests use dummy keys.
  - **No key rotation is needed on the evidence found.**
- **`.env` and `awwab_key_gpt-6-luna.docx`:** `git log --all -- <path>` is empty for both. They were never committed, and neither was opened. The only `.docx` in history is the BlocksWorld report draft.
- **Identifying information (reported, not edited, because it is evidence):**
  - **Azure endpoint hostname:** in 192 tracked files (saved request records, e.g. `results/crosswords/*/attempt_*/`, and 4 notebooks).
  - **Personal absolute paths (macOS `/Users/…`, Windows `C:\Users\…`):** in notebook outputs:
    - `01_awwab_game24_crosswords` 64;
    - `02_maryam_prontoqa` 32;
    - `02_maryam_prontoqa_tos` 22;
    - `02_maryam_satlib_tos` 22;
    - `02_maryam_prontoqa_cot` 14;
    - `03_haleema_…_v6` 7;
    - `04_haleema_…_hard100` 5;
    - `00_test_azure_api` 2;
    - archived copies: 4, 5, 4, 4 and 30 (`archive/initial_tests/01_…_old`).
  - **Names:** team members' names appear in notebook names, `README.md`, `docs & reports/` and Git authorship.

  These are fine while the repository is private. Before any anonymous link for double-blind review, use an anonymised export, not this repository.

## 6. Checks and open items

### 6.1 Offline checks run

- **`scripts/verify_datasets.py`:** **PASS, 513/513 source checksums.** Run on this working tree, on the copy with the local archive and on the fresh clone.
- **Manifest and hash checks:** all pinned hashes checked by the tests pass (§7).
- **Notebooks:** all parse as JSON, and the code cells pass `ast` (§3.1).
- **Paper numbers recomputed from saved files with read-only scripts:** all match. The list is in `results/INDEX.md` → "Paper headline numbers":
  - 15 published + 29 generated pairs; 40/44 solve their full benchmark;
  - Game of 24 published runs 3–5: 1,361/1,362 (missing 1350);
  - hard set:
    - published GBFS 80.8 (notebook outputs only; the CSVs give 80.6, which is expected);
    - BFS 25;
    - generated GBFS 0, 100, 100, 100, 0, and 86 and 95 after the goal-test repair;
    - CoT 4-shot 91.4, zero-shot 86.0, dataset text 81.2;
    - RAP 30 and 31;
  - rebuild 71, 78, 74, 72, 78, and 79, 84, 82, 86, 84 with a 600 s cap;
  - Boxoban 13, 38, 49, 60 of 60;
  - SATLIB:
    - BFS 47, 47, 47, 59, 47;
    - with attempt 4: DFS 62, DPLL 87, CDCL 98, 0 incorrect;
  - BlocksWorld 502:
    - CoT 96.5 ± 0.4 / 97.1 ± 0.5;
    - RAP run 1 435/502.

### 6.2 Open items (not changed)

1. **`data/SOURCES.json`:** still has a `TODO(Haleema)` source field on the `data/blocksworld_hard/manifest_sha256.json` entry. It is a hashed manifest file, so it was not edited.
2. **`.vscode/settings.json`:** contains only `{"python.terminal.useEnvFile": true}`. This is not personal, and it makes VS Code terminals load `.env`. Kept; you can drop it from the repository if you prefer.
3. **`cot_run02_results.csv.tmp`:** tracked despite the `*.tmp` rule (§2.4).
4. **`archive/initial_tests/test_24_dataset.py`:** errors with `FileNotFoundError: archive/initial_tests/data/game24/24.csv`. It is an archived smoke test that assumes its old location. This predates the clean-up and was left unchanged.
5. **Scripts that nothing references by name. All were kept; they are one-off notebook builders or audits:**
   - `scripts/insert_game24_tot_upstream_cells.py`
   - `scripts/update_game24_tos_notebook.py`
   - `scripts/seeded_crossword_case_audit.py`
   - `scripts/seeded_game24_semantic_audit.py`
   - `scripts/seed_compatibility_probe.py` (a one-shot Azure probe that makes a paid call; do not run it)
6. **The 12,758 stale-index files** (§6.3).
7. **Paper source `.bin` for two crossword tests:** the arXiv source (`third_party/tos_paper/tos_2404_11833v3_source.bin`) is ignored. On a fresh clone the two transcription tests skip until it is downloaded (see `third_party/tos_paper/SOURCES.md`).

### 6.3 Line endings on this PC (pre-existing)

- **What:** 12,758 files with the `-text` attribute (almost all under `results/`) are CRLF on this disk but LF in Git.
- **Why `git status` shows them as clean:** the index stat cache was written before they changed, so Git never re-reads them. Their committed content is correct.
- **Risk:** if Git ever refreshes the index (for example after `git update-index --refresh`, or when a GitHub Desktop operation touches the index), it may list thousands of them as modified. **Do not commit such a list.** Those changes are line endings only.
- **Bytes pinned in CRLF:** 7 of these files have their CRLF bytes pinned by other files, and an eighth (`fresh_tos/attempt_02/successor_final.py`) is compared byte for byte with a copy that was committed as CRLF. The `text eol=crlf` rules in §4.3 make a fresh clone reproduce those bytes.
- **No other stale file** is pinned or copied byte for byte. This was checked by comparing each stale file's disk SHA-256 with the committed SHA-256 of every tracked file.

## 7. Offline test results

All runs were in temporary copies outside the repository, offline: no API keys in the environment, `HTTP(S)_PROXY` set to a closed port, `PYTHONDONTWRITEBYTECODE=1`. A snapshot before and after every run showed **0 files created, changed or deleted**.

| Module | A: with the local archive | B: fresh clone, before the `.gitattributes` fix | B′: fresh clone, with the fix (what a clone of the committed branch sees) |
| --- | --- | --- | --- |
| `blocksworld_goal_repair_502/test_repair_offline` | 15 pass | 14 pass, **1 fail** (`test_only_goal_changed`: CRLF vs LF) | 15 pass |
| `blocksworld_hard_rebuild/test_expansion_compare_offline` | 5 pass | 5 pass | 5 pass |
| `blocksworld_hard_rebuild/test_goal_repair_offline` | 13 pass | 13 pass | 13 pass |
| `blocksworld_hard_rebuild/test_rebuild_offline` | 12 pass | 12 pass | 12 pass |
| `boxoban_tos/test_offline` | 4 pass | 4 pass | 4 pass |
| `boxoban_tos/test_state_budget_offline` | 4 pass | 4 pass | 4 pass |
| `boxoban_tos/test_state_budget_large_offline` | 8 pass | 5 pass, **3 errors** ("1000k manifest differs") | 8 pass |
| `game24_tot_upstream/test_offline` | 14 pass | 14 pass | 14 pass |
| `crossword_tos_paper/test_offline` | 10 pass | 9 pass, 1 skip † | 9 pass, 1 skip † |
| `crossword_tos_paper/test_revision_offline` | 9 pass | 8 pass, 1 skip † | 8 pass, 1 skip † |
| `crossword_tot_upstream/test_offline` | 13 pass | 13 pass | 13 pass |
| `crossword_tot_upstream/test_format_adaptation` | 9 pass | 8 pass, 1 skip ‡ | 8 pass, 1 skip ‡ |
| `crossword_tot_upstream/test_recovery` | 7 pass | 2 pass, 5 skip ‡ | 2 pass, 5 skip ‡ |
| `archive/initial_tests/test_24_dataset` | 1 error § | 1 error § | 1 error § |
| **Total (124 tests)** | **123 pass, 0 fail, 0 skip, 1 error** | **111 pass, 1 fail, 8 skip, 4 errors** | **115 pass, 0 fail, 8 skip, 1 error** |

† The arXiv paper source `third_party/tos_paper/tos_2404_11833v3_source.bin` is not in the repository (ignored; it can be downloaded).

‡ Needs the local raw-log archive (`results/crosswords/tot/upstream_dfs_value_format_v1/puzzle_02/cache_after.json`, see `reports/evidence_archive_handoff.md`).

§ Pre-existing path assumption of an archived smoke test (§6.2, item 4).

**Copy A** is the working tree after the clean-up, with the ignored files (the local archive), but without `.git`, `.env` and the key file. **Copy B** is a `git clone` of this repository with the clean-up changes applied. The clone ran without any team member's absolute path: all scripts resolve paths from their own location.

## 8. Paper: possible conflicts

1. **Hard BlocksWorld, published-function GBFS 80.8:** it can be traced only to the saved outputs of `notebooks/04_haleema_blocksworld_hard100.ipynb`. The per-problem CSVs in the repository give 80.6 (second execution) and 78.2 (other execution 2). If the paper says the released CSVs reproduce 80.8, or does not say where 80.8 comes from, add a sentence. "CSVs from two other executions are kept separately" is now true. They are in `results/blocksworld_hard/` and `archive/blocksworld_hard_other_execution_2/`.
2. **Hard-set CoT (91.4, 86.0, 81.2) and RAP (30, 31):** these are notebook outputs only. Their per-problem files and full token usage were not saved. The paper should not imply released per-problem files or measured costs for these runs.
3. **`results/blocksworld_hard_rebuild_v1/README.md`:** it says the original files "were lost". Only the paper run's files were never committed. Do not quote "lost" in the paper.
4. **An offline replay of the main hard notebook** now shows 80.6 (it uses the second-execution CSVs) in `results/_derived/`, while the notebook's saved outputs show 80.8. If the paper describes the offline replay, mention this.
5. **Token use for BlocksWorld 502 RAP** must use 5,745,189 tokens, 10,205 responses and 12.48 h for run 1, not the meter totals (20,464 calls, 10.0M tokens). Please check the paper's text against this. The paper is not in the repository, so it was not checked here.
6. **"All 513 dataset checksums match":** confirmed (513/513).
7. **Machine details:**
   - the second execution's kernel was Python 3.14.10, on a different macOS project folder;
   - the rebuild used Python 3.12.10 on Windows.

   If the paper gives one software environment for "the" hard-set run, it applies to the paper run only.
