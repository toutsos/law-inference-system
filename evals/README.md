# Eval sets

## retrieval-v1.json

33 questions over the corpus (ν. 5110/2024, π.δ. 62/2025), each labeled with the
chunk keys a good retriever should return. Schema: `greek_law.evaluation.eval_set`.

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

**Changing a label** means a new `set_version`. Numbers measured on different
versions of the set are not comparable.

The last rule is the main point of versioning the set. If you quietly fix one label, every earlier Recall number stops being comparable with later ones, and you can't tell.
