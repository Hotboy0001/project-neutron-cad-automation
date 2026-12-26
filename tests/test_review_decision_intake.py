"""Synthetic fail-closed checks for the read-only review decision intake."""

import hashlib
import json
from pathlib import Path

from scratch.validate_review_decision_intake import validate


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, (dict, list)):
        path.write_text(json.dumps(value), encoding="utf-8")
    else:
        path.write_text(str(value), encoding="utf-8")


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _fixture(root: Path) -> tuple[Path, Path, Path, Path]:
    dxf = root / "input/plan.dxf"
    panel = root / "packet/panels/P01.svg"
    packet = root / "packet/manifest.json"
    evidence = root / "reports/evidence.json"
    proposal = root / "reports/proposal.md"
    ledger_path = root / "reports/ledger.json"
    response_path = root / "reports/responses.json"
    _write(dxf, "synthetic DXF bytes")
    _write(panel, "<svg/>")
    _write(packet, {"review_items": [{"panel_id": "P01", "item_ids": ["E01"], "svg_path": "packet/panels/P01.svg"}]})
    _write(evidence, {})
    _write(proposal, "Proposed review disposition")
    ledger = {
        "kind": "PENDING_HUMAN_REVIEW_DECISION_INTAKE",
        "production_readiness_gate": "REVIEW_REQUIRED",
        "source_bindings": {
            name: {"path": str(path.relative_to(root)).replace("\\", "/"), "sha256": _hash(path)}
            for name, path in (
                ("dxf", dxf),
                ("packet_manifest", packet),
                ("two_flank_evidence", evidence),
                ("codex_proposal", proposal),
            )
        },
        "items": [{
            "panel_id": "P01", "subject_ids": ["E01"],
            "panel_svg": "packet/panels/P01.svg", "panel_svg_sha256": _hash(panel),
            "allowed_responses": ["KEEP_UNRESOLVED", "OTHER_WITH_MARKUP"],
        }],
    }
    _write(ledger_path, ledger)
    responses = {
        "kind": "HUMAN_REVIEW_RESPONSES", "production_readiness_gate": "REVIEW_REQUIRED",
        "decision_ledger_sha256": _hash(ledger_path),
        "responses": [{
            "panel_id": "P01", "response": None, "reason": None,
            "annotated_source_reference": None,
            "reviewer_name_self_reported": None, "reviewed_at_utc": None,
        }],
    }
    _write(response_path, responses)
    return ledger_path, response_path, dxf, packet


def _validate(root: Path, paths: tuple[Path, Path, Path, Path]) -> dict:
    ledger, responses, dxf, packet = paths
    return validate(root, ledger, responses, dxf, _hash(dxf), packet)


def test_pending_is_not_approval_and_complete_still_requires_shadow_review(tmp_path: Path) -> None:
    paths = _fixture(tmp_path)
    pending = _validate(tmp_path, paths)
    assert pending["validation_status"] == "PENDING_HUMAN_REVIEW"
    assert pending["pending_panel_ids"] == ["P01"]
    assert pending["production_readiness_gate"] == "REVIEW_REQUIRED"

    response_path = paths[1]
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["responses"][0].update({
        "response": "KEEP_UNRESOLVED", "reason": "One unpaired face",
        "reviewer_name_self_reported": "Reviewer", "reviewed_at_utc": "2026-12-05T12:00:00Z",
    })
    _write(response_path, response)
    complete = _validate(tmp_path, paths)
    assert complete["validation_status"] == "COMPLETE_FOR_SHADOW_REVIEW"
    assert complete["production_readiness_gate"] == "REVIEW_REQUIRED"


def test_invalid_choice_or_missing_markup_fails_closed(tmp_path: Path) -> None:
    paths = _fixture(tmp_path)
    response_path = paths[1]
    response = json.loads(response_path.read_text(encoding="utf-8"))
    response["responses"][0].update({
        "response": "PROMOTE_PRODUCTION", "reason": "Unsupported",
        "reviewer_name_self_reported": "Reviewer", "reviewed_at_utc": "2026-12-05T12:00:00Z",
    })
    _write(response_path, response)
    assert _validate(tmp_path, paths)["validation_status"] == "INVALID"
    response["responses"][0]["response"] = "OTHER_WITH_MARKUP"
    _write(response_path, response)
    assert _validate(tmp_path, paths)["validation_status"] == "INVALID"


def test_changed_evidence_or_ledger_fails_closed(tmp_path: Path) -> None:
    paths = _fixture(tmp_path)
    panel = tmp_path / "packet/panels/P01.svg"
    _write(panel, "<svg>changed</svg>")
    assert _validate(tmp_path, paths)["validation_status"] == "INVALID"
    _write(panel, "<svg/>")
    ledger = json.loads(paths[0].read_text(encoding="utf-8"))
    ledger["items"][0]["allowed_responses"].append("PROMOTE_PRODUCTION")
    _write(paths[0], ledger)
    assert _validate(tmp_path, paths)["validation_status"] == "INVALID"
