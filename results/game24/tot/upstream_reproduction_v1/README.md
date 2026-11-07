# Original-code Game24 ToT with Azure GPT-6

This directory is separate from the historical adapted ToT runs. `manifest.json` pins the Princeton repository commit, SHA-256 hashes, ordered upstream indices 900–999 / project IDs 901–1000, prompt hashes, Azure deployment/API version, and method settings. The original source files are in `third_party/tree_of_thought_llm_8050e67/`.

The live compatibility check, pilot, and batch have **not run**. No Azure response files or accuracy results exist yet. The notebook's new section explains the paid switches and review gate.

The pinned `requirements.txt` is retained for provenance. The new boundary uses the project's installed modern `openai` and `python-dotenv`; the unchanged task/search imports `numpy`, `pandas`, and `sympy`. The pinned `models.py` depends on legacy `openai==0.27.7` and `backoff`; it is retained unchanged but not imported because the Azure boundary supplies its `gpt` function.

The pinned search uses proposal generation, three value samples, greedy selection of five candidates, four stages including the final answer, and a value cache that persists across puzzles. The pinned task supplies its prompts, parsing, value weights, and final `test_output` evaluator. The Azure adapter replaces only the obsolete `tot.models.gpt` API boundary, records each request and response, and replays saved calls through the original search when resuming. The SDK is set to zero automatic retries; the upstream legacy client used unbounded exponential backoff. This operational difference is explicit, and failed calls remain incomplete for review.

The primary per-puzzle scores call the unchanged upstream `Game24Task.test_output`. For completed puzzles, the summary uses the same `run.py` formulas: mean score across retained answers and whether any retained answer scores 1. It also reports a planned-100 denominator with incomplete puzzles explicit. The separate exact-arithmetic audit does not alter either upstream score.

The default compatibility check requests temperature 0.7, `max_tokens=1000`, three samples, and `stop`. Azure GPT-6 support is unknown until the paid check runs. If an endpoint adaptation is necessary, set an explicit policy and written reason in configuration cell B, then use a **new** results directory to preserve the failed probe. Modern `max_completion_tokens=1000` includes reasoning tokens and does not provide the same visible-output budget as legacy `max_tokens=1000`.

Each puzzle's `calls/` directory will contain a request file before each API call and a result file with raw response or failure afterward. A request without a result is ambiguous and will not be silently resent. `result.json` marks a completed puzzle, including upstream and separately labelled exact-arithmetic audit scores. A safety budget stop or isolated failure remains incomplete. Incorrect completed answers are never automatically retried.

## VS Code run order

In a fresh notebook kernel, run only the newly added cells in order: **B configuration → C source checks → D offline checks**. In B, set `UPSTREAM_TOT_SWITCHES.RUN_LIVE_COMPATIBILITY_CHECK = True`, then run **E compatibility** once. Review `compatibility.json`. If it passes, enable `UPSTREAM_TOT_SWITCHES.RUN_TOT_PILOT = True` in B and run **F pilot**, then **G review**. Read the pilot record and call files; enter a review note and set `UPSTREAM_TOT_REVIEW_PILOT = True` before running G again. A wrong pilot answer may still be reviewed as an implementation-ready run.

After the review file exists, set `UPSTREAM_TOT_SWITCHES.RUN_TOT_BATCH = True` in B and run **H batch**. Run **I summary** whenever needed. If interrupted, restart the kernel, run B and C, then H with the same configuration and result directory. The adapter replays recorded calls through the upstream search before making any missing calls. It does not start a background worker, so Codex does not need to monitor the batch. An ambiguous request or recorded failure is kept incomplete for review, and a systematic API failure stops the batch.
