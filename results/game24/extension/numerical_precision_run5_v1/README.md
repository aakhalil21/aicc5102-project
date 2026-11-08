# Game24 numerical-precision extension (offline)

From the repository root:

```powershell
python scripts/game24_precision_extension.py check
python scripts/game24_precision_extension.py run
python scripts/game24_precision_extension.py show
```

`run` reuses complete saved results only when its full manifest matches. A changed configuration or incomplete result directory stops with an error; use a new named directory after reviewing it. No API client is imported. The published Run 5 successor, Appendix A BFS, and existing exact validator are loaded from pinned historical notebook cells without altering them. See `manifest.json` for source/dataset/certificate hashes, numeric policies, state-key behavior, timing order, and platform.

`per_puzzle.csv` records the first deterministic pass; `timing_repetitions.csv` records all three passes and separate search, reconstruction, and validation times. `summary.csv` uses all 1,362 planned IDs per condition. `paired_disagreements.csv` includes every ID and flags differences. The PNGs show full-denominator correctness and search costs. The 901–1000 subset is secondary. These repeated timings are not model seeds.

Full valid expressions in the previous fresh ToS verification CSV were independently revalidated as solvability certificates before this experiment. The new extension incurs zero API requests/tokens; the historical generation cost of the earlier ToS functions remains separate.
