import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import torch

from training.model import HarunexaGPT, ModelConfig
from training.sft import (
    SFTDataError,
    build_sft_example,
    load_approved_examples,
    run_sft,
    sha256_file,
    validate_base_provenance,
)


def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


PROMPTS = [
    "Como preparar um planejamento financeiro doméstico para metas de longo prazo?",
    "Explique por que as folhas mudam de cor durante o outono nas regiões temperadas.",
    "Quais etapas ajudam a depurar uma falha em um programa Python com segurança?",
    "De que maneira a energia solar pode abastecer uma residência durante o dia?",
    "Como o sistema digestório transforma alimentos em nutrientes aproveitáveis pelo corpo?",
    "Quais fatores influenciam a formação de chuvas em uma região tropical?",
    "Descreva como organizar uma pequena horta com irrigação eficiente em casa.",
    "Por que a preservação de nascentes é importante para o abastecimento de água?",
    "Como comparar taxas de juros antes de contratar um financiamento pessoal?",
    "Quais cuidados melhoram a acessibilidade de uma página para leitores de tela?",
    "Explique a diferença entre memória RAM e armazenamento permanente em computadores.",
    "Como elaborar um cronograma realista para estudar uma matéria extensa?",
    "Quais medidas reduzem o desperdício de alimentos em restaurantes pequenos?",
    "De que forma a vacinação ajuda a diminuir a circulação de doenças infecciosas?",
    "Como identificar uma notícia falsa sem compartilhar informações duvidosas?",
    "Quais são as etapas básicas para testar uma API usando requisições HTTP?",
    "Por que a diversidade de espécies fortalece o equilíbrio de um ecossistema?",
    "Como calcular o consumo mensal de energia elétrica de um aparelho doméstico?",
    "Quais elementos tornam uma explicação técnica clara para pessoas iniciantes?",
    "Descreva um método simples para registrar despesas e acompanhar o orçamento.",
    "Como funciona a transferência de calor entre dois objetos em contato?",
    "Quais práticas ajudam a manter cópias de segurança de arquivos importantes?",
    "Explique como interpretar a escala de um mapa em uma atividade escolar.",
    "De que maneira a atividade física regular influencia a saúde cardiovascular?",
    "Como estruturar um projeto de software em etapas pequenas e verificáveis?",
]


def approved_row(identifier, prompt="Quanto é 2 + 2?", response="4."):
    return {
        "id": identifier,
        "prompt": prompt,
        "response": response,
        "source_id": "source-" + identifier,
        "group_id": "group-" + identifier,
        "category": "general",
        "families": {
            "origin": "origin-" + identifier,
            "authorship": "author-" + identifier,
            "task": "task-" + identifier,
            "structure": "structure-" + identifier,
        },
        "source": "conteúdo original revisado",
        "license": "OWNED-ORIGINAL",
        "rights_status": "approved",
        "review_status": "approved",
        "reviewer": "revisor-humano",
        "reviewed_at": "2026-12-14T12:00:00Z",
    }


