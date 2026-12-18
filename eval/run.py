"""Run the whole workflow on every labelled case and write the JSON and Markdown reports."""
import csv
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
os.environ["DATABASE_URL"] = f"sqlite:///{HERE / 'eval.db'}"  # never touch real data

import app.extract as extraction  # noqa: E402
from app.db import engine, init_db, meta  # noqa: E402
from app.normalize import from_instagram, from_website  # noqa: E402
from app.workflow import history, process  # noqa: E402

DELAY = float(os.getenv("EVAL_DELAY", "3"))  # seconds between calls, for rate limits
CLASSES = ["Hot", "Warm", "Cold"]


def expected_score(category: str) -> str | None:
    return next((c for c in CLASSES if category.startswith(c.lower())), None)


def build_lead(case: dict):
    n = case["id"]
    if int(n) % 2:  # alternate sources so both normalisers are exercised
        return from_instagram({"event_id": f"eval-{n}", "username": f"eval_user_{n}",
                               "text": case["message"]})
    return from_website({"event_id": f"eval-{n}", "email": f"eval{n}@example.com",
                         "message": case["message"]})


def close_enough(expected: str, actual) -> bool:
    if not expected:
        return actual is None
    return actual is not None and abs(actual - int(expected)) <= 0.1 * int(expected)


def run_case(case: dict) -> dict:
    start = time.perf_counter()
    out = process(build_lead(case), extraction.call_groq)
    seconds = round(time.perf_counter() - start, 2)
    log = history(out["lead_id"])
    facts = next((a["detail"]["output"] for a in reversed(log) if a["action"] == "extraction"), None)
    decision = next((a["detail"] for a in reversed(log) if a["action"] == "decision"), {})
    action = decision.get("action", "error")
    exp = expected_score(case["category"])
    return {
        "id": case["id"], "category": case["category"], "expected": case["expected"],
        "action": action, "route_ok": action in case["expected"].split("|"),
        "status": out["status"], "expected_score": exp, "score": out["score"],
        "budget_ok": close_enough(case["budget_inr"], facts["budget_inr"]) if facts else None,
        "timeline_ok": close_enough(case["timeline_days"], facts["timeline_days"]) if facts else None,
        "errors": sum(a["action"] == "error" for a in log), "seconds": seconds,
    }


def sent_count(lead_id: str) -> int:
    return sum(a["action"] == "message_sent" for a in history(lead_id))


def duplicate_checks() -> list[dict]:
    msg = "Need a website, budget 1 lakh, within 20 days."
    a = process(from_website({"event_id": "d1a", "email": "d1@example.com",
                              "instagram_handle": "d1_user", "message": msg}), extraction.call_groq)
    b = process(from_instagram({"event_id": "d1b", "username": "d1_user", "text": "Hi again"}),
                extraction.call_groq)
    checks = [{"name": "same person from website and Instagram is one lead",
               "ok": a["lead_id"] == b["lead_id"]}]

    event = from_website({"event_id": "d2", "email": "d2@example.com", "message": msg})
    first = process(event, extraction.call_groq)
    before = sent_count(first["lead_id"])
    again = process(event, extraction.call_groq)
    checks.append({"name": "repeated webhook creates no new record or message",
                   "ok": again["result"] == "duplicate_event"
                   and again["lead_id"] == first["lead_id"] and sent_count(first["lead_id"]) == before})

    p1 = process(from_website({"event_id": "d3a", "phone": "9876501234", "message": msg}),
                 extraction.call_groq)
    p2 = process(from_website({"event_id": "d3b", "phone": "+91 98765-01234", "message": "Any update?"}),
                 extraction.call_groq)
    checks.append({"name": "same phone in different formats is one lead", "ok": p1["lead_id"] == p2["lead_id"]})
    return checks


