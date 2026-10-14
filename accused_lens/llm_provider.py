"""Shared LiteLLM client used by accused_lens and root. so both sub-apps and the root share one LiteLLM client factory."""
import os
from openai import OpenAI

def create_client(api_key: str):
    base_url = os.getenv("LLM_BASE_URL", "https://litellm-hackathon.penpencil.guru")
    return OpenAI(api_key=api_key, base_url=base_url)

def completion_options() -> dict:
    team = os.getenv("LLM_TEAM_CODE", "")
    opts: dict = {"reasoning_effort": "low"}
    if team:
        opts["metadata"] = {"team_code": team}
    return opts
