import ast
import uuid
import inspect
from pathlib import Path
import subprocess
import sys
ROOT = Path("workspace").resolve()
MAX_MATCHES = 50
def safe_path(path: str) -> Path:
    """Turn a user/model-supplied path into a real path inside ROOT, or raise."""
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT):
        raise PermissionError(f"'{path}' is outside the workspace")
    if ".git" in full.relative_to(ROOT).parts:
        raise PermissionError("the .git folder is off limits")
    return full


def list_dir(path: str) -> str:
    """Return the names of files and folders in `path`, one per line."""
    entries = sorted(p.name for p in safe_path(path).iterdir() if p.name != ".git")
    return "\n".join(entries)


def read_file(path: str, line_start: int = 1, line_end: int = 0) -> str:
    """Return a file's text. Optionally only lines line_start..line_end (1-based, inclusive)."""
    text = safe_path(path).read_text(encoding="utf-8")
    if line_start == 1 and line_end == 0:
        return text
    lines = text.splitlines()
    end = line_end or len(lines)
    return "\n".join(lines[line_start - 1:end])


def file_exists(path: str) -> str:
    """Return "yes" if the file exists, otherwise "no"."""
    return "yes" if safe_path(path).exists() else "no"


def edit_file(path: str, old: str, new: str) -> str:
    """Replace exactly one occurrence of `old` with `new` in a file."""
    p = safe_path(path)
    if p.name.startswith("test_"):
        return "Error: test files are read-only. Fix the code under test, not the test."
    text = p.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        return "Error: the text to replace was not found"
    if count > 1:
        return f"Error: the text appears {count} times; include more surrounding context"
    p.write_text(text.replace(old, new), encoding="utf-8")
    return "OK: file edited"

def write_file(path: str, content: str) -> str:
    """Create a new file. Refuses to overwrite an existing one."""
    p = safe_path(path)
    if p.exists():
        return "Error: file already exists. Use edit_file to change it."
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"OK: created {path}"

def grep(query: str, path: str) -> str:
    """Return lines containing `query' in files under `path`, as file:line: text."""
    matches = []
    for f in sorted(safe_path(path).rglob("*")):
        if not f.is_file() or ".git" in f.relative_to(ROOT).parts:
            continue
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue  # skip binary files
        for n, line in enumerate(lines, start=1):
            if query in line:
                matches.append(f"{f.relative_to(ROOT).as_posix()}:{n}: {line.strip()}")
                if len(matches) >= MAX_MATCHES:
                    return "\n".join(matches) + "\n...truncated"
    return "\n".join(matches) or "No matches"

def repo_map(path: str) -> str:
    """Outline of Python files: classes and functions with line numbers. `path` may be a directory or one .py file."""
    target = safe_path(path)
    files = [target] if target.is_file() else sorted(
        f for f in target.rglob("*.py") if ".git" not in f.relative_to(ROOT).parts
    )
    out = []
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            out.append(f"{rel}  (could not parse)")
            continue
        out.append(rel)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = ", ".join(a.arg for a in node.args.args)
                out.append(f"  def {node.name}({params})  [line {node.lineno}]")
            elif isinstance(node, ast.ClassDef):
                out.append(f"  class {node.name}  [line {node.lineno}]")
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        params = ", ".join(a.arg for a in sub.args.args)
                        out.append(f"    def {sub.name}({params})  [line {sub.lineno}]")
    return "\n".join(out[:300]) or f"No Python files found under '{path}'. Pass a directory such as '.'"

def run_python(path: str) -> str:
    """Run a Python file in a locked-down Docker container and return its exit code and output."""
    p = safe_path(path)
    rel = p.relative_to(ROOT).as_posix()
    name = f"devpilot-{uuid.uuid4().hex[:8]}"
    cmd = [
        "docker", "run", "--rm",
        "--name", name,
        "--network", "none",
        "--memory", "256m",
        "--cpus", "0.5",
        "--pids-limit", "64",
        "--user", "1000:1000",
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "-v", f"{ROOT}:/workspace",
        "-w", "/workspace",
        "python:3.12-slim",
        "python", rel,
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        if "error during connect" in result.stderr:
            return "Error: the sandbox (Docker) is not available. Do not retry; tell the user."
        return "Error: the program ran longer than 20 seconds and was stopped"
    output = result.stdout + result.stderr
    return f"exit code {result.returncode}\n{output[:2000]}"   

TOOLS={
    "list_dir": list_dir,
    "read_file": read_file,
    "file_exists": file_exists,
    "edit_file": edit_file,
    "write_file": write_file,
    "run_python": run_python,
    "grep": grep,
    "repo_map": repo_map,
} 

def run_tool(name: str, args: dict) -> str:
    if name not in TOOLS:
        return f"Error: unknown tool '{name}'. Available tools: {', '.join(TOOLS)}"
    try:
        return TOOLS[name](**args)
    except FileNotFoundError:
        return f"Error: file or folder not found. Arguments were: {args}"
    except PermissionError as e:
        return f"Error: {e}"
    except TypeError as e:
        sig = inspect.signature(TOOLS[name])
        return f"Error: bad arguments for '{name}': {e}. Expected parameters: {sig}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"

if __name__ == "__main__":
    print(run_tool("list_dir", {"path": "."}))
    print(run_tool("read_file", {"path": "C:\\Windows\\win.ini"}))  # absolute path
    print(run_tool("run_python", {"path": "hello.py"}))
    

    



