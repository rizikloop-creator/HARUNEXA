from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOKENIZERS_AVAILABLE = importlib.util.find_spec("tokenizers") is not None


@unittest.skipUnless(TOKENIZERS_AVAILABLE, "optional fast tokenizer dependency is not installed")
class FastBPETrainingIntegrationTests(unittest.TestCase):
    def test_fast_bpe_train_checkpoint_benchmark_and_generation(self):
        import torch

        from training.generate import load_model
        from training.train import main as train_main
        from training.benchmark import main as benchmark_main

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            train_path = root / "train.jsonl"
            valid_path = root / "validation.jsonl"
            texts = [
                "A língua portuguesa possui sons, acentos e palavras de muitas origens. "
                "A cidade acordou cedo, e as pessoas seguiram para o trabalho.",
                "Este texto de teste contém português brasileiro, pontuação e frases completas. "
                "A chuva caiu durante a tarde e refrescou as ruas.",
                "A personagem abriu a janela e observou o movimento da praça. "
                "Depois escreveu uma carta para a família.",
            ] * 6
            files = {}
            for split, destination in (("train", train_path), ("validation", valid_path)):
                records = [{
                    "text": value,
                    "split": split,
                    "document_id": f"{split}-{index}",
                    "source": f"harunexa-original-synthetic:{split}-{index}",
                    "source_class": "internal_synthetic",
                    "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
                } for index, value in enumerate(texts)]
                payload = "".join(
                    json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
                    for record in records
                )
                destination.write_text(payload, encoding="utf-8")
                files[destination.name] = {
                    "documents": len(records),
                    "bytes": len(payload.encode("utf-8")),
                    "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps({
                "corpus_type": "internal_synthetic_smoke",
                "third_party_sources": [],
                "not_a_legal_approval": True,
                "files": files,
            }, ensure_ascii=False), encoding="utf-8")

            checkpoint_path = root / "fast-bpe.pt"
            report_path = root / "fast-bpe-benchmark.json"
            previous_threads = torch.get_num_threads()
            torch.set_num_threads(1)
            try:
                args = [
                    "train.py",
                    "--train", str(train_path),
                    "--valid", str(valid_path),
                    "--manifest", str(manifest_path),
                    "--output", str(checkpoint_path),
                    "--steps", "2",
                    "--batch-size", "2",
                    "--block-size", "8",
                    "--layers", "1",
                    "--heads", "1",
                    "--width", "8",
                    "--dropout", "0",
                    "--eval-interval", "1",
                    "--eval-batches", "2",
                    "--learning-rate", "0.001",
                    "--warmup-steps", "1",
                    "--min-learning-rate", "0.0001",
                    "--tokenizer", "fast-bpe",
                    "--tokenizer-vocab-size", "280",
                    "--tokenizer-min-frequency", "2",
                    "--device", "cpu",
                ]
                with patch.object(sys, "argv", args), contextlib.redirect_stdout(io.StringIO()):
                    train_main()

                self.assertTrue(checkpoint_path.is_file())
                self.assertTrue(checkpoint_path.with_suffix(".tokenizer.json").is_file())
                checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
                self.assertEqual(checkpoint["tokenizer"]["type"], "fast-byte-bpe")
                self.assertEqual(checkpoint["tokenizer"]["eos_id"], 0)

                model, tokenizer = load_model(checkpoint_path, torch.device("cpu"))
                prompt = "A língua portuguesa é rica."
                encoded = tokenizer.encode(prompt, add_eos=False)
                decoded = tokenizer.decode(encoded)
                self.assertEqual(decoded, prompt)
                tokens = torch.tensor([encoded], dtype=torch.long)
                with torch.inference_mode():
                    generated = model.generate(tokens, max_new_tokens=3, temperature=1.0, top_k=8)
                self.assertTrue(tokenizer.decode(generated[0].tolist()).startswith(prompt))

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
                self.assertEqual(report["tokenizer_type"], "fast-byte-bpe")
                self.assertGreater(report["metrics"]["targets_scored"], 0)
                self.assertGreater(report["metrics"]["normalization_bytes"], 0)
                self.assertGreater(report["metrics"]["bits_per_byte"], 0)
            finally:
                torch.set_num_threads(previous_threads)


if __name__ == "__main__":
    unittest.main()
