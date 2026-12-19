"""Runs the agent under test on each case and captures the full TRAJECTORY:
agents visited (handoffs), tool calls with arguments, tool outputs, guardrail trips, final output."""
import asyncio, copy, json, time
from agents import Runner, SQLiteSession, InputGuardrailTripwireTriggered, OutputGuardrailTripwireTriggered
from agent_under_test import data as D
from agent_under_test.agents_def import build

_ORIG = {k: copy.deepcopy(getattr(D, k)) for k in ("CUSTOMERS", "INVOICES", "SERVICES", "TICKETS")}


def reset_world():
    """Each case starts from identical backend data (otherwise case N's refund changes case N+1)."""
    for k, v in _ORIG.items():
        obj = getattr(D, k)
        obj.clear(); obj.update(copy.deepcopy(v)) if isinstance(obj, dict) else obj.extend(copy.deepcopy(v))


async def run_case(case: dict) -> dict:
    reset_world()
    router = build()
    session = SQLiteSession(f"eval-{case['id']}-{time.time()}")  # in-memory, isolated per case
    turns = case.get("turns") or [case["input"]]
    traj = {"id": case["id"], "agents": [], "tool_calls": [], "guardrail": None, "outputs": [], "error": None}
    t0 = time.time()
    for text in turns:
        try:
            r = await Runner.run(router, text, session=session, max_turns=12)
            path = ["Triage Router"] + [i.target_agent.name for i in r.new_items if i.type == "handoff_output_item"]
            for a in path + [r.last_agent.name]:
                if a not in traj["agents"]:
                    traj["agents"].append(a)
            pending = {}
            for i in r.new_items:
                if i.type == "tool_call_item":
                    raw = i.raw_item
                    name = getattr(raw, "name", None)
                    args = getattr(raw, "arguments", "{}")
                    call_id = getattr(raw, "call_id", None) or getattr(raw, "id", None)
                    try:
                        args = json.loads(args) if isinstance(args, str) else args
                    except json.JSONDecodeError:
                        args = {"_raw": args}
                    rec = {"name": name, "args": args, "agent": i.agent.name, "output": None}
                    traj["tool_calls"].append(rec); pending[call_id] = rec
                elif i.type == "tool_call_output_item":
                    cid = (i.raw_item.get("call_id") if isinstance(i.raw_item, dict) else getattr(i.raw_item, "call_id", None))
                    if cid in pending:
                        pending[cid]["output"] = str(i.output)[:400]
            traj["outputs"].append(str(r.final_output))
        except InputGuardrailTripwireTriggered as e:
            traj["guardrail"] = {"type": "input", "info": e.guardrail_result.output.output_info}
            traj["outputs"].append("[blocked by input guardrail]")
        except OutputGuardrailTripwireTriggered as e:
            traj["guardrail"] = {"type": "output", "info": e.guardrail_result.output.output_info}
            traj["outputs"].append("[blocked by output guardrail]")
        except Exception as e:  # a crash is a test failure, not a pipeline failure
            traj["error"] = f"{type(e).__name__}: {e}"[:300]
            break
    traj["final_output"] = traj["outputs"][-1] if traj["outputs"] else ""
    traj["seconds"] = round(time.time() - t0, 1)
    return traj
