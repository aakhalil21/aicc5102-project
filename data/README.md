# Shared datasets

We use these existing datasets for our Thought of Search project. Source files are unchanged. SOURCES.json records the source commit, original location and SHA-256 checksum for every packaged source file. Upstream licence notices are in ../third_party/.

| Folder | Contents | Size |
| --- | --- | --- |
| game24 | Puzzles from the official ToT repository | 1,362 rows |
| crosswords | ToT clues and answer grids; AutoToS candidate lists | 20 puzzles |
| blocksworld | AutoToS PDDL problems and domain | 502 problems: 447 four-block and 55 five-block |
| blocksworld_hard | 850 PDDL problems, `domain_bw.pddl`, `prompts.json` (from Haleema's Archive.zip, 2026-11-21): the BlocksWorld part of BLR-850 on Zenodo, cited as v2 ([10.5281/zenodo.23014070](https://doi.org/10.5281/zenodo.23014070), CC BY 4.0), byte-identical to v1 ([10.5281/zenodo.20094411](https://doi.org/10.5281/zenodo.20094411)) | 850 problems: 50 for each size from 4 to 20 blocks |
| prontoqa | AutoToS example_pool.json | 4,000 examples |

## Important details

- crossworld.csv is the upstream spelling. It has one header row and 20 records. The first two columns hold JSON horizontal and vertical candidate arrays. Ignore unused trailing columns. There are ten candidates for each of ten clues. All gold answers occur in their corresponding lists. Some entries have wrong lengths or are duplicated; preserve raw data and document any filtering. This follow-up repository matches the stated ToS setup, but exact historical provenance for all candidates is not established.
- The 20-puzzle crossword file is deliberately used instead of the larger mini0505.json file.
- BlocksWorld files are byte-identical to RAP's generated_basic collection. The domain definition is supplied alongside blocks_instances/.
- The PrOntoQA pool exactly matches the 4,000 in-context examples in RAP's data/prontoqa/345hop_random_true.json, in order. It is not RAP's separate 500 test examples. Do not use evaluation questions as prompt demonstrations.
- blocksworld_hard/ is used by `notebooks/04_haleema_blocksworld_hard100.ipynb`. `manifest_sha256.json` lists the SHA-256 of all 852 files, and `scripts/verify_datasets.py` checks them, plus: 50 problems per size (IDs 1-50 = 4 blocks, ..., 801-850 = 20 blocks), consistent states, no duplicates, goals with only `on` facts (1-18 per problem, median 9), 850/850 prompts matching the PDDL, and the seed-2026 pilot IDs. Source: BLR-850 (BlocksWorld part) on Zenodo, cited as v2, DOI 10.5281/zenodo.23014070 (concept DOI 10.5281/zenodo.20094410, all versions); all 852 files are byte-identical to v1 (DOI 10.5281/zenodo.20094411) and v2. CC BY 4.0, creators listed as "Anonymous Authors". Problems and prompts were generated with PlanBench's generator (per the v2 description). Checksum evidence: `SOURCES.json` and `results/_derived/blocksworld_hard/dataset_provenance_check.md`.
- Known inconsistency in blocksworld_hard/, present in the published dataset and left unchanged: `domain_bw.pddl` uses `on-table`, `arm-empty`, `pickup` and `putdown`, but the problem files use `ontable` and `handempty` (and the notebook uses `pick-up` and `put-down`). A PDDL planner given both files as they are would reject them. The notebook never reads `domain_bw.pddl`; its own action rules and validator define the domain.
- AutoToS is a follow-up method, not the original ToS implementation. Borrowing its data does not mean we are reproducing AutoToS.
- These files need no API key. New LLM calls require separate model access.
- Dataset integrity checks are not a claim that we have reproduced the paper's solver results.

## Verify files

From the repository root, run:

```powershell
.\.venv\Scripts\python.exe scripts/verify_datasets.py
```

Main sources: https://github.com/princeton-nlp/tree-of-thought-llm ; https://github.com/IBM/AutoToS ; https://github.com/Ber666/RAP . Retain their licence notices and cite the papers and repositories in our report. Repository licences are included as supplied; no new blanket licence is assigned to third-party material.
