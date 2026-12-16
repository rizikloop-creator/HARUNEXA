"""Leakage-aware split and response-diversity audit for private SFT datasets.

Similarity is a deterministic lexical/template proxy, not an embedding model.
It deliberately groups exact and near-identical assistant responses before
splitting so a response family cannot be present in both train and validation.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from typing import Any


# Canonical leakage threshold used by audit, split, and preflight.
# 0.75 is retained because the V3 audit evidence was computed at this value.
RESPONSE_SIMILARITY_THRESHOLD = 0.75


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = unicodedata.normalize("NFD", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    value = re.sub(r"https?://\S+|\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", " <link> ", value)
    value = re.sub(r"\b\d+(?:[.,]\d+)?\b", " <num> ", value)
    value = re.sub(r"[^\w<>]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def _tokens(value: str) -> set[str]:
    words = re.findall(r"[\w<>]+", normalize_text(value), flags=re.UNICODE)
    if len(words) >= 2:
        return {a + " " + b for a, b in zip(words, words[1:])}
    return set(words)


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    return len(left & right) / len(union) if union else 1.0


class _UnionFind:
    def __init__(self, size: int):
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, value: int) -> int:
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, left: int, right: int) -> None:
        left, right = self.find(left), self.find(right)
        if left == right:
            return
        if self.rank[left] < self.rank[right]:
            left, right = right, left
        self.parent[right] = left
        if self.rank[left] == self.rank[right]:
            self.rank[left] += 1


def audit_response_families(
    rows: list[dict[str, Any]], *, similarity_threshold: float = RESPONSE_SIMILARITY_THRESHOLD
) -> dict[str, Any]:
    if not 0.5 <= similarity_threshold <= 1.0:
        raise ValueError("similarity_threshold must be between 0.5 and 1.0")
    occurrences: dict[str, list[tuple[str, str, int]]] = defaultdict(list)
    exact_counts: Counter[str] = Counter()
    first_words: Counter[str] = Counter()
    total = 0
    for row in rows:
        for response_index, message in enumerate(
            item for item in row.get("messages", []) if item.get("role") == "assistant"
        ):
            text = message["content"]
            key = normalize_text(text)
            occurrences[key].append((row["id"], text, response_index))
            exact_counts[text] += 1
            tokens = re.findall(r"[\w]+", key, flags=re.UNICODE)
            first_words[tokens[0] if tokens else ""] += 1
            total += 1

    keys = sorted(occurrences)
    token_sets = [_tokens(key) for key in keys]
    uf = _UnionFind(len(keys))
    near_pairs = 0
    for left in range(len(keys)):
        for right in range(left + 1, len(keys)):
            a, b = token_sets[left], token_sets[right]
            if not a or not b:
                continue
            if min(len(a), len(b)) / max(len(a), len(b)) < 0.55:
                continue
            similarity = _jaccard(a, b)
            if similarity >= similarity_threshold:
                uf.union(left, right)
                near_pairs += 1

    family_members: dict[int, list[str]] = defaultdict(list)
    for index, key in enumerate(keys):
        family_members[uf.find(index)].append(key)
    family_sizes = sorted(
        (sum(len(occurrences[key]) for key in members) for members in family_members.values()),
        reverse=True,
    )
    repeated_exact = [count for count in exact_counts.values() if count > 1]
    repeated_normalized = [len(occurrences[key]) for key in keys if len(occurrences[key]) > 1]
    return {
        "assistant_responses": total,
        "unique_exact_responses": len(exact_counts),
        "unique_normalized_responses": len(keys),
        "repeated_exact_response_values": len(repeated_exact),
        "occurrences_in_repeated_exact_values": sum(repeated_exact),
        "repeated_normalized_response_values": len(repeated_normalized),
        "occurrences_in_repeated_normalized_values": sum(repeated_normalized),
        "near_similarity_threshold": similarity_threshold,
        "near_similarity_pairs": near_pairs,
        "response_family_count": len(family_members),
        "largest_response_families": family_sizes[:20],
        "top_first_words": first_words.most_common(20),
        "similarity_method": "normalized word-bigram Jaccard; lexical/template proxy, not embedding semantics",
    }


def _leakage_components(rows: list[dict[str, Any]], similarity_threshold: float = RESPONSE_SIMILARITY_THRESHOLD) -> list[list[int]]:
    uf = _UnionFind(len(rows))
    group_owner: dict[str, int] = {}
    response_occurrences: dict[str, list[int]] = defaultdict(list)
    response_values: dict[str, str] = {}
    for index, row in enumerate(rows):
        group = row.get("group_id")
        if not isinstance(group, str) or not group:
            raise ValueError("every row needs a non-empty group_id")
        if group in group_owner:
            uf.union(index, group_owner[group])
        else:
            group_owner[group] = index
        for message in row.get("messages", []):
            if message.get("role") != "assistant":
                continue
            key = normalize_text(message["content"])
            response_occurrences[key].append(index)
            response_values[key] = key

    for indices in response_occurrences.values():
        for index in indices[1:]:
            uf.union(indices[0], index)

    keys = sorted(response_values)
    token_sets = [_tokens(key) for key in keys]
    for left in range(len(keys)):
        for right in range(left + 1, len(keys)):
            a, b = token_sets[left], token_sets[right]
            if not a or not b or min(len(a), len(b)) / max(len(a), len(b)) < 0.55:
                continue
            if _jaccard(a, b) >= similarity_threshold:
                left_rows, right_rows = response_occurrences[keys[left]], response_occurrences[keys[right]]
                for left_index in left_rows:
                    for right_index in right_rows:
                        uf.union(left_index, right_index)

    components: dict[int, list[int]] = defaultdict(list)
    for index in range(len(rows)):
        components[uf.find(index)].append(index)
    return list(components.values())


def assert_no_response_family_leakage(
    train: list[dict[str, Any]], valid: list[dict[str, Any]], *, similarity_threshold: float = RESPONSE_SIMILARITY_THRESHOLD
) -> None:
    combined = train + valid
    split_by_id = {row["id"]: "train" for row in train}
    split_by_id.update({row["id"]: "validation" for row in valid})
    components = _leakage_components(combined, similarity_threshold)
    for component in components:
        splits = {split_by_id[combined[index]["id"]] for index in component}
        if len(splits) > 1:
            raise ValueError("assistant response/template family leakage between train and validation")


def split_by_leakage_components(
    rows: list[dict[str, Any]], *, validation_fraction: float = 0.2, seed: int = 42,
    similarity_threshold: float = RESPONSE_SIMILARITY_THRESHOLD,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not 0.05 <= validation_fraction <= 0.4:
        raise ValueError("validation_fraction must be between 0.05 and 0.4")
    components = _leakage_components(rows, similarity_threshold)
    categories = sorted({row["category"] for row in rows})
    totals = Counter(row["category"] for row in rows)
    targets = {category: max(1, round(totals[category] * validation_fraction)) for category in categories}
    ranked = sorted(
        components,
        key=lambda component: (
            hashlib.sha256(
                (f"{seed}:" + ":".join(sorted(rows[index]["id"] for index in component))).encode("utf-8")
            ).hexdigest(),
            min(rows[index]["id"] for index in component),
        ),
    )
    valid_indices: set[int] = set()
    valid_counts: Counter[str] = Counter()

    def score(counts: Counter[str]) -> float:
        return sum(((counts[category] - targets[category]) / max(1, totals[category])) ** 2 for category in categories)

    current_score = score(valid_counts)
    remaining = list(ranked)
    while remaining:
        best = None
        best_score = current_score
        for component in remaining:
            additions = Counter(rows[index]["category"] for index in component)
            if any(valid_counts[category] + additions[category] >= totals[category] for category in categories):
                continue
            candidate_counts = valid_counts + additions
            candidate_score = score(candidate_counts)
            if candidate_score + 1e-12 < best_score:
                best, best_score = component, candidate_score
        if best is None:
            break
        valid_indices.update(best)
        valid_counts.update(rows[index]["category"] for index in best)
        remaining.remove(best)
        current_score = best_score

    train = [row for index, row in enumerate(rows) if index not in valid_indices]
    valid = [row for index, row in enumerate(rows) if index in valid_indices]
    if not train or not valid:
        raise ValueError("leakage components do not permit a non-empty train/validation split")
    if {row["category"] for row in train} != set(categories) or {row["category"] for row in valid} != set(categories):
        raise ValueError("response/template families are too large to preserve every category in both splits")
    assert_no_response_family_leakage(train, valid, similarity_threshold=similarity_threshold)
    return train, valid
