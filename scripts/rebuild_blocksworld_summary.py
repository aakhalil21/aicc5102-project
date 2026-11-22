"""Rebuild the BlocksWorld summary tables from the saved final per-run CSVs (offline, no API).

The old summaries (comparison_summary.csv, report_tables.md, plots/) were made before the
CoT and RAP runs finished and showed ToS only; they are in archive/stale_derived/.

Reads only results/blocksworld/<final run>_results.csv / tos_*_all502.csv
(skips mock/, *pilot*, *dry*), plus the RAP run 2 replay made by
scripts/replay_blocksworld_rap.py (results/_derived/blocksworld/rap_run2_replay.csv and
rap_run2_completed_ids.txt).

Writes to results/_derived/blocksworld/:
  summary_by_run.csv        one row per run, valid count with its real denominator
  summary_repeated.csv      mean and SAMPLE SD (ddof=1) over repeated runs
  by_plan_length.csv        valid count per shortest-plan length, per run
  rap_run2_same_ids.csv     RAP run 2 (partial) next to every other run on the same IDs
  report_tables.md          the same tables in markdown

2026-11-21: "--suffix _YYYY-MM-DD" reads rap_run2_replay<suffix>.csv and rap_run2_completed_ids<suffix>.txt
and writes every output with the same suffix, so the 325-problem tables stay as they are.
"""
import statistics
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BW = ROOT / "results" / "blocksworld"
OUT = ROOT / "results" / "_derived" / "blocksworld"

# (group, run label, file, label for exact/adapted)
RUNS = [
    ("ToS published functions", "run 1", "tos_run1_all502.csv", "exact reproduction"),
    ("ToS published functions", "run 2", "tos_run2_all502.csv", "exact reproduction"),
    ("ToS published functions", "run 3", "tos_run3_all502.csv", "exact reproduction"),
    ("ToS published functions", "run 4", "tos_run4_all502.csv", "exact reproduction"),
    ("ToS published functions", "run 5", "tos_run5_all502.csv", "exact reproduction"),
    ("ToS fresh (GPT-6 Luna)", "attempt 1", "tos_fresh01_all502.csv", "adapted"),
    ("ToS fresh (GPT-6 Luna)", "attempt 2", "tos_fresh02_all502.csv", "adapted"),
    ("ToS fresh (GPT-6 Luna)", "attempt 3", "tos_fresh03_all502.csv", "adapted"),
    ("CoT zero-shot", "repeat 1", "cot0_s0_results.csv", "adapted"),
    ("CoT zero-shot", "repeat 2", "cot0_s1_results.csv", "adapted"),
    ("CoT zero-shot", "repeat 3", "cot0_s2_results.csv", "adapted"),
    ("CoT 4-shot", "repeat 1", "cot4_s0_results.csv", "adapted"),
    ("CoT 4-shot", "repeat 2", "cot4_s1_results.csv", "adapted"),
    ("CoT 4-shot", "repeat 3", "cot4_s2_results.csv", "adapted"),
    ("RAP", "run 1 (complete)", "rap_s0_results.csv", "adapted"),
]


def as_bool(series):
    return series.astype(str).str.strip().str.lower().eq("true")


SFX = ""


def load_runs():
    frames = {}
    for group, label, name, kind in RUNS:
        assert "pilot" not in name and "dry" not in name and "mock" not in name
        d = pd.read_csv(BW / name)
        d["valid_bool"] = as_bool(d["valid"])
        frames[(group, label)] = (d.set_index("problem_id"), name, kind)
    # RAP run 2: partial, from the offline cache replay (only fully cached problems).
    replay = OUT / f"rap_run2_replay{SFX}.csv"
    ids_file = OUT / f"rap_run2_completed_ids{SFX}.txt"
    if not replay.is_file() or not ids_file.is_file():
        raise SystemExit("Run scripts/replay_blocksworld_rap.py first (it makes the RAP run 2 files).")
    ids = [l.strip() for l in ids_file.read_text(encoding="utf-8").splitlines() if l.strip()]
    d = pd.read_csv(replay).set_index("problem_id").loc[ids]
    d["valid_bool"] = as_bool(d["valid"])
    frames[("RAP", "run 2 (partial)")] = (d, f"rap_s1/ via rap_run2_replay{SFX}.csv", "adapted")
    return frames, ids


