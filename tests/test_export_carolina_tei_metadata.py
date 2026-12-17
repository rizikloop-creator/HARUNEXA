import gzip
import json
import tempfile
import unittest
from pathlib import Path

from scripts.export_carolina_tei_metadata import export_metadata


REVISION = "fe2fc80a1234567890abcdef1234567890abcdef"


def tei_document(identifier: str, title: str, body: str) -> str:
    return f"""<TEI xmlns="http://www.tei-c.org/ns/1.0" xml:id="{identifier}">
      <teiHeader>
        <fileDesc>
          <titleStmt><title>{title}</title><author>Autora Exemplo</author></titleStmt>
          <publicationStmt>
            <availability status="free">
              <license target="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0</license>
            </availability>
          </publicationStmt>
          <sourceDesc><p><media url="https://example.org/{identifier}"/></p></sourceDesc>
        </fileDesc>
      </teiHeader>
      <text><body><p>{body}</p></body></text>
    </TEI>"""


class CarolinaRawMetadataExportTests(unittest.TestCase):
    def make_root(self, folder: Path) -> Path:
        root = folder / "corpus"
        taxonomy = root / "judicial_branch"
        taxonomy.mkdir(parents=True)
        xml = (
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            + tei_document("doc-1", "Decisão Exemplo", "TEXTO PRIVADO UM")
            + tei_document("doc-2", "Acórdão Exemplo", "TEXTO PRIVADO DOIS")
            + "</teiCorpus>"
        )
        with gzip.open(taxonomy / "JUDa.xml.gz", "wt", encoding="utf-8") as stream:
            stream.write(xml)
        return root

    def test_exports_only_tei_headers_and_never_authorizes_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            root = self.make_root(folder)
            output = folder / "review"
            manifest = export_metadata(root, output, ["judicial_branch"], REVISION)

            queue_path = output / manifest["queue_file"]
            raw = queue_path.read_text(encoding="utf-8")
            rows = [json.loads(line) for line in raw.splitlines() if line]
            self.assertEqual(manifest["documents_in_metadata_queue"], 2)
            self.assertEqual(manifest["source_files"], 1)
            self.assertEqual(manifest["source_revision"], REVISION)
            self.assertEqual(len(rows), 2)
            self.assertEqual({row["id"] for row in rows}, {"doc-1", "doc-2"})
            self.assertTrue(all(row["taxonomy"] == "judicial_branch" for row in rows))
            self.assertTrue(all(row["text_exported"] is False for row in rows))
            self.assertTrue(all(row["training_authorized"] is False for row in rows))
            self.assertTrue(all(row["document_text_sha256"] for row in rows))
            self.assertTrue(all(row["source_file_sha256"] for row in rows))
            self.assertNotIn("TEXTO PRIVADO UM", raw)
            self.assertNotIn("TEXTO PRIVADO DOIS", raw)
            self.assertEqual(manifest["decision"], "METADATA_ONLY_NO_TRAINING_AUTHORIZATION")

    def test_rejects_unpinned_short_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            root = self.make_root(folder)
            with self.assertRaisesRegex(ValueError, "full 40-character"):
                export_metadata(root, folder / "review", ["judicial_branch"], "fe2fc80")

    def test_rejects_unknown_taxonomy(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            root = self.make_root(folder)
            with self.assertRaisesRegex(ValueError, "unsupported taxonomy"):
                export_metadata(root, folder / "review", ["misc"], REVISION)

    def test_rejects_missing_taxonomy_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            root = folder / "corpus"
            root.mkdir()
            with self.assertRaisesRegex(ValueError, "taxonomy folder not found"):
                export_metadata(root, folder / "review", ["judicial_branch"], REVISION)


if __name__ == "__main__":
    unittest.main()
