"""Independent one-step arithmetic fixtures for the saved seeded Game24 code."""

import json
import math
import subprocess
import sys
import tempfile
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def audit(seed):
    base = ROOT / "results/game24/tos_seeded_v1" / f"seed_{seed:02d}"
    check = json.loads((base / "source_check_v2.json").read_text(encoding="utf-8"))
    item = check["selections"][0]
    work = {"seed": seed, "source": str(base / item["source_file"]), "selection": item}
    with tempfile.TemporaryDirectory(prefix="seeded_arithmetic_") as directory:
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_worker"],
                              input=json.dumps(work), text=True, capture_output=True,
                              cwd=directory, timeout=10, check=False)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1000:] or f"worker exit {proc.returncode}")
    result = json.loads(proc.stdout)
    path = base / "arithmetic_semantic.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != result:
            raise RuntimeError("Saved arithmetic audit differs")
    else:
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def worker(work):
    import builtins
    import scripts.seeded_tos_runner as s

    item = work["selection"]
    source = Path(work["source"]).read_text(encoding="utf-8")
    assert s.sha_bytes(source.encode()) == item["source_sha256"]
    tree = s.safe_tree(source)
    assert s.game24_entrypoint(tree, "successor") == (item["entrypoint"], item["parameter_roles"])
    safe = {name: getattr(builtins, name) for name in s.cw.SAFE_BUILTIN_NAMES}
    def safe_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name.split(".")[0] not in (s.cw.SAFE_IMPORTS | {"fractions"}):
            raise ImportError(name)
        return builtins.__import__(name, globals, locals, fromlist, level)
    safe["__import__"] = safe_import
    namespace = {"__builtins__": safe}
    exec(compile(source, work["source"], "exec"), namespace)
    successor = namespace[item["entrypoint"]]

    def near(a, b):
        return math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)

    def allowed(parent, child):
        if not isinstance(child, list) or len(child) != len(parent)-1:
            return False
        for i in range(len(parent)):
            for j in range(i+1, len(parent)):
                a, b = parent[i], parent[j]
                rest = [parent[k] for k in range(len(parent)) if k not in (i,j)]
                results = [a+b,a-b,b-a,a*b]
                if b != 0: results.append(a/b)
                if a != 0: results.append(b/a)
                for position, value in enumerate(child):
                    other = child[:position]+child[position+1:]
                    if any(near(value, x) for x in results) and any(
                        all(near(x,y) for x,y in zip(rest,ordered)) for ordered in permutations(other)):
                        return True
        return False

    cases = {}
    for parent in ([1,1,4,6],[0,1],[3,3,8,8]):
        original = parent.copy()
        children = successor(parent)
        legal = isinstance(children, list) and all(allowed(parent,x) for x in children)
        cases[str(parent)] = {"input_unchanged":parent==original,
                              "all_successors_one_legal_operation":legal,
                              "successor_count":len(children) if isinstance(children,list) else None}
    duplicates = successor([1,1,4,6])
    cases["duplicate_pair_usable"] = any(
        isinstance(x,list) and len(x)==3 and
        all(any(near(v,y) for y in x) for v in (4,6)) and any(near(v,2) for v in x)
        for x in duplicates)
    return {"seed":work["seed"],"source_sha256":item["source_sha256"],"cases":cases,
            "note":"Controlled one-step arithmetic/duplicate/zero-divisor checks; not a universal proof"}


if __name__ == "__main__" and sys.argv[1:] == ["_worker"]:
    print(json.dumps(worker(json.loads(sys.stdin.read()))))
elif __name__ == "__main__":
    for seed in (11,22,33):
        print(audit(seed))
