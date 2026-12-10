# Eval sets

## retrieval-v3.json (current)

**Changes from retrieval-v2** (2026-12-10, V5): six questions added, origin
`reference`, r01–r06, each naming an article or paragraph by number. The 33
v2 questions and their labels are unchanged, so their per-origin rows stay
comparable with v2 runs. Why: vector search missed all three exact references
probed at the V5 kickoff (e.g. «άρθρο 58 του ν. 5110/2024» → 78, 78, 81, 2, 82),
and v2 had no question of that kind, so the weakness was invisible.

## retrieval-v2.json

33 questions over the corpus (ν. 5110/2024, π.δ. 62/2025), each labeled with the
chunk keys a good retriever should return. Schema: `greek_law.evaluation.eval_set`.

`expected_keys` is a list of **requirements**: each is a list of alternative keys,
any one of which satisfies it. A requirement with one alternative may be written
as a bare key, so `["a", ["b", "c"]]` means "a, and (b or c)".

**Changes from retrieval-v1** (2026-11-30, from the step 3 error analysis; a label
changes only when the provision's text answers the question on its legal content):

| q | v1 | v2 | reason |
|---|---|---|---|
| q02 | 5/παρ-1, 5/παρ-2 | (5/παρ-1 or 13/έβδομο), (5/παρ-2 or 13/έβδομο) | the statute's άρθρο έβδομο states the same content |
| p01 | 333/παρ-1, 331 | 333/παρ-1 | 331 is notice periods; the question asks about money |
| p02 | 191, 192, 194 | 191, 194 | 192 covers only continuous-operation businesses |

p04 was deliberately left alone: 534/παρ-2 ranked 3rd but states the employer's
duty, not what the injured worker should do.

`retrieval-v1.json` is kept unchanged: the first baseline was measured on it.

**Labeling criteria**

- A label is a chunk key **or an ancestor of one**, matched on whole path segments:
  `…/άρθρο-5` is hit by `…/άρθρο-5/παρ-2`, never by `…/άρθρο-50`.
- Label at the level that **answers** the question: the article when the whole
  article answers it, the paragraph when one paragraph does.
- Several labels mean several provisions each answer part of the question.
- `out_of_corpus` questions have no labels and are excluded from Recall@K.

**Origins**: report metrics per origin as well as overall.

| origin        | ids     | from                    | caveat                                      |
| ------------- | ------- | ----------------------- | ------------------------------------------- |
| dev           | d01–d17 | embedding-dev-v1        | chose the embedding model in V3: optimistic |
| baseline      | q01–q10 | n5110-2024-v1 (frozen)  |                                             |
| practical     | p01–p04 | retrieval-inspection-v1 | everyday phrasing                           |
| out_of_corpus | x1–x2   | retrieval-inspection-v1 | not scored                                  |
| reference     | r01–r06 | retrieval-v3 (V5)       | exact article/paragraph references          |

**Changing a label** means a new `set_version`. Numbers measured on different
versions of the set are not comparable.

The last rule is the main point of versioning the set. If you quietly fix one label, every earlier Recall number stops being comparable with later ones, and you can't tell.
