from __future__ import annotations

import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import torch

from training.chat_format import encode_bounded_prompt, format_prompt
from training.model import HarunexaGPT, ModelConfig
from training.train_sft import (
    IGNORE_INDEX, assert_disjoint_splits, collate_examples,
    load_sft_examples, main as train_sft_main, prepare_example, sha256_file,
    validate_conversation,
)


def approved_row(identifier: str, user: str = "Explique fotossíntese.", answer: str = "É o processo pelo qual plantas usam luz para produzir energia química."):
    return {
        "id": identifier, "group_id": "group-" + identifier, "language": "pt-BR",
        "category": "general",
        "families": {
            "origin": "origin-" + identifier,
            "authorship": "author-" + identifier,
            "task": "task-" + identifier,
            "structure": "structure-" + identifier,
        },
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": answer}],
        "source_id": "harunexa-original-reviewed", "license": "CC0-1.0",
        "rights_status": "verified_license", "rights_evidence_url": "https://example.org/license-record",
        "training_permission": "yes", "commercial_use_permission": "yes",
        "checkpoint_distribution_permission": "yes",
        "attribution_obligations": "No attribution required under the recorded license.",
        "review_status": "approved", "reviewer": "independent-reviewer-1", "reviewed_at": "2026-12-14",
    }


