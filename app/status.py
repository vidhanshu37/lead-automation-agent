ALLOWED = {
    "New": {"Qualifying", "Handed Over", "Opted-out"},
    "Qualifying": {"Scored", "Handed Over", "Opted-out"},
    "Scored": {"Qualifying", "Follow-up Sent", "Handed Over", "Closed", "Opted-out"},
    "Follow-up Sent": {"Qualifying", "Handed Over", "Closed", "Opted-out"},
    "Handed Over": {"Closed", "Opted-out"},
    "Closed": {"Opted-out"},
    "Opted-out": set(),
}


def check_transition(old: str, new: str) -> None:
    if new not in ALLOWED[old]:
        raise ValueError(f"Invalid status change: {old} -> {new}")