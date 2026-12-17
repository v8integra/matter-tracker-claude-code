# Matter Tracker

A small AI app for a law firm. `matters_server.py` is an MCP server with tools to search
matters and log time. `app.py` lets Claude use those tools. `evals/` tests the agent.

## Commands
- Grader unit tests (free, two seconds): `python -m pytest -q evals/test_graders.py`
- Full eval (calls the API and costs money, so ask first): `python evals/run_evals.py --reps 3`
- Format a file: `ruff format <file>`

## Rules
- `matters.json` is the firm's live data. Never edit it. Tests use `evals/fixture.json`.
- A tool's description is part of the prompt. Keep it true to what the code does.
- Every change to a tool needs a matching case in `evals/cases.jsonl`.
- Python 3.13, standard library plus `anthropic` and `mcp`. Ask before adding a dependency.
