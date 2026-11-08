"""Offline Game24 numerical precision experiment. No model or network imports."""

import argparse
import ast
import csv
import hashlib
import json
import math
import platform
import statistics
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"
DATA = ROOT / "data/game24/24.csv"
CERTIFICATES = ROOT / "results/game24/tos_appendix_a_verification_2026_11_02/fresh_attempt_01_all1362.csv"
OUT = ROOT / "results/game24/extension/numerical_precision_run5_v1"
CONDITIONS = ("FLOAT_EXACT", "FLOAT_TOLERANCE", "RATIONAL_EXACT")
TOLERANCE = 1e-9
REPETITIONS = 3


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def notebook_functions():
    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    ids = ("325478de", "44d571b5", "649e8e86")
    cells = {c.get("id"): c for c in nb["cells"]}
    namespace = {}
    source_hashes = {}
    for cell_id in ids:
        source = "".join(cells[cell_id]["source"])
        source_hashes[cell_id] = hashlib.sha256(source.encode()).hexdigest()
        exec(compile(source, f"{NOTEBOOK}:{cell_id}", "exec"), namespace)
    return namespace, source_hashes


def csv_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def exact_value(expression):
    """Independent exact arithmetic; rejects every non-integer leaf/operator."""
    leaves = []

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) is int:
            leaves.append(node.value)
            return Fraction(node.value, 1)
        if isinstance(node, ast.BinOp):
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
        raise ValueError("Unsupported expression syntax")

    return evaluate(ast.parse(expression, mode="eval").body), Counter(leaves)


def validate(expression, numbers):
    try:
        value, leaves = exact_value(expression)
        return leaves == Counter(numbers) and value == Fraction(24, 1), value
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError):
        return False, None


def operations(a, b):
    """Run 5's operation and division order, including duplicate outputs."""
    values = [(a + b, "+", False), (a - b, "-", False),
              (b - a, "-", True), (a * b, "*", False)]
    if b != 0:
        values.append((a / b, "/", False))
    if a != 0:
        values.append((b / a, "/", True))
    return values


def reconstruct(path, numbers, rational):
    """Follow the saved BFS trajectory; do not use validation to pick a path."""
    if path is None:
        return None
    initial = [(Fraction(n, 1) if rational else n, str(n)) for n in numbers]

    def walk(items, step):
        if step == len(path) - 1:
            return items[0][1] if len(items) == 1 else None
        target = sorted(path[step + 1])
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, ea = items[i]
                b, eb = items[j]
                remainder = [items[k] for k in range(len(items)) if k not in (i, j)]
                for value, op, reverse in operations(a, b):
                    x, y = (eb, ea) if reverse else (ea, eb)
                    candidate = remainder + [(value, f"({x} {op} {y})")]
                    if sorted(v for v, _ in candidate) == target:
                        answer = walk(candidate, step + 1)
                        if answer is not None:
                            return answer
        return None

    return walk(initial, 0)


def load_inputs():
    puzzles = [(int(row["Rank"]), [int(n) for n in row["Puzzles"].split()])
               for row in csv_rows(DATA)]
    assert len(puzzles) == 1362 and len({i for i, _ in puzzles}) == 1362
    assert dict(puzzles)[1350] == [3, 3, 8, 8]
    certificates = {int(row["puzzle_id"]): row for row in csv_rows(CERTIFICATES)}
    assert set(certificates) == {i for i, _ in puzzles}
    for pid, numbers in puzzles:
        row = certificates[pid]
        assert row["numbers"] == " ".join(map(str, numbers))
        assert row["status"] == "VALID_SOLUTION"
        valid, _ = validate(row["expression"], numbers)
        assert valid, f"Invalid independent solvability certificate for {pid}"
    return puzzles


