"""Build and validate a self-contained candidate-level Dictionary v2 QA bundle."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "dictionary-candidate-review-v1"
GENERATOR_VERSION = "1.0.0"
HOMOGRAPH_BEL_SOURCE_COMMIT = "44dfbdf6f1c1d7ac064132f43893b51559ef3240"
EXPECTED_RELEASE = "RELEASE-202601"
EXPECTED_SOURCE_HASH = (
    "c0b5ddedb74bc0bf22e9a538c0ca0eafa076d8bbc7411422a174ffb89e92fc27"
)
SELECTION_RULE = (
    "homograph.status == contextual and "
    "any(candidate.lifecycle_status == candidate_only)"
)
DECISION_HEADERS = (
    "dictionary_version",
    "dictionary_logical_hash",
    "homograph_id",
    "official_surface",
    "variant_id",
    "official_stressed",
    "current_lifecycle_status",
    "decision",
    "duplicate_of_variant_id",
    "evidence",
    "evidence_source",
    "reviewer",
    "reviewed_at",
    "reviewer_note",
    "review_schema_version",
)
DECISIONS = frozenset(
    {"production_supported", "rejected", "duplicate_of", "needs_follow_up"}
)
CORE_JSONL_FILES = (
    "homographs.jsonl",
    "candidates.jsonl",
    "analyses.jsonl",
    "adjudications.jsonl",
    "review-items.jsonl",
)

JsonObject = dict[str, Any]
EXPECTED_COUNTS: JsonObject = {
    "homographs": 2454,
    "candidates": 4962,
    "candidate_only_candidates": 2677,
    "production_supported_candidates": 2285,
    "analyses": 14291,
    "adjudications": 2454,
    "candidate_cardinality": {"2": 2400, "3": 54},
    "candidate_only_per_homograph": {"1": 2237, "2": 211, "3": 6},
}


class BundleError(ValueError):
    """Raised when source data or a published QA bundle violates its contract."""


def build_bundle(
    dictionary_bundle: Path,
    adjudications_path: Path,
    output_root: Path,
) -> JsonObject:
    """Select incomplete contextual homographs and write a deterministic bundle."""

    if output_root.exists():
        raise BundleError(f"output already exists: {output_root}")
    source_manifest = _read_json(dictionary_bundle / "manifest.json")
    release = _string(source_manifest, "release", "source manifest")
    source_hash = _string(source_manifest, "logical_hash", "source manifest")
    homographs = _read_jsonl(dictionary_bundle / "homographs.jsonl")
    candidates = _read_jsonl(dictionary_bundle / "candidates.jsonl")
    analyses = _read_jsonl(dictionary_bundle / "analyses.jsonl")
    adjudications = _read_jsonl(adjudications_path)

    candidate_by_id = _unique_by(candidates, "variant_id", "candidate")
    selected_homographs: list[JsonObject] = []
    for homograph in homographs:
        homograph_id = _string(homograph, "homograph_id", "homograph")
        candidate_ids = _string_list(homograph, "candidate_ids", "homograph")
        linked = [_known(candidate_by_id, item, "candidate") for item in candidate_ids]
        if any(item.get("homograph_id") != homograph_id for item in linked):
            raise BundleError("source candidate/homograph linkage mismatch")
        if homograph.get("status") == "contextual" and any(
            item.get("lifecycle_status") == "candidate_only" for item in linked
        ):
            selected_homographs.append(homograph)
    selected_homographs.sort(
        key=lambda item: (
            _string(item, "official_surface", "homograph"),
            _string(item, "homograph_id", "homograph"),
        )
    )

    variant_ids = {
        variant_id
        for homograph in selected_homographs
        for variant_id in _string_list(homograph, "candidate_ids", "homograph")
    }
    selected_candidates = sorted(
        (_known(candidate_by_id, item, "candidate") for item in variant_ids),
        key=lambda item: (
            _string(item, "official_surface", "candidate"),
            _string(item, "official_stressed", "candidate"),
            _string(item, "variant_id", "candidate"),
        ),
    )
    selected_analyses = sorted(
        (item for item in analyses if item.get("variant_id") in variant_ids),
        key=lambda item: (
            _string(item, "variant_id", "analysis"),
            _string(item, "analysis_id", "analysis"),
        ),
    )
    adjudication_by_id = _unique_by(adjudications, "homograph_id", "adjudication")
    selected_adjudications = [
        _known(
            adjudication_by_id,
            _string(item, "homograph_id", "homograph"),
            "adjudication",
        )
        for item in selected_homographs
    ]
    for item in selected_adjudications:
        if (
            item.get("outcome") != "needs_follow_up"
            or item.get("confidence") != "low"
            or item.get("rule_code") != "candidate_only_evidence"
        ):
            raise BundleError(
                "selected adjudication does not describe candidate-only evidence"
            )

    candidates_by_homograph: dict[str, list[JsonObject]] = defaultdict(list)
    for candidate in selected_candidates:
        candidates_by_homograph[_string(candidate, "homograph_id", "candidate")].append(
            candidate
        )
    analyses_by_variant: dict[str, list[JsonObject]] = defaultdict(list)
    for analysis in selected_analyses:
        analyses_by_variant[_string(analysis, "variant_id", "analysis")].append(
            analysis
        )
    adjudication_by_selected_id = {
        _string(item, "homograph_id", "adjudication"): item
        for item in selected_adjudications
    }
    review_items = []
    for homograph in selected_homographs:
        homograph_id = _string(homograph, "homograph_id", "homograph")
        linked_candidates = candidates_by_homograph[homograph_id]
        review_items.append(
            {
                "homograph": homograph,
                "candidates": linked_candidates,
                "analyses": [
                    analysis
                    for candidate in linked_candidates
                    for analysis in analyses_by_variant[
                        _string(candidate, "variant_id", "candidate")
                    ]
                ],
                "adjudication": adjudication_by_selected_id[homograph_id],
                "problem": "candidate_only_evidence",
                "required_action": "Review every candidate_only candidate using independent evidence.",
            }
        )

    temporary = Path(
        tempfile.mkdtemp(prefix=f".{output_root.name}.tmp-", dir=output_root.parent)
    )
    try:
        data = temporary / "data"
        data.mkdir()
        rows_by_name = {
            "homographs.jsonl": selected_homographs,
            "candidates.jsonl": selected_candidates,
            "analyses.jsonl": selected_analyses,
            "adjudications.jsonl": selected_adjudications,
            "review-items.jsonl": review_items,
        }
        for name, rows in rows_by_name.items():
            _write_jsonl(data / name, rows)
        _write_decision_template(
            data / "decisions.csv",
            selected_candidates,
            release=release,
            source_hash=source_hash,
        )
        counts = _counts(
            selected_homographs,
            selected_candidates,
            selected_analyses,
            selected_adjudications,
        )
        files = {name: _sha256(data / name) for name in CORE_JSONL_FILES}
        logical_hash = _logical_hash(data)
        manifest: JsonObject = {
            "schema_version": SCHEMA_VERSION,
            "dictionary_version": release,
            "source_dictionary_logical_hash": source_hash,
            "selection_rule": SELECTION_RULE,
            "counts": counts,
            "logical_hash": logical_hash,
            "files": files,
            "decision_template_sha256": _sha256(data / "decisions.csv"),
            "generator": {
                "name": "HomographBel Dictionary Candidate QA bundle builder",
                "version": GENERATOR_VERSION,
                "homograph_bel_commit": HOMOGRAPH_BEL_SOURCE_COMMIT,
            },
            "licenses": {
                "data_and_documentation": "CC-BY-SA-4.0",
                "helper_scripts": "MIT",
            },
        }
        _write_json(data / "manifest.json", manifest)
        output_root.parent.mkdir(parents=True, exist_ok=True)
        temporary.replace(output_root)
        return manifest
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def validate_bundle(
    root: Path,
    *,
    require_complete_decisions: bool = False,
    enforce_public_release: bool = True,
) -> JsonObject:
    """Validate hashes, links, selection invariants, and reviewer decisions."""

    data = root / "data"
    manifest = _read_json(data / "manifest.json")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise BundleError("unknown bundle schema version")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise BundleError("manifest files must be an object")
    for name, expected in files.items():
        path = data / name
        if (
            not isinstance(name, str)
            or not isinstance(expected, str)
            or not path.is_file()
        ):
            raise BundleError(f"invalid manifest file entry: {name}")
        if _sha256(path) != expected:
            raise BundleError(f"hash mismatch: {name}")
    decision_rows = _read_csv(data / "decisions.csv")
    if not any(row["decision"] for row in decision_rows) and _sha256(
        data / "decisions.csv"
    ) != manifest.get("decision_template_sha256"):
        raise BundleError("hash mismatch: blank decisions.csv template")
    if _logical_hash(data) != manifest.get("logical_hash"):
        raise BundleError("logical hash mismatch")

    homographs = _read_jsonl(data / "homographs.jsonl")
    candidates = _read_jsonl(data / "candidates.jsonl")
    analyses = _read_jsonl(data / "analyses.jsonl")
    adjudications = _read_jsonl(data / "adjudications.jsonl")
    review_items = _read_jsonl(data / "review-items.jsonl")
    candidate_by_id = _unique_by(candidates, "variant_id", "candidate")
    homograph_by_id = _unique_by(homographs, "homograph_id", "homograph")
    adjudication_by_id = _unique_by(adjudications, "homograph_id", "adjudication")
    review_by_id = {
        _string(
            _object(item, "homograph", "review item"),
            "homograph_id",
            "review homograph",
        ): item
        for item in review_items
    }
    if len(review_by_id) != len(review_items):
        raise BundleError("duplicate review item")

    analyses_by_variant: dict[str, list[JsonObject]] = defaultdict(list)
    for analysis in analyses:
        analyses_by_variant[_string(analysis, "variant_id", "analysis")].append(
            analysis
        )
    linked_candidate_ids: set[str] = set()

    for homograph_id, homograph in homograph_by_id.items():
        if homograph.get("status") != "contextual":
            raise BundleError("bundle contains a non-contextual homograph")
        linked = [
            _known(candidate_by_id, item, "candidate")
            for item in _string_list(homograph, "candidate_ids", "homograph")
        ]
        linked_candidate_ids.update(
            _string_list(homograph, "candidate_ids", "homograph")
        )
        if any(candidate.get("homograph_id") != homograph_id for candidate in linked):
            raise BundleError("candidate/homograph linkage mismatch")
        if not any(item.get("lifecycle_status") == "candidate_only" for item in linked):
            raise BundleError("bundle contains a fully supported contextual homograph")
        adjudication = _known(adjudication_by_id, homograph_id, "adjudication")
        if (
            adjudication.get("outcome") != "needs_follow_up"
            or adjudication.get("confidence") != "low"
            or adjudication.get("rule_code") != "candidate_only_evidence"
        ):
            raise BundleError("invalid candidate-only adjudication")
        if (
            adjudication.get("dictionary_version")
            != homograph.get("dictionary_version")
            or adjudication.get("official_surface") != homograph.get("official_surface")
            or adjudication.get("candidate_ids") != homograph.get("candidate_ids")
            or adjudication.get("current_status") not in (None, "contextual")
        ):
            raise BundleError("adjudication/homograph linkage mismatch")
        if homograph_id not in review_by_id:
            raise BundleError("missing review item")
        review_item = review_by_id[homograph_id]
        if review_item.get("homograph") != homograph:
            raise BundleError("review-item homograph mismatch")
        review_candidates = review_item.get("candidates")
        if not isinstance(review_candidates, list) or any(
            not isinstance(item, dict) for item in review_candidates
        ):
            raise BundleError("review-item candidates mismatch")
        review_candidate_by_id = {
            _string(item, "variant_id", "review candidate"): item
            for item in review_candidates
        }
        if review_candidate_by_id != {
            _string(item, "variant_id", "candidate"): item for item in linked
        }:
            raise BundleError("review-item candidates mismatch")
        expected_analyses = sorted(
            (
                analysis
                for candidate in linked
                for analysis in analyses_by_variant[
                    _string(candidate, "variant_id", "candidate")
                ]
            ),
            key=_canonical_json,
        )
        review_analyses = review_item.get("analyses")
        if not isinstance(review_analyses, list) or any(
            not isinstance(item, dict) for item in review_analyses
        ):
            raise BundleError("review-item analyses mismatch")
        if sorted(review_analyses, key=_canonical_json) != expected_analyses:
            raise BundleError("review-item analyses mismatch")
        if review_item.get("adjudication") != adjudication:
            raise BundleError("review-item adjudication mismatch")
        if (
            review_item.get("problem") != "candidate_only_evidence"
            or review_item.get("required_action")
            != "Review every candidate_only candidate using independent evidence."
        ):
            raise BundleError("review-item instructions mismatch")
    if set(adjudication_by_id) != set(homograph_by_id) or set(review_by_id) != set(
        homograph_by_id
    ):
        raise BundleError("homograph, adjudication, and review-item IDs differ")
    if linked_candidate_ids != set(candidate_by_id):
        raise BundleError(
            "homograph candidate IDs do not cover candidate table exactly"
        )
    for candidate in candidates:
        if candidate.get("homograph_id") not in homograph_by_id:
            raise BundleError("candidate references an unknown homograph")
    for analysis in analyses:
        if analysis.get("variant_id") not in candidate_by_id:
            raise BundleError("analysis references an unknown candidate")

    counts = _counts(homographs, candidates, analyses, adjudications)
    if counts != manifest.get("counts"):
        raise BundleError("manifest counts do not match bundle content")
    _validate_decisions(
        data / "decisions.csv",
        manifest,
        candidate_by_id,
        homograph_by_id,
        require_complete=require_complete_decisions,
    )
    if enforce_public_release and (
        manifest.get("dictionary_version") != EXPECTED_RELEASE
        or manifest.get("source_dictionary_logical_hash") != EXPECTED_SOURCE_HASH
        or counts != EXPECTED_COUNTS
    ):
        raise BundleError(
            "bundle does not match the approved public release population"
        )
    generator = manifest.get("generator")
    if (
        not isinstance(generator, dict)
        or generator.get("version") != GENERATOR_VERSION
        or re.fullmatch(r"[0-9a-f]{40}", str(generator.get("homograph_bel_commit", "")))
        is None
    ):
        raise BundleError("invalid generator provenance")
    return manifest


def summarize_bundle(root: Path, *, enforce_public_release: bool = True) -> JsonObject:
    """Return validated bundle counts for scripts and human summaries."""

    return dict(
        validate_bundle(root, enforce_public_release=enforce_public_release)["counts"]
    )


def _validate_decisions(
    path: Path,
    manifest: JsonObject,
    candidate_by_id: dict[str, JsonObject],
    homograph_by_id: dict[str, JsonObject],
    *,
    require_complete: bool,
) -> None:
    rows = _read_csv(path)
    candidate_only_ids = {
        variant_id
        for variant_id, candidate in candidate_by_id.items()
        if candidate.get("lifecycle_status") == "candidate_only"
    }
    row_by_id: dict[str, dict[str, str]] = {}
    for number, row in enumerate(rows, start=2):
        variant_id = row["variant_id"]
        if variant_id in row_by_id:
            raise BundleError(f"row {number}: duplicate decision candidate")
        row_by_id[variant_id] = row
        candidate = _known(candidate_by_id, variant_id, "decision candidate")
        homograph = _known(
            homograph_by_id,
            _string(candidate, "homograph_id", "candidate"),
            "decision homograph",
        )
        expected = {
            "dictionary_version": manifest["dictionary_version"],
            "dictionary_logical_hash": manifest["source_dictionary_logical_hash"],
            "homograph_id": candidate["homograph_id"],
            "official_surface": candidate["official_surface"],
            "variant_id": candidate["variant_id"],
            "official_stressed": candidate["official_stressed"],
            "current_lifecycle_status": "candidate_only",
            "review_schema_version": SCHEMA_VERSION,
        }
        for field, value in expected.items():
            if row[field] != value:
                raise BundleError(f"row {number}: immutable field mismatch: {field}")
        if candidate["homograph_id"] != homograph["homograph_id"]:
            raise BundleError(f"row {number}: candidate/homograph mismatch")

        decision = row["decision"]
        authored = (
            "decision",
            "evidence",
            "evidence_source",
            "reviewer",
            "reviewed_at",
            "reviewer_note",
        )
        if not decision and not require_complete:
            if any(row[field] for field in authored) or row["duplicate_of_variant_id"]:
                raise BundleError(f"row {number}: partial decision")
            continue
        if decision not in DECISIONS:
            raise BundleError(f"row {number}: unknown decision")
        if any(not row[field].strip() for field in authored):
            raise BundleError(f"row {number}: incomplete decision")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["reviewed_at"]):
            raise BundleError(f"row {number}: invalid reviewed_at")
        try:
            date.fromisoformat(row["reviewed_at"])
        except ValueError as error:
            raise BundleError(f"row {number}: invalid reviewed_at") from error
        duplicate_target = row["duplicate_of_variant_id"]
        if decision == "duplicate_of":
            target = candidate_by_id.get(duplicate_target)
            if (
                target is None
                or duplicate_target == variant_id
                or target.get("homograph_id") != candidate.get("homograph_id")
            ):
                raise BundleError(f"row {number}: invalid duplicate target")
        elif duplicate_target:
            raise BundleError(f"row {number}: unexpected duplicate target")
    if set(row_by_id) != candidate_only_ids:
        raise BundleError(
            "decision rows do not cover candidate-only candidates exactly"
        )


def _write_decision_template(
    path: Path,
    candidates: list[JsonObject],
    *,
    release: str,
    source_hash: str,
) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DECISION_HEADERS)
        writer.writeheader()
        for candidate in candidates:
            if candidate.get("lifecycle_status") != "candidate_only":
                continue
            writer.writerow(
                {
                    "dictionary_version": release,
                    "dictionary_logical_hash": source_hash,
                    "homograph_id": candidate["homograph_id"],
                    "official_surface": candidate["official_surface"],
                    "variant_id": candidate["variant_id"],
                    "official_stressed": candidate["official_stressed"],
                    "current_lifecycle_status": "candidate_only",
                    "decision": "",
                    "duplicate_of_variant_id": "",
                    "evidence": "",
                    "evidence_source": "",
                    "reviewer": "",
                    "reviewed_at": "",
                    "reviewer_note": "",
                    "review_schema_version": SCHEMA_VERSION,
                }
            )


def _counts(
    homographs: list[JsonObject],
    candidates: list[JsonObject],
    analyses: list[JsonObject],
    adjudications: list[JsonObject],
) -> JsonObject:
    cardinality = Counter(
        len(_string_list(item, "candidate_ids", "homograph")) for item in homographs
    )
    lifecycle = Counter(
        _string(item, "lifecycle_status", "candidate") for item in candidates
    )
    candidate_only_per_homograph = Counter(
        sum(
            candidate.get("lifecycle_status") == "candidate_only"
            for candidate in candidates
            if candidate.get("homograph_id") == homograph.get("homograph_id")
        )
        for homograph in homographs
    )
    return {
        "homographs": len(homographs),
        "candidates": len(candidates),
        "candidate_only_candidates": lifecycle["candidate_only"],
        "production_supported_candidates": lifecycle["production_supported"],
        "analyses": len(analyses),
        "adjudications": len(adjudications),
        "candidate_cardinality": {
            str(key): value for key, value in sorted(cardinality.items())
        },
        "candidate_only_per_homograph": {
            str(key): value
            for key, value in sorted(candidate_only_per_homograph.items())
        },
    }


def _logical_hash(data: Path) -> str:
    digest = hashlib.sha256()
    for name in CORE_JSONL_FILES:
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update((data / name).read_bytes())
    return digest.hexdigest()


def _read_jsonl(path: Path) -> list[JsonObject]:
    rows: list[JsonObject] = []
    try:
        with path.open(encoding="utf-8") as handle:
            for number, line in enumerate(handle, start=1):
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise BundleError(f"{path.name}:{number}: row must be an object")
                rows.append(value)
    except (OSError, json.JSONDecodeError) as error:
        raise BundleError(f"cannot read {path}: {error}") from error
    return rows


def _read_json(path: Path) -> JsonObject:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BundleError(f"cannot read {path}: {error}") from error
    if not isinstance(value, dict):
        raise BundleError(f"{path} must contain an object")
    return value


def _read_csv(path: Path) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if tuple(reader.fieldnames or ()) != DECISION_HEADERS:
                raise BundleError("unexpected decision headers")
            rows = []
            for number, row in enumerate(reader, start=2):
                if None in row or any(value is None for value in row.values()):
                    raise BundleError(f"row {number}: unexpected decision columns")
                rows.append(dict(row))
            return rows
    except OSError as error:
        raise BundleError(f"cannot read {path}: {error}") from error


def _write_jsonl(path: Path, rows: list[JsonObject]) -> None:
    path.write_text(
        "".join(_canonical_json(item) + "\n" for item in rows),
        encoding="utf-8",
    )


def _write_json(path: Path, value: JsonObject) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _canonical_json(value: JsonObject) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _unique_by(rows: list[JsonObject], field: str, label: str) -> dict[str, JsonObject]:
    result: dict[str, JsonObject] = {}
    for row in rows:
        key = _string(row, field, label)
        if key in result:
            raise BundleError(f"duplicate {label} ID: {key}")
        result[key] = row
    return result


def _known(values: dict[str, JsonObject], key: str, label: str) -> JsonObject:
    value = values.get(key)
    if value is None:
        raise BundleError(f"unknown {label} ID: {key}")
    return value


def _string(row: JsonObject, field: str, label: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value:
        raise BundleError(f"{label} {field} must be a non-empty string")
    return value


def _string_list(row: JsonObject, field: str, label: str) -> list[str]:
    value = row.get(field)
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(item, str) or not item for item in value)
    ):
        raise BundleError(f"{label} {field} must be a non-empty string list")
    return value


def _object(row: JsonObject, field: str, label: str) -> JsonObject:
    value = row.get(field)
    if not isinstance(value, dict):
        raise BundleError(f"{label} {field} must be an object")
    return value
