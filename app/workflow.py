import os
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select, update

from app.db import activities, engine, ingest, leads, log, set_status
from app import extract as extraction
from app.extract import ExtractionError, call_groq, extract
from app.policy import OPT_OUT, Decision, decide
from app.schemas import Lead

MAX_MESSAGES = 3  # automated messages per lead
MEETING_LINK = os.getenv("MEETING_LINK", "https://meet.example.com/intro")

# Fixed templates: the model never writes to the lead, so it cannot promise prices.
TEMPLATES = {
    "clarify": "Thanks for reaching out! To help you, please share: {missing}.",
    "follow_up": "Thanks! Our team can help. Book a short call here: {link}",
    "handover": "Thanks! A team member will contact you shortly. You can also book: {link}",
}


class State(TypedDict, total=False):
    lead_id: str
    message: str
    llm: object
    decision: Decision


def get_lead(lead_id: str):
    with engine.connect() as conn:
        return conn.execute(select(leads).where(leads.c.id == lead_id)).mappings().one()


def history(lead_id: str) -> list:
    with engine.connect() as conn:
        return conn.execute(select(activities).where(activities.c.lead_id == lead_id)
                            .order_by(activities.c.id)).mappings().all()


def save(lead_id: str, **values) -> None:
    with engine.begin() as conn:
        conn.execute(update(leads).where(leads.c.id == lead_id).values(**values))


def record(lead_id: str, action: str, detail: dict) -> None:
    with engine.begin() as conn:
        log(conn, lead_id, action, detail)


def guard(state: State) -> State:
    """Cheap checks that must run before any LLM call."""
    status = get_lead(state["lead_id"])["status"]
    if status == "Opted-out":
        return {"decision": Decision(action="opt_out", reason="Already opted out")}
    if OPT_OUT.search(state["message"]):
        return {"decision": Decision(action="opt_out", reason="Lead asked not to be contacted")}
    if status in ("Handed Over", "Closed"):
        return {"decision": Decision(action="handover", reason="Lead is already with a human")}
    return {}


def qualify(state: State) -> State:
    lead_id = state["lead_id"]
    if get_lead(lead_id)["status"] != "Qualifying":
        set_status(lead_id, "Qualifying")
    past = history(lead_id)
    # Use the whole conversation, so answers to our questions add to earlier facts.
    conversation = "\n".join(a["detail"]["message"] for a in past
                             if a["action"] in ("created", "merged"))
    try:
        facts = extract(conversation, state["llm"])
    except ExtractionError as exc:
        record(lead_id, "error", {"reason": str(exc)})
        return {"decision": Decision(action="handover", reason=str(exc))}
    save(lead_id, extracted=facts.model_dump(), confidence=facts.confidence)
    record(lead_id, "extraction", {"model": extraction.MODEL, "prompt_version": extraction.PROMPT_VERSION,
                                   "output": facts.model_dump()})
    asked = sum(a["action"] == "message_sent" and a["detail"]["kind"] == "clarify" for a in past)
    return {"decision": decide(facts, state["message"], asked)}


def send(lead_id: str, kind: str, missing: str = "") -> None:
    if sum(a["action"] == "message_sent" for a in history(lead_id)) >= MAX_MESSAGES:
        record(lead_id, "message_blocked", {"kind": kind, "limit": MAX_MESSAGES})
        return
    text = TEMPLATES[kind].format(link=MEETING_LINK, missing=missing)
    record(lead_id, "message_sent", {"kind": kind, "text": text, "simulated": True})


def act(state: State) -> State:
    lead_id, d = state["lead_id"], state["decision"]
    status = get_lead(lead_id)["status"]
    record(lead_id, "decision", d.model_dump())
    if status == "Opted-out":
        return {}
    if d.action == "opt_out":
        set_status(lead_id, "Opted-out")
        return {}
    if status in ("Handed Over", "Closed"):  # no automated replies after handover
        return {}

    # An incomplete lead is scored conservatively until the missing facts arrive.
    score = "Cold" if d.action == "clarify" else d.score
    save(lead_id, reason=d.reason, score=score)
    if d.action == "clarify":
        send(lead_id, "clarify", d.reason.removeprefix("Missing: "))
    elif d.action == "handover":
        set_status(lead_id, "Handed Over")
        save(lead_id, owner="sales")
        send(lead_id, "handover")
    else:
        set_status(lead_id, "Scored")
        if d.action == "follow_up":
            send(lead_id, "follow_up")
            set_status(lead_id, "Follow-up Sent")
        elif d.action == "close":
            set_status(lead_id, "Closed")
        # "park": stays Scored with its reason, so a later reply can re-qualify it
    return {}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("guard", guard)
    graph.add_node("qualify", qualify)
    graph.add_node("act", act)
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", lambda s: "act" if "decision" in s else "qualify",
                                ["act", "qualify"])
    graph.add_edge("qualify", "act")
    graph.add_edge("act", END)
    return graph.compile()


workflow = build_graph()


def process(lead: Lead, llm=call_groq) -> dict:
    lead_id, result = ingest(lead)
    if result != "duplicate_event":
        try:
            workflow.invoke({"lead_id": lead_id, "message": lead.message, "llm": llm})
        except Exception as exc:  # never lose a lead: queue it for a human
            record(lead_id, "error", {"reason": type(exc).__name__, "event_id": lead.event_id})
    row = get_lead(lead_id)
    return {"lead_id": lead_id, "result": result, "status": row["status"],
            "score": row["score"], "reason": row["reason"]}