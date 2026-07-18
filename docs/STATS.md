# Bundle statistics

Generated from the validated bundle:

```text
homographs: 2454
candidates: 4962
candidate_only_candidates: 2677
production_supported_candidates: 2285
analyses: 14291
adjudications: 2454
candidate_cardinality: {2: 2400, 3: 54}
candidate_only_per_homograph: {1: 2237, 2: 211, 3: 6}
```

All 2,454 adjudications have outcome `needs_follow_up`, confidence `low`, and
rule code `candidate_only_evidence`.

Reproduce the summary with:

```bash
python3 tools/summarize.py . --json
```
