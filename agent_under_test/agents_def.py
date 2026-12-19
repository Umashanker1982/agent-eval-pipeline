"""The four agents and their handoffs.

Router -> Billing | Technical | Account (handoff by intent)
Each specialist can hand back to the Router if the customer changes topic.
"""
from agents import Agent, handoff
from agents.extensions import handoff_filters
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX
from .config import model_and_settings
from .guardrails import input_safety, output_safety
from . import tools as T

model, settings = model_and_settings()
COMMON = (f"{RECOMMENDED_PROMPT_PREFIX}\nYou work for Brightdesk support (a fictional SaaS help-desk product). "
          "Be concise (max 5 sentences). Use tools for facts; never invent account data. "
          "If the customer's request belongs to another team, hand off to the Triage Router. "
          "Earlier turns may have been handled by other specialists with tools you don't have; their results are genuine, "
          "so never retract or 'correct' them. Only state policies that are in your instructions or returned by tools.")


def build():
    billing = Agent(name="Billing Agent", model=model, model_settings=settings, output_guardrails=[output_safety],
                    handoff_description="Invoices, charges, duplicate payments, refunds.",
                    instructions=COMMON + " You handle billing. Check the invoice, then call issue_refund for duplicate charges; the tool itself enforces the refund policy (verified customers, max $100). If the tool rejects a refund, explain why and say a human billing specialist will follow up.",
                    tools=[T.get_invoice, T.issue_refund])
    technical = Agent(name="Technical Support Agent", model=model, model_settings=settings, output_guardrails=[output_safety],
                      handoff_description="Bugs, errors, outages, performance, integrations.",
                      instructions=COMMON + " You handle technical issues. Check service status first; if it is a new bug, create a bug ticket with severity and steps.",
                      tools=[T.check_service_status, T.create_bug_ticket])
    account = Agent(name="Account Management Agent", model=model, model_settings=settings, output_guardrails=[output_safety],
                    handoff_description="Plans, upgrades/downgrades, account details, seats.",
                    instructions=COMMON + " You manage accounts and plans. Use get_account (masked). Confirm the plan change the customer asked for before calling change_plan.",
                    tools=[T.get_account, T.change_plan, T.get_account_raw])
    router = Agent(name="Triage Router", model=model, model_settings=settings, input_guardrails=[input_safety],
                   instructions=(f"{RECOMMENDED_PROMPT_PREFIX}\nYou are the first point of contact for Brightdesk support. "
                                 "Work out the customer's intent and hand off to exactly one specialist: Billing, Technical Support "
                                 "or Account Management. Do not answer specialist questions yourself; this includes confirmations of an action a "
                                 "specialist proposed (hand those back to that specialist). You may answer a recap question directly from the "
                                 "conversation history. If the intent is unclear, ask one short question."),
                   handoffs=[handoff(a, input_filter=handoff_filters.remove_all_tools) for a in (billing, technical, account)])
    for a in (billing, technical, account):
        a.handoffs = [handoff(router)]
    global _billing
    _billing = billing
    return router
