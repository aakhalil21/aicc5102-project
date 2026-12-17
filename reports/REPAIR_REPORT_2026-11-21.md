# Repair report – Haleema's BlocksWorld v6 and hard-set notebooks (2026-11-21)

Haleema could not push, so Awwab copied her two notebooks into the repo by hand. This report says what we changed to merge them without losing the 2026-11-16 repair. Nothing was committed or pushed; Awwab reviews the diff and commits.

**Hard rules kept.** No API client was created and no paid call was made. Every notebook check ran with `openai` replaced by a stub that raises on import, and with non-local network connections blocked. No file under `results/` that existed before was changed (checked by SHA-256, see the end). Derived files went only to `results/_derived/`.

## Step 0: what was in the repo

| Item | Found? |
| --- | --- |
| `data/blocksworld_hard/` (`domain_bw.pddl`, `prompts.json`, 850 `ground_truth/instance-*.pddl`) | yes, in the right folder (not in `data/data/blocksworld/`), no `__MACOSX/` or `._*` files |
| `results/blocksworld_hard/` | **no** |
| `results/blocksworld/checkpoints/` | **no** |
| `results/blocksworld/rap_s0/`, `rap_s1/` | 10,205 and 6,238 files (unchanged). Haleema's laptop has 10,214 and 6,923. |
| Haleema's copies of `rap_s0_results.csv`, `cot*`, `tos_*` | **no** (only the two notebooks were copied) |

Haleema's two notebooks are kept unchanged in `archive/haleema_2026-11-21/` with their SHA-256 in its `README.md`. The repaired v5 moved (with `git mv`) to `archive/blocksworld_v5_repaired/`.

## Part A: the 502-problem notebook (v6)

Haleema's v6 was built from her **pre-repair** v5. So it had lost the offline mode, all `%%paid` / `%%rerun` markers, the two notes, the sample SD and the derived-file paths. It also brought back two old write bugs: it rewrote `shared_subset.json` every time, and the results cell wrote tables and plots into `results/blocksworld/`.

The new `notebooks/03_haleema_blocksworld_completed_v6.ipynb` is built from Haleema's v6, cell by cell (matched by cell ID against the repaired v5):

