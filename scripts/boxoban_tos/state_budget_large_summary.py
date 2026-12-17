"""Saved-only Boxoban budget sweep (100k, 500k, 1M, 3M): tables, figure and README. No searching, no API."""
from __future__ import annotations

from collections import Counter
import csv
import json

from .data import SELECTION
from .evaluate import ORDER, prior_records
from .generation import OUT as BASE, MANIFEST as BASE_MANIFEST, read
from . import state_budget as followup_500k
from .state_budget_large import BUDGETS, OUT, ENVIRONMENT, label, manifest_path, prepare, runs_dir, validate_saved_solutions

GROUPS = ("unfiltered", "medium", "hard")
SWEEP = ("100k", "500k", "1000k", "3000k")
LARGE = tuple(label(b) for b in BUDGETS)
NAMES = {"100k": "100k", "500k": "500k", "1000k": "1M", "3000k": "3M"}
OTHER = ("INVALID_SOLUTION", "SEARCH_EXHAUSTED")


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_saved():
    """All saved records by budget and implementation; the large budgets must be complete."""
    selected = read(SELECTION)["evaluation"]
    ids = {x["id"] for x in selected}
    data = {"100k": {i: prior_records(BASE / "runs" / f"{i}.jsonl") for i in ORDER},
            "500k": {i: prior_records(followup_500k.RUNS / f"{i}.jsonl") for i in ORDER}}
    for budget in BUDGETS:
        data[label(budget)] = {i: prior_records(runs_dir(budget) / f"{i}.jsonl") for i in ORDER}
    for name, by_impl in data.items():
        for implementation, records in by_impl.items():
            if set(records) != ids:
                raise RuntimeError(f"{name} {implementation} results incomplete ({len(records)}/60); resume evaluation")
    limits = {"100k": read(BASE_MANIFEST)["limits"], "500k": read(followup_500k.MANIFEST)["new_limits"]}
    for budget in BUDGETS:
        limits[label(budget)] = read(manifest_path(budget))["limits"]
    return selected, data, limits


def solved(record):
    return record["status"] == "VALID_SOLUTION"


def build_tables(selected, data, limits):
    """Pure: returns (budget_sweep, paired_puzzles_large, reference_vs_generated_large) rows."""
    sweep = []
    for implementation in ORDER:
        for budget in SWEEP:
            records = list(data[budget][implementation].values())
            counts = Counter(r["status"] for r in records)
            rss = [r["peak_worker_rss_bytes"] for r in records if r.get("peak_worker_rss_bytes")]
            sweep.append({
                "implementation": implementation, "budget": budget,
                "discovered_state_cap": limits[budget]["discovered_states"],
                "wall_seconds_cap": limits[budget]["wall_seconds"],
                "memory_cap_bytes": limits[budget]["worker_process_memory_bytes"],
                "planned": 60, "solved": counts["VALID_SOLUTION"],
                **{f"solved_{g}": sum(solved(r) for r in records if r["group"] == g) for g in GROUPS},
                "state_limited": counts["STATE_LIMIT"], "time_limited": counts["TIME_LIMIT"],
                "memory_limited": counts["MEMORY_LIMIT"], "component_errors": counts["COMPONENT_ERROR"],
                "other_unsolved": sum(counts[s] for s in OTHER),
                "summed_search_seconds": round(sum(r.get("search_seconds") or 0 for r in records), 3),
                "summed_worker_wall_seconds": round(sum(r["worker_wall_seconds"] for r in records), 3),
                "max_worker_wall_seconds": round(max(r["worker_wall_seconds"] for r in records), 3),
                "max_sampled_peak_rss_mib": round(max(rss) / 2**20, 1) if rss else None,
            })
    paired = []
    for implementation in ORDER:
        for item in selected:
            row = {"implementation": implementation, "group": item["group"], "id": item["id"]}
            for budget in SWEEP:
                r = data[budget][implementation][item["id"]]
                row[f"status_{NAMES[budget]}"] = r["status"]
            for budget in ("500k", *LARGE):
                r = data[budget][implementation][item["id"]]
                row[f"discovered_{NAMES[budget]}"] = r.get("discovered")
                row[f"solution_length_{NAMES[budget]}"] = len(r["actions"]) if solved(r) else None
            first = next((b for b in SWEEP if solved(data[b][implementation][item["id"]])), None)
            plans = {tuple(data[b][implementation][item["id"]]["actions"]) for b in SWEEP
                     if solved(data[b][implementation][item["id"]])}
            winner = data[first][implementation][item["id"]] if first else None
            row.update(first_solved_budget=NAMES[first] if first else None,
                       discovered_states_needed=winner["discovered"] if winner else None,
                       expanded_states_needed=winner["expanded"] if winner else None,
                       solution_length=len(winner["actions"]) if winner else None,
                       same_plan_at_every_solved_budget=len(plans) == 1 if plans else None)
            paired.append(row)
    compare = []
    for implementation in ORDER[1:]:
        for budget in LARGE:
            fields = {"status": lambda r: r["status"], "discovered": lambda r: r.get("discovered"),
                      "expanded": lambda r: r.get("expanded"),
                      "solution_length": lambda r: len(r["actions"]) if solved(r) else None,
                      "plan": lambda r: r.get("actions")}
            row = {"implementation": implementation, "budget": NAMES[budget], "boards": len(selected)}
            differing = set()
            for name, get in fields.items():
                bad = [x["id"] for x in selected
                       if get(data[budget]["reference"][x["id"]]) != get(data[budget][implementation][x["id"]])]
                row[f"same_{name}"] = not bad
                differing.update(bad)
            row["identical_on_all_fields"] = not differing
            row["differing_ids"] = ";".join(x["id"] for x in selected if x["id"] in differing)
            compare.append(row)
    return sweep, paired, compare


