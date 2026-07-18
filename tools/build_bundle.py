#!/usr/bin/env python3
"""Build the public QA bundle from a validated HomographBel Dictionary v2 release."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from qa_bundle import BundleError, build_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dictionary-bundle", type=Path, required=True)
    parser.add_argument("--adjudications", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    try:
        manifest = build_bundle(
            arguments.dictionary_bundle,
            arguments.adjudications,
            arguments.output,
        )
    except (BundleError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(manifest["counts"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
