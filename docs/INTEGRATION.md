# Returning reviewed decisions to HomographBel

The public repository is a review surface, not a production dictionary writer.

## Required private-side importer

HomographBel must add a strict importer for
`dictionary-candidate-review-v1`. The importer must bind every row to:

- Dictionary v2 release and logical hash;
- homograph ID and official surface;
- variant ID and exact stressed spelling;
- current lifecycle status;
- review schema version.

It must reject changed identities, duplicate decisions, unknown candidates,
invalid enums, missing evidence, invalid dates, and cross-homograph duplicate
targets.

## Applying decisions

- `production_supported`: promote only the named candidate lifecycle.
- `rejected`: deprecate the stable candidate ID; never reuse it.
- `duplicate_of`: deprecate the duplicate ID and record its canonical relation;
  do not silently rewrite historical labels.
- `needs_follow_up`: preserve the candidate and keep its homograph outside the
  production labeling inventory.

After applying an approved decision bundle, rebuild Dictionary v2 from pinned
GrammarDB input, rerun automatic adjudication, verify migrations and IDs, emit
new QA reports, and publish a new dictionary logical hash. Do not edit the
existing release bundle in place.

Eligibility must be recalculated from the rebuilt dictionary. A homograph is
safe for corpus labeling only if every remaining candidate is
production-supported, two or more distinct pronunciations remain, and its
linguistic status is still contextual after re-adjudication.
