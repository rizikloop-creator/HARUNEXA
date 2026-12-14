#!/usr/bin/env python3
"""Validate HARUNEXA's per-device legal event registry without external dependencies."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
REQUIRED_TOP = {
    "schema_version", "record_id", "target_law", "device", "event", "status",
    "hashes", "verification", "veto", "revocation", "permissions"
}
PERMISSION_KEYS = ("training_allowed", "embedding_allowed", "rag_allowed")


def validate_records(lines: list[str]) -> tuple[list[dict], list[str]]:
    records: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()

    for line_no, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        try:
            record = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"linha {line_no}: JSON inválido: {exc.msg}")
            continue
        if not isinstance(record, dict):
            errors.append(f"linha {line_no}: cada linha deve conter um objeto JSON")
            continue

        missing = REQUIRED_TOP - set(record)
        if missing:
            errors.append(f"linha {line_no}: campos obrigatórios ausentes: {', '.join(sorted(missing))}")
            continue
        if record.get("schema_version") != "1.0.0":
            errors.append(f"linha {line_no}: schema_version desconhecida")
        record_id = record.get("record_id")
        if not isinstance(record_id, str) or not re.fullmatch(r"HNX-[A-Z0-9-]+", record_id):
            errors.append(f"linha {line_no}: record_id inválido")
        elif record_id in seen:
            errors.append(f"linha {line_no}: record_id duplicado: {record_id}")
        else:
            seen.add(record_id)

        device = record.get("device", {})
        if not isinstance(device, dict) or not device.get("article") or not device.get("stable_key"):
            errors.append(f"linha {line_no}: identificação do dispositivo incompleta")

        event = record.get("event", {})
        if not isinstance(event, dict):
            errors.append(f"linha {line_no}: event deve ser objeto")
            event = {}
        event_type = event.get("event_type")
        operation = event.get("operation")
        if event_type not in {"addition", "amendment", "repeal", "veto", "regulation", "judicial_interpretation"}:
            errors.append(f"linha {line_no}: event_type inválido")
        if operation not in {"insert", "replace", "revoke", "veto", "regulate", "interpret"}:
            errors.append(f"linha {line_no}: operation inválida")
        if event_type == "repeal":
            revocation = record.get("revocation", {})
            if operation != "revoke" or revocation.get("status") != "revoked_by_this_event":
                errors.append(f"linha {line_no}: revogação precisa de operation=revoke e status explícito")
            if not revocation.get("effective_date") or not revocation.get("source_url"):
                errors.append(f"linha {line_no}: revogação sem data efetiva ou fonte")
        if event_type == "addition" and operation != "insert":
            errors.append(f"linha {line_no}: adição deve usar operation=insert")
        if event_type == "amendment" and operation != "replace":
            errors.append(f"linha {line_no}: alteração deve usar operation=replace")

        publication = event.get("publication", {})
        effectivity = event.get("effectivity", {})
        for key, value in (("publication_date", publication.get("publication_date")),
                           ("effective_date", effectivity.get("date"))):
            if value is not None:
                try:
                    date.fromisoformat(value)
                except (TypeError, ValueError):
                    errors.append(f"linha {line_no}: {key} não é data ISO válida")
        if effectivity.get("status") == "confirmed_from_amending_text" and not effectivity.get("basis"):
            errors.append(f"linha {line_no}: vigência confirmada sem cláusula/fundamento")

        for label, url in (
            ("lei modificadora", event.get("amending_norm", {}).get("official_text_url")),
            ("índice do Senado", publication.get("senado_index_url")),
            ("mensagem de veto", record.get("veto", {}).get("message_url")),
            ("fonte de revogação", record.get("revocation", {}).get("source_url")),
        ):
            if url is None:
                continue
            parsed = urlparse(url)
            if parsed.scheme != "https" or not parsed.netloc:
                errors.append(f"linha {line_no}: URL inválida para {label}")

        hashes = record.get("hashes", {})
        for key in ("source_artifact_sha256", "prior_device_text_sha256", "resulting_device_text_sha256"):
            value = hashes.get(key)
            if value is not None and not SHA256_RE.fullmatch(value):
                errors.append(f"linha {line_no}: {key} não é SHA-256 hexadecimal")
        if hashes.get("hash_status") == "computed_and_verified":
            if any(hashes.get(key) is None for key in
                   ("source_artifact_sha256", "resulting_device_text_sha256")):
                errors.append(f"linha {line_no}: hashes declarados verificados mas incompletos")

        permissions = record.get("permissions", {})
        if not isinstance(permissions, dict):
            errors.append(f"linha {line_no}: permissions deve ser objeto")
        else:
            for key in PERMISSION_KEYS:
                if permissions.get(key) is not False:
                    errors.append(f"linha {line_no}: {key} precisa permanecer false até aprovação humana")
        if record.get("status") != "pending_human_review":
            errors.append(f"linha {line_no}: registro inicial não pode sair de pending_human_review")
        verification = record.get("verification", {})
        if verification.get("legal_review_status") == "approved" or verification.get("rights_review_status") == "approved":
            if not verification.get("reviewer") or not verification.get("reviewed_at"):
                errors.append(f"linha {line_no}: aprovação sem revisor e data auditáveis")

        records.append(record)

    if not records:
        errors.append("nenhum registro JSONL válido foi encontrado")
    return records, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/lei_11340_device_events.jsonl")
    args = parser.parse_args()
    path = Path(args.input)
    if not path.is_file():
        print(f"ERRO: arquivo não encontrado: {path}", file=sys.stderr)
        return 2
    _, errors = validate_records(path.read_text(encoding="utf-8").splitlines())
    if errors:
        print("\n".join(f"ERRO: {item}" for item in errors), file=sys.stderr)
        return 1
    print(f"OK: registro por dispositivo válido ({path})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