def figure(sweep, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    # Default categorical slots 1-4 (blue, orange, aqua, yellow) plus distinct markers/line styles,
    # because the implementations can overlap exactly.
    style = {"reference": ("#257de0", "o", "-", 3.2), "seed_11": ("#f47230", "s", "--", 2.4),
             "seed_22": ("#00b894", "^", ":", 2.0), "seed_33": ("#f2a600", "D", "-.", 1.6)}
    x = [sweep[[r["budget"] for r in sweep].index(b)]["discovered_state_cap"] for b in SWEEP]
    panels = (("All boards", "solved", 60), *((g.capitalize(), f"solved_{g}", 20) for g in GROUPS))
    fig, axes = plt.subplots(1, 4, figsize=(13, 3.9), sharex=True)
    for ax, (title, key, total) in zip(axes, panels):
        for implementation in ORDER:
            color, marker, line, width = style[implementation]
            y = [next(r[key] for r in sweep if r["implementation"] == implementation and r["budget"] == b) for b in SWEEP]
            ax.plot(x, y, color=color, marker=marker, linestyle=line, linewidth=width,
                    markersize=9 - 1.2 * ORDER.index(implementation), label=implementation)
        ref = [next(r[key] for r in sweep if r["implementation"] == "reference" and r["budget"] == b) for b in SWEEP]
        for xi, yi in zip(x, ref):
            ax.annotate(str(yi), (xi, yi), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color="#333333")
        ax.set_xscale("log")
        ax.set_xticks(x, [NAMES[b] for b in SWEEP])
        ax.minorticks_off()
        ax.set_ylim(0, total * 1.12)
        ax.set_title(f"{title} (/{total})", fontsize=10)
        ax.set_xlabel("Discovered-state cap (log scale)", fontsize=8, color="#555555")
        ax.grid(axis="y", alpha=.25)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].set_ylabel("Independently valid solutions")
    identical = all(len({r[k] for r in sweep if r["budget"] == b}) == 1
                    for b in SWEEP for k in ("solved", *(f"solved_{g}" for g in GROUPS)))
    fig.suptitle("Boxoban ToS: solved boards by discovered-state cap" +
                 (" (all four implementations identical; lines overlap)" if identical else ""), fontsize=11)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(.5, -.01))
    fig.tight_layout(rect=(0, .07, 1, 1))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def readme(sweep, compare, validated, hardest, limits, env):
    big = limits["1000k"]
    lines = [
        "# Boxoban ToS large state-budget follow-up (1M and 3M states)",
        "",
        "This directory is separate from the [100k baseline](../tos_seeded_v1/README.md) and the "
        "[500k follow-up](../tos_state_budget_500k_v1/README.md); both are read only. It reuses the same frozen 60 boards "
        "(same order and board hashes) and the same four saved component sets (reference, seed_11, seed_22, seed_33). "
        "It makes **no Azure calls**: every search is local BFS, one at a time.",
        "",
        "## What changed",
        "",
        "- Discovered-state cap: 1,000,000 (`budget_1000k/`) and 3,000,000 (`budget_3000k/`), each with its own `manifest.json` and `runs/<implementation>.jsonl`.",
        f"- Wall time per search: **{big['wall_seconds']} s** (was 30 s at 100k and 500k).",
        f"- Worker process memory cap (Windows Job Object): **{big['worker_process_memory_bytes'] / 2**30:.0f} GiB** "
        f"(was 1 GiB). Rule: 8 GiB, or 50% of physical RAM if that is smaller; this machine has {env['physical_ram_gib']} GiB.",
        "- Search, components, action order, validation and boards are unchanged. No retries.",
        "",
        f"Machine: {env['cpu_model']}, {env['physical_cores']} cores / {env['logical_cpus']} threads, "
        f"{env['physical_ram_gib']} GiB RAM, {env['os']}, Python {env['python']} "
        "([`environment.json`](environment.json)). Times in this README are from this machine.",
        "",
        "## Commands",
        "",
        "```powershell",
        "python -m scripts.boxoban_tos.state_budget_large prepare      # offline hash/config verification",
        "python -m scripts.boxoban_tos.state_budget_large evaluate     # local 2 x 240 searches, 1M then 3M; saved outcomes reused",
        "python -m scripts.boxoban_tos.state_budget_large validate     # independent replay of saved solutions",
        "python -m scripts.boxoban_tos.state_budget_large_summary      # saved-only tables, figure and this README",
        "```",
        "",
        "Or use cells J–L in [the notebook](../../../notebooks/04_boxoban_tos_extension.ipynb).",
        "",
        "## Results (solved / 60, independently replayed)",
        "",
        "| Implementation | 100k | 500k | 1M | 3M |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for implementation in ORDER:
        cells = [str(next(r["solved"] for r in sweep if r["implementation"] == implementation and r["budget"] == b)) for b in SWEEP]
        lines.append(f"| {implementation} | " + " | ".join(cells) + " |")
    ref = {b: next(r for r in sweep if r["implementation"] == "reference" and r["budget"] == b) for b in SWEEP}
    lines += [
        "",
        "| Reference, by budget | Unfiltered /20 | Medium /20 | Hard /20 | State-limited | Time-limited | Memory-limited | Errors | Summed search s | Max worker wall s |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for b in SWEEP:
        r = ref[b]
        lines.append(f"| {NAMES[b]} | {r['solved_unfiltered']} | {r['solved_medium']} | {r['solved_hard']} | {r['state_limited']} | "
                     f"{r['time_limited']} | {r['memory_limited']} | {r['component_errors']} | {r['summed_search_seconds']:.1f} | {r['max_worker_wall_seconds']:.1f} |")
    same = all(r["identical_on_all_fields"] for r in compare)
    lines += [
        "",
        f"Generated seeds vs reference at 1M and 3M (status, discovered/expanded counts, solution length, plan): "
        + ("**identical on all 60 boards for all three seeds**." if same else
           "differences found; see `reference_vs_generated_large.csv`."),
        f"Independently replayed valid solutions: 1M **{validated['1000k']}**, 3M **{validated['3000k']}** (over 4 x 60 searches each).",
        f"Hardest solved board: `{hardest['id']}` ({hardest['group']}), {hardest['discovered']:,} discovered states "
        f"(first solved at {hardest['budget']}).",
        "",
        "Files: `budget_sweep.csv`, `paired_puzzles_large.csv`, `reference_vs_generated_large.csv`, `aggregate.json`, "
        "`environment.json`, `success_by_budget_large.png`. A state limit means unresolved at that budget, not unsolvable.",
        "",
    ]
    return "\n".join(lines)


def summarize():
    prepare()
    selected, data, limits = load_saved()
    validated = {label(b): validate_saved_solutions(b) for b in BUDGETS}
    sweep, paired, compare = build_tables(selected, data, limits)
    write_csv(OUT / "budget_sweep.csv", sweep)
    write_csv(OUT / "paired_puzzles_large.csv", paired)
    write_csv(OUT / "reference_vs_generated_large.csv", compare)
    figure(sweep, OUT / "success_by_budget_large.png")
    solved_rows = [r for r in paired if r["discovered_states_needed"] is not None]
    hard = max(solved_rows, key=lambda r: r["discovered_states_needed"])
    hardest = {"id": hard["id"], "group": hard["group"], "discovered": hard["discovered_states_needed"],
               "expanded": hard["expanded_states_needed"], "budget": hard["first_solved_budget"],
               "implementations": [r["implementation"] for r in solved_rows
                                   if r["id"] == hard["id"] and r["discovered_states_needed"] == hard["discovered_states_needed"]]}
    large_records = [r for b in LARGE for d in data[b].values() for r in d.values()]
    slowest = max(large_records, key=lambda r: r.get("search_seconds") or 0)
    unsolved_3m = sorted({r["id"] for r in paired if r["status_3M"] != "VALID_SOLUTION"})
    aggregate = {
        "budgets": [NAMES[b] for b in SWEEP],
        "solved_by_budget": {i: {NAMES[b]: next(r["solved"] for r in sweep if r["implementation"] == i and r["budget"] == b)
                                 for b in SWEEP} for i in ORDER},
        "independently_replayed_valid_solutions": {NAMES[b]: n for b, n in validated.items()},
        "recorded_searches": {NAMES[b]: sum(len(d) for d in data[b].values()) for b in LARGE},
        "non_state_limit_stops": {NAMES[b]: dict(Counter(r["status"] for d in data[b].values() for r in d.values()
                                                         if r["status"] not in ("VALID_SOLUTION", "STATE_LIMIT")))
                                  for b in LARGE},
        "hardest_solved_board": hardest,
        "largest_search_seconds": {"id": slowest["id"], "implementation": slowest["implementation"],
                                   "budget": NAMES[slowest["budget"]], "status": slowest["status"],
                                   "search_seconds": slowest.get("search_seconds"),
                                   "worker_wall_seconds": slowest["worker_wall_seconds"]},
        "unsolved_at_3M": unsolved_3m,
        "generated_identical_to_reference": {f"{r['implementation']}@{r['budget']}": r["identical_on_all_fields"] for r in compare},
        "summed_worker_wall_seconds": {NAMES[b]: sum(r["worker_wall_seconds"] for d in data[b].values() for r in d.values()) for b in LARGE},
        "api_calls": 0,
    }
    (OUT / "aggregate.json").write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8")
    env = read(ENVIRONMENT)
    (OUT / "README.md").write_text(readme(sweep, compare, validated, hardest, limits, env), encoding="utf-8")
    print("Saved large-budget tables, figure and README to", OUT)
    print(f"Hardest solved board: {hardest['id']} ({hardest['group']}) needed {hardest['discovered']:,} discovered states "
          f"(first solved at {hardest['budget']})")
    print(f"Largest search time: {slowest.get('search_seconds'):.1f} s ({slowest['implementation']}, {slowest['id']}, "
          f"{NAMES[slowest['budget']]}, {slowest['status']})")
    for implementation in ORDER:
        print(implementation, "solved 1M:", aggregate["solved_by_budget"][implementation]["1M"],
              "3M:", aggregate["solved_by_budget"][implementation]["3M"])
    print("Independently replayed valid solutions:", aggregate["independently_replayed_valid_solutions"])
    print("Unsolved at 3M:", len(unsolved_3m))
    return aggregate


if __name__ == "__main__":
    summarize()
