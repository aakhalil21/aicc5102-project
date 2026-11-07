# Crossword ToT value-format arm: offline failure diagnosis and bounded recovery

This audit concerns only the [separate format-adapted arm](../results/crosswords/tot/upstream_dfs_value_format_v1/). Its initial 20-puzzle result remains 10 `SEARCH_COMPLETED`, nine `OPERATIONAL_FAILURE`, and one effective `PROMPT_REJECTION`, with no unrun IDs. Seven saved deepest-state boards match references, but one of those belongs to failed ID 3; **six completed searches** have exact deepest-state boards. The nine failures and ID 2 rejection remain in their original [result files](../results/crosswords/tot/upstream_dfs_value_format_v1/).

## Saved failure evidence

Every successful saved response preceding each failure was checked against its raw-response hash and JSON body. Every failed request is linked by request hash to its saved error, and every puzzle has a saved partial trace and cache. `—` means there was no HTTP response or provider code. Token pairs are **recorded input/output tokens** from successful calls; the failed calls have unknown token usage.

| Local ID | Failed call (`n`) | Exception; HTTP; provider code | Kind | Saved states / responses | Recorded input / output tokens | Recovery |
|---:|---:|---|---|---:|---:|---|
| 2 | 79 (`8`) | `BadRequestError`; 400; `invalid_prompt` | provider prompt rejection | 92 / 79 | 49,351 / 998,957 | No: provider rejection |
| 3 | 47 (`1`) | `APITimeoutError`; —; `—` | timeout | 23 / 47 | 26,174 / 221,625 | Yes: transient timeout |
| 4 | 52 (`8`) | `APITimeoutError`; —; `—` | timeout | 38 / 52 | 33,513 / 506,368 | Yes: transient timeout |
| 6 | 2 (`8`) | `APITimeoutError`; —; `—` | timeout | 1 / 2 | 985 / 60,899 | Yes: transient timeout |
| 7 | 29 (`8`) | `APITimeoutError`; —; `—` | timeout | 9 / 29 | 18,078 / 176,837 | Yes: transient timeout |
| 10 | 2 (`8`) | `APITimeoutError`; —; `—` | timeout | 1 / 2 | 988 / 69,888 | Yes: transient timeout |
| 11 | 0 (`8`) | `APITimeoutError`; —; `—` | timeout | 0 / 0 | 0 / 0 | Yes: transient timeout |
| 15 | 68 (`8`) | `APITimeoutError`; —; `—` | timeout | 62 / 68 | 43,697 / 719,194 | Yes: transient timeout |
| 16 | 0 (`8`) | `APITimeoutError`; —; `—` | timeout | 0 / 0 | 0 / 0 | Yes: transient timeout |
| 17 | 0 (`8`) | `APITimeoutError`; —; `—` | timeout | 0 / 0 | 0 / 0 | Yes: transient timeout |

All nine operational failures are `APITimeoutError` at approximately 120 seconds, with no HTTP status, provider code, raw response, or usage for the failed request. IDs 11, 16, and 17 timed out on their first request and therefore have zero **recorded** tokens; their actual failed-call usage is unknown. The remaining timeout traces stop at a `call gpt` point after the listed partial progress. No saved timeout is a server error, empty/truncated response, or authentication/parameter error. The 120-second SDK timeout is unchanged for recovery; this is an operational limit, separate from the pinned 100-visited-state search limit. There is no demonstrated transport or error-classification bug in these nine records.

ID 2 is distinct. Its saved [request](../results/crosswords/tot/upstream_dfs_value_format_v1/puzzle_02/calls/call_000079/request.json) is an `n=8` proposal call, and the [error](../results/crosswords/tot/upstream_dfs_value_format_v1/puzzle_02/calls/call_000079/error.json) is HTTP 400, `error.code=invalid_prompt`, `error.type=invalid_request_error`, with the provider message that the prompt was flagged as potentially violating its usage policy. The saved record does not identify which part of the prompt triggered the filter. ID 2 is excluded from recovery. Its [continuation record](../results/crosswords/tot/upstream_dfs_value_format_v1/puzzle_02/continuation.json) retains the historical stop and supplies the effective `PROMPT_REJECTION` summary label.

