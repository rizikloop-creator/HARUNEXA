import json
import tempfile
import unittest
from pathlib import Path

from training.validate_sft_families import validate_family_isolation


def row(record_id, group, origin, author, task, structure):
    return {
        "id": record_id,
        "group_id": group,
        "messages": [{"role": "user", "content": f"Pergunta {record_id}"},
                     {"role": "assistant", "content": f"Resposta original {record_id}"}],
        "families": {
            "origin": origin,
            "authorship": author,
            "task": task,
            "structure": structure,
        },
    }


class SftFamilyIsolationTests(unittest.TestCase):
    def write_splits(self, root, rows):
        paths = {}
        for split, records in rows.items():
            path = root / f"{split}.jsonl"
            path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in records), encoding="utf-8")
            paths[split] = path
        return paths

    def test_accepts_disjoint_families_and_reports_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self.write_splits(root, {
                "train": [row("tr-1", "g-tr-1", "origin-tr", "author-tr", "task-tr", "shape-tr")],
                "validation": [row("va-1", "g-va-1", "origin-va", "author-va", "task-va", "shape-va")],
                "test": [row("te-1", "g-te-1", "origin-te", "author-te", "task-te", "shape-te")],
            })
            report = validate_family_isolation(paths)
            self.assertEqual(report["status"], "FAMILY_ISOLATION_PASSED")
            self.assertEqual(report["v3_reuse"], "BLOCKED")
            self.assertEqual(len(report["splits"]["train"]["sha256"]), 64)

    def test_rejects_task_family_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self.write_splits(root, {
                "train": [row("tr-1", "g-tr-1", "o1", "a1", "shared-task", "s1")],
                "validation": [row("va-1", "g-va-1", "o2", "a2", "shared-task", "s2")],
                "test": [row("te-1", "g-te-1", "o3", "a3", "t3", "s3")],
            })
            with self.assertRaisesRegex(ValueError, "task family leakage"):
                validate_family_isolation(paths)

    def test_rejects_group_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self.write_splits(root, {
                "train": [row("tr-1", "shared-group", "o1", "a1", "t1", "s1")],
                "validation": [row("va-1", "shared-group", "o2", "a2", "t2", "s2")],
                "test": [row("te-1", "g-te", "o3", "a3", "t3", "s3")],
            })
            with self.assertRaisesRegex(ValueError, "group_id leakage"):
                validate_family_isolation(paths)

    def test_rejects_locked_v3_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = self.write_splits(root, {
                "train": [row("ptbr-v3-0001", "g1", "o1", "a1", "t1", "s1")],
                "validation": [row("va-1", "g2", "o2", "a2", "t2", "s2")],
                "test": [row("te-1", "g3", "o3", "a3", "t3", "s3")],
            })
            with self.assertRaisesRegex(ValueError, "V3 is locked"):
                validate_family_isolation(paths)

    def test_rejects_missing_family_dimension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            broken = row("tr-1", "g1", "o1", "a1", "t1", "s1")
            del broken["families"]["structure"]
            paths = self.write_splits(root, {
                "train": [broken],
                "validation": [row("va-1", "g2", "o2", "a2", "t2", "s2")],
                "test": [row("te-1", "g3", "o3", "a3", "t3", "s3")],
            })
            with self.assertRaisesRegex(ValueError, "families.structure"):
                validate_family_isolation(paths)


if __name__ == "__main__":
    unittest.main()
