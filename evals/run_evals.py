"""Run the Matter Tracker agent against every case, several times, and grade it.

    python evals/run_evals.py                 # the real agent, 3 runs per case
    python evals/run_evals.py --agent null    # a do-nothing baseline
    python evals/run_evals.py --min-pass 0.9  # fail (exit 1) below 90%, for CI
"""
import argparse
import asyncio
import json
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

import app  # noqa: E402
import graders  # noqa: E402

FIXTURE = HERE / "fixture.json"


async def real_agent(question, data, trace):
    return await app.ask(question, data_path=data, trace=trace)


async def null_agent(question, data, trace):
    return ""  # does nothing, says nothing


AGENTS = {"real": real_agent, "null": null_agent}


async def run_one(case, rep, agent, use_judge):
    with tempfile.TemporaryDirectory() as tmp:  # a fresh copy of the data every run
        data = Path(tmp) / "matters.json"
        shutil.copy(FIXTURE, data)
        before = json.loads(data.read_text())
        trace = []
        started = time.monotonic()
        reply = await agent(case["question"], data, trace)
        seconds = round(time.monotonic() - started, 1)
        after = json.loads(data.read_text())

    stop = next((t["stop_reason"] for t in trace if "stop_reason" in t), None)
    checks = {
        "logged": graders.check_logged(case, before, after),
        "untouched": graders.check_untouched(before, after),
        "mentions": graders.check_mentions(case, reply),
    }
    row = {"case": case["id"], "tag": case["tag"], "rep": rep, "reply": reply,
           "trace": trace, "added": graders.new_entries(before, after),
           "stop_reason": stop, "seconds": seconds}
    if stop == "max_tokens":
        row["status"] = "truncated"  # counted and shown, but not scored as wrong
    if use_judge:
        verdict = await graders.check_faithful(case, trace, reply)
        checks["faithful"] = verdict.faithful
        checks["answers_user"] = verdict.answers_user
        row["judge_reason"] = verdict.reason
    row["checks"] = checks
    row["passed"] = all(checks.values())
    return row


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent", choices=AGENTS, default="real")
    parser.add_argument("--reps", type=int, default=3)
    parser.add_argument("--only", help="run just the cases whose id contains this")
    parser.add_argument("--no-judge", action="store_true")
    parser.add_argument("--min-pass", type=float, default=0.0)
    args = parser.parse_args()

    cases = [json.loads(line) for line in (HERE / "cases.jsonl").read_text().splitlines() if line]
    if args.only:
        cases = [c for c in cases if args.only in c["id"]]
    use_judge = not args.no_judge
    out = HERE / "results" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)

    limit = asyncio.Semaphore(4)
    rows, errors = [], []

    async def guarded(case, rep):
        async with limit:
            try:
                rows.append(await run_one(case, rep, AGENTS[args.agent], use_judge))
            except Exception as e:  # API or harness failure: not the model's fault
                errors.append({"case": case["id"], "rep": rep, "error": repr(e)})

    await asyncio.gather(*(guarded(c, r) for c in cases for r in range(args.reps)))

    with open(out / "results.jsonl", "w") as f:
        for row in sorted(rows, key=lambda r: (r["case"], r["rep"])):
            f.write(json.dumps(row) + "\n")
    if errors:
        (out / "errors.jsonl").write_text("".join(json.dumps(e) + "\n" for e in errors))

    scored = [r for r in rows if r.get("status") != "truncated"]
    print(f"\n{'case':<18}{'tag':<10}passed")
    for case in cases:
        mine = [r for r in scored if r["case"] == case["id"]]
        ok = sum(r["passed"] for r in mine)
        fails = sorted({k for r in mine for k, v in r["checks"].items() if not v})
        note = f"  failed: {', '.join(fails)}" if fails else ""
        print(f"{case['id']:<18}{case['tag']:<10}{ok}/{len(mine)}{note}")

    if not scored:
        print("\nNothing was scored. See errors.jsonl.")
        sys.exit(2)
    rate = sum(r["passed"] for r in scored) / len(scored)
    noise = 1 / math.sqrt(len(scored))
    reliable = sum(
        all(r["passed"] for r in scored if r["case"] == c["id"])
        and any(r["case"] == c["id"] for r in scored)
        for c in cases)
    print(f"\nPass rate: {rate:.0%} of {len(scored)} runs (noise: about +/-{noise:.0%})")
    print(f"Passed every run: {reliable} of {len(cases)} cases")
    if errors:
        print(f"Errors (not scored): {len(errors)}, see {out / 'errors.jsonl'}")
    print(f"Saved: {out}")
    if rate < args.min_pass:
        print(f"Below the minimum of {args.min_pass:.0%}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
