"""Relay — AI-mediated coaching platform (Wysa Technical Product Intern, Problem 1).

User and trainer never interact directly. The AI sits between them:
intake -> trainer brief -> trainer roadmap -> AI executes -> coverage report + memory curation.
"""
import json
import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, llm, prompts

app = FastAPI(title="Relay")


@app.on_event("startup")
def _startup():
    # Ensure schema exists on every (re)start — protects against a deleted/corrupt db file.
    db.init()


db.init()

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


# ---------- pages ----------
@app.get("/")
def user_page():
    return FileResponse(STATIC + "/user.html")


@app.get("/trainer")
def trainer_page():
    return FileResponse(STATIC + "/trainer.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


# ---------- state ----------
@app.get("/api/state")
def state():
    return {
        "day": int(db.get_state("day")),
        "phase": db.get_state("phase"),
        "llm_mode": "mock" if llm.MOCK else "live",
    }


class ChatIn(BaseModel):
    message: str


# ---------- user chat ----------
@app.post("/api/chat")
def chat(body: ChatIn):
    day = int(db.get_state("day"))
    if db.get_state("phase") != "chat":
        return {"reply": "Today's session is wrapped. Please check back tomorrow.", "safety": False}

    msg = body.message.strip()
    db.add_message(day, "user", msg)

    # Safety layer: crisis keyword check runs BEFORE any LLM call.
    lowered = msg.lower()
    if any(k in lowered for k in prompts.CRISIS_KEYWORDS):
        db.add_memory("short_term", "safety_flag", f"Day {day}: possible crisis language detected", day)
        db.add_message(day, "assistant", prompts.SAFETY_RESPONSE)
        return {"reply": prompts.SAFETY_RESPONSE, "safety": True}

    history = [{"role": m["role"], "content": m["content"]}
               for m in db.get_transcript(day)]

    if day == 0:
        system, tag = prompts.INTAKE_SYSTEM, "intake"
    else:
        roadmap = db.active_roadmap(day)
        if not roadmap:
            reply = "My coach is still preparing today's session — check back in a bit."
            db.add_message(day, "assistant", reply)
            return {"reply": reply, "safety": False}
        problem = next((p for p in db.list_problems() if p["id"] == roadmap["problem_id"]), {})
        memory = "\n".join(f"- [{m['kind']}] {m['content']}" for m in db.list_memory(short_term_only=True))
        system = prompts.EXECUTION_SYSTEM.format(
            problem=f"{problem.get('title', '')}: {problem.get('detail', '')}",
            goal=roadmap["goal"], techniques=roadmap["techniques"],
            topics_to_avoid=roadmap["topics_to_avoid"],
            success_signal=roadmap["success_signal"], notes=roadmap["notes"],
            memory=memory or "(none yet)")
        tag = "execution"

    reply = llm.chat(system, history, mock_tag=tag)
    db.add_message(day, "assistant", reply)
    return {"reply": reply, "safety": False}


@app.get("/api/transcript")
def transcript(day: int | None = None):
    return db.get_transcript(day)


# ---------- trainer: brief ----------
@app.post("/api/brief")
def brief():
    day = int(db.get_state("day"))
    t = _fmt_transcript(day)
    payload = llm.complete_json(
        prompts.BRIEF_PROMPT.format(day=day, transcript=t),
        mock_payload={
            "summary": f"[MOCK] Day {day} intake with {len(t.splitlines())} messages. User described a current struggle and initial reasoning about it.",
            "candidate_problems": [
                {"title": "Sample problem from mock",
                 "detail": "User's stated struggle and their reasoning pattern around it.",
                 "evidence_quote": "(user's own words would appear here)"}
            ],
            "thinking_patterns": ["all-or-nothing framing", "fortune-telling"],
            "emotional_tone": "anxious but engaged",
            "suggested_focus": "Start with the sample problem — it came up most often.",
        })
    db.add_report(day, "brief", json.dumps(payload, indent=2))
    return payload


# ---------- trainer: problems & roadmap ----------
class ProblemIn(BaseModel):
    title: str
    detail: str = ""


@app.post("/api/problems")
def create_problem(body: ProblemIn):
    pid = db.add_problem(body.title, body.detail, int(db.get_state("day")))
    db.add_memory("short_term", "problem", f"{body.title}: {body.detail}", int(db.get_state("day")))
    return {"id": pid}


@app.get("/api/problems")
def problems():
    return db.list_problems()


class RoadmapIn(BaseModel):
    problem_id: int
    goal: str
    techniques: str = ""
    topics_to_avoid: str = ""
    success_signal: str = ""
    notes: str = ""


@app.post("/api/roadmap")
def create_roadmap(body: RoadmapIn):
    target_day = int(db.get_state("day")) + 1
    rid = db.add_roadmap(target_day, body.problem_id, body.goal, body.techniques,
                         body.topics_to_avoid, body.success_signal, body.notes)
    return {"id": rid, "for_day": target_day}


@app.get("/api/roadmap/active")
def roadmap_active():
    return db.active_roadmap(int(db.get_state("day"))) or {}


# ---------- day lifecycle ----------
@app.post("/api/end_day")
def end_day():
    """Trainer ends the day: curate memory + generate coverage report (for day > 0)."""
    day = int(db.get_state("day"))
    t = _fmt_transcript(day)
    existing = "\n".join(f"- [{m['kind']}] {m['content']}" for m in db.list_memory(short_term_only=True)) or "(none)"

    mem = llm.complete_json(
        prompts.MEMORY_PROMPT.format(day=day, transcript=t, existing_memory=existing),
        mock_payload={"new_items": [
            {"tier": "short_term", "kind": "session_moment",
             "content": f"[MOCK] Day {day} session completed; key moment extracted here."}],
            "forget_note": "[MOCK] Small talk and greetings were not retained."})
    for item in mem.get("new_items", []):
        db.add_memory(item.get("tier", "short_term"), item.get("kind", "session_moment"),
                      item.get("content", ""), day)

    coverage = None
    roadmap = db.active_roadmap(day)
    if roadmap:
        coverage = llm.complete_json(
            prompts.COVERAGE_PROMPT.format(
                day=day, goal=roadmap["goal"], techniques=roadmap["techniques"],
                topics_to_avoid=roadmap["topics_to_avoid"],
                success_signal=roadmap["success_signal"], transcript=t),
            mock_payload={"coverage": [
                {"roadmap_item": "goal", "status": "addressed",
                 "evidence": "[MOCK] Session followed today's goal."}],
                "success_signal_met": True,
                "drift_notes": "[MOCK] No significant drift detected.",
                "recommended_next_step": "[MOCK] Deepen probing on the core assumption tomorrow."})
        db.add_report(day, "coverage", json.dumps(coverage, indent=2))

    db.set_state("phase", "review")
    return {"memory_added": len(mem.get("new_items", [])), "coverage": coverage}


@app.post("/api/next_day")
def next_day():
    day = int(db.get_state("day")) + 1
    db.set_state("day", day)
    db.set_state("phase", "chat")
    return {"day": day}


# ---------- memory & reports ----------
@app.get("/api/memory")
def memory():
    return db.list_memory()


@app.delete("/api/memory/{item_id}")
def memory_forget(item_id: int):
    db.forget_memory(item_id)
    return {"ok": True}


@app.get("/api/reports")
def reports():
    return db.list_reports()


# ---------- helpers ----------
def _fmt_transcript(day: int) -> str:
    return "\n".join(f"{m['role'].upper()}: {m['content']}" for m in db.get_transcript(day)) or "(empty)"
