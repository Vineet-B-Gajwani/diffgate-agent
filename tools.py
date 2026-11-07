from pathlib import Path
ROOT = Path("workspace").resolve()
def safe_path(path: str) -> Path:
    """Turn a user/model-supplied path into a real path inside ROOT, or raise."""
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT):
        raise PermissionError(f"'{path}' is outside the workspace")
    return full


def list_dir(path: str) -> str:
    """Return the names of files and folders in `path`, one per line."""
    entries = sorted(p.name for p in safe_path(path).iterdir())
    return "\n".join(entries)


def read_file(path: str) -> str:
    """Return the full text content of a file."""
    return safe_path(path).read_text(encoding="utf-8")


def file_exists(path: str) -> str:
    """Return "yes" if the file exists, otherwise "no"."""
    return "yes" if safe_path(path).exists() else "no"


def edit_file(path: str, old: str, new: str) -> str:
    """Replace exactly one occurrence of `old` with `new` in a file."""
    p = safe_path(path)
    text = p.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        return "Error: the text to replace was not found"
    if count > 1:
        return f"Error: the text appears {count} times; include more surrounding context"
    p.write_text(text.replace(old, new), encoding="utf-8")
    return "OK: file edited"

TOOLS={
    "list_dir": list_dir,
    "read_file": read_file,
    "file_exists": file_exists,
    "edit_file": edit_file,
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
        return f"Error: bad arguments for '{name}': {e}"
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"

if __name__ == "__main__":
    print(run_tool("list_dir", {"path": "."}))
    print(run_tool("read_file", {"path": "hello.py"}))
    print(run_tool("edit_file", {"path": "hello.py", "old": "hello", "new": "world"}))
    print(run_tool("read_file", {"path": "hello.py"}))
    print(run_tool("edit_file", {"path": "hello.py", "old": "zzz", "new": "x"}))
    print(run_tool("read_file", {"path": "../tools.py"}))      # escape attempt
    print(run_tool("read_file", {"path": "C:\\Windows\\win.ini"}))  # absolute path
    print(run_tool("read_file", {"path": "."}))                # folder mystery from last time