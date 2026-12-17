# Haleema's second execution of the hard BlocksWorld notebook (2026-12-01)

Moved here on 2026-12-17 from `notebooks/04_haleema_blocksworld 1_hard100.ipynb` during the repository clean-up (`reports/REPOSITORY_CLEANUP.md`). The file is the exact committed version (Git blob `d1f034424974e8e30512e65cfdb5a134bfb8915b`, SHA-256 `d12f524dcfa4f2e276e5deed6435c74889027bc4a8caa4ae45826d1b47349a60`). It was added in commit `14e91d5b9` (2026-12-03, Haleema, "blocksworld results").

**Do not use it for the paper's numbers, and do not run it.** The authoritative hard-set notebook is `notebooks/04_haleema_blocksworld_hard100.ipynb`.

## Why it is kept

Its saved outputs are the only record of the second execution of the hard set. Its cells 36 and 62 reuse the per-problem CSVs that are now in `results/blocksworld_hard/`: published-function BFS 25/100 each and GBFS 77, 83, 83, **80, 80** (mean **80.6**). The paper's run gave 77, 83, 83, **78, 83** (mean **80.8**; saved outputs of the main notebook, cells 38 and 67). See `results/blocksworld_hard/PROVENANCE.md`.

## What it is

- Its cell sources are identical to Haleema's original notebook as received on 2026-11-21 (`archive/haleema_2026-11-21/04_haleema_blocksworld_hard100.ipynb`). It therefore predates the offline guard: there is no `scripts/offline_mode.py` cell and no `%%paid` / `%%rerun` / `%%needs_saved` markers. Running it could rewrite files in `results/blocksworld_hard/`, and with `RUN_PAID = True` it would make paid calls.
- Kernel metadata: Python 3.14.10, on Haleema's macOS account (a different project folder from the first execution).
- Its model cells made no successful call. Every pilot and ToS-ours row in `results/blocksworld_hard/` records `llm_errors` equal to `llm_calls` and 0 tokens. Cell 44 shows a `USE_MOCK = True` dry run (results in `results/blocksworld_hard/mock/`; never results).
- Its outputs contain personal absolute paths (macOS). They were left unchanged: the outputs are evidence.
