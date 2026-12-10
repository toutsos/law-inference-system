Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** In Progress · **Timebox:** 1 week — started 2026-12-10, ends 2026-12-17 · _Slimmed 2026-11-29; original in `Archive/Roadmap 2026-08/`._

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
- **2026-12-10 (step 1): Postgres `greek` text-search config works on real words.** Inflection, accents, capitals, final sigma all reduce to one stem (εργαζόμενος/εργαζομένου/ΕΡΓΑΖΟΜΕΝΟΣ → `εργαζομεν`; Σάββατο/Σαββάτου → `σαββατ`); identifiers stay tokens (`5110/2024`, `15`). Fails on PDF-broken words («εργαζομέ νων» → `εργαζομ` + `ν`) — known V4 debt, accepted.
- **2026-12-10: what V5 solves — exact references.** V4's measured misses (q03, q04, p04) are not lexical problems, so the eval set alone would not justify V5. Probe: vector search missed all three of «άρθρο 58 του ν. 5110/2024», «άρθρο 554 του π.δ. 62/2025», «άρθρο 47 ν. 5110/2024» in the top 5. The article number lives in the chunk header (`Chunk.header`, part of `embedding_text`), so a lexical index must cover the header, not only `text`.
- **2026-12-10: eval set `retrieval-v3`** = v2 + six `reference` questions (r01–r06), labels agreed with the learner. Old questions unchanged, so their per-origin rows must reproduce v2 exactly on the current retriever; the v3 baseline is measured before any retrieval change.

## Tools & Alternatives Considered

_To fill: Postgres FTS vs. in-process BM25 (`rank-bm25`) vs. a search engine (OpenSearch — likely overkill); cross-encoder options if step 4 triggers._

## Definition of Done (version-specific)

- Greek stemming/accent behaviour verified with real examples recorded here.
- Experiment table: lexical vs. semantic vs. hybrid on the V4 eval set; the shipped strategy is the one the numbers picked.
- **Takeaway** section written.

## Takeaway — how I'd approach this in a new project

_Written by the learner at the end of the version, 3–5 bullets._

## Notes

### Results log (eval set retrieval-v3)

| Run | Change | Hit@5 | R@5 | MRR | reference Hit@5 / MRR |
|---|---|---|---|---|---|
| `2026-12-10T13-08-59Z` | **v3 baseline**: PgVectorRetriever, bge-m3 (unchanged from V4) | 0.81 | 0.81 | 0.69 | 0.33 / 0.21 |

Old 31 questions identical to the v2 run `2026-11-30T12-29-07Z` (same ranks, same 20 keys). reference: r05 rank 1, r06 rank 4, r01–r04 not in top 20.

### Step 2 probe: Postgres ranking (2026-12-10)

- `greek` config has **no stopwords**: «Τι ορίζει το άρθρο 58 του ν. 5110/2024;» → `τι & ορ & το & αρθρ & 58 & τ & ν & 5110/2024`. With AND (plainto_tsquery): **0 matches** in 2 136 chunks.
- OR over the text alone: top 5 = άρθρα 30, 27, 18, 17, 69 — the number 58 is not in the text, only in the citation.
- OR over citation + title + text: same wrong top 5.
- Even hand-removing the stopwords (`αρθρ | 58 | 5110/2024`), `ts_rank` puts άρθρα 30 and 29 first, 58 at 3–5: **`ts_rank` counts term frequency but has no IDF**, so a word in every chunk («άρθρο») weighs as much as a rare one («58»). That is the gap BM25 closes.

