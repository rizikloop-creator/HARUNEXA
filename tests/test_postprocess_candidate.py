import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from training.postprocess_candidate import postprocess


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class CandidatePostprocessTests(unittest.TestCase):
    def _fixture(self, root: Path, mismatch: bool = False):
        checkpoint = b"fake-checkpoint-for-hash-contract"
        tokenizer = b"fake-tokenizer-for-hash-contract"
        (root / "harunexa-gutenberg-bpe2048.pt").write_bytes(checkpoint)
        (root / "harunexa-gutenberg-bpe2048.tokenizer.json").write_bytes(tokenizer)

        tasks = []
        for index in range(30):
            tasks.append({
                "id": f"task-{index:03d}",
                "category": "portugues",
                "difficulty": "facil",
                "prompt": "Explique uma palavra em português.",
                "response": "A palavra descreve uma ideia.",
                "reference_answer": "Resposta de referência que não deve aparecer no pacote cego.",
                "review_criteria": "Clareza e correção.",
            })
        report = {
            "checkpoint_sha256": sha(b"wrong-hash") if mismatch else sha(checkpoint),
            "checkpoint_step": 15000,
            "checkpoint_sha256_placeholder": None,
            "model_config": {"vocab_size": 2048, "block_size": 220},
            "model_architecture": "rope-rmsnorm",
            "tokenizer_type": "fast-byte-bpe",
            "task_count": 30,
            "results": tasks,
        }
        report_path = root / "harunexa-gutenberg-bpe2048-ptbr-evaluation.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
        summary = {
            "checkpoint_sha256": sha(checkpoint),
            "tokenizer_sha256": sha(tokenizer),
            "original_checkpoints_modified": False,
            "deployment_enabled": False,
        }
        (root / "harunexa-gutenberg-bpe2048-summary.json").write_text(
            json.dumps(summary), encoding="utf-8"
        )

    def test_verifies_hashes_and_creates_blind_review_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifacts = root / "artifacts"
            output = root / "output"
            artifacts.mkdir()
            self._fixture(artifacts)

            result = postprocess(artifacts, output)
            blind = (output / "blind-human-review.jsonl").read_text(encoding="utf-8")
            diagnostics = json.loads((output / "language-diagnostics.json").read_text(encoding="utf-8"))

            self.assertEqual(result["status"], "POSTPROCESSING_COMPLETE_HUMAN_REVIEW_REQUIRED")
            self.assertEqual(result["task_count"], 30)
            self.assertEqual(diagnostics["task_count"], 30)
            self.assertNotIn("Resposta de referência", blind)
            self.assertNotIn("checkpoint_sha256", blind)
            self.assertIn("amostra-001", blind)
            self.assertFalse(result["deployment_enabled"])

    def test_checkpoint_hash_mismatch_blocks_review_packet(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifacts = root / "artifacts"
            output = root / "output"
            artifacts.mkdir()
            self._fixture(artifacts, mismatch=True)

            with self.assertRaisesRegex(ValueError, "checkpoint SHA-256"):
                postprocess(artifacts, output)
            self.assertFalse((output / "blind-human-review.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
