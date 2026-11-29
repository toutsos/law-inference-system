Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** Not Started · **Timebox:** 2 weeks · _Merged 2026-11-29 from the old V9 (Agentic Workflow) and V10 (Concurrent Execution) — originals in `Archive/Roadmap 2026-08/`._

## Goal

Let the LLM decide which tools to call and in what order, for questions a fixed pipeline can't answer. Build the loop by hand first (~50 lines), then rebuild it in a framework and compare — so every framework abstraction maps to something you already wrote. Concurrency arrives where the agent creates independent work: parallel tool calls and the two V5 retrievers.

**You'll have learned:** the agent loop, termination and budgets, asyncio fan-out/fan-in for I/O-bound work, evaluating an agent against plain RAG on quality *and* cost *and* latency, and judging an orchestration framework from experience.

## Steps

- [ ] **1. Add 5–8 genuinely multi-step questions to the eval set (e.g. compare two provisions; search → fetch → search)** — _Why:_ agents are justified by need. If the eval set can't tell agent from plain RAG, step 5 measures nothing.
- [ ] **2. Hand-built agent loop over the V6 tools, with termination: max iterations, token budget, explicit give-up** — _Why:_ an agent is [[Tool Calling]] in a while-loop with an exit condition — seeing that demystifies the field. The unique agent failure is the loop that never converges; a bounded agent that says "I couldn't determine this" honours the project's honesty principle. Capture as an [[Agent Loop]] concept note.
- [ ] **3. Feed validation errors back to the model (the V6 LLM-legible errors) and watch it self-correct** — _Why:_ the model *will* emit malformed calls; turning errors into feedback is the defining trick of practical agent engineering.
- [ ] **4. Concurrency where it's measured to help: time one agent run per stage, then `asyncio.gather` the independent calls (parallel tool calls, semantic + lexical retrieval) with timeouts** — _Why:_ only independent, slow operations benefit, and a single LLM call can't be parallelized. Measure before and after; decide per fan-out whether a partial result is acceptable. Capture as an [[Asyncio]] concept note, Java `CompletableFuture` mapping included.
- [ ] **5. Agent vs. plain RAG: quality, cost, latency in one table** — _Why:_ agents cost multiples per question. This table is the decision-grade evidence for *when* the agent path should run at all — possibly the most transferable lesson in the project.
- [ ] **6. Rebuild the loop in PydanticAI or LangGraph; record what it adds, hides, and costs in debuggability; keep one** — _Why:_ an informed framework verdict, grounded in this project's needs rather than popularity.

## Decisions

- **2026-11-29 — roadmap restructure:** the old V10's standalone profiling/async-conversion version is folded into step 4. Dropped: converting every client seam to async, and a second framework review for concurrent flows. _Why:_ concurrency is learned where it naturally appears (agent fan-out), not as a separate optimization project.

## Tools & Alternatives Considered

_To fill: PydanticAI vs. LangGraph vs. provider-native loops, with hands-on findings from step 6._

## Definition of Done (version-specific)

- The custom loop answers a multi-step question end-to-end within budget; a pathological question terminates gracefully.
- Before/after latency for the concurrent spots recorded; every fan-out has a timeout and a partial-failure policy.
- Agent-vs-RAG table (quality/cost/latency) and framework verdict recorded here.
- **Takeaway** section written.

## Takeaway — how I'd approach this in a new project

_Written by the learner at the end of the version, 3–5 bullets._

## Notes

_Freeform notes, gotchas, links, technical debt._
