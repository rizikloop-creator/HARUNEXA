import importlib.util
import unittest

TORCH_AVAILABLE = importlib.util.find_spec("torch") is not None

@unittest.skipUnless(TORCH_AVAILABLE, "PyTorch is an optional dependency in lightweight CI")
class CausalModelTests(unittest.TestCase):
    def test_model_config_rejects_odd_rope_head_dimension(self):
        from training.model import ModelConfig

        with self.assertRaisesRegex(ValueError, "per-head dimension must be even"):
            ModelConfig(block_size=16, n_layer=1, n_head=1, n_embd=9).validate()

    def test_cached_forward_rejects_context_overflow(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config).eval()
        with torch.no_grad():
            _, _, cache = model(torch.randint(0, config.vocab_size, (1, 12)))
            with self.assertRaisesRegex(ValueError, "exceeds configured block_size"):
                model(torch.randint(0, config.vocab_size, (1, 5)), kv_caches=cache)

    def test_forward_and_loss(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config)
        tokens = torch.randint(0, config.vocab_size, (2, 16))
        logits, loss, _ = model(tokens, tokens)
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
            first, _, _ = model(original)
            second, _, _ = model(changed)
        self.assertTrue(torch.allclose(first[:, :10], second[:, :10], atol=1e-5))

    def test_cached_forward_matches_full_forward_for_single_and_chunked_decode(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        torch.manual_seed(123)
        config = ModelConfig(block_size=16, n_layer=2, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config).eval()
        tokens = torch.randint(0, config.vocab_size, (2, 11))

        with torch.no_grad():
            full_logits, _, _ = model(tokens)

            # Single-token decoding must reproduce every position from full attention.
            cache = None
            single_step_logits = []
            for position in range(tokens.shape[1]):
                step_logits, _, cache = model(tokens[:, position:position + 1], kv_caches=cache)
                single_step_logits.append(step_logits)
            cached_single = torch.cat(single_step_logits, dim=1)

            # Multi-token chunks exercise the offset causal mask for Q > 1.
            prefix, _, cache = model(tokens[:, :4])
            middle, _, cache = model(tokens[:, 4:8], kv_caches=cache)
            suffix, _, cache = model(tokens[:, 8:], kv_caches=cache)
            cached_chunked = torch.cat([prefix, middle, suffix], dim=1)

        self.assertTrue(torch.allclose(full_logits, cached_single, atol=1e-5, rtol=1e-5))
        self.assertTrue(torch.allclose(full_logits, cached_chunked, atol=1e-5, rtol=1e-5))

    def test_generated_sequence_is_identical_with_and_without_kv_cache(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        torch.manual_seed(321)
        config = ModelConfig(vocab_size=257, block_size=16, n_layer=2, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config).eval()
        prompt = torch.tensor([[72, 101, 108, 108, 111]], dtype=torch.long)

        with torch.no_grad():
            torch.manual_seed(777)
            cached = model.generate(
                prompt.clone(), max_new_tokens=5, temperature=0.8,
                top_k=40, top_p=1.0, repetition_penalty=1.0, use_cache=True,
            )
            torch.manual_seed(777)
            uncached = model.generate(
                prompt.clone(), max_new_tokens=5, temperature=0.8,
                top_k=40, top_p=1.0, repetition_penalty=1.0, use_cache=False,
            )

        self.assertTrue(torch.equal(cached, uncached))
        self.assertEqual(tuple(cached.shape), tuple(uncached.shape))
        self.assertTrue(torch.equal(cached[:, :prompt.shape[1]], prompt))
        self.assertGreater(cached.shape[1], prompt.shape[1])
        self.assertLessEqual(cached.shape[1], prompt.shape[1] + 5)

    def test_cached_and_full_recompute_generation_match(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        torch.manual_seed(2026)
        config = ModelConfig(block_size=16, n_layer=2, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config).eval()
        prompt = torch.tensor([[11, 12, 13, 14, 15, 16]], dtype=torch.long)

        torch.manual_seed(77)
        cached = model.generate(
            prompt.clone(), max_new_tokens=10, temperature=1.0, top_k=1,
            top_p=1.0, repetition_penalty=1.0, use_cache=True,
        )
        torch.manual_seed(77)
        recomputed = model.generate(
            prompt.clone(), max_new_tokens=10, temperature=1.0, top_k=1,
            top_p=1.0, repetition_penalty=1.0, use_cache=False,
        )
        self.assertTrue(torch.equal(cached, recomputed))

    def test_cached_generation_rebuilds_after_context_window_rollover(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        torch.manual_seed(2027)
        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=16, dropout=0.0)
        model = HarunexaGPT(config).eval()
        prompt = torch.arange(1, 17, dtype=torch.long).unsqueeze(0)

        torch.manual_seed(78)
        cached = model.generate(
            prompt.clone(), max_new_tokens=20, temperature=1.0, top_k=1,
            top_p=1.0, repetition_penalty=1.0, use_cache=True,
        )
        torch.manual_seed(78)
        recomputed = model.generate(
            prompt.clone(), max_new_tokens=20, temperature=1.0, top_k=1,
            top_p=1.0, repetition_penalty=1.0, use_cache=False,
        )
        self.assertTrue(torch.equal(cached, recomputed))

    def test_generate_returns_tokens_and_restores_training_mode(self):
        import torch
        from training.model import HarunexaGPT, ModelConfig

        config = ModelConfig(block_size=16, n_layer=1, n_head=2, n_embd=32, dropout=0.0)
        model = HarunexaGPT(config)
        prompt = torch.tensor([[ord("A") + 1]], dtype=torch.long)
        generated = model.generate(prompt, max_new_tokens=3, temperature=1.0, top_k=8, top_p=0.9, repetition_penalty=1.1)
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
            train_row = {
                "text": sample_text + " Conjunto de treino.",
                "source": "harunexa-original-synthetic:unit-train",
                "source_class": "internal_synthetic",
                "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                "document_id": "unit-train",
                "split": "train",
            }
            valid_row = {
                "text": sample_text + " Conjunto de validação.",
                "source": "harunexa-original-synthetic:unit-validation",
                "source_class": "internal_synthetic",
                "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                "document_id": "unit-validation",
                "split": "validation",
            }
            train_payload = json.dumps(train_row, ensure_ascii=False) + "\n"
            valid_payload = json.dumps(valid_row, ensure_ascii=False) + "\n"
            train_path.write_text(train_payload, encoding="utf-8")
            valid_path.write_text(valid_payload, encoding="utf-8")
            manifest_path = root / "manifest.json"
            manifest = {
                "corpus_type": "internal_synthetic_smoke",
                "third_party_sources": [],
                "not_a_legal_approval": True,
                "files": {
                    "train.jsonl": {
                        "documents": 1, "bytes": len(train_payload.encode("utf-8")),
                        "sha256": hashlib.sha256(train_payload.encode("utf-8")).hexdigest(),
                    },
                    "validation.jsonl": {
                        "documents": 1, "bytes": len(valid_payload.encode("utf-8")),
                        "sha256": hashlib.sha256(valid_payload.encode("utf-8")).hexdigest(),
                    },
                },
            }
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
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
