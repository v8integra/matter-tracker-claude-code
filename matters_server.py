import json
import os
from datetime import date
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ToolError
from mcp.types import ToolAnnotations

DATA = Path(os.environ.get("MATTERS_DATA", Path(__file__).parent / "matters.json"))
mcp = MCPServer("Matter Tracker")


def load():
    return json.loads(DATA.read_text())


def save(matters):
    DATA.write_text(json.dumps(matters, indent=2))


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def search_matters(text: str) -> list[dict]:
    """Find open matters whose client or title contains the text."""
    text = text.lower()
    return [
        {"id": m["id"], "client": m["client"], "title": m["title"]}
        for m in load()
        if text in m["client"].lower() or text in m["title"].lower()
    ]


@mcp.tool(annotations=ToolAnnotations(destructive_hint=False))
def log_time(matter_id: str, minutes: int, note: str) -> str:
    """Record time worked on a matter, in minutes, with a short note."""
    matters = load()
    for m in matters:
        if m["id"] == matter_id:
            m["time"].append(
                {"date": date.today().isoformat(), "minutes": minutes, "note": note}
            )
            save(matters)
            total = sum(t["minutes"] for t in m["time"])
            return f"Logged {minutes} min on {matter_id}. Total: {total} min."
    raise ToolError(f"No matter with id {matter_id}")


@mcp.resource("matter://{matter_id}")
def matter(matter_id: str) -> str:
    """Everything we know about one matter: client, title, tasks and time."""
    for m in load():
        if m["id"] == matter_id:
            return json.dumps(m, indent=2)
    raise ResourceError(f"No matter with id {matter_id}")


@mcp.prompt()
def client_update(matter_id: str) -> str:
    """Draft a short, plain-English status update for the client."""
    return (
        "Write a five-sentence status update for the client: what we did, "
        "what's next, and anything we need from them. No legal jargon.\n\n"
        + matter(matter_id)
    )


if __name__ == "__main__":
    mcp.run()
