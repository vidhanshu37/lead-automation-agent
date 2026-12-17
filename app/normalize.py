import re

from app.schemas import Lead


def clean_email(value: str | None) -> str | None:
    return value.strip().lower() if value and value.strip() else None


def clean_phone(value: str | None) -> str | None:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 10: 
        digits = "91" + digits
    return digits if len(digits) >= 11 else None


def from_instagram(payload: dict) -> Lead:
    return Lead(
        event_id=f"instagram:{payload['event_id']}",
        source="instagram",
        instagram_handle=payload["username"].strip().lstrip("@").lower(),
        message=payload["text"],
    )


def from_website(payload: dict) -> Lead:
    return Lead(
        event_id=f"website:{payload['event_id']}",
        source="website",
        name=payload.get("name"),
        email=clean_email(payload.get("email")),
        phone=clean_phone(payload.get("phone")),
        message=payload["message"],
    )