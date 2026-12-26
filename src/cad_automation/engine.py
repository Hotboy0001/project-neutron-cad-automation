"""Validation engine orchestrator for 2D architectural DXF drawings."""

import os
from typing import Any, Optional
from ezdxf.document import Drawing

from cad_automation.config import ValidationConfig
from cad_automation.parser.dxf_parser import DXFParser, ParsedDXF
from cad_automation.normalization.normalizer import GeometryNormalizer
from cad_automation.semantic_resolver import SemanticResolver
from cad_automation.models.issue import (
    ValidationReport,
    ValidationIssue,
    IssueCategory,
    IssueSeverity,
    IssueFixability,
)
from cad_automation.validators.base import ValidationContext, BaseValidator
from cad_automation.validators.duplicates import DuplicateValidator
from cad_automation.validators.walls import WallValidator
from cad_automation.validators.openings import OpeningValidator
from cad_automation.reporting.report_generator import ReportGenerator


class ValidationEngine:
    """
    Main orchestration engine for Phase 1 2D DXF validation.
    
    Workflows:
    1. Parse DXF into raw CADEntity records (preserving raw handles, layers, coordinates)
    2. Inspect drawing units ($INSUNITS) and emit warning if undetermined
    3. Normalize geometry coordinates to millimetres and generate Shapely geometries
    4. Execute registered validators (Duplicates, Walls, Openings)
    5. Generate structured JSON ValidationReport
    """

    def __init__(
        self,
        config: Optional[ValidationConfig] = None,
        validators: Optional[list[BaseValidator]] = None,
    ):
        self.config = config or ValidationConfig()
        self.semantic_resolver = SemanticResolver(self.config.semantics)
        self.parser = DXFParser(
            semantic_resolver=self.semantic_resolver,
            default_unit=self.config.default_unit,
        )
        self.normalizer = GeometryNormalizer(self.config.tolerances)
        self.report_generator = ReportGenerator(self.config)

        # Default registered validators
        self.validators: list[BaseValidator] = validators or [
            DuplicateValidator(),
            WallValidator(),
            OpeningValidator(),
        ]

    def validate_file(
        self,
        file_path: str,
        output_report_path: Optional[str] = None,
        expected_sha256: Optional[str] = None,
        manifest_path: Optional[str] = None,
    ) -> ValidationReport:
        """
        Validate a DXF file from disk and optionally save JSON report.
        Verifies source file integrity before and after processing.
        """
        from cad_automation.integrity import SourceIntegrityVerifier

        with SourceIntegrityVerifier(
            file_path,
            expected_sha256=expected_sha256,
            manifest_path=manifest_path,
        ) as verifier:
            parsed_dxf = self.parser.parse_file(file_path)
            report = self._run_pipeline(
                parsed_dxf,
                output_report_path=output_report_path,
            )
            verifier.verify_after()
            report.metadata["source_file_sha256"] = verifier.initial_sha256
            report.metadata["source_integrity"] = verifier.get_report().to_dict()
            if output_report_path:
                self.report_generator.to_json(report, output_report_path)
            return report

    def validate_document(
        self,
        doc: Drawing,
        filename: str = "memory.dxf",
        output_report_path: Optional[str] = None,
    ) -> ValidationReport:
        """
        Validate an in-memory ezdxf Drawing object.
        """
        parsed_dxf = self.parser.parse_document(doc, filename=filename)
        return self._run_pipeline(parsed_dxf, output_report_path)

    def _run_pipeline(
        self,
        parsed_dxf: ParsedDXF,
        output_report_path: Optional[str] = None,
        source_integrity_metadata: Optional[dict[str, Any]] = None,
    ) -> ValidationReport:
        collected_issues: list[ValidationIssue] = []

        # 1. Verify drawing units (Requirement 2)
        if not parsed_dxf.unit_info.is_determined:
            collected_issues.append(
                ValidationIssue(
                    id="ISS-UNIT-UNDETERMINED",
                    rule_id="UNIT-001",
                    category=IssueCategory.DRAWING_UNITS,
                    severity=IssueSeverity.WARNING,
                    fixability=IssueFixability.MANUAL,
                    entity_handles=[],
                    description=parsed_dxf.unit_info.warning_message or "Drawing units could not be determined from $INSUNITS.",
                    suggested_correction="Specify $INSUNITS in CAD software or configure explicit default units.",
                    confidence_score=1.0,
                    metadata={"raw_insunits": parsed_dxf.unit_info.raw_insunits},
                )
            )

        # 2. Normalize geometry to millimeters (leaving original CAD coordinates untouched)
        self.normalizer.normalize_entities(
            parsed_dxf.entities,
            scale_to_mm=parsed_dxf.unit_info.scale_to_mm,
        )

        # 3. Create validation context and run registered validators
        context = ValidationContext(parsed_dxf=parsed_dxf, config=self.config)

        for validator in self.validators:
            issues = validator.validate(context)
            collected_issues.extend(issues)

        # 4. Compile final report
        report = self.report_generator.build_report(
            parsed_dxf=parsed_dxf,
            issues=collected_issues,
        )

        if source_integrity_metadata:
            report.metadata["source_integrity"] = source_integrity_metadata
            if "initial_sha256" in source_integrity_metadata:
                report.metadata["source_file_sha256"] = source_integrity_metadata["initial_sha256"]

        # 5. Export JSON if output path requested
        if output_report_path:
            self.report_generator.to_json(report, output_report_path)

        return report
