import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from schemas import TOOL_SCHEMAS
from tools import run_tool

load_dotenv()

client = OpenAI(
    api_key=os.environ["GROQ_API_KEY"],
    base_url="https://api.groq.com/openai/v1",
)

MODEL = "openai/gpt-oss-20b"
MAX_STEPS = 10


def run_agent(task: str) -> str:
    messages = [
        {"role": "system", "content": "You are a coding assistant. Use tools to inspect and edit files in the workspace. When finished, reply with a short summary."},
        {"role": "user", "content": task},
    ]

    for step in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOL_SCHEMAS,
            temperature=0.2,
        )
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
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result,
            })
       

    return "Stopped: reached MAX_STEPS without finishing."


if __name__ == "__main__":
    print(run_agent("Make the smallest change that satisfies the task. If the task is already satisfied for example, the tests already pass, do not edit anything: just report that.Only use the parameters listed in each tool's schema. Stop as soon as the task is done." ))
   