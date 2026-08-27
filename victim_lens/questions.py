"""Question bank: order is deterministic; extraction can fill any field."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Question:
    key: str
    priority: int
    text: str
    kind: str = "text"
    parent: str | None = None
    person: bool = False

Q = Question
QUESTIONS = [
    Q("name", 0, "What name would you like me to use?"),
    Q("respondent_role", 0, "Were you involved yourself, or are you answering for someone else?"),
    Q("narrative", 1, "Please describe what happened, starting just before the accident."),
    Q("date", 1, "On what date did it happen? Please include the year.", "date"),
    Q("time", 1, "Approximately what time did it happen? Include AM or PM.", "time"),
    Q("location", 1, "Where did it happen? Include city, state, road and a nearby landmark."),
    Q("travel_role", 1, "Were you driving, a passenger, walking, or travelling another way?"),
    Q("people", 1, "Who was involved or injured? Please identify each person."),
    Q("injuries", 2, "What injuries did {person} suffer?", person=True),
    Q("treatment_received", 2, "Has {person} received medical treatment?", "bool", person=True),
    Q("hospital", 2, "Which hospital or clinic treated {person}?", parent="treatment_received", person=True),
    Q("hospitalized", 2, "Was {person} admitted as an inpatient?", "bool", parent="treatment_received", person=True),
]
INDEX = {q.key: q for q in QUESTIONS}
