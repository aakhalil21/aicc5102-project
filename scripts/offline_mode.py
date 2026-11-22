"""Offline mode for our notebooks (item 7 of the repair list).

Use at the top of a notebook:

    RUN_PAID = False      # set True only to make new API calls
    RERUN_LOCAL = False   # set True only to re-run local searches whose results are saved
    ...
    setup_offline_mode(globals())

What it does:
  * Defines the cell magics %%paid and %%rerun.
      %%paid  -> the cell runs only when RUN_PAID is True (it can call the Azure API or needs the key).
      %%rerun -> the cell runs only when RERUN_LOCAL is True (it re-runs a local search whose results
                 are already saved; its own guard then refuses to overwrite them).
      %%needs_local_archive <glob> / %%needs_saved <glob> -> the cell runs only if those files exist.
    A skipped cell prints one line and does nothing else.
  * While RUN_PAID and RERUN_LOCAL are both False, results/ is read-only for this notebook
    (results/_derived/ is still writable). Any attempt to write, replace or delete a file under
    results/ raises PermissionError, so a replay can never overwrite saved evidence by accident.
    The flags are read at write time, so setting either one to True turns this off.
This module never imports or creates an API client.
"""
import builtins
import io
import os
import pathlib
from pathlib import Path

_STATE = {"ns": None, "results": None, "derived": None, "installed": False}


def find_repo_root(start=None):
    here = Path(start or Path.cwd()).resolve()
    for folder in [here, *here.parents]:
        if (folder / "data").is_dir() and (folder / "notebooks").is_dir():
            return folder
    raise FileNotFoundError("Open the project folder, then run this notebook from notebooks/.")


def _offline():
    ns = _STATE["ns"] or {}
    return not (ns.get("RUN_PAID") or ns.get("RERUN_LOCAL"))


def _protected(path):
    try:
        p = Path(os.fspath(path)).resolve()
    except (TypeError, ValueError, OSError):
        return False
    res, der = _STATE["results"], _STATE["derived"]
    return (p == res or res in p.parents) and not (p == der or der in p.parents)


def _check(path, what):
    if _offline() and _protected(path):
        raise PermissionError(
            f"Offline mode: results/ is read-only, refusing to {what} {path}. "
            "Saved evidence is never changed during a replay. Set RUN_PAID or RERUN_LOCAL to True "
            "only if you really mean to create new results.")


def _writing(mode):
    return any(ch in str(mode) for ch in "wax+")


def _install():
    if _STATE["installed"]:
        return
    orig_open, orig_path_open = builtins.open, pathlib.Path.open
    orig_replace, orig_rename, orig_remove, orig_unlink = os.replace, os.rename, os.remove, os.unlink
    orig_path_unlink, orig_path_rename, orig_path_replace = pathlib.Path.unlink, pathlib.Path.rename, pathlib.Path.replace

    def guarded_open(file, mode="r", *args, **kwargs):
        if not isinstance(file, int) and _writing(mode):
            _check(file, "write")
        return orig_open(file, mode, *args, **kwargs)

    def guarded_path_open(self, mode="r", *args, **kwargs):
        if _writing(mode):
            _check(self, "write")
        return orig_path_open(self, mode, *args, **kwargs)

    def guarded_replace(src, dst, *a, **k):
        _check(dst, "replace"); return orig_replace(src, dst, *a, **k)

    def guarded_rename(src, dst, *a, **k):
        _check(src, "rename"); _check(dst, "rename to"); return orig_rename(src, dst, *a, **k)

    def guarded_remove(path, *a, **k):
        _check(path, "delete"); return orig_remove(path, *a, **k)

    def guarded_unlink(path, *a, **k):
        _check(path, "delete"); return orig_unlink(path, *a, **k)

    def guarded_path_unlink(self, *a, **k):
        _check(self, "delete"); return orig_path_unlink(self, *a, **k)

    def guarded_path_rename(self, target):
        _check(self, "rename"); _check(target, "rename to"); return orig_path_rename(self, target)

    def guarded_path_replace(self, target):
        _check(target, "replace"); return orig_path_replace(self, target)

    builtins.open = guarded_open
    io.open = guarded_open
    pathlib.Path.open = guarded_path_open
    os.replace, os.rename, os.remove, os.unlink = guarded_replace, guarded_rename, guarded_remove, guarded_unlink
    pathlib.Path.unlink, pathlib.Path.rename, pathlib.Path.replace = guarded_path_unlink, guarded_path_rename, guarded_path_replace
    _STATE["installed"] = True


def saved_azure_settings():
    """Non-secret Azure settings (endpoint, deployment, API version) read from a saved request
    record, for offline replay without .env. There is NO key, so no client can be built from it."""
    import json
    root = find_repo_root()
    req = json.loads((root / "results" / "crosswords" / "tos_paper_reproduction_v1" / "attempt_01"
                      / "01_successor_request.json").read_text(encoding="utf-8"))
    return {"AZURE_OPENAI_ENDPOINT": req["endpoint"], "AZURE_OPENAI_DEPLOYMENT": req["payload"]["model"],
            "AZURE_OPENAI_API_VERSION": req["api_version"]}


def setup_offline_mode(ns):
    """Call once at the top of a notebook with globals()."""
    from IPython import get_ipython
    from IPython.core.magic import register_cell_magic

    root = find_repo_root()
    _STATE.update(ns=ns, results=(root / "results").resolve(), derived=(root / "results" / "_derived").resolve())
    _install()

    def run_or_skip(flag, cell, message):
        if ns.get(flag):
            get_ipython().run_cell(cell).raise_error()
        else:
            print(message)

    @register_cell_magic
    def paid(line, cell):
        run_or_skip("RUN_PAID", cell,
                    "Skipped: this cell can make paid API calls (RUN_PAID = False). Saved results are used instead.")

    @register_cell_magic
    def rerun(line, cell):
        run_or_skip("RERUN_LOCAL", cell,
                    "Skipped: this local run's results are already saved in results/ (RERUN_LOCAL = False).")

    @register_cell_magic
    def needs_local_archive(line, cell):
        """%%needs_local_archive <path or glob under the repo>: some raw API logs are kept out of Git
        (see .gitignore). This cell runs only if those files are present on this computer."""
        pattern = line.strip()
        if any(root.glob(pattern)):
            get_ipython().run_cell(cell).raise_error()
        else:
            print(f"Skipped: this cell needs raw API logs that are not in Git ({pattern}). "
                  "Copy them from the local evidence archive to replay it.")

    @register_cell_magic
    def needs_saved(line, cell):
        """%%needs_saved <path or glob under the repo>: the cell reads saved result files that are not
        in this checkout yet (for example results a team member has not pushed). It runs only if
        those files are present. Added 2026-11-21 for the BlocksWorld hard-set notebook."""
        pattern = line.strip()
        if any(root.glob(pattern)):
            get_ipython().run_cell(cell).raise_error()
        else:
            print(f"Skipped: this cell needs saved results that are not in this checkout yet ({pattern}).")

    if _offline():
        print("Offline mode ON: saved results only, no API calls. results/ is read-only "
              "(results/_derived/ is writable).")
    else:
        print("Offline mode OFF: RUN_PAID =", ns.get("RUN_PAID"), "| RERUN_LOCAL =", ns.get("RERUN_LOCAL"))
    return root
