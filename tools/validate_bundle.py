#!/usr/bin/env python3
"""Validate a Dictionary candidate-QA bundle and optional completed decisions."""

from __future__ import annotations

import argparse
from pathlib import Path

from qa_bundle import BundleError, validate_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--require-complete-decisions", action="store_true")
    parser.add_argument(
        "--allow-other-release", action="store_true", help=argparse.SUPPRESS
    )
    arguments = parser.parse_args()
    try:
        manifest = validate_bundle(
            arguments.bundle,
            require_complete_decisions=arguments.require_complete_decisions,
            enforce_public_release=not arguments.allow_other_release,
        )
    except (BundleError, OSError) as error:
        parser.error(str(error))
    counts = manifest["counts"]
    print(
        f"Bundle valid: {counts['homographs']} homographs, "
        f"{counts['candidate_only_candidates']} pending decisions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
