# Shared datasets

We use these existing datasets for our Thought of Search project. Source files are unchanged. SOURCES.json records the source commit, original location and SHA-256 checksum for every packaged source file. Upstream licence notices are in ../third_party/.

| Folder | Contents | Size |
| --- | --- | --- |
| game24 | Puzzles from the official ToT repository | 1,362 rows |
| crosswords | ToT clues and answer grids; AutoToS candidate lists | 20 puzzles |
| blocksworld | AutoToS PDDL problems and domain | 502 problems: 447 four-block and 55 five-block |
| prontoqa | AutoToS example_pool.json | 4,000 examples |

## Important details

- crossworld.csv is the upstream spelling. It has one header row and 20 records. The first two columns hold JSON horizontal and vertical candidate arrays. Ignore unused trailing columns. There are ten candidates for each of ten clues. All gold answers occur in their corresponding lists. Some entries have wrong lengths or are duplicated; preserve raw data and document any filtering. This follow-up repository matches the stated ToS setup, but exact historical provenance for all candidates is not established.
- The 20-puzzle crossword file is deliberately used instead of the larger mini0505.json file.
- BlocksWorld files are byte-identical to RAP's generated_basic collection. The domain definition is supplied alongside blocks_instances/.
- The PrOntoQA pool exactly matches the 4,000 in-context examples in RAP's data/prontoqa/345hop_random_true.json, in order. It is not RAP's separate 500 test examples. Do not use evaluation questions as prompt demonstrations.
- AutoToS is a follow-up method, not the original ToS implementation. Borrowing its data does not mean we are reproducing AutoToS.
- These files need no API key. New LLM calls require separate model access.
- Dataset integrity checks are not a claim that we have reproduced the paper's solver results.

## Verify files

From the repository root, run:

```powershell
.\.venv\Scripts\python.exe scripts/verify_datasets.py
```

Main sources: https://github.com/princeton-nlp/tree-of-thought-llm ; https://github.com/IBM/AutoToS ; https://github.com/Ber666/RAP . Retain their licence notices and cite the papers and repositories in our report. Repository licences are included as supplied; no new blanket licence is assigned to third-party material.
