import json

import pytest

from app.extract import ExtractionError, extract

VALID = json.dumps({
    "service": "website", "budget_inr": 50000, "timeline_days": 30, "intent": "buy",
    "email": None, "phone": None, "wants_human": False, "wants_opt_out": False,
    "sensitive_topic": "none", "confidence": 0.9, "summary": "Needs a website",
})


def fake_llm(*replies):
    queue = list(replies)
    return lambda messages: queue.pop(0)


def test_bad_output_is_repaired():
    assert extract("Need a site", fake_llm("not json", VALID)).budget_inr == 50000


def test_goes_to_human_review_after_failed_repair():
    with pytest.raises(ExtractionError):
        extract("Need a site", fake_llm("not json", "{}"))


def test_llm_failure_goes_to_human_review():
    def broken(messages):
        raise TimeoutError

    with pytest.raises(ExtractionError):
        extract("Need a site", broken)