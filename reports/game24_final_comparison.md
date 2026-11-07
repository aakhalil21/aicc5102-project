# Game24 final comparison: shared IDs 901–1000

All outcomes use the same 100 planned IDs and retain operational failures in the denominator. The five fresh ToS programs were generated once each and then reused locally. CoT is the saved-response audit. The original-code ToT arm is **“Pinned upstream ToT search and prompts with documented Azure and operational adaptations.”** The adapted ToT arm is a separate practical method, including its recorded recovery. These arms are not interchangeable ablations.

| Experiment | Explicit metric on 100 planned IDs | Completion and failure status |
| --- | --- | --- |
| Fresh ToS implementations 1–5 | Independent exact validation: **100/100 each** | No Game24 API calls during puzzle solving; saved functions reused. |
| Audited CoT | Audited top-ranked expression validity: **96/100** | Three invalid answers and one incorrect no-solution claim; the original format issue was audited from its saved response. |
| Pinned upstream ToT, v5 Azure arm | Upstream `test_output`: **any retained 0/100**, top-ranked 0/100; separately, independent exact audit: any retained 0/100, top-ranked 0/100 | 94 completed puzzles, six operational failures (two timeouts, four HTTP 500 errors). |
| Adapted ToT, initial | Exact final-expression validity: **top-ranked 84/100** and any retained 84/100 | 84 completed, 16 incomplete: 13 response, two API, one format errors. |
| Adapted ToT, after recovery | Exact final-expression validity: **top-ranked 94/100** and any retained 94/100 | Ten of the 16 incomplete puzzles completed in a separate recovery pass; six response-error puzzles remain incomplete. |

“Any retained” and “top-ranked” are different metrics. Both are available for the two ToT arms and are displayed separately above. The pinned upstream scorer uses its saved `test_output`; the adapted runner independently validates only final expressions with exact arithmetic. A valid adapted final expression does not certify each intermediate trajectory step. No outcomes were pooled, selected across experiments, or substituted for failed puzzles.

## What the adapted runner changes

The adapted runner copied the four pinned prompt templates exactly, then appended instructions at call time. It also changes parsing and search behavior. [Pinned BFS/task code](../third_party/tree_of_thought_llm_8050e67/src/tot/methods/bfs.py), [adapted notebook runner](../notebooks/01_awwab_game24_crosswords.ipynb), and the [v5 offline diagnosis](game24_tot_v5_offline_diagnosis.md) support the comparison.

| Component | Pinned upstream search with v5 Azure boundary | Existing adapted ToT run | Classification |
| --- | --- | --- | --- |
| Proposal parsing | Splits every raw line into a candidate, including headings and blanks. | Cleans symbols/Markdown, retains operation-shaped lines, rejects headings/blanks, and repairs empty or `none` `left:` using the model-stated result. | Format handling changes the effective candidate set and later search path. |
| Evaluator labels | Exact last-line `sure`/`likely`/`impossible`; unrecognized output scores zero. | Cleans formatting and reads the last nonempty standalone label; unrecognized output records a format failure. | Format handling changes scores and failure policy. |
| Prompts | Pinned templates without extra instructions. | Adds instructions for the last input, operation-only proposals, exact labels, and one final `Answer:` line. | Changes model generation. |
| State extraction | Uses the last trajectory line’s text after `left:` without shape validation. | Reads `left:` from the last accepted operation-shaped line. | Changes which states can advance. |
| Fourth stage | Answer prompt only if the selected remaining state is exactly `24`. | **Forces answer generation at stage four regardless of state.** | Substantive search change; not merely a formatting repair. |
| Value cache | One task-level prompt cache persists across puzzles. | Prompt-value cache is local to each puzzle; exact saved requests replay within that puzzle. | Changes cross-puzzle scoring behavior. |
| Generation and limits | Four stages, proposal/value/greedy, beam 5, three evaluation choices in one `n=3` call; explicit temperature and token cap omitted at Azure; 300 outbound attempts per puzzle. | Four rounds, proposal/value/greedy, beam 5, three separate `n=1` evaluation calls; temperature omitted, explicit `max_completion_tokens=16384`; 300 requests per puzzle. | Broad search size matches; sampling and token/request configurations differ. |
| Final validation and recovery | Upstream `test_output` is primary and a separate exact audit is secondary. Six operational failures remain; no recovery was run. | Exactly one `Answer:` line is parsed and its final expression independently checked; intermediate arithmetic is not filtered. One documented replacement of each original failed request was allowed in a separate recovery copy; new failures were not silently retried. | Different output contract, validation, and recovery policy. |

The adapted arm addresses the observed v5 format failures in practice, but its 94/100 result combines prompt additions, candidate filtering, per-puzzle caching, different sampling/token settings, and forced fourth-stage answering. The improvement **cannot be attributed to formatting alone**. The adapted continuation policy records an empty/`none` parser extension during the batch, and the original results and separate recovery records remain visible.

## Recorded resources

Columns are **API attempts / successful API responses / generated completion choices**; **input / output / total recorded tokens**; and **summed API request seconds**. Time is a sum of request durations, not wall-clock runtime. ToS generation is a one-time cost per implementation; shared-ID evaluation reused those saved functions and made zero solving requests. An API error without usage leaves that attempt’s token use unknown. No dollar cost is estimated.

