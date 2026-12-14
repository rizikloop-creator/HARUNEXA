import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.extract_prior_legal_device_snapshots import (
    build_report,
    extract_line,
    strip_publication_wrappers,
)


class TestExtractPriorLegalDeviceSnapshots(unittest.TestCase):
    def test_extract_line_preserves_offsets_and_hashes_text(self):
        source = 'Header\n"Art. 12-C. Prior wording:\nNext line\n'
        result = extract_line(source, r'^"?Art\. 12-C\.')
        expected = "Art. 12-C. Prior wording:"
        self.assertEqual(result["device_text"], expected)
        self.assertEqual(result["line_number"], 2)
        self.assertEqual(
            source[result["start_offset"]:result["end_offset"]],
            result["source_line"],
        )
        self.assertEqual(
            result["device_text_sha256"],
            hashlib.sha256(expected.encode("utf-8")).hexdigest(),
        )

    def test_wrapper_removal_is_limited_to_publication_marks(self):
        self.assertEqual(
            strip_publication_wrappers('§ 5º Texto anterior." (NR)'),
            "§ 5º Texto anterior.",
        )
        self.assertEqual(
            strip_publication_wrappers('“Art. 12-C. Texto anterior:'),
            "Art. 12-C. Texto anterior:",
        )

    def test_build_report_extracts_three_pre_event_snapshots_and_classifies_addition(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            amending = root / "amending"
            versions = root / "versions"
            amending.mkdir()
            versions.mkdir()

            prior_lines = {
                "lei_15125_2025.visible.txt": 'Header\n§ 5º Nos casos previstos neste artigo, o texto será revogado.\n',
                "lei_14188_2021.visible.txt": 'Header\n"Art. 12-C. Redação anterior:\n',
            }
            for name, value in prior_lines.items():
                (amending / name).write_text(value, encoding="utf-8")
            (amending / "source-archive-manifest.json").write_text(
                json.dumps({
                    "sources": [
                        {
                            "label": label,
                            "source_archived": True,
                            "raw_sha256": "a" * 64,
                            "visible_text_sha256": "b" * 64,
                            "final_url": "https://example.gov.br/source",
                            "source_archive_kind": "official_html_transcription",
                        }
                        for label in ("lei_15125_2025", "lei_14188_2021")
                    ]
                }),
                encoding="utf-8",
            )
            (versions / "original_camara_2006.extracted.txt").write_text(
                "Header\n§ 4º Aplica-se às hipóteses previstas neste artigo, redação original.\n",
                encoding="utf-8",
            )
            (versions / "version-audit.json").write_text(
                json.dumps({
                    "entries": [{
                        "label": "original_camara_2006",
                        "extraction_nonempty": True,
                        "raw_sha256": "c" * 64,
                        "normalized_text_sha256": "d" * 64,
                        "final_url": "https://www2.camara.leg.br/original",
                        "version_kind": "official_original",
                    }]
                }),
                encoding="utf-8",
            )

            records = [
                {
                    "record_id": "HNX-11340-2026-ART22-P5-REV-002",
                    "device": {"stable_key": "art-22-par-5"},
                    "event": {"event_type": "repeal"},
                },
                {
                    "record_id": "HNX-11340-2026-ART12C-CAPUT-AMEND-015",
                    "device": {"stable_key": "art-12-c-caput"},
                    "event": {"event_type": "amendment"},
                },
                {
                    "record_id": "HNX-11340-2026-ART22-P4-AMEND-016",
                    "device": {"stable_key": "art-22-par-4"},
                    "event": {"event_type": "amendment"},
                },
                {
                    "record_id": "HNX-11340-2026-ART12D-CAPUT-ADD-003",
                    "device": {"stable_key": "art-12-d"},
                    "event": {"event_type": "addition"},
                },
            ]
            registry = root / "registry.jsonl"
            registry.write_text(
                "".join(json.dumps(x) + "\n" for x in records),
                encoding="utf-8",
            )

            result = build_report(registry, amending, versions)
            self.assertEqual(result["records_total"], 4)
            self.assertEqual(result["prior_snapshots_extracted"], 3)
            self.assertEqual(result["prior_not_applicable"], 1)
            self.assertEqual(result["prior_snapshots_pending"], 0)
            self.assertEqual(result["records_failed"], 0)
            self.assertTrue(result["all_permissions_false"])
            self.assertEqual(
                next(x for x in result["entries"] if x["record_id"] == records[3]["record_id"])["prior_text_status"],
                "device_absent_before_event",
            )


if __name__ == "__main__":
    unittest.main()
