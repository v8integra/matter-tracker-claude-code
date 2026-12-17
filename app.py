import asyncio
import os
import sys

import anthropic
from mcp import Client, StdioServerParameters

claude = anthropic.AsyncAnthropic()  # ant auth login, or set ANTHROPIC_API_KEY
MODEL = "claude-opus-5-5"
SYSTEM = None  # the baseline app has no system prompt


def server_for(data_path=None):
    env = dict(os.environ)
    if data_path:
        env["MATTERS_DATA"] = str(data_path)
    here = os.path.dirname(os.path.abspath(__file__))
    return StdioServerParameters(
        command=sys.executable, args=[os.path.join(here, "matters_server.py")], env=env
    )


async def ask(question, data_path=None, trace=None):
    async with Client(server_for(data_path)) as mcp:
        listed = await mcp.list_tools()
        tools = [
            {"name": t.name, "description": t.description, "input_schema": t.input_schema}
            for t in listed.tools
        ]
        if trace is not None:  # the judge needs to see what the model was told
            trace.append({"tool_descriptions": {t["name"]: t["description"] for t in tools}})
        messages = [{"role": "user", "content": question}]
        extra = {"system": SYSTEM} if SYSTEM else {}

        while True:
            response = await claude.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                tools=tools,
                messages=messages,
                **extra,
            )
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                break

            results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = await mcp.call_tool(block.name, block.input)
                    text = "".join(c.text for c in result.content if c.type == "text")
                    if trace is not None:
                        trace.append({"tool": block.name, "input": block.input,
                                      "result": text, "is_error": result.is_error})
                    else:
                        print(f"  -> {block.name} {block.input}")
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": [{"type": "text", "text": text}],
                        "is_error": result.is_error,
                    })
            messages.append({"role": "user", "content": results})

        if trace is not None:
            trace.append({"stop_reason": response.stop_reason, "model": response.model})
        if response.stop_reason == "refusal":
            return "The model declined this request."
        return "".join(b.text for b in response.content if b.type == "text")


if __name__ == "__main__":
    print(asyncio.run(ask(" ".join(sys.argv[1:]))))
