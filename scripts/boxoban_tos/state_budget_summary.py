"""Saved-only 100k versus 500k Boxoban tables and figures."""
from __future__ import annotations

from collections import Counter
import csv
import json
from pathlib import Path
from statistics import mean, median, stdev

from .data import SELECTION
from .evaluate import ORDER, prior_records
from .generation import OUT as BASE, read
from .state_budget import OUT, RUNS, prepare, validate_saved_solutions

GROUPS = ("unfiltered", "medium", "hard")
STATUSES = ("VALID_SOLUTION", "STATE_LIMIT", "TIME_LIMIT", "MEMORY_LIMIT",
            "SEARCH_EXHAUSTED", "INVALID_SOLUTION", "COMPONENT_ERROR")
LIMITS = {"STATE_LIMIT", "TIME_LIMIT", "MEMORY_LIMIT"}


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def metrics(records, implementation, group):
    counts = Counter(x["status"] for x in records)
    wall = [x["worker_wall_seconds"] for x in records]
    solved_wall = [x["worker_wall_seconds"] for x in records if x["status"] == "VALID_SOLUTION"]
    search = [x["search_seconds"] for x in records if x.get("search_seconds") is not None]
    expanded = [x["expanded"] for x in records if x.get("expanded") is not None]
    generated = [x["generated"] for x in records if x.get("generated") is not None]
    discovered = [x["discovered"] for x in records if x.get("discovered") is not None]
    rss = [x["peak_worker_rss_bytes"] / 2**20 for x in records if x.get("peak_worker_rss_bytes") is not None]
    return {"implementation": implementation, "group": group, "planned": 20 if group != "all" else 60,
            "evaluated": len(records), **{s: counts[s] for s in STATUSES},
            "valid_percent_planned": 100 * counts["VALID_SOLUTION"] / (20 if group != "all" else 60) if len(records) == (20 if group != "all" else 60) else None,
            "resource_limited": sum(counts[s] for s in LIMITS),
            "summed_worker_wall_seconds_all": sum(wall),
            "median_worker_wall_seconds_all": median(wall) if wall else None,
            "solved_wall_records": len(solved_wall),
            "summed_solved_worker_wall_seconds": sum(solved_wall),
            "median_solved_worker_wall_seconds": median(solved_wall) if solved_wall else None,
            "search_duration_records": len(search), "summed_search_seconds_recorded": sum(search),
            "expanded_records": len(expanded), "summed_expanded_recorded": sum(expanded),
            "generated_records": len(generated), "summed_generated_recorded": sum(generated),
            "discovered_records": len(discovered), "summed_discovered_recorded": sum(discovered),
            "peak_memory_records": len(rss), "max_sampled_peak_rss_mib": max(rss) if rss else None,
            "mean_sampled_peak_rss_mib": mean(rss) if rss else None}