## Recovery method and limits

The [recovery runner](../scripts/crossword_tot_upstream/recovery.py) writes to [a separate directory](../results/crosswords/tot/upstream_dfs_value_format_recovery_v1/) and binds its manifest to every initial result and the existing formatting policy. It never edits initial requests, responses, errors, results, traces, caches, usage, or costs. It skips all ten completed searches, including completed incorrect or partial boards, and skips ID 2. It processes only the nine listed timeouts. Authentication and unsupported-parameter errors still stop the recovery pass; a new prompt rejection ends only its current puzzle and is not retried.

The pinned DFS search stack was not serialized in the initial run. Therefore each recovery attempt starts from the **original previous-puzzle cache checkpoint**, then deterministically replays that puzzle’s successful saved calls in original order to rebuild the search state. Network-disabled replays of all nine initial prefixes reached the exact failed call and matched all saved `infos` entries and post-failure proposal/value caches. A recovery attempt links reused calls by request and response hashes and sends new calls only after that matching prefix. Its second attempt, if needed, replays successful calls from its first attempt. A mismatched prompt, response, formatting record, or cache stops before a new request. Recovery does not propagate newly generated cache entries into unrelated puzzles’ original prefixes; that would change their historical request paths.

Each eligible puzzle has at most **two recorded recovery attempts**. A second attempt occurs only after a new timeout or HTTP 5xx error; there is a finite **2-second backoff** between them. SDK retries remain disabled, and the per-request SDK timeout stays **120 seconds**. Empty/truncated responses, ambiguous interrupted requests, prompt rejection, authentication, unsupported parameters, and completed searches are not retried to seek a correct board. The pinned prompts, `n=8` proposal sampling, `n=1` value calls, DFS, formatting rule, cross-puzzle cache scope of the initial run, and search limits remain unchanged. The only departure added here is the explicit, separate operational recovery policy.

## Final saved recovery history

The initial result remains **10 completed searches, six exact completed solutions, nine operational failures, and one prompt rejection** on the 20 planned IDs. The separate recovery records yield **12 completed searches, seven exact completed solutions, five completed but non-exact, seven operational failures, and one prompt rejection**, with no unrun IDs. IDs 3 and 7 completed on recovery attempt 1. Each of the other seven eligible IDs used both permitted attempts and still failed. There is no unused attempt for an eligible unfinished puzzle; ID 2 remains excluded. All latest operational errors are saved `APITimeoutError` records with no HTTP response, provider code, response text, or token usage for the failed request. The saved error does not establish whether the provider generated unreported tokens.

| Local ID | Recovery attempts used | Latest outcome / failed call | Final status |
|---:|---:|---|---|
| 3 | 1 | Search completed | Exact completed solution |
| 4 | 2 | `APITimeoutError`, `call_000052` | Operational failure |
| 6 | 2 | `APITimeoutError`, `call_000002` | Operational failure |
| 7 | 1 | Search completed | Completed, non-exact partial board |
| 10 | 2 | `APITimeoutError`, `call_000002` | Operational failure |
| 11 | 2 | `APITimeoutError`, `call_000000` | Operational failure; no saved board |
| 15 | 2 | `APITimeoutError`, `call_000068` | Operational failure |
| 16 | 2 | `APITimeoutError`, `call_000002` | Operational failure |
| 17 | 2 | `APITimeoutError`, `call_000000` | Operational failure; no saved board |

These outcomes are in the separate [attempt 1](../results/crosswords/tot/upstream_dfs_value_format_recovery_v1/attempt_01/) and [attempt 2](../results/crosswords/tot/upstream_dfs_value_format_recovery_v1/attempt_02/) result and error files. The recovered outcome replaces the initial failure **only in the combined view**; all initial records remain reportable. The original-code pilot and its blocked batch remain separate.

## Accuracy with explicit denominators