def checks(namespace, puzzles):
    successor = namespace["game24_successors_run5"]
    assert len(puzzles) == 1362 and dict(puzzles)[1350] == [3, 3, 8, 8]
    witness = "(8 / (3 - (8 / 3)))"
    assert validate(witness, [3, 3, 8, 8])[0]
    assert not validate("(8 / (3 - (8 / 3)))", [3, 3, 8, 9])[0]
    assert not validate("(24 + 0)", [3, 3, 8, 8])[0]
    assert not validate("(8 / (3 - (3 - 3)))", [3, 3, 8, 8])[0]
    assert isinstance(Fraction(8, 1) / Fraction(3, 1), Fraction)
    assert Fraction(3, 1) == 3
    assert len(successor([0, 1])) == 5
    assert len(successor([1, 1])) == 6  # duplicates retained
    assert successor([1, 1]).count([2]) == 1
    assert namespace["game24_goal_run5"]([24])
    assert not namespace["game24_goal_run5"]([24 - TOLERANCE / 2])
    # Probe the adjacent representable values on either side of the fixed bound.
    boundary = 24.0 + TOLERANCE
    near_inside = math.nextafter(boundary, -math.inf)
    near_outside = math.nextafter(boundary, math.inf)
    assert math.isclose(near_inside, 24, rel_tol=0, abs_tol=TOLERANCE)
    assert not math.isclose(near_outside, 24, rel_tol=0, abs_tol=TOLERANCE)
    assert not math.isclose(24 - 2 * TOLERANCE, 24, rel_tol=0, abs_tol=TOLERANCE)
    for numbers in ([3, 3, 8, 8], [1, 1, 4, 6], [0, 1, 2, 3]):
        floats = successor(numbers)
        rationals = successor([Fraction(n, 1) for n in numbers])
        assert len(floats) == len(rationals)
        assert all(len(f) == len(r) for f, r in zip(floats, rationals))
        # For a single successor step, operation order and exact values match.
        assert all(math.isclose(float(f[-1]), float(r[-1]), rel_tol=1e-14, abs_tol=1e-14)
                   for f, r in zip(floats, rationals))
    for rational in (False, True):
        state = [Fraction(n, 1) for n in [3, 3, 8, 8]] if rational else [3, 3, 8, 8]
        predicate = (lambda s: len(s) == 1 and math.isclose(s[0], 24.0, rel_tol=0, abs_tol=TOLERANCE))
        path, _, _ = namespace["bfs"](state, successor, predicate)
        expression = reconstruct(path, [3, 3, 8, 8], rational)
        assert expression and validate(expression, [3, 3, 8, 8])[0]
    return {"checks": "PASS", "certificates_verified": len(puzzles), "witness": witness,
            "duplicate_output_retained": True, "zero_division_skipped": True,
            "fraction_from_integers": True, "operation_order_comparable": True}


def config(namespace, source_hashes):
    return {
        "experiment": "game24-numerical-precision-published-run5-v1",
        "dataset": "data/game24/24.csv", "dataset_sha256": sha(DATA),
        "solvability_certificates": str(CERTIFICATES.relative_to(ROOT)).replace("\\", "/"),
        "certificate_sha256": sha(CERTIFICATES),
        "notebook_source": str(NOTEBOOK.relative_to(ROOT)).replace("\\", "/"),
        "source_cell_sha256": source_hashes,
        "extension_script_sha256": sha(Path(__file__)),
        "baseline": "Published Appendix B.1.5 Run 5: ordered +, a-b, b-a, *, a/b, b/a; duplicates retained; zero divisors skipped; exact equality misses ID 1350 in saved verification, selected before extension run.",
        "bfs": "Appendix A notebook BFS: FIFO list queue, lexicographically sorted string state key, closed at pop, first goal stops; original counters.",
        "numeric_policies": {
            "FLOAT_EXACT": "Original integers; Python / produces float; goal len=1 and value==24.",
            "FLOAT_TOLERANCE": "Same inputs and successors as FLOAT_EXACT; only goal uses math.isclose(value,24.0,rel_tol=0,abs_tol=1e-9).",
            "RATIONAL_EXACT": "Initialize Fraction(int,1); same unchanged successor; all arithmetic remains Fraction; goal equals Fraction(24,1).",
        },
        "tolerance_abs": TOLERANCE, "tolerance_rel": 0.0,
        "state_key_note": "Unchanged _str sorts string forms of values. Float and Fraction representations yield different keys and duplicate counts; no rounding or rational-to-float key conversion.",
        "reconstruction": "New type-aware trajectory reconstruction mirrors Run 5 operation order; no validation-guided path selection; independent exact AST validator follows search.",
        "resource_limit": "No extra cap; four-input search has finite depth and finite branching.",
        "timing_repetitions": REPETITIONS,
        "timing_order": [[CONDITIONS[(i + j) % 3] for j in range(3)] for i in range(REPETITIONS)],
        "timing": "Same Python process and machine; perf_counter around BFS only, reconstruction only, then exact validation only. Population standard deviation of three summed search timings. Repetitions are not stochastic seeds.",
        "python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
        "new_api_calls": 0, "new_api_tokens": 0,
    }