def summarize():
    config = prepare()
    selected = read(SELECTION)["evaluation"]
    ids_by_group = {g: [x["id"] for x in selected if x["group"] == g] for g in GROUPS}
    old = {i: prior_records(BASE / "runs" / f"{i}.jsonl") for i in ORDER}
    new = {i: prior_records(RUNS / f"{i}.jsonl") for i in ORDER}
    for i in ORDER:
        if len(new[i]) != 60 or set(new[i]) != {x["id"] for x in selected}:
            raise RuntimeError(f"500k {i} results incomplete; preserve and resume evaluation")
    validated = validate_saved_solutions()
    rows = []
    paired = []
    paired_puzzles = []
    changes = []
    for implementation in ORDER:
        for group in (*GROUPS, "all"):
            ids = ids_by_group[group] if group != "all" else [x["id"] for x in selected]
            subset = [new[implementation][i] for i in ids]
            rows.append(metrics(subset, implementation, group))
            status_pairs = Counter((old[implementation][i]["status"], new[implementation][i]["status"]) for i in ids)
            for (before, after), count in sorted(status_pairs.items()):
                changes.append({"implementation": implementation, "group": group,
                                "baseline_status": before, "new_status": after, "count": count})
            both = newly = lost = neither = 0
            for puzzle_id in ids:
                a, b = old[implementation][puzzle_id], new[implementation][puzzle_id]
                old_valid = a["status"] == "VALID_SOLUTION"
                new_valid = b["status"] == "VALID_SOLUTION"
                both += old_valid and new_valid
                newly += not old_valid and new_valid
                lost += old_valid and not new_valid
                neither += not old_valid and not new_valid
                if group != "all":
                    paired_puzzles.append({"implementation": implementation, "group": group,
                                           "id": puzzle_id, "baseline_status": a["status"],
                                           "new_status": b["status"],
                                           "baseline_expanded": a.get("expanded"), "new_expanded": b.get("expanded"),
                                           "baseline_generated": a.get("generated"), "new_generated": b.get("generated"),
                                           "baseline_discovered": a.get("discovered"), "new_discovered": b.get("discovered"),
                                           "both_solved_same_actions": a.get("actions") == b.get("actions") if old_valid and new_valid else None,
                                           "both_solved_same_state_counts": (a.get("expanded"), a.get("generated"), a.get("discovered")) == (b.get("expanded"), b.get("generated"), b.get("discovered")) if old_valid and new_valid else None})
            paired.append({"implementation": implementation, "group": group, "planned": len(ids),
                           "solved_at_both": both, "newly_solved_at_500k": newly,
                           "solved_at_100k_lost_at_500k": lost,
                           "unresolved_or_invalid_at_both": neither,
                           "same_status": sum(a == b for (a, b), count in status_pairs.items() for _ in range(count))})
    write_csv(OUT / "outcomes_by_group.csv", rows)
    write_csv(OUT / "paired_budget_summary.csv", paired)
    write_csv(OUT / "paired_puzzles.csv", paired_puzzles)
    write_csv(OUT / "stopping_reason_changes.csv", changes)
    reference_generated = []
    for implementation in ORDER[1:]:
        for group in (*GROUPS, "all"):
            ids = ids_by_group[group] if group != "all" else [x["id"] for x in selected]
            pairs = [(new["reference"][i], new[implementation][i]) for i in ids]
            both_solved = [(a, b) for a, b in pairs if a["status"] == b["status"] == "VALID_SOLUTION"]
            reference_generated.append({
                "implementation": implementation, "group": group, "planned": len(ids),
                "same_status": sum(a["status"] == b["status"] for a, b in pairs),
                "both_valid": len(both_solved),
                "reference_only_valid": sum(a["status"] == "VALID_SOLUTION" and b["status"] != "VALID_SOLUTION" for a, b in pairs),
                "generated_only_valid": sum(a["status"] != "VALID_SOLUTION" and b["status"] == "VALID_SOLUTION" for a, b in pairs),
                "neither_valid": sum(a["status"] != "VALID_SOLUTION" and b["status"] != "VALID_SOLUTION" for a, b in pairs),
                "same_state_counts": sum((a.get("expanded"), a.get("generated"), a.get("discovered")) ==
                                         (b.get("expanded"), b.get("generated"), b.get("discovered")) for a, b in pairs),
                "same_actions_when_both_solved": sum(a["actions"] == b["actions"] for a, b in both_solved),
            })
    write_csv(OUT / "reference_generated_500k.csv", reference_generated)
    aggregate = []
    for group in (*GROUPS, "all"):
        seeds = [x for x in rows if x["group"] == group and x["implementation"].startswith("seed_") and x["evaluated"] == x["planned"]]
        values = [x["valid_percent_planned"] for x in seeds]
        aggregate.append({"group": group, "executable_complete_seeds": len(seeds),
                          "valid_percent_mean": mean(values) if values else None,
                          "valid_percent_sample_sd": stdev(values) if len(values) >= 2 else None})
    write_csv(OUT / "seed_aggregates.csv", aggregate)
    total = {"planned_per_implementation": 60,
             "implementations": list(ORDER),
             "recorded_searches": sum(len(new[i]) for i in ORDER),
             "independently_replayed_valid_solutions": validated,
             "summed_worker_wall_seconds": sum(r["worker_wall_seconds"] for data in new.values() for r in data.values()),
             "baseline_results_reused_only_for_comparison": True,
             "new_generation_api_calls": 0}
    (OUT / "aggregate.json").write_text(json.dumps(total, indent=2) + "\n", encoding="utf-8")
    figure(rows, old)
    print("Saved 500k tables and figures", total)


def figure(new_rows, old):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.6, 4.8))
    labels = ["unfiltered", "medium", "hard"]
    colors = {"reference": "#4c78a8", "seed_11": "#f58518", "seed_22": "#54a24b", "seed_33": "#e45756"}
    for j, implementation in enumerate(ORDER):
        old_values = [sum(old[implementation][i]["status"] == "VALID_SOLUTION" for i in
                          (x["id"] for x in read(SELECTION)["evaluation"] if x["group"] == group)) * 5 for group in labels]
        new_values = [next(x["valid_percent_planned"] for x in new_rows if x["implementation"] == implementation and x["group"] == group) for group in labels]
        x_old = [k + (j - 2) * .18 for k in range(3)]
        x_new = [x + .09 for x in x_old]
        ax.bar(x_old, old_values, width=.08, color=colors[implementation], alpha=.4)
        ax.bar(x_new, new_values, width=.08, color=colors[implementation], alpha=1,
               label=implementation)
    ax.set_xticks(range(3), labels)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Independently valid solutions / 20 planned (%)")
    ax.set_title("Boxoban: 100k (light) versus 500k (solid) discovered-state cap")
    ax.grid(axis="y", alpha=.2)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False,
               bbox_to_anchor=(.5, -.02))
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.savefig(OUT / "success_by_budget.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    summarize()
