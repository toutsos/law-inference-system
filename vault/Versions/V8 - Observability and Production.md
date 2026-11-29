Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** Not Started · **Timebox:** 2 weeks · _Merged 2026-11-29 from the old V11 (Observability) and V12 (Production-Oriented System) — originals in `Archive/Roadmap 2026-08/`._

## Goal

Make the system visible and shippable: traces across retrieval, LLM calls, tools and agent steps with tokens and cost per request; CI; a container; and the LLM-specific security surface thought through. Ends with the retrospective — the project's actual final deliverable.

**You'll have learned:** structured logging and the traces/spans model, an LLM observability platform, CI for a project whose "tests" partly cost money, containerizing a Python app, prompt-injection threat modelling, and running an architecture retrospective.

## Steps

- [ ] **1. Tracing with an LLM observability platform (Langfuse or Phoenix, self-hosted via docker-compose): spans for retrieval, LLM calls, tools, agent iterations — latency, tokens, cost** — _Why:_ an agentic, concurrent pipeline can't be debugged by print. LLM platforms show prompts, completions and costs natively and speak OpenTelemetry underneath. Instrument at the seams built in V1/V6 — the payoff for clean interfaces. Capture as an [[Observability]] concept note.
- [ ] **2. Diagnose one real failure from the V3/V7 failure logs using only the trace; write it up** — _Why:_ proves the instrumentation is a tool, not decoration. LLM failures are non-deterministic — the trace *is* the reproduction.
- [ ] **3. CI (GitHub Actions): lint + tests on every push; decide what part of `poe eval` runs when** — _Why:_ CI enforces every habit since V0. The LLM twist: evals are slow and cost money, so the policy (deterministic tests always, eval smoke subset on PRs, full eval on demand) is a deliberate decision.
- [ ] **4. Containerize the app and compose it with the infrastructure** — _Why:_ `docker compose up` runs the whole system anywhere. Lockfile-based install, slim image, no secrets baked into layers.
- [ ] **5. Prompt-injection threat model: what could a poisoned document make the V7 agent do?** — _Why:_ anything the model reads is a potential instruction channel. Reasoning through the threat model — and applying cheap mitigations — is the lesson, even with a trusted corpus. Also audit the new traces for leaked secrets. Capture as a [[Prompt Injection]] concept note.
- [ ] **6. Cost per question (plain RAG vs. agent) from the trace data, then the retrospective: what you'd redesign, which tools earned their place, recorded debt, next directions** — _Why:_ the economics conversation every real LLM product has, on your own numbers — and the retrospective is where experience turns into judgment.

## Decisions

- **2026-11-29 — roadmap restructure:** merged the old V11 and V12. Dropped to Long-Term Extensions (see [[Home]]): ingestion scalability / incremental processing, caching, API-docs polish, a system-wide retry/backoff audit. Correlation IDs come for free with tracing rather than as a separate step. _Why:_ keep the production skills that are new in kind (tracing, CI policy for evals, containers, prompt injection); drop the ones that are polish.

## Tools & Alternatives Considered

_To fill: Langfuse vs. Phoenix vs. plain OTel + Jaeger, with what each showed on this project's traces; structlog vs. stdlib logging._

## Definition of Done (version-specific)

- One trace shows the full pipeline for a question — stages, latencies, tokens, cost; one failure diagnosed from a trace, written up.
- CI green on a fresh clone; eval policy documented.
- `docker compose up` runs app + infrastructure from scratch.
- Threat-model write-up, cost-per-question figures and the retrospective recorded here.
- **Takeaway** section written.

## Takeaway — how I'd approach this in a new project

_Written by the learner at the end of the version, 3–5 bullets._

## Notes

_Freeform notes, gotchas, links, technical debt._
