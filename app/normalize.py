import re

from app.schemas import Lead


def clean_email(value: str | None) -> str | None:
    return value.strip().lower() if value and value.strip() else None


def clean_phone(value: str | None) -> str | None:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 10:  # assumption: 10 digits = Indian number
        digits = "91" + digits
    return digits if len(digits) >= 11 else None


def clean_handle(value: str | None) -> str | None:
    handle = (value or "").strip().lstrip("@").lower()
    return handle or None


def from_instagram(payload: dict) -> Lead:
    return Lead(
        event_id=f"instagram:{payload['event_id']}",
        source="instagram",
        instagram_handle=clean_handle(payload["username"]),
        email=clean_email(payload.get("email")),
        phone=clean_phone(payload.get("phone")),
        message=payload["text"],
    )


def from_website(payload: dict) -> Lead:
    return Lead(
        event_id=f"website:{payload['event_id']}",
        source="website",
        name=payload.get("name"),
        email=clean_email(payload.get("email")),
        phone=clean_phone(payload.get("phone")),
        instagram_handle=clean_handle(payload.get("instagram_handle")),
        message=payload["message"],
    )