# Local evidence excluded from the pending commit

The root [`.gitignore`](../.gitignore) keeps the research results reviewable while leaving bulky full-fidelity API logs and cache checkpoints on this computer. **Nothing was deleted or removed from the Git index.** Before relying on a fresh clone or clearing this workspace, make a separately backed-up archive that preserves the directory layout of the three result trees below. The archive has **not** been created or verified as part of this cleanup.

At inventory time, Git showed **15,620 pending paths** (15,619 untracked and one modified notebook; none staged). After the rules and this handoff note, it shows **625 pending paths** (623 untracked and two modified, including `.gitignore`; none staged), a reduction of **14,995**. The three largest new trees changed from **9,554 / 4,106 / 1,557** pending files to **116 / 54 / 50**, respectively. The rest of the research files stayed eligible for review.

| Pending file type | Before | After |
|---|---:|---:|
| `*.request.json` / `*.result.json` | 4,725 / 4,725 | 6 / 6 |
| Other JSON / TXT | 4,523 / 1,564 | 427 / 101 |
| Python / Markdown / CSV | 48 / 16 / 14 | 48 / 17 / 14 |
| Notebooks / other | 3 / 2 | 3 / 3 |
| **Total** | **15,620** | **625** |

| Result tree | Newly ignored local files | Local bytes | What remains eligible for Git |
|---|---:|---:|---|
| `results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/` | 9,438 | 36,063,408 | Manifest, compatibility/pilot review, 94 final results, six failure states, and all six failed request/error pairs. |
| `results/crosswords/tot/upstream_dfs_value_format_v1/` | 4,052 | 56,351,625 | Manifest, 20 final results and traces, error records, continuation, and ID 2's rejected request. |
| `results/crosswords/tot/upstream_dfs_value_format_recovery_v1/` | 1,507 | 38,851,331 | Recovery manifest/settings, 16 attempt results and traces, and error records. |
| **Total** | **14,997** | **131,266,364** | All excluded files remain in place locally. |

The excluded Game24 files are each call's `*.request.json` and `*.result.json`, except the six failed pairs. The excluded crossword files are per-call `request.json`, `response.json`, `raw_response.txt`, and `formatting.json`, plus per-puzzle `cache_after.json` and `cache_live.json`. The small original-parser crossword pilot's complete call records and the paper-prompt ToS generation/feedback records remain eligible for Git. Source, pinned upstream license/provenance, datasets, ID mappings, manifests, per-puzzle outcomes, audits, summaries, figures, reports, and small test fixtures are not blanket-ignored.

## What a full archive is needed for

- [Game24 v5 offline diagnosis](../scripts/game24_tot_upstream/offline_diagnose_v5.py) replays all saved request/result pairs and checks choice order, prompts, cache behavior, and token accounting. The final result files and [diagnosis](game24_tot_v5_offline_diagnosis.md) remain reviewable, but a fresh clone without the archive cannot repeat that full replay or resume from an excluded call log.
- [Crossword DFS recovery](../scripts/crossword_tot_upstream/recovery.py), the [format adapter](../scripts/crossword_tot_upstream/format_adaptation.py), and their saved-response integration tests read exact requests, raw replies, formatter records, and previous-puzzle cache checkpoints. Without the archive, full replay/resume and cost reconstruction from call files will fail or be incomplete. Per-puzzle saved `result.json` cost/outcome fields and the [final report](crossword_tot_format_recovery.md) preserve the published numbers, but do not replace the call-level proof. The report's links into excluded call directories work in this workspace only.
- The six Game24 error pairs, crossword `error.json` records, the provider-rejected ID 2 request, and the original-parser pilot remain small, reviewable evidence even without the archive. Their presence does not make full-batch replay possible.

An archive of the **three complete result trees** is the simplest way to retain their relative paths and all request/response/cache evidence. Store it outside Git with a verified backup and record its checksum and location in project records before deleting or moving any local artifact. Failed-call usage remains unknown; ignored files do not change the recorded totals.

## Existing tracked raw logs: review only

The new ignore rules match **no currently tracked files** in those three result trees, so no `git rm --cached` is needed for this cleanup. Other, already-tracked raw logs remain in Git and are outside the pending-file reduction:

| Existing tracked area | Candidate call artifacts already tracked |
|---|---:|
| `results/prontoqa/rap_mcts_set_a_run01/question_*/node_*_{request,response,started}.json` | 7,089 |
| `results/prontoqa/rap_mcts_set_a_run02/question_*/node_*_{request,response,started}.json` | 7,149 |
| `results/crosswords/extension/candidate_removal_v1/model_baselines_v1/tot/**/puzzle_*/call_*_{request,response}.json` | 3,048 |
| `results/crosswords/tot/shared_beam_v1/puzzle_*/call_*_{request,response}.json` | 1,270 |

If those **separate historical domains** are ever archived and approved for index-only removal, the following are narrowly scoped commands for review. They were **not executed**. Matching ignore rules would also need to be added before running them; otherwise the files would reappear as untracked. Do not remove their manifests, settings, per-puzzle final results, or summaries.

```powershell
git rm --cached -- ':(glob)results/prontoqa/rap_mcts_set_a_run01/question_*/node_*_request.json' ':(glob)results/prontoqa/rap_mcts_set_a_run01/question_*/node_*_response.json' ':(glob)results/prontoqa/rap_mcts_set_a_run01/question_*/node_*_started.json'
git rm --cached -- ':(glob)results/prontoqa/rap_mcts_set_a_run02/question_*/node_*_request.json' ':(glob)results/prontoqa/rap_mcts_set_a_run02/question_*/node_*_response.json' ':(glob)results/prontoqa/rap_mcts_set_a_run02/question_*/node_*_started.json'
git rm --cached -- ':(glob)results/crosswords/extension/candidate_removal_v1/model_baselines_v1/tot/**/puzzle_*/call_*_request.json' ':(glob)results/crosswords/extension/candidate_removal_v1/model_baselines_v1/tot/**/puzzle_*/call_*_response.json'
git rm --cached -- ':(glob)results/crosswords/tot/shared_beam_v1/puzzle_*/call_*_request.json' ':(glob)results/crosswords/tot/shared_beam_v1/puzzle_*/call_*_response.json'
```

One previously tracked temporary file, `results/prontoqa/cot_comparison_seed42_run02/cot_run02_results.csv.tmp`, remains tracked despite the new `*.tmp` rule. If separately reviewed, its index-only command is `git rm --cached -- results/prontoqa/cot_comparison_seed42_run02/cot_run02_results.csv.tmp`; this was **not executed**.

## Credential check

There were no staged files. A read-only, high-confidence pattern scan of tracked files and the currently reviewable pending files found no private-key blocks, OpenAI-style keys, literal bearer tokens, or literal API-key/client-secret assignments. It printed no candidate secret values. This check is not a substitute for a dedicated secret scanner during review.
