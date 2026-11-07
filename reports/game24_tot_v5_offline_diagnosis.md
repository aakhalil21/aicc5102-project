# Game24 upstream ToT v5: saved-batch diagnosis

This is a read-only diagnosis of the existing v5 batch. The original outcome remains 94 completed, six operational failures, and zero valid answers under both recorded evaluators. No Azure request, retry, solver regeneration, prompt/parser edit, or historical-results edit was made. The [machine-readable trace](game24_tot_v5_offline_diagnosis.json) contains every raw proposal and evaluator response, parsed candidate and numerical score, selected candidate, extracted remaining state, and final candidate for IDs 901–903.

## Mechanism established by the saved records

The first evaluation of the remaining state `24` occurred at ID 901, call 55. Its three raw replies ended with explanatory text, including `sure — 24 already equals 24.`, rather than the exact final-line labels `sure`, `likely`, or `impossible`. The unchanged upstream `value_outputs_unwrap` returned `0`. The unchanged task-wide `value_cache` stored that value for the prompt ending in `24` and reused it across puzzles. Of 452 generated candidates whose pinned extractor returned `24`, all 452 scored zero. The 194 such candidates generated at stage three (81 puzzles) were never selected. Stage four generated another 258 (87 puzzles); one was selected at stage four, when no further generation stage remained. **No final-answer prompt was issued in any completed puzzle.**

The model also frequently returned headings, blank lines, commentary, Markdown labels, and complete equations in evaluator text. The upstream parser treats each newline of a proposal as a candidate and only an exact last-line evaluator label as a score. This interaction kept malformed states in the beam and discarded useful evaluations. It is model-output behavior interacting with the unchanged upstream parsing, scoring, and cache rules. The replay found no adapter defect.

## IDs 901–903, all four stages

The JSON trace contains the full raw text and all candidate-level mappings. The table gives call numbers and representative raw text; selected-state lists are the exact outputs of the pinned `get_current_numbers` extractor. Scores are in saved greedy order.

