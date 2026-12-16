import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from training.authorization import validate_training_authorization


def write_split(root, filename, row):
    payload = json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
    path = root / filename
    path.write_text(payload, encoding="utf-8")
    return {
        "documents": 1,
        "bytes": len(payload.encode("utf-8")),
        "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }


def synthetic_row(split, document_id):
    return {
        "text": f"Texto sintético original do documento {document_id} para testar o bloqueio e a autorização de treinamento.",
        "split": split,
        "document_id": document_id,
        "source": f"harunexa-original-synthetic:{document_id}",
        "source_class": "internal_synthetic",
        "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
    }


def approved_record(filename="obra-001.pdf"):
    return {
        "filename": filename,
        "work_title": "Obra pública",
        "author": "Autor identificado",
        "translator": "",
        "publication_year": "1900",
        "source_url": f"https://arquivo.gov.br/{filename}",
        "work_rights_status": "verified_public_domain",
        "translation_rights_status": "not_applicable",
        "license": "Public-Domain",
        "license_evidence_url": f"https://arquivo.gov.br/direitos-{filename}",
        "training_permission": "yes",
        "commercial_use_permission": "yes",
        "checkpoint_distribution_permission": "yes",
        "attribution_obligations": "Preservar autor, título, edição, fonte e licença nos registros e avisos.",
        "decision": "approve",
        "reviewed_at": "2026-12-14",
        "reviewer": "revisor-humano",
        "rights_note": "Autoria, edição, origem e situação jurídica foram conferidas na evidência primária.",
    }


class TrainingAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.train = self.root / "train.jsonl"
        self.valid = self.root / "validation.jsonl"
        self.manifest = self.root / "manifest.json"

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, value):
        self.manifest.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    def test_internal_synthetic_smoke_corpus_is_accepted_with_hashes(self):
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", synthetic_row("train", "doc-train")),
            "validation.jsonl": write_split(self.root, "validation.jsonl", synthetic_row("validation", "doc-validation")),
        }
        self.write_manifest({
            "corpus_type": "internal_synthetic_smoke",
            "third_party_sources": [],
            "not_a_legal_approval": True,
            "files": files,
        })

        result = validate_training_authorization(self.manifest, self.train, self.valid)
        self.assertEqual(result["authorization_type"], "internal_synthetic_smoke")
        self.assertEqual(result["train_documents"], 1)
        self.assertEqual(result["validation_documents"], 1)

    def test_pending_machado_manifest_is_rejected(self):
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", {
                "text": "Texto literário em revisão de direitos, que não deve ser treinado.",
                "split": "train",
                "document_id": "machado-001",
            }),
            "validation.jsonl": write_split(self.root, "validation.jsonl", {
                "text": "Outro texto literário em revisão de direitos, ainda não autorizado.",
                "split": "validation",
                "document_id": "machado-002",
            }),
        }
        self.write_manifest({
            "rights_decision": "PENDING_INDEPENDENT_HUMAN_REVIEW",
            "files": files,
        })

        with self.assertRaisesRegex(PermissionError, "rights are not approved"):
            validate_training_authorization(self.manifest, self.train, self.valid)

    def test_document_level_approved_external_corpus_is_accepted(self):
        approval = approved_record("obra-001.pdf")
        approval_valid = approved_record("obra-002.pdf")
        train_row = {
            "text": "Texto externo aprovado para o conjunto de treino.",
            "source": approval["source_url"],
            "license": approval["license"],
            "license_evidence_url": approval["license_evidence_url"],
            "document_id": approval["filename"],
            "language": "pt-BR",
            "split": "train",
        }
        valid_row = {
            "text": "Texto distinto da segunda obra aprovada para validação.",
            "source": approval_valid["source_url"],
            "license": approval_valid["license"],
            "license_evidence_url": approval_valid["license_evidence_url"],
            "document_id": approval_valid["filename"],
            "language": "pt-BR",
            "split": "validation",
        }
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", train_row),
            "validation.jsonl": write_split(self.root, "validation.jsonl", valid_row),
        }
        self.write_manifest({
            "rights_decision": "APPROVED_BY_DOCUMENT_REVIEW",
            "approved_files": [approval["filename"], approval_valid["filename"]],
            "rights_review": {
                approval["filename"]: approval,
                approval_valid["filename"]: approval_valid,
            },
            "files": files,
        })

        result = validate_training_authorization(self.manifest, self.train, self.valid)
        self.assertEqual(result["authorization_type"], "human_reviewed_external_documents")

    def test_external_record_without_individual_approval_is_rejected(self):
        approval = approved_record()
        row = {
            "text": "Texto de fonte externa sem registro individual de aprovação, parte um.",
            "source": approval["source_url"],
            "license": approval["license"],
            "license_evidence_url": approval["license_evidence_url"],
            "document_id": "outro-arquivo-treino.pdf",
            "split": "train",
        }
        valid_row = dict(row, text="Texto separado de fonte externa sem aprovação, parte dois.",
                         document_id="outro-arquivo-validacao.pdf", split="validation")
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", row),
            "validation.jsonl": write_split(self.root, "validation.jsonl", valid_row),
        }
        self.write_manifest({
            "rights_decision": "APPROVED_BY_DOCUMENT_REVIEW",
            "approved_files": [approval["filename"]],
            "rights_review": {approval["filename"]: approval},
            "files": files,
        })

        with self.assertRaisesRegex(PermissionError, "no valid document-level rights approval"):
            validate_training_authorization(self.manifest, self.train, self.valid)

    def test_modified_data_is_rejected_by_hash(self):
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", synthetic_row("train", "doc-train")),
            "validation.jsonl": write_split(self.root, "validation.jsonl", synthetic_row("validation", "doc-validation")),
        }
        self.write_manifest({
            "corpus_type": "internal_synthetic_smoke",
            "third_party_sources": [],
            "not_a_legal_approval": True,
            "files": files,
        })
        self.train.write_text(self.train.read_text(encoding="utf-8") + "\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            validate_training_authorization(self.manifest, self.train, self.valid)

    def test_document_id_cannot_cross_train_validation_splits(self):
        train_row = synthetic_row("train", "same-document")
        valid_row = dict(synthetic_row("validation", "same-document"), text="Conteúdo de validação diferente.")
        files = {
            "train.jsonl": write_split(self.root, "train.jsonl", train_row),
            "validation.jsonl": write_split(self.root, "validation.jsonl", valid_row),
        }
        self.write_manifest({
            "corpus_type": "internal_synthetic_smoke",
            "third_party_sources": [],
            "not_a_legal_approval": True,
            "files": files,
        })
        with self.assertRaisesRegex(ValueError, "cross-split document_id leakage"):
            validate_training_authorization(self.manifest, self.train, self.valid)


    def test_common_voice_local_owner_review_manifest_authorizes_train_split_only(self):
        import hashlib

        rows = {
            "candidate_train.jsonl": {
                "text": "Uma frase válida para treinamento experimental em português brasileiro.",
                "split": "train", "document_id": "commonvoice26-ptbr:train-1",
                "dataset_id": "cmruxo9ew00d3md07veethj6k", "language": "pt-BR",
                "source": "https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k",
                "license": "CC0-1.0",
            },
            "candidate_validation.jsonl": {
                "text": "Outra frase reservada exclusivamente para validação do modelo.",
                "split": "validation", "document_id": "commonvoice26-ptbr:valid-1",
                "dataset_id": "cmruxo9ew00d3md07veethj6k", "language": "pt-BR",
                "source": "https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k",
                "license": "CC0-1.0",
            },
            "candidate_test.jsonl": {
                "text": "Uma terceira frase fica isolada para a avaliação final.",
                "split": "test", "document_id": "commonvoice26-ptbr:test-1",
                "dataset_id": "cmruxo9ew00d3md07veethj6k", "language": "pt-BR",
                "source": "https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k",
                "license": "CC0-1.0",
            },
        }
        splits = {}
        for filename, row in rows.items():
            payload = json.dumps(row, ensure_ascii=False) + "\\n"
            (self.root / filename).write_text(payload, encoding="utf-8")
            split = "validation" if "validation" in filename else ("test" if "test" in filename else "train")
            splits[split] = {
                "records": 1,
                "file_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
            }
        self.write_manifest({
            "manifest_type": "HARUNEXA_COMMON_VOICE_26_PTBR_RIGHTS_AND_QUALITY_MANIFEST",
            "dataset_id": "cmruxo9ew00d3md07veethj6k",
            "source_url": "https://mozilladatacollective.com/datasets/cmruxo9ew00d3md07veethj6k",
            "archive_sha256": "a" * 64,
            "license": "CC0-1.0",
            "human_content_review": "APPROVED_BY_PROJECT_OWNER",
            "training_release": "AUTHORIZED_FOR_EXPERIMENTAL_PRETRAINING_TRAIN_SPLIT_ONLY",
            "splits": splits,
            "training_scope": {
                "input": "candidate_train.jsonl", "records": 1,
                "no_split_merging": True,
                "original_bpe2048_checkpoint": "PRESERVE_UNCHANGED",
                "checkpoint_distribution": "NOT_AUTHORIZED",
            },
        })
        result = validate_training_authorization(
            self.manifest,
            self.root / "candidate_train.jsonl",
            self.root / "candidate_validation.jsonl",
            self.root / "candidate_test.jsonl",
        )
        self.assertEqual(result["authorization_type"], "common_voice_dataset_level_experimental_pretraining")
        self.assertFalse(result["checkpoint_distribution_authorized"])
        self.assertFalse(result["original_checkpoints_modified"])


if __name__ == "__main__":
    unittest.main()
