"""Central Nyaya Lens app — routing and shared intake. Voice UI pending."""
import json, os
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv
from intake import OPENING_QUESTION, get_pipeline, initialize_case, restore_case, switch_case
from router import CLARIFICATION, route_query

load_dotenv(Path(__file__).with_name(".env"))
st.set_page_config(page_title="Nyaya Lens", page_icon="⚖️", layout="wide")
st.title("Nyaya Lens")
st.caption("Multilingual road accident intake — routing integration complete")

with st.sidebar:
    api_key = st.text_input("LiteLLM API Key", type="password").strip()
    model   = st.text_input("Model", value=os.getenv("LLM_MODEL", "gpt-6-luna")).strip()
    consent = st.checkbox("I agree to send this intake to LiteLLM.")

if not consent or not api_key:
    st.info("Enter your API key and accept the consent to begin.")
    st.stop()

st.info("Routing engine ready. Full intake UI and voice controls coming next.")