def main():
    global SFX
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--suffix", default="")
    SFX = ap.parse_args().suffix
    OUT.mkdir(parents=True, exist_ok=True)
    frames, run2_ids = load_runs()
    # Shortest plan length per problem = BFS plan length of the oracle reference (all 502 valid).
    oracle = pd.read_csv(BW / "tos_oracle_reference_all502.csv").set_index("problem_id")
    assert as_bool(oracle["valid"]).all() and len(oracle) == 502
    shortest = oracle["plan_length"].astype(int)

    rows = []
    for (group, label), (d, name, kind) in frames.items():
        rows.append({"method": group, "run": label, "label": kind, "source": name,
                     "valid": int(d["valid_bool"].sum()), "denominator": len(d),
                     "valid_rate": round(d["valid_bool"].mean(), 4)})
    by_run = pd.DataFrame(rows)
    by_run.to_csv(OUT / f"summary_by_run{SFX}.csv", index=False)

    rep = []
    for group in ["ToS published functions", "ToS fresh (GPT-6 Luna)", "CoT zero-shot", "CoT 4-shot"]:
        sub = by_run[by_run.method == group]
        rates = list(sub.valid_rate)
        rep.append({"method": group, "runs": len(sub), "valid_counts": " / ".join(map(str, sub.valid)),
                    "denominator": int(sub.denominator.iloc[0]),
                    "mean_valid": round(statistics.mean(sub.valid), 2),
                    "sample_sd_valid": round(statistics.stdev(sub.valid), 2),
                    "mean_rate": round(statistics.mean(rates), 4),
                    "sample_sd_rate": round(statistics.stdev(rates), 4),
                    "note": "SD is the sample SD (ddof=1)"})
    rep.append({"method": "RAP", "runs": 2, "valid_counts": " / ".join(map(str, by_run[by_run.method == "RAP"].valid)),
                "denominator": "502 / " + str(len(run2_ids)), "mean_valid": "", "sample_sd_valid": "",
                "mean_rate": "", "sample_sd_rate": "",
                "note": "Not averaged: run 1 is complete (502), run 2 is partial (different denominator)"})
    repeated = pd.DataFrame(rep)
    repeated.to_csv(OUT / f"summary_repeated{SFX}.csv", index=False)

    lengths = sorted(shortest.unique())
    bl = []
    for (group, label), (d, _, _) in frames.items():
        row = {"method": group, "run": label}
        for L in lengths:
            ids = [i for i in d.index if shortest[i] == L]
            row[f"len_{L}"] = f"{int(d.loc[ids, 'valid_bool'].sum())}/{len(ids)}"
        bl.append(row)
    by_len = pd.DataFrame(bl)
    by_len.to_csv(OUT / f"by_plan_length{SFX}.csv", index=False)

    same = []
    for (group, label), (d, _, kind) in frames.items():
        sub = d.loc[run2_ids]
        same.append({"method": group, "run": label, "label": kind,
                     "valid_on_rap_run2_ids": int(sub["valid_bool"].sum()), "denominator": len(sub)})
    same = pd.DataFrame(same)
    same.to_csv(OUT / f"rap_run2_same_ids{SFX}.csv", index=False)

    def md(df):
        cols = list(df.columns)
        out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        out += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
        return "\n".join(out)

    text = f"""# BlocksWorld summary (rebuilt {pd.Timestamp.now():%Y-%m-%d})

Made by `scripts/rebuild_blocksworld_summary.py` from the saved final per-run CSVs only
(no mock, pilot or dry-run files, no new API calls). Shortest plan length comes from the
BFS oracle reference (`tos_oracle_reference_all502.csv`).

Labels: **exact reproduction** = the paper's published ToS functions; **adapted** = our own
runs with GPT-6 Luna (fresh ToS, CoT, RAP).

## Valid plans per run

{md(by_run)}

## Repeated runs (mean and sample SD, ddof=1)

{md(repeated)}

## Valid plans by shortest-plan length

{md(by_len)}

## Same problem IDs as RAP run 2 ({len(run2_ids)} problems)

RAP run 2 is partial (stopped by keyboard interrupt); reduced RAP scope was approved by the
instructor because ToS is the main method. Its completed IDs were found by replaying the saved
cache offline (`scripts/replay_blocksworld_rap.py`; the same replay reproduces all 502 rows of
RAP run 1 exactly). Only problems with every model reply saved are counted.

{md(same)}
"""
    (OUT / f"report_tables{SFX}.md").write_text(text, encoding="utf-8")
    print(by_run.to_string(index=False))
    print(repeated.to_string(index=False))
    print(same.to_string(index=False))
    print("Saved to", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