def ratio(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


def score_metrics(rows: list[dict]) -> dict:
    scored = [r for r in rows if r["expected_score"]]
    matrix = {e: Counter(r["score"] or "None" for r in scored if r["expected_score"] == e) for e in CLASSES}
    per_class = {}
    for c in CLASSES:
        tp = matrix[c][c]
        predicted = sum(matrix[e][c] for e in CLASSES)
        actual = sum(matrix[c].values())
        per_class[c] = {"precision": round(tp / predicted, 2) if predicted else None,
                        "recall": round(tp / actual, 2) if actual else None}
    hot = [r for r in scored if r["expected_score"] == "Hot"]
    return {"cases": len(scored), "accuracy": ratio([r["expected_score"] == r["score"] for r in scored]),
            "confusion": {e: dict(matrix[e]) for e in CLASSES}, "per_class": per_class,
            "hot_captured_by_human_or_agent": ratio([r["status"] == "Handed Over" for r in hot])}


def evaluate(model: str, cases: list[dict]) -> dict:
    extraction.MODEL = model
    if (HERE / "eval.db").exists():
        engine.dispose()
        (HERE / "eval.db").unlink()
    init_db()
    for key in extraction.USAGE:
        extraction.USAGE[key] = 0
    rows = []
    failing = 0  # consecutive cases with a model error
    for case in cases:
        row = run_case(case)
        rows.append(row)
        print(f"#{row['id']:>2} {row['action']:<10} {row['seconds']:>5}s errors={row['errors']}", file=sys.stderr)
        failing = failing + 1 if row["errors"] else 0
        if failing >= 3:  # keep quota and avoid a meaningless report
            raise SystemExit("Stopped: 3 model errors in a row (probably a rate limit). Wait and run again.")
        time.sleep(DELAY)
    times = sorted(r["seconds"] for r in rows)
    tokens = extraction.USAGE["prompt"] + extraction.USAGE["completion"]
    price_in, price_out = os.getenv("PRICE_IN_PER_M"), os.getenv("PRICE_OUT_PER_M")
    cost = None
    if price_in and price_out:
        cost = round((extraction.USAGE["prompt"] * float(price_in)
                      + extraction.USAGE["completion"] * float(price_out)) / 1e6 / len(rows), 6)
    report = {
        "model": model, "prompt_version": extraction.PROMPT_VERSION, "cases": len(rows),
        "routing_accuracy": ratio([r["route_ok"] for r in rows]),
        "budget_accuracy": ratio([r["budget_ok"] for r in rows]),
        "timeline_accuracy": ratio([r["timeline_ok"] for r in rows]),
        "errors": sum(r["errors"] for r in rows),
        "median_latency_s": times[len(times) // 2], "avg_tokens_per_lead": round(tokens / len(rows)),
        "cost_per_lead_usd": cost, "score": score_metrics(rows),
        "duplicates": duplicate_checks(), "rows": rows,
    }
    (HERE / f"report_{model.split('/')[-1]}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def pct(value) -> str:
    return "n/a" if value is None else f"{100 * value:.0f}%"


def markdown(reports: list[dict]) -> str:
    out = ["# Evaluation report", "",
           f"Dataset: {reports[0]['cases']} synthetic labelled leads in `eval/leads.csv`, plus 3 duplicate checks.",
           f"Prompt version: {reports[0]['prompt_version']}. Each model was run once.", "",
           "| Metric | " + " | ".join(r["model"] for r in reports) + " |",
           "|---|" + "---|" * len(reports)]
    for label, key in [("Routing accuracy", "routing_accuracy"), ("Budget accuracy", "budget_accuracy"),
                       ("Timeline accuracy", "timeline_accuracy")]:
        out.append(f"| {label} | " + " | ".join(pct(r[key]) for r in reports) + " |")
    out.append("| Score accuracy (Hot/Warm/Cold) | " + " | ".join(pct(r["score"]["accuracy"]) for r in reports) + " |")
    out.append("| Hot recall | " + " | ".join(pct(r["score"]["per_class"]["Hot"]["recall"]) for r in reports) + " |")
    out.append("| Errors | " + " | ".join(str(r["errors"]) for r in reports) + " |")
    out.append("| Median latency (s) | " + " | ".join(str(r["median_latency_s"]) for r in reports) + " |")
    out.append("| Avg tokens per lead | " + " | ".join(str(r["avg_tokens_per_lead"]) for r in reports) + " |")
    out.append("| Cost per lead (USD) | " + " | ".join(str(r["cost_per_lead_usd"] or "set PRICE_IN_PER_M and PRICE_OUT_PER_M") for r in reports) + " |")
    for r in reports:
        s = r["score"]
        out += ["", f"## {r['model']}", "", f"Confusion matrix over {s['cases']} Hot/Warm/Cold cases (rows = expected):", "",
                "| Expected | Hot | Warm | Cold | None |", "|---|---|---|---|---|"]
        for e in CLASSES:
            out.append(f"| {e} | " + " | ".join(str(s["confusion"][e].get(c, 0)) for c in CLASSES + ["None"]) + " |")
        out += ["", "| Class | Precision | Recall |", "|---|---|---|"]
        out += [f"| {c} | {pct(v['precision'])} | {pct(v['recall'])} |" for c, v in s["per_class"].items()]
        out += ["", "Duplicate handling:"] + [f"- {'PASS' if d['ok'] else 'FAIL'}: {d['name']}" for d in r["duplicates"]]
        failures = [x for x in r["rows"] if not x["route_ok"]]
        out += ["", "Routing failures:"] + ([f"- #{x['id']} ({x['category']}): expected {x['expected']}, got {x['action']}"
                                              for x in failures] or ["- none"])
    return "\n".join(out) + "\n"


def main(models: list[str]) -> None:
    with open(HERE / "leads.csv", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    reports = [evaluate(model, cases) for model in models]
    (HERE / "REPORT.md").write_text(markdown(reports), encoding="utf-8")
    print(markdown(reports))


if __name__ == "__main__":
    main(sys.argv[1:] or [extraction.MODEL])