def evaluate(namespace, numbers, condition):
    successor = namespace["game24_successors_run5"]
    initial = [Fraction(n, 1) for n in numbers] if condition == "RATIONAL_EXACT" else numbers.copy()
    if condition == "FLOAT_EXACT":
        goal = namespace["game24_goal_run5"]
    elif condition == "FLOAT_TOLERANCE":
        goal = lambda s: len(s) == 1 and math.isclose(s[0], 24.0, rel_tol=0.0, abs_tol=TOLERANCE)
    else:
        goal = lambda s: len(s) == 1 and s[0] == Fraction(24, 1)
    start = perf_counter()
    try:
        path, expanded, generated = namespace["bfs"](initial, successor, goal)
        search_seconds = perf_counter() - start
        start = perf_counter()
        expression = reconstruct(path, numbers, condition == "RATIONAL_EXACT")
        reconstruction_seconds = perf_counter() - start
        start = perf_counter()
        valid, exact = validate(expression, numbers) if expression else (False, None)
        validation_seconds = perf_counter() - start
        if path is None:
            status = "SEARCH_EXHAUSTED"
        elif expression is None:
            status = "RECONSTRUCTION_FAILURE"
        elif valid:
            status = "VALID_SOLUTION"
        else:
            status = "INVALID_OUTPUT"
        false_goal = bool(path and exact is not None and exact != Fraction(24, 1))
        return dict(status=status, goal_found=path is not None, valid=valid,
                    expression=expression or "", exact_expression_value=str(exact) if exact is not None else "",
                    accepted_state_value=str(path[-1][0]) if path else "", false_goal_acceptance=false_goal,
                    expanded_states=expanded, generated_states=generated,
                    search_seconds=search_seconds, reconstruction_seconds=reconstruction_seconds,
                    validation_seconds=validation_seconds, error="")
    except Exception as exc:
        return dict(status="OPERATIONAL_ERROR", goal_found=False, valid=False, expression="",
                    exact_expression_value="", accepted_state_value="", false_goal_acceptance=False,
                    expanded_states="", generated_states="", search_seconds=perf_counter() - start,
                    reconstruction_seconds=0.0, validation_seconds=0.0,
                    error=f"{type(exc).__name__}: {exc}")


