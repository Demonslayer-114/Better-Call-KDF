"""State, merge policy, deterministic scheduling — work in progress."""
import copy, datetime as dt, json, re, uuid
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
if __package__:
    from .questions import QUESTIONS, INDEX
else:
    from questions import QUESTIONS, INDEX

class Update(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str
    person_id: str | None = None
    value: str | bool | None
    status: Literal["answered", "partial", "unknown", "declined", "not_applicable"]
    quote: str
    correction: bool = False

class NewPerson(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    label: str
    quote: str

class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    people: list[NewPerson] = Field(default_factory=list)
    updates: list[Update] = Field(default_factory=list)
    emergency: bool = False
    emergency_quote: str | None = None

TERMINAL = {"answered", "unknown", "declined", "not_applicable"}

def empty_field():
    return {"value": None, "status": "unanswered", "history": [], "clarifications": 0}

def new_case():
    return {
        "schema_version": 1, "id": str(uuid.uuid4()),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "fields": {q.key: empty_field() for q in QUESTIONS if not q.person},
        "people": {}, "messages": [], "emergency": False, "reviewed": False,
        "incident_summary": None,
    }

def get_field(state, key, person_id=None):
    return state["people"][person_id]["fields"][key] if person_id else state["fields"][key]

def normalize(q, value, status):
    if status in {"unknown", "declined", "not_applicable"}:
        if value is not None:
            raise ValueError(f"{q.key}: unresolved statuses require null values")
        return None, status
    if q.kind == "bool":
        if type(value) is not bool:
            raise ValueError(f"{q.key} must be a JSON boolean")
    else:
        if isinstance(value, bool):
            value = "Yes" if value else "No"
        elif not isinstance(value, str) or not value.strip():
            raise ValueError(f"{q.key} requires nonempty text")
    return value, status
