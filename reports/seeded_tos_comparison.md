# Separate seeded ToS comparison

This experiment asks how independently generated successor and goal programs vary when the initial published prompt pair and local evaluation are fixed. It is separate from all original-code ToT, adapted ToT, CoT, extension, and earlier five-run ToS records. The immutable [Game24 manifest](../results/game24/tos_seeded_v1/manifest.json) and [crossword manifest](../results/crosswords/tos_seeded_v1/manifest.json) specify requested seeds 11, 22, and 33, ordered IDs, prompt text, dataset and source hashes, request policy, and local safeguards. Full raw responses, sources, checks and per-puzzle records remain in the respective [Game24](../results/game24/tos_seeded_v1/) and [crossword](../results/crosswords/tos_seeded_v1/) directories. The separate [seed probe](../results/game24/seed_compatibility/) established request acceptance before these runs.

Each seed starts a fresh two-turn conversation: the Appendix B.1 Run 1 Game24 successor prompt, then its goal prompt with that seed's actual successor reply; the analogous Appendix B.2 Run 1 prompts are used for crossword, including the published Run 1 repeated goal wording. There is no feedback or corrective regeneration. Every request has `seed`, `n=1`, a 120-second timeout, and zero SDK retries; temperature, top-p, and reasoning effort are omitted. Game24 retains the earlier explicit 4,096 completion-token cap; crossword omits a token cap as in its prior paper-prompt request policy. Provider defaults are unknown. All 12 responses returned `gpt-6-luna-2026-09-22`, finish reason `stop`, and no `system_fingerprint`. Saved requests and full responses show six distinct pairs and exactly 12 paid initial calls. Local search made no API calls. The [runner](../scripts/seeded_tos_runner.py) reuses exact saved requests, refuses ambiguous request-only records, and imposes a global 12-attempt limit.

## Results and local search cost

Accuracy is independently validated over every planned ID. Expanded and generated states, and summed *local search* seconds come from the [Game24 summary](../results/game24/tos_seeded_v1/summary.csv) and [crossword summary](../results/crosswords/tos_seeded_v1/summary.csv). Search seconds are not API request time and are not a wall-clock batch duration.

| Task | Seed | Generation / source / semantic status | Independently valid / planned | Failures / resource limits | Shared Game24 901–1000 | Expanded / generated states | Local search seconds | Generation calls / tokens / request seconds |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Game24 | 11 | Complete / PASS / PASS | 1,362/1,362 | 0 / 0 | 100/100 | 574,079 / 2,547,511 | 9.70 | 2 / 1,359 / 8.76 |
| Game24 | 22 | Complete / PASS / PASS | 1,362/1,362 | 0 / 0 | 100/100 | 574,931 / 2,547,511 | 9.63 | 2 / 1,001 / 5.10 |
| Game24 | 33 | Complete / PASS / PASS | 1,362/1,362 | 0 / 0 | 100/100 | 629,002 / 2,715,030 | 7.21 | 2 / 1,111 / 6.17 |
| Crossword | 11 | Complete / PASS / PASS | 20/20 exact boards | 0 / 0 | — | 120 / 842 | 2.71 | 2 / 3,621 / 22.78 |
| Crossword | 22 | Complete / PASS / strict fixture FAILED¹ | 20/20 exact boards | 0 / 0 | — | 153 / 154 | 2.66 | 2 / 3,591 / 16.30 |
| Crossword | 33 | Complete / PASS / PASS | 20/20 exact boards | 0 / 0 | — | 153 / 154 | 2.68 | 2 / 3,957 / 22.59 |

¹ The seed 22 strict fixture expects literal lowercase preservation; the source returns an uppercase board. Its separately preserved case-aware check finds no changed letter identity or rejected one-cell completion. This is a semantic representation deviation even though final-board accuracy is 20/20.

The [aggregates](../results/game24/tos_seeded_v1/aggregate.json) and [crossword aggregate](../results/crosswords/tos_seeded_v1/aggregate.json) each give a three-seed mean accuracy of 1.000 and sample standard deviation of 0.000. This describes these three requested seeds and these datasets, not a confidence bound for arbitrary generations. Game24 expanded-state counts vary by 54,923 between the smallest and largest seed. Crossword counts vary by 33 expanded states and 688 generated states. Timing depends on machine and process load; state counts are the clearer search-cost comparison. Crossword letter and word accuracy are also 100% for each 20-board run.

| Task | Executable pairs | Accuracy mean ± sample SD | Expanded states mean ± sample SD | Generated states mean ± sample SD | Local search seconds mean ± sample SD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Game24 | 3/3 | 1.000 ± 0.000 | 592,671 ± 31,467 | 2,603,351 ± 96,717 | 8.85 ± 1.42 |
| Crossword | 3/3 | 1.000 ± 0.000 | 142 ± 19 | 383 ± 397 | 2.68 ± 0.03 |

## Generation cost

The columns below count *new generation only*. All calls succeeded and had recorded usage; there are no missing-usage calls. Saved response reuse and local search add zero paid calls or tokens. Values come from each saved response and the same task summaries.

| Task | Seed | API attempts / successful responses | Input / output / total recorded tokens | Summed API request seconds |
| --- | ---: | ---: | ---: | ---: |
| Game24 | 11 | 2 / 2 | 404 / 955 / 1,359 | 8.76 |
| Game24 | 22 | 2 / 2 | 404 / 597 / 1,001 | 5.10 |
| Game24 | 33 | 2 / 2 | 387 / 724 / 1,111 | 6.17 |
| Crossword | 11 | 2 / 2 | 1,587 / 2,034 / 3,621 | 22.78 |
| Crossword | 22 | 2 / 2 | 1,742 / 1,849 / 3,591 | 16.30 |
| Crossword | 33 | 2 / 2 | 1,738 / 2,219 / 3,957 | 22.59 |
| **Total** | | **12 / 12** | **6,262 / 8,378 / 14,640** | **81.71** |

Summed API request seconds are not wall-clock runtime; no dollar cost is inferred. The [Game24 source and arithmetic checks](../results/game24/tos_seeded_v1/seed_11/arithmetic_semantic.json) and the [crossword checks](../results/crosswords/tos_seeded_v1/seed_22/case_aware_semantic.json) are controlled fixtures, not proofs over all possible states. All six pairs passed source safety and interface checks. Game24's three pairs passed controlled arithmetic fixtures and independent exact expression validation on all IDs. Crossword seeds 11 and 33 passed the strict semantic fixtures. Seed 22 failed two strict lowercase fixture checks because it uppercases existing filled letters and a one-cell completed board. Its separate case-aware audit found no change in letter identity or missed completion; per-clue membership, input immutability and final independent validation passed. The strict failed check remains recorded. No crossword seed showed the earlier attempt 5 pooled-candidate defect in the controlled fixtures.

Game24 uses the unchanged notebook Appendix A BFS with a 10-second external per-puzzle safeguard and exact post-search validation. Crossword uses the published Appendix A DFS with the documented reconstruction-key correction, existing candidate lists, independent board evaluator, and a 300-second external per-puzzle safeguard. No safeguard was hit. The crossword fixed published prompt example overlaps local ID 0, and exact historical candidate-list identity is unverified. The [crossword README](../results/crosswords/tos_seeded_v1/README.md) records preserved local timing diagnostics before the final `puzzles_v3` records; none caused another API call. These operational details and the switch from GPT-4 in the paper to this Azure GPT-6 deployment limit exact-replication claims.

During local checks, a Windows line-ending mismatch in the new source-hash diagnostic initially produced false failures for all three crossword sources. The original diagnostic records remain saved; normalized-text `*_v2.json` records correct that check, and an independent response/source comparison confirms every extracted body matches its saved model reply. Early ID 0 timing pilot records are retained under `puzzles/` and `puzzles_v2/`; only `puzzles_v3/` feeds the final crossword summary. No generation call was repeated for these offline recording fixes.

## Comparison with earlier ToS work

The earlier five fresh Game24 ToS programs each validated **1,362/1,362** under the same full dataset in the [offline Appendix A verification](../results/game24/tos_appendix_a_verification_2026_11_02/summary.csv). Their run-specific prompts and generated pairs are separate from this fixed Run 1 seeded series. Earlier crossword paper-prompt attempts 1–5 each gave **20/20 exact boards** in the [paper reproduction report](crossword_tos_paper_reproduction.md), but used five different published initial conversations and no requested seed. Initial attempt 5 had a pooled-candidate successor defect despite that final accuracy; its [feedback revision](../results/crosswords/tos_paper_reproduction_v1/attempt_05_feedback_revision_01/04_summary.json) is a separate corrected run. The new seeded crossword programs use candidate lists; the clue-only [crossword ToT](crossword_tot_format_recovery.md) has different inputs and is not an identical-condition accuracy comparison. The [final handoff](final_game24_crossword_handoff.md) keeps the arms separate.

This experiment uses three distinct requested generation seeds. The provider accepted the seed parameter, but deterministic replay and internal seed enforcement are not guaranteed. These results address repetition for ToS only; they do not establish three-seed coverage for CoT or ToT.
