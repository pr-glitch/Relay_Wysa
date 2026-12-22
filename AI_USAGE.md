# AI Usage & Working Material — Relay

*How AI tools were used while building this assignment, what I checked/revised/rejected,
and the thought process behind the work.*

**Full AI conversation:** <PASTE PUBLIC SHARE LINK HERE>

---

## The idea was mine; AI was the pair-programmer

The core concept — a daily loop where a **trainer steers a user's coaching through an AI
layer, with the two never interacting directly** — was my own design, inspired by how Wysa's
Navigator product mediates between a person and care. AI (Claude) was then used to move
fast on implementation and as a debugging partner.

## Where AI helped

- Scaffolding the FastAPI backend, SQLite schema, and the two vanilla-JS frontends
  (user chat + trainer dashboard)
- First-pass drafts of the five prompts (intake probing, roadmap execution, transcript
  brief, memory curation, coverage report)
- Diagnosing environment issues during development (stale server processes, `.env` loading,
  database lifecycle)

## What I checked, revised, or rejected

| AI output | What I did |
|---|---|
| Mock responses stored with a `[MOCK]` prefix | **Caught in live testing:** the real LLM started imitating the prefix from conversation history — a genuine lesson in LLM context contamination. Removed the prefix, reset the DB, and it reinforced why the memory-curation layer matters |
| Schema created only once at import | Crashed (`no such table: state`) after a DB reset. Added a startup hook so the schema self-heals on every boot |
| First-pass intake prompt | Revised after testing: the model asked multiple questions at once and slipped into giving advice on Day 0, which violates the intake contract. Tightened to one question at a time, no advice |
| Suggestion that a mock-mode (canned responses) demo might be submittable | **Rejected.** The AI behavior *is* the product; a canned demo would misrepresent it |
| Generic "measure engagement" framing | Reworked toward outcome thinking: success signals defined by the trainer, drift honestly reported — in a mental-health context, engagement is not the goal |

## Design decisions I made myself

1. **Structured roadmaps** (goal / techniques / topics to avoid / success signal) so the
   trainer's intent is auditable rather than free-form
2. **Intent preservation as a feedback loop** — coverage reports flag drift after every
   session; the trainer corrects course daily, instead of trusting a one-shot AI transform
3. **Tiered memory as a privacy feature** — full transcripts archived, only curated
   short-term items enter the coach's context, anything forgettable on demand
4. **Deterministic pre-LLM crisis check** — safety never depends on model output

## Testing evidence

The full loop was run repeatedly in live mode (OpenRouter): Day 0 intake → AI brief →
problem shortlist → roadmap → Day 1 execution → memory curation → coverage report —
including a deliberate off-agenda session that the coverage report correctly flagged as drift.
