# Seeded Game24 ToS (separate experiment)

From the repository root, in order:

```powershell
python -m scripts.seeded_tos_runner prepare   # offline; freezes both task manifests
python -m scripts.seeded_tos_runner generate  # PAID only for uncached initial turns; global maximum 12
python -m scripts.seeded_tos_runner evaluate  # offline local checks and search
python -m scripts.seeded_tos_runner show      # offline saved summary
```

The [notebook](../../../notebooks/01_awwab_game24_crosswords.ipynb) has separate A–D cells for each task. Its generation, evaluation and display cells pass `game24` or `crosswords` to the same commands, so they operate on one task at a time. Both setup cells run the shared offline `prepare` check. All 12 initial paid requests have already completed; exact saved-call replay incurs no new request.

Seeds 11, 22 and 33 use the same published Game24 Appendix B.1 Run 1 initial prompts. Each starts a fresh conversation, and its goal request includes its own saved successor response. Generation uses the historical 4,096 completion-token cap and 120-second timeout, explicit `n=1`, omitted temperature/top-p/reasoning effort, and zero SDK retries. The actual payload and full response/error are saved per turn, before/after each one-shot request. A saved request without an outcome is ambiguous and is never resent automatically.

The unchanged notebook Appendix A BFS searches all 1,362 canonical IDs locally; IDs 901–1000 are a secondary subset. Generated arithmetic and goal predicates are not corrected. Independent exact expression validation occurs after search. A 10-second external per-puzzle process safeguard is recorded in the manifest; its hits remain resource-limited outcomes. Source safety/interface, controlled semantics and dataset accuracy are separate checks. The full per-seed results and resource accounting are in `summary.csv` and `aggregate.json`; per-puzzle records are under `seed_*/puzzles/`. New local solving incurs zero API calls. The seed compatibility probe established request acceptance only, not deterministic replay or internal seed enforcement.
