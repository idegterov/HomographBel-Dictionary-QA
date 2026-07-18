# Task: complete candidate support for contextual Belarusian homographs

## Problem

HomographBel groups GrammarDB word forms by unstressed spelling and exact
stressed pronunciation. A contextual record can enter production labeling only
when all legal pronunciation candidates have sufficient source support.

The 2,454 records in this repository are contextual homographs, but at least one
candidate in each record has lifecycle status `candidate_only`. Automatic
adjudication therefore returned:

```text
outcome = needs_follow_up
confidence = low
rule_code = candidate_only_evidence
```

`candidate_only` does not mean “no GrammarDB record.” It means the exact
pronunciation did not inherit enough source-dictionary support for automatic
production promotion.

## Required result

Review all 2,677 candidate-only candidates. Assign exactly one decision:

- `production_supported`: independent normative evidence supports the exact
  stressed spelling and linked linguistic analysis;
- `rejected`: evidence shows the candidate must not be in the production label
  space;
- `duplicate_of`: the candidate duplicates another candidate of the same
  homograph; identify that candidate by stable `variant_id`;
- `needs_follow_up`: the evidence is insufficient or conflicting.

Every decision must preserve the source release, dictionary hash, homograph ID,
variant ID, surface, stressed spelling, and current lifecycle status.

## Acceptable evidence

Prefer independently reviewable normative sources:

- a Belarusian explanatory, grammatical, or stress dictionary;
- a published lexicographic source with a stable entry or page reference;
- an authoritative corpus example with document provenance and unambiguous
  grammatical context;
- a documented correction or duplicate relationship in GrammarDB.

An unsupported opinion, an LLM answer, raw corpus frequency, or a circular
reference to this repository is not enough for `production_supported`.

## Completion criteria

1. Every candidate-only row has a valid, evidence-backed decision.
2. `python3 tools/validate_bundle.py . --require-complete-decisions` passes.
3. Decisions receive peer review in small, coherent pull requests.
4. The completed decision table and a new immutable manifest are handed back to
   HomographBel.
5. HomographBel imports the decisions, rebuilds Dictionary v2, re-adjudicates
   every affected homograph, and publishes a new logical hash.

A homograph becomes eligible for dataset labeling only when at least two
distinct stressed candidates remain, every remaining candidate is
production-supported, and homograph-level re-adjudication succeeds.
