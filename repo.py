import os
import shutil
import stat
import subprocess
from pathlib import Path

from tools import ROOT


def git(*args: str) -> str:
    """Run a git command inside the workspace and return its output."""
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _force_remove(func, path, _exc) -> None:
    # Windows marks git's object files read-only, so rmtree needs this.
    os.chmod(path, stat.S_IWRITE)
    func(path)


def clear_workspace() -> None:
    for item in ROOT.iterdir():
        if item.is_dir():
            shutil.rmtree(item, onexc=_force_remove)
        else:
            item.unlink()


def clone(url: str) -> None:
    if any(ROOT.iterdir()):
        raise RuntimeError("workspace is not empty; call clear_workspace() first")
    git("clone", url, ".")


def new_branch(name: str) -> None:
    git("checkout", "-b", name)

def init_empty() -> None:
    git("init", "-b", "main")
    git("commit", "--allow-empty", "-m", "initial")

def install_web_check() -> None:
    shutil.copy(Path(__file__).parent / "checks" / "web_check.py", ROOT / "web_check.py")
    git("add", "-A")
    git("commit", "-m", "add web check")
    
def diff() -> str:
    git("add", "-A")  # stage everything so new files show up in the diff
    return git("diff", "--cached")


def commit(message: str) -> str:
    git("add", "-A")
    git("commit", "-m", message)
    return git("rev-parse", "--short", "HEAD")


def discard() -> None:
    git("reset", "--hard")
    git("clean", "-fd")


if __name__ == "__main__":
    src = str(Path("../throwaway").resolve())
    clear_workspace()
    clone(src)
    new_branch("devpilot/fix-add")
    (ROOT / "math_utils.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    print("DIFF:\n" + diff())
    print("commit:", commit("fix add"))
    print(git("log", "--oneline"))
    print("branches:\n" + git("branch"))