| Cell (ID) | Change | Why |
| --- | --- | --- |
| intro (`aded70ef`) | "51-hour run left no CSV" now says RAP **run 2**; a merge note added | the text blamed the wrong run |
| `f4236990`, `5c3851f6` | offline-mode markdown and switch cell put back (from v5) | repair item 7 |
| `8aad51ef` | `shared_subset.json` is written once and compared, never overwritten (v5 code) | v6 rewrote it every run |
| `8f3c625c` client, `probe_dec` | `%%paid` | they need the key / make calls |
| `88f34bb0` | offline replay values (deployment from `run_settings.jsonl`) put back | needed without `.env` |
| `sw_code` | `RUN_PAID = globals().get(...)` (keeps the top switch); a cache hit now sets `rec["_cache_hit"] = True` **in memory only**; `LLMMeter` also counts `paid_calls` and `paid_*_tokens`; new `OUT_DIR_OVERRIDE` (default `None` = old behaviour) | A5; cache keys and cache files are unchanged |
| `pc_code` | `run_repeats` prints population SD, **sample SD (ddof=1)** and n; `run_checkpointed` uses `OUT_DIR_OVERRIDE` when set | the paper's ± values are sample SDs; lets 6b write only to `_derived/` |
| `dc89f4df` | oracle re-run only when `RUN_PAID` or `RERUN_LOCAL` (v5 guard) | v6 always re-ran it and rewrote the saved CSV |
| `run5_code`, `ef_code`, `dry_code` | `%%rerun` | they rewrite saved files |
| `5997b39b` | "Note on fresh ToS attempt 2 (0/502)" put back | lost in v6 |
| results (`ee36f91b`) | v6's version kept (partial runs, paired table, more colours) plus: files go to `results/_derived/blocksworld/notebook/`; sample SD; **ToS (our model's code) shown per attempt** (502, 0, 502), not 66.7% ± 57.7; column renamed "method calls (incl. cache reuse)"; a new table puts the **paid responses (unique saved)** from `results/_derived/blocksworld_usage_audit.csv` next to them | A5, A6, repair item 11 |
| paper comparison (`8fc0ba2a`, `5f954ce2`) | "our own model's attempts (5 runs)" → 3 attempts, one by one; "the 502 run already took 51 h" → "RAP run 1 alone took about 15 h" (from the logged start times); Table B shows method calls **and** paid responses (RAP run 1: 20,464 vs 10,205); output to `_derived/` | A5, A6 |
| combined results (`c31973c2`) | v5 version (writes to `_derived/`, does not read a count column as a success flag) | repair item 11 |
| RUN CELLs 1-7, 6c, 4b/5b/7b | `%%paid` (code unchanged; RUN CELL 1 still sets `RUN_PAID = True`, but Run All never reaches it) | A2 |
| `b484601f` | "Note on RAP run 2" put back (instructor-approval wording), plus the update about the new paid calls in v6 | A4 |
| `f970d334`, `122d19b3` (RUN CELL 6b) | text corrected: run 1 is complete (435/502, CSV in the repo); the interrupted run is **run 2**. 6b now replays **`rap_s1`** in `CACHE_ONLY` mode, is `%%needs_local_archive results/blocksworld/checkpoints/rap_s1.jsonl`, writes only to `results/_derived/blocksworld/rap_s1_cache_replay_<date>/`, and points to `scripts/replay_blocksworld_rap.py`. It never touches `rap_s0_results.csv`. | A3 |
| `55ba815c`, `3474e00b` | notes: 6c targets run 1, which is already complete; the 5-run cells were never run | A6 |
| token audit (`be645882`) | writes `results/_derived/blocksworld/token_audit.csv` (was `results/blocksworld/`); explains that its "calls" are unique saved responses | rule 2 |

Kept from v6: `run_checkpointed` and resume, `CACHE_ONLY` and `CacheMiss`, `write_rows` with the union of fields, `truncated` / `finish_reason` counting, the paired table, the token audit and the paper-comparison section. Haleema's saved outputs are kept for every cell whose code did not change, including all paid cells where only the marker was added (so her `KeyboardInterrupt` output of RUN CELL 6 is still there). The 10 cells whose code changed got fresh offline outputs.

**Tested 6b.** In a scratch copy with the repo's `rap_s1/` cache and a dummy checkpoint, 6b gave **325 problems, 283 valid**, the same IDs, plans and call counts as `scripts/replay_blocksworld_rap.py`, and `paid_calls = 0` for all rows (every answer came from the cache).

## Part B: the hard-set notebook

`notebooks/04_haleema_blocksworld_hard100.ipynb`:

