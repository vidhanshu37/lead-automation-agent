import pytest

from app.db import ingest, set_status
from app.normalize import from_website


def website_lead(event_id: str, **fields):
    return from_website({"event_id": event_id, "message": "Need a website", **fields})


def test_repeated_event_is_ignored():
    lead = website_lead("1", email="riya@example.com")
    first_id, _ = ingest(lead)

    assert ingest(lead) == (first_id, "duplicate_event")


def test_same_phone_is_merged():
    first_id, _ = ingest(website_lead("1", phone="9876543210"))

    assert ingest(website_lead("2", phone="+91 98765-43210")) == (first_id, "merged")


def test_invalid_status_change_is_rejected():
    lead_id, _ = ingest(website_lead("1"))
    set_status(lead_id, "Qualifying")

    with pytest.raises(ValueError):
        set_status(lead_id, "Closed")


def test_instagram_and_website_resolve_to_one_lead():
    from app.normalize import from_instagram

    web_id, _ = ingest(website_lead("1", email="riya@example.com", instagram_handle="@Riya.Designs"))
    insta = from_instagram({"event_id": "2", "username": "riya.designs", "text": "Hi again"})

    assert ingest(insta) == (web_id, "merged")