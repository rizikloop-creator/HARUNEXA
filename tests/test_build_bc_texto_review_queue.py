import tempfile
import unittest
from pathlib import Path

from scripts.build_bc_texto_review_queue import build_queue


class TestBuildBcTextoReviewQueue(unittest.TestCase):
    def test_builds_per_file_rows_and_keeps_ambiguous_titles_unassigned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inventory = root / "inventory.csv"
            attempts = root / "attempts.csv"
            inventory.write_text(
                "Autor,quantidade_obras,titulos,arquivos,verificacao_direitos,aprovado_treinamento\n"
                '"Autor A",2,"Título 1 | Título 2","a.pdf | b.pdf",PENDENTE,NAO\n'
                '"Autor B",2,"Título só","c.pdf | d.pdf",PENDENTE,NAO\n',
                encoding="utf-8",
            )
            attempts.write_text(
                "filename,Autor,Título,status_download,texto_extraido,termos_encontrados,situacao\n"
                'a.pdf,"Autor A","Título 1","ERRO: 404 Client Error: Not Found for url: https://example.org/a.pdf",,,VERIFICAR_MANUALMENTE\n',
                encoding="utf-8",
            )
            rows, groups, summary = build_queue(inventory, attempts)
            self.assertEqual(summary["author_groups"], 2)
            self.assertEqual(summary["documents"], 4)
            self.assertEqual(summary["http_404_attempts"], 1)
            self.assertEqual(summary["author_groups_with_ambiguous_title_file_mapping"], 1)
            self.assertTrue(summary["all_permissions_false"])
            row_c = next(row for row in rows if row["filename"] == "c.pdf")
            self.assertEqual(row_c["work_title"], "")
            self.assertEqual(row_c["title_mapping_status"], "group_title_file_mapping_ambiguous")
            row_a = next(row for row in rows if row["filename"] == "a.pdf")
            self.assertEqual(row_a["download_status"], "http_404_on_attempted_path_only")
            self.assertEqual(row_a["training_allowed"], "false")
            self.assertEqual(groups[1]["title_candidates_group"], "Título só")

    def test_duplicate_filename_fails_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inventory = root / "inventory.csv"
            attempts = root / "attempts.csv"
            inventory.write_text(
                "Autor,quantidade_obras,titulos,arquivos,verificacao_direitos,aprovado_treinamento\n"
                '"Autor A",2,"Título 1 | Título 2","a.pdf | a.pdf",PENDENTE,NAO\n',
                encoding="utf-8",
            )
            attempts.write_text("filename,Autor,Título,status_download,texto_extraido,termos_encontrados,situacao\n", encoding="utf-8")
            _, _, summary = build_queue(inventory, attempts)
            self.assertTrue(any("duplicado" in error for error in summary["errors"]))


if __name__ == "__main__":
    unittest.main()
