# Boxoban ToS: initial 60-level evaluation

**Question.** Does reusable-component Thought of Search transfer to Boxoban planning with irreversible pushes and deadlocks, and how does its performance change across the official groups? This is a separate extension; it does not alter the Game24 or crossword experiments.

## Official source and frozen sample

The complete [official Boxoban repository](https://github.com/google-deepmind/boxoban-levels) was acquired at commit `78011d8c86ad423bfb2e1005012393b4c3c24409`. Its [README](../data/boxoban/provenance/README.md) describes 10×10 ASCII levels separated by `; <number>` markers; both [license files](../data/boxoban/provenance/LICENSE) are Apache-2.0. The resumable [acquisition script](../scripts/boxoban_tos/acquire.py) retains the pinned archive and **1,505 raw level files** unchanged under the Git-ignored `data/boxoban/raw/` directory. The archive has 34,150,996 bytes and SHA-256 `e2ca9eb749442c62c1f3b598df43b03b1849b299914ec9f6f6d6bf8a8ed693ed`. The [file manifest](../data/boxoban/file_manifest.json) records source URL, commit, archive size and SHA-256, and each file's size and SHA-256. The [streaming audit](../data/boxoban/audit.json) is reproducible from those files.

| Official group / actual split | Level files | Levels audited | Raw level-file bytes | README count | Difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unfiltered / train | 900 | 900,000 | 105,201,000 | 900,000 | 0 |
| Unfiltered / valid | 100 | 100,000 | 11,689,000 | 100,000 | 0 |
| Unfiltered / test | 1 | 1,000 | 116,890 | 1,000 | 0 |
| Medium / train | 450 | 450,000 | 52,600,500 | 450,000 | 0 |
| Medium / valid | 50 | 50,000 | 5,844,500 | 50,000 | 0 |
| Hard / all (no official split) | 4 | 3,332 | 389,404 | 3,332 | 0 |
| **Total** | **1,505** | **1,504,332** | **175,841,294** | **1,504,332** | **0** |

Every level has ten rows of ten cells, one `@`, four `$`, and four `.`. The entire source uses only `#`, space, `@`, `$`, and `.`; no combined player-on-target or box-on-target symbols occur. The parser and independent rules support the conventional `+` and `*` forms if encountered. No malformed dimensions, symbols, player/box/target counts, or duplicate identifiers were found. There are **141 repeated board contents** across the complete source, leaving **1,504,191 unique contents**. No raw level was repaired or discarded in the audit.

The [selection manifest](../results/boxoban/tos_seeded_v1/selection.json) was saved before evaluation. Selection seed **2026** is separate from model seeds. Independent random ranks implement uniform ordering within each source split; the first unseen board contents are retained. The three development levels come from unfiltered/train. The 60 evaluation levels are 20 unfiltered/test, 20 medium/valid, and 20 hard/all, with no duplicate contents within or across development/evaluation. Stable IDs include group, actual split, source filename, and source level number. The initial order is fixed for an append-only future expansion; no level was selected based on solver outcome. The published example and no held-out board or solution enter generation prompts.

## Protocol and development checks

The immutable [experiment manifest](../results/boxoban/tos_seeded_v1/manifest.json) records the exact new **domain-adapted** successor and goal prompts, their hashes, source/dataset hashes, selected IDs, deployment and API version, generation settings, and resource limits. These are not published Sokoban prompts. Each seed 11, 22 or 33 starts a new conversation: successor user turn, that seed's actual successor assistant response, then goal user turn. The model is asked for ordinary legal single-step moves, with pushes but no pulling, deadlock pruning, macro pushes, external solver or embedded search. The state is `(player, sorted boxes)` with fixed walls and targets indexed by `row*width+column`.

Generation used the existing Azure GPT-6 deployment, `n=1`, `max_completion_tokens=4096`, a 120-second timeout and zero SDK retries. Temperature, top-p, reasoning effort and `max_tokens` were omitted; provider defaults are unknown. There was no feedback or regeneration. All six initial requests succeeded with finish reason `stop`, returned `gpt-6-luna-2026-09-22`, and had no `system_fingerprint`. The separate earlier seed-compatibility result establishes acceptance, not deterministic replay or internal seed enforcement. The [raw requests and responses](../results/boxoban/tos_seeded_v1/) remain saved with usage, duration and source hashes; no credentials are stored.

The independent [reference rules](../scripts/boxoban_tos/core.py) define U/D/L/R one-player-step actions, walls, blocked pushes and goal occupancy. The same FIFO BFS is used with reference or generated components. It visits states on discovery and stops at the first goal; these are explicit domain/interface adaptations of the verified conventional ToS search, not claims of a verbatim Sokoban algorithm in the paper. Every returned action sequence is independently replayed from the initial board under reference rules and checked for a reference goal.

Before held-out evaluation, the [development record](../results/boxoban/tos_seeded_v1/development_checks.json) established reference movement/goal fixtures, a 30-second external wall cap, a 100,000-discovered-state cap, and a Windows Job Object **1-GiB hard worker-process memory cap**. A separate [corner-deadlock fixture](../results/boxoban/tos_seeded_v1/deadlock_check.json) exhausted reference BFS as expected. Two selected training boards were solved; the third hit the state cap. The limits were frozen before evaluating held-out boards and never adjusted. Each search has its own worker process; the [environment record](../results/boxoban/tos_seeded_v1/environment.json) gives Python, OS and dependency versions.

All three successor/goal pairs passed syntax, source safety, exact interface, response/source integrity, and isolated controlled semantic checks. The [component records](../results/boxoban/tos_seeded_v1/seed_11/component_checks.json) and corresponding files for seeds 22 and 33 cover legal moves and pushes, blocked pushes and boundaries, target occupancy, deadlock states, input preservation, successor completeness, duplicate outputs, action ordering, and goal behavior. These fixtures do not prove correctness over all possible states. The generated source bodies were not edited.

## Initial evaluation

The [grouped outcomes](../results/boxoban/tos_seeded_v1/outcomes_by_group.csv), [paired comparison](../results/boxoban/tos_seeded_v1/paired_reference_generated.csv), [seed aggregates](../results/boxoban/tos_seeded_v1/seed_aggregates.csv), and [figure](../results/boxoban/tos_seeded_v1/success_and_resource_by_group.png) use all 20 planned boards per group. The four implementations each completed 60 local searches; every puzzle has a saved append-only JSONL record under [runs](../results/boxoban/tos_seeded_v1/runs/). No failed or capped search was retried.

| Components with identical fixed BFS | Unfiltered valid / state limit | Medium valid / state limit | Hard valid / state limit | Total valid / state limit | BFS search / worker wall seconds | Expanded / generated states | Maximum sampled worker RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Independent reference | 3 / 17 | 6 / 14 | 4 / 16 | 13 / 47 | 63.50 / 72.08 | 4,505,211 / 12,213,620 | 43.30 MiB |
| Generated seed 11 | 3 / 17 | 6 / 14 | 4 / 16 | 13 / 47 | 49.68 / 58.56 | 4,505,211 / 12,213,620 | 43.35 MiB |
| Generated seed 22 | 3 / 17 | 6 / 14 | 4 / 16 | 13 / 47 | 49.46 / 58.22 | 4,505,211 / 12,213,620 | 43.30 MiB |
| Generated seed 33 | 3 / 17 | 6 / 14 | 4 / 16 | 13 / 47 | 49.11 / 57.76 | 4,505,211 / 12,213,620 | 43.27 MiB |

Every valid solution passed independent action replay. There were **zero** invalid solutions, search-exhausted outcomes, time limits, memory limits or component errors. Each seed and reference agree on status, expanded/generated/discovered counts and returned action sequence for **all 60 paired boards**. The three successor sources differ in syntax; the goal source text is the same across seeds. The reference implementation uses extra Python helper and object construction, so its larger search/wall time should not be attributed to different search behavior. Ordinary timing noise also remains. The 100,000-state cap was reached on 47/60 boards per implementation; **STATE_LIMIT means unresolved, not unsolvable**. Summed search time includes time spent reaching state caps; summed worker wall time also includes startup. Neither is uncensored solution time or total experiment wall-clock time. Sampled peak RSS is not an exact instantaneous maximum.

For the three executable generated pairs, valid-solution percentages over 20 planned boards are **15% unfiltered, 30% medium, 20% hard**, each with sample SD **0 percentage points** across seeds. Resource-limit rates are 85%, 70% and 80%, likewise with sample SD zero. The nonmonotonic pattern and small sample do not establish a reliable difficulty ordering. Reference BFS struggles on exactly the same boards, so the observed low coverage is attributable to this unpruned BFS configuration and state budget in this sample, rather than an observed generated-rule violation. Deadlocks may still affect search, but this capped run does not isolate their contribution. Successful controlled fixtures and these 60 trajectories do not establish universal component correctness.

## API cost and next step

The [cost table](../results/boxoban/tos_seeded_v1/generation_costs.csv) records **6 API attempts / 6 successful responses**, 2,227 input tokens, 1,586 output tokens, **3,813 total recorded tokens**, and **20.62 summed API request seconds**. Reported reasoning-token usage is 640, included in output tokens. No request has missing usage; local search incurred zero API requests and **246.62 summed worker wall seconds** across 240 searches. Summed API request time is not wall-clock runtime, and no dollar cost is estimated.

The initial sample answers the component-transfer question in a limited sense: all three unedited generated pairs behaved like the reference on these fixtures and boards, while the fixed BFS state cap dominates measured solution coverage. **Do not expand the unpruned full-dataset evaluation yet.** A separately named, preregistered pruning or heuristic comparison on these same 60 boards would test whether planning search, rather than generation, is the limiting factor. It can reuse the saved boards and generated functions without new generation calls, but it would be a different search condition and must retain these original outcomes.

## Separate 500k state-budget follow-up

The completed [state-budget comparison](boxoban_state_budget_500k.md) keeps these 100k records intact and reruns the same 60 boards from their original states with a 500,000-discovered-state limit. Reference and all three saved generated pairs each reached **38/60 valid**, with **25 newly solved** and 22 still state-limited; no time or memory limit was hit. This later, outcome-informed follow-up changes the interpretation of the baseline cap but is not a new untouched test set. The comparison report recommends a fresh stratified sample at both fixed budgets before generalizing the paired gain. The earlier pruning proposal above remains a distinct possible search-method experiment, not part of either saved state-budget condition.