The reported answer is the paper-described **deepest visited state, first on depth ties**, independently checked against each reference board. This differs from the separately saved oracle best-visited-state statistic. Letter accuracy counts correct cells out of 25, and word accuracy counts correct across and down entries out of 10. The primary denominator is **all 20 planned puzzles**. The letter and word percentages below are **completion-conditioned credit over all planned puzzles**: incomplete searches, including saved partial boards, earn no completed-search answer credit. Conditional metrics over completed searches are shown for interpretation, not substituted for the primary result.

| Outcome | Completed / planned | Correct letters from completed boards / 500 planned cells | Correct words from completed boards / 200 planned entries | Exact completed boards / planned |
|---|---:|---:|---:|---:|
| Initial | 10/20 | 238/500 (47.6%); 238/250 (95.2%) conditional on completion | 86/200 (43.0%); 86/100 (86.0%) conditional | 6/20 (30.0%) |
| After recovery | 12/20 | 287/500 (57.4%); 287/300 (95.7%) conditional | 104/200 (52.0%); 104/120 (86.7%) conditional | 7/20 (35.0%) |

**Partial-board observations are separate from completed-search accuracy.** The initial arm has 17 saved evaluable deepest-state boards: 353/425 letters (83.1%) and 120/170 words (70.6%). Its seven exact-board observations include failed ID 3, so only six count as exact **completed** solutions. The combined view has 18 saved evaluable deepest-state boards: 360/450 letters (80.0%) and 122/180 words (67.8%); the two other IDs have no board. These observational percentages include partial boards from failed or rejected searches and are not the primary success rate. Five of the 12 completed searches are non-exact (IDs 0, 5, 7, 13, 14); only ID 5 among these has a complete but incorrect deepest board.

## Recorded cost and interpretation

| Scope | API attempts / successful responses / error records | Completion choices | Input / output / total recorded tokens | Missing usage | Summed API request seconds |
|---|---:|---:|---:|---:|---:|
| Initial 20-ID batch, including pilot once | 1,058 / 1,048 / 10 | 3,029 | 625,328 / 6,871,109 / 7,496,437 | 10 | 17,472.68 |
| Incremental recovery only | 80 / 66 / 14 | 241 | 36,029 / 348,242 / 384,271 | 14 | 2,876.00 |
| Cumulative new API cost | **1,138 / 1,114 / 24** | **3,270** | **661,357 / 7,219,351 / 7,880,708** | **24** | **20,348.68** |

Recovery replayed **324** successful saved call positions to restore search state. Those links contribute **zero** new API attempts, choices, tokens, or request seconds in this table. All 24 missing-usage records are failed requests; their actual token usage is **unknown**, not zero. Summed request seconds are not wall-clock runtime. The original-code compatibility probe and blocked ID 0 pilot are outside this format-adapted arm's cost table; see the [original-code report](crossword_tot_upstream_reproduction.md).

This is **pinned upstream DFS with documented adaptations**, not an exact replication of the paper's model and settings. The pinned executable notebook uses eight proposal choices, a 100-visited-state bound, three successors per state, and cross-puzzle proposal/value caches; the paper describes five proposal samples. The Azure boundary maps `gpt-4` to `gpt-6-luna-2`, retains native `n=8`/`n=1` and `stop=null`, omits explicit temperature and token caps, sets a 120-second request timeout with zero SDK retries, and records isolated operational failures. The separate formatter supplies only explicit, unambiguous evaluator labels to the unchanged upstream parser; it changes pruning outcomes relative to the blocked original-code pilot. The recovery arm adds at most two explicitly recorded attempts for eligible timeouts, with a two-second gap and exact saved-response replay. Prompts, proposal parsing, DFS, search bounds, and generation sample counts were not altered by this recovery. Seven persistent timeouts and one provider prompt rejection limit conclusions about solving ability; the 7/20 exact completed result is the outcome of this configuration and operational policy.

The [notebook](../notebooks/01_awwab_game24_crosswords.ipynb) now reports the saved final comparison. Its recovery cell C reads the combined summary offline. No further API calls are needed for these conclusions.
