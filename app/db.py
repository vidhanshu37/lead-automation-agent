import os
import uuid

from sqlalchemy import (JSON, Column, DateTime, Float, ForeignKey, Integer, MetaData,
                        String, Table, create_engine, func, insert, or_, select, update)
from sqlalchemy.exc import IntegrityError

from app.schemas import Lead
from app.status import check_transition

# Local default is SQLite; set DATABASE_URL to use Supabase Postgres.
engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///leads.db"))
meta = MetaData()

CONTACT_FIELDS = ("email", "phone", "instagram_handle")

leads = Table(
    "leads", meta,
    Column("id", String(36), primary_key=True),
    Column("source", String(20), nullable=False),
    Column("name", String),
    Column("email", String, unique=True),
    Column("phone", String, unique=True),
    Column("instagram_handle", String, unique=True),
    Column("extracted", JSON),
    Column("score", String(10)),
    Column("reason", String),
    Column("confidence", Float),
    Column("status", String(20), nullable=False, default="New"),
    Column("owner", String, nullable=False, default="agent"),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)

events = Table(  # primary key on event_id gives idempotency
    "events", meta,
    Column("event_id", String, primary_key=True),
    Column("lead_id", String(36), ForeignKey("leads.id")),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
)

activities = Table(
    "activities", meta,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("lead_id", String(36), ForeignKey("leads.id"), nullable=False),
    Column("action", String, nullable=False),
    Column("detail", JSON),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
)


def init_db() -> None:
    meta.create_all(engine)


def log(conn, lead_id: str, action: str, detail: dict) -> None:
    conn.execute(insert(activities).values(lead_id=lead_id, action=action, detail=detail))


def ingest(lead: Lead) -> tuple[str, str]:
    """Returns (lead_id, result): result is 'created', 'merged' or 'duplicate_event'."""
    try:
        with engine.begin() as conn:  # one transaction: all or nothing
            seen = conn.execute(select(events.c.lead_id)
                                .where(events.c.event_id == lead.event_id)).first()
            if seen:
                return seen.lead_id, "duplicate_event"

            contacts = {f: getattr(lead, f) for f in CONTACT_FIELDS if getattr(lead, f)}
            matches = []
            if contacts:
                matches = conn.execute(
                    select(leads)
                    .where(or_(*[leads.c[f] == v for f, v in contacts.items()]))
                    .order_by(leads.c.created_at)
                ).mappings().all()

            if not matches:
                lead_id, result = str(uuid.uuid4()), "created"
                conn.execute(insert(leads).values(
                    id=lead_id, source=lead.source, name=lead.name, **contacts))
            else:
                current, lead_id, result = matches[0], matches[0]["id"], "merged"
                taken = {f for f, v in contacts.items() for m in matches if m[f] == v}
                fill = {f: v for f, v in contacts.items() if not current[f] and f not in taken}
                if lead.name and not current["name"]:
                    fill["name"] = lead.name
                if fill:
                    conn.execute(update(leads).where(leads.c.id == lead_id).values(**fill))
                if len(matches) > 1:  # contacts point at different people: human should check
                    log(conn, lead_id, "possible_duplicate",
                        {"other_ids": [m["id"] for m in matches[1:]]})

            conn.execute(insert(events).values(event_id=lead.event_id, lead_id=lead_id))
            log(conn, lead_id, result,
                {"source": lead.source, "event_id": lead.event_id, "message": lead.message})
            return lead_id, result
    except IntegrityError:
        # A parallel request inserted the same event or contact first: run again.
        return ingest(lead)


def set_status(lead_id: str, new: str) -> None:
    with engine.begin() as conn:
        old = conn.execute(select(leads.c.status).where(leads.c.id == lead_id)).scalar_one()
        check_transition(old, new)
        conn.execute(update(leads).where(leads.c.id == lead_id).values(status=new))
        log(conn, lead_id, "status", {"from": old, "to": new})