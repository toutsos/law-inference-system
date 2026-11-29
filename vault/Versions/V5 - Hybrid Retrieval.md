Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** Not Started · **Timebox:** 1 week · _Slimmed 2026-11-29; original in `Archive/Roadmap 2026-08/`._

## Goal

Add lexical (full-text/BM25) retrieval next to semantic retrieval and fuse them — justified by [[V4 - Evaluation]]'s failure categories and judged by its numbers. Embeddings are weak exactly where legal search is demanding: exact identifiers («ν. 4808/2021», «άρθρο 15»), precise terminology, rare terms.

**You'll have learned:** how lexical search works and why it fails in the *opposite* direction to embeddings, its Greek-language pitfalls, Reciprocal Rank Fusion, and when reranking is (and isn't) the right lever.

## Steps

- [ ] **1. Check Greek support in Postgres full-text search on real corpus text before building on it** — _Why:_ the trap step. Stemming, accents and final sigma decide whether «εργαζόμενος» matches «εργαζομένου»; a lexical index that silently doesn't stem Greek makes every later comparison worthless. Capture the concept as a [[BM25]] note.
- [ ] **2. Implement lexical retrieval behind the existing `Retriever` protocol** — _Why:_ same interface, same result type — the two retrievers become interchangeable and fusible. An interface lesson as much as a retrieval one.
- [ ] **3. Implement RRF fusion; run lexical vs. semantic vs. hybrid through `poe eval` and compare per question** — _Why:_ RRF fuses *ranks*, so the two incomparable score scales never need calibrating. Per-question disagreement between the retrievers is what predicts how much fusion can gain.
- [ ] **4. Reranking only if the numbers show "right provision in top-k, ranked poorly"** — _Why:_ a cross-encoder treats bad ordering, not bad recall. Optional; skip it with a recorded reason if the symptom isn't there.

## Decisions

- **2026-11-29 — roadmap restructure:** cut to four steps and a 1-week timebox; tuning beyond the RRF constant and k is out unless the numbers demand it.

## Tools & Alternatives Considered

_To fill: Postgres FTS vs. in-process BM25 (`rank-bm25`) vs. a search engine (OpenSearch — likely overkill); cross-encoder options if step 4 triggers._

## Definition of Done (version-specific)

- Greek stemming/accent behaviour verified with real examples recorded here.
- Experiment table: lexical vs. semantic vs. hybrid on the V4 eval set; the shipped strategy is the one the numbers picked.
- **Takeaway** section written.

## Takeaway — how I'd approach this in a new project

_Written by the learner at the end of the version, 3–5 bullets._

## Notes

_Freeform notes, gotchas, links, technical debt._