| Cell (ID) | Change | Why |
| --- | --- | --- |
| intro (`c000`) | exact vs adapted paragraph; "5 runs" for ToS-paper = 5 published pairs | B6 |
| `h_off_md`, `h_off_code` (new) | offline mode, same as the 03 notebook | B1 |
| `c001`, `c002` | `_find_hard_data` uses only `data/blocksworld_hard/` and raises a clear error otherwise (no `rglob`); provenance TODO and the domain-file inconsistency documented; `results/blocksworld_hard/` is not created while offline; new `DERIVED = results/_derived/blocksworld_hard/` | B1, B2 |
| `c012` | `sample_100.json` written once and compared; offline without results it goes to `_derived/` | it was rewritten every run |
| `c014` | if `reference_100.json` is missing and we are offline, it is **not** recomputed (836 s) | B3 |
| `c018`, `c020` | `RUN_PAID` keeps the top switch; without `.env` the deployment name comes from `run_settings.jsonl` or `saved_azure_settings()` so cache keys match; cache-hit flag and paid counters as in A5 | B1, B9 |
| `c022`, RUN CELLs 1-8 | `%%paid` (RUN CELL 1 hard-codes `RUN_PAID, ..., FULL_RUN_OK = True`) | B1 |
| `c026` | `run_repeats` prints the sample SD (ddof=1) and n | B8 |
| `c036`, `c044` | `%%rerun` (1-1.5 h local search; dry run writes `mock/`) | they write result files |
| `c046`, `c050`, `c052`, `c054`, `06b5c904`, `c056`, `h_b5b7` | `%%needs_saved` (new magic in `offline_mode.py`): skipped until the saved hard-set results are in the repo | B3 |
| `c048` | imports `pandas` / `numpy` itself | the cell that imported them may be skipped |
| results (`c050`) | rewritten: tables to `_derived/.../notebook/`; only **complete** runs count as runs; partial runs listed apart (a stopped RAP run is read from `checkpoints/rap_s*.jsonl`, since it has no CSV); `setting` column (only ToS-paper BFS is exact); sample SD with n and 95% t-interval; "method calls (incl. cache reuse)"; failure group **"hit the 1,200 s cap"** from `total_seconds >= RAP_CFG["max_seconds"]` | B5-B9 |
| `h_b5b7` (new) | ToS-ours per attempt: goal test correct?, BFS solved, GBFS solved, heuristic passes, generation calls, tokens; RAP runs table (complete vs partial, capped problems) | B5, B7 |
| `c052`, `c054`, `06b5c904` | plots, report tables, easy-vs-hard and paper comparison to `_derived/`; ToS-ours per attempt (no mean); `setting` column; sample SD | B5, B6 |
| `c056` | `settings_table.md` to `_derived/`; reasoning-effort support read from the log when the probe did not run | B3 |
| `h_b6` (new) | "What differs between the 502 run and the hard set", built from `METHOD_LLM`, `RAP_CFG`, `TOS_LIMITS`, `COT_EXAMPLE_IDS` and the 502 `run_settings.jsonl` | B6 |
| `h_b4_md` (new, after RUN CELL 4) | goal-test note (see below) | B4 |
| `h_b7_md` (new, after RUN CELL 7) | RAP run 2 note (instructor-approval wording; not paying for runs 2-4) | B7 |
| `h_stale_md` (new) | warns that the saved outputs of sections 8-11 are from before the paid runs | B3 |

`tos_generate`, all prompts, `_request` / cache-key fields and the search limits are unchanged. All of Haleema's saved outputs are kept, because the results are not in the repo, so nothing could be re-run. Only the three new code cells have fresh outputs.

**Goal-test failure (B4).** Attempts 1 and 5 use `return state == goal_state`. Every hard goal lists only `on` facts, so the goal is never reached: 0/100 with BFS and GBFS. The generation loop tests the successor function and the heuristic, never the goal test. With a broken goal test GBFS cannot solve the 10 small heuristic test problems, so both feedback rounds told the model to rewrite the **heuristic**. `scripts/check_blocksworld_hard_ours_goal.py` → `results/_derived/blocksworld_hard/ours_goal_check.csv`: attempts 2, 3, 4 **pass**; 1 and 5 **fail**. For now it reads the goal code from the notebook's saved output (the CSV says so in a `source` column), because `tos_ours/` is not in the repo.

**Sections 8-11 tested on synthetic data.** Because the real results are missing, we made a fake `results/blocksworld_hard/` in an isolated scratch folder (valid plans from a simple planner, fake rates) and ran the notebook offline. All results cells ran, the re-check agreed everywhere, the partial RAP run was read from its checkpoint and kept apart, and every output went to `_derived/`. These fake numbers are not results and are not in the repo.

## Data (B2)