| Experiment or phase | Attempts / responses / choices | Input / output / total tokens | Summed API seconds | Operational failures and missing usage |
| --- | ---: | ---: | ---: | --- |
| Fresh ToS 1 generation | 2 / 2 / 2 | 418 / 781 / 1,199 | 9.51 | None; 0 missing usage. |
| Fresh ToS 2 generation | 2 / 2 / 2 | 394 / 728 / 1,122 | 7.61 | None; 0 missing usage. |
| Fresh ToS 3 generation | 2 / 2 / 2 | 390 / 607 / 997 | 7.02 | None; 0 missing usage. |
| Fresh ToS 4 generation | 2 / 2 / 2 | 394 / 914 / 1,308 | 8.75 | None; 0 missing usage. |
| Fresh ToS 5 generation | 2 / 2 / 2 | 416 / 980 / 1,396 | 8.77 | None; 0 missing usage. |
| CoT comparison and saved-response audit | 100 / 100 / 100 | 43,600 / 83,518 / 127,118 | 732.11 | No final operational failure; one original format issue, with saved response and usage. |
| Pinned upstream ToT v5 **batch only** | **4,670 / 4,664 / 10,976** | **1,303,954 / 6,869,453 / 8,173,407** | **54,380.97** | Six error records with no usage (two timeouts, four HTTP 500s); their token use is unknown. |
| Adapted ToT initial batch | 14,278 / 14,276 / 14,276 | 5,400,412 / 4,138,979 / 9,539,391 | 41,137.02 | 16 incomplete puzzles; two attempted API calls lack responses and have unknown token use. Successful responses have 0 missing usage. |
| Adapted ToT **incremental recovery only** | 859 / 859 / 859 | 324,379 / 161,630 / 486,009 | 1,877.77 | Ten puzzles resolved; six remain response-error incomplete. Incremental successful responses have 0 missing usage. |
| Adapted ToT **cumulative initial + recovery** | **15,137 / 15,135 / 15,135** | **5,724,791 / 4,300,609 / 10,025,400** | **43,014.79** | Six incomplete; the same two initial attempts have unknown token use. Saved replay is not counted twice. |

The v5 batch’s 4,670 result records consist of 4,664 successful responses plus six error records. Its 10,976 completion choices are counted from successful `n=1` and `n=3` calls. The 54,380.97 seconds include durations saved for the six failed requests. Cached values and replay add no new request or usage record.

**Setup costs outside the v5 batch:** the two passed v5 compatibility probes used 2 attempts, 2 responses, 4 choices, 24 / 122 / 146 tokens, and 2.71 summed request seconds. The one development pilot (ID 1) used 55 attempts, 55 responses, 133 choices, 16,193 / 80,762 / 96,955 tokens, and 547.82 summed request seconds. Earlier failed v3 and v4 compatibility probes used one attempt each (0.79 and 0.92 seconds); neither returned usage. These are retained as separate attempts and are **not** added to the v5 batch row.

## Conclusion

The unchanged upstream parser promoted headings and blanks to candidate states and rejected non-exact evaluator labels. The first evaluation of remaining state `24` received a zero score and the task-wide cache propagated it. The [offline diagnosis](game24_tot_v5_offline_diagnosis.md) found no final-answer prompts in the 94 completed v5 puzzles. Network-disabled replay matched all 4,670 saved request sequences and completed traces, with no adapter divergence. Zero validated solutions therefore describes this pinned-search/Azure-model configuration; it does not establish that GPT-6 cannot solve Game24.

The v5 arm omits upstream temperature 0.7 because Azure rejected it, omits the upstream `max_tokens=1000` cap because Azure rejected that parameter, imposes a 300-attempt-per-puzzle operational limit, and disables the legacy wrapper’s unbounded retry behavior. These departures are recorded in its [manifest](../results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/manifest.json) and [compatibility evidence](../results/game24/tot/upstream_reproduction_v5_omit_temperature_300_requests/compatibility.json). The adapted arm is reportable as a separate practical comparison, not an exact reproduction or a formatting-only ablation. Both results, including failures, remain in the report. No additional paid Game24 experiment is planned for these conclusions.

### Saved evidence

[Fresh ToS summary](../results/game24/fresh_tos/fresh_tos_summary.csv) · [ToS Appendix A audit](../results/game24/tos_appendix_a_verification_2026_11_02/summary.csv) · [CoT original summary](../results/game24/cot/comparison_tot100_v1/summary.csv) · [CoT saved-response audit](../results/game24/cot/comparison_tot100_v1/audited_summary.csv) · [Adapted initial summary](../results/game24/tot/comparison_tot100_v2/summary.csv) · [Adapted manifest](../results/game24/tot/comparison_tot100_v2/batch_manifest.json) · [Adapted continuation policy](../results/game24/tot/comparison_tot100_v2/continuation_policy_empty_none.json) · [Incremental recovery summary](../results/game24/tot/comparison_tot100_recovery_v1/recovery_summary.csv) · [Recovery policy](../results/game24/tot/comparison_tot100_recovery_v1/recovery_policy.json) · [V5 offline diagnosis](game24_tot_v5_offline_diagnosis.md)
