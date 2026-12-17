import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

TORCH_AVAILABLE = importlib.util.find_spec("torch") is not None


def write_split(root, filename, split, count):
    rows = [{
        "text": f"Texto sintético original número {index} do conjunto {split}, escrito para testar a retomada do treinamento.",
        "split": split,
        "document_id": f"doc-{split}-{index}",
        "source": f"harunexa-original-synthetic:doc-{split}-{index}",
        "source_class": "internal_synthetic",
        "rights_basis": "Original synthetic text authored for internal pipeline validation; no third-party corpus used.",
    } for index in range(count)]
    payload = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
    (root / filename).write_text(payload, encoding="utf-8")
    return {
        "documents": count,
        "bytes": len(payload.encode("utf-8")),
        "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
    }


def write_corpus(root, note="primeiro"):
    root.mkdir(parents=True, exist_ok=True)
    files = {
        "train.jsonl": write_split(root, "train.jsonl", "train", 6),
        "validation.jsonl": write_split(root, "validation.jsonl", "validation", 2),
    }
    (root / "manifest.json").write_text(json.dumps({
        "corpus_type": "internal_synthetic_smoke",
        "third_party_sources": [],
        "not_a_legal_approval": True,
        "note": note,
        "files": files,
    }, ensure_ascii=False), encoding="utf-8")


def run_training(root, output, *extra):
    from training.train import main

    arguments = [
        "--train", str(root / "train.jsonl"), "--valid", str(root / "validation.jsonl"),
        "--manifest", str(root / "manifest.json"), "--output", str(output),
        "--steps", "6", "--batch-size", "2", "--block-size", "16", "--layers", "1",
        "--heads", "2", "--width", "32", "--dropout", "0.1", "--warmup-steps", "2",
        "--eval-interval", "3", "--eval-batches", "2", "--device", "cpu", *extra,
    ]
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        main(arguments)


def final_weights(path):
    import torch

    return torch.load(path, map_location="cpu", weights_only=True)["model_state_dict"]


def assert_same_weights(test, first, second):
    import torch

    test.assertEqual(first.keys(), second.keys())
    for name in first:
        test.assertTrue(torch.equal(first[name], second[name]), name)


@unittest.skipUnless(TORCH_AVAILABLE, "PyTorch is an optional dependency in lightweight CI")
class TrainingResumeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "corpus"
        write_corpus(self.root)
        self.outputs = Path(self.temp.name) / "outputs"

    def tearDown(self):
        self.temp.cleanup()

    def test_learning_rate_schedule_warms_up_then_decays_to_the_floor(self):
        from training.train import learning_rate_for_step

        self.assertAlmostEqual(learning_rate_for_step(1, 100, 1.0, 10, 0.1), 0.1)
        self.assertAlmostEqual(learning_rate_for_step(10, 100, 1.0, 10, 0.1), 1.0)
        self.assertAlmostEqual(learning_rate_for_step(55, 100, 1.0, 10, 0.1), 0.55)
        self.assertAlmostEqual(learning_rate_for_step(100, 100, 1.0, 10, 0.1), 0.1)

    def test_interrupted_run_resumes_to_the_same_weights_as_an_uninterrupted_run(self):
        straight = self.outputs / "straight.pt"
        run_training(self.root, straight)

        split = self.outputs / "split.pt"
        run_training(self.root, split, "--stop-at-step", "3")
        state = split.with_suffix(".last.pt")
        self.assertTrue(state.exists())
        run_training(self.root, split, "--resume", str(state))

        assert_same_weights(self, final_weights(straight.with_suffix(".last.pt")), final_weights(state))
        metrics = [json.loads(line) for line in split.with_suffix(".metrics.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([record["step"] for record in metrics], [3, 6])

    def test_resume_is_refused_for_a_different_manifest_or_model(self):
        output = self.outputs / "run.pt"
        run_training(self.root, output, "--stop-at-step", "3")
        state = str(output.with_suffix(".last.pt"))

        other = Path(self.temp.name) / "other"
        write_corpus(other, note="segundo")
        with self.assertRaises(SystemExit):
            run_training(other, output, "--resume", state)
        with self.assertRaises(SystemExit):
            run_training(self.root, output, "--resume", state, "--width", "64")
        with self.assertRaises(SystemExit):
            run_training(self.root, output, "--resume", state, "--tokenizer", "bpe")

    def test_gradient_accumulation_changes_the_update_and_is_recorded(self):
        import torch

        single = self.outputs / "single.pt"
        run_training(self.root, single)
        accumulated = self.outputs / "accumulated.pt"
        run_training(self.root, accumulated, "--grad-accum-steps", "4")

        state = torch.load(accumulated.with_suffix(".last.pt"), map_location="cpu", weights_only=True)
        self.assertEqual(state["training_args"]["grad_accum_steps"], 4)
        self.assertEqual(state["step"], 6)
        first = final_weights(single.with_suffix(".last.pt"))
        self.assertFalse(all(torch.equal(first[name], state["model_state_dict"][name]) for name in first))
        self.assertTrue(all(torch.isfinite(value).all().item() for value in state["model_state_dict"].values()))

    def test_samples_are_recorded_without_changing_the_trained_weights(self):
        plain = self.outputs / "plain.pt"
        run_training(self.root, plain)
        sampled = self.outputs / "sampled.pt"
        run_training(self.root, sampled, "--sample-prompt", "Olá, ", "--sample-prompt", "O Brasil é", "--sample-tokens", "12")

        assert_same_weights(self, final_weights(plain.with_suffix(".last.pt")), final_weights(sampled.with_suffix(".last.pt")))
        metrics = [json.loads(line) for line in sampled.with_suffix(".metrics.jsonl").read_text(encoding="utf-8").splitlines()]
        for record in metrics:
            self.assertEqual([sample["prompt"] for sample in record["samples"]], ["Olá, ", "O Brasil é"])
            for sample in record["samples"]:
                self.assertLessEqual(sample["generated_tokens"], 12)
                self.assertEqual(sample["replacement_characters"], sample["text"].count("\ufffd"))

    def test_mixed_precision_cannot_be_forced_without_cuda(self):
        with self.assertRaises(SystemExit):
            run_training(self.root, self.outputs / "amp.pt", "--amp", "on")


if __name__ == "__main__":
    unittest.main()
