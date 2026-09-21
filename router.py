"""Two-way LiteLLM intake router. A null route requests clarification, not a third pipeline."""
import json
from typing import Literal
from openai import APIError
from llm_provider import create_client, completion_options
from pydantic import BaseModel, ConfigDict, Field, model_validator

CLARIFICATION = (
    "Are you seeking help for injuries or losses suffered by you/the person you represent, "
    "or help responding to an allegation or complaint against that person?"
)

SYSTEM = """Choose the intake for a road accident account: victim or accused ONLY.
If desired help clearly selects one side, choose that side.
If the account is insufficient, return route=null and needs_clarification=true.
Supporting quotes must be nonempty exact substrings from one supplied user answer.
Return only the required JSON."""

class RouteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Literal["victim", "accused"] | None
    needs_clarification: bool
    reason: str = Field(min_length=1, max_length=600)
    supporting_quotes: list[str]

    @model_validator(mode="after")
    def coherent_decision(self):
        if self.needs_clarification != (self.route is None):
            raise ValueError("Clarification requires a null route; a chosen route must not request clarification")
        if self.route and not self.supporting_quotes:
            raise ValueError("A selected route requires evidence")
        return self

def routing_schema():
    schema = RouteDecision.model_json_schema()
    schema["additionalProperties"] = False
    schema["required"] = list(schema["properties"])
    return schema
