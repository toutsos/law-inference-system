Part of [[Home]]. See [[Agent Instructions]] for how decisions/tools/checklist should be maintained.

**Status:** Done 2026-12-10 · **Timebox:** 2 weeks — started 2026-11-29, ends 2026-12-13 (closed 3 days early) · _Merged 2026-11-29 from the old V4 (retrieval eval) and V7 (evaluation framework) — originals in `Archive/Roadmap 2026-08/`._

## Goal

Build the project's evaluation muscle — the one habit that transfers to every LLM project: **measure → read the failures → change one thing → re-measure.** A small hand-labeled question set, retrieval metrics written by hand, a first taste of generation evaluation with an LLM judge, and one honest build-vs-adopt comparison against an eval framework. From here on, changes are judged by numbers, not vibes.

**You'll have learned:** building and labeling an eval set, Recall@K and MRR, error analysis, one-change-at-a-time experiments, LLM-as-judge and its pitfalls, and how an eval framework (Ragas / DeepEval) compares to 40 lines of your own code.

## Steps

- [x] **1. Eval set: convert the 10 `n5110-2024-v1` questions and add 5–20 more, each labeled with the `SourceReference`s that should be retrieved** — _Why:_ labeling forces the real question — is "relevant" the article or the paragraph? — and that definition shapes every metric after it. Stored as data in the repo with the labeling criteria written down.
- [x] **2. Recall@K and MRR by hand, run by one command (`poe eval`) that stores results together with their configuration (model, k, prompt version)** — ⚠️ _Match on the `SourceReference`, never on token overlap_ (V1's q04 «υπάγεται στον Α/ΓΕΕΘΑ» is correct inside an invented answer). _Why:_ Recall@K is the ceiling on answer quality, MRR says how large k must be; ~20 lines each, and a number without its configuration is noise. Record the **baseline** here.
- [x] **3. Error analysis: read every miss, classify the failures** — _Why:_ aggregate metrics say *that* it fails; only the failures say *why* (vocabulary gap, chunk boundary, missing context, compound question). The categories decide what to try — and they are [[V5 - Hybrid Retrieval]]'s justification.
- [x] **4. One-change loop, at most two experiments: (a) container `path` in `Chunk.embedding_text`; (b) whichever change step 3 points to** — _Why:_ changing two things and seeing +5% teaches nothing. Hypothesis → single change → re-measure is the core skill this version drills; two rounds are enough to own it.
- [x] **5. Generation eval with an LLM judge: groundedness on the same set, spot-checked against your own verdicts; measure prompt v3 with it** — _Why:_ 7 of V3's 10 failures were generation, not retrieval — Recall@K cannot see them. Judges have known biases, so the lesson is calibration: record the agreement rate with your own judgment, and the judge prompt + model as configuration. — _Done 2026-12-10: `poe judge` (prompt j1, groundedness). qwen3:30b 9/10, Qwen4 on oMLX 10/10 vs human verdicts; see Notes → Step 5. Prompt v3 not built (timebox) → debt._
- [x] **6. Build vs. adopt: run one metric through Ragas or DeepEval and compare with your harness** — _Why:_ you now know exactly what an eval framework must provide beyond your own code, so the comparison is informed, not hype-driven. Record what it adds, what it hides, and the verdict. — _Done 2026-12-10: Ragas 0.4.4 `faithfulness`, same model; missed q02 (scored 1.0 on «...» statements), 2 of 10 unscored. Verdict (agreed with the learner): keep our harness. See Notes → Step 6._

## Decisions

- **2026-08-22:** Retrieval metrics (Recall@K, MRR) are **implemented by hand, not imported** — they are tiny, and implementing them is the fastest way to understand them.
- **2026-11-29 — roadmap restructure:** V4 absorbs the old V7 (Evaluation Framework). Kept: generation eval, LLM-as-judge, framework comparison, results stored with configuration. Dropped: dataset growth beyond ~30 questions, longitudinal regression tracking, citation-accuracy metric (citations become structured and *mechanically* checked in [[V6 - Tools and Structured Output]] instead). _Why:_ the learner is time-constrained and wants tools and mindset over app polish; the measure–analyze–change loop is the transferable part, the scale-up is not.

- **2026-11-29 (step 1): one file, `evals/retrieval-v1.json`, 33 questions merged from the three existing sets, all labels as chunk keys.** d01–d17 from `embedding-dev-v1`, q01–q10 + p01–p04 + x1–x2 from `retrieval-inspection-v1`; ids kept. Rejected: a loader over the three old files (two label formats, parsing bugs that look like retrieval misses), and writing a new set from scratch (days, for labels already checked). `evals/` sits at the top level because `data/` is gitignored and the eval set must be versioned.
- **2026-11-29 (step 1): a label is a key or an ancestor of one, matched on whole path segments.** Labeling criterion: label at the level that *answers* the question, meaning the article when the whole article answers and the paragraph when one does. Evidence: under V3's exact matching, q01 (`άρθρο-3`), q10 (`άρθρο-580`) and p02 (`άρθρο-192`, `-194`) could never be hit, because those articles exist only as paragraph chunks. No `level` field is stored, since it can be derived from the key.
- **2026-11-29 (step 1): `origin` tag (dev / baseline / practical / out_of_corpus), reported per group.** The 17 dev questions chose the embedding model in V3 step 3, so their numbers are optimistic. That's a known bias, recorded and not split out, because the set is too small to halve. x1/x2 (out_of_corpus) carry no labels and are excluded from Recall; the schema enforces "out_of_corpus ⇔ no labels".
- **2026-11-29 (step 1): p04 labeled 546 (the right to compensation), 554 (what the injured person may do) and 558 (3-year limitation).** This is a judgement call: the inspection set listed the whole range 546–560, which a key label cannot express, and "what should I do" is answered by the right, the action and the deadline.

## Tools & Alternatives Considered

- **2026-12-10 — judge model:** Qwen4-35B-A3B on oMLX (OpenAI API) over qwen3:30b on Ollama: 10/10 vs 9/10 agreement, ~6× faster. Krikri excluded (judging its own answers). Hosted (Claude) not needed at this agreement level.
- **2026-12-10 — Ragas vs. DeepEval vs. own harness:** Ragas tried (DeepEval skipped: heavier setup, OpenAI-first). Own harness kept — see Notes → Step 6.

## Definition of Done (version-specific)

- Eval set committed with documented labeling criteria; `poe eval` reproduces the numbers.
- Baseline and post-change Recall@K / MRR recorded here, each delta tied to its single change.
- Failure categories written up (input to [[V5 - Hybrid Retrieval]]).
- Judge agreement rate with human verdicts recorded; framework verdict recorded.
- **Takeaway** section written (see below).

## Takeaway — how I'd approach this in a new project

_Written by the learner, 2026-12-10 (transcribed by the tutor, typos only fixed)._

- **Before building I'd create a gold set:** some questions and their answers, as the metric for how the app will perform.
- **An answer is sometimes spread over more than one chunk of text**, so a label has to allow for that.
- **The answers in my eval set might not be totally correct.** Check the labels as carefully as the system.
- **Trust an LLM judge only after testing beforehand that it does its job right**, against my own verdicts.
- **Use an LLM judge (or a framework) when I don't have time to do all the work manually, and when I need a second opinion.**

## Notes

### Step 6: build vs. adopt — Ragas `faithfulness` (2026-12-10)

Same 10 answers, same judge model (Qwen4 on oMLX, temperature 0), Ragas 0.4.4 via `uv run --with ragas==0.4.4 --with openai` (not added to the project). Throwaway probe in the scratchpad, not committed.

| Run | Input to Ragas | Result vs human |
|---|---|---|
| 1 | provision texts only | 0.5 on most answers (q01 correct = q02 invented = 0.5); q04 failed (token limit after 220 s) |
| 2 | citation + text (what our judge gets) | q02's invention scored **1.0** (missed); q08 `nan`; q07 failed (token limit, 217 s); q09 0.0 ✓ |

**What it hid:** (1) run 1's 0.5s came from *our* input: without citation labels every «άρθρο 3 παρ. 1» in the answer counted as unsupported. The `retrieved_contexts: list[str]` contract does not say what belongs in a context, and the score looked plausible. (2) For q02, Ragas's step 1 (split the answer into statements) returned twelve literal «...» statements; all were "supported", so the score was a perfect 1.0 for the one answer with invented amounts. No error, no warning. (3) Reasoning models need `max_tokens` raised (default too small → `IncompleteOutputException`), and still loop to the limit on some answers.

**What it adds:** claim-level scores (a fraction, not yes/no), a per-statement reason, ready-made metrics beyond groundedness, async batching.

**Verdict:** keep our harness for this project. Our 60 lines: 10/10, ~1.5 min, every failure visible. Ragas with the same model: 1 of 3 inventions caught reliably, 2 of 10 answers unscored, ~6 min, and a perfect score hiding a broken intermediate step. Ragas is designed around English prompts and strong hosted models; with a local model on Greek its multi-step pipeline multiplies the places a small error becomes a silent wrong score. Revisit with a hosted model, or when we need metrics we do not want to write (context precision, answer relevance).

### Step 5: judge calibration (2026-12-10)

Judge reads V3's stored RAG answers (`2026-11-24T18-04-04Z`) + the 5 provisions each was written from; verdict = groundedness. Human side: `unsupported_detail` flag ⇒ not grounded (q02, q08, q09). n = 10, so a direction, not a measurement.

| Run | Judge | Prompt | Agreement | Disagreements | Time |
|---|---|---|---|---|---|
| `judge-2026-12-10T12-11-12Z` (git_dirty) | qwen3:30b (Ollama, thinking on) | j1 | **9/10** | q05: flagged «ΥΠΕΘΑ», a correct abbreviation of «Υπουργείου Εθνικής Άμυνας» in άρθρο 58 → judge too literal | ~9 min |
| `judge-2026-12-10T12-24-49Z` (git_dirty: only the stray untracked `vault/docker-compose.yml`) | Qwen4-35B-A3B-oQ4e-mtp (oMLX, OpenAI API) | j1 | **10/10** | none; same three catches, q05 no longer a false alarm | ~1.5 min |

**One change, one delta:** only the judge model changed → 9/10 → 10/10 and ~6× faster. Both judges catch every real invention; the weaker one adds a false alarm (too literal on abbreviations). Default judge: Qwen4 on oMLX. Caveat: 10 answers, 3 negatives — 10/10 does not prove the judge is reliable, only that it isn't obviously wrong here.

### Results log

Every row is a committed `evals/results/` file produced by a clean `poe eval` (`git_dirty=False`). Change one thing per row. Rows on different eval-set versions are not comparable: the v1 → v2 row measures the labels, not the retriever. With v2, the remaining misses are exactly the three real retrieval failures: q03, q04, p04.

| Run | Change | Commit | Hit@5 | R@5 | R@10 | MRR | baseline Hit@5 / MRR | practical Hit@5 / MRR |
|---|---|---|---|---|---|---|---|---|
| `2026-11-29T11-52-34Z` | **baseline**: PgVectorRetriever, bge-m3, exact search, depth 20 | `c287dd4` | 0.90 | 0.86 | 0.90 | 0.76 | 0.80 / 0.66 | 0.75 / 0.42 |
| `2026-11-30T12-29-07Z` | **labels only → retrieval-v2** (q02 alternatives, p01 −331, p02 −192); retriever unchanged. **The baseline for step 4 experiments.** | `f1b286d` | 0.90 | 0.90 | 0.92 | 0.79 | 0.80 / 0.74 | 0.75 / 0.42 |
| `2026-11-30T12-51-21Z` | **4a: container headings in `embedding_text`** (full path, broadest first) | `297acf4` | 0.90 | 0.89 | 0.90 | 0.78 | 0.80 / 0.71 | 0.75 / 0.46 |

Full baseline table (n: all 31, dev 17, baseline 10, practical 4):

```
                n  Hit@1  Hit@5 Hit@10 Hit@20    R@1    R@5   R@10   R@20    MRR
all            31   0.68   0.90   0.94   0.94   0.61   0.86   0.90   0.92   0.76
dev            17   0.82   1.00   1.00   1.00   0.76   1.00   1.00   1.00   0.90
baseline       10   0.60   0.80   0.90   0.90   0.55   0.75   0.85   0.90   0.66
practical       4   0.25   0.75   0.75   0.75   0.12   0.54   0.62   0.62   0.42
```

**Reading it (2026-11-29):** dev is perfect, which is the expected bias from the questions that chose bge-m3 in V3, so judge changes on the baseline and practical rows. Practical has n = 4, so one question moves it by 0.25: read it as a direction, not a measurement. Recall@20 (0.92) is below Hit@20 (0.94): some labels never appear even at depth 20, so raising k alone cannot fix them. That's input for step 3.

### Experiment 4b: LLM query rewriting (2026-11-30) — **probed, not pursued** (learner's choice: option C)

**Hypothesis (step 3):** p04 fails on everyday vs legal wording («χτυπήσω» vs ατύχημα/αναγγελία); an LLM rewrite of the question into legal terms should bridge it.

**Probe** (throwaway script; krikri via `build_client`, temperature 0.5; 7 questions, 2 rewrites each, searching with the rewrite alone):

| q | ranks before → after (try 1 / try 2) | note |
|---|---|---|
| p01 | [3] → [3] / [9] | |
| p02 | [3, 4] → [10, 2] / [12, 1] | try 2 turned Σάββατο into Κυριακή |
| p04 | [—, —, —] → [7, —, —] / [—, —, —] | the target: reached once |
| q04 | [11, 8] → [—, —] / [5, 17] | try 1 **invented** «Σώμα Ελέγχου … Τεχνητής Νοημοσύνης» |
| d01 | [1] → [3] / [2] | already worked; got worse |
| q09 | [1] → [1] / [1] | |

**Findings:** (1) a rewrite *can* reach what the original cannot (p04 rank 7, once); (2) replacing the question hurts questions that already worked; (3) the model changes the meaning (Saturday → Sunday) or invents entities, which is worse than no rewrite; (4) rewrites differ between tries, so retrieval would lose its determinism; (5) about 1 s per question warm, 6 s cold, and output needs cleaning («Ερώτημα αναζήτησης: …»).

**Decision:** not built. The design the evidence pointed to (keep the original and *merge* it with the rewrite via RRF, temperature 0, measured over 3 runs) was judged not worth the time against what the probe showed for this small local model. The everyday-wording failure (p04) stays open. Candidates later: RRF fusion in V5 (built anyway for hybrid), a stronger rewrite model, or HyDE.

**Step 4 outcome:** two loops run. 4a measured and rejected; 4b probed and stopped. The retriever is unchanged from the v2 baseline. The transferable result is the method (hypothesis → one change → per-question comparison → keep or revert), and the knowledge that **neither plausible fix worked here**.

### Experiment 4a: container headings in the embedded text (2026-11-30) — **hypothesis rejected**

**Hypothesis (step 3):** q04's answer (άρθρο 47, two lines) is beaten by the law's summary articles 1–2; its chapter heading «ΣΥΣΤΑΣΗ ΚΟΙΝΟΥ ΣΩΜΑΤΟΣ ΠΛΗΡΟΦΟΡΙΚΗΣ ΣΤΙΣ ΕΝΟΠΛΕΣ ΔΥΝΑΜΕΙΣ» repeats the question's words, so embedding the path should lift it.

**Result:** the target got **worse**: q04 ranks [11, 8] → [17, 12]. Overall flat to slightly worse (R@5 0.90 → 0.89, MRR 0.79 → 0.78). Per question, 5 moved up (d08, d17, q10, p01; d04 swapped) and 5 down (d01, d14, q02 [1,1]→[4,2], q04, p02's άρθρο 194 5→6). On 31 questions that is noise around zero, with the one targeted question moving the wrong way.

**What took q04's places:** chunks from ΜΕΡΟΣ Β' «ΕΛΛΗΝΙΚΟ ΚΕΝΤΡΟ ΑΜΥΝΤΙΚΗΣ ΚΑΙΝΟΤΟΜΙΑΣ» (άρθρα 10, 12, 4, 8), whose heading shares no word with the question. So the effect is not word overlap. The likely reading, **not proven**: for a two-line chunk, two long all-caps heading lines (no accents, kerning splits) now make up most of the embedded text and pull its vector toward "generic heading", away from its own content. Similarity in embedding space is not keyword matching, and a plausible word-level story was not enough to predict it.

**Lesson:** the per-question diff (`label_ranks` of two result files) showed what the aggregate hid: an average of ±0.01 was five gains and five losses, plus the target getting worse.

**Guard:** before `poe load`, `poe eval` refused with «2136 of 2136 chunks are embedded from out-of-date text», which is the trap it was built for.

**Reverted** in `83a58cb` and re-loaded. The re-run `2026-11-30T12-57-29Z` matches the v2 baseline exactly (31 of 31 questions: same ranks, same 20 retrieved keys), so the pipeline is deterministic and the revert restored the baseline state. That is also what makes a ±0.01 difference meaningful at all: there is no run-to-run noise in retrieval, only the change.

### Error analysis of the baseline (step 3, 2026-11-30)

Read from `evals/results/2026-11-29T11-52-34Z.misses.md` (`poe misses`): 6 of 31 questions, 9 labels outside the top 5. Diagnoses agreed with the learner.

| q | missed → rank | diagnosis | category |
|---|---|---|---|
| q02 | 5/παρ-2 → 7 | Rank 1, statute άρθρο έβδομο, answers the whole question; law and statute repeat the same content | label incomplete (needs "any one of") |
| q03 | 13/δέκατο-πέμπτο/παρ-1 → none | 2-line answer never names ΕΛΚΑΚ; longer paragraphs of the same article repeat the name and win | long names win over short answers |
| q04 | 47 → 11, 48 → 8 | Άρθρα 1–2 (Σκοπός/Αντικείμενο) summarize the whole law; question never says "Πληροφορικής" | summary articles distract + key word missing |
| p01 | 331 → none | 331 is notice periods, not money; the answer (333/παρ-1) was at rank 3 | label too broad |
| p02 | 192 → 10 | 192 covers only continuous-operation shift businesses, narrower than the question | answer spread / label arguably too broad |
| p04 | 546, 554, 558 → none | "χτυπήσω" shares no words with ατύχημα/παθών/αναγγελία; 554 is exactly the answer | everyday vs legal wording |

**Categories:** label errors (~4 of 9 labels) · long names win over short answers (q03, q04) → step 4a: structural path in `embedding_text` · everyday vs legal wording (p04) → query rewriting, **not** fixable by V5 keyword search, which needs shared words · answer spread across provisions (p02) → accept · **broken words from PDF extraction** («περιπτώ σεις», «εργαζομέ νων», «ΕΡΓ ΑΝΗ»): no measured miss, but **debt for V5**, because keyword matching will fail on them.

**Note:** the embedded text already includes the article title (`Chunk.header`); the missing piece is the structural path (Part/Chapter).

**Lesson:** almost half the misses were in the labels. Label fixes after seeing results risk bending labels toward the retriever; the guard is to change a label only when the provision's text answers the question on its legal content, with the reason recorded.

### Hand-off from V3 — 2026-11-29

Read [[V3 - First RAG System]] → Notes → *Step 10 failure log* and *V3 review* before step 1. What V4 inherits:

- **Retrieval misses to measure:** q03 (rank 24, compound question), q04 (ranks 8/11, pulled to άρθρο 2 by the act's name — candidate `act_number` filter), p04 (rank 60, vocabulary gap + `path` not embedded).
- **Scheduled into V4 by the V3 review:** (1) add the container `path` to `Chunk.embedding_text` — **after** V4's eval baseline exists, so it is measured as a Recall@K/MRR delta; re-run `poe load` (~80 s, every hash changes). (2) prompt v3 (rule 4 refusal shapes, derived figures, padding, q09's reasoning) — after the eval set exists, so it is measured, not eyeballed.
- **Retrieval is not the main problem on the V1 set:** 3 retrieval vs 7 generation failures. Recall@K will lift only the three.
- **Small CLI debt, fix if V4 touches the CLI:** fresh-database traceback (`register_vector` → `ProgrammingError`), `-k 0` traceback.
- **Existing tools to reuse:** `poe inspect` (question set `retrieval-inspection-v1`, k = 10), `embedding-dev-v1` (17 questions, step 3), `n5110-2024-v1` + `poe baseline --rag` / `poe review` / `poe compare`. Measure retrieval through the `Retriever` protocol directly; exact search stays (no HNSW) so measurements have one source of error.

- **Candidate improvement (not committed):** if failure analysis shows plain chunks underperform on decontextualized/short passages, try enriching chunk metadata beyond the structural fields already captured in [[V2 - Document Ingestion]] (law name, number, year, article/paragraph refs) — e.g. an LLM-generated per-chunk or per-article summary, or topic/keyword tags — either stored as retrievable metadata or prepended to the chunk text before embedding ("contextual retrieval"-style). Unlike the structural metadata from V2, this requires an LLM call at ingestion time (cost/latency/non-determinism), so only adopt it if measured Recall@K/ranking failures actually justify it — don't build it speculatively.
