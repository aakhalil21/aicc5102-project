# Boxoban ToS initial 60-level run

Use [the notebook](../../../notebooks/04_boxoban_tos_extension.ipynb), cells A–F. The corresponding repository-root commands are:

```powershell
python -m scripts.boxoban_tos.acquire      # official pinned complete archive and files
python -m scripts.boxoban_tos.data         # streaming audit and fixed selection; costly offline pass
python -m scripts.boxoban_tos.develop      # synthetic and training development checks
python -m scripts.boxoban_tos.generation freeze   # immutable protocol; offline
python -m scripts.boxoban_tos.generation generate # PAID only if uncached, six-call total budget
python -m scripts.boxoban_tos.check        # saved source and isolated semantics; offline
python -m scripts.boxoban_tos.evaluate     # reference then three seeds on only 60 boards; offline
python -m scripts.boxoban_tos.summarize    # saved CSV tables and figure; offline
```

The six initial generation calls and all 240 local searches have completed. `evaluate` reuses every matching JSONL result, including capped or failed searches. Generation reuses request records only when seed, complete conversation, payload, deployment/API version, endpoint hash and manifest hash match. A request saved without an outcome is ambiguous and is never automatically resent. No feedback or correction is built into this initial run. The selected boards and frozen limits cannot be changed in this directory; a changed configuration needs a new version.

The complete 1,505-file raw dataset and pinned archive are local under Git-ignored `data/boxoban/raw/`. They are required for full local reparse/replay, or can be reacquired from the pinned commit using the acquisition script. Compact file hashes, audit, selection, requests, raw generation responses, generated sources, component checks, per-puzzle outcomes, summaries, figure, and the [report](../../../reports/boxoban_tos_extension.md) are reviewable evidence. The official server may not support byte-range archive transfers; the acquisition script then restarts the archive transfer while reusing verified extracted files. Do not treat the archive transfer itself as proof of byte-range resume.
