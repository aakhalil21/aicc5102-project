"""Read-only audit of the original attempt-5 crossword ToS source and reply."""

import json
from pathlib import Path

import runner
import semantic_audit


def audit():
    folder = runner.attempt_folder(5)
    content = runner.response_text(5, "01_successor")
    source = (folder / "01_successor_source.py").read_text(encoding="utf-8")
    if source != runner.extract_python(content):
        raise RuntimeError("Saved attempt 5 source differs from raw model reply")
    goal_content = runner.response_text(5, "02_goal")
    goal_source = (folder / "02_goal_source.py").read_text(encoding="utf-8")
    if goal_source != runner.extract_python(goal_content):
        raise RuntimeError("Saved attempt 5 goal differs from raw model reply")
    return {"original_source_matches_raw_reply": True,
            "original_goal_matches_raw_reply": True,
            "successor_source_sha256": runner.sha_bytes(source.encode()),
            "goal_source_sha256": runner.sha_bytes(goal_source.encode()),
            "semantic_fixture": semantic_audit.audit_initial(5),
            "original_exact_reference_boards_over_20": runner.summarize()[4]["exact_reference_boards"],
            "attempt1_set_based_candidate_order": "clean_answers returns a set per clue; iteration order may vary with hash seed",
            "attempts2_to4_mrv": "Each generated successor chooses an unfinished row/column with fewest matching candidates"}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
