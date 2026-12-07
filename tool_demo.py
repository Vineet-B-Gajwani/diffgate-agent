import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from tools import run_tool

load_dotenv()

client = OpenAI(
    api_key=os.environ["GROQ_API_KEY"],
    base_url="https://api.groq.com/openai/v1",
)

MODEL = "openai/gpt-oss-20b"

from schemas import TOOL_SCHEMAS

response = client.chat.completions.create(
    model=MODEL,
    messages=[
        {"role": "system", "content": "You are a coding assistant. Use tools to inspect files."},
        {"role": "user", "content": "What is inside hello.py?"},
    ],
    tools=TOOL_SCHEMAS,
)

choice = response.choices[0]
print("finish_reason:", choice.finish_reason)
print("text content:", choice.message.content)

for call in choice.message.tool_calls or []:
    args = json.loads(call.function.arguments)
    print("model asked for:", call.function.name, args)
    print("our result:", run_tool(call.function.name, args))