Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** Not Started · **Timebox:** 2 weeks · _Merged 2026-11-29 from the old V8 (Tools and Structured Operations) and the citation core of the old V6 (Legal Structure and Citations) — originals in `Archive/Roadmap 2026-08/`._

## Goal

Turn the system's capabilities into schema-validated operations that code, an HTTP API, and — in [[V7 - Agentic Workflow]] — the LLM itself can call. Two LLM-engineering mechanisms are the core: **structured output** (the model returns validated data, not prose) and **tool calling** (the model emits a call, your code executes it). Citations become the first structured output: checkable data, not text the model might have formatted wrong.

**You'll have learned:** structured output and validation, the tool-calling mechanism, schema-first interface design, LLM-legible errors, and FastAPI as a thin adapter over a service layer.

## Steps

- [ ] **1. Move `Chunk` into `domain/` and define a `Citation` model with one canonical format** — _Why:_ the answer path already imports `Chunk` from `ingestion` (V3 review finding 1); fixing it now gives the structured answer a clean home. One canonical citation form («ν. 5110/2024, άρθρο 4, παρ. 2») means citations can be compared and validated mechanically.
- [ ] **2. Structured output: the answer carries `list[Citation]`, and every citation must resolve to a provision that was actually retrieved** — _Why:_ flips citation trust from "hope the model got it right" to "validated data". The resolution check catches fabricated citations — the worst failure this product can have — and runs in the normal test suite.
- [ ] **3. Study tool calling, then define 2–3 tools (`search_legislation`, `get_article`, …) as Pydantic schemas with LLM-oriented descriptions** — _Why:_ the model never executes anything — it emits arguments, and your code validates and runs them. The same schema validates calls *and* is the documentation the model reads to choose a tool. Capture as a [[Tool Calling]] concept note.
- [ ] **4. Execute one tool call end-to-end with validation and LLM-legible errors** — _Why:_ "article 999 not found; ν. 5110/2024 has 125 articles" lets a model recover; a stack trace guarantees flailing in V7. One call, no loop — the loop is V7.
- [ ] **5. FastAPI: expose ask / search / get-article as thin endpoints** — _Why:_ the request/response models are the Pydantic schemas you already have — a good service layer makes the HTTP adapter trivial. Request validation also retires V3's CLI debt (`-k 0`, fresh-database traceback). No business logic in endpoints.

## Decisions

- **2026-08-22 (carried from old V8):** FastAPI is introduced here, resolving the deferral from [[V1 - Minimal LLM Application]] — operations are now explicit, so the HTTP layer is a thin adapter rather than premature plumbing.
- **2026-11-29 — roadmap restructure:** from the old V6, kept only the canonical `Citation` model and the fabricated-citation check. Dropped to Long-Term Extensions (see [[Home]]): finer hierarchy levels (εδάφιο, περίπτωση) and per-paragraph page provenance (the [[V2 - Document Ingestion]] step 7 carry-over). _Why:_ those are domain polish for this app; structured output and tool calling are the transferable skills.
- **Tool implementations stay independent of any agent framework and of FastAPI** — plain functions with Pydantic schemas, so V7's framework comparison is honest.

## Tools & Alternatives Considered

_To fill: structured-output approach (Ollama JSON schema mode vs. provider tool-calling vs. a library like Instructor/PydanticAI); FastAPI vs. alternatives only if something concrete argues for one._

## Definition of Done (version-specific)

- Answers carry validated `list[Citation]`; the resolution test is in the standard suite.
- Each tool tested standalone: valid, invalid-argument, and not-found paths.
- FastAPI serves the main operations; endpoints contain no business logic.
- **Takeaway** section written.

## Takeaway — how I'd approach this in a new project

_Written by the learner at the end of the version, 3–5 bullets._

## Notes

_Freeform notes, gotchas, links, technical debt._
