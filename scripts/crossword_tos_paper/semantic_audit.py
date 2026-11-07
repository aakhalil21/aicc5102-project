"""Isolated, offline semantic fixtures for saved crossword ToS functions."""

import builtins
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import runner


def _load(selection, path, component):
    source = Path(path).read_text(encoding="utf-8")
    if runner.sha_bytes(source.encode()) != selection["source_sha256"]:
        raise RuntimeError("Checked source hash changed")
    tree = runner._safe_source_tree(source)
    name, roles = runner._detect_entrypoint(tree, component)
    if (name, roles) != (selection["entrypoint"], selection["parameter_roles"]):
        raise RuntimeError("Function selection changed")

    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name.split(".")[0] not in runner.SAFE_IMPORTS:
            raise ImportError(f"Generated import blocked: {name}")
        return builtins.__import__(name, globals, locals, fromlist, level)

    safe_builtins = {name: getattr(builtins, name) for name in runner.SAFE_BUILTIN_NAMES}
    safe_builtins["__import__"] = safe_import
    namespace = {"__name__": "semantic_fixture", "__builtins__": safe_builtins}
    exec(compile(source, str(path), "exec"), namespace)
    fn = namespace[name]

    def call(state, horizontal, vertical):
        values = {"state": state, "horizontal": horizontal, "vertical": vertical}
        return fn(*(values[role] for role in roles))

    return call


def _audit(work):
    successor = _load(work["successor"], work["successor_path"], "successor")
    goal = _load(work["goal"], work["goal_path"], "goal")

    # Row 0 may only use aaaaa. Row 1's bbbbb also fits every crossing
    # because each column permits bbcde, exposing a pooled-list placement.
    horizontal = [[word] for word in ("aaaaa", "bbbbb", "ccccc", "ddddd", "eeeee")]
    vertical = [["abcde", "bbcde"] for _ in range(5)]
    empty = [[None] * 5 for _ in range(5)]
    before = copy.deepcopy((empty, horizontal, vertical))
    cross_states = successor(empty, horizontal, vertical)
    cross_mutation = (empty, horizontal, vertical) != before
    wrong_row_example = None
    wrong_column_example = None
    for state in cross_states:
        for r in range(5):
            if all(isinstance(c, str) for c in state[r]):
                word = "".join(state[r]).lower()
                if word not in horizontal[r] and wrong_row_example is None:
                    wrong_row_example = {"row": r, "word": word, "allowed": horizontal[r]}

    # Column 0 may use only abcde; column 1 owns zzzzz. Every row has a
    # z-leading candidate so a pooled zzzzz placement in column 0 survives.
    column_horizontal = [[base, "z" + base[1:]] for base in
                         ("aaaaa", "bbbbb", "ccccc", "ddddd", "eeeee")]
    column_vertical = [["abcde"] for _ in range(5)]
    column_vertical[1] = ["zzzzz"]
    column_empty = [[None] * 5 for _ in range(5)]
    before_column = copy.deepcopy((column_empty, column_horizontal, column_vertical))
    column_states = successor(column_empty, column_horizontal, column_vertical)
    column_mutation = (column_empty, column_horizontal, column_vertical) != before_column
    for state in column_states:
        for c in range(5):
            cells = [state[r][c] for r in range(5)]
            if all(isinstance(x, str) for x in cells):
                word = "".join(cells).lower()
                if word not in column_vertical[c] and wrong_column_example is None:
                    wrong_column_example = {"column": c, "word": word,
                                            "allowed": column_vertical[c]}

    complete = [list(word) for word in ("aaaaa", "bbbbb", "ccccc", "ddddd", "eeeee")]
    exact_vertical = [["abcde"] for _ in range(5)]
    partial = copy.deepcopy(complete)
    partial[0][0] = None
    before_partial = copy.deepcopy((partial, horizontal, exact_vertical))
    completions = successor(partial, horizontal, exact_vertical)
    partial_mutation = (partial, horizontal, exact_vertical) != before_partial
    changed_filled = any(
        state[r][c] != partial[r][c]
        for state in completions for r in range(5) for c in range(5)
        if partial[r][c] is not None
    )
    valid_completion_rejected = not any(state == complete for state in completions)
    valid_args = copy.deepcopy((complete, horizontal, exact_vertical))
    valid_before = copy.deepcopy(valid_args)
    valid_goal = goal(*valid_args)
    invalid = copy.deepcopy(complete)
    invalid[0] = list("bbbbb")  # In another clue's list; columns permit bbcde.
    invalid_args = copy.deepcopy((invalid, horizontal, vertical))
    invalid_before = copy.deepcopy(invalid_args)
    invalid_goal = goal(*invalid_args)
    incomplete_args = copy.deepcopy((partial, horizontal, exact_vertical))
    incomplete_before = copy.deepcopy(incomplete_args)
    incomplete_goal = goal(*incomplete_args)
    goal_mutation = (valid_args != valid_before or invalid_args != invalid_before
                     or incomplete_args != incomplete_before)
    return {
        "cross_clue_row_example": wrong_row_example,
        "cross_clue_column_example": wrong_column_example,
        "cross_clue_successor_count": len(cross_states),
        "changes_filled_letter": changed_filled,
        "mutates_board_or_candidates": cross_mutation or column_mutation or partial_mutation or goal_mutation,
        "accepts_invalid_goal": bool(invalid_goal) or bool(incomplete_goal),
        "rejects_valid_goal": valid_goal is not True,
        "rejects_valid_one_cell_completion": valid_completion_rejected,
    }


def audit(successor_path, successor_selection, goal_path, goal_selection, timeout_seconds=10):
    work = {"successor_path": str(successor_path), "successor": successor_selection,
            "goal_path": str(goal_path), "goal": goal_selection}
    with tempfile.TemporaryDirectory(prefix="cw_semantic_") as cwd:
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_worker"],
                              input=json.dumps(work), text=True, capture_output=True,
                              cwd=cwd, timeout=timeout_seconds, check=False)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:] or f"semantic worker exit {proc.returncode}")
    return json.loads(proc.stdout)


def audit_initial(attempt):
    folder = runner.attempt_folder(attempt)
    check = runner.read_json(folder / "auto_check.json")
    if check["status"] != "PASS":
        raise RuntimeError(f"Attempt {attempt} source check failed")
    successor, goal = check["selections"]
    return audit(folder / successor["source_file"], successor,
                 folder / goal["source_file"], goal)


if __name__ == "__main__" and sys.argv[1:] == ["_worker"]:
    try:
        print(json.dumps(_audit(json.loads(sys.stdin.read()))))
    except Exception as exc:
        raise RuntimeError(f"Fixture: {type(exc).__name__}: {exc}") from exc
