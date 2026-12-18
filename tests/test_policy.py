import pytest

from app.extract import Extraction
from app.policy import decide


def facts(**changes) -> Extraction:
    base = dict(service="website", budget_inr=150_000, timeline_days=20, intent="buy",
                email=None, phone=None, wants_human=False, wants_opt_out=False,
                sensitive_topic="none", confidence=0.9, summary="s")
    return Extraction(**{**base, **changes})


@pytest.mark.parametrize("changes, action", [
    ({}, "handover"),
    ({"budget_inr": 50_000, "timeline_days": 60}, "follow_up"),
    ({"budget_inr": 5_000, "timeline_days": 200, "intent": "enquiry"}, "park"),
    ({"budget_inr": None}, "clarify"),
    ({"sensitive_topic": "refund"}, "handover"),
    ({"wants_human": True}, "handover"),
    ({"confidence": 0.3}, "handover"),
    ({"intent": "spam"}, "close"),
])
def test_routing(changes, action):
    assert decide(facts(**changes), "hello").action == action


@pytest.mark.parametrize("message", ["STOP", "please don't message me", "unsubscribe", "Mujhe aur message mat karo."])
def test_opt_out_is_caught_without_the_model(message):
    assert decide(facts(), message).action == "opt_out"


def test_stop_inside_a_sentence_is_not_opt_out():
    assert decide(facts(), "Help us stop losing customers").action == "handover"


def test_stops_asking_after_two_clarifications():
    assert decide(facts(budget_inr=None), "hi", clarifications=2).action == "handover"