# Hard BlocksWorld dataset: provenance check (2026-12-14)

**Result: `data/blocksworld_hard/` is the BlocksWorld part of BLR-850 (Zenodo). All 852 files are byte-identical to both published versions (v1 and v2).** Machine-readable details: [`dataset_provenance_check.json`](dataset_provenance_check.json).

How it was checked: Zenodo REST API metadata for both records; `data.zip` of each version downloaded from zenodo.org into a scratch folder outside the repo; MD5 and size checked against the API; every file compared by name with `data/blocksworld_hard/`. Nothing in `data/` was changed. No model or API call was made.

## Zenodo records

| | v1 | v2 |
| --- | --- | --- |
| Record / DOI | 20094411 / [10.5281/zenodo.20094411](https://doi.org/10.5281/zenodo.20094411) | 23014070 / [10.5281/zenodo.23014070](https://doi.org/10.5281/zenodo.23014070) |
| Concept DOI (all versions) | 10.5281/zenodo.20094410 | 10.5281/zenodo.20094410 |
| Title | BLR-850: 850 Blocksworld, 850 Logistics and 850 Rovers PDDL Problems and Natural Language Prompts | same |
| Publication date | 2026-05-08 | 2026-09-28 |
| `version` field | not set | not set |
| Creators | "Anonymous Authors" | "Anonymous Authors" |
| License | CC BY 4.0 | CC BY 4.0 (also a `LICENSE` file in the zip) |
| Description | none | yes (quoted below) |
| File | `data.zip`, 3,331,330 bytes, md5 `b9d9755115fb66531f23cd14c4c47b60` | `data.zip`, 2,242,989 bytes, md5 `cadd181b77de537f622ff891d8292ca7` |
| Download check | MD5 and size match the API | MD5 and size match the API |
| Download SHA-256 | `80a5994366665a1e899ee45a1724778e1cbe27481a42ff73b8d26b3eb2c096c3` | `7304d83cc8b9d65f08da8e3e898e18484a5dc7a6188e5355a29f2a62cc9cc1e6` |

v1 → v2: the `blocksworld/`, `logistics/` and `rovers/` folders are identical. v2 adds `LICENSE` and `instances.csv` and drops macOS metadata (`.DS_Store`, `__MACOSX/`). Neither record lists the conference or a related paper; the v2 description names the manuscript only by title.

## Comparison with `data/blocksworld_hard/`

| File(s) | v1 | v2 |
| --- | --- | --- |
| `prompts.json` (ours: SHA-256 `32f35503…5e113c`, as expected) | byte-identical | byte-identical |
| `domain_bw.pddl` | byte-identical | byte-identical |
| `ground_truth/instance-1.pddl` … `instance-850.pddl` | 850/850 byte-identical | 850/850 byte-identical |
| Identical only after line-ending/whitespace normalisation | 0 | 0 |
| Different / missing | 0 / 0 | 0 / 0 |

All files use LF line endings, in our copy and in both versions. Our `manifest_sha256.json` (852 entries) matches every file on disk; there are no extra or missing files.

Because the BlocksWorld folder is the same in v1 and v2, the files alone cannot show which version Haleema downloaded. (Our copy came from her `Archive.zip`, which had a `__MACOSX/` folder, as v1's zip does; that may be only because the archive was made on a Mac, so it is not evidence either way.)

## Dataset facts (same result on our copy, v1 and v2)

- 850 problems, 50 per size; IDs 1–50 have 4 blocks, …, 801–850 have 20 blocks (block count = 4 + (id − 1) // 50 for every ID). v2's `instances.csv` agrees (size levels 1–17).
- Goals contain only `on` facts (7,369 `on` goal atoms; no other goal predicate).
- `:init` uses `handempty`, `ontable`, `on`, `clear`.
- **Predicate mismatch is in the original.** `domain_bw.pddl` (domain `blocksworld-4ops`) declares `on-table` / `arm-empty` and actions `pickup` / `putdown`, but every problem file uses `ontable` / `handempty`. The domain file is byte-identical to both Zenodo versions, so the mismatch is in the published dataset, not something we introduced. (Our notebook does not read `domain_bw.pddl`; its own rules and validator define the domain, with actions `pick-up` / `put-down`.) We did not check whether PlanBench's own files have the same mismatch.

## How the data was made (v2 description; v1 has none, and the zips contain no README)

> "Blocksworld and Logistics problems were generated with the generator distributed with PlanBench, and Rovers problems with the IPC 2005 generator. […] in Blocksworld the size level follows the number of blocks (4 to 20). Each domain is stratified into 17 size levels of 50 problems each. Hashing confirmed that no two problems coincide, and degenerate problems, whose goals were tautological or already satisfied in the initial state, were discarded."

> "The natural-language requests for Blocksworld and Logistics were produced with PlanBench's templated generator, keeping only the text after its STATEMENT marker. Each request therefore states an initial situation and a goal in an 'I have / I want' format, and contains neither domain information nor examples. […] Object names in a request may differ from those in the ground-truth problem, so formalizations should be compared up to object renaming."

The corpus accompanies the manuscript "Grounding Large Language Models in a Symbolic Formalization Environment for Natural-Language Planning" (v2 description). v1's publication date matches the LLM4Planning @ ICAPS 2026 timing given in our notes, but neither record states the venue.

## Proposed `data/SOURCES.json` change (not applied)

Replace the two existing `data/blocksworld_hard/` entries (SHA-256 values unchanged) with the entries below. `scripts/verify_datasets.py` reads only `path` and `sha256`, so the extra keys are safe. Citing v2 is suggested because it carries the description and the `LICENSE` file; v1 is named because its BlocksWorld files are identical. `source_commit` stays `null` (Zenodo has records, not commits). The 850 problem files stay covered by `manifest_sha256.json`.

```json
{
 "path": "data/blocksworld_hard/domain_bw.pddl",
 "sha256": "e973aeb04a9137d510bde7019d6f18057d7984187994a79c06629f8c1fb040bd",
 "source": "https://zenodo.org/records/23014070 (data.zip: data/blocksworld/domain_bw.pddl)",
 "source_commit": null,
 "dataset": "BLR-850: 850 Blocksworld, 850 Logistics and 850 Rovers PDDL Problems and Natural Language Prompts (BlocksWorld part)",
 "version": "Zenodo v2, record 23014070, published 2026-09-28. The BlocksWorld files are byte-identical in v1, record 20094411 (https://zenodo.org/records/20094411, 2026-05-08).",
 "doi": "10.5281/zenodo.23014070",
 "concept_doi": "10.5281/zenodo.20094410",
 "license": "CC-BY-4.0",
 "creators": ["Anonymous Authors"],
 "checksum_evidence": "Zenodo API md5 of data.zip: v2 cadd181b77de537f622ff891d8292ca7, v1 b9d9755115fb66531f23cd14c4c47b60; both downloads matched. All 852 files in data/blocksworld_hard/ are byte-identical to data/blocksworld/ in both versions (checked 2026-12-14, results/_derived/blocksworld_hard/dataset_provenance_check.json).",
 "note": "Received as Archive.zip from Haleema on 2026-11-21. Known inconsistency, present in the published dataset (byte-identical domain file) and left unchanged: domain_bw.pddl (domain blocksworld-4ops) uses the predicates on-table / arm-empty and actions pickup / putdown, but the problem files use ontable / handempty and the notebook uses pick-up / put-down. A PDDL planner given both files as they are would reject them. The notebook does not read domain_bw.pddl: its own bw_apply rules and validator define the domain."
},
{
 "path": "data/blocksworld_hard/prompts.json",
 "sha256": "32f35503892b74bafe8f0b2c355cbd422a17e9a873667518319eb3499a5e113c",
 "source": "https://zenodo.org/records/23014070 (data.zip: data/blocksworld/prompts.json)",
 "source_commit": null,
 "dataset": "BLR-850 (BlocksWorld part)",
 "version": "Zenodo v2, record 23014070; byte-identical in v1, record 20094411",
 "doi": "10.5281/zenodo.23014070",
 "concept_doi": "10.5281/zenodo.20094410",
 "license": "CC-BY-4.0",
 "creators": ["Anonymous Authors"],
 "checksum_evidence": "byte-identical to both Zenodo versions (see the domain_bw.pddl entry)",
 "note": "850 entries {instance_id, prompt}; 850/850 match their PDDL file. Generated with PlanBench's templated generator (text after its STATEMENT marker), per the Zenodo v2 description."
}
```

Other places that still say the source is a TODO (not changed): `scripts/verify_datasets.py` line 11 (comment), `data/README.md` (blocksworld_hard row), and `results/INDEX.md` (BlocksWorld hard-set intro line).
