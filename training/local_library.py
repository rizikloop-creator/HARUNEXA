"""Local retrieval library for HARUNEXA (synthetic/internal documents only).

Keyword overlap scoring. No external models. Used to inject relevant
snippets into the prompt as a simple memory/library layer.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-ZÀ-ÿ0-9]{3,}", text.lower())


class LocalLibrary:
    def __init__(self, documents: list[dict[str, str]]):
        self.documents = documents
        self._index: list[Counter[str]] = []
        for doc in documents:
            self._index.append(Counter(_tokens(doc.get("text", ""))))

    @classmethod
    def from_jsonl(cls, path: Path, text_fields: tuple[str, ...] = ("text", "content")) -> "LocalLibrary":
        docs: list[dict[str, str]] = []
        if not path.is_file():
            return cls(docs)
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = ""
            for field in text_fields:
                value = row.get(field)
                if isinstance(value, str) and value.strip():
                    text = value.strip()
                    break
            if not text and isinstance(row.get("messages"), list):
                # Conversational record: take last assistant + last user
                parts = []
                for msg in row["messages"][-4:]:
                    if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                        parts.append(msg["content"].strip())
                text = "\n".join(parts)
            if text:
                docs.append({
                    "id": str(row.get("id") or row.get("document_id") or len(docs)),
                    "text": text[:4000],
                    "source": str(row.get("source_id") or path.name),
                })
        return cls(docs)

    def search(self, query: str, k: int = 3) -> list[dict[str, Any]]:
        query_tokens = Counter(_tokens(query))
        if not query_tokens:
            return []
        scored: list[tuple[float, int]] = []
        for idx, doc_tokens in enumerate(self._index):
            if not doc_tokens:
                continue
            overlap = sum(min(query_tokens[t], doc_tokens[t]) for t in query_tokens)
            if overlap <= 0:
                continue
            # Simple TF-style score normalized by doc length
            score = overlap / (1.0 + sum(doc_tokens.values()) ** 0.5)
            scored.append((score, idx))
        scored.sort(key=lambda item: (-item[0], item[1]))
        results = []
        for score, idx in scored[: max(1, k)]:
            doc = self.documents[idx]
            results.append({
                "id": doc["id"],
                "score": round(score, 4),
                "source": doc.get("source", ""),
                "snippet": doc["text"][:600],
            })
        return results

    def format_context(self, query: str, k: int = 3, max_chars: int = 1200) -> str:
        hits = self.search(query, k=k)
        if not hits:
            return ""
        parts = ["[Biblioteca local — trechos relevantes]"]
        used = 0
        for hit in hits:
            block = f"- ({hit['id']}, score {hit['score']}): {hit['snippet']}"
            if used + len(block) > max_chars:
                break
            parts.append(block)
            used += len(block)
        return "\n".join(parts)
