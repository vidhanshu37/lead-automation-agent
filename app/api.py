from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db import activities, engine, init_db, leads
from app.normalize import from_instagram, from_website
from app.workflow import history, process


class InstagramEvent(BaseModel):
    event_id: str
    username: str = Field(min_length=1)
    email: str | None = None
    phone: str | None = None
    text: str = Field(min_length=1, max_length=4000)


class WebsiteEvent(BaseModel):
    event_id: str
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    instagram_handle: str | None = None
    message: str = Field(min_length=1, max_length=4000)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Lead Automation Agent", lifespan=lifespan)


def rows(query) -> list[dict]:
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(query).mappings()]


@app.post("/webhooks/instagram")
def instagram(event: InstagramEvent):
    return process(from_instagram(event.model_dump()))


@app.post("/webhooks/website")
def website(event: WebsiteEvent):
    return process(from_website(event.model_dump()))


@app.get("/leads")
def list_leads():
    return rows(select(leads).order_by(leads.c.created_at.desc()))


@app.get("/leads/{lead_id}")
def lead_detail(lead_id: str):
    found = rows(select(leads).where(leads.c.id == lead_id))
    if not found:
        raise HTTPException(404, "Lead not found")
    return {**found[0], "history": [dict(a) for a in history(lead_id)]}


@app.get("/errors")
def error_queue():
    return rows(select(activities).where(activities.c.action == "error"))