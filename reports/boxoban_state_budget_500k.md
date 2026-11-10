# Boxoban ToS state-budget comparison: 100k versus 500k

This is a **follow-up on the same observed 60-puzzle sample**, not an untouched test set. The [baseline report](boxoban_tos_extension.md) records 13/60 valid solutions and 47/60 state-limited searches for reference BFS and each of three generated ToS component pairs. The follow-up tests whether a larger discovered-state budget changes that coverage without altering generated code or search. No Azure request, model regeneration, feedback, pruning, heuristic, macro push, action-order change or new puzzle selection occurs.

The new [comparison manifest](../results/boxoban/tos_state_budget_500k_v1/manifest.json) verifies the [baseline manifest](../results/boxoban/tos_seeded_v1/manifest.json), all four baseline run hashes, the [frozen selection](../results/boxoban/tos_seeded_v1/selection.json) and ordered board hashes, and every reference/worker/generated-component source hash. The complete 20 unfiltered/test, 20 medium/valid and 20 hard/all boards retain their IDs and original order. The [comparison runner](../scripts/boxoban_tos/state_budget.py) calls the same worker, FIFO BFS, `(player, boxes)` representation, U/D/L/R one-step ordering and independent action replay as the baseline. It starts each search from the original board and appends each outcome to a new JSONL file. Baseline successes are used only for paired reporting and are never copied into a new-condition result.

| Limit | Baseline | Follow-up |
| --- | ---: | ---: |
| Discovered states | 100,000 | **500,000** |
| Worker wall time | 30 seconds | 30 seconds |
| Windows Job Object worker memory | 1 GiB | 1 GiB |

The same external wall timer, hard Job Object memory cap and in-BFS discovered-state check enforce these limits. The [environment record](../results/boxoban/tos_state_budget_500k_v1/environment.json) matches the baseline's recorded Python, platform, dependency, processor and evaluation-order fields. A 500k cap does not guarantee that every search reaches it before time or memory stops. Each run is local and sequential: reference, seed 11, seed 22, seed 33. The new [saved runs](../results/boxoban/tos_state_budget_500k_v1/runs/) are resumable by exact configuration and preserve failures as outcomes; a changed configuration requires a new directory. Summed worker wall times include capped runs and startup and are separate from solved-only durations. They are not uncensored solution times or total wall-clock experiment time.

## Outcomes and paired changes

The [new-condition table](../results/boxoban/tos_state_budget_500k_v1/outcomes_by_group.csv) includes every planned board and distinguishes every stop reason. The [paired budget table](../results/boxoban/tos_state_budget_500k_v1/paired_budget_summary.csv), [per-puzzle pairs](../results/boxoban/tos_state_budget_500k_v1/paired_puzzles.csv), [stopping-reason transitions](../results/boxoban/tos_state_budget_500k_v1/stopping_reason_changes.csv), and [success figure](../results/boxoban/tos_state_budget_500k_v1/success_by_budget.png) use the saved baseline and new JSONL records without pooling or replacing them.

| Components with the same BFS | Unfiltered valid 100k → 500k | Medium | Hard | All 60 valid / state-limited 100k → 500k | Newly solved |
| --- | ---: | ---: | ---: | ---: | ---: |
| Independent reference | 3 → 9 / 20 | 6 → 14 / 20 | 4 → 15 / 20 | 13 / 47 → **38 / 22** | 25 |
| Generated seed 11 | 3 → 9 / 20 | 6 → 14 / 20 | 4 → 15 / 20 | 13 / 47 → **38 / 22** | 25 |
| Generated seed 22 | 3 → 9 / 20 | 6 → 14 / 20 | 4 → 15 / 20 | 13 / 47 → **38 / 22** | 25 |
| Generated seed 33 | 3 → 9 / 20 | 6 → 14 / 20 | 4 → 15 / 20 | 13 / 47 → **38 / 22** | 25 |

