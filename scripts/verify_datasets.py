"""Check shared data against recorded hashes; no third-party dependencies."""
from pathlib import Path
import csv
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]

# ---- BlocksWorld hard set (added 2026-11-21) -------------------------------------------------
# data/blocksworld_hard/: 850 PDDL problems (4-20 blocks), domain_bw.pddl and prompts.json from
# Haleema's Archive.zip. Source: the BlocksWorld part of BLR-850 on Zenodo, cited as v2
# (DOI 10.5281/zenodo.23014070, CC BY 4.0); byte-identical to v1 (DOI 10.5281/zenodo.20094411). See SOURCES.json.
HARD_PROMPTS_SHA256 = "32f35503892b74bafe8f0b2c355cbd422a17e9a873667518319eb3499a5e113c"
HARD_PILOT = ["instance-1", "instance-126", "instance-206", "instance-302", "instance-439",
              "instance-509", "instance-628", "instance-749", "instance-803"]
HARD_COLOURS = ["red", "blue", "orange", "yellow", "white", "magenta", "black", "cyan", "green", "violet",
                "silver", "gold", "maroon", "navy", "olive", "pink", "plum", "coral", "teal", "tan"]


def _hard_parse(path):
    """Same regexes as the parser in notebooks/04_haleema_blocksworld_hard100.ipynb (Step 1)."""
    import re
    text = path.read_text(encoding="utf-8").lower()
    objects = re.search(r"\(:objects\s+(.*?)\)", text, re.S).group(1).split()
    init_block = re.search(r"\(:init(.*?)\)\s*\(:goal", text, re.S).group(1)
    goal_block = re.search(r"\(:goal\s*\(and(.*)\)\s*\)\s*\)", text, re.S).group(1)

    def atoms(block):
        found = re.findall(r"\(([a-z\-]+)((?:\s+[a-z0-9_\-]+)*)\s*\)", block)
        return frozenset((pred, *args.split()) for pred, args in found)
    return {"id": path.stem, "objects": tuple(objects), "init": atoms(init_block), "goal": atoms(goal_block)}


def _hard_consistent(p):
    objs, init = set(p["objects"]), p["init"]
    if not p["goal"] or ("handempty",) not in init:
        return False
    if any(a not in objs for atom in init | p["goal"] for a in atom[1:]):
        return False
    for o in objs:
        support = [a for a in init if a[:2] in {("ontable", o), ("on", o)}]
        has_top = any(a[0] == "on" and a[2] == o for a in init)
        if len(support) != 1 or has_top == (("clear", o) in init):
            return False
    return True


def _hard_nl_facts(sentence):
    import re
    letter = {c: l for l, c in zip("abcdefghijklmnopqrst", HARD_COLOURS)}
    out = set()
    for cl in re.split(r",\s*|\s+and\s+", sentence.strip().rstrip(".")):
        cl = cl.strip()
        if not cl:
            continue
        if cl == "the hand is empty":
            out.add(("handempty",)); continue
        m = re.fullmatch(r"the (\w+) block is clear", cl)
        if m:
            out.add(("clear", letter[m[1]])); continue
        m = re.fullmatch(r"the (\w+) block is on the table", cl)
        if m:
            out.add(("ontable", letter[m[1]])); continue
        m = re.fullmatch(r"the (\w+) block is on top of the (\w+) block", cl)
        if m:
            out.add(("on", letter[m[1]], letter[m[2]])); continue
        raise ValueError(f"cannot read clause: {cl!r}")
    return frozenset(out)


