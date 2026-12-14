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
            sample_batch(data[:block_size + 1], 2, block_size, torch.device("cpu"))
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
        self.assertEqual(first["mean_byte_cross_entropy"], second["mean_byte_cross_entropy"])
        self.assertTrue(model.training)

    def test_benchmark_rejects_too_short_stream(self):
        import torch
        from training.benchmark import benchmark
        from training.model import HarunexaGPT, ModelConfig

        model = HarunexaGPT(ModelConfig(block_size=8, n_layer=1, n_head=1, n_embd=8, dropout=0.0))
        with self.assertRaisesRegex(ValueError, "at least two"):
            benchmark(model, torch.tensor([1]), torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
