# HomographBel Dictionary Candidate QA

This repository is a self-contained review handoff for Belarusian homograph
pronunciation candidates that are present in GrammarDB but are not yet safe for
production dataset labeling.

The bundle contains exactly 2,454 contextual homographs from HomographBel
Dictionary v2 `RELEASE-202601`. Each has at least one `candidate_only`
pronunciation. Until every remaining candidate is independently reviewed, these
homographs stay outside the first production labeling workload.

## Verified scope

| Record | Count |
| --- | ---: |
| Homographs | 2,454 |
| Two-candidate homographs | 2,400 |
| Three-candidate homographs | 54 |
| All candidates | 4,962 |
| Candidate-only candidates to review | 2,677 |
| Production-supported comparison candidates | 2,285 |
| Linked GrammarDB analyses | 14,291 |
| Candidate-only adjudications | 2,454 |

The source Dictionary v2 logical hash is
`c0b5ddedb74bc0bf22e9a538c0ca0eafa076d8bbc7411422a174ffb89e92fc27`.

## Start here

1. Read [TASK.md](TASK.md) for the problem and completion criteria.
2. Read [the review guide](docs/REVIEW_GUIDE.md).
3. Validate the unmodified bundle:

   ```bash
   python3 tools/validate_bundle.py .
   python3 tools/summarize.py .
   ```

4. Find the candidate in `data/review-items.jsonl` and record the decision in
   its prefilled row in `data/decisions.csv`.
5. Validate the contribution again before opening a pull request.

The tools use only the Python standard library and require Python 3.12 or
newer. HomographBel itself is not required.

## Important boundary

This repository does not directly modify a production dictionary. Accepted
decisions are imported by HomographBel through a strict, release-bound process,
followed by a complete dictionary rebuild and re-adjudication. Stable IDs and
source evidence must never be edited here.

## Licensing

Derived GrammarDB data and documentation are available under CC BY-SA 4.0.
Helper scripts are available under the MIT License. See [LICENSE](LICENSE) and
[source attribution](docs/SOURCE_AND_LICENSE.md).