def check_blocksworld_hard():
    """Checks for data/blocksworld_hard/. Raises AssertionError on any problem."""
    import random
    import statistics
    from collections import Counter
    base = ROOT / "data" / "blocksworld_hard"
    assert base.is_dir(), "data/blocksworld_hard/ is missing"
    junk = [p for p in base.rglob("*") if p.name == "__MACOSX" or p.name.startswith("._") or p.name == ".DS_Store"]
    assert not junk, f"macOS metadata files in data/blocksworld_hard/: {junk[:3]}"
    # 1) every file matches manifest_sha256.json, and there are no extra files
    man = json.loads((base / "manifest_sha256.json").read_text(encoding="utf-8"))["files"]
    on_disk = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()} - {"manifest_sha256.json"}
    assert on_disk == set(man), f"files differ from the manifest: {sorted(on_disk ^ set(man))[:5]}"
    bad = [rel for rel, h in man.items() if hashlib.sha256((base / rel).read_bytes()).hexdigest() != h]
    assert not bad, f"SHA-256 mismatch: {bad[:5]}"
    assert hashlib.sha256((base / "prompts.json").read_bytes()).hexdigest() == HARD_PROMPTS_SHA256
    # 2) 850 problems, 50 per size 4..20, IDs 1-50 = 4 blocks, 51-100 = 5, ..., 801-850 = 20
    files = sorted((base / "ground_truth").glob("instance-*.pddl"), key=lambda p: int(p.stem.split("-")[-1]))
    assert len(files) == 850 and [int(p.stem.split("-")[-1]) for p in files] == list(range(1, 851))
    probs = [_hard_parse(p) for p in files]
    sizes = Counter(len(p["objects"]) for p in probs)
    assert sizes == Counter({k: 50 for k in range(4, 21)}), sizes
    for i, p in enumerate(probs, 1):
        assert len(p["objects"]) == 4 + (i - 1) // 50, f"{p['id']} has {len(p['objects'])} blocks"
    # 3) consistent states, no duplicates, goals with only "on" facts
    assert all(_hard_consistent(p) for p in probs), "a problem is not consistent"
    assert len({(p["objects"], p["init"], p["goal"]) for p in probs}) == 850, "duplicate problems"
    assert all(a[0] == "on" for p in probs for a in p["goal"]), "a goal has a non-'on' fact"
    goal_sizes = [len(p["goal"]) for p in probs]
    assert (min(goal_sizes), statistics.median(goal_sizes), max(goal_sizes)) == (1, 9, 18)
    # 4) prompts.json says the same as the PDDL
    by_id = {p["id"]: p for p in probs}
    prompts = json.loads((base / "prompts.json").read_text(encoding="utf-8"))["instances"]
    assert len(prompts) == 850
    for x in prompts:
        init_s, goal_s = x["prompt"].split("As initial conditions I have that,")[1].split("My goal is to have that")
        p = by_id[f"instance-{x['instance_id']}"]
        assert _hard_nl_facts(init_s) == p["init"] and _hard_nl_facts(goal_s) == p["goal"], x["instance_id"]
    # 5) seed 2026 gives the notebook's 100-problem sample and pilot IDs (same code as notebook Step 5)
    by_size = {}
    for p in probs:
        by_size.setdefault(len(p["objects"]), []).append(p["id"])
    rnd = random.Random(2026)
    sz = sorted(by_size)
    extra = set(rnd.sample(sz, 100 - 5 * len(sz)))
    subset = []
    for k in sz:
        subset += sorted(rnd.sample(by_size[k], 5 + (k in extra)), key=lambda s: int(s.split("-")[-1]))
    subset.sort(key=lambda s: int(s.split("-")[-1]))
    blocks = {i: len(by_id[i]["objects"]) for i in subset}
    prnd = random.Random(2027)
    pilot = [prnd.choice([i for i in subset if blocks[i] == k]) for k in range(4, 21, 2)]
    assert len(subset) == len(set(subset)) == 100 and pilot == HARD_PILOT, pilot
    return ("BlocksWorld hard set: 850 problems (50 per size 4-20), consistent, no duplicates, goals only 'on' "
            "(1-18, median 9), 850/850 prompts match, seed 2026 pilot IDs reproduced, manifest OK.")


def main():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from hash_compare import compare_file, describe

    manifest = json.loads((ROOT / "data/SOURCES.json").read_text())
    errors = []
    for entry in manifest:
        path = ROOT / entry["path"]
        # The raw-byte check decides pass/fail (unchanged).
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            errors.append(entry["path"])
            # Extra, separately labelled info: is it only a line-ending difference?
            print(f"FAIL {entry['path']}: {describe(compare_file(path, entry['sha256']))}")
    if errors:
        raise SystemExit("Missing or changed source files: " + ", ".join(errors))
    with (ROOT / "data/game24/24.csv").open(newline="", encoding="utf-8-sig") as f:
        assert len(list(csv.DictReader(f))) == 1362
    puzzles = json.loads((ROOT / "data/crosswords/mini0505_0_100_5.json").read_text())
    assert len(puzzles) == 20
    with (ROOT / "data/crosswords/crossworld.csv").open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
    assert len(rows) == 20
    for row, puzzle in zip(rows, puzzles):
        horizontal, vertical = json.loads(row[0]), json.loads(row[1])
        assert len(horizontal) == len(vertical) == 5
        board = puzzle[1]
        words = ["".join(board[i*5:i*5+5]).lower() for i in range(5)]
        words += ["".join(board[i::5]).lower() for i in range(5)]
        for candidates, gold in zip(horizontal + vertical, words):
            assert len(candidates) == 10 and gold in candidates
    assert len(list((ROOT / "data/blocksworld/blocks_instances").glob("*.pddl"))) == 502
    pool = json.loads((ROOT / "data/prontoqa/example_pool.json").read_text())["example_pool"]
    assert len(pool) == 4000
    hard = check_blocksworld_hard()
    print(f"PASS: {len(manifest)} source files match their checksums.")
    print("Game24: 1362; crosswords: 20 with gold coverage; BlocksWorld: 502; PrOntoQA: 4000.")
    print(hard)
    print("This checks data integrity, not solver correctness.")

if __name__ == "__main__":
    main()
