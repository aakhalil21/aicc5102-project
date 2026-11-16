# ToS paper source (for offline crossword tests)

Two offline tests in `scripts/crossword_tos_paper/` check that our transcription of the
paper's Appendix A DFS code and the B.2 crossword prompts matches the paper's LaTeX source.

We do not commit the paper source itself (it belongs to the authors). Download it here:

```
curl -L -o third_party/tos_paper/tos_2404_11833v3_source.bin https://export.arxiv.org/src/2404.11833v3
```

| File | Source | SHA-256 |
| --- | --- | --- |
| `tos_2404_11833v3_source.bin` | https://export.arxiv.org/src/2404.11833v3 (arXiv 2404.11833 v3, gzip tar) | `8febe2d83ea2c3531ea598241decd01b52418059a13a5478dac07e222513a1fa` |

The expected hash is the one we recorded when we first transcribed the prompts
(`source_archive_sha256` in `scripts/crossword_tos_paper/published_prompts.json`).

- If the file is missing, the two tests that need it are **skipped** with a message.
- If the file is there but the hash is different, those tests **fail**. Do not replace the
  expected hash; find out why the file changed first.
