# Data schema

All JSON Lines files are UTF-8, one canonical JSON object per line. Stable IDs
link the tables.

## Source tables

- `homographs.jsonl`: one selected contextual surface with two or three
  `candidate_ids`.
- `candidates.jsonl`: every candidate of a selected homograph, including
  production-supported comparison candidates.
- `analyses.jsonl`: every GrammarDB analysis linked by `variant_id`.
- `adjudications.jsonl`: one `candidate_only_evidence` result per homograph.
- `review-items.jsonl`: reviewer-facing join of the four tables plus the
  problem and required action.

These tables are immutable source evidence.

## Decision table

`decisions.csv` contains one row per candidate-only `variant_id`.

Identity fields:

```text
dictionary_version
dictionary_logical_hash
homograph_id
official_surface
variant_id
official_stressed
current_lifecycle_status
review_schema_version
```

Reviewer fields:

```text
decision
duplicate_of_variant_id
evidence
evidence_source
reviewer
reviewed_at
reviewer_note
```

The formal decision-object schema is
`schemas/candidate-review-decision.schema.json`. The CSV validator additionally
checks exact headers, cross-table identity, duplicate rows, same-homograph
duplicate targets, dates, evidence completeness, and full candidate-only
coverage.

## Manifest

`manifest.json` records the review schema, Dictionary v2 release and logical
hash, exact selection rule, row counts, SHA-256 file hashes, a logical content
hash, and licenses. The logical hash covers immutable JSONL evidence; the file
hash table also detects changes to the editable decision template.
