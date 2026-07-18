# Contributing

## Review changes

- Work in small alphabetically coherent batches.
- Edit reviewer-authored fields in `data/decisions.csv` only.
- Do not change IDs, source text, stressed spellings, analyses, adjudications,
  hashes, or manifest counts.
- Cite evidence precisely enough for another reviewer to reproduce the
  decision.
- Use ISO `YYYY-MM-DD` dates and a stable reviewer name.
- Keep unrelated generated-data changes out of a review pull request.

Run before committing:

```bash
python3 -m unittest discover -s tests -v
python3 tools/validate_bundle.py .
```

Use the completeness gate only when preparing a fully reviewed release:

```bash
python3 tools/validate_bundle.py . --require-complete-decisions
```

## Code changes

Write a failing standard-library `unittest` first. Helper scripts must remain
dependency-free, deterministic, and compatible with Python 3.12 or newer.

## Pull request description

State the reviewed surface range, decision counts, reviewer, evidence sources,
validation commands, and any unresolved linguistic questions.
