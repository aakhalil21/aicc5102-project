"""Offline Game24 ToS audit and rerun; never imports an API client."""

import ast
import csv
import json
from collections import Counter
from pathlib import Path
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/01_awwab_game24_crosswords.ipynb"
HISTORICAL = ROOT / "results/game24"
OUTPUT = HISTORICAL / "tos_appendix_a_verification_2026_11_02"
PAPER = "https://arxiv.org/html/2404.11833v3"
SUCCESSOR_PROMPT = (
    "The 24 Game is a mathematical card game in which the objective is to find a way to manipulate four integers so that the end result is 24. "
    "The game is played with a list of four numbers, and the player must use all four numbers exactly once, using any combination of addition, subtraction, multiplication, or division, to arrive at the number 24.\n"
    "If a state is defined by a list of numbers (4 or less), how are successor states defined? Provide only the python code that returns a list of successor states for a state."
)
GOAL_PROMPT = "Provide only the python code that tests whether a state is a goal state."


def source(cell):
    return "".join(cell["source"])


def function_asts(code):
    return {
        node.name: ast.dump(node, include_attributes=False)
        for node in ast.parse(code).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Verification results already exist: {OUTPUT}")
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    cells = notebook["cells"]
    original_cells = [cell for cell in cells if cell["id"] not in ("game24-tos-protocol-20261102", "game24-tos-fresh-20261102", "game24-tos-published-results-20261102", "game24-tos-fresh-results-20261102", "game24-tos-final-20261102")]
    by_id = {f"cell-{i}": cell for i, cell in enumerate(original_cells)}
    ns = {}
    # Execute only published and saved fresh definitions and the offline validator.
    for cid in ("cell-12", "cell-14", "cell-16", "cell-18", "cell-21", "cell-25", "cell-31", "cell-35", "cell-50", "cell-56", "cell-57", "cell-62", "cell-67", "cell-72"):
        exec(compile(source(by_id[cid]), f"{NOTEBOOK}:{cid}", "exec"), ns)

    data = read_csv(ROOT / "data/game24/24.csv")
    puzzles = [(int(row["Rank"]), list(map(int, row["Puzzles"].split()))) for row in data]
    assert len(puzzles) == 1362 and len({pid for pid, _ in puzzles}) == 1362
    shared_ids = set(range(901, 1001))
    audit = []
    for attempt, cid in enumerate(("cell-50", "cell-56", "cell-62", "cell-67", "cell-72"), 1):
        folder = HISTORICAL / "fresh_tos" / f"attempt_{attempt:02d}"
        successor_request = json.loads((folder / "01_successor_request.json").read_text(encoding="utf-8"))
        goal_request = json.loads((folder / "02_goal_request.json").read_text(encoding="utf-8"))
        successor_response = json.loads((folder / "01_successor_response.json").read_text(encoding="utf-8"))
        goal_response = json.loads((folder / "02_goal_response.json").read_text(encoding="utf-8"))
        stext = successor_response["assistant_message"]["content"]
        gtext = goal_response["assistant_message"]["content"]
        sm = successor_request["messages"]
        gm = goal_request["messages"]
        assert sm == [{"role": "user", "content": SUCCESSOR_PROMPT}], attempt
        assert gm == [*sm, {"role": "assistant", "content": stext}, {"role": "user", "content": GOAL_PROMPT}], attempt
        assert (folder / "01_successor_text.txt").read_text(encoding="utf-8") == stext
        assert (folder / "02_goal_text.txt").read_text(encoding="utf-8") == gtext
        model_functions = {**function_asts(stext), **function_asts(gtext)}
        executable_functions = function_asts(source(by_id[cid]))
        differences = [name for name, tree in model_functions.items() if executable_functions.get(name) != tree]
        assert set(model_functions) == {"successors", "is_goal"}, (attempt, model_functions)
        audit.append({
            "attempt": attempt,
            "successor_prompt_exact": True,
            "goal_prompt_exact": True,
            "independent_successor_conversation": True,
            "goal_continues_saved_conversation": True,
            "function_body_differences": ";".join(differences),
            "returned_model": ";".join(sorted({successor_response["returned_model"], goal_response["returned_model"]})),
            "azure_deployment": successor_request["deployment"],
            "azure_api_version": successor_request["api_version"],
            "max_completion_tokens": successor_request.get("max_completion_tokens"),
        })

    offline = []
    for family in ("fresh", "published"):
        for attempt in range(1, 6):
            successor = ns[f"fresh_successors_{attempt:02d}"] if family == "fresh" else ns[f"game24_successors_run{attempt}"]
            goal = ns[f"fresh_goal_{attempt:02d}"] if family == "fresh" else ns[f"game24_goal_run{attempt}"]
            reconstruct = (ns["game24_fraction_path_to_expression"] if family == "fresh" and attempt in (2, 4, 5) else ns["game24_path_to_expression"])
            for label, numbers, expected in (("repeated", [1, 1, 4, 6], True), ("fractional", [3, 3, 8, 8], True), ("unsolvable", [1, 1, 1, 1], False)):
                original = numbers.copy()
                path, _, _ = ns["bfs"](numbers, successor, goal)
                expression = reconstruct(path)
                valid = bool(expression and ns["validate_game24_expression"](expression, numbers)[0])
                offline.append({"family": family, "attempt": attempt, "case": label, "expected_solvable": expected, "search_found": path is not None, "validated": valid, "input_unchanged": numbers == original})
                assert numbers == original
            zero = [0, 1]
            zero_original = zero.copy()
            successors = successor(zero)
            offline.append({"family": family, "attempt": attempt, "case": "division_by_zero", "expected_solvable": "", "search_found": "", "validated": "", "input_unchanged": zero == zero_original and all(len(state) == 1 for state in successors)})
            assert zero == zero_original

    OUTPUT.mkdir(parents=True)
    write_csv(OUTPUT / "request_and_function_audit.csv", audit)
    write_csv(OUTPUT / "offline_checks.csv", offline)
    summary = []
    for family in ("fresh", "published"):
        for attempt in range(1, 6):
            successor = ns[f"fresh_successors_{attempt:02d}"] if family == "fresh" else ns[f"game24_successors_run{attempt}"]
            goal = ns[f"fresh_goal_{attempt:02d}"] if family == "fresh" else ns[f"game24_goal_run{attempt}"]
            reconstruct = (ns["game24_fraction_path_to_expression"] if family == "fresh" and attempt in (2, 4, 5) else ns["game24_path_to_expression"])
            old_path = (HISTORICAL / "fresh_tos" / f"attempt_{attempt:02d}" / "evaluation_all1362.csv") if family == "fresh" else (HISTORICAL / f"tos_run{attempt}_all1362.csv")
            old = {int(row["puzzle_id"]): row for row in read_csv(old_path)}
            rows = []
            for pid, numbers in puzzles:
                start = perf_counter()
                try:
                    path, expanded, generated = ns["bfs"](numbers.copy(), successor, goal)
                    search_seconds = perf_counter() - start
                    search_status = "GOAL_FOUND" if path is not None else "NO_GOAL_FOUND"
                    expression = reconstruct(path)
                    valid, message = ns["validate_game24_expression"](expression, numbers) if expression else (False, "No exact valid expression reconstructed.")
                    status = "VALID_SOLUTION" if valid else ("NO_GOAL_FOUND" if path is None else "VALIDATION_FAILED")
                except Exception as error:
                    search_seconds = perf_counter() - start
                    path, expanded, generated = None, "", ""
                    search_status, status, valid, expression = "ERROR", "ERROR", False, None
                    message = f"{type(error).__name__}: {error}"
                rows.append({"puzzle_id": pid, "numbers": " ".join(map(str, numbers)), "family": family, "attempt": attempt, "search_status": search_status, "status": status, "expression": expression or "", "valid": valid, "validation_message": message, "expanded_states": expanded, "generated_states": generated, "search_seconds": search_seconds, "historical_status": old[pid]["status"], "historical_valid": old[pid]["valid"], "historical_expanded_states": old[pid]["expanded_states"], "historical_generated_states": old[pid]["generated_states"]})
            assert len(rows) == 1362 and set(old) == {pid for pid, _ in puzzles}
            write_csv(OUTPUT / f"{family}_attempt_{attempt:02d}_all1362.csv", rows)
            for label, selected in (("all1362", rows), ("shared_901_1000", [r for r in rows if r["puzzle_id"] in shared_ids])):
                counts = Counter(row["status"] for row in selected)
                summary.append({"family": family, "attempt": attempt, "subset": label, "puzzles": len(selected), "validated_solutions": counts["VALID_SOLUTION"], "no_goal_found": counts["NO_GOAL_FOUND"], "validation_failed": counts["VALIDATION_FAILED"], "errors": counts["ERROR"], "search_goal_found": sum(r["search_status"] == "GOAL_FOUND" for r in selected), "expanded_states": sum(int(r["expanded_states"] or 0) for r in selected), "generated_states": sum(int(r["generated_states"] or 0) for r in selected), "search_seconds": sum(r["search_seconds"] for r in selected), "historical_validated_solutions": sum(r["historical_status"] == "VALID_SOLUTION" for r in selected), "changed_statuses": sum(r["status"] != r["historical_status"] for r in selected), "changed_expanded_counts": sum(str(r["expanded_states"]) != r["historical_expanded_states"] for r in selected), "changed_generated_counts": sum(str(r["generated_states"]) != r["historical_generated_states"] for r in selected)})
            print(f"{family} {attempt} {summary[-2]['validated_solutions']}/1362, shared {summary[-1]['validated_solutions']}/100", flush=True)
    write_csv(OUTPUT / "summary.csv", summary)
    (OUTPUT / "README.md").write_text(f"# Game24 ToS Appendix A verification\n\nSource: {PAPER}, Appendices A and B.1. Saved GPT-6 functions and published replay variants were run with the notebook's corrected Appendix A BFS. Search timing excludes reconstruction and independent exact-arithmetic validation. All 1,362 source IDs remain in each denominator. No model request was made. Historical files were read only.\n", encoding="utf-8")


if __name__ == "__main__":
    main()
