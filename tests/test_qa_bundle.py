import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.qa_bundle import (
    CORE_JSONL_FILES,
    BundleError,
    build_bundle,
    summarize_bundle,
    validate_bundle,
)


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.write_text(
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows
        ),
        encoding="utf-8",
    )


class QABundleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "dictionary"
        self.output = self.root / "bundle"
        self.source.mkdir()

        homographs = [
            {
                "dictionary_version": "RELEASE-TEST",
                "homograph_id": "h_keep",
                "official_surface": "плачу",
                "status": "contextual",
                "candidate_ids": ["v_candidate", "v_supported"],
            },
            {
                "dictionary_version": "RELEASE-TEST",
                "homograph_id": "h_complete",
                "official_surface": "замак",
                "status": "contextual",
                "candidate_ids": ["v_complete_a", "v_complete_b"],
            },
            {
                "dictionary_version": "RELEASE-TEST",
                "homograph_id": "h_free",
                "official_surface": "вольны",
                "status": "free_variant",
                "candidate_ids": ["v_free_a", "v_free_b"],
            },
        ]
        candidates = [
            {
                "homograph_id": "h_keep",
                "variant_id": "v_candidate",
                "official_surface": "плачу",
                "official_stressed": "плачу́",
                "lifecycle_status": "candidate_only",
            },
            {
                "homograph_id": "h_keep",
                "variant_id": "v_supported",
                "official_surface": "плачу",
                "official_stressed": "пла́чу",
                "lifecycle_status": "production_supported",
            },
            *(
                {
                    "homograph_id": homograph_id,
                    "variant_id": variant_id,
                    "official_surface": surface,
                    "official_stressed": stressed,
                    "lifecycle_status": "production_supported",
                }
                for homograph_id, variant_id, surface, stressed in (
                    ("h_complete", "v_complete_a", "замак", "за́мак"),
                    ("h_complete", "v_complete_b", "замак", "зама́к"),
                    ("h_free", "v_free_a", "вольны", "во́льны"),
                    ("h_free", "v_free_b", "вольны", "вольны́"),
                )
            ),
        ]
        analyses = [
            {
                "analysis_id": "a_candidate",
                "variant_id": "v_candidate",
                "lemma": "плаціць",
                "pos": "V",
            },
            {
                "analysis_id": "a_supported",
                "variant_id": "v_supported",
                "lemma": "плач",
                "pos": "N",
            },
        ]
        write_jsonl(self.source / "homographs.jsonl", homographs)
        write_jsonl(self.source / "candidates.jsonl", candidates)
        write_jsonl(self.source / "analyses.jsonl", analyses)
        (self.source / "manifest.json").write_text(
            json.dumps(
                {
                    "release": "RELEASE-TEST",
                    "schema_version": "dictionary-v2",
                    "logical_hash": "source-logical-hash",
                }
            ),
            encoding="utf-8",
        )
        self.adjudications = self.root / "adjudications.jsonl"
        write_jsonl(
            self.adjudications,
            [
                {
                    "dictionary_version": "RELEASE-TEST",
                    "homograph_id": "h_keep",
                    "official_surface": "плачу",
                    "candidate_ids": ["v_candidate", "v_supported"],
                    "outcome": "needs_follow_up",
                    "confidence": "low",
                    "rule_code": "candidate_only_evidence",
                }
            ],
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_builds_exact_candidate_only_contextual_handoff(self) -> None:
        manifest = build_bundle(self.source, self.adjudications, self.output)

        self.assertEqual(manifest["counts"]["homographs"], 1)
        self.assertEqual(manifest["counts"]["candidates"], 2)
        self.assertEqual(manifest["counts"]["candidate_only_candidates"], 1)
        self.assertEqual(manifest["counts"]["analyses"], 2)
        self.assertEqual(manifest["counts"]["adjudications"], 1)
        self.assertEqual(
            manifest["source_dictionary_logical_hash"], "source-logical-hash"
        )

        review_item = json.loads(
            (self.output / "data/review-items.jsonl").read_text().strip()
        )
        self.assertEqual(review_item["homograph"]["homograph_id"], "h_keep")
        self.assertEqual(len(review_item["candidates"]), 2)
        self.assertEqual(len(review_item["analyses"]), 2)

        with (self.output / "data/decisions.csv").open(
            encoding="utf-8", newline=""
        ) as handle:
            decisions = list(csv.DictReader(handle))
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0]["variant_id"], "v_candidate")
        self.assertEqual(decisions[0]["decision"], "")

        with self.assertRaisesRegex(BundleError, "approved public release"):
            validate_bundle(self.output)
        validated = validate_bundle(self.output, enforce_public_release=False)
        self.assertEqual(validated["logical_hash"], manifest["logical_hash"])
        self.assertEqual(
            summarize_bundle(self.output, enforce_public_release=False),
            manifest["counts"],
        )
        self.assertEqual(manifest["generator"]["version"], "1.0.0")
        self.assertEqual(len(manifest["generator"]["homograph_bel_commit"]), 40)

    def test_validation_detects_tampering(self) -> None:
        build_bundle(self.source, self.adjudications, self.output)
        path = self.output / "data/homographs.jsonl"
        path.write_text(path.read_text(encoding="utf-8") + "{}\n", encoding="utf-8")

        with self.assertRaisesRegex(BundleError, "hash mismatch"):
            validate_bundle(self.output, enforce_public_release=False)

    def test_command_line_validator_and_summary(self) -> None:
        build_bundle(self.source, self.adjudications, self.output)

        validation = subprocess.run(
            [
                sys.executable,
                "tools/validate_bundle.py",
                str(self.output),
                "--allow-other-release",
            ],
            cwd=Path(__file__).parents[1],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            validation.stdout.strip(), "Bundle valid: 1 homographs, 1 pending decisions"
        )

        summary = subprocess.run(
            [
                sys.executable,
                "tools/summarize.py",
                str(self.output),
                "--json",
                "--allow-other-release",
            ],
            cwd=Path(__file__).parents[1],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(json.loads(summary.stdout)["candidate_only_candidates"], 1)

    def test_complete_decision_validation_enforces_evidence_and_duplicate_target(
        self,
    ) -> None:
        build_bundle(self.source, self.adjudications, self.output)
        path = self.output / "data/decisions.csv"
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
            headers = tuple(rows[0])
        row = rows[0]
        row.update(
            {
                "decision": "duplicate_of",
                "duplicate_of_variant_id": "v_supported",
                "evidence": "Independent dictionary entry 123.",
                "evidence_source": "https://example.test/dictionary/123",
                "reviewer": "Reviewer",
                "reviewed_at": "2026-07-18",
                "reviewer_note": "Same pronunciation identity.",
            }
        )
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        validate_bundle(
            self.output,
            require_complete_decisions=True,
            enforce_public_release=False,
        )

        row["duplicate_of_variant_id"] = "v_unknown"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerow(row)
        with self.assertRaisesRegex(BundleError, "duplicate target"):
            validate_bundle(
                self.output,
                require_complete_decisions=True,
                enforce_public_release=False,
            )

    def test_validation_rejects_rehashed_cross_table_mismatch(self) -> None:
        build_bundle(self.source, self.adjudications, self.output)
        path = self.output / "data/candidates.jsonl"
        rows = [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]
        rows[0]["homograph_id"] = "h_complete"
        write_jsonl(path, rows)
        self._rehash_immutable_files()

        with self.assertRaisesRegex(BundleError, "candidate/homograph"):
            validate_bundle(self.output, enforce_public_release=False)

    def test_validation_rejects_rehashed_review_item_mismatch(self) -> None:
        build_bundle(self.source, self.adjudications, self.output)
        path = self.output / "data/review-items.jsonl"
        item = json.loads(path.read_text(encoding="utf-8"))
        item["candidates"] = item["candidates"][:1]
        write_jsonl(path, [item])
        self._rehash_immutable_files()

        with self.assertRaisesRegex(BundleError, "review-item candidates"):
            validate_bundle(self.output, enforce_public_release=False)

    def test_complete_decision_requires_hyphenated_iso_date(self) -> None:
        build_bundle(self.source, self.adjudications, self.output)
        path = self.output / "data/decisions.csv"
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
            headers = tuple(rows[0])
        rows[0].update(
            {
                "decision": "production_supported",
                "evidence": "Independent dictionary entry.",
                "evidence_source": "Dictionary page 1.",
                "reviewer": "Reviewer",
                "reviewed_at": "20260718",
                "reviewer_note": "Exact stress confirmed.",
            }
        )
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)

        with self.assertRaisesRegex(BundleError, "invalid reviewed_at"):
            validate_bundle(
                self.output,
                require_complete_decisions=True,
                enforce_public_release=False,
            )

    def _rehash_immutable_files(self) -> None:
        data = self.output / "data"
        manifest_path = data / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        digest = hashlib.sha256()
        for name in CORE_JSONL_FILES:
            content = (data / name).read_bytes()
            manifest["files"][name] = hashlib.sha256(content).hexdigest()
            digest.update(name.encode())
            digest.update(b"\0")
            digest.update(content)
        manifest["logical_hash"] = digest.hexdigest()
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
