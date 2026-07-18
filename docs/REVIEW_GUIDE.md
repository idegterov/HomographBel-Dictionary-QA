# Candidate review guide

## Locate the evidence

Use `homograph_id` or `variant_id` to locate the joined row in
`data/review-items.jsonl`. It contains:

- the homograph surface and linguistic status;
- every pronunciation candidate, including supported comparison candidates;
- every linked GrammarDB analysis;
- lemma, stressed lemma, POS, raw paradigm/variant/form tags, meaning, notes,
  orthography flags, source dictionaries, and source coordinates;
- the automatic adjudication and reason for follow-up.

The linked raw tables remain in `data/homographs.jsonl`,
`data/candidates.jsonl`, `data/analyses.jsonl`, and
`data/adjudications.jsonl` for programmatic use.

## Decide one candidate

Confirm all of the following before choosing `production_supported`:

1. The cited source supports the exact stressed spelling, not merely the
   unstressed word.
2. The source analysis is compatible with at least one linked lemma/POS/form.
3. The form belongs to official 2008 orthography or the evidence explicitly
   explains the orthographic relationship.
4. The candidate is not a typographical, parsing, paradigm, or duplicate error.
5. Another reviewer can locate the same evidence from the citation.

Use `rejected` when evidence disproves the candidate or identifies a source
error. Use `duplicate_of` only for a true identity duplicate within the same
homograph. Use `needs_follow_up` whenever the evidence cannot safely determine
the lifecycle.

## Fill the decision row

The identity fields are prefilled and immutable. Complete:

- `decision`;
- `duplicate_of_variant_id` only for `duplicate_of`;
- `evidence`: concise description of what the source proves;
- `evidence_source`: stable bibliographic reference or URL;
- `reviewer`;
- `reviewed_at` in ISO format;
- `reviewer_note`.

Examples:

```text
production_supported,,Entry lists плачу́ as first-person singular of плаціць.,Dictionary title edition page 123,Reviewer,2026-07-18,Exact form and stress confirmed.
```

```text
duplicate_of,v_example,Same stressed spelling and source analysis as v_example.,GrammarDB issue 123,Reviewer,2026-07-18,Duplicate source identity.
```

Do not paste copyrighted dictionary entries. Record only the minimum evidence
needed to identify and verify the claim.
