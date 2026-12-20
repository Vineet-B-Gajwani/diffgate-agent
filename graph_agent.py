import difflib
import json
import os
from pathlib import Path
from typing import TypedDict
import openai
from langgraph.graph import END, START, StateGraph
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command, interrupt
from openai import BadRequestError
from pydantic import BaseModel

from agent import MODEL, client,emit, run_agent
from github import create_repo,open_pr, push_branch
from repo import clear_workspace, clone, commit, diff, discard, git, init_empty,install_web_check, new_branch
from tools import ROOT, run_tool, safe_path

MAX_ATTEMPTS = 3
NEW_PROJECT= False

REVIEW_PROMPT = """You are a strict code reviewer. You get a task and a diff of the changes made to satisfy it.
Reply with JSON only: {"approve": true or false, "reason": "one or two sentences"}. You have no tools; never call a tool.
Reject if the change: special-cases inputs, hardcodes values to make tests pass, edits things unrelated to the task,
or does not match the intent of the task (for example, 'fix addition' must leave addition as real addition).
If the tests seem to demand behaviour that contradicts the task, reject and say the tests may be wrong."""

PLAN_PROMPT = """You are a software planner. You get a task and an outline of the repository.
Reply with JSON only: {"files_to_change": ["file.py"], "steps": ["short step", "..."], "risk": "one sentence"}. You have no tools; never call a tool.
Use at most 4 steps. Only list files that appear in the outline, unless the repository is empty or the task asks for new files; then list the new files to create. Do not write code.
Plan only what the task asks for. Do not add type hints, docstrings, validation or refactors unless the task asks for them."""


class Plan(BaseModel):
    files_to_change: list[str]
    steps: list[str]
    risk: str

class Verdict(BaseModel):
    approve: bool
    reason: str


class State(TypedDict):
    task: str
    test_file: str
    original_dir: str
    attempts: int
    tests_passed: bool
    approved: bool
    feedback: str
    decision: str
    plan: str
    plan_ok: bool
    plan_files: list[str]

def workspace_diff(original_dir: str) -> str:
    return diff() or "(no changes)"

def changed_files(original_dir: str) -> list[str]:
    git("add", "-A")
    return git("diff", "--cached", "--name-only").splitlines()

def chat_json(system: str, user: str) -> str:
    """One JSON-only model call. gpt-oss sometimes tries to call a tool anyway and Groq answers 400; retry."""
    nudge = ""
    for _ in range(3):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": system + nudge},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )
            return response.choices[0].message.content
        except BadRequestError:
            nudge = "\n\nReply with the JSON object only. You have no tools. Never call a tool."
    return "{}"  # fails validation below, which the callers already handle


def planner(state: State) -> dict:
    outline = run_tool("repo_map", {"path": "."})
    files = run_tool("list_dir", {"path": "."})
    content = chat_json(PLAN_PROMPT, f"TASK:\n{state['task']}\n\nFILES:\n{files}\n\nOUTLINE:\n{outline}")
    files: list[str] = []
    try:
        p = Plan.model_validate_json(content)
        missing = [f for f in p.files_to_change if not safe_path(f).is_file()]
        if missing and not NEW_PROJECT:
            raise ValueError(f"plan lists files that do not exist: {missing}")
        text = (
            f"Files to change: {', '.join(p.files_to_change)}\n"
            + "\n".join(f"{i}. {s}" for i, s in enumerate(p.steps, 1))
            + f"\nRisk: {p.risk}"
        )
        files = p.files_to_change
    except Exception as e:
        text = ""
        print(f"--- planner output could not be parsed: {e} ---")
    print(f"--- plan ---\n{text}\n------------")
    return {"plan": text, "plan_files":files}

def approve_plan(state: State) -> dict:
    answer = interrupt({"kind": "plan", "plan": state["plan"] or "(no plan was produced)"})
    if answer["accept"]:
        return {"plan_ok": True}
    return {"plan_ok": False, "task": state["task"] + f"\n\nThe human wants this changed about the plan: {answer['note']}"}


def route_after_plan(state: State) -> str:
    return "implement" if state["plan_ok"] else "replan"

