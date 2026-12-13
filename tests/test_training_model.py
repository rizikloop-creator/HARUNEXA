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


if __name__ == "__main__":
    unittest.main()
