"use client";

import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import Logo from "../components/Logo";
import { DEMO_BUILD, DEMO_BUILD_END, DEMO_DIFF, DEMO_DONE_EVENTS, DEMO_LOG_PLAN, DEMO_PLAN, DEMO_RESULT } from "./demo";

const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
const STAGES = [
  { id: "planner", label: "Plan" },
  { id: "approve_plan", label: "Approve plan" },
  { id: "implement", label: "Build" },
  { id: "test", label: "Test" },
  { id: "review", label: "Review" },
  { id: "human", label: "Approve diff" },
];

const EXAMPLES: { label: string; mode: "repo" | "new"; web: boolean; test: string; text: string }[] = [
  { label: "Fix failing tests", mode: "repo", web: false, test: "test_math.py", text: "The tests in test_math.py fail. Find the bug and fix it." },
  { label: "Add a function", mode: "repo", web: false, test: "test_math.py", text: "Add a function multiply(a, b) to math_utils.py and keep the existing tests passing." },
  { label: "New: calculator", mode: "new", web: false, test: "test_calc.py", text: "Build calc.py with add, subtract, multiply and divide. Divide by zero must raise ValueError." },
  { label: "New: portfolio page", mode: "new", web: true, test: "web_check.py", text: "Build a personal portfolio page with a hero, about, projects and contact section. Dark theme with a light/dark toggle button in script.js." },
];

type Interrupt = {
  kind?: string;
  plan?: string;
  diff?: string;
  tests_passed?: boolean;
  approved?: boolean;
  feedback?: string;
  attempts?: number;
};

type Run = {
  status: "queued" | "running" | "waiting" | "done" | "error" | "abandoned" | "interrupted";
  position?: number;
  events: string[];
  interrupt: Interrupt | null;
  result: Record<string, unknown> | null;
  error: string | null;
  branch: string;
  log: { t: string; kind: string; text: string }[];
};

type Row = { kind: "add" | "del" | "ctx" | "hunk"; text: string; o?: number; n?: number };
type FileDiff = { name: string; added: number; removed: number; isNew: boolean; rows: Row[] };

function parseDiff(text: string): FileDiff[] {
  const files: FileDiff[] = [];
  let cur: FileDiff | undefined;
  let inHunk = false;
  let o = 0;
  let n = 0;
  for (const line of text.split("\n")) {
    if (line.startsWith("diff --git")) {
      const m = line.match(/ b\/(.+)$/);
      cur = { name: m ? m[1] : line, added: 0, removed: 0, isNew: false, rows: [] };
      files.push(cur);
      inHunk = false;
      continue;
    }
    if (!cur) continue;
    const h = line.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/);
    if (h) {
      o = Number(h[1]);
      n = Number(h[2]);
      inHunk = true;
      cur.rows.push({ kind: "hunk", text: line });
      continue;
    }
    if (!inHunk) {
      if (line.startsWith("new file")) cur.isNew = true;
      continue;
    }
    if (line.startsWith("+")) {
      cur.rows.push({ kind: "add", text: line.slice(1), n });
      n++;
      cur.added++;
    } else if (line.startsWith("-")) {
      cur.rows.push({ kind: "del", text: line.slice(1), o });
      o++;
      cur.removed++;
    } else if (line.startsWith(" ")) {
      cur.rows.push({ kind: "ctx", text: line.slice(1), o, n });
      o++;
      n++;
    }
  }
  return files;
}

function DiffView({ text }: { text: string }) {
  const files = parseDiff(text);
  const [shut, setShut] = useState<Record<string, boolean>>({});
  if (!files.length) return <pre>{text || "(no changes)"}</pre>;
  return (
    <div>
      {files.map((f) => (
        <div key={f.name} className="file">
          <div className="file-head clickable" onClick={() => setShut((s) => ({ ...s, [f.name]: !s[f.name] }))}>
            <span>
              {shut[f.name] ? "▸" : "▾"} {f.name} {f.isNew && <em className="newtag">new</em>}
            </span>
            <span>
              <b className="add">+{f.added}</b> <b className="del">−{f.removed}</b>
            </span>
          </div>
          <div className="code" style={{ display: shut[f.name] ? "none" : undefined }}>
            {f.rows.map((r, i) => (
              <div key={i} className={`ln ${r.kind}`}>
                <span className="no">{r.o ?? ""}</span>
                <span className="no">{r.n ?? ""}</span>
                <span className="tx">
                  {r.kind === "add" ? "+ " : r.kind === "del" ? "− " : r.kind === "ctx" ? "  " : ""}
                  {r.text || " "}
                </span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function PlanView({ text }: { text: string }) {
  const lines = text.split("\n").filter(Boolean);
  const files = (lines.find((l) => l.startsWith("Files to change:")) ?? "")
    .replace("Files to change:", "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const steps = lines.filter((l) => /^\d+\.\s/.test(l)).map((l) => l.replace(/^\d+\.\s/, ""));
  const risk = (lines.find((l) => l.startsWith("Risk:")) ?? "").replace("Risk:", "").trim();
  if (!files.length && !steps.length) return <pre>{text}</pre>;
  return (
    <div>
      <div className="chips">
        {files.map((f) => (
          <span key={f} className="filechip">
            {f}
          </span>
        ))}
      </div>
      <ol className="plan-steps">
        {steps.map((s, i) => (
          <li key={i}>{s}</li>
        ))}
      </ol>
      {risk && <div className="risk">⚠ {risk}</div>}
    </div>
  );
}

function stageStates(run: Run | null) {
  const states: Record<string, "done" | "active" | "todo"> = {};
  STAGES.forEach((s) => (states[s.id] = "todo"));
  if (!run) return states;
  const seen = new Set(run.events);
  STAGES.forEach((s) => {
    if (seen.has(s.id)) states[s.id] = "done";
  });
  let active: string | undefined;
  if (run.status === "waiting") {
    active = run.interrupt?.kind === "plan" ? "approve_plan" : "human";
  } else if (run.status === "running") {
    const last = run.events[run.events.length - 1];
    const i = STAGES.findIndex((s) => s.id === last);
    active = i < 0 ? "planner" : i === STAGES.length - 1 ? "implement" : STAGES[i + 1].id;
  }
  if (active) states[active] = "active";
  if (run.status === "done") STAGES.forEach((s) => (states[s.id] = "done"));
  return states;
}

export default function Workspace() {
  const [mode, setMode] = useState<"repo" | "new">("repo");
  const [repo, setRepo] = useState("../throwaway");
  const [task, setTask] = useState("The tests in test_math.py fail. Find the bug and fix it.");
  const [test, setTest] = useState("test_math.py");
  const [web, setWeb] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState("");
  const [onlyKey, setOnlyKey] = useState(false);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const later = (ms: number, fn: () => void) => {
    timers.current.push(setTimeout(fn, ms));
  };
  const clearTimers = () => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  };

  useEffect(() => {
    if (!DEMO) return;
    document.body.classList.add("is-demo");
    return () => {
      document.body.classList.remove("is-demo");
      clearTimers();
    };
  }, []);

  function playDemo(part: "plan" | "build" | "finish") {
    clearTimers();
    const patch = (p: Partial<Run>) => setRun((r) => (r ? { ...r, ...p } : r));
    if (part === "plan") {
      setRun({ status: "running", events: [], interrupt: null, result: null, error: null, branch: "diffgate/demo", log: [] });
      later(900, () => setRun((r) => (r ? { ...r, events: ["planner"], log: [...r.log, DEMO_LOG_PLAN] } : r)));
      later(1800, () => patch({ status: "waiting", interrupt: { kind: "plan", plan: DEMO_PLAN } }));
    } else if (part === "build") {
      patch({ status: "running", interrupt: null });
      DEMO_BUILD.forEach((s) =>
        later(s.at, () =>
          setRun((r) => (r ? { ...r, events: s.events ?? r.events, log: s.line ? [...r.log, s.line] : r.log } : r)),
        ),
      );
      later(DEMO_BUILD_END, () =>
        patch({ status: "waiting", interrupt: { kind: "diff", diff: DEMO_DIFF, tests_passed: true, approved: true, attempts: 1 } }),
      );
    } else {
      patch({ status: "running", interrupt: null });
      later(900, () => patch({ status: "done", events: DEMO_DONE_EVENTS, result: DEMO_RESULT }));
    }
  }
    const logRef = useRef<HTMLDivElement>(null);
  const [history, setHistory] = useState<
    { id: string; task: string; repo: string; status: string; branch: string; created: number }[]
  >([]);

  async function loadHistory() {
    if (DEMO) return;
    try {
      const r = await fetch(`${API}/runs`);
      if (r.ok) setHistory(await r.json());
    } catch {}
  }

  useEffect(() => {
    loadHistory();
  }, [runId, run?.status]);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight });
  }, [run?.log?.length]);

  useEffect(() => {
    if (!runId) return;
    if (DEMO) return;
    let stop = false;
    const tick = async () => {
      try {
        const r = await fetch(`${API}/runs/${runId}`);
        if (r.ok && !stop) setRun(await r.json());
      } catch {
        if (!stop) setMsg("Cannot reach the server. Is uvicorn running on port 8000?");
      }
    };
    tick();
    const t = setInterval(tick, 1500);
    return () => {
      stop = true;
      clearInterval(t);
    };
  }, [runId]);

  async function start() {
    if (DEMO) {
      setMsg("");
      setRunId("demo");
      playDemo("plan");
      return;
    }
    setMsg("");
    setRun(null);
    try {
      const r = await fetch(`${API}/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo: mode === "new" ? "new" : repo, task, test: web && mode === "new" ? "web_check.py" : test, web: mode === "new" && web }),
      });
      const data = await r.json();
      if (!r.ok) {
        setMsg(`${r.status}: ${data.detail}`);
        return;
      }
      setRunId(data.run_id);
    } catch {
      setMsg("Cannot reach the server. Is uvicorn running on port 8000?");
    }
  }

  async function answer(accept: boolean) {
    if (DEMO) {
      if (!accept) {
        setMsg("Reject is turned off in the demo. Press Accept to continue.");
        return;
      }
      setMsg("");
      playDemo(run?.interrupt?.kind === "plan" ? "build" : "finish");
      return;
    }
    if (!runId) return;
    await fetch(`${API}/runs/${runId}/resume`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ accept, note }),
    });
    setNote("");
    setRun((r) => (r ? { ...r, status: "running", interrupt: null } : r));
  }

    async function abandon() {
    if (DEMO) {
      clearTimers();
      setRun((r) => (r ? { ...r, status: "abandoned" } : r));
      return;
    }
    if (!runId) return;
    const r = await fetch(`${API}/runs/${runId}/abandon`, { method: "POST" });
    if (!r.ok) setMsg((await r.json()).detail ?? "Could not abandon this run.");
    loadHistory();
  }

  async function removeRun(id: string) {
    const r = await fetch(`${API}/runs/${id}`, { method: "DELETE" });
    if (!r.ok) {
      setMsg((await r.json()).detail ?? "Could not delete this run.");
      return;
    }
    if (id === runId) {
      setRunId(null);
      setRun(null);
    }
    loadHistory();
  }

  async function clearStuck() {
    const r = await fetch(`${API}/runs/reset`, { method: "POST" });
    const data = await r.json();
    setMsg(`Cleared ${data.abandoned} waiting run(s).`);
  }

  const active = !!run && (run.status === "running" || run.status === "waiting");
  const irq = run?.interrupt;
  const states = stageStates(run);
  const doneCount = STAGES.filter((s) => states[s.id] === "done").length;
  const waiting = run?.status === "waiting" && !!irq;
  const isPlan = irq?.kind === "plan";

  return (
    <main className="app">
      <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="composer">
        <div className="seg">
          <button className={mode === "repo" ? "on" : ""} onClick={() => setMode("repo")}>
            Existing repo
          </button>
          <button className={mode === "new" ? "on" : ""} onClick={() => setMode("new")}>
            New project
          </button>
        </div>

        <textarea
          className="prompt"
          value={task}
          onChange={(e) => setTask(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) start();
          }}

          placeholder={DEMO ? "Demo replay: press Queue to watch a recorded run" : "What should DiffGate build or fix?"}
        />

        <div className="examples">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              className="example"
              onClick={() => {
                setMode(ex.mode);
                setTask(ex.text);
                setTest(ex.test);
                setWeb(ex.web);
              }}
            >
              {ex.label}
            </button>
          ))}
        </div>
        <div className="controls">
          {mode === "repo" ? (
            <label className="pillfield">
              <span>repo</span>
              <input type="text" value={repo} onChange={(e) => setRepo(e.target.value)} />
            </label>
          ) : (
            <label className="switch">
              <input type="checkbox" checked={web} onChange={(e) => setWeb(e.target.checked)} />
              <i /> Web project (HTML · CSS · JS)
            </label>
          )}
          {!(mode === "new" && web) && (
            <label className="pillfield">
              <span>test</span>
              <input type="text" value={test} onChange={(e) => setTest(e.target.value)} />
            </label>
          )}
          <div className="spacer" />
          
          <button className="run" onClick={start}>
            {active || run?.status === "queued" ? "Queue →" : "Run →"}
          </button>
        </div>
        {msg && <div className="msg">{msg}</div>}
      </motion.div>

      {run && (
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="pipeline">
          {STAGES.map((s, i) => (
            <div key={s.id} className={`stage ${states[s.id]}`}>
              <div className="node">{states[s.id] === "done" ? "✓" : i + 1}</div>
              <span>{s.label}</span>
            </div>
          ))}
          <div className="pipe-meta">
            <span className={`badge ${run.status}`}>{run.status}</span>
            {(run.status === "waiting" || run.status === "queued") && (
              <button className="chipbtn" style={{ marginLeft: 0 }} onClick={abandon}>
                Abandon
              </button>
            )}
            {run.status === "queued" ? (
              <span className="meta">position {run.position} in queue</span>
            ) : (
              <span className="meta">{run.branch}</span>
            )}
          </div>
        </motion.div>
      )}

      {run && (
        <div className="progress">
          <i style={{ width: `${(doneCount / STAGES.length) * 100}%` }} />
        </div>
      )}

      {run && run.log?.length > 0 && (
        <div className="livelog">
          <div className="livelog-head">
            {run.status === "running" && <span className="shimmer" />}
            <span>Live activity</span>
            <span className="meta">{run.log.length} events</span>
            <button className="chipbtn" onClick={() => setOnlyKey((v) => !v)}>
              {onlyKey ? "Show tool calls" : "Hide tool calls"}
            </button>
          </div>
          <div className="livelog-body" ref={logRef}>
            {run.log.filter((l) => !onlyKey || l.kind !== "tool").map((l, i) => (
              <div key={i} className={`ll ${l.kind}`}>
                <span className="ll-t">{l.t}</span>
                <span className="ll-k">{l.kind}</span>
                <span className="ll-x">{l.text}</span>
              </div>
            ))}
          </div>
        </div>
      )}

            {(
        <div className="history">
          <div className="livelog-head">Past runs</div>
          {history.length === 0 && (
            <p className="hist-empty">No runs yet. Your runs will show up here.</p>
          )}
          {history.slice(0, 40).map((h) => (
            <button
              key={h.id}
              className={`hist ${h.id === runId ? "cur" : ""}`}
              onClick={() => {
                setRun(null);
                setRunId(h.id);
              }}
            >
              <span className={`badge ${h.status}`}>{h.status}</span>
              <span className="hist-task">{h.task.slice(0, 70)}</span>
              <span className="meta">
                {new Date(h.created * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
              </span>
              <span
                className="hist-x"
                role="button"
                title="Delete this run"
                onClick={(e) => {
                  e.stopPropagation();
                  removeRun(h.id);
                }}
              >
                ×
              </span>
            </button>
          ))}
        </div>
      )}

      <AnimatePresence mode="wait">
        {waiting && isPlan && (
          <motion.section key="plan" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="panel">
            <h2>Proposed plan</h2>
            <PlanView text={irq?.plan ?? ""} />
          </motion.section>
        )}
        {waiting && !isPlan && (
          <motion.section key="diff" initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="panel">
            <div className="row">
              <h2 style={{ margin: 0 }}>Review the changes</h2>
              <span className={`badge ${irq?.tests_passed ? "done" : "error"}`}>
                tests {irq?.tests_passed ? "passed" : "failed"}
              </span>
              <span className={`badge ${irq?.approved ? "done" : "error"}`}>
                reviewer {irq?.approved ? "approved" : "rejected"}
              </span>
              <span className="meta">attempt {irq?.attempts}</span>
              <button className="chipbtn" onClick={() => navigator.clipboard.writeText(irq?.diff ?? "")}>
                Copy diff
              </button>
            </div>
            {irq?.feedback && <div className="risk">{irq.feedback}</div>}
            <DiffView text={irq?.diff ?? ""} />
          </motion.section>
        )}
        {run?.status === "done" && (
          <motion.section key="done" initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} className="panel success">
            <div className="bigcheck">✓</div>
            <h2>{run.result?.decision === "accepted" ? "Committed" : "Finished"}</h2>
            <p className="meta">Branch {run.branch} inside workspace/</p>
            <pre>{JSON.stringify(run.result, null, 2)}</pre>
          </motion.section>
        )}
        {run?.status === "error" && (
          <motion.section key="err" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="panel">
            <h2>Something went wrong</h2>
            <pre>{run.error}</pre>
          </motion.section>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {waiting && (
          <motion.div initial={{ y: 80, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: 80, opacity: 0 }} className="dock">
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="If rejecting: what should change?"
            />
            <button className="bad" onClick={() => answer(false)}>
              Reject
            </button>
            <button className="good" onClick={() => answer(true)}>
              {isPlan ? "Approve plan" : "Accept & commit"}
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  );
}