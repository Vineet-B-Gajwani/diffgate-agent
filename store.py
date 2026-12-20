import json
import sqlite3
import time

DB = "devpilot.db"
FIELDS = ("id", "created", "task", "repo", "branch", "status", "events", "log", "interrupt", "result", "error")


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(DB)


def init() -> None:
    with _conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created REAL, data TEXT)")


def save(run: dict) -> None:
    data = json.dumps({k: run.get(k) for k in FIELDS})
    with _conn() as c:
        c.execute(
            "INSERT INTO runs (id, created, data) VALUES (?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
            (run["id"], run.get("created") or time.time(), data),
        )


def load_all() -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT data FROM runs ORDER BY created").fetchall()
    return [json.loads(r[0]) for r in rows]



def delete(run_id: str) -> None:
    with _conn() as c:
        c.execute("DELETE FROM runs WHERE id = ?", (run_id,))