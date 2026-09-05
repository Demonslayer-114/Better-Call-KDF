"""Validated state, merge policy, deterministic scheduling and attributed reports."""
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
    id: str; label: str; quote: str

class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    people: list[NewPerson] = Field(default_factory=list)
    updates: list[Update] = Field(default_factory=list)
    emergency: bool = False
    emergency_quote: str | None = None

INTRO = ("Hello, I\u2019m Nyaya Lens. I\u2019ll organize your road accident account for lawyer review. "
         "You can say \u201cI don\u2019t know\u201d or skip any question. "
         "What name would you like me to use?")
TERMINAL = {"answered", "unknown", "declined", "not_applicable"}

def empty_field():
    return {"value": None, "status": "unanswered", "history": [], "clarifications": 0}

def new_case():
    return {"schema_version": 1, "id": str(uuid.uuid4()),
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "fields": {q.key: empty_field() for q in QUESTIONS if not q.person},
            "people": {}, "messages": [], "emergency": False, "reviewed": False,
            "incident_summary": None}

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
    if q.kind == "date":
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            import datetime as _dt; _dt.date.fromisoformat(value)
        else:
            status = "partial"
    if q.kind == "time":
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?:\s+approximately)?", value):
            status = "partial"
    return value, status

def _resolve_quote(quote: str, text: str) -> str | None:
    if not quote or not quote.strip():
        return None
    q = quote.strip()
    if q in text:
        return q
    tl, ql = text.lower(), q.lower()
    idx = tl.find(ql)
    if idx != -1:
        return text[idx: idx + len(q)]
    return None

def _is_same_person(label1: str, label2: str) -> bool:
    l1 = (label1 or "").strip().lower()
    l2 = (label2 or "").strip().lower()
    return bool(l1 and l2 and (l1 == l2 or l1 in l2 or l2 in l1))

def merge(state, result, message_id, text):
    """Transactional: rejected extraction never partially changes the case."""
    out = copy.deepcopy(state)
    seen = set()
    id_remap = {}
    for person in result.people:
        if not re.fullmatch(r"p[1-9]\d*", person.id):
            raise ValueError("Person IDs must be p1, p2, ...")
        if person.id in out["people"]:
            if _is_same_person(out["people"][person.id]["label"], person.label):
                continue
        existing_pid = next(
            (pid for pid, p in out["people"].items() if _is_same_person(p["label"], person.label)), None)
        if existing_pid:
            if person.id != existing_pid:
                id_remap[person.id] = existing_pid
            continue
        if not _resolve_quote(person.quote, text) or not person.label.strip():
            raise ValueError("New person must have a supporting quote")
        target_id = person.id
        if target_id in out["people"]:
            nums = [int(re.findall(r"\d+", pid)[0]) for pid in out["people"] if re.findall(r"\d+", pid)]
            target_id = f"p{max(nums + [0]) + 1}"
            id_remap[person.id] = target_id
        out["people"][target_id] = {"label": person.label.strip(), "source": message_id,
                                     "fields": {q.key: empty_field() for q in QUESTIONS if q.person}}
    for u in result.updates:
        pid = id_remap.get(u.person_id, u.person_id)
        q = INDEX.get(u.field)
        if q is None or q.person != (pid is not None):
            raise ValueError(f"{u.field}: unknown field or incorrect person scope")
        if pid and pid not in out["people"]:
            raise ValueError("Unknown person ID")
        identity = (pid, u.field)
        if identity in seen:
            raise ValueError("Duplicate field update")
        seen.add(identity)
        resolved = _resolve_quote(u.quote, text)
        if not resolved:
            raise ValueError(f"{u.field}: supporting quote must appear in your latest answer")
        value, status = normalize(q, u.value, u.status)
        f = get_field(out, u.field, pid)
        entry = {"value": value, "status": status, "source": message_id, "quote": resolved,
                 "correction": u.correction, "document_verified": False}
        previous = f["status"]
        f["history"].append(entry)
        if previous in {"answered", "conflicting"} and status in {"unknown", "declined", "not_applicable"} and not u.correction:
            continue
        if previous == "answered" and f["value"] != value and not u.correction:
            f["status"] = "conflicting"
        elif previous == "conflicting" and not u.correction:
            f["status"] = "conflicting"
        else:
            f["value"], f["status"] = value, status
            f["source"] = message_id
            f["clarifications"] = 0
    if result.emergency:
        if not _resolve_quote(result.emergency_quote, text):
            raise ValueError("Emergency needs supporting text")
        out["emergency"] = True
    out["incident_summary"] = None
    out["reviewed"] = False
    return out

def applicable(state, q, pid):
    if not q.parent:
        return True
    parent = get_field(state, q.parent, pid)
    parent_q = INDEX[q.parent]
    return parent["status"] == "answered" and (
        parent["value"] is True if parent_q.kind == "bool" else bool(parent["value"]))

def next_question(state):
    if state["emergency"]:
        return None
    for q in QUESTIONS:
        ids = list(state["people"]) if q.person else [None]
        for pid in ids:
            f = get_field(state, q.key, pid)
            if not applicable(state, q, pid) or f["status"] in TERMINAL:
                continue
            if f["clarifications"] >= 2:
                continue
            text = q.text.format(person=state["people"][pid]["label"] if pid else "")
            if f["status"] == "partial":
                text = f'You provided {f["value"]!r}. Please clarify the missing detail. ' + text
            if f["status"] == "conflicting":
                candidates = list(dict.fromkeys(str(h["value"]) for h in f["history"] if h["status"] in {"answered", "partial"}))
                text = "I have conflicting accounts: " + " / ".join(candidates) + ". Which is correct? " + text
            return {"key": q.key, "person_id": pid, "priority": q.priority, "text": text}
    return None

def process(state, text, extractor):
    asked = next_question(state)
    mid = f'm{len(state["messages"]) + 1}'
    result = extractor.extract(state, text, asked)
    out = merge(state, result, mid, text)
    out["messages"].append({"id": mid, "role": "user", "text": text, "question": asked,
                            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat()})
    if asked:
        f = get_field(out, asked["key"], asked["person_id"])
        if f["status"] not in TERMINAL:
            f["clarifications"] += 1
    return out

def skip(state):
    out = copy.deepcopy(state)
    q = next_question(out)
    if q:
        mid = f'm{len(out["messages"]) + 1}'
        f = get_field(out, q["key"], q["person_id"])
        f.update(value=None, status="declined", source=mid)
        f["history"].append({"value": None, "status": "declined", "source": mid,
                              "quote": "[Skip button]", "correction": False, "document_verified": False})
        out["messages"].append({"id": mid, "role": "user", "text": "[Skipped]", "question": q})
        out["incident_summary"] = None
        out["reviewed"] = False
    return out