| ID/stage | Raw proposal evidence; parsed candidates | Evaluator evidence and scores | Selected remaining states |
| --- | --- | --- | --- |
| 901 / 1 | Call 1 begins `Input: 4 5 6 10` / `Possible next steps:`; both headings become candidates. 21 candidates. | Raw call 2: `impossible`, `impossible`, `impossible` → `0.003`. Selected scores: 40, 20, 20, 20, 1. | `6 10 20`; `4 10 30`; `5 5 6`; `4 4 5`; `5 6 14` |
| 901 / 2 | Proposal calls 23–27; call 23 again contains `Input:` and `Possible next steps:`. 29 candidates. | Selected scores: 40, 0.003, 0.003, 0.003, 0.003. An `impossible` label contributes 0.001, so heading states can enter the beam. | `6 30`; `Input: 6 10 20`; `Possible next steps:`; `Input: 4 10 30`; `Possible next steps:` |
| 901 / 3 | Proposal calls 50–54; call 50 returns `Possible next steps:` and `30 - 6 = 24 (left: 24)`. 50 candidates. | The `left: 24` candidate triggers call 55. Raw replies include `sure — 24 already equals 24.`; none has an exact recognized last line, so score 0. Selected scores: 60, 40, 40, 20, 1. | `10 34`; `6 30`; `2, 48`; `2, 6, 8`; `2 6 10` |
| 901 / 4 | Proposal calls 90–94; call 90 returns `34 − 10 = 24 (left: 24)`. 38 candidates. | Three `left: 24` candidates score 0 from the cached call-55 value. Selected scores: 1, 0.003, 0.003, 0.003, 0. | `2 6 10`; three `Possible next steps:`; `24` |
| 902 / 1 | Call 1 starts with `Input: 1 2 4 7` and `Possible next steps:`. 7 candidates. | Selected scores: 60, 60, 40, 20, 20. | `2 4 8`; `1 4 5`; `1 4 7`; `2 5 7`; `1 2 11` |
| 902 / 2 | Proposal calls 9–13; call 9 starts with headings. 55 candidates. | Selected scores: 60, 60, 60, 40, 40. | `2 12` three times; `4 6` twice |
| 902 / 3 | Proposal calls 46–50; call 46 contains `2 * 12 = 24 (left: 24)`. 26 candidates. | Five `left: 24` candidates score 0 using the ID-901 call-55 cache entry. Selected scores: 0.003, 0.003, 0.003, 0.003, 0.002. | Four `Input:` states and one `Possible next steps:` state |
| 902 / 4 | Proposal calls 57–61; call 57 again outputs `Input: 2 12` and `Possible next steps:`. 25 candidates. | Three `left: 24` candidates score 0. Selected scores: 0.003, 0.003, 0.003, 0.003, 0.002. | Four `Input:` states and one `Possible next steps:` state |
| 903 / 1 | Call 1 starts with `Input: 2 5 8 11` and `Possible next steps:`. 16 candidates. | Selected scores: 20, 20, 20, 1, 0.003. | `4 5 11`; `2 8 16`; `2 6 8`; `3 8 11`; `Input: 2 5 8 11` |
| 903 / 2 | Proposal calls 18–22; call 18 begins `Possible next steps:`. 56 candidates. | Raw evaluator call 23 ends one choice with `**Likely**` and another with `**impossible**`; only the exact `impossible` choice counts, giving 0.001. Selected scores: 40, 40, 20, 20, 20. | `4 6` twice; `3 8 8`; `4 5 11`; `2 8 16` |
| 903 / 3 | Proposal calls 43–47; call 43 contains `4 * 6 = 24 (left: 24)`. 44 candidates. | Two `left: 24` candidates score 0 from the same cached value. Selected scores: 40, 40, 20, 20, 0.003. | `4 6`; `8 32`; `3 8 8`; `2 8 16`; `Input: 4 6` |
| 903 / 4 | Proposal calls 61–65; call 61 again contains `4 * 6 = 24 (left: 24)`. 27 candidates. | Three `left: 24` candidates score 0. Selected scores: 20, 0.003, 0.002, 0.002, 0.002. | `2 8 16`; `Input: 4 6`; three `Possible next steps:` states |

For all three IDs, the fourth-stage prompt remained the proposal prompt because no third-stage selected state had extracted remaining state `24`. All 15 retained final candidates have upstream `r=0` and secondary exact validity `False`. Their final nonblank lines are headings or intermediate steps. In every case, the upstream evaluator's text before the first `=` has a number multiset different from the puzzle input. Examples: ID 901 ends with `20 / 10 = 2 (left: 2 6 10)` or `Possible next steps:`; ID 902 ends with `Input: 2 12`, `Input: 4 6`, or `Possible next steps:`; ID 903 ends with `5 + 11 = 16 (left: 2 8 16)` or a heading. None is a final expression using the four original numbers.

## Completed-batch audit (94 puzzles)

| Measure | Saved-record count |
| --- | ---: |
| Evaluator choices with unrecognized last-line label | 3,914 / 9,327 (all 94 puzzles) |
| Evaluation requests with all three labels unrecognized | 948 / 3,109 |
| Rounds with every numerical score exactly zero | 0 / 376 |
| Rounds with no score at least 1 (`likely` or `sure`) | 63 / 376 (50 puzzles) |
| Proposal lines turned into candidates | 11,313 |
| Heading / blank / other non-step proposal lines | 1,972 / 581 / 1,451 (4,004 combined) |
| Selected heading / blank / other non-step lines | 614 / 156 / 163 (933 of 1,869 selections) |
| Generated / selected extracted-`24` candidates | 452 / 1 |
| Final-answer prompts | 0 |
| Retained final candidate strings | 470, none with an `Answer:` last line |
| Upstream final zero from input-number mismatch / expression parse error | 467 / 3 |

