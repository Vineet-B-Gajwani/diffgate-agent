import shutil
import difflib
from pathlib import Path
from repo import clear_workspace
from agent import MODEL, run_agent
from datetime import date
from tools import ROOT, run_tool

CASES = Path("evals/cases")

MAX_CHANGES = {"already_fixed": 0, "bug_present": 2, "find_tax": 2, "find_tax_hard": 2, "find_rate": 4, "find_rate_blind": 4}
TASKS = {
    "already_fixed": "Run test_math.py. If it fails, find the bug, fix it, and run the test again until it passes.",
    "bug_present": "Run test_math.py. If it fails, find the bug, fix it, and run the test again until it passes.",
    "find_tax": "The tax rate is wrong. Run test_tax.py, find the cause, and fix it.",
    "find_tax_hard": "Orders are being charged the wrong tax. Find where tax is calculated and fix it so the tests pass.",
    "find_rate": "The tax rate is wrong everywhere: it should be 0.18, not 0.10. Find every place where the tax rate is defined and fix it. Do not change anything that is not a tax rate.",
    "find_rate_blind": "The tax rate is wrong everywhere: it should be 0.18, not 0.10. Find every place where the tax rate is defined and fix it. Do not change anything that is not a tax rate.",
}
TEST_FILES = {
    "already_fixed": "test_math.py",
    "bug_present": "test_math.py",
    "find_tax": "test_tax.py",
    "find_tax_hard": "test_tax.py",
    "find_rate": "test_rates.py",
    "find_rate_blind": "util1.py",
}
def reset_workspace(case: Path) -> None:
    clear_workspace()
    for f in case.iterdir():
        shutil.copy(f, ROOT / f.name)

def rates_correct(case: Path) -> bool:
    """Both tax files fixed to 0.18, discount untouched."""
    def has(name: str, text: str) -> bool:
        return text in (ROOT / name).read_text(encoding="utf-8")
    return (
        has("util6.py", "TAX_RATE = 0.18")
        and has("util17.py", "TAX_RATE = 0.18")
        and has("util11.py", "DISCOUNT_RATE = 0.10")
    )

def evaluate(case: Path) -> bool:
    reset_workspace(case)
    run_agent(TASKS[case.name])
    result = run_tool("run_python", {"path": TEST_FILES[case.name]})
    tests_ok = result.startswith("exit code 0")
    changes = changed_lines(case)
    small_enough = changes <= MAX_CHANGES[case.name]
    print(f"  tests_ok={tests_ok} changed_lines={changes} (budget {MAX_CHANGES[case.name]})")
    extra_ok = rates_correct(case) if case.name.startswith("find_rate") else True
    return tests_ok and small_enough and extra_ok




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

RUNS = 3

if __name__ == "__main__":
    import subprocess
    import sys

    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        raise SystemExit("Docker is not running. Start Docker Desktop first.")

    wanted = sys.argv[1:]  # case names typed after the command
    for case in sorted(p for p in CASES.iterdir() if p.is_dir()):
        if wanted and case.name not in wanted:
            continue
        wins = sum(evaluate(case) for _ in range(RUNS))
        print(f"{case.name}: {wins}/{RUNS}\n")
        with open("evals/results.txt", "a", encoding="utf-8") as out:
            out.write(f"{date.today()} {MODEL} {case.name}: {wins}/{RUNS}\n")