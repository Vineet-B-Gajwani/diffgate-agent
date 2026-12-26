import Link from "next/link";
import { Glow, Magnetic, Reveal, ScrollBar, Spotlight, Tilt } from "./components/fx";
import HeroScene from "./components/HeroScene";
import Logo from "./components/Logo";
const features = [
  { icon: "🛡️", title: "Sandboxed execution", text: "Generated code runs in a throwaway Docker container: no network, capped memory and CPU, and a time limit." },
  { icon: "🧭", title: "You approve the plan", text: "Before any file is touched, you see which files will change and why. Reject with a note and it re-plans." },
  { icon: "🔍", title: "Independent reviewer", text: "A separate model call reads the diff and rejects test-gaming, special-casing and unrelated edits." },
  { icon: "🌿", title: "Real git branches", text: "Work happens on a fresh branch of a clone. Accept commits it, reject discards it. Your repo stays untouched." },
  { icon: "🚀", title: "Pull requests", text: "Push the branch and open a PR, or create a new private repo. Pushing is plain code behind your approval." },
  { icon: "📊", title: "Measured, not guessed", text: "An eval harness runs the agent on fixed tasks and counts passes, so every change is judged by a number." },
];

const claims = [
  { old: "Generated code runs on your machine.", now: "Generated code runs in a throwaway Docker container: no network, 256 MB of memory, a 20-second limit." },
  { old: "The agent starts editing and tells you afterwards.", now: "You approve a plan first: which files will change and why, before any file is touched." },
  { old: "The tests pass, so it ships.", now: "A separate reviewer reads the diff and rejects special-cased answers and unrelated edits." },
  { old: "Changes land in your repo as they happen.", now: "Work happens on a fresh branch of a clone. Accept commits it. Reject discards it." },
  { old: "The model decides when to push.", now: "Pushing and opening a pull request are plain code behind your click, never a model tool." },
  { old: "It seemed to work on my example.", now: "An eval harness runs the agent on fixed tasks and counts passes, so a change is judged by a number." },
];

const steps = [
  { n: "1", title: "Describe", text: "Point it at a repo, or start a new project, and say what you want." },
  { n: "2", title: "Plan", text: "A planner proposes the files and steps. You approve." },
  { n: "3", title: "Build", text: "The agent searches, edits and writes files with fenced tools." },
  { n: "4", title: "Verify", text: "Tests run in the sandbox. A reviewer checks the diff." },
  { n: "5", title: "Approve", text: "You read the diff. Accept commits, reject discards." },
];

const lines = [
  ["t-dim", "$ diffgate ../my-repo \"fix the failing tests\""],
  ["t-blue", "planner        plan ready, waiting for you"],
  ["t-green", "approve_plan   approved"],
  ["t-blue", "implement      editing files in workspace/"],
  ["t-green", "test           passed in sandbox"],
  ["t-green", "review         approved"],
  ["t-amber", "human          diff ready. Accept?"],
];

export default function Landing() {
  return (
    <div className="landing">
      <ScrollBar />
      <Spotlight />
      <section className="hero">
        <HeroScene />
        <Reveal>
          <div className="pill">
            <span className="dot" /> Plan · Build · Test · Review · You decide
          </div>
        </Reveal>
        <Reveal delay={0.08}>
          <h1>
            Ship code.
            <br />
            <span className="grad">Not surprises.</span>
          </h1>
        </Reveal>
        <Reveal delay={0.16}>
          <p className="lead">
            DiffGate is an AI software engineer. Give it a repo and a task: it plans, codes, tests in a sandbox
            and reviews itself. Nothing lands until you say so.
          </p>
        </Reveal>
        <Reveal delay={0.24}>
          <div className="cta">
            <Magnetic>
              <Link href="/app" className="btn btn-primary">
                Open the workspace
              </Link>
            </Magnetic>
            <Magnetic>
              <a href="#how" className="btn btn-ghost">
                See how it works
              </a>
            </Magnetic>
          </div>
        </Reveal>

        <Tilt max={9} className="scene">
          <div className="terminal">
            <div className="term-bar">
              <i />
              <i />
              <i />
              <span>illustrative run</span>
            </div>
            <div className="term-body">
              {lines.map(([cls, text], i) => (
                <div key={i} className={`ln-t ${cls}`} style={{ animationDelay: `${0.6 + i * 0.45}s` }}>
                  {text}
                </div>
              ))}
            </div>
          </div>
          <div className="float f1">✓ tests passed in sandbox</div>
          <div className="float f2">reviewer approved</div>
          <div className="float f3">+2 −1 · 1 file</div>
        </Tilt>
      </section>

      <section className="strip">
        <div><b>2</b><span>approval gates</span></div>
        <div><b>0</b><span>network in the sandbox</span></div>
        <div><b>1</b><span>branch per run</span></div>
        <div><b>100%</b><span>diffs shown before commit</span></div>
      </section>

      <section id="how" className="section">
        <Reveal>
          <h2>How it works</h2>
          <p className="section-sub">Five stages. The workflow lives in code, so the model can&apos;t skip a step.</p>
        </Reveal>
        <div className="steps">
          {steps.map((s, i) => (
            <Reveal key={s.n} delay={i * 0.07} className="rv-fill">
              <Glow className="step">
                <div className="step-n">{s.n}</div>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </Glow>
            </Reveal>
          ))}
        </div>
      </section>

      <section id="features" className="section proof">
        <h2>Nothing ships unread.</h2>
        <p className="section-sub">Six guarantees, each enforced by code instead of by the prompt.</p>
        <div className="diff-sheet">
          {claims.map((c) => (
            <div key={c.old} className="claim">
              <div className="dl del">
                <span className="sign">−</span>
                <span>{c.old}</span>
              </div>
              <div className="dl add">
                <span className="sign">+</span>
                <span>{c.now}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <Reveal>
          <div className="cta-panel">
            <h2>Try it on a small repo first</h2>
            <p className="section-sub">Start a run, read the plan, read the diff, then decide.</p>
            <div className="cta">
              <Link href="/app" className="btn btn-primary">
                Open the workspace
              </Link>
              <a
                href="https://github.com/Vineet-B-Gajwani/diffgate-agent"
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn-ghost"
              >
                View on GitHub
              </a>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  );
}