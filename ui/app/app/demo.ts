export type LogLine = { t: string; kind: string; text: string };

export const DEMO_PLAN = [
  "Files to change: math_utils.py",
  "1. Read math_utils.py and test_math.py to see what add() should return.",
  "2. In math_utils.py, change add() so it returns a + b instead of a - b.",
  "3. Run test_math.py in the sandbox to confirm the fix.",
  "Risk: Low. One line changes in one file, and the test file is read-only.",
].join("\n");

export const DEMO_DIFF = [
  "diff --git a/math_utils.py b/math_utils.py",
  "index 3f1c2a4..8b0d6e1 100644",
  "--- a/math_utils.py",
  "+++ b/math_utils.py",
  "@@ -1,2 +1,2 @@",
  " def add(a, b):",
  "-    return a - b",
  "+    return a + b",
  "",
].join("\n");

export const DEMO_LOG_PLAN: LogLine = {
  t: "17:47:52",
  kind: "stage",
  text: "planner: plan ready, waiting for your approval",
};

const L: LogLine[] = [
  { t: "17:48:09", kind: "stage", text: "implement: attempt 1" },
  { t: "17:48:10", kind: "tool", text: 'list_dir({"path":"."}) -> \'math_utils.py\\ntest_math.py\'' },
  { t: "17:48:11", kind: "tool", text: 'read_file({"path":"math_utils.py"}) -> \'def add(a, b):\\n    return a - b\'' },
  { t: "17:48:12", kind: "tool", text: 'read_file({"path":"test_math.py"}) -> \'from math_utils import add\\n\\nassert add(2, 3) == 5\\nprint("all tests passed")\'' },
  { t: "17:48:13", kind: "tool", text: 'edit_file({"new":"return a + b","old":"return a - b","path":"math_utils.py"}) -> \'OK: file edited\'' },
  { t: "17:48:28", kind: "tool", text: 'run_python({"path":"test_math.py"}) -> \'exit code 0\\nall tests passed\\n\'' },
  { t: "17:48:30", kind: "pass", text: "tests passed in sandbox" },
  { t: "17:48:31", kind: "pass", text: "reviewer approved: The change corrects the add function to perform addition instead of subtraction, matching the intended behavior." },
];

const E1 = ["planner", "approve_plan", "implement"];

export const DEMO_BUILD: { at: number; line?: LogLine; events?: string[] }[] = [
  { at: 0, events: E1 },
  { at: 500, line: L[0] },
  { at: 1400, line: L[1] },
  { at: 2300, line: L[2] },
  { at: 3200, line: L[3] },
  { at: 4100, line: L[4] },
  { at: 4800, events: [...E1, "test"] },
  { at: 6200, line: L[5] },
  { at: 6900, line: L[6] },
  { at: 7300, events: [...E1, "test", "review"] },
  { at: 8200, line: L[7] },
];

export const DEMO_BUILD_END = 9000;

export const DEMO_DONE_EVENTS = ["planner", "approve_plan", "implement", "test", "review", "human"];

export const DEMO_RESULT: Record<string, unknown> = {
  attempts: 1,
  tests_passed: true,
  approved: true,
  decision: "accepted",
};