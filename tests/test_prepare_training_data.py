from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from training.prepare_training_data import (
    RIGHTS_FIELDS,
    mechanical_normalize,
    prepare_corpus,
    text_quality_flags,
)


def make_text() -> str:
    sentences = [
        "A biblioteca preserva documentos históricos e oferece consulta pública aos pesquisadores.",
        "Os registros descrevem acontecimentos, personagens, lugares e relações entre diferentes épocas.",
        "A equipe organiza o material por assunto, autoria, data e procedência documental.",
        "Cada cópia recebe uma identificação própria para facilitar conferência e recuperação posterior.",
        "A leitura crítica considera o contexto da obra e não altera automaticamente a grafia original.",
        "Os dados de origem permanecem associados aos textos derivados durante todas as etapas.",
        "A revisão humana registra dúvidas, decisões, evidências e responsáveis de maneira rastreável.",
        "Os exemplos de linguagem contemporânea devem ficar separados dos textos literários históricos.",
        "A validação utiliza documentos distintos daqueles empregados para ajustar os parâmetros do modelo.",
        "A comparação de qualidade inclui coerência, precisão, gramática e respeito às instruções.",
        "Nenhuma declaração de licença substitui a verificação dos direitos da obra e da edição.",
        "Quando faltam evidências, o registro permanece bloqueado até uma revisão independente.",
        "O catálogo descreve a procedência de cada item e identifica a versão consultada.",
        "Uma equipe diferente verifica os metadados antes de liberar qualquer documento.",
        "A organização dos arquivos mantém os identificadores estáveis durante a preparação.",
        "O relatório registra quantidades aceitas, recusadas e encaminhadas para análise humana.",
        "As cópias derivadas recebem um hash próprio e apontam para o original preservado.",
        "A revisão editorial distingue erros de digitalização das características legítimas da época.",
        "O sistema separa textos explicativos, narrativas, diálogos e materiais de referência.",
        "Os responsáveis documentam todas as alterações para permitir uma auditoria posterior.",
        "A equipe compara os resultados com amostras reservadas que nunca foram usadas no ajuste.",
        "A curadoria evita misturar documentos de origem incerta com materiais autorizados.",
        "Cada conjunto precisa de objetivos claros e critérios definidos antes da ingestão.",
        "Os metadados regionais não devem ser inferidos apenas pela língua declarada na fonte.",
        "Uma obra antiga pode conter expressões diferentes das usadas no português atual.",
        "As decisões de preparação devem conservar o contexto histórico e a autoria original.",
        "O material de validação mede generalização e permanece separado do material de treino.",
    ]
    return " ".join(sentences)


def write_source(root: Path, documents: dict[str, list[dict]]) -> Path:
    data = root / "source"
    data.mkdir()
    manifest = {
        "dataset": "fixture",
        "dataset_file_sha256": "fixture-hash",
        "rights_decision": "PENDING_INDEPENDENT_HUMAN_REVIEW",
    }
    (data / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for split in ("train", "validation", "test"):
        (data / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in documents.get(split, [])),
            encoding="utf-8",
        )
    return data


def approved_registry_row(doc_id: str, title: str, source: str) -> dict[str, str]:
    return {
        "filename": doc_id,
        "work_title": title,
        "author": "Autoria revisada",
        "translator": "",
        "publication_year": "1900",
        "source_url": source,
        "work_rights_status": "verified_public_domain",
        "translation_rights_status": "not_applicable",
        "license": "Public-Domain",
        "license_evidence_url": "https://example.org/rights-evidence",
        "training_permission": "yes",
        "commercial_use_permission": "yes",
        "checkpoint_distribution_permission": "yes",
        "attribution_obligations": "Sem obrigação adicional identificada; autoria e origem serão registradas.",
        "decision": "approve",
        "reviewed_at": "2026-12-14",
        "reviewer": "human-reviewer",
        "rights_note": "A obra, a edição, a fonte e as permissões foram conferidas individualmente.",
    }


def row(doc_id: str, title: str, split: str, **extra) -> dict:
    value = {
        "document_id": doc_id,
        "work_title": title,
        "source": "https://example.org/source/" + doc_id,
        "source_urls": ["https://example.org/source/" + doc_id],
        "source_label": "Reviewed educational source",
        "language": "pt-BR",
        "split": split,
        "text": make_text() + "\\nIdentificador de amostra exclusivo: " + doc_id + ".",
        "domain": "ptbr_instruction",
        "domain_review_status": "approved",
        "group_id": "group-" + doc_id,
    }
    value.update(extra)
    return value


