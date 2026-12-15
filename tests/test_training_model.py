import importlib.util
import unittest

TORCH_AVAILABLE = importlib.util.find_spec("torch") is not None

@unittest.skipUnless(TORCH_AVAILABLE, "PyTorch is an optional dependency in lightweight CI")
class CausalModelTests(unittest.TestCase):
    def test_forward_and_loss(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config)
        tokens = torch.randint(0, config.vocab_size, (2, 16))
        logits, loss = model(tokens, tokens)
        self.assertEqual(tuple(logits.shape), (2, 16, config.vocab_size))
        self.assertTrue(torch.isfinite(loss).item())
        loss.backward()
        self.assertTrue(any(parameter.grad is not None for parameter in model.parameters()))

    def test_sample_batch_includes_last_valid_window_and_validates_input(self):
        import torch
        from training.train import sample_batch

        block_size = 8
        data = torch.arange(103)
        torch.manual_seed(7)
        x, y = sample_batch(data, 2048, block_size, torch.device("cpu"))
        self.assertEqual(tuple(x.shape), (2048, block_size))
        self.assertEqual(tuple(y.shape), (2048, block_size))
        self.assertEqual(int(x[:, 0].max()), data.numel() - block_size - 1)
        self.assertTrue(torch.equal(y, x + 1))

        with self.assertRaisesRegex(ValueError, "one-dimensional"):
            sample_batch(data.reshape(1, -1), 2, block_size, torch.device("cpu"))
        with self.assertRaisesRegex(ValueError, "block_size"):
            sample_batch(data[:block_size], 2, block_size, torch.device("cpu"))
        with self.assertRaisesRegex(ValueError, "positive"):
            sample_batch(data, 0, block_size, torch.device("cpu"))

    def test_future_tokens_do_not_change_past_logits(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config).eval()
        original = torch.randint(0, config.vocab_size, (1, 16))
        changed = original.clone()
        changed[:, 10:] = torch.randint(0, config.vocab_size, (1, 6))
        with torch.no_grad():
            first, _ = model(original)
            second, _ = model(changed)
        self.assertTrue(torch.allclose(first[:, :10], second[:, :10], atol=1e-6))

    def test_generate_returns_tokens_and_restores_training_mode(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config)
        prompt = torch.tensor([[ord("A") + 1]], dtype=torch.long)
        generated = model.generate(prompt, max_new_tokens=3, temperature=1.0, top_k=8)
        self.assertEqual(generated.shape[0], 1)
        self.assertGreaterEqual(generated.shape[1], 1)
        self.assertLessEqual(generated.shape[1], 4)
        self.assertTrue(model.training)

    def test_generate_rejects_nonpositive_temperature(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        model = HarunexaGPT(ModelConfig(block_size=8, n_layer=1, n_head=1, n_embd=8, dropout=0.0))
        with self.assertRaisesRegex(ValueError, "temperature"):
            model.generate(torch.tensor([[1]]), temperature=0)

    def test_evaluation_is_deterministic_and_preserves_model_mode(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig
        from training.train import evaluate

        config = ModelConfig(block_size=8, n_layer=1, n_head=1, n_embd=8, dropout=0.2)
        model = HarunexaGPT(config)
        train_data = torch.arange(80) % config.vocab_size
        valid_data = torch.arange(90) % config.vocab_size
        first = evaluate(model, train_data, valid_data, 2, 8, torch.device("cpu"), 4)
        second = evaluate(model, train_data, valid_data, 2, 8, torch.device("cpu"), 4)
        self.assertEqual(first, second)
        self.assertTrue(model.training)

        model.eval()
        evaluate(model, train_data, valid_data, 2, 8, torch.device("cpu"), 4)
        self.assertFalse(model.training)

    def test_benchmark_scores_every_target_deterministically(self):
        import torch
        from training.benchmark import benchmark
        from training.model import HarunexaGPT, ModelConfig

        model = HarunexaGPT(ModelConfig(block_size=8, n_layer=1, n_head=1, n_embd=8, dropout=0.2))
        tokens = torch.arange(25) % 257
        first = benchmark(model, tokens, torch.device("cpu"))
        second = benchmark(model, tokens, torch.device("cpu"))
        self.assertEqual(first["targets_scored"], 24)
        self.assertEqual(first["mean_token_cross_entropy"], second["mean_token_cross_entropy"])
        self.assertTrue(model.training)

    def test_benchmark_rejects_too_short_stream(self):
        import torch
        from training.benchmark import benchmark
        from training.model import HarunexaGPT, ModelConfig

        model = HarunexaGPT(ModelConfig(block_size=8, n_layer=1, n_head=1, n_embd=8, dropout=0.0))
        with self.assertRaisesRegex(ValueError, "at least two"):
            benchmark(model, torch.tensor([1]), torch.device("cpu"))

    def test_one_step_training_checkpoint_and_benchmark_cli(self):
        import contextlib
        import hashlib
        import io
        import json
        import sys
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        import torch
        from training.benchmark import main as benchmark_main
        from training.train import main as train_main

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            train_path = root / "train.jsonl"
            valid_path = root / "validation.jsonl"
            sample_text = (
                "A HARUNEXA aprende padrões de linguagem em português. "
                "Este exemplo é fictício e serve apenas para verificar o ciclo técnico. "
            ) * 4
            rows = {
                "train.jsonl": [{
                    "text": sample_text, "split": "train", "document_id": "fixture-train",
                    "source": "harunexa-original-synthetic:fixture-train",
                    "source_class": "internal_synthetic",
                    "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                }],
                "validation.jsonl": [{
                    "text": sample_text + " Validação independente do fluxo de teste.",
                    "split": "validation", "document_id": "fixture-validation",
                    "source": "harunexa-original-synthetic:fixture-validation",
                    "source_class": "internal_synthetic",
                    "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                }],
            }
            files = {}
            for filename, records in rows.items():
                payload = "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in records)
                (root / filename).write_text(payload, encoding="utf-8")
                files[filename] = {
                    "documents": len(records),
                    "bytes": len(payload.encode("utf-8")),
                    "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({
                "corpus_type": "internal_synthetic_smoke",
                "third_party_sources": [],
                "not_a_legal_approval": True,
                "external_rights_registry": "not_applicable_to_this_original_internal_smoke_corpus; no external works included",
                "files": files,
            }, ensure_ascii=False), encoding="utf-8")
            checkpoint_path = root / "tiny-checkpoint.pt"
            metrics_path = checkpoint_path.with_suffix(".metrics.jsonl")
            report_path = root / "benchmark.json"

            previous_threads = torch.get_num_threads()
            torch.set_num_threads(1)
            try:
                train_args = [
                    "train.py",
                    "--train", str(train_path),
                    "--valid", str(valid_path),
                    "--manifest", str(manifest_path),
                    "--output", str(checkpoint_path),
                    "--steps", "1",
                    "--batch-size", "2",
                    "--block-size", "8",
                    "--layers", "1",
                    "--heads", "1",
                    "--width", "8",
                    "--dropout", "0",
                    "--eval-interval", "1",
                    "--eval-batches", "1",
                    "--device", "cpu",
                ]
                with patch.object(sys, "argv", train_args), contextlib.redirect_stdout(io.StringIO()):
                    train_main()

                self.assertTrue(checkpoint_path.is_file())
                self.assertTrue(metrics_path.is_file())
                checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
                self.assertEqual(checkpoint["step"], 1)
                self.assertEqual(checkpoint["model_config"]["block_size"], 8)
                self.assertTrue(torch.isfinite(torch.tensor(checkpoint["best_validation_loss"])).item())

                benchmark_args = [
                    "benchmark.py",
                    "--checkpoint", str(checkpoint_path),
                    "--data", str(valid_path),
                    "--output", str(report_path),
                    "--device", "cpu",
                ]
                with patch.object(sys, "argv", benchmark_args), contextlib.redirect_stdout(io.StringIO()):
                    benchmark_main()

                report = json.loads(report_path.read_text(encoding="utf-8"))
                self.assertEqual(report["checkpoint_step"], 1)
                self.assertGreater(report["metrics"]["targets_scored"], 0)
                self.assertTrue(report["checkpoint_sha256"])
                self.assertTrue(report["data_sha256"])

                from training.evaluate_tasks import evaluate_tasks
                tasks_path = root / "tasks.jsonl"
                tasks_path.write_text(
                    json.dumps({
                        "id": "smoke-001",
                        "category": "compreensao",
                        "prompt": "Responda em português: diga olá.",
                        "review_criteria": "Resposta pertinente em português.",
                    }, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                evaluation_path = root / "evaluation.json"
                evaluation = evaluate_tasks(
                    checkpoint_path, tasks_path, evaluation_path,
                    device_name="cpu", max_new_tokens=2, temperature=1.0, top_k=4, seed=7,
                )
                self.assertEqual(evaluation["task_count"], 1)
                self.assertEqual(evaluation["results"][0]["manual_score"], None)
                self.assertTrue(evaluation["checkpoint_sha256"])
                self.assertTrue(evaluation_path.is_file())
            finally:
                torch.set_num_threads(previous_threads)


if __name__ == "__main__":
    unittest.main()