For **each** implementation, the paired transitions are: 13 valid at both budgets, 25 `STATE_LIMIT` → independently validated solution (6 unfiltered, 8 medium, 11 hard), 22 `STATE_LIMIT` at both, and **zero** lost solutions. No `TIME_LIMIT`, `MEMORY_LIMIT`, `INVALID_SOLUTION`, `SEARCH_EXHAUSTED` or `COMPONENT_ERROR` occurred at 500k. The 22 state-limited boards remain unresolved; a higher cap has not proved them unsolvable. Each returned solution was independently replayed from the original board. For all 13 solved under both budgets, actions and expanded/generated/discovered counts are unchanged, as expected from the same deterministic BFS. The [reference-versus-generated table](../results/boxoban/tos_state_budget_500k_v1/reference_generated_500k.csv) shows **60/60 same statuses and state counts**, and the same 38 solution action sequences, for each generated seed against the reference at 500k. No adapter or component divergence appeared in these saved searches.

Across the three generated pairs, the new valid-solution percentages are **45% unfiltered, 70% medium, 75% hard and 63.33% overall**. Their [mean and sample SD](../results/boxoban/tos_state_budget_500k_v1/seed_aggregates.csv) are respectively 45 ± 0, 70 ± 0, 75 ± 0, and 63.33 ± 0 percentage points (three executable implementations in each calculation). The independent reference has the same percentages but is kept separate. This is a paired improvement on an already observed sample; the apparent group order may reflect sample composition and budget sensitivity, not an established official difficulty gradient.

## State, runtime and memory cost

| Components | Summed expanded / generated / discovered states across 60 | Summed BFS search / worker wall seconds, all 60 | Solved-only worker wall: sum / median seconds (38 boards) | Maximum sampled peak worker RSS |
| --- | ---: | ---: | ---: | ---: |
| Reference | 16,580,217 / 45,071,788 / 18,175,330 | 241.66 / 250.69 | 103.06 / 2.59 | 138.59 MiB |
| Seed 11 | 16,580,217 / 45,071,788 / 18,175,330 | 188.24 / 196.94 | 81.00 / 1.95 | 138.70 MiB |
| Seed 22 | 16,580,217 / 45,071,788 / 18,175,330 | 187.39 / 196.05 | 80.86 / 1.97 | 138.70 MiB |
| Seed 33 | 16,580,217 / 45,071,788 / 18,175,330 | 186.38 / 195.07 | 80.32 / 1.93 | 138.75 MiB |

The original 100k condition recorded 4,505,211 expanded and 12,213,620 generated states per implementation, with 246.62 **summed worker wall seconds across all four**. The 500k condition recorded **838.75 summed worker wall seconds across 240 new local searches**. This total includes process startup and censored state-limit runs; it is separate from the solved-only durations and is not wall-clock elapsed time. The largest individual 500k worker wall time was 7.69 seconds for reference and at most 5.58 seconds for any generated pair. Maximum sampled RSS was below 139 MiB, far below the unchanged 1-GiB hard cap. Neither the 30-second wall limit nor memory became the observed bottleneck; the 500k state cap still stopped 22/60 per implementation. The reference helper/object construction adds Python overhead, so its slower recorded times do not imply different search or a general speed advantage for generated code. Ordinary timing noise remains; state and action counts give the firmer paired comparison.

## Interpretation and next evidence

On these exact 60 puzzles, increasing only the state budget raised independently validated solution coverage from **13/60 (21.67%) to 38/60 (63.33%)** for reference and all three generated ToS pairs. This supports a resource-budget explanation for much of the baseline's unresolved coverage, while leaving 22/60 unresolved under this unpruned FIFO BFS. It does not establish universal generated-component correctness, general ToS success on Boxoban, an official difficulty ordering, or the optimal state budget. This follow-up was selected after seeing the 100k outcomes.

Further offline evaluation would add useful evidence. The clearest next step is to **freeze a fresh, untouched stratified sample** and compare 100k with 500k under the same protocol, without new model generation, to test whether the paired gain generalizes. A separately named larger-budget arm on these same 60 would characterize additional resource scaling but would remain exploratory. Preserve both saved conditions and do not select a best budget or seed as a replacement result. No paid calls, full-dataset searches, feedback or code regeneration occurred in this comparison.
