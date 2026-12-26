import json
import os
import time

import openai
from dotenv import load_dotenv
from openai import OpenAI

from schemas import TOOL_SCHEMAS
from tools import run_tool

load_dotenv()

client = OpenAI(
    api_key=os.environ["GROQ_API_KEY"],
    base_url="https://api.groq.com/openai/v1",
)

MODEL = "openai/gpt-oss-20b"   # swap to "openai/gpt-oss-120b" to compare
MAX_STEPS = 15
EVENT_SINK = None  # the server sets this to a function that receives log lines

def emit(kind: str, text: str) -> None:
    if EVENT_SINK is not None:
        EVENT_SINK({"t": time.strftime("%H:%M:%S"), "kind": kind, "text": text})

SYSTEM_PROMPT = """You are a coding assistant. Use tools to inspect and edit files in the workspace.
You can run Python files with run_python to verify your work.

Rules:
- To find where something is defined or used, use grep or repo_map first. Do not read files one by one to look for it.
- Make the smallest change that satisfies the task.
- If the task is already satisfied (for example, the tests pass on your first run), your job is done: make no edits, make no more tool calls, and reply "Tests already pass, no changes needed."
- If the task mentions no tests and no test file exists, do not look for one. Stop after making the edits.
- Only use the parameters listed in each tool's schema.
- Stop as soon as the task is done, then reply with a short summary."""


def run_agent(task: str) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]

    for step in range(MAX_STEPS):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOL_SCHEMAS,
                temperature=0.2,
            )
        except openai.BadRequestError as e:
            print(f"[step {step}] API rejected the request: {str(e)[:350]}")
            emit("warn", "model sent an invalid tool call, retrying")
            messages.append({
                "role": "user",
                "content": "Your last tool call was invalid. Use only the tools in the provided list, with their exact parameter names.",
            })
            continue
        except openai.RateLimitError as e:
            text = str(e)
            if "per day" in text:
                wait = text.split("try again in ")[1].split(" ")[0].rstrip(".") if "try again in " in text else "a while"
                raise RuntimeError(f"Groq daily limit reached. Try again in {wait}.") from e
            print(f"[step {step}] rate limited, waiting 30s")
            emit("warn", "rate limited, waiting 30s")
            time.sleep(30)
            continue

        message = response.choices[0].message
        messages.append(message)

        if not message.tool_calls:
            return message.content

        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments)
            except json.JSONDecodeError:
                result = "Error: your arguments were not valid JSON"
            else:
                result = run_tool(call.function.name, args)
            print(f"[step {step}] {call.function.name}({call.function.arguments}) -> {result[:80]!r}")
            emit("tool", f"{call.function.name}({call.function.arguments[:140]}) -> {result[:140]!r}")
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result,
            })

    return "Stopped: reached MAX_STEPS without finishing."


if __name__ == "__main__":
    print(run_agent("Run test_math.py. If it fails, find the bug, fix it, and run the test again until it passes."))