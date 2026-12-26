from __future__ import annotations

"""Evaluation Manifest Manager for multi-drawing generalization tracking."""

import json
import os
from pathlib import Path
from typing import Any, Optional

from cad_automation.generalization.models import (
    EvaluationManifestRecord,
    GeneralizationPreflightResult,
)


class EvaluationManifestManager:
    """Manages evaluation manifest records for generalization benchmarking."""

    DEFAULT_MANIFEST_PATHS = (
        Path("evaluation_manifest.json"),
        Path("config/evaluation_manifest.json"),
    )

    def __init__(self, manifest_path: Optional[str | Path] = None):
        self.manifest_path: Optional[Path] = Path(manifest_path) if manifest_path else None
        self.records: dict[str, EvaluationManifestRecord] = {}

        if self.manifest_path and self.manifest_path.is_file():
            self.load(self.manifest_path)
        else:
            default_p = self.find_default_manifest()
            if default_p:
                self.load(default_p)

    @classmethod
    def find_default_manifest(cls) -> Optional[Path]:
        for p in cls.DEFAULT_MANIFEST_PATHS:
            if p.is_file():
                return p
        return None

    def load(self, path: str | Path) -> None:
        p = Path(path)
        self.manifest_path = p
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)

        drawings_data = data.get("drawings", {})
        self.records = {
            k.upper(): EvaluationManifestRecord.from_dict(v)
            for k, v in drawings_data.items()
        }

    def save(self, path: Optional[str | Path] = None) -> Path:
        target = Path(path) if path else (self.manifest_path or Path("evaluation_manifest.json"))
        target.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "schema_version": "1.0",
            "drawings": {
                k: v.to_dict() for k, v in sorted(self.records.items())
            },
        }

        with open(target, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        self.manifest_path = target
        return target

    def get_record(self, source_sha256: str) -> Optional[EvaluationManifestRecord]:
        return self.records.get(source_sha256.strip().upper())

    def register_record(self, record: EvaluationManifestRecord) -> EvaluationManifestRecord:
        key = record.source_sha256.strip().upper()
        self.records[key] = record
        return record

    def register_from_preflight(
        self,
        preflight: GeneralizationPreflightResult,
        status: str = "PENDING_REVIEW",
        notes: Optional[str] = None,
    ) -> EvaluationManifestRecord:
        """Create or update manifest record from preflight inspection result."""
        supported: list[str] = []
        if preflight.units.get("detected_unit"):
            supported.append(f"Units: {preflight.units['detected_unit']}")
        if preflight.dominant_geometric_orientations.is_predominantly_orthogonal:
            supported.append("Orthogonal 2D geometry")
        else:
            supported.append(f"Rotated geometry ({preflight.dominant_geometric_orientations.plan_rotation_deg:.1f}°)")

        if preflight.recurring_parallel_offset_clusters:
            supported.append(f"Recurring wall thicknesses: {', '.join(f'{c['nominal_offset_mm']:.0f}mm' for c in preflight.recurring_parallel_offset_clusters)}")

        unsupported: list[str] = [u["entity_type"] for u in preflight.unsupported_entity_types]
        if preflight.units.get("unit_confidence") == "LOW":
            unsupported.append("Unspecified units")

        safe_stop_conds: list[str] = []
        if preflight.safe_stop_triggered and preflight.safe_stop_reason:
            safe_stop_conds.append(preflight.safe_stop_reason)

        existing = self.get_record(preflight.source_sha256)
        sample_walls = existing.manually_reviewed_sample_walls if existing else []
        sample_doors = existing.manually_reviewed_sample_doors if existing else []
        sample_windows = existing.manually_reviewed_sample_windows if existing else []
        non_arch = existing.known_non_architectural_samples if existing else []
        rec_status = existing.evaluation_status if (existing and existing.evaluation_status == "BASELINE_VERIFIED") else status
        rec_notes = notes or (existing.notes if existing else None)

        record = EvaluationManifestRecord(
            source_filename=preflight.source_filename,
            source_sha256=preflight.source_sha256,
            preflight_classification=preflight.capability_classification.value,
            detected_units=preflight.units.get("detected_unit", "unspecified"),
            supported_features=supported,
            unsupported_features=unsupported,
            manually_reviewed_sample_walls=sample_walls,
            manually_reviewed_sample_doors=sample_doors,
            manually_reviewed_sample_windows=sample_windows,
            known_non_architectural_samples=non_arch,
            expected_safe_stop_conditions=safe_stop_conds,
            evaluation_status=rec_status,
            notes=rec_notes,
        )

        return self.register_record(record)