def implement(state: State) -> dict:
    task = state["task"]
    if state["plan"]:
        task += f"\n\nPlan to follow:\n{state['plan']}"
    if state["feedback"]:
        task += f"\n\nYour previous attempt was not accepted:\n{state['feedback']}\nTry again."
    print(f"--- implement (attempt {state['attempts'] + 1}) ---")
    emit("stage", f"implement: attempt {state['attempts'] + 1}")
    run_agent(task)
    return {"attempts": state["attempts"] + 1}


def test(state: State) -> dict:
    out = run_tool("run_python", {"path": state["test_file"]})
    passed = out.startswith("exit code 0")
    print(f"--- test -> {'PASS' if passed else 'FAIL'} ---")
    emit("pass" if passed else "fail", f"tests {'passed' if passed else 'failed'} in sandbox")
    extra = [f for f in changed_files(state["original_dir"]) if state["plan_files"] and not NEW_PROJECT and f not in state["plan_files"]]
    if passed and extra:
        print(f"--- plan violation: changed files not in the plan: {extra} ---")
        return {"tests_passed": False, "feedback": f"You changed files that are not in the plan: {extra}. Revert them and stay within the plan."}
    return {"tests_passed": passed, "feedback": "" if passed else f"Tests failed:\n{out}"}


def review(state: State) -> dict:
    diff = workspace_diff(state["original_dir"])
    content = chat_json(REVIEW_PROMPT, f"TASK:\n{state['task']}\n\nDIFF:\n{diff}")
    try:
        verdict = Verdict.model_validate_json(content)
    except Exception as e:
        verdict = Verdict(approve=False, reason=f"Reviewer output could not be parsed: {e}")
    print(f"--- review -> {'APPROVE' if verdict.approve else 'REJECT'}: {verdict.reason} ---")
    emit("pass" if verdict.approve else "fail", f"reviewer {'approved' if verdict.approve else 'rejected'}: {verdict.reason}")
    return {"approved": verdict.approve, "feedback": "" if verdict.approve else f"Reviewer rejected: {verdict.reason}"}

def human(state: State) -> dict:
    answer = interrupt({
        "diff": workspace_diff(state["original_dir"]),
        "tests_passed": state["tests_passed"],
        "approved": state["approved"],
        "feedback": state["feedback"],
        "attempts": state["attempts"],
    })
    if answer["accept"]:
        if diff():
            sha = commit(f"DevPilot: {state['task'][:60]}")
            print(f"--- committed {sha} ---")
        return {"decision": "accepted"}
    discard()
    print("--- changes discarded ---")
    return {
        "decision": "rejected",
        "feedback": f"The human reviewer rejected the change: {answer['note']}",
        "attempts": 0,
        "tests_passed": False,
        "approved": False,
    }

def route_after_test(state: State) -> str:
    if state["tests_passed"]:
        return "review"
    return "human" if state["attempts"] >= MAX_ATTEMPTS else "retry"


def route_after_review(state: State) -> str:
    if state["approved"]:
        return "human"
    return "human" if state["attempts"] >= MAX_ATTEMPTS else "retry"


def route_after_human(state: State) -> str:
    return "done" if state["decision"] == "accepted" else "retry"


graph = StateGraph(State)
graph.add_node("implement", implement)
graph.add_node("test", test)
graph.add_node("review", review)
graph.add_node("human", human)
graph.add_node("planner", planner)
graph.add_edge(START, "planner")
graph.add_node("approve_plan", approve_plan)
graph.add_edge("planner", "approve_plan")
graph.add_conditional_edges("approve_plan", route_after_plan, {"implement": "implement", "replan": "planner"})
graph.add_edge("implement", "test")
graph.add_conditional_edges("test", route_after_test, {"review": "review", "human": "human", "retry": "implement"})
graph.add_conditional_edges("review", route_after_review, {"human": "human", "retry": "implement"})
graph.add_conditional_edges("human", route_after_human, {"done": END, "retry": "implement"})
_conn = sqlite3.connect("checkpoints.db", check_same_thread=False)
app = graph.compile(checkpointer=SqliteSaver(_conn))


