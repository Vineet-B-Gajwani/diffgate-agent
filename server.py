import queue
import threading
import uuid
from pathlib import Path
import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command
from pydantic import BaseModel
import agent as agent_mod
import graph_agent as ga
import store
from repo import clear_workspace, clone, init_empty, install_web_check, new_branch

store.init()
api = FastAPI(title="DiffGate")
api.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
RUNS: dict[str, dict] = {}
for _r in store.load_all():
    _r["config"] = {"configurable": {"thread_id": _r["id"]}}
    if _r["status"] in ("queued", "running"):
        _r["status"] = "interrupted"  # these were mid-flight; the thread died with the server
    elif _r["status"] == "waiting":
        # paused at an approval: the checkpoint holds everything needed to continue
        _snap = ga.app.get_state(_r["config"])
        _pending = [i.value for t in _snap.tasks for i in t.interrupts]
        if _pending:
            _r["interrupt"] = _pending[0]
        else:
            _r["status"] = "interrupted"
    RUNS[_r["id"]] = _r

class StartRequest(BaseModel):
    repo: str                      # a local path, a git URL, or "new"
    task: str
    test: str = "test_math.py"
    web: bool = False


class ResumeRequest(BaseModel):
    accept: bool
    note: str = ""


JOBS: "queue.Queue[str]" = queue.Queue()   # run ids waiting for the workspace
REQS: dict[str, StartRequest] = {}         # the request for each queued run


def prepare(req: StartRequest) -> tuple[str, str, str]:
    """Same setup the CLI does: fresh workspace, repo or empty project, new branch."""
    task, test = req.task, req.test
    clear_workspace()
    ga.NEW_PROJECT = req.repo == "new"
    if ga.NEW_PROJECT:
        init_empty()
        if req.web:
            install_web_check()
            test = "web_check.py"
            task += (
                "\n\nThis is a new plain HTML, CSS and JavaScript project. Use only plain HTML, CSS and JS, "
                "no frameworks or build tools. Create index.html, style.css and script.js with write_file. "
                "Link the CSS and JS from index.html, and give the page a <title>. "
                "A checker named web_check.py will verify the files. Do not create or edit any Python files."
            )
        else:
            task += (
                f"\n\nThis is a new empty project. Create the code from scratch with write_file. "
                f"Also create {test} with plain assert tests that print 'all tests passed' at the end."
            )
    else:
        repo = str(Path(req.repo).resolve()) if Path(req.repo).exists() else req.repo
        clone(repo)
    branch = "diffgate/" + uuid.uuid4().hex[:6]
    new_branch(branch)
    return task, test, branch


def drive(run: dict, graph_input) -> None:
    """Runs in a background thread: push the graph forward until it pauses or finishes."""
    run["status"] = "running"
    run["interrupt"] = None
    agent_mod.EVENT_SINK = run["log"].append
    try:
        for chunk in ga.app.stream(graph_input, run["config"], stream_mode="updates"):
            for node in chunk:
                if node != "__interrupt__":
                    run["events"].append(node)
        snap = ga.app.get_state(run["config"])
        pending = [i.value for t in snap.tasks for i in t.interrupts]
        if pending:
            run["interrupt"] = pending[0]
            run["status"] = "waiting"
        else:
            keys = ("attempts", "tests_passed", "approved", "decision")
            run["result"] = {k: snap.values.get(k) for k in keys}
            run["status"] = "done"
    except Exception as e:
        run["error"] = f"{type(e).__name__}: {e}"
        run["status"] = "error"
    finally:
        store.save(run)


def worker() -> None:
    """The only thread that starts runs, so two runs can never share the workspace."""
    while True:
        run_id = JOBS.get()
        run = RUNS[run_id]
        req = REQS.pop(run_id, None)
        if run["status"] != "queued" or req is None:
            continue
        # a run restored as "waiting" after a restart also owns the workspace
        while any(r["status"] in ("running", "waiting") for r in RUNS.values()):
            time.sleep(0.5)
        try:
            task, test, branch = prepare(req)
        except Exception as e:
            run["error"] = f"could not set up the repo: {e}"
            run["status"] = "error"
            store.save(run)
            continue
        run["branch"] = branch
        initial = {
            "task": task, "test_file": test, "original_dir": "", "attempts": 0,
            "tests_passed": False, "approved": False, "feedback": "", "decision": "",
            "plan": "", "plan_ok": False, "plan_files": [],
        }
        drive(run, initial)
        # a run that is waiting for you still owns the workspace; hold the line until it ends
        while run["status"] in ("running", "waiting"):
            time.sleep(0.5)


threading.Thread(target=worker, daemon=True).start()


@api.post("/runs")
def start_run(req: StartRequest):
    run_id = uuid.uuid4().hex[:8]
    run = {
        "id": run_id, "created": time.time(), "task": req.task, "repo": req.repo,
        "status": "queued", "events": [], "log": [], "interrupt": None, "result": None,
        "error": None, "branch": "",
        "config": {"configurable": {"thread_id": run_id}},
    }
    RUNS[run_id] = run
    REQS[run_id] = req
    store.save(run)
    JOBS.put(run_id)
    return {"run_id": run_id}


@api.get("/runs/{run_id}")
def get_run(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    position = 0
    if run["status"] == "queued":
        position = 1 + sum(
            1 for r in RUNS.values()
            if r["status"] == "queued" and (r.get("created") or 0) < (run.get("created") or 0)
        )
    out = {k: run[k] for k in ("status", "events", "log", "interrupt", "result", "error", "branch")}
    out["position"] = position
    return out

@api.get("/runs")
def list_runs():
    rows = sorted(RUNS.values(), key=lambda r: r.get("created") or 0, reverse=True)
    return [
        {k: r.get(k) for k in ("id", "task", "repo", "branch", "status", "created")}
        for r in rows
    ]

@api.post("/runs/{run_id}/abandon")
def abandon_run(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    if run["status"] not in ("queued", "waiting"):
        raise HTTPException(409, f"run is {run['status']}; only queued or waiting runs can be abandoned")
    run["status"] = "abandoned"
    store.save(run)
    return {"ok": True}


@api.delete("/runs/{run_id}")
def delete_run(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    if run["status"] in ("queued", "running", "waiting"):
        raise HTTPException(409, f"run is {run['status']}; abandon it first")
    RUNS.pop(run_id, None)
    REQS.pop(run_id, None)
    store.delete(run_id)
    try:
        ga.app.checkpointer.delete_thread(run_id)
    except Exception:
        pass  # the saved checkpoint is only cleanup
    return {"ok": True}


@api.post("/runs/reset")
def reset_runs():
    """Mark runs that are waiting for an answer as abandoned, so a new run can start."""
    n = 0
    for r in RUNS.values():
        if r["status"] == "waiting":
            r["status"] = "abandoned"
            n += 1
    return {"abandoned": n}

@api.post("/runs/{run_id}/resume")
def resume_run(run_id: str, req: ResumeRequest):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    if run["status"] != "waiting":
        raise HTTPException(409, f"run is {run['status']}, not waiting for an answer")
    answer = {"accept": req.accept, "note": req.note}
    run["status"]="running"
    threading.Thread(target=drive, args=(run, Command(resume=answer)), daemon=True).start()
    return {"ok": True}