# Boxoban ToS 500k state-budget follow-up

This directory is separate from the immutable [100k baseline](../tos_seeded_v1/README.md). It reuses the exact frozen 60 boards and four saved component sets. The new condition changes only the discovered-state cap from 100,000 to 500,000; wall time remains 30 seconds and the Windows Job Object process-memory cap remains 1 GiB. It makes **no Azure calls**.

Run from the repository root, or use cells G–I in [the notebook](../../../notebooks/04_boxoban_tos_extension.ipynb):

```powershell
python -m scripts.boxoban_tos.state_budget prepare   # offline hash/config verification
python -m scripts.boxoban_tos.state_budget evaluate  # local 240-search pass; exact saved outcomes reused
python -m scripts.boxoban_tos.state_budget validate  # independent replay of saved solutions
python -m scripts.boxoban_tos.state_budget_summary   # saved-only tables and figure
```

All 240 new-condition searches are saved under `runs/` as append-only JSONL. Each record has a manifest, board and component hash. On resume, matching saved records are reused, including limits and errors; a mismatch stops without retrying. The baseline JSONL files are read only for the paired analysis. The [comparison report](../../../reports/boxoban_state_budget_500k.md) explains outcomes, costs, limits and interpretation.
