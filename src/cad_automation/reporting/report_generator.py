"""Validation report generation in JSON (and extensible for HTML/PDF)."""

from datetime import datetime, timezone
import json
import os
from typing import Optional

from cad_automation.models.issue import (
    ValidationReport,
    ValidationIssue,
    IssueSeverity,
    OverallStatus,
    EntityAccounting,
    AccountingStatus,
)
from cad_automation.parser.dxf_parser import ParsedDXF
from cad_automation.config import ValidationConfig
from cad_automation.semantic_resolver import SemanticType


class ReportGenerator:
    """
    Compiles issues and parsed DXF metadata into structured ValidationReport
    and provides exporters for JSON (and future HTML).
    """

    def __init__(self, config: ValidationConfig):
        self.config = config

    def build_report(
        self,
        parsed_dxf: ParsedDXF,
        issues: list[ValidationIssue],
        extra_metadata: Optional[dict] = None,
    ) -> ValidationReport:
        """Construct a full ValidationReport from parsed drawing and issues list."""
        entities = parsed_dxf.entities
        entity_count = len(entities)

        # 1. Complete semantic type accounting across all defined SemanticType enum members
        semantic_counts: dict[str, int] = {st.value: 0 for st in SemanticType}
        for e in entities:
            semantic_counts[e.semantic_type.value] = semantic_counts.get(e.semantic_type.value, 0) + 1

        # 2. DXF primitive entity type breakdown (LINE, ARC, etc.)
        dxf_type_counts: dict[str, int] = {}
        for e in entities:
            dxf_type_counts[e.entity_type] = dxf_type_counts.get(e.entity_type, 0) + 1
        dxf_type_counts = dict(sorted(dxf_type_counts.items(), key=lambda item: -item[1]))

        # 3. Layer entity breakdown
        layer_counts: dict[str, int] = {}
        for e in entities:
            layer_counts[e.original_layer] = layer_counts.get(e.original_layer, 0) + 1
        layer_counts = dict(sorted(layer_counts.items(), key=lambda item: -item[1]))

        # Preserved backward-compatible counts
        wall_count = semantic_counts.get(SemanticType.WALL.value, 0)
        door_count = semantic_counts.get(SemanticType.DOOR.value, 0)
        window_count = semantic_counts.get(SemanticType.WINDOW.value, 0)
        unknown_count = semantic_counts.get(SemanticType.UNKNOWN.value, 0)

        # 4. Explicit accounting check
        counted_total = sum(semantic_counts.values())
        diff = counted_total - entity_count
        accounting_status = AccountingStatus.BALANCED if (diff == 0 and counted_total == entity_count) else AccountingStatus.DISCREPANCY

        accounting = EntityAccounting(
            counted_entity_total=counted_total,
            reported_entity_total=entity_count,
            difference=diff,
            status=accounting_status,
        )

        # Count issues by severity
        error_count = sum(1 for i in issues if i.severity == IssueSeverity.ERROR)
        warning_count = sum(1 for i in issues if i.severity == IssueSeverity.WARNING)
        info_count = sum(1 for i in issues if i.severity == IssueSeverity.INFO)

        # Compute validation score (0 to 100)
        penalty = (error_count * self.config.error_penalty) + (warning_count * self.config.warning_penalty)
        score = max(0.0, min(100.0, round(100.0 - penalty, 1)))

        # Determine overall status
        if error_count > 0:
            status = OverallStatus.FAIL
        elif warning_count > 0:
            status = OverallStatus.PASS_WITH_WARNINGS
        else:
            status = OverallStatus.PASS

        metadata = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "layers_present": parsed_dxf.layers,
            "tolerances": self.config.tolerances.model_dump(),
        }
        if extra_metadata:
            metadata.update(extra_metadata)

        return ValidationReport(
            filename=parsed_dxf.filename,
            dxf_version=parsed_dxf.dxf_version,
            drawing_units=parsed_dxf.unit_info.unit.value,
            entity_count=entity_count,
            wall_count=wall_count,
            door_count=door_count,
            window_count=window_count,
            unknown_entity_count=unknown_count,
            error_count=error_count,
            warning_count=warning_count,
            info_count=info_count,
            validation_score=score,
            status=status,
            issues=issues,
            metadata=metadata,
            entity_counts_by_semantic_type=semantic_counts,
            entity_counts_by_dxf_type=dxf_type_counts,
            entity_counts_by_layer=layer_counts,
            accounting=accounting,
        )

    def to_json(self, report: ValidationReport, output_path: Optional[str] = None) -> str:
        """
        Serialize report to JSON. If output_path is provided, write to file.
        """
        json_data = report.model_dump_json(indent=2)

        if output_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_data)

        return json_data

    def to_html(self, report: ValidationReport, output_path: Optional[str] = None) -> str:
        """
        Extensible HTML exporter (reserved for future interactive visualizer).
        """
        html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>CAD Validation Report - {report.filename}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 2rem; }}
    .badge {{ padding: 0.25rem 0.5rem; border-radius: 4px; font-weight: bold; }}
    .status-PASS {{ background: #def7ec; color: #03543f; }}
    .status-PASS_WITH_WARNINGS {{ background: #fef08a; color: #713f12; }}
    .status-FAIL {{ background: #fee2e2; color: #991b1b; }}
  </style>
</head>
<body>
  <h1>CAD Validation Report: {report.filename}</h1>
  <p>Status: <span class="badge status-{report.status.value}">{report.status.value}</span></p>
  <p>Score: <strong>{report.validation_score}/100</strong></p>
  <p>Units: {report.drawing_units} | Version: {report.dxf_version}</p>
  <h2>Issues ({len(report.issues)})</h2>
  <ul>
    {"".join(f"<li><strong>[{i.severity.value}] {i.rule_id}</strong>: {i.description}</li>" for i in report.issues)}
  </ul>
</body>
</html>"""
        if output_path:
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)

        return html_content
