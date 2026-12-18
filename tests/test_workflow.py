import json

from app.normalize import from_website
from app.workflow import history, process

FACTS = {"service": "website", "budget_inr": 50000, "timeline_days": 60, "intent": "buy",
         "email": None, "phone": None, "wants_human": False, "wants_opt_out": False,
         "sensitive_topic": "none", "confidence": 0.9, "summary": "s"}


def llm(**changes):
    return lambda messages: json.dumps({**FACTS, **changes})


def send(event_id, message, model):
    lead = from_website({"event_id": event_id, "email": "a@b.com", "message": message})
    return process(lead, model)


def test_warm_lead_gets_follow_up():
    out = send("1", "Need a website", llm())
    assert (out["status"], out["score"]) == ("Follow-up Sent", "Warm")


def test_clarify_then_qualify():
    assert send("1", "Need a website", llm(budget_inr=None))["status"] == "Qualifying"
    assert send("2", "Budget is 50k", llm())["status"] == "Follow-up Sent"


def test_stop_opts_out_and_nothing_more_is_sent():
    send("1", "Need a website", llm())
    out = send("2", "STOP", llm())
    send("3", "hello", llm())

    sent = [a for a in history(out["lead_id"]) if a["action"] == "message_sent"]
    assert out["status"] == "Opted-out" and len(sent) == 1


def test_llm_failure_goes_to_human_and_error_log():
    def broken(messages):
        raise TimeoutError

    out = send("1", "Need a website", broken)
    assert out["status"] == "Handed Over"
    assert any(a["action"] == "error" for a in history(out["lead_id"]))


def test_automated_messages_are_capped():
    for i in range(5):
        out = send(str(i), "Need a website", llm())

    sent = [a for a in history(out["lead_id"]) if a["action"] == "message_sent"]
    assert len(sent) == 3


def test_incomplete_lead_is_scored_conservatively_and_audited():
    out = send("1", "Need a website", llm(budget_inr=None))
    audit = next(a for a in history(out["lead_id"]) if a["action"] == "extraction")

    assert out["score"] == "Cold"
    assert audit["detail"]["prompt_version"] and audit["detail"]["model"]