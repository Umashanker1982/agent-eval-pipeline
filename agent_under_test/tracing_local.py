"""Local trace exporter: records every span (agent, handoff, tool call, guardrail, model response) to
traces/<trace_id>.jsonl and renders a readable tree. Works alongside the OpenAI trace dashboard when an
OpenAI key is configured, and on its own when it is not."""
import json, time
from pathlib import Path
from agents import TracingProcessor

DIR = Path(__file__).resolve().parent.parent / "traces"


class LocalTraceExporter(TracingProcessor):
    def __init__(self):
        DIR.mkdir(exist_ok=True)
        self.files = {}

    def on_trace_start(self, trace):
        self.files[trace.trace_id] = DIR / f"{trace.trace_id}.jsonl"
        self._write(trace.trace_id, {"kind": "trace", "name": trace.name, "trace_id": trace.trace_id, "ts": time.time()})

    def on_trace_end(self, trace): pass

    def on_span_start(self, span): pass

    def on_span_end(self, span):
        d = span.span_data
        rec = {"kind": "span", "type": d.type, "span_id": span.span_id, "parent_id": span.parent_id,
               "started": span.started_at, "ended": span.ended_at, "error": span.error}
        for k in ("name", "from_agent", "to_agent", "input", "output", "triggered", "tools", "handoffs"):
            v = getattr(d, k, None)
            if v is not None:
                rec[k] = v if isinstance(v, (str, bool, int, float, list, dict)) else str(v)
        if d.type == "function":
            rec["input"], rec["output"] = str(getattr(d, "input", ""))[:300], str(getattr(d, "output", ""))[:300]
        self._write(span.trace_id, rec)

    def _write(self, tid, rec):
        p = self.files.get(tid) or DIR / f"{tid}.jsonl"
        with p.open("a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    def shutdown(self): pass
    def force_flush(self): pass


def render_tree(trace_file: Path) -> str:
    """Indented text tree of a trace (used in results/traces.md)."""
    rows = [json.loads(l) for l in trace_file.read_text().splitlines()]
    head = rows[0]; spans = [r for r in rows if r["kind"] == "span"]
    kids = {}
    for s in spans:
        kids.setdefault(s["parent_id"], []).append(s)
    lines = [f"TRACE {head['name']}  ({head['trace_id']})"]

    def label(s):
        t = s["type"]
        if t == "agent": return f"🤖 agent: {s.get('name')}  tools={s.get('tools')}  handoffs={s.get('handoffs')}"
        if t == "handoff": return f"🔀 handoff: {s.get('from_agent')} → {s.get('to_agent')}"
        if t == "function": return f"🔧 tool: {s.get('name')}  in={s.get('input')}  out={str(s.get('output'))[:120]}"
        if t == "guardrail": return f"🛡️ guardrail: {s.get('name')}  triggered={s.get('triggered')}"
        if t in ("response", "generation"): return "💬 model call"
        return t

    def walk(pid, depth):
        for s in sorted(kids.get(pid, []), key=lambda x: x["started"] or ""):
            ms = ""
            try:
                from datetime import datetime
                ms = f"  [{(datetime.fromisoformat(s['ended']) - datetime.fromisoformat(s['started'])).total_seconds():.2f}s]"
            except Exception:
                pass
            err = f"  ERROR={s['error']}" if s.get("error") else ""
            lines.append("  " * depth + "└─ " + label(s) + ms + err)
            walk(s["span_id"], depth + 1)
    walk(None, 1)
    return "\n".join(lines)
