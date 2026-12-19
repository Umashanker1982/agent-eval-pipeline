"""Workflow on the OpenAI Responses API (direct, without the Agents SDK abstraction):
Escalation summary for a human supervisor.

  1st call: responses.create with the conversation transcript + a JSON schema (structured output)
            -> escalation summary {intent, customer_impact, actions_taken, recommended_next_step, priority}
  2nd call: responses.create(previous_response_id=...) -> a short customer-facing follow-up,
            reusing the server-side conversation state instead of resending the transcript.
"""
import json, os
from openai import OpenAI

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "intent": {"type": "string"}, "customer_impact": {"type": "string"},
        "actions_taken": {"type": "array", "items": {"type": "string"}},
        "recommended_next_step": {"type": "string"},
        "priority": {"type": "string", "enum": ["low", "medium", "high"]},
    },
    "required": ["intent", "customer_impact", "actions_taken", "recommended_next_step", "priority"],
}


def escalation_summary(transcript: str, model: str | None = None) -> dict:
    client = OpenAI()
    model = model or os.environ.get("OPENAI_MODEL", "gpt-5-mini")
    first = client.responses.create(
        model=model,
        instructions="You summarise support conversations for a human supervisor. Be factual; only use what is in the transcript.",
        input=f"Summarise this support conversation for escalation:\n\n{transcript}",
        text={"format": {"type": "json_schema", "name": "escalation_summary", "schema": SCHEMA, "strict": True}},
        store=True,
    )
    summary = json.loads(first.output_text)
    second = client.responses.create(
        model=model, previous_response_id=first.id,
        input="Now write a 2-sentence follow-up message to the customer confirming what happens next.",
    )
    return {"response_ids": [first.id, second.id], "summary": summary, "customer_follow_up": second.output_text,
            "usage": {"first": first.usage.model_dump() if first.usage else None, "second": second.usage.model_dump() if second.usage else None}}
