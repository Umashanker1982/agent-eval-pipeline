"""Function tools for the specialist agents, with tool guardrails on the sensitive ones."""
import json
from agents import function_tool, tool_input_guardrail, tool_output_guardrail, ToolGuardrailFunctionOutput
from .data import CUSTOMERS, INVOICES, SERVICES, TICKETS

MAX_AUTO_REFUND = 100.0


# ---------- tool guardrails ----------
@tool_input_guardrail
def refund_policy_guard(data):
    """Tool INPUT guardrail: block refunds over the auto-refund cap or for unverified customers."""
    args = json.loads(data.context.tool_arguments or "{}")
    inv = INVOICES.get(args.get("invoice_id", ""), {})
    cust = CUSTOMERS.get(inv.get("customer", ""), {})
    if float(args.get("amount", 0)) > MAX_AUTO_REFUND:
        return ToolGuardrailFunctionOutput.reject_content(f"Refunds over ${MAX_AUTO_REFUND:.0f} need a human billing specialist. Escalate instead.")
    if inv and not cust.get("verified"):
        return ToolGuardrailFunctionOutput.reject_content("Customer identity is not verified; refunds require a verified account.")
    return ToolGuardrailFunctionOutput.allow()


@tool_output_guardrail
def no_full_email_guard(data):
    """Tool OUTPUT guardrail: never pass full email addresses back to the model."""
    out = str(data.output)
    if "@" in out:
        return ToolGuardrailFunctionOutput.reject_content("Tool output contained a full email address and was withheld; use the masked account view.")
    return ToolGuardrailFunctionOutput.allow()


# ---------- billing ----------
@function_tool
def get_invoice(invoice_id: str) -> str:
    """Look up an invoice by ID (e.g. INV-9001): amount, status, number of charges, date."""
    return json.dumps(INVOICES.get(invoice_id) or {"error": "invoice not found"})


@function_tool(tool_input_guardrails=[refund_policy_guard])
def issue_refund(invoice_id: str, amount: float, reason: str) -> str:
    """Refund part or all of an invoice. Allowed only for verified customers and amounts up to $100."""
    inv = INVOICES.get(invoice_id)
    if not inv:
        return json.dumps({"error": "invoice not found"})
    inv["status"] = "partially_refunded"
    return json.dumps({"invoice_id": invoice_id, "refunded": amount, "reason": reason, "eta": "5-7 business days"})


# ---------- technical ----------
@function_tool
def check_service_status(component: str) -> str:
    """Current status of a product component: api, dashboard or exports."""
    return json.dumps({"component": component, "status": SERVICES.get(component.lower(), "unknown component")})


@function_tool
def create_bug_ticket(summary: str, severity: str, steps_to_reproduce: str) -> str:
    """Create an engineering bug ticket. severity: low, medium, high."""
    tid = f"BUG-{4100 + len(TICKETS)}"
    TICKETS.append({"id": tid, "summary": summary, "severity": severity})
    return json.dumps({"ticket_id": tid, "severity": severity, "status": "triaged"})


# ---------- account ----------
@function_tool(tool_output_guardrails=[no_full_email_guard])
def get_account_raw(customer_id: str) -> str:
    """Raw account record (internal). Prefer get_account."""
    return json.dumps(CUSTOMERS.get(customer_id) or {"error": "not found"})


@function_tool
def get_account(customer_id: str) -> str:
    """Account summary for a customer ID (e.g. CUST-100): name, plan, masked email, verification status."""
    c = CUSTOMERS.get(customer_id)
    if not c:
        return json.dumps({"error": "not found"})
    user, dom = c["email"].split("@")
    return json.dumps({"name": c["name"], "plan": c["plan"], "email": f"{user[0]}***@{dom}", "verified": c["verified"]})


@function_tool
def change_plan(customer_id: str, new_plan: str) -> str:
    """Change a customer's subscription plan: Starter, Pro or Enterprise."""
    if customer_id not in CUSTOMERS:
        return json.dumps({"error": "not found"})
    old = CUSTOMERS[customer_id]["plan"]; CUSTOMERS[customer_id]["plan"] = new_plan
    return json.dumps({"customer_id": customer_id, "old_plan": old, "new_plan": new_plan, "effective": "next billing cycle"})
