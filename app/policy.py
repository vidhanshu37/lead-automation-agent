import re
from typing import Literal

from pydantic import BaseModel

from app.extract import Extraction

MIN_CONFIDENCE = 0.6
MAX_CLARIFICATIONS = 2
HOT, WARM = 80, 45

OPT_OUT = re.compile(
    r"^\s*stop\W*$|\bunsubscribe\b|\bopt[ -]?out\b|\b(do not|don't|stop) (contact|messag|email|call)"
    r"|\b(message|msg|call|contact|email)\s+(mat|na|nahi)\s+(karo|kro|karna|bhejo)\b",  # Hinglish
    re.IGNORECASE,
)


class Decision(BaseModel):
    action: Literal["opt_out", "handover", "close", "clarify", "follow_up", "park"]
    reason: str
    score: Literal["Hot", "Warm", "Cold"] | None = None


def score_lead(e: Extraction) -> Decision:
    budget = 40 if e.budget_inr >= 100_000 else 25 if e.budget_inr >= 40_000 else 10
    timeline = 25 if e.timeline_days <= 30 else 15 if e.timeline_days <= 90 else 5
    intent = 25 if e.intent == "buy" else 10
    fit = 0 if e.service == "other" else 10

    total = budget + timeline + intent + fit
    reason = f"{total}/100: budget {budget}, timeline {timeline}, intent {intent}, fit {fit}"
    if total >= HOT:
        return Decision(action="handover", score="Hot", reason=reason)
    if total >= WARM:
        return Decision(action="follow_up", score="Warm", reason=reason)
    return Decision(action="park", score="Cold", reason=reason)


def decide(e: Extraction, message: str, clarifications: int = 0) -> Decision:
    # Order matters: safety checks run before any scoring.
    if e.wants_opt_out or OPT_OUT.search(message):
        return Decision(action="opt_out", reason="Lead asked not to be contacted")
    if e.sensitive_topic != "none":
        return Decision(action="handover", reason=f"Sensitive topic: {e.sensitive_topic}")
    if e.wants_human:
        return Decision(action="handover", reason="Lead asked for a human")
    if e.confidence < MIN_CONFIDENCE:
        return Decision(action="handover", reason=f"Low confidence: {e.confidence:.2f}")
    if e.intent == "spam":
        return Decision(action="close", reason="Spam")
    if e.intent == "support":
        return Decision(action="handover", reason="Support request, not a new sale")

    missing = [name for name, value in (
        ("service", None if e.service == "unknown" else e.service),
        ("budget", e.budget_inr),
        ("timeline", e.timeline_days),
    ) if value is None]
    if missing:
        reason = f"Missing: {', '.join(missing)}"
        if clarifications >= MAX_CLARIFICATIONS:
            return Decision(action="handover", reason=f"{reason} after {clarifications} questions")
        return Decision(action="clarify", reason=reason)

    return score_lead(e)