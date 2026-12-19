"""Model configuration.

- If OPENAI_API_KEY is set, agents run on OpenAI models through the Responses API (the Agents SDK default).
- Otherwise they run on Claude through the Agents SDK's LiteLLM extension (course gateway key), so the
  whole system still works. The Responses API workflow (triage/responses_workflow.py) always uses OpenAI.
"""
import os
from dotenv import load_dotenv
from agents import ModelSettings, add_trace_processor, set_trace_processors
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
OPENAI = bool(os.environ.get("OPENAI_API_KEY"))
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5-mini")


def model_and_settings():
    if OPENAI:
        from agents import OpenAIResponsesModel
        from openai import AsyncOpenAI
        return OpenAIResponsesModel(model=OPENAI_MODEL, openai_client=AsyncOpenAI()), ModelSettings()
    from agents.extensions.models.litellm_model import LitellmModel
    m = LitellmModel(model="anthropic/" + os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5"),
                     base_url=os.environ.get("ANTHROPIC_BASE_URL") or None, api_key=os.environ["ANTHROPIC_API_KEY"])
    return m, ModelSettings(extra_headers={"Accept-Encoding": "identity"})  # gateway quirk


def provider_label() -> str:
    return f"OpenAI {OPENAI_MODEL} (Responses API)" if OPENAI else f"Claude {os.environ.get('CLAUDE_MODEL','claude-haiku-5-5')} via LiteLLM"


def setup_tracing():
    """Always record traces locally; also send them to the OpenAI Traces dashboard when an OpenAI key exists."""
    from .tracing_local import LocalTraceExporter
    exporter = LocalTraceExporter()
    if OPENAI:
        add_trace_processor(exporter)          # keep the default OpenAI exporter too
    else:
        set_trace_processors([exporter])       # no key: local only (avoids failed uploads)
    return exporter