- `data/blocksworld_hard/manifest_sha256.json`: SHA-256 of all 852 files. Three entries added to `data/SOURCES.json`, with **source = TODO(Haleema)**.
- `scripts/verify_datasets.py` now also checks: manifest, no macOS files, 850 files with IDs 1-850, 50 per size (1-50 = 4 blocks ... 801-850 = 20), consistent states, no duplicates, goals with only `on` facts (1-18, median 9), 850/850 prompts match, seed 2026 gives the pilot IDs `instance-1, 126, 206, 302, 439, 509, 628, 749, 803`, and `prompts.json` SHA-256 `32f35503…e113c`. **All pass.**
- The domain-file inconsistency (`on-table` / `arm-empty` / `pickup` vs `ontable` / `handempty` / `pick-up`) is written in `data/SOURCES.json`, `data/README.md` and the notebook. The files were not edited.

## Scripts

| Script | Change |
| --- | --- |
| `scripts/offline_mode.py` | new `%%needs_saved <glob>` magic |
| `scripts/replay_blocksworld_rap.py` | reads the archived v5; `--suffix`; refuses to change an existing output (prints "unchanged" when equal). Re-run today: run 1 reproduced exactly (502 rows), run 2 = 325 / 283, all three output files unchanged. |
| `scripts/rebuild_blocksworld_summary.py` | `--suffix` (reads and writes suffixed files). Tested: the suffixed tables equal the saved ones. |
| `scripts/verify_datasets.py` | hard-set checks (above) |
| `scripts/check_blocksworld_hard_ours_goal.py` (new) | B4 |
| `scripts/audit_blocksworld_hard_usage.py` (new) | B9: unique saved responses and tokens (input, output, reasoning, truncated) per `llm_cache/<tag>`, next to the CSV method calls. Needs the cache, so Haleema must run it. |

## Numbers

| Number | Value | Source | Differs from paper/slides? |
| --- | --- | --- | --- |
| RAP run 2 (502), finished / valid | **283 / 325** (unchanged) | `_derived/blocksworld/rap_run2_*` | no. The paper and slides quote 283/325. v6 shows that run 2 got **new paid calls after the repair** (349 done at restart, at least 360/502), so the real finished count is now higher on Haleema's laptop. We cannot compute it without her files. |
| Same 325 IDs | published ToS 325 ×5; fresh ToS 325 / 0 / 325; RAP run 1 284; CoT0 318/317/317; CoT4 315/313/316 | `_derived/blocksworld/rap_run2_same_ids.csv` | no |
| RAP run 1 usage | 20,464 method calls vs **10,205 paid responses** (10.03M vs 5.75M tokens) | `_derived/blocksworld_usage_audit.csv` | v6's Table B printed "20,438" as LLM calls; now labelled method calls |
| Cache files on Haleema's laptop | `rap_s0` 10,214 (+9), `rap_s1` 6,923 (+685) | her v6 token-audit output | paid usage is **higher** than the 10,205 / 6,238 we report; see "unsure" |
| Hard set (preliminary, from saved outputs) | ToS-paper BFS 25 ×5 (**exact**); ToS-paper GBFS 77/83/83/78/83; ToS-ours BFS 0/25/25/25/0, GBFS 0/100/100/100/0; CoT0 87/90/81/85/87; CoT4 93/92/89/91/92; CoT dataset text 88/80/85/72/81; RAP 30, 31 (complete) + run 2 partial (all **adapted**) | `results/INDEX.md` | new section, not in the paper |

## Waiting for Haleema

Please push, or send as a zip, from the repo folder on your laptop:

1. `results/blocksworld_hard/` without `llm_cache/`: every `*_results.csv` (`tos_run{1..5}_{bfs,gbfs}`, `tos_ours0{1..5}_{bfs,gbfs}`, `cot0_s{0..4}`, `cot4_s{0..4}`, `cotnl_s{0..4}`, `rap_s0`, `rap_s1`, the pilots), `tos_ours_codegen_costs.csv`, `tos_ours/attempt_0{1..5}/` (all four files, including `conversation.json`), `checkpoints/` (including `rap_s2.jsonl`), `reference_100.json`, `sample_100.json`, `run_settings.jsonl`.
2. `results/_derived/blocksworld_hard/usage_audit.csv`: run `python scripts/audit_blocksworld_hard_usage.py` on your laptop first.
3. `results/blocksworld/checkpoints/` (at least `rap_s0.jsonl` and `rap_s1.jsonl`).
4. The new cache files: everything in `results/blocksworld/rap_s0/` (9 more files) and `rap_s1/` (685 more files) that is not in the repo.
5. Your local `results/blocksworld/rap_s0_results.csv`, `cot*_results.csv`, `cot*_repeats.csv` and `tos_*` CSVs, if v6 rewrote them. They will be stored as `*_v6.csv` next to the repo versions and compared row by row (A7). We will not replace the repo versions.
6. **The source and citation of the 850-problem dataset** (URL, commit or paper). It is a TODO in `data/SOURCES.json`.

When 1-4 arrive: re-run sections 1, 3 and 8-11 of the hard-set notebook offline; run `python scripts/replay_blocksworld_rap.py --suffix _<date>` and `python scripts/rebuild_blocksworld_summary.py --suffix _<date>`; re-run `scripts/audit_blocksworld_usage.py` (to a new file name, so the 2026-11-16 audit stays); then update the paper and slides if run 2 changed.

## Things we are unsure about

- **Why `rap_s0` has 9 more files on Haleema's laptop.** Our best guess: run 1 had two problems with a failed call (`instance-489`, `instance-493`, `llm_errors = 1`). v6's `CACHE_ONLY` replay skips such problems, and the later paid RUN CELL 6 would then solve them again with new calls. If so, her local `rap_s0_results.csv` may differ in those two rows. We cannot check this without her files.
- **Why `rap_s1` has 685 more files and the checkpoint says 349 problems done (the replay finds 325).** Most likely, the v6 resume paid for the missing replies of unfinished problems and then continued to at least 360. We have not seen the checkpoint.
- **RAP run 2 on the hard set.** The saved output is cut off by the interrupt, so the "about 30 finished" count is from the task description, not from a file.
- **The B4 feedback quote** is worked out from the code (`tos_heuristic_test` must report 10 of 10 unsolved). It still has to be checked against `conversation.json`.
- **"51 hours".** Haleema's text says a RAP run was stopped after about 51 h. The logged start times show run 1 took about 15 h. We do not know what the 51 h refers to, so we removed it from our own sentences and left her wording where it is her own description.
- The B6 table row "Runs per method" is written by hand. The other rows come from the settings variables.
- Fresh outputs in the changed cells show paths on Awwab's computer (Haleema's outputs already show hers).

## How we checked

- `nbformat` validation of both notebooks: OK.
- Both notebooks executed top to bottom in a fresh kernel, with `openai` blocked and the network blocked: **PASS** (03: 0 errors, 11 `%%paid`, 3 `%%rerun`, 1 `%%needs_local_archive` skipped; 04: 0 errors, 9 `%%paid`, 2 `%%rerun`, 7 `%%needs_saved` skipped). We also ran them from a scratch folder with no `.env`: PASS.
- SHA-256 of all 98,384 files under `results/` before and after: **none changed, none missing**. The only change under `results/` outside `_derived/` is `results/INDEX.md`, which was edited on purpose (C2). New files are only in `results/_derived/`.
- `git status`: no deleted files under `results/` or `data/`. The only move is `notebooks/03_..._v5.ipynb` → `archive/blocksworld_v5_repaired/` (staged by `git mv`).
- New derived files from the offline runs (Awwab decides whether to commit them): `results/_derived/blocksworld/notebook/`, `results/_derived/blocksworld/token_audit.csv`, `results/_derived/combined_overview.csv`, `results/_derived/blocksworld_hard/` (`ours_goal_check.csv`, `differences_502_vs_hard.md`, `sample_100.json`).