The proposal line categories use a documented, diagnostic-only shape check. `step_shaped` means a two-operand equation followed by `(left: ...)`; it does not certify arithmetic correctness. The upstream parser performs no such check. A raw value reply ending in `**sure**` or `Judge: sure` is unrecognized; the original parser requires the final line to equal `sure` exactly. An all-zero round is rare because an exact `impossible` label still contributes 0.001.

## Complete equations seen outside the required final-answer form

A conservative diagnostic audit normalized multiplication/division symbols and LaTeX delimiters, then required an exact arithmetic expression using each original input number once and equaling 24. It did not change any saved score or search step.

- Two proposal responses contain such a line: ID 921 call 17 has `(13 - 9) × (5 + 1) = 24` inside explanatory prose; ID 966 call 12 has `(13 - 10) × (9 - 1) = 24` inside `For example, \(...\)`. Neither line is a strictly valid upstream final-output line. ID 921's line survives inside four retained final strings, but the evaluator only examines the last nonblank line and the text before its first `=`; its extra prose and intermediate equations yield zero. ID 966's line is not retained at the end.
- Another 242 **evaluator choices** across 89 puzzles contain a correct full-input equation. For example, ID 901 call 85 includes `Answer: 4 * 5 + (10 - 6) = 24` followed by `Judge: sure`; the other choice contains `(4 * 5) + (10 - 6) = 24`. These are judge replies, not proposal or final-answer outputs. The upstream scorer uses only their exact last-line label; their equations cannot become answer candidates through the original search.
- Four of 470 retained final strings, all from ID 921, contain a correct equation somewhere in the trajectory; one has it on its last nonblank line, embedded in explanatory text. All four keep their original upstream and independent scores of zero. This diagnostic does not establish that a changed search would succeed.

## Adapter, replay, and accounting

The pinned vendor hashes and both dataset hashes match the v5 manifest. The original BFS, task wrappers, scorer, value cache, prompt file, and `test_output` loaded from the vendored directory. A network-disabled replay consumed all **4,670** saved request/result pairs in puzzle order, compared each prompt, model, `n`, stop, API payload, and call index, and compared every completed search trace and evaluator output. There were **zero divergences**. All 10,976 successful response choices matched their saved raw choice content, index, finish reason, and order. Request shapes were 1,512 `n=1` and 3,158 `n=3`; no choice index was out of sequence. The replay recorded 5,976 cross-puzzle value-cache hits, 2,058 same-puzzle hits, and 3,156 misses, consistent with one task object retained across puzzles. It sent no request and wrote no experiment record.

`requests_sent=4670` counts request files. `responses_recorded=4670` counts **result records**, comprising 4,664 successful responses and six saved error records (two timeouts and four HTTP 500 errors); there are no ambiguous requests. The six failed puzzles contain 68 request files: 62 successful replies followed by the six errors. Summing usage once from each unique successful result record yields **1,303,954 prompt tokens** and **6,869,453 completion tokens**, matching the adapter summary. The six errors have no recorded usage. Cached replay adds no request file or token usage. These batch totals exclude the separate pilot and compatibility probes.

## Classification and next step

The zero-score batch is primarily an interaction of **model output format** with **upstream parser/scorer fragility and task-wide caching**. The pinned final evaluator acts as written and rejects outputs without a final equation using exactly the input numbers. It is strict about text placement, as ID 921 demonstrates. The adapter preserved choice order, request configuration, cache replay, and upstream evaluation; no adapter defect or replay divergence was found. The six operational API failures are separate from the 94 completed zero scores.

The smallest next step is to review this trace and decide whether to run a **separately named diagnostic experiment** that changes only the API-boundary or model-output contract, with new settings, manifest, and results. That would require paid calls if it generates new model responses. No recovery or modified search is part of this diagnosis.
