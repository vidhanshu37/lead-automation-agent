"""Run every labelled case against one or more models and report the metrics."""
import csv
import os
import sys
import time
from pathlib import Path

import app.extract as extraction
from app.policy import OPT_OUT, decide

HERE = Path(__file__).parent
DELAY = float(os.getenv("EVAL_DELAY", "3"))  # seconds between calls, for rate limits


def close_enough(expected: str, actual: int | None) -> bool:
    if not expected:
        return actual is None
    return actual is not None and abs(actual - int(expected)) <= 0.1 * int(expected)


def run_case(case: dict) -> dict:
    start = time.perf_counter()
    facts = None
    try:
        if OPT_OUT.search(case["message"]):
            action = "opt_out"
        else:
            facts = extraction.extract(case["message"])
            action = decide(facts, case["message"]).action
    except extraction.ExtractionError as exc:
        action = f"error: {exc}"
    budget = facts.budget_inr if facts else None
    days = facts.timeline_days if facts else None
    return {
        "id": case["id"], "category": case["category"], "expected": case["expected"],
        "actual": action, "budget": budget, "timeline": days,
        "route_ok": action in case["expected"].split("|"),
        "budget_ok": close_enough(case["budget_inr"], budget) if facts else "",
        "timeline_ok": close_enough(case["timeline_days"], days) if facts else "",
        "seconds": round(time.perf_counter() - start, 2),
    }


def percent(rows: list[dict], key: str) -> str:
    values = [r[key] for r in rows if r[key] != ""]
    return f"{100 * sum(values) / len(values):.0f}% ({sum(values)}/{len(values)})" if values else "n/a"


def main(models: list[str]) -> None:
    with open(HERE / "leads.csv", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    for model in models:
        extraction.MODEL = model
        rows = []
        for case in cases:
            rows.append(run_case(case))
            time.sleep(DELAY)
        out = HERE / f"results_{model.split('/')[-1]}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        times = sorted(r["seconds"] for r in rows if r["budget"] is not None or r["timeline"] is not None)
        print(f"\n{model}")
        print(f"  routing  {percent(rows, 'route_ok')}")
        print(f"  budget   {percent(rows, 'budget_ok')}")
        print(f"  timeline {percent(rows, 'timeline_ok')}")
        print(f"  errors   {sum(r['actual'].startswith('error') for r in rows)}")
        if times:
            print(f"  median latency {times[len(times) // 2]}s")
        for r in rows:
            if not r["route_ok"]:
                print(f"  FAIL #{r['id']} {r['category']}: expected {r['expected']}, got {r['actual']}")


if __name__ == "__main__":
    main(sys.argv[1:] or [extraction.MODEL])