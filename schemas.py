TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List the files and folders inside a directory of the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path relative to the workspace root. Use '.' for the root.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
       "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file in the workspace. Optionally pass line_start and line_end (1-based, inclusive) to read only part of a large file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to the workspace root."},
                    "line_start": {"type": "integer", "description": "First line to read (1-based). Optional."},
                    "line_end": {"type": "integer", "description": "Last line to read, inclusive. Optional."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file_exists",
            "description": "Check whether a file exists in the workspace. Returns 'yes' or 'no'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace root.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace exactly one occurrence of `old` with `new` in a workspace file. `old` must match the file text exactly and appear only once.Test files (test_*.py) cannot be edited.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "File path relative to the workspace root."},
                    "old": {"type": "string", "description": "Exact existing text to replace."},
                    "new": {"type": "string", "description": "Text to put in its place."},
                },
                "required": ["path", "old", "new"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create a NEW file in the workspace with the given content. Fails if the file already exists (use edit_file for existing files).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "New file path relative to the workspace root."},
                    "content": {"type": "string", "description": "Full text content of the new file."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "Run a Python file in the workspace. Returns the exit code and printed output, including error tracebacks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace root.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": "Search all files under a directory for lines containing the text. Returns file:line: text, capped at 50 matches.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text to search for."},
                    "path": {"type": "string", "description": "Directory to search, relative to the workspace root. Use '.' for everything."},
                },
                "required": ["query", "path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "repo_map",
            "description": "Outline of Python files: classes and functions with line numbers. `path` can be a directory (e.g. '.') or a single .py file. Use this first to locate code in an unfamiliar project.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory or .py file, relative to the workspace root."},
                },
                "required": ["path"],
            },
        },
    },
]
if __name__ == "__main__":
    from tools import TOOLS

    schema_names = {t["function"]["name"] for t in TOOL_SCHEMAS}
    print("schemas only:", schema_names - set(TOOLS))
    print("tools only:  ", set(TOOLS) - schema_names)