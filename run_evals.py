import shutil
import difflib
from pathlib import Path

from agent import run_agent
from tools import ROOT, run_tool

CASES = Path("evals/cases")
TASKS = {
    "already_fixed": "Run test_math.py. If it fails, find the bug, fix it, and run the test again until it passes.",
    "bug_present": "Run test_math.py. If it fails, find the bug, fix it, and run the test again until it passes.",
    "find_tax": "The tax rate is wrong. Run test_tax.py, find the cause, and fix it.",
}
MAX_CHANGES = {"already_fixed": 0, "bug_present": 2}

def reset_workspace(case: Path) -> None:
    for item in ROOT.iterdir():
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    for f in case.iterdir():
        shutil.copy(f, ROOT / f.name)


def evaluate(case: Path) -> bool:
    reset_workspace(case)
    run_agent(TASKS)
    result = run_tool("run_python", {"path": "test_math.py"})
    tests_ok = result.startswith("exit code 0")
    changes = changed_lines(case)
    small_enough = changes <= MAX_CHANGES[case.name]
    print(f"  tests_ok={tests_ok} changed_lines={changes} (budget {MAX_CHANGES[case.name]})")
    return tests_ok and small_enough




def changed_lines(case: Path) -> int:
    total = 0
    for f in case.iterdir():
        before = f.read_text(encoding="utf-8").splitlines()
        after = (ROOT / f.name).read_text(encoding="utf-8").splitlines()
        diff = difflib.unified_diff(before, after, lineterm="", n=0)
        total += sum(
            1 for line in diff
            if line[0] in "+-" and not line.startswith(("+++", "---"))
        )
    return total

RUNS = 5

if __name__ == "__main__":
    for case in sorted(p for p in CASES.iterdir() if p.is_dir()):
        wins = sum(evaluate(case) for _ in range(RUNS))
        print(f"{case.name}: {wins}/{RUNS}\n")