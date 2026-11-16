# Repair report – offline reproducibility (2026-11-16)

Branch: `fix/offline-reproducibility` (not pushed, no PR). It starts from `origin/main` = `7aad145d` ("SATLIB").
One commit per item; follow-up commits carry the same item number.

**Important first finding:** the local checkout was two commits behind GitHub. The SATLIB notebook, `results/satlib_tos/`, Haleema's completed BlocksWorld notebook and `results/blocksworld/` only existed in `origin/main` (commits `6bc3acba` "haleema blocksworld files" and `7aad145d` "SATLIB"). I fetched (read-only) and started the branch from `origin/main`.

**Hard rules kept:** no API client was created and no paid call was made. Every notebook check ran in a scratch clone with no `.env`, with `openai` replaced by a stub that refuses to build a client and with all non-local network connections blocked. No committed result file was edited or regenerated in place. The only things moved were the stale files named in item 11 (moved to `archive/stale_derived/`, not deleted).

## What changed, per item

| Item | Commit(s) | What was done |
| --- | --- | --- |
| 1 RAP folders | `08cfabeb` | The four `results/prontoqa/rap_mcts_*` folders (15,511 files, about 54 MB, largest file 15 KB) were deleted by accident in `7aad145d`. Restored from `7aad145d^`. Checked: run 1 = **93/100**, run 2 = **97/100** correct. No size problem for GitHub; no LFS. |
| 2 SATLIB archive | `e04ac7f8` | `uf100-430.tar.gz` was never in Git history. Added `scripts/fetch_satlib.py` (downloads from the official SATLIB page, checks the SHA-256 against `satlib_sample_seed42.json`, keeps nothing on a mismatch). **Tested:** the download worked, SHA-256 matched `7f691acb…`, all 22 sampled files are inside. The archive is now committed like the other four. |
| 3 Personal paths | `f3addb3d` | SATLIB cell 2 now walks up to the folder with `data/` and `notebooks/`. A full scan of code (not outputs) found only one other case, a commented line in `archive/initial_tests/00_shared_experiment_template.ipynb` (fixed). The two test scripts are item 4. |
| 4 Temp-file tests | `89cf7e6d` | The paper source was not in the repo. Tests now read `third_party/tos_paper/tos_2404_11833v3_source.bin`, check SHA-256 `8febe2d8…` (recorded in `published_prompts.json` and `third_party/tos_paper/SOURCES.md`), and **skip** with a message if missing (a wrong hash **fails**). The paper-source checks became their own tests, so the saved-request checks now always run (before, they crashed). Results: 19/19 OK with the file (I downloaded it from arXiv; the hash matched); 17 OK + 2 skipped without it. The file is git-ignored (authors' source). |
| 5 Line endings | `1cddd9b4`, `e57515a5`, `524d101f`, `46cc3c4e` | See the section below. |
| 6 Execution order | `66cacfd3` | Offline cells load saved files when a paid/skipped cell did not create a variable: `cot_pilot_results` (from `cot_pilot_first10.csv`) in both PrOntoQA CoT notebooks, the CoT question-0 reply, the structured-CoT pilot, saved generated functions (ToS, SATLIB), ToS attempt 1 results, RAP set-up, Haleema's helper settings, Awwab's crossword CoT summary (old cell 210, now shows the saved summary) and crossword comparison. |
| 7 Offline guard | `ebb31215`, `d59adff3` | `scripts/offline_mode.py` + the same top cell in every notebook (`RUN_PAID = False`, `RERUN_LOCAL = False`). Paid cells start with `%%paid` (code otherwise unchanged), local re-runs that would rewrite saved results start with `%%rerun`, cells that need git-ignored raw logs start with `%%needs_local_archive`. While offline, `results/` is read-only for the notebook (only `results/_derived/` is writable). Haleema's RAP `run_repeats` cell and all "RUN CELL" cells are `%%paid`; her cell that re-set `RUN_PAID = False` now keeps the top value. Offline cells that only needed the deployment name now read it from saved records (no `.env`); Boxoban `freeze()` checks its manifest without `.env`; the crossword ToT offline tests use saved settings when `.env` is missing. |
| 8 Error notes | `cb52b93e` | Notes above the saved `FileExistsError` (Maryam's ToS notebooks), the ToT `ProtocolError` (old cell 140) and the two crossword pilot-gate errors. Haleema's `KeyboardInterrupt` is explained by the item 12 note. **Cell 140:** not a line-ending mismatch. The recomputed v5 manifest hash equals the saved `compatibility.json` (status `passed`); the saved error is from an earlier run before the compatibility check had passed. (On a fresh Windows clone *before* item 5, a different error, "Pinned upstream file hash mismatch", would appear; item 5 fixes that.) |
| 9 Offline runs | (results below) | All 8 notebooks pass. |
| 10 Usage audit | `af435f86` | `results/_derived/blocksworld_usage_audit.csv`, made by `scripts/audit_blocksworld_usage.py`. See below. |
| 11 BlocksWorld summaries | `e5ba2ce9`, `9f9f0da0` | Stale `comparison_summary.csv`, `report_tables.md`, `plots/` and `results/combined_overview.csv` moved to `archive/stale_derived/`. New `scripts/rebuild_blocksworld_summary.py` writes `results/_derived/blocksworld/`. The notebook's results cells now write to `results/_derived/` too, and the combined-results cell no longer reads a count column (Game24 `method_comparison.csv` `valid` = 100) as true/false, which was the cause of the wrong 0.0. |
| 12 RAP run 2 | `ee99692f`, `436ca30b` | `scripts/replay_blocksworld_rap.py` re-runs Haleema's RAP code with a cache-only call (no API). It reproduces **all 502 rows of RAP run 1 exactly** (valid, plan, calls, failed calls). Run 2: **325** problems have every reply saved, so they finished: **283/325 valid** (`rap_run2_completed_ids.txt`). On the same IDs: published ToS 325/325, RAP run 1 284/325, CoT0 318/317/317, CoT4 315/313/316. 30 more problems have gaps but some later replies; they are listed in `rap_run2_uncertain_ids.txt` and **not** counted. Note added in the notebook with the required sentence. |
| 13 Goal check | `dab89219` | `scripts/check_blocksworld_fresh_goal.py` → `results/_derived/blocksworld/fresh_goal_check.csv`: attempt 1 pass, **attempt 2 fail**, attempt 3 pass (all 502 goals list only `on` facts). Note added in the notebook. Original 0/502 kept. |
| 14 SD labels, draft | `a1e2b9ab` | Notebook printed `pstdev` / `np.std` (population SD). Both prints/tables now say "population SD (ddof=0)" and add the sample SD (ddof=1); table and error bars use the sample SD. Draft `.docx` moved to `docs & reports/drafts/`. |
| 15 Clean-up | `2125ca6c` | 4 tracked `.DS_Store` removed, `.DS_Store` ignored. `blocks_instances 2/` and `blocks_instances.zip` removed after checking: same 502 names and identical committed bytes; `diff -r --strip-trailing-cr` shows no difference; the ZIP has the same 502 `.pddl` files byte-for-byte plus 503 macOS `__MACOSX` entries. Secret scan: no `.env`, keys, `sk-` keys or auth headers tracked. `.env.example` added. |
| 16 requirements.txt | `d68e0af4` | Direct imports of `notebooks/` and `scripts/`, pinned to the Python 3.12.10 install (there was **no `.venv`** in the repo). Tested: fresh venv + `pip install -r requirements.txt` → `pip check` OK, and all 8 notebooks pass offline with that venv. |
| 17 INDEX + README | `35da6764` | `results/INDEX.md` (every requested experiment, label, folder, headline number, replay notebook/script) and a new `README.md`. |

## Item 5 – line endings (details)

What I found: Git stored every text file as LF. Windows clones (`core.autocrlf=true`) turned them into CRLF, macOS/Linux clones did not. Our recorded hashes were a mix:

- about 1,170 files (datasets, pinned third-party code, our pinned scripts, most results) were hashed as **LF** → a fresh **Windows** clone failed them (e.g. 509 dataset hashes, the ToT v5 pinned-source check, the crossword offline tests: 8 failures + 2 errors);
- 3 data files (`data/crosswords/crossworld.csv`, `data/boxoban/audit.json`, `data/boxoban/file_manifest.json`) and 35 results files were hashed as **CRLF** → a fresh **macOS/Linux** clone failed them.

What I did:

1. `.gitattributes`: `data/**`, `*.cnf`, `*.pddl`, `third_party/**`, `scripts/**`, `results/**` (incl. `results/**/*.json` and `*.py`) are `-text`; `*.tar.gz`, `*.zip` binary.
2. The 3 CRLF-hashed **data** files: re-added their original on-disk bytes (which equal the recorded hashes) so Git now stores CRLF. Only these three paths were renormalised; **`results/` was not renormalised**.
3. The 35 CRLF-hashed **results** files (Boxoban manifest/selection/checks/run logs/seed sources, seeded raw responses for Game24/Crosswords/Boxoban, `fresh_attempt_01_all1362.csv`, the ToT v5 `pilot/result.json`) get `text eol=crlf`. Checkout then writes CRLF on every OS, which gives back exactly the hashed bytes; the committed files are unchanged.
4. Raw-byte checks are kept. Where a check fails, the message now also shows a separate `raw_sha256_match` / `normalised_text_match` label (`scripts/hash_compare.py`; used in `verify_datasets.py`, the ToT runner, the seeded runner and the Boxoban scripts). No check was disabled. Pinned scripts (whose own hashes are recorded) were not edited.

Verified in two fresh clones (`autocrlf=true` and `false`): all 1,205 files that have a recorded hash give the recorded bytes; `verify_datasets.py` passes; the ToT v5 manifest matches; the crossword offline tests pass in both.

## Item 9 – offline notebook runs

Fresh clone of the branch, no `.env`, `RUN_PAID = False`, safety net on, **without** `--allow-errors` (any error stops the run). Command (in `notebooks/`): `python -m nbconvert --to notebook --execute --ExecutePreprocessor.timeout=7200 --output <name>_check.ipynb <notebook>` (`jupyter` is not on PATH here; `python -m nbconvert` is the same tool). Executed copies were written to a scratch folder; the committed notebooks were not overwritten. Boxoban raw data was present (as after the documented download step).

| Notebook | Result | Time |
| --- | --- | --- |
| `00_test_azure_api.ipynb` | PASS | 21 s |
| `01_awwab_game24_crosswords.ipynb` | PASS | 35 s |
| `02_maryam_prontoqa.ipynb` | PASS | 24 s |
| `02_maryam_prontoqa_cot.ipynb` | PASS | 22 s |
| `02_maryam_prontoqa_tos.ipynb` | PASS | 18 s |
| `02_maryam_satlib_tos.ipynb` | PASS | 12 s |
| `03_haleema_blocksworld_completed_v5.ipynb` | PASS | 41 s |
| `04_boxoban_tos_extension.ipynb` | PASS | 15 s |

After the runs, `git status` of the clone showed **no changed or new files under `results/` or `data/`** (only new files in `results/_derived/`). The same 8 passes were repeated with the fresh `requirements.txt` venv.

I also ran Awwab's notebook again with the ~48,000 git-ignored raw logs copied into the clone (as on a computer that has the local evidence archive). This found one more cell that needed `.env` (the crossword ToT `offline_audit()` call; fixed in a follow-up commit). After the fix: 0 errors, all 7 `%%needs_local_archive` cells ran from the saved logs (for example "Saved calls replayed without new API cost: 324"), all 29 crossword ToT offline tests passed, and no file under `results/` changed.

For comparison, the **original** notebooks run offline the same way (with `--allow-errors` so every cell was tried) had 181 error outputs in total (a few came from running three notebooks at the same time) and **changed 42 tracked result files** (e.g. `tos_run*_all1362.csv`, BlocksWorld `tos_run*_all502.csv`, SATLIB evaluation JSONs, seeded `aggregate.json`). That is why offline mode makes `results/` read-only.

## Item 10 – usage audit result

| Run | CSV calls | CSV tokens | Unique saved responses | Tokens in responses |
| --- | ---: | ---: | ---: | ---: |
| CoT zero-shot ×3 | 502 each | 241,343 / 245,616 / 245,528 | 502 each | same |
| CoT 4-shot ×3 | 502 each | 735,181 / 731,936 / 730,529 | 502 each | same |
| RAP run 1 | 20,464 | 10,026,268 | 10,205 | 5,745,189 |
| RAP run 2 | unknown (no CSV) | unknown | 6,238 | 3,718,184 |

- CoT "about 0.24M tokens per run (zero-shot) and 0.73M (4-shot)": **holds**.
- RAP run 1 "20,464 calls, about 10.0M tokens": these numbers are in the CSV, but they are **method calls, not paid requests**. `LLMMeter` counts a cache hit (the same prompt asked again in the same run) as a call and adds its saved tokens again. Run 1 was started once (no resume), so the difference comes from repeated prompts. Paid usage is at least **10,205 requests / 5.75M tokens** (failed calls that were retried are not saved, so their cost is unknown). **The paper should not quote 20,464 / 10.0M as API usage.**

## Numbers that differ from the expected values

All expected values matched: CoT zero-shot 485/482/486, CoT 4-shot 490/486/486, RAP run 1 435/502, fresh ToS 502/0/502, published ToS 502/502 (×5), RAP PrOntoQA 93/100 and 97/100, CoT token totals.

Differences / new facts:

- RAP run 1 API usage (above): 10,205 paid responses and 5.75M tokens, not 20,464 / 10.0M.
- RAP run 2: 283/325 on the problems it finished (strict rule; 30 uncertain problems not counted).

## What I could not fix, or what needs your decision

1. **Raw API logs are not in Git.** About 48,000 git-ignored files under `results/` (Game24 ToT/CoT raw requests and responses, crossword ToT call logs and caches). On a fresh clone, 7 cells in Awwab's notebook are skipped (`%%needs_local_archive`) because of this. The summaries are in Git. To make these cells replay for a marker, the team must decide whether to commit these files (large) or share an archive.
2. **Local line-ending state on this computer.** About 23,000 results files are CRLF on disk here but LF in Git. With the new `.gitattributes`, Git may show them as "modified" if it ever re-reads them. They are not real changes; **do not commit them**. A fresh clone does not have this problem. (Re-checking them out would rewrite the local copies to the committed bytes; I did not do that because `results/` is read-only.)
3. **35 results files hashed as CRLF** are handled with `eol=crlf` instead of being re-committed with CRLF bytes, because changing committed results was not allowed. If you prefer, they can be re-committed with their CRLF bytes later (the list is in `.gitattributes`).
4. **Paper source for two crossword tests** is not committed (authors' file). Without it those two tests skip.
5. **Saved notebook outputs were kept as they were** (rule: don't overwrite with executed copies). So old outputs still show the previous NameErrors, the old "std" prints and the stale ToS-only tables. The code under them is fixed; a re-run shows the new output.
6. `results/blocksworld/comparison_per_problem.csv` and `comparison_by_plan_length.csv` are also ToS-only (stale) but were not in the item 11 list, so I left them in place.
7. The crossword **original-code DFS ToT** batch was never run (blocked by the pilot gate), so there is no headline number for it, only the pilot and the separate value-format arm (6/20 → 7/20).
8. `requirements.txt` versions come from the system Python, because there was no `.venv`.

## Things to know about how I worked

- While building the RAP replay, my first version executed a notebook cell that rewrites `results/blocksworld/shared_subset.json`. It rewrote the local file with the same content but CRLF line endings. It was never committed, and I restored it with `git checkout`. The script now removes that write and runs with `results/` read-only (commit `436ca30b`).
- To test the crossword ToT tests without a key, I renamed your `.env` for a few seconds and then renamed it back (I did not read it). Later tests used a patched loader instead.
- The commits for items 7, 6 and 8 were re-created once locally (before any push) so that new notebook cells get stable IDs.