class TrainingReadinessTests(unittest.TestCase):
    def test_mechanical_normalization_preserves_historical_spelling_and_c1(self):
        original = "\ufeffAnno e creança.\r\nCitação \x93texto\x94\u00a0fim."
        derived, actions = mechanical_normalize(original)
        self.assertIn("Anno", derived)
        self.assertIn("creança", derived)
        self.assertIn("\x93texto\x94", derived)
        self.assertIn("\n", derived)
        self.assertIn("converted_nonbreaking_spaces", actions)
        self.assertIn("c1_controls_require_source_comparison", text_quality_flags(derived))

    def test_no_registry_means_no_training_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = {
                "train": [row("a", "Instruções", "train")],
                "validation": [row("b", "Validação", "validation")],
                "test": [row("c", "Teste", "test")],
            }
            data = write_source(root, docs)
            report = prepare_corpus(data, None, root / "out")
            self.assertEqual(report["counts"]["eligible_documents"], 0)
            self.assertFalse(report["training_ready_for_ptbr_assistant"])
            self.assertEqual((root / "out" / "eligible_train.jsonl").read_text(), "")
            queue = [json.loads(x) for x in (root / "out" / "review_queue.jsonl").read_text().splitlines()]
            self.assertEqual(len(queue), 3)
            self.assertTrue(all(item["rights_status"] == "no_document_level_rights_approval" for item in queue))

    def test_rights_approval_does_not_reclassify_machado_as_assistant_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = row(
                "machado-1", "Dom Casmurro/Capítulo I", "train",
                source="https://pt.wikisource.org/wiki/Dom_Casmurro/I",
                source_urls=["https://pt.wikisource.org/wiki/Dom_Casmurro/I"],
                source_label="Wikisource (dominio publico)",
                language="pt",
                domain=None,
                domain_review_status=None,
                group_id="dom-casmurro",
            )
            docs = {
                "train": [doc],
                "validation": [row("v", "Conversa", "validation")],
                "test": [row("t", "Teste", "test")],
            }
            data = write_source(root, docs)
            registry = root / "rights.tsv"
            with registry.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=RIGHTS_FIELDS, delimiter="\t", lineterminator="\n")
                writer.writeheader()
                writer.writerow(approved_registry_row(
                    "machado-1", "Dom Casmurro/Capítulo I",
                    "https://pt.wikisource.org/wiki/Dom_Casmurro/I",
                ))
            report = prepare_corpus(data, registry, root / "out")
            self.assertEqual(report["counts"]["eligible_documents"], 0)
            queue = [json.loads(x) for x in (root / "out" / "review_queue.jsonl").read_text().splitlines()]
            item = next(x for x in queue if x["document_id"] == "machado-1")
            self.assertEqual(item["classification"]["domain"], "historical_literary")
            self.assertFalse(item["classification"]["assistant_profile_compatible"])

    def test_approved_ptbr_instruction_document_can_enter_candidate_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = {
                "train": [row("a", "Instrução A", "train")],
                "validation": [row("b", "Instrução B", "validation")],
                "test": [row("c", "Instrução C", "test")],
            }
            data = write_source(root, docs)
            registry = root / "rights.tsv"
            with registry.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=RIGHTS_FIELDS, delimiter="\t", lineterminator="\n")
                writer.writeheader()
                for doc_id, title, split in (("a", "Instrução A", "train"), ("b", "Instrução B", "validation"), ("c", "Instrução C", "test")):
                    source = "https://example.org/source/" + doc_id
                    writer.writerow(approved_registry_row(doc_id, title, source))
            report = prepare_corpus(data, registry, root / "out")
            self.assertEqual(report["counts"]["eligible_documents"], 3)
            self.assertEqual(report["eligible_splits"]["train"]["documents"], 1)
            self.assertFalse(report["training_ready_for_ptbr_assistant"])  # minimum corpus size is intentionally enforced

    def test_duplicate_work_across_splits_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = {
                "train": [row("a", "Same work/Chapter I", "train", group_id=None)],
                "validation": [row("b", "Same work/Chapter II", "validation", group_id=None)],
                "test": [row("c", "Another work", "test", group_id=None)],
            }
            data = write_source(root, docs)
            with self.assertRaisesRegex(ValueError, "work leakage"):
                prepare_corpus(data, None, root / "out")

    def test_invalid_rights_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = {
                "train": [row("a", "A", "train")],
                "validation": [row("b", "B", "validation")],
                "test": [row("c", "C", "test")],
            }
            data = write_source(root, docs)
            registry = root / "rights.tsv"
            registry.write_text("filename\twork_title\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exact 18-column header"):
                prepare_corpus(data, registry, root / "out")


if __name__ == "__main__":
    unittest.main()
