"""Read-only, fail-closed validator for a human CAD review response file.

This checks provenance and response completeness. It never promotes geometry or
changes the production readiness gate.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _workspace_file(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ValueError(f"Missing or outside-workspace input: {relative}")
    return candidate


def _utc_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() == timezone.utc.utcoffset(parsed)


def validate(
    root: Path,
    ledger_path: Path,
    responses_path: Path,
    dxf_path: Path,
    expected_dxf_sha256: str,
    packet_manifest_path: Path,
) -> dict:
    root = root.resolve()
    ledger_path = ledger_path.resolve()
    responses_path = responses_path.resolve()
    dxf_path = dxf_path.resolve()
    packet_manifest_path = packet_manifest_path.resolve()
    errors: list[str] = []

    for label, path in (
        ("ledger", ledger_path),
        ("responses", responses_path),
        ("DXF", dxf_path),
        ("packet manifest", packet_manifest_path),
    ):
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"{label} is missing or outside the workspace")

    if _sha256(dxf_path) != expected_dxf_sha256.strip().upper():
        raise ValueError("Trusted DXF SHA-256 does not match")

    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    responses = json.loads(responses_path.read_text(encoding="utf-8"))
    packet = json.loads(packet_manifest_path.read_text(encoding="utf-8"))

    if ledger.get("kind") != "PENDING_HUMAN_REVIEW_DECISION_INTAKE":
        errors.append("Unexpected ledger kind")
    if responses.get("kind") != "HUMAN_REVIEW_RESPONSES":
        errors.append("Unexpected response kind")
    if ledger.get("production_readiness_gate") != "REVIEW_REQUIRED" or responses.get("production_readiness_gate") != "REVIEW_REQUIRED":
        errors.append("Readiness must remain REVIEW_REQUIRED")
    if responses.get("decision_ledger_sha256") != _sha256(ledger_path):
        errors.append("Response is not bound to the exact decision ledger")

    bindings = ledger.get("source_bindings")
    if not isinstance(bindings, dict):
        raise ValueError("Ledger source bindings missing")
    for name, binding in bindings.items():
        if not isinstance(binding, dict) or not binding.get("path") or not binding.get("sha256"):
            errors.append(f"Invalid source binding: {name}")
            continue
        bound_path = _workspace_file(root, binding["path"])
        if _sha256(bound_path) != binding["sha256"]:
            errors.append(f"Source binding hash mismatch: {name}")
        if name == "dxf" and bound_path != dxf_path:
            errors.append("Ledger DXF path differs from explicitly supplied DXF")
        if name == "packet_manifest" and bound_path != packet_manifest_path:
            errors.append("Ledger packet path differs from explicitly supplied packet")
    if set(bindings) != {"dxf", "packet_manifest", "two_flank_evidence", "codex_proposal"}:
        errors.append("Unexpected or missing source bindings")

    packet_items = packet.get("review_items")
    ledger_items = ledger.get("items")
    response_items = responses.get("responses")
    if not all(isinstance(x, list) for x in (packet_items, ledger_items, response_items)):
        raise ValueError("Panel lists missing")

    def index(items: list, label: str) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("panel_id"), str):
                errors.append(f"Malformed {label} panel")
                continue
            panel_id = item["panel_id"]
            if panel_id in out:
                errors.append(f"Duplicate {label} panel: {panel_id}")
            out[panel_id] = item
        return out

    packet_by_id = index(packet_items, "packet")
    ledger_by_id = index(ledger_items, "ledger")
    response_by_id = index(response_items, "response")
    if not (set(packet_by_id) == set(ledger_by_id) == set(response_by_id)):
        errors.append("Panel IDs do not match across packet, ledger, and responses")

    pending: list[str] = []
    answered: list[str] = []
    for panel_id, item in ledger_by_id.items():
        source = packet_by_id.get(panel_id)
        response = response_by_id.get(panel_id)
        if source is None or response is None:
            continue
        if item.get("subject_ids") != source.get("item_ids") or item.get("panel_svg") != source.get("svg_path"):
            errors.append(f"Packet evidence mismatch: {panel_id}")
        panel_file = _workspace_file(root, item.get("panel_svg", ""))
        if _sha256(panel_file) != item.get("panel_svg_sha256"):
            errors.append(f"Panel SVG hash mismatch: {panel_id}")
        allowed = item.get("allowed_responses")
        if not isinstance(allowed, list) or not allowed or len(allowed) != len(set(allowed)):
            errors.append(f"Invalid allowed responses: {panel_id}")
            continue
        choice = response.get("response")
        if choice is None:
            if any(response.get(key) is not None for key in ("reason", "annotated_source_reference", "reviewer_name_self_reported", "reviewed_at_utc")):
                errors.append(f"Pending response has review metadata: {panel_id}")
            pending.append(panel_id)
            continue
        if choice not in allowed:
            errors.append(f"Response is not an allowed choice: {panel_id}")
        if not isinstance(response.get("reason"), str) or not response["reason"].strip():
            errors.append(f"Missing reason: {panel_id}")
        if not isinstance(response.get("reviewer_name_self_reported"), str) or not response["reviewer_name_self_reported"].strip():
            errors.append(f"Missing self-reported reviewer name: {panel_id}")
        if not _utc_timestamp(response.get("reviewed_at_utc")):
            errors.append(f"Invalid UTC review timestamp: {panel_id}")
        if choice == "OTHER_WITH_MARKUP" and not response.get("annotated_source_reference"):
            errors.append(f"Other decision needs annotated source reference: {panel_id}")
        answered.append(panel_id)

    return {
        "validation_status": "INVALID" if errors else ("PENDING_HUMAN_REVIEW" if pending else "COMPLETE_FOR_SHADOW_REVIEW"),
        "production_readiness_gate": "REVIEW_REQUIRED",
        "panel_count": len(ledger_by_id),
        "answered_panel_ids": sorted(answered),
        "pending_panel_ids": sorted(pending),
        "errors": errors,
        "source_dxf_sha256": _sha256(dxf_path),
        "packet_manifest_sha256": _sha256(packet_manifest_path),
        "decision_ledger_sha256": _sha256(ledger_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--dxf", type=Path, required=True)
    parser.add_argument("--expected-dxf-sha256", required=True)
    parser.add_argument("--packet-manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = validate(args.root, args.ledger, args.responses, args.dxf, args.expected_dxf_sha256, args.packet_manifest)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        report = {"validation_status": "INVALID", "production_readiness_gate": "REVIEW_REQUIRED", "errors": [str(exc)]}
    print(json.dumps(report, indent=2))
    return 2 if report["validation_status"] == "INVALID" else 0


if __name__ == "__main__":
    sys.exit(main())
