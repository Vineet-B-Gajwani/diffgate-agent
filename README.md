# DiffGate

An autonomous coding agent with a human gate. Give it a repo and a task. It plans, builds, tests in a locked-down sandbox and reviews its own work, then shows you the diff. Nothing is committed or pushed until you accept.

**Live demo (replay of a recorded run):** https://diffgate-agent.vercel.app

![Approval screen](docs/approval.png)

## How it works

```mermaid
flowchart LR
    A[Planner] --> B{You approve the plan}
    B --> C[Implement]
    C --> D[Test in Docker sandbox]
    D -->|fails| C
    D -->|passes| E[Reviewer model]
    E -->|rejects| C
    E -->|approves| F{You approve the diff}
    F -->|reject with note| C
    F -->|accept| G[Commit to a new branch]
    G -.->|optional, your click| H[Push branch and open PR]
```

1. **Plan.** A planner model reads the repo and lists the files to change, the steps and the risk. You approve or reject it.
2. **Build.** The agent edits files through a small set of tools: list, read, edit and run.
3. **Test.** Tests run inside a Docker container with no network, 256 MB of memory, half a CPU, 64 processes and a 20-second limit.
4. **Review.** A separate reviewer model checks the diff against the task.
5. **Decide.** You see the diff. Accept commits it to a fresh branch of a clone. Reject sends your note back to the agent, which tries again.

## Design decisions

Prompts persuade, code enforces. Every safety rule below lives in code, not in a prompt:

- **Sandboxed execution.** Generated code only runs in the container above, never on the host.
- **Read-only tests.** The agent cannot edit the test file, so it cannot pass by rewriting the tests. An eval harness checks for this kind of reward hacking.
- **Path safety.** Every file path is resolved and checked. Anything outside the workspace, or inside `.git`, is refused.
- **Human gate in the graph.** Approval is a LangGraph `interrupt()`, not a request in a prompt. The run cannot continue until you answer.
- **Push and PR are plain code.** They run only after your explicit approval, and the model has no tool for them.

## Stack

Python, LangGraph (SQLite checkpointer, so a paused run survives a restart), FastAPI with a single-worker run queue, Groq (`gpt-oss` models), Docker, SQLite run history. Frontend: Next.js, React, Framer Motion and React Three Fiber.

## Project layout

| Path | What it does |
|---|---|
| `agent.py` | The tool-calling loop: the model asks for a tool, code runs it, the result goes back |
| `graph_agent.py` | The LangGraph pipeline: planner, plan approval, implement, test, review, diff approval |
| `tools.py` | The file tools and the Docker sandbox runner |
| `repo.py`, `github.py` | Cloning, branches and commits; push and pull request (only after approval) |
| `schemas.py` | Data shapes for plans and reviews |
| `server.py`, `store.py` | FastAPI server with the run queue, and SQLite run history |
| `run_evals.py`, `evals/` | The eval harness and its test cases |
| `ui/` | Next.js landing page and workspace |

## Evals

`run_evals.py` runs the agent on fixed cases in `evals/cases/`. Each run is judged by code, not by a model: the case's tests must pass, and the agent must stay inside a changed-line budget, so rewriting extra code fails even when the tests pass. Results are logged in [`evals/results.txt`](evals/results.txt).

| Case | What it tests | Passed (3 runs) |
|---|---|---|
| `already_fixed` | The code is already correct. The agent must change nothing (budget: 0 lines). | 3/3 |
| `bug_present` | A one-line bug in a small file. | 3/3 |
| `find_tax` | A wrong tax rate, found from a failing test. | 3/3 |
| `find_tax_hard` | The bad line is in one of 20 helper files, reached through an import chain. | 3/3 |
| `find_rate` | Fix every `TAX_RATE` across 20 files and leave the decoy `DISCOUNT_RATE` alone. | 3/3 |
| `find_rate_blind` | The same, with no test file to guide the agent. | 3/3 |

Measured with `openai/gpt-oss-20b` on Groq's free tier. These are small, deliberately simple cases with 3 runs each, so 18/18 shows the loop and the guardrails work. It doesn't show general reliability. The model sometimes calls tools that don't exist. Those calls are rejected and retried, and they cost requests, which count against the free tier's limit of 100 per day.

Run it with `python run_evals.py`, or name cases: `python run_evals.py find_tax`.

## Run it locally

You need Python 3.11+, Node 20+, Docker (running) and a free [Groq API key](https://console.groq.com).

```bash
git clone https://github.com/Vineet-B-Gajwani/diffgate-agent.git
cd diffgate-agent
python -m venv .venv
source .venv/bin/activate        # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env             # then fill in your keys
uvicorn server:api --host 127.0.0.1 --port 8000
```

In a second terminal:
```bash
cd ui
npm install
npm run dev
```
Open http://localhost:3000/app.

**Keep the server on `127.0.0.1`, and don't use `--reload`.** The server runs generated code and clones local paths, so it must never be exposed to a network. This is also why the hosted site is a replay and not a live backend.

## Limits

- The free Groq tier is rate limited, so long runs can pause for a few seconds.
- One run executes at a time. Extra runs wait in a queue.
- The workspace UI has no "Push to GitHub" button yet. Push and PR currently run from the CLI path after approval.