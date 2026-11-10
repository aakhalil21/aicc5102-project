"""Streaming parser, full-source audit, and deterministic sample selection."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import random
import re
import sqlite3

from .acquire import COMMIT, LEVELS, ROOT, MANIFEST

AUDIT = ROOT / "data/boxoban/audit.json"
DB = ROOT / "data/boxoban/audit.sqlite"
SELECTION = ROOT / "results/boxoban/tos_seeded_v1/selection.json"
MARKER = re.compile(r"^;\s*(\d+)\s*$")
SYMBOLS = set("# @$.*+")


def files():
    return sorted(LEVELS.rglob("*.txt"), key=lambda p: p.relative_to(LEVELS).as_posix())


def location(path: Path):
    rel = path.relative_to(LEVELS).as_posix()
    parts = rel.split("/")
    return parts[0], (parts[1] if len(parts) == 3 else "all"), rel


def levels(path: Path):
    """Yield source identifier and unmodified ten-row content, one level at a time."""
    group, split, rel = location(path)
    number, rows = None, []
    with path.open("r", encoding="ascii", newline=None) as f:
        for line in f:
            line = line.rstrip("\r\n")
            marker = MARKER.fullmatch(line)
            if marker:
                if number is not None:
                    yield {"id": f"{group}/{split}/{rel.split('/')[-1]}:{number}",
                           "group": group, "split": split, "file": rel,
                           "level_identifier": number, "rows": rows}
                number, rows = int(marker.group(1)), []
            elif line == "" and number is not None:
                continue
            elif number is not None:
                rows.append(line)
            elif line.strip():
                raise ValueError(f"Unexpected text before first level in {rel}")
    if number is not None:
        yield {"id": f"{group}/{split}/{rel.split('/')[-1]}:{number}",
               "group": group, "split": split, "file": rel,
               "level_identifier": number, "rows": rows}


def board_hash(rows):
    return hashlib.sha256("\n".join(rows).encode("ascii")).hexdigest()


def audit():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest["commit"] != COMMIT:
        raise RuntimeError("Dataset commit mismatch")
    db = sqlite3.connect(DB)
    db.execute("DROP TABLE IF EXISTS boards")
    db.execute("CREATE TABLE boards (hash TEXT PRIMARY KEY, first_id TEXT) WITHOUT ROWID")
    totals, file_counts, symbol_counts, dimensions = Counter(), {}, Counter(), Counter()
    anomaly_counts, anomaly_examples = Counter(), defaultdict(list)
    duplicate_boards = 0
    for path in files():
        group, split, rel = location(path)
        seen_ids, count = set(), 0
        for level in levels(path):
            count += 1
            rows = level["rows"]
            stable = level["id"]
            if level["level_identifier"] in seen_ids:
                anomaly_counts["duplicate_identifier"] += 1
                if len(anomaly_examples["duplicate_identifier"]) < 20: anomaly_examples["duplicate_identifier"].append(stable)
            seen_ids.add(level["level_identifier"])
            dimensions[(len(rows), tuple(sorted(set(map(len, rows)))))] += 1
            symbols = Counter("".join(rows)); symbol_counts.update(symbols)
            errors = []
            if len(rows) != 10 or any(len(r) != 10 for r in rows): errors.append("dimensions")
            if set(symbols) - SYMBOLS: errors.append("unsupported_symbol")
            if symbols["@"] + symbols["+"] != 1: errors.append("player_count")
            if symbols["$"] + symbols["*"] != 4: errors.append("box_count")
            if symbols["."] + symbols["+"] + symbols["*"] != 4: errors.append("target_count")
            for error in errors:
                anomaly_counts[error] += 1
                if len(anomaly_examples[error]) < 20: anomaly_examples[error].append(stable)
            digest = board_hash(rows)
            cursor = db.execute("INSERT OR IGNORE INTO boards VALUES (?,?)", (digest,stable))
            if not cursor.rowcount:
                duplicate_boards += 1
                if len(anomaly_examples["duplicate_content"]) < 20: anomaly_examples["duplicate_content"].append(stable)
            totals[(group,split)] += 1
        file_counts[rel] = count
        db.commit()
    unique_boards = db.execute("SELECT COUNT(*) FROM boards").fetchone()[0]
    db.close()
    summary = {"commit": COMMIT, "total_levels": sum(totals.values()),
               "counts_by_group_split": {f"{g}/{s}": n for (g,s),n in sorted(totals.items())},
               "source_file_counts": file_counts,
               "file_total": len(file_counts),
               "symbols": dict(sorted(symbol_counts.items())),
               "dimensions": [{"rows": k[0], "row_lengths": list(k[1]), "count": v} for k,v in dimensions.items()],
               "anomaly_counts": dict(anomaly_counts), "anomaly_examples": dict(anomaly_examples),
               "duplicate_content_count": duplicate_boards, "unique_board_contents": unique_boards,
               "parser": "ASCII marker '; <integer>' then board rows; blank separators ignored; board rows and raw source files unchanged"}
    if AUDIT.exists() and json.loads(AUDIT.read_text(encoding="utf-8")) != summary:
        raise RuntimeError("Existing audit differs; inspect without overwriting")
    AUDIT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def sample(seed=2026):
    if SELECTION.exists():
        return json.loads(SELECTION.read_text(encoding="utf-8"))
    inventory = json.loads(AUDIT.read_text(encoding="utf-8"))
    groups = [("unfiltered", "train", 3, "development"),
              ("unfiltered", "test", 20, "evaluation"),
              ("medium", "valid", 20, "evaluation"),
              ("hard", "all", 20, "evaluation")]
    rng = random.Random(seed)
    selected, seen = {"development": [], "evaluation": []}, set()
    for group, split, count, kind in groups:
        candidates = []  # The earliest 1,024 ranks of a random permutation.
        sequence = 0
        for path in files():
            if location(path)[:2] != (group, split): continue
            for level in levels(path):
                priority = rng.random()
                item = (-priority, -sequence, level)
                sequence += 1
                if len(candidates) < 1024: heapq.heappush(candidates, item)
                elif item > candidates[0]: heapq.heapreplace(candidates, item)
        # Independent continuous random ranks are equivalent to a uniform
        # random permutation. Keep a bounded prefix for duplicate resampling.
        chosen = 0
        for _, _, level in sorted(candidates, reverse=True):
            digest = board_hash(level["rows"])
            if digest in seen: continue
            seen.add(digest)
            selected[kind].append({**level, "board_sha256": digest})
            chosen += 1
            if chosen == count: break
        if chosen != count: raise RuntimeError(f"Insufficient unique {group}/{split} levels in ranked prefix")
    result = {"dataset_commit": COMMIT, "selection_seed": seed,
              "method": "Independent random rank per source record (equivalent to a uniform random permutation), first unseen board content retained from the lowest 1024 ranks; development selected first; fixed initial order for future append-only expansion",
              "development": selected["development"], "evaluation": selected["evaluation"]}
    SELECTION.parent.mkdir(parents=True, exist_ok=True)
    SELECTION.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    s = audit()
    print("Levels",s["total_levels"],"counts",s["counts_by_group_split"],
          "anomalies",s["anomaly_counts"],"duplicate boards",s["duplicate_content_count"])
    x=sample();print("Frozen sample",len(x["development"]),"development,",len(x["evaluation"]),"evaluation")
