# Original-code Game24 ToT: Azure requests without an explicit token cap

This is the active Game24 ToT reproduction directory. Its `manifest.json` records the pinned upstream source and prompt hashes, ordered project IDs 901–1000, Azure deployment/API version, and this exact departure:

> Explicit token cap omitted; provider/model defaults apply. This differs from the upstream max_tokens=1000 setting.

The adapter accepts the pinned wrapper's local `max_tokens=1000` argument but never places `max_tokens` or `max_completion_tokens` in an Azure request. Temperature, sampling, prompts, parsing, search and final evaluation remain unchanged. The older `upstream_reproduction_v1` directory has a different manifest and is not used for these requests; no responses are mixed across configurations.

**Live compatibility, pilot and batch have not run.** Start at the new notebook section's B configuration cell, then run C and D. To make the paid compatibility probe, enable `UPSTREAM_TOT_SWITCHES.RUN_LIVE_COMPATIBILITY_CHECK` in B and run E. Review `compatibility.json` before enabling the pilot in F. Review the pilot in G before enabling the batch in H. I reads saved results offline.

The Azure adapter disables automatic SDK retries, unlike the pinned legacy client's unbounded backoff. Isolated timeouts and response diagnostics leave the current puzzle incomplete and allow the next puzzle; authentication and unsupported-parameter errors stop the batch. Empty, missing or truncated model content is saved raw and flagged outside upstream parsing. A manifest or replay-request mismatch also stops the batch. Safety-budget and user interruptions stop the current invocation with an incomplete puzzle. Completed incorrect answers are retained without automatic retry.
