# Relay — Coaching without a conversation

**A platform where a trainer sharpens a user's thinking without ever speaking to them.**
The AI sits between the two: it runs the daily conversations, curates what it remembers,
executes the trainer's roadmap — and reports back honestly when it drifts.

Built for Wysa's Technical Product Intern application (Problem 1).

---

## The idea

Wysa's Navigator routes people to the right care without a direct human channel — an
intelligent layer sits between the person and the clinician, preserving intent and safety.
Relay applies the same architecture to coaching:

- **The trainer (User A)** never messages the user. They read AI-generated briefs, shortlist
  the problem, and write a **structured roadmap** for the next day.
- **The user (User B)** just chats with their coach, daily. They never learn a trainer exists.
- **The AI layer** is the only bridge — it translates the trainer's intent into conversation,
  keeps the user's context in tiered memory, and files a **coverage report** after every
  session so the trainer can see exactly how faithfully their roadmap was executed.

## The daily loop

```
Day 0   User ⇄ AI        Intake: AI probes the problem and the user's reasoning (no advice).
Day 0→1 Trainer          Reviews the AI brief → shortlists the problem → writes Day 1 roadmap.
Day N   User ⇄ AI        AI executes the roadmap agenda using curated short-term memory.
End day Trainer          Ends the day → AI curates memory + files a coverage report
                         (per roadmap item: addressed / partial / skipped, drift, next step).
```

## Key design decisions

**1. Roadmaps are structured, not prose.**
`goal / techniques / topics_to_avoid / success_signal / notes`. Structure is what makes the
trainer's intent *auditable*: the coverage report can check each item against the transcript
instead of vaguely summarizing the session.

**2. Intent is preserved through a feedback loop, not a one-shot transform.**
Any single AI rewrite of the trainer's plan will drift. So the system closes the loop: the AI
reports drift honestly after each session, and the trainer corrects course the next morning.
Mediation quality compounds daily instead of degrading.

**3. Memory is tiered — and minimizing context is a privacy feature.**
Full transcripts are archived for the trainer; only *curated* short-term items (active problem,
roadmap position, user's own words, safety flags, key session moments) enter the coach's
context. Small talk and resolved threads are deliberately forgotten. Anything can be forgotten
manually from the trainer dashboard. In a mental-health-adjacent product, holding less is a
design goal, not a limitation.

**4. Crisis handling is deterministic and runs before any LLM call.**
Safety cannot depend on model mood. A keyword check intercepts concerning messages, logs a
`safety_flag` to memory, and responds with supportive resources — instantly, every time.

## Architecture

- **Backend:** FastAPI + SQLite (`app/main.py`, `app/db.py`)
- **LLM layer:** OpenAI-compatible client (`app/llm.py`) — OpenRouter, OpenAI, or local Ollama;
  falls back to a deterministic mock mode so the demo runs with zero API keys
- **AI jobs** (`app/prompts.py`): intake probing · roadmap execution · transcript brief ·
  memory curation · coverage report
- **Frontends:** user chat at `/`, trainer dashboard at `/trainer` (vanilla JS, no build step)

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env      # add OPENROUTER_API_KEY or OPENAI_API_KEY (optional)
uvicorn app.main:app --reload

# User chat:          http://localhost:8000/
# Trainer dashboard:  http://localhost:8000/trainer
```

No keys needed for a first look — mock mode exercises the full loop with canned responses.
Delete `relay.db` to reset to a clean Day 0.

## Demo script

1. **Day 0 (user):** chat about a real struggle; the AI probes reasoning one question at a time.
2. **Trainer:** *Generate brief* — candidate problems, thinking patterns, evidence quotes.
3. **Trainer:** shortlist the problem, then write a structured roadmap for Day 1.
4. **Trainer:** *End day* (memory curated) → *Start next day*.
5. **Day 1 (user):** the coach works the roadmap agenda, referencing the user's own words —
   never mentioning the trainer.
6. **Trainer:** *End day* → coverage report: per-item coverage, success-signal met?, drift
   notes, recommended next step. Try going off-agenda as the user first — the report flags it.

## Measuring whether thinking improved

Current: the trainer compares the user's Day 0 problem framing with later sessions, and the
coverage report tracks whether the user articulated target insights in their own words
(`success_signal`). Next step (below): a rubric-scored before/after re-articulation artifact.

## Assumptions

- One trainer, a handful of users (MVP scale). Trainer effort is bounded by the AI brief —
  they review and steer rather than read raw transcripts.
- Async daily cadence; no real-time requirements.
- The trainer can write good roadmaps; LLM extraction is trustworthy *with* a human reviewing it.
- A keyword-based crisis check is a placeholder for a real, clinically reviewed safety protocol.

## With more time

- **AI-drafted roadmaps** the trainer edits instead of writing from scratch.
- **Thinking-improvement measurement:** periodic "re-articulate your problem" prompts, scored
  on a rubric (assumptions surfaced, counterarguments considered) against the Day 0 baseline.
- **Smarter memory:** embeddings-based retrieval + automatic expiry, with the policy auditable.
- **Escalation routing:** handoff to human professionals, richer crisis protocol, multi-coach pooling.

## AI tool disclosure

AI pair-programming tools helped scaffold the FastAPI backend, frontend, and first-pass prompts.
All flows were tested end-to-end by hand; real bugs found during testing (LLM context
contamination from mock prefixes, DB lifecycle crash) were diagnosed and fixed. Design
decisions — the structured roadmap, the coverage feedback loop, the tiered memory policy,
the pre-LLM safety check — were made and reviewed deliberately, with prompts revised where
the model's tone or JSON output drifted.