class SFTPipelineTests(unittest.TestCase):
    def test_loss_targets_only_assistant_response(self):
        inputs, labels = build_sft_example(
            "Responda em uma palavra: sim ou não.",
            "Sim.",
            tokenizer=None,
            block_size=128,
        )
        self.assertEqual(inputs.ndim, 1)
        self.assertEqual(labels.shape, inputs.shape)
        masked = (labels == -100).nonzero().flatten()
        active = (labels != -100).nonzero().flatten()
        self.assertGreater(masked.numel(), 0)
        self.assertGreater(active.numel(), 0)
        self.assertEqual(int(active[0]), int(masked[-1]) + 1)
        self.assertLessEqual(inputs.numel(), 128)

    def test_unapproved_example_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            row = approved_row("bad-1")
            row["rights_status"] = "pending"
            write_jsonl(path, [row])
            with self.assertRaisesRegex(SFTDataError, "unapproved"):
                load_approved_examples(path, tokenizer=None, block_size=128)

    def test_dataset_rejects_missing_human_review_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            row = approved_row("bad-2")
            row.pop("reviewer")
            write_jsonl(path, [row])
            with self.assertRaisesRegex(SFTDataError, "approval/provenance"):
                load_approved_examples(path, tokenizer=None, block_size=128)

    def test_ai_assisted_ptbr_instruction_draft_remains_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            queue = Path(tmp) / "ai-assisted-draft.jsonl"
            row = approved_row("draft-1")
            row.update({
                "source": "HARUNEXA internal AI-assisted draft; requires human review",
                "license": "PENDING_REVIEW",
                "rights_status": "pending",
                "review_status": "pending",
                "reviewer": "PENDING_HUMAN_REVIEW",
                "reviewed_at": "PENDING",
            })
            write_jsonl(queue, [row])
            with self.assertRaisesRegex(SFTDataError, "unapproved"):
                load_approved_examples(queue, tokenizer=None, block_size=128)

    def test_legacy_sft_blocks_missing_family_metadata_before_loading_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train_path = root / "train.jsonl"
            valid_path = root / "valid.jsonl"
            train = approved_row("train-1")
            train.pop("families")
            write_jsonl(train_path, [train])
            write_jsonl(valid_path, [approved_row("valid-1", "Como ocorre a formação das nuvens?", "A condensação do vapor de água.")])
            with patch("training.sft.torch.load") as load_checkpoint:
                with self.assertRaisesRegex(SFTDataError, "families.origin/authorship/task/structure"):
                    run_sft(
                        root / "base.pt", root / "provenance.json",
                        train_path, valid_path, root / "candidate.pt",
                        steps=1, batch_size=1, learning_rate=1e-4,
                        eval_interval=1, device_name="cpu",
                    )
                load_checkpoint.assert_not_called()

    def test_base_checkpoint_requires_approved_rights_review_and_matching_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.pt"
            base.write_bytes(b"checkpoint-fixture")
            pending = root / "pending.json"
            pending.write_text(json.dumps({
                "rights_review": {"status": "pending", "reviewer": "x", "reviewed_at": "2026-12-14"},
                "checkpoint": {"sha256": sha256_file(base)},
            }), encoding="utf-8")
            with self.assertRaisesRegex(SFTDataError, "independent rights_review"):
                validate_base_provenance(pending, base)
            approved = root / "approved.json"
            approved.write_text(json.dumps({
                "rights_review": {"status": "approved", "reviewer": "revisor-humano", "reviewed_at": "2026-12-14T12:00:00Z"},
                "checkpoint": {"sha256": "0" * 64},
            }), encoding="utf-8")
            with self.assertRaisesRegex(SFTDataError, "SHA-256"):
                validate_base_provenance(approved, base)

    def test_one_step_sft_creates_a_new_checkpoint_without_overwriting_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.pt"
            output = root / "sft.pt"
            config = ModelConfig(vocab_size=257, block_size=128, n_layer=1, n_head=1, n_embd=8, dropout=0.0)
            model = HarunexaGPT(config)
            torch.save({
                "model_state_dict": model.state_dict(),
                "model_config": config.to_dict(),
                "tokenizer": {"type": "utf8-byte"},
                "step": 2,
            }, base)
            provenance = root / "base-provenance.json"
            provenance.write_text(json.dumps({
                "rights_review": {"status": "approved", "reviewer": "revisor-humano", "reviewed_at": "2026-12-14T12:00:00Z"},
                "checkpoint": {"sha256": sha256_file(base)},
            }), encoding="utf-8")
            train_path, valid_path = root / "train.jsonl", root / "valid.jsonl"
            train_rows = [
                approved_row(f"train-{i:02d}", PROMPTS[i], f"Resp treino {i:02d}.")
                for i in range(20)
            ]
            valid_rows = [
                approved_row(f"valid-{i:02d}", PROMPTS[i + 20], f"Resp validacao {i:02d}.")
                for i in range(5)
            ]
            write_jsonl(train_path, train_rows)
            write_jsonl(valid_path, valid_rows)
            previous_hash = sha256_file(base)
            report = run_sft(
                base, provenance, train_path, valid_path, output,
                steps=2, batch_size=1, learning_rate=1e-4, eval_interval=1,
                seed=7, device_name="cpu",
            )
            self.assertTrue(output.is_file())
            self.assertTrue(output.with_suffix(".sft-report.json").is_file())
            self.assertEqual(sha256_file(base), previous_hash)
            saved = torch.load(output, map_location="cpu", weights_only=True)
            self.assertEqual(saved["step"], 2)
            self.assertEqual(saved["sft_steps"], 2)
            self.assertEqual(report["train_examples"], 20)
            self.assertEqual(report["validation_examples"], 5)
            self.assertEqual(report["integrity_report"]["status"], "PASS")

    def test_one_step_sft_supports_legacy_checkpoint_signature(self):
        from training.legacy_model import LegacyHarunexaGPT

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base, output = root / "legacy-base.pt", root / "legacy-sft.pt"
            config = ModelConfig(vocab_size=257, block_size=128, n_layer=1, n_head=1, n_embd=8, dropout=0.0)
            model = LegacyHarunexaGPT(config)
            torch.save({
                "model_state_dict": model.state_dict(),
                "model_config": config.to_dict(),
                "tokenizer": {"type": "utf8-byte"},
                "step": 15000,
            }, base)
            provenance = root / "legacy-base-provenance.json"
            provenance.write_text(json.dumps({
                "rights_review": {"status": "approved", "reviewer": "revisor-humano", "reviewed_at": "2026-12-14T12:00:00Z"},
                "checkpoint": {"sha256": sha256_file(base)},
            }), encoding="utf-8")
            train_path, valid_path = root / "legacy-train.jsonl", root / "legacy-valid.jsonl"
            train_rows = [
                approved_row(f"legacy-train-{i:02d}", PROMPTS[i], f"Resp treino {i:02d}.")
                for i in range(20)
            ]
            valid_rows = [
                approved_row(f"legacy-valid-{i:02d}", PROMPTS[i + 20], f"Resp validacao {i:02d}.")
                for i in range(5)
            ]
            write_jsonl(train_path, train_rows)
            write_jsonl(valid_path, valid_rows)

            report = run_sft(
                base, provenance, train_path, valid_path, output,
                steps=1, batch_size=1, learning_rate=1e-4, eval_interval=1,
                seed=11, device_name="cpu",
            )
            self.assertTrue(output.is_file())
            saved = torch.load(output, map_location="cpu", weights_only=True)
            self.assertEqual(saved["model_architecture"], "legacy-layernorm-learned-position-v1")
            self.assertEqual(report["model_architecture"], "legacy-layernorm-learned-position-v1")

    def test_sft_cannot_overwrite_base_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "same.pt"
            with self.assertRaisesRegex(SFTDataError, "must not overwrite"):
                run_sft(path, path, path, path, path)

    def test_long_answer_is_split_into_lossless_windows(self):
        from training.train_sft import prepare_examples
        answer = ("HARUNEXA preserva todo o conteúdo. " * 40).strip()
        messages = [{"role": "user", "content": "Explique como funciona."},
                    {"role": "assistant", "content": answer}]
        windows = prepare_examples(messages, tokenizer=None, block_size=64)
        expected = [byte + 1 for byte in answer.encode("utf-8")]
        covered = [token for window in windows for token in window["answer_token_ids"]]
        self.assertGreater(len(windows), 1)
        self.assertEqual(covered, expected)
        self.assertTrue(all(len(window["input_ids"]) <= 64 for window in windows))

    def test_all_assistant_responses_in_33_synthetic_fixtures_are_used_losslessly(self):
        import hashlib
        from sft_fixtures import make_sft_test_conversations, write_sft_test_jsonl
        from training.train_sft import (
            encode_no_eos,
            load_sft_examples,
            prepare_conversation_examples,
        )

        with tempfile.TemporaryDirectory() as tmp:
            queue = Path(tmp) / "synthetic-sft-fixtures.jsonl"
            write_sft_test_jsonl(queue, make_sft_test_conversations(33))
            rows = load_sft_examples(queue)
        self.assertEqual(len(rows), 33)
        total_responses = 0
        total_windows = 0

        for row in rows:
            responses = [
                message["content"]
                for message in row["messages"]
                if message["role"] == "assistant"
            ]
            windows = prepare_conversation_examples(
                row["messages"], tokenizer=None, block_size=128
            )
            total_responses += len(responses)
            total_windows += len(windows)
            self.assertEqual(
                {window["response_index"] for window in windows},
                set(range(len(responses))),
            )

            for response_index, response in enumerate(responses):
                response_windows = [
                    window for window in windows
                    if window["response_index"] == response_index
                ]
                covered = [
                    token
                    for window in response_windows
                    for token in window["answer_token_ids"]
                ]
                self.assertGreater(len(response_windows), 0)
                self.assertEqual(covered, encode_no_eos(response, tokenizer=None))
                expected_sha = hashlib.sha256(response.encode("utf-8")).hexdigest()
                self.assertTrue(
                    all(window["response_sha256"] == expected_sha for window in response_windows)
                )
                self.assertTrue(
                    all(len(window["input_ids"]) <= 128 for window in response_windows)
                )

        self.assertEqual(total_responses, 99)
        self.assertGreaterEqual(total_windows, total_responses)

    def test_conversation_windowing_rejects_incomplete_turns(self):
        from training.train_sft import prepare_conversation_examples
        with self.assertRaisesRegex(ValueError, "complete user/assistant pairs"):
            prepare_conversation_examples(
                [{"role": "user", "content": "Oi."}],
                tokenizer=None,
                block_size=64,
            )

    def test_single_example_wrapper_refuses_silent_truncation(self):
        from training.train_sft import prepare_example
        messages = [{"role": "user", "content": "Resuma."},
                    {"role": "assistant", "content": "Resposta longa. " * 30}]
        with self.assertRaisesRegex(ValueError, "use prepare_examples"):
            prepare_example(messages, tokenizer=None, block_size=64)


if __name__ == "__main__":
    unittest.main()
