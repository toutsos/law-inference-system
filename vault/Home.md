# Greek Law AI Assistant

A progressive project for learning modern AI engineering through implementation.

See [[Agent Instructions]] for how the tutor (Claude Code) should behave throughout this project — read that note first, every session.

## Purpose

The purpose of this project is to build a real, progressively evolving AI application that retrieves and explains Greek legislation while serving as a practical learning environment for modern LLM engineering.

The project should begin as a small, understandable RAG application and evolve incrementally into a system incorporating structured data, hybrid retrieval, evaluation, tool use, agentic workflows, concurrency, observability, and production-oriented engineering.

## Learning Objectives

- Understand how an end-to-end LLM/RAG application is architected rather than only learning framework APIs.
- Apply the engineering patterns and tools from the LLM Engineer's Handbook where they provide real value.
- Learn to make technology and architecture decisions based on requirements and trade-offs.
- Keep core application/domain logic understandable and avoid unnecessary framework abstraction.
- Learn by reading, questioning and running working code; the tutor writes it and explains every decision (revised 2026-09-05 — see [[Agent Instructions]], Code Delivery).
- Build a project that can progressively introduce advanced AI concepts without artificial complexity.
- **Leave each version with a transferable mindset, not just a better app:** every version ends with a short *Takeaway — how I'd approach this in a new project* (added 2026-11-29).

## Core Product Vision

The application should allow a user to ask questions in natural language and identify the Greek laws, articles, paragraphs, and other legal provisions relevant to the question. It should then provide a grounded answer supported by identifiable source provisions.

**Example interaction:**

> User: "What rights does an employee have when their employer terminates their contract?"

The system should identify potentially relevant legislation, rank the relevant provisions, retrieve the supporting text, and eventually explain the answer with citations and reasoning.

## Initial Technology Direction

Learning targets, not immutable requirements — revisit each when the project reaches the relevant problem.

- **Python** — Primary implementation language.
- **Pydantic** — Structured schemas, validation, and clear interfaces between components.
- **FastAPI** — Application/API layer.
- **PostgreSQL** — Structured storage and metadata.
- **Vector database / pgvector** — Semantic retrieval of legal provisions.
- **Embeddings** — Semantic representation of legal text and questions.
- **BM25/full-text search** — Exact terminology and identifiers such as law numbers and article references.
- **LLM provider** — Answer generation, structured outputs, and eventually tool calling.
- **OpenTelemetry or equivalent** — Tracing and observability when the application becomes complex enough.
- **Evaluation tooling** — Retrieval and answer-quality evaluation.
- **Agent/orchestration framework** — Introduced only when multi-step tool use genuinely requires it.
- **ZenML or similar pipeline tooling** — Considered only if the project develops repeatable data/ML pipelines that justify it.

## Suggested Architecture Evolution

The architecture should evolve rather than be designed fully in advance.

- **Early:** API → application service → LLM
- **RAG:** API → service → retrieval → vector store → LLM
- **Hybrid:** API → service → semantic + lexical retrieval → fusion/reranking → LLM
- **Agentic:** API → agent/service → tools → retrieval/database/external services → LLM
- **Production:** API → application → orchestration → domain/retrieval/tools → infrastructure, with evaluation and observability across the system

## Versions

Each version is a living note with a **Goal**, ordered **Steps** (each step carries its *why*), **Decisions**, **Tools & Alternatives**, and a version-specific **Definition of Done** — update them as work happens. Work through the steps in order; don't start the next version until the current one is stable (see Definition of Done in [[Agent Instructions]]).

- [x] [[V0 - Project Foundation]] — repo, uv, folder structure, tooling, config, domain models, corpus choice.
- [x] [[V1 - Minimal LLM Application]] — LLM client seam, prompts, error handling, cost logging, no-RAG baseline.
- [x] [[V2 - Document Ingestion]] — acquire, extract, normalize (Greek Unicode), parse structure, chunk, persist.
- [x] [[V3 - First RAG System]] — pgvector via docker-compose, embeddings, semantic retrieval, grounded answers.
- [ ] [[V4 - Evaluation]] — eval set, Recall@K/MRR by hand, error analysis, one-change loop, LLM-as-judge, build-vs-adopt eval framework. _2 weeks._
- [ ] [[V5 - Hybrid Retrieval]] — Postgres full-text (Greek pitfalls), RRF fusion, reranking only if justified. _1 week._
- [ ] [[V6 - Tools and Structured Output]] — validated citations as structured output, tool calling, LLM-legible errors, FastAPI. _2 weeks._
- [ ] [[V7 - Agentic Workflow]] — hand-built agent loop with budgets, asyncio fan-out, agent vs. RAG, framework comparison. _2 weeks._
- [ ] [[V8 - Observability and Production]] — tracing (Langfuse/Phoenix), CI with an eval policy, container, prompt-injection threat model, retrospective. _2 weeks._

**Roadmap restructured 2026-11-29** at the learner's request: V0–V3 took ~14 weeks (V2 alone ~8), and the remaining nine versions were on course for mid-2027 while spending effort on app polish rather than tools and mindset. Nine versions became five, each timeboxed (see [[Agent Instructions]] → Timeboxes). The previous plan is in `Archive/Roadmap 2026-08/`.

## Long-Term Possible Extensions

- Legislative amendments and temporal/version-aware retrieval.
- Cross-law comparison.
- EU legislation and links between EU and Greek provisions.
- Case-law retrieval as a separate evidence source.
- Knowledge graph representing relationships between laws, articles, amendments, directives, and institutions.
- Question decomposition for complex legal scenarios.
- Multi-step research agents.
- Human-in-the-loop review.
- Advanced retrieval and reranking experiments.
- Fine-tuning or domain adaptation experiments when the project has enough evaluation data to justify them.
- Production deployment and cost/latency optimization.
- _Moved here by the 2026-11-29 restructure:_ finer legal hierarchy (εδάφιο, περίπτωση) and per-paragraph page provenance; longitudinal eval regression tracking and a larger eval set; ingestion scalability / incremental processing; caching; system-wide retry/backoff audit; full async conversion of client seams.

## Important Scope Boundary

This project is an educational/research engineering project and should **not** be treated as a substitute for professional legal advice. The system should prioritize source attribution, version awareness, uncertainty, and evidence over confident unsupported answers.

---

**Guiding principle:** Build the simplest useful system first. Add complexity only when a real requirement, measured failure, or learning objective justifies it.