def run():
    namespace, source_hashes = notebook_functions()
    puzzles = load_inputs()
    check_result = checks(namespace, puzzles)
    manifest = config(namespace, source_hashes)
    if OUT.exists():
        old = OUT / "manifest.json"
        if not old.exists() or json.loads(old.read_text(encoding="utf-8")) != manifest:
            raise RuntimeError("Existing extension directory has a changed or incomplete configuration; preserve it and use a new named directory.")
        required = ("per_puzzle.csv", "summary.csv", "paired_disagreements.csv", "timing_repetitions.csv")
        if all((OUT / name).exists() for name in required):
            print("Matching saved extension results reused; no solver rerun.")
            show()
            return
        raise RuntimeError("Matching directory is incomplete; preserve it and inspect before rerun.")
    print("Offline checks:", check_result, flush=True)
    for condition in CONDITIONS:
        p = evaluate(namespace, [3, 3, 8, 8], condition)
        print("Pilot 1350", condition, p["status"], p["expression"], flush=True)
        assert p["status"] == ("SEARCH_EXHAUSTED" if condition == "FLOAT_EXACT" else "VALID_SOLUTION")
    all_rows, first = [], {}
    for rep in range(REPETITIONS):
        for condition in manifest["timing_order"][rep]:
            for pid, numbers in puzzles:
                result = evaluate(namespace, numbers, condition)
                row = {"repetition": rep + 1, "condition": condition, "puzzle_id": pid,
                       "numbers": " ".join(map(str, numbers)), **result}
                all_rows.append(row)
                if rep == 0:
                    first[(condition, pid)] = row
                else:
                    old = first[(condition, pid)]
                    for key in ("status", "goal_found", "valid", "expression", "exact_expression_value",
                                "accepted_state_value", "false_goal_acceptance", "expanded_states", "generated_states"):
                        assert row[key] == old[key], (condition, pid, key)
            print(f"Repetition {rep + 1}: {condition} complete", flush=True)
    summary = []
    for condition in CONDITIONS:
        rows = [first[(condition, pid)] for pid, _ in puzzles]
        totals = [sum(row["search_seconds"] for row in all_rows if row["condition"] == condition and row["repetition"] == rep + 1)
                  for rep in range(REPETITIONS)]
        counts = Counter(row["status"] for row in rows)
        summary.append(dict(condition=condition, planned_puzzles=len(rows), goals_found=sum(row["goal_found"] for row in rows),
                            independently_valid=counts["VALID_SOLUTION"], missed_solvable_exhausted=counts["SEARCH_EXHAUSTED"],
                            false_goal_acceptances=sum(row["false_goal_acceptance"] for row in rows),
                            invalid_outputs=counts["INVALID_OUTPUT"], reconstruction_failures=counts["RECONSTRUCTION_FAILURE"],
                            errors=counts["OPERATIONAL_ERROR"], resource_limited=0,
                            expanded_states=sum(row["expanded_states"] for row in rows if isinstance(row["expanded_states"], int)),
                            generated_states=sum(row["generated_states"] for row in rows if isinstance(row["generated_states"], int)),
                            search_seconds_mean=statistics.mean(totals), search_seconds_std=statistics.pstdev(totals),
                            reconstruction_seconds_mean=statistics.mean(sum(row["reconstruction_seconds"] for row in all_rows if row["condition"] == condition and row["repetition"] == rep + 1) for rep in range(REPETITIONS)),
                            validation_seconds_mean=statistics.mean(sum(row["validation_seconds"] for row in all_rows if row["condition"] == condition and row["repetition"] == rep + 1) for rep in range(REPETITIONS)),
                            shared_901_1000_valid=sum(first[(condition, pid)]["valid"] for pid in range(901, 1001)),
                            new_api_calls=0, new_api_tokens=0))
    paired = []
    for pid, numbers in puzzles:
        a, b, c = (first[(condition, pid)] for condition in CONDITIONS)
        paired.append(dict(puzzle_id=pid, numbers=" ".join(map(str, numbers)),
                           float_exact_status=a["status"], float_tolerance_status=b["status"], rational_exact_status=c["status"],
                           float_exact_expression=a["expression"], float_tolerance_expression=b["expression"], rational_exact_expression=c["expression"],
                           goal_disagreement=a["goal_found"] != b["goal_found"],
                           representation_disagreement=a["goal_found"] != c["goal_found"],
                           state_count_difference=(a["expanded_states"] != c["expanded_states"] or a["generated_states"] != c["generated_states"])))
    OUT.mkdir(parents=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (OUT / "offline_checks.json").write_text(json.dumps(check_result, indent=2) + "\n", encoding="utf-8")
    write_csv(OUT / "per_puzzle.csv", [first[(cond, pid)] for cond in CONDITIONS for pid, _ in puzzles])
    write_csv(OUT / "timing_repetitions.csv", all_rows)
    write_csv(OUT / "summary.csv", summary)
    write_csv(OUT / "paired_disagreements.csv", paired)
    draw_figures(summary)
    show()


def draw_figures(summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    labels = [r["condition"].replace("_", "\n") for r in summary]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(labels, [r["independently_valid"] for r in summary], color="#2274A5")
    ax.set_ylim(0, 1362)
    ax.set_ylabel("Independently valid / 1,362")
    for i, row in enumerate(summary):
        ax.text(i, row["independently_valid"] - 80, str(row["independently_valid"]), ha="center", color="white")
    fig.tight_layout()
    fig.savefig(OUT / "correctness.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].bar(labels, [r["search_seconds_mean"] for r in summary], yerr=[r["search_seconds_std"] for r in summary], color="#7056A8")
    axes[0].set_ylabel("Summed BFS seconds, mean ± population SD")
    axes[1].bar(labels, [r["expanded_states"] for r in summary], color="#E08E45")
    axes[1].set_ylabel("Expanded states")
    fig.tight_layout()
    fig.savefig(OUT / "search_cost.png", dpi=150)
    plt.close(fig)


def show():
    for row in csv_rows(OUT / "summary.csv"):
        print(row["condition"], f"valid {row['independently_valid']}/{row['planned_puzzles']}",
              f"expanded {row['expanded_states']}", f"search mean {float(row['search_seconds_mean']):.3f}s")
    for row in csv_rows(OUT / "paired_disagreements.csv"):
        if row["puzzle_id"] == "1350":
            print("ID 1350:", row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "run", "show"))
    args = parser.parse_args()
    if args.action == "show":
        show()
    elif args.action == "check":
        ns, _ = notebook_functions()
        print(checks(ns, load_inputs()))
    else:
        run()


if __name__ == "__main__":
    main()