if __name__ == "__main__":
    import argparse
    import uuid

    parser = argparse.ArgumentParser()
    parser.add_argument("repo", help="path or URL of the repo to work on")
    parser.add_argument("task", help="what you want done")
    parser.add_argument("--test", default="test_math.py", help="test file to run")
    parser.add_argument("--pr", action="store_true", help="after accepting, push the branch and open a pull request")
    parser.add_argument("--web", action="store_true", help="plain HTML/CSS/JS project: use the web checker as the test")
    parser.add_argument("--create-repo", metavar="NAME", help="with 'new': create a private GitHub repo with this name, push, and open a PR")
    args = parser.parse_args()
    if args.create_repo and args.repo != "new":
        parser.error("--create-repo only works with the 'new' mode")

    repo = args.repo
    if Path(repo).exists():
        repo = str(Path(repo).resolve())

    import subprocess

    is_new = args.repo == "new" and not Path("new").exists()
    task = args.task
    clear_workspace()
    if is_new:
        NEW_PROJECT = True
        init_empty()
        if args.web:
            install_web_check()
            args.test = "web_check.py"
            task += (
                "\n\nThis is a new plain HTML, CSS and JavaScript project. Use only plain HTML, CSS and JS, no frameworks or build tools. "
                "Create index.html, style.css and script.js with write_file. Link the CSS and JS from index.html, and give the page a <title>. "
                "A checker named web_check.py will verify the files. Do not create or edit any Python files."
            )
        else:
            task += (
                f"\n\nThis is a new empty project. Create the code from scratch with write_file. "
                f"Also create {args.test} with plain assert tests that print 'all tests passed' at the end."
            )
    else:
        if (Path(repo) / ".git").exists():
            dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout.strip()
            if dirty:
                print("WARNING: that repo has uncommitted changes. DevPilot only sees committed files.")
        clone(repo)
    branch = "devpilot/" + uuid.uuid4().hex[:6]
    new_branch(branch)
    print(f"working on branch {branch}")

    config = {"configurable": {"thread_id": uuid.uuid4().hex}}
    result = app.invoke({
        "task": task,
        "test_file": args.test,
        "original_dir": "",
        "attempts": 0,
        "tests_passed": False,
        "approved": False,
        "feedback": "",
        "decision": "",
        "plan": "",
        "plan_ok": False,
        "plan_files": [],
    }, config)

    while "__interrupt__" in result:
        info = result["__interrupt__"][0].value
        if info.get("kind") == "plan":
            print("\n========== PLAN REVIEW ==========")
            print(info["plan"])
            if input("\nApprove this plan? [y/n]: ").strip().lower() == "y":
                resume = {"accept": True, "note": ""}
            else:
                resume = {"accept": False, "note": input("What should change in the plan? ")}
            result = app.invoke(Command(resume=resume), config)
            continue
        print("\n========== HUMAN REVIEW ==========")
        print(f"tests passed: {info['tests_passed']} | reviewer approved: {info['approved']} | attempts: {info['attempts']}")
        if info["feedback"]:
            print("feedback:", info["feedback"][:300])
        print("\nDIFF:\n" + info["diff"])
        answer = input("\nAccept these changes? [y/n]: ").strip().lower()
        if answer == "y":
            resume = {"accept": True, "note": ""}
        else:
            resume = {"accept": False, "note": input("What should change? ")}
        result = app.invoke(Command(resume=resume), config)

    print("final:", {k: result[k] for k in ("attempts", "tests_passed", "approved", "decision")})
    print(f"branch: {branch} (inside workspace/)")

    if (args.pr or args.create_repo) and result["decision"] == "accepted":
        target, token = None, None
        if args.create_repo:
            target = create_repo(args.create_repo)
            token = os.environ["GITHUB_ADMIN_TOKEN"]
            print("created repo:", target)
        push_branch(branch, target, token, include_main=bool(args.create_repo))
        body = f"Automated change by DevPilot.\n\nTask: {task}\n\nTests passed: {result['tests_passed']}\nReviewer approved: {result['approved']}"
        print("pull request:", open_pr(branch, f"DevPilot: {task[:60]}", body, target, token))