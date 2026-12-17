"""One BFS run over the 502 problems in its own process (started with a fixed PYTHONHASHSEED). Local only, no API.

Reads one JSON job from stdin, writes one JSON result to stdout; anything printed during the job goes to stderr.
  run         : notebook 03's run_variant (cell 43) on a saved successor + goal test, default limits (500,000 / 60 s)
  goal_tests  : the goal unit tests (goal_tests.py) on one goal function
"""
from __future__ import annotations

from scripts.blocksworld_hard_rebuild import guard

guard.install()

import contextlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402
import sys  # noqa: E402
from time import perf_counter  # noqa: E402

from . import nbcode03 as nb  # noqa: E402


def run(job):
    nb.BW_RESULTS = Path(job["out_dir"])
    succ = Path(job["successor"]).read_text(encoding="utf-8")
    goal = Path(job["goal"]).read_text(encoding="utf-8")
    rows = nb.run_variant(job["name"], *nb.fresh_variant(succ, goal))       # cell 43 defaults, as cell 54 calls it
    return {"rows": rows}


def goal_tests(job):
    from . import goal_tests as gt
    return {"result": gt.run_goal_tests(job["goal_code"])}


def main():
    job = json.loads(sys.stdin.read())
    out = {"mode": job["mode"], "pythonhashseed": os.environ.get("PYTHONHASHSEED"), "python": sys.version.split()[0]}
    t0 = perf_counter()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            out.update({"run": run, "goal_tests": goal_tests}[job["mode"]](job))
        out["ok"] = True
    except Exception as exc:
        out.update(ok=False, error_type=type(exc).__name__, error_message=str(exc)[:1000])
    out["worker_seconds"] = perf_counter() - t0
    sys.stdout.write(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