class SFTDataTests(unittest.TestCase):
    def test_shared_chat_prompt_is_open_for_assistant(self):
        result = format_prompt([{"role": "user", "content": "Oi"}])
        self.assertTrue(result.startswith("Você é HARUNEXA"))
        self.assertTrue(result.endswith("HARUNEXA:"))
        self.assertIn("USUÁRIO:\nOi", result)

    def test_rejects_pending_rights_or_review(self):
        row = approved_row("a")
        row["review_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "review_status"):
            validate_conversation(row)
        row = approved_row("b")
        row["commercial_use_permission"] = "unknown"
        with self.assertRaisesRegex(ValueError, "commercial_use_permission"):
            validate_conversation(row)

    def test_requires_ptbr_and_alternating_messages(self):
        row = approved_row("a")
        row["language"] = "pt-PT"
        with self.assertRaisesRegex(ValueError, "pt-BR"):
            validate_conversation(row)
        row = approved_row("b")
        row["messages"].append({"role": "assistant", "content": "Outra resposta"})
        with self.assertRaisesRegex(ValueError, "alternate"):
            validate_conversation(row)

    def test_loads_approved_jsonl_and_rejects_id_leakage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "train.jsonl"
            path.write_text(json.dumps(approved_row("one"), ensure_ascii=False) + "\n", encoding="utf-8")
            loaded = load_sft_examples(path)
            self.assertEqual(len(loaded), 1)
            with self.assertRaisesRegex(ValueError, "ID leakage"):
                assert_disjoint_splits(loaded, [loaded[0]])

    def test_conversation_group_cannot_cross_splits(self):
        train = [validate_conversation(approved_row("one"))]
        other = approved_row("two", user="Pergunta diferente?", answer="Resposta diferente.")
        other["group_id"] = train[0]["group_id"]
        valid = [validate_conversation(other)]
        with self.assertRaisesRegex(ValueError, "group leakage"):
            assert_disjoint_splits(train, valid)

    def test_missing_family_metadata_blocks_before_loading_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkpoint_path = root / "base.pt"
            checkpoint_path.write_bytes(b"placeholder; the integrity gate must stop before torch.load")
            train_path = root / "train.jsonl"
            valid_path = root / "valid.jsonl"
            train_row = approved_row("train-1", user="Explique a formação dos ventos.")
            train_row.pop("families")
            valid_row = approved_row("valid-1", user="Como funciona o ciclo das rochas?")
            train_path.write_text(json.dumps(train_row, ensure_ascii=False) + "\\n", encoding="utf-8")
            valid_path.write_text(json.dumps(valid_row, ensure_ascii=False) + "\\n", encoding="utf-8")
            arguments = [
                "train_sft", "--checkpoint", str(checkpoint_path),
                "--train", str(train_path), "--valid", str(valid_path),
                "--output", str(root / "must-not-exist.pt"),
            ]
            with patch.object(sys, "argv", arguments), patch("training.train_sft.torch.load") as load_checkpoint:
                with self.assertRaisesRegex(ValueError, "families object is required"):
                    train_sft_main()
                load_checkpoint.assert_not_called()

    def test_masks_prompt_and_keeps_assistant_targets(self):
        row = approved_row("one")
        example = prepare_example(row["messages"], tokenizer=None, block_size=220)
        self.assertLessEqual(len(example["input_ids"]), 220)
        self.assertEqual(len(example["input_ids"]), len(example["target_ids"]))
        self.assertIn(IGNORE_INDEX, example["target_ids"])
        self.assertTrue(any(token != IGNORE_INDEX for token in example["target_ids"]))

    def test_one_step_sft_writes_separate_checkpoint_and_preserves_base(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = ModelConfig(
                vocab_size=257, block_size=64, n_layer=1, n_head=2, n_embd=16, dropout=0.0
            )
            base_model = HarunexaGPT(config)
            base_path = root / "base.pt"
            torch.save({
                "model_state_dict": base_model.state_dict(),
                "model_config": config.to_dict(),
                "step": 10,
                "sft_steps": 3,
                "tokenizer": {"type": "utf8-byte"},
            }, base_path)
            before_sha = sha256_file(base_path)

            train_path = root / "train.jsonl"
            valid_path = root / "valid.jsonl"
            prompts = ["Como preparar um planejamento financeiro doméstico para metas de longo prazo?","Explique por que as folhas mudam de cor durante o outono nas regiões temperadas.","Quais etapas ajudam a depurar uma falha em um programa Python com segurança?","De que maneira a energia solar pode abastecer uma residência durante o dia?","Como o sistema digestório transforma alimentos em nutrientes aproveitáveis pelo corpo?","Quais fatores influenciam a formação de chuvas em uma região tropical?","Descreva como organizar uma pequena horta com irrigação eficiente em casa.","Por que a preservação de nascentes é importante para o abastecimento de água?","Como comparar taxas de juros antes de contratar um financiamento pessoal?","Quais cuidados melhoram a acessibilidade de uma página para leitores de tela?","Explique a diferença entre memória RAM e armazenamento permanente em computadores.","Como elaborar um cronograma realista para estudar uma matéria extensa?","Quais medidas reduzem o desperdício de alimentos em restaurantes pequenos?","De que forma a vacinação ajuda a diminuir a circulação de doenças infecciosas?","Como identificar uma notícia falsa sem compartilhar informações duvidosas?","Quais são as etapas básicas para testar uma API usando requisições HTTP?","Por que a diversidade de espécies fortalece o equilíbrio de um ecossistema?","Como calcular o consumo mensal de energia elétrica de um aparelho doméstico?","Quais elementos tornam uma explicação técnica clara para pessoas iniciantes?","Descreva um método simples para registrar despesas e acompanhar o orçamento.","Como funciona a transferência de calor entre dois objetos em contato?","Quais práticas ajudam a manter cópias de segurança de arquivos importantes?","Explique como interpretar a escala de um mapa em uma atividade escolar.","De que maneira a atividade física regular influencia a saúde cardiovascular?","Como estruturar um projeto de software em etapas pequenas e verificáveis?"]
            train_rows = [
                approved_row(f"train-{i:02d}", user=prompts[i],
                             answer=f"Resposta original de treino {i:02d}, com explicação e conclusão própria.")
                for i in range(20)
            ]
            valid_rows = [
                approved_row(f"valid-{i:02d}", user=prompts[i + 20],
                             answer=f"Resposta original de validação {i:02d}, com explicação e conclusão própria.")
                for i in range(5)
            ]
            train_path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in train_rows),
                encoding="utf-8",
            )
            valid_path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in valid_rows),
                encoding="utf-8",
            )
            output_path = root / "sft.pt"

            arguments = [
                "train_sft", "--checkpoint", str(base_path),
                "--train", str(train_path), "--valid", str(valid_path),
                "--output", str(output_path), "--steps", "1",
                "--batch-size", "1", "--eval-interval", "1", "--device", "cpu",
            ]
            with patch.object(sys, "argv", arguments):
                train_sft_main()

            self.assertTrue(output_path.is_file())
            self.assertEqual(sha256_file(base_path), before_sha)
            result = torch.load(output_path, map_location="cpu", weights_only=True)
            self.assertEqual(result["base_checkpoint_sha256"], before_sha)
            self.assertEqual(result["task"], "supervised-fine-tuning-pt-BR-conversations-v1")
            self.assertEqual(result["sft_step"], 1)
            self.assertEqual(result["sft_steps"], 4)
            self.assertEqual(result["sft_data"]["train_examples"], 20)
            self.assertEqual(result["sft_data"]["validation_examples"], 5)
            self.assertEqual(result["sft_data"]["integrity_report"]["status"], "PASS")
            self.assertTrue(output_path.with_suffix(".metrics.jsonl").is_file())

    def test_sft_and_inference_share_the_same_bounded_prompt(self):
        messages = [
            {"role": "user", "content": "Explique a diferença entre massa e peso."},
            {"role": "assistant", "content": "Massa mede a quantidade de matéria; peso é força gravitacional."},
            {"role": "user", "content": "E na Lua, o que muda?"},
            {"role": "assistant", "content": "A massa permanece; o peso diminui por causa da gravidade menor."},
        ]
        block_size = 96
        answer_ids = [byte + 1 for byte in messages[-1]["content"].encode("utf-8")]
        # The final window also stores EOS, so the shared prompt budget is one token smaller.
        prompt_budget = block_size - len(answer_ids) - 1
        expected_prompt = encode_bounded_prompt(
            messages[:-1],
            lambda value: [byte + 1 for byte in value.encode("utf-8")],
            prompt_budget,
            byte_level=True,
        )
        example = prepare_example(messages, tokenizer=None, block_size=block_size)
        self.assertEqual(example["input_ids"][:len(expected_prompt)], expected_prompt)
        self.assertLessEqual(len(example["input_ids"]), block_size)

    def test_collation_and_masked_model_loss_are_finite(self):
        rows = [
            approved_row("one"),
            approved_row("two", user="Quanto é 2 + 2?", answer="4."),
        ]
        encoded = [prepare_example(row["messages"], tokenizer=None, block_size=220) for row in rows]
        x, y = collate_examples(encoded, torch.device("cpu"))
        model = HarunexaGPT(ModelConfig(
            vocab_size=257, block_size=220, n_layer=1, n_head=2, n_embd=16, dropout=0.0
        ))
        logits, _, _ = model(x)
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, 257), y.reshape(-1), ignore_index=IGNORE_INDEX
        )
        self.assertTrue(torch.isfinite(loss).item())


if __name__ == "__main__":
    unittest.main()
