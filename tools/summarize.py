#!/usr/bin/env python3
"""Print validated Dictionary candidate-QA bundle statistics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from qa_bundle import BundleError, summarize_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--allow-other-release", action="store_true", help=argparse.SUPPRESS
    )
    arguments = parser.parse_args()
    try:
        counts = summarize_bundle(
            arguments.bundle,
            enforce_public_release=not arguments.allow_other_release,
        )
    except (BundleError, OSError) as error:
        parser.error(str(error))
    if arguments.json:
        print(json.dumps(counts, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for key, value in counts.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
