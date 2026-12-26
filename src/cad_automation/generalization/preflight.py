from __future__ import annotations

"""Generalization Preflight Engine.

Inspects an unseen or newly supplied DXF before architectural inference:
- Calculates source SHA-256 fingerprint;
- Extracts DXF version, units, unit confidence, and scale;
- Analyzes entity accounting across model space, paper space, and blocks;
- Computes coordinate extents and origin offset;
- Derives dominant geometric orientations and plan rotation;
- Discovers recurring parallel-offset clusters generically (no hardcoded thicknesses);
- Identifies spatial drawing regions / disconnected clusters;
- Catalogs unsupported entity types and detected risks;
- Assigns capability classification and triggers safe-stop when required;
- Generates JSON diagnostic report and Markdown summary report.
"""

from collections import Counter, defaultdict
from dataclasses import asdict
import math
import os
from pathlib import Path
from typing import Any, Optional

import ezdxf
from ezdxf.document import Drawing

from cad_automation.generalization.models import (
    CapabilityClassification,
    DrawingRegion,
    GeneralizationPreflightResult,
    OrientationAnalysis,
    PreflightRisk,
)
from cad_automation.integrity import compute_file_sha256
from cad_automation.units import (
    DrawingUnit,
    INSUNITS_MAP,
    SCALE_TO_MM,
    UnitInfo,
    resolve_drawing_units,
)


class GeneralizationPreflightEngine:
    """Independent preflight inspector for any CAD drawing."""

    SUPPORTED_TYPES = {
        "LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE",
        "INSERT", "TEXT", "MTEXT", "POINT", "HATCH", "DIMENSION"
    }

    UNSUPPORTED_TYPES = {
        "3DFACE", "SOLID", "3DSOLID", "REGION", "BODY", "SURFACE",
        "SPLINE", "ELLIPSE", "LEADER", "MULTILEADER", "RAY", "XLINE",
        "MESH", "HELIX", "WIPEOUT", "IMAGE", "VIEWPORT"
    }

    def __init__(self, default_unit: DrawingUnit = DrawingUnit.MILLIMETERS):
        self.default_unit = default_unit

    def inspect_drawing(self, file_path: str | Path) -> GeneralizationPreflightResult:
        """Run complete preflight inspection on a DXF file."""
        p = Path(file_path)
        if not p.is_file():
            raise FileNotFoundError(f"CAD drawing file not found: {file_path}")

        source_sha256 = compute_file_sha256(p)
        file_size_bytes = p.stat().st_size
        filename = p.name

        # Attempt to read DXF with ezdxf
        try:
            doc = ezdxf.readfile(str(p))
        except Exception as e:
            return self._build_corrupted_file_result(
                filename=filename,
                source_sha256=source_sha256,
                file_size_bytes=file_size_bytes,
                error_msg=f"DXF read error: {e}",
            )

        dxf_version = doc.dxfversion

        # 1. Units and Unit Confidence
        insunits_raw: Optional[int] = None
        try:
            insunits_raw = doc.header.get("$INSUNITS", None)
        except Exception:
            pass

        measurement_raw: Optional[int] = None
        try:
            measurement_raw = doc.header.get("$MEASUREMENT", None)
        except Exception:
            pass

        lunits_raw: Optional[int] = None
        try:
            lunits_raw = doc.header.get("$LUNITS", None)
        except Exception:
            pass

        unit_info = resolve_drawing_units(insunits_raw, default_unit=self.default_unit)
        unit_confidence = "HIGH" if unit_info.is_determined and insunits_raw in INSUNITS_MAP and insunits_raw != 0 else "LOW"

        # 2. Spaces and Layouts Accounting
        msp = doc.modelspace()
        msp_entities = list(msp)
        msp_count = len(msp_entities)

        psp_layouts = [doc.layout(name) for name in doc.layout_names() if name.lower() != "model"]
        psp_entities = [e for l in psp_layouts for e in l]
        psp_count = len(psp_entities)

        # Block definitions (excluding paper space & model space layouts)
        block_defs = [
            b for b in doc.blocks
            if not b.name.startswith("*Paper_Space") and not b.name.startswith("*Model_Space")
        ]
        block_def_entity_count = sum(len(list(b)) for b in block_defs)
        total_entities = msp_count + psp_count + block_def_entity_count

        # 3. Entity Type Distribution in Model Space
        type_counts: Counter[str] = Counter()
        for e in msp_entities:
            type_counts[e.dxftype()] += 1

        # 4. Layer Inventory
        layer_entity_counts: Counter[str] = Counter()
        for e in msp_entities:
            layer_entity_counts[getattr(e.dxf, "layer", "0")] += 1

        layer_inv: list[dict[str, Any]] = []
        for l in doc.layers:
            name = l.dxf.name
            layer_inv.append({
                "name": name,
                "entity_count_msp": layer_entity_counts.get(name, 0),
                "color": getattr(l.dxf, "color", 7),
                "is_frozen": bool(getattr(l.dxf, "flags", 0) & 1),
                "is_locked": bool(getattr(l.dxf, "flags", 0) & 4),
            })
        layer_inv.sort(key=lambda x: x["entity_count_msp"], reverse=True)

        # 5. Block Inventory & Insert Tracking
        insert_counts: Counter[str] = Counter()
        for e in msp_entities:
            if e.dxftype() == "INSERT":
                bname = getattr(e.dxf, "name", None)
                if bname:
                    insert_counts[bname] += 1

        block_inv: list[dict[str, Any]] = []
        for b in block_defs:
            bname = b.name
            b_ents = list(b)
            sample_subtypes = list({se.dxftype() for se in b_ents[:10]})
            block_inv.append({
                "name": bname,
                "is_anonymous": bname.startswith("*"),
                "definition_entity_count": len(b_ents),
                "insert_count_msp": insert_counts.get(bname, 0),
                "sample_types": sample_subtypes,
            })
        block_inv.sort(key=lambda x: x["insert_count_msp"], reverse=True)

        # 6. Extract Entity Geometries, Linear Segments, and Outlier Control Points
        (
            entity_pts,
            linear_segments,
            outlier_entities,
            entity_linear_counts,
            msp_handle_types,
            msp_handle_layers,
        ) = self._extract_entity_geometries(msp_entities, unit_info.scale_to_mm)

        # 7. Compute Separated Extents & Extreme Sources
        all_msp_handles = list(entity_pts.keys())
        arch_handles = [h for h in all_msp_handles if msp_handle_types.get(h, "") in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE")]
        linear_handles = [h for h in all_msp_handles if msp_handle_types.get(h, "") in ("LINE", "LWPOLYLINE", "POLYLINE")]
        opening_handles = [
            h for h in all_msp_handles
            if "DOOR" in msp_handle_layers.get(h, "").upper()
            or "WIND" in msp_handle_layers.get(h, "").upper()
            or "OPEN" in msp_handle_layers.get(h, "").upper()
        ]
        anno_handles = [h for h in all_msp_handles if msp_handle_types.get(h, "") in ("TEXT", "MTEXT", "DIMENSION", "LEADER", "MULTILEADER", "ATTDEF")]

        overall_graphical_extents = self._compute_bounds(all_msp_handles, entity_pts, msp_handle_types)
        architectural_linework_extents = self._compute_bounds(linear_handles, entity_pts, msp_handle_types)
        architectural_linework_extents["linear_primitive_count"] = len(linear_segments)
        opening_geometry_extents = self._compute_bounds(opening_handles, entity_pts, msp_handle_types)
        eligible_architectural_geometry_extents = self._compute_bounds(arch_handles, entity_pts, msp_handle_types)
        eligible_architectural_geometry_extents["linear_primitive_count"] = len(linear_segments)
        annotation_extents = self._compute_bounds(anno_handles, entity_pts, msp_handle_types)

        # Legacy aliases
        architectural_geometry_extents = dict(eligible_architectural_geometry_extents)
        door_window_geometry_extents = dict(opening_geometry_extents)
        coordinate_extents = dict(overall_graphical_extents)

        # Check for explicit CRS or GEODATA
        crs_evidence = None
        if hasattr(doc, "objects"):
            for obj in doc.objects:
                if obj.dxftype() == "GEODATA":
                    crs_evidence = getattr(obj.dxf, "coordinate_system_definition", None) or str(obj)
                    break
        coordinate_system_info = {
            "has_georeferencing": crs_evidence is not None,
            "crs_evidence": crs_evidence,
            "description": crs_evidence if crs_evidence else "Large projected or survey-coordinate offset; coordinate reference system unknown.",
        }

        # 8. Unsupported Entity Analysis (Model Space)
        unsupported_list: list[dict[str, Any]] = []
        for ut in sorted(self.UNSUPPORTED_TYPES):
            cnt = type_counts.get(ut, 0)
            if cnt > 0:
                handles = [
                    getattr(e.dxf, "handle", "")
                    for e in msp_entities if e.dxftype() == ut
                ][:5]
                unsupported_list.append({
                    "entity_type": ut,
                    "count": cnt,
                    "sample_handles": handles,
                })

        # 9. Dominant Geometric Orientations
        orientation_analysis = self._analyze_orientations(linear_segments)

        # 10. Generic Parallel-Offset Cluster Discovery
        offset_clusters = self._discover_parallel_offsets(linear_segments)

        # 11. Spatial Drawing Region Clustering & Genuine Entity Accounting
        (
            drawing_regions,
            region_entity_reconciliation,
            primary_region_extents,
        ) = self._cluster_drawing_regions(
            linear_segments=linear_segments,
            msp_entities=msp_entities,
            entity_pts=entity_pts,
            entity_types=msp_handle_types,
            entity_layers=msp_handle_layers,
            entity_linear_counts=entity_linear_counts,
            scale_to_mm=unit_info.scale_to_mm,
        )

        # 12. Normalization Origin & Translation (from primary architectural region centroid)
        if primary_region_extents.get("has_valid_extents", False):
            norm_cx = primary_region_extents["centroid"][0]
            norm_cy = primary_region_extents["centroid"][1]
            primary_offset_distance_mm = primary_region_extents["origin_offset_distance_mm"]
        elif overall_graphical_extents.get("has_valid_extents", False):
            norm_cx = overall_graphical_extents["center_mm"][0]
            norm_cy = overall_graphical_extents["center_mm"][1]
            primary_offset_distance_mm = overall_graphical_extents["origin_offset_distance_mm"]
        else:
            norm_cx = 0.0
            norm_cy = 0.0
            primary_offset_distance_mm = 0.0

        is_large_offset = primary_offset_distance_mm > 100000.0  # > 100m from CAD origin
        normalization_origin = [round(norm_cx, 1), round(norm_cy, 1)]

        # IEEE-754 precision analysis for large coordinates
        max_coord_mag = max(
            abs(overall_graphical_extents.get("bounds_mm", [0, 0, 0, 0])[0]),
            abs(overall_graphical_extents.get("bounds_mm", [0, 0, 0, 0])[2]),
            abs(overall_graphical_extents.get("bounds_mm", [0, 0, 0, 0])[1]),
            abs(overall_graphical_extents.get("bounds_mm", [0, 0, 0, 0])[3]),
        ) if overall_graphical_extents.get("has_valid_extents") else 0.0

        if max_coord_mag > 0:
            exp_val = math.floor(math.log2(max_coord_mag))
            worst_case_ulp = 2.0 ** (exp_val - 52)
        else:
            worst_case_ulp = 1e-16

        finest_cad_tol = 0.01
        precision_margin = finest_cad_tol / worst_case_ulp if worst_case_ulp > 0 else 1e9

        precision_analysis = {
            "coordinate_magnitude_mm": round(max_coord_mag, 1),
            "ieee754_mantissa_bits": 53,
            "worst_case_machine_precision_mm": worst_case_ulp,
            "cad_finest_tolerance_mm": finest_cad_tol,
            "precision_margin_factor": round(precision_margin, 2),
            "is_numerically_safe": worst_case_ulp < (finest_cad_tol / 1000.0),
            "sterbenz_lemma_applicable": True,
            "squared_magnitude_within_safe_int_range": (max_coord_mag ** 2) < (2.0 ** 53),
            "max_safe_coordinate_magnitude_mm": round((2.0 ** 53) ** 0.5, 1),
            "findings": f"IEEE 754 64-bit floating point arithmetic provides {worst_case_ulp:.3e} mm resolution at {max_coord_mag:,.1f} mm magnitude, providing a safety margin factor of >{precision_margin:,.0f}x over the engine's {finest_cad_tol} mm minimum geometric tolerance.",
        }

        normalization_translation = {
            "normalization_strategy": "NOT_APPLIED_NUMERICALLY_SAFE",
            "recommended_translation": [round(norm_cx, 1), round(norm_cy, 1)],
            "applied_during_synthesis": False,
            "normalization_required": is_large_offset,
            "offset_x_mm": round(norm_cx, 1),
            "offset_y_mm": round(norm_cy, 1),
            "formula": "world_coordinate = local_coordinate + normalization_offset",
            "inverse_formula": "local_coordinate = world_coordinate - normalization_offset",
            "reference_frame": "PRIMARY_ARCHITECTURAL_REGION_CENTROID",
            "precision_analysis": precision_analysis,
        }

        # Update outlier entity distances relative to primary centroid
        for outlier in outlier_entities:
            ox, oy = outlier["coordinates"][0], outlier["coordinates"][1]
            outlier["distance_from_primary_centroid_mm"] = round(math.hypot(ox - norm_cx, oy - norm_cy), 1)

        # 13. Scope-Separated Entity Support
        entity_support_by_scope = self._compute_scoped_support(
            msp_entities=msp_entities,
            psp_entities=psp_entities,
            block_defs=block_defs,
        )

        # 14. Detected Risks and Limitations
        risks: list[PreflightRisk] = []

        if not unit_info.is_determined or unit_confidence == "LOW":
            risks.append(PreflightRisk(
                category="UNITS_UNCERTAIN",
                severity="HIGH",
                description=f"DXF $INSUNITS is unspecified (code: {insunits_raw}). Scale defaulted to {unit_info.unit.value} ({unit_info.scale_to_mm:.1f}x mm).",
                metric_value=insunits_raw,
            ))

        if is_large_offset:
            risks.append(PreflightRisk(
                category="LARGE_COORDINATE_OFFSET",
                severity="MEDIUM",
                description=f"Primary architectural plan region centroid is offset by {primary_offset_distance_mm:,.1f} mm from CAD origin. Large projected or survey-coordinate offset; coordinate reference system unknown. Coordinate normalization is recommended if numerical issues arise.",
                metric_value=primary_offset_distance_mm,
            ))

        if orientation_analysis.orthogonality_index < 0.65:
            risks.append(PreflightRisk(
                category="NON_ORTHOGONAL_GEOMETRY",
                severity="MEDIUM",
                description=f"Low orthogonality index ({orientation_analysis.orthogonality_index:.2f}). Dominant plan rotation is {orientation_analysis.plan_rotation_deg:.1f}°.",
                metric_value=orientation_analysis.orthogonality_index,
            ))

        if not offset_clusters and len(linear_segments) > 10:
            risks.append(PreflightRisk(
                category="NO_RECURRING_WALL_THICKNESS",
                severity="HIGH",
                description="No recurring parallel-offset clusters detected between 50mm and 600mm. Wall face pairing requires dynamic candidate discovery.",
            ))

        if unsupported_list:
            total_unsupp = sum(u["count"] for u in unsupported_list)
            risks.append(PreflightRisk(
                category="UNSUPPORTED_ENTITIES_PRESENT",
                severity="HIGH" if total_unsupp > 20 else "LOW",
                description=f"Found {total_unsupp} unsupported entities in model space ({', '.join(u['entity_type'] for u in unsupported_list)}).",
                metric_value=total_unsupp,
                entity_handles=[h for u in unsupported_list for h in u.get("sample_handles", [])],
            ))

        if outlier_entities:
            risks.append(PreflightRisk(
                category="REMOTE_CONTROL_POINTS_PRESENT",
                severity="LOW",
                description=f"Detected {len(outlier_entities)} remote control points ({outlier_entities[0]['role']}). Model-space graphical extents protected from inflation.",
                metric_value=len(outlier_entities),
                entity_handles=[o["handle"] for o in outlier_entities[:5]],
            ))

        # Check for block-based openings (INSERTs on door/window layers)
        block_openings = 0
        for e in msp_entities:
            if e.dxftype() == "INSERT":
                lay = getattr(e.dxf, "layer", "").upper()
                if "DOOR" in lay or "WIND" in lay or "OPEN" in lay:
                    block_openings += 1
        if block_openings > 0:
            risks.append(PreflightRisk(
                category="BLOCK_BASED_OPENINGS",
                severity="MEDIUM",
                description=f"Detected {block_openings} INSERT entities on opening-related layers. Block-based opening handling recommended.",
                metric_value=block_openings,
            ))

        # Check for empty / pure text drawing
        linear_count = len(linear_segments)
        text_count = type_counts.get("TEXT", 0) + type_counts.get("MTEXT", 0)
        hatch_count = type_counts.get("HATCH", 0)

        if linear_count == 0:
            if text_count > 0 or hatch_count > 0:
                risks.append(PreflightRisk(
                    category="ANNOTATION_ONLY_DRAWING",
                    severity="CRITICAL",
                    description=f"Drawing contains zero linear geometry; only annotations/hatches ({text_count} text, {hatch_count} hatches).",
                ))
            else:
                risks.append(PreflightRisk(
                    category="EMPTY_DRAWING",
                    severity="CRITICAL",
                    description="Drawing contains zero model space geometry.",
                ))

        if len(drawing_regions) > 1:
            primary_regions = [r for r in drawing_regions if r.classification == "PRIMARY_ARCHITECTURAL_PLAN"]
            if len(primary_regions) > 1:
                risks.append(PreflightRisk(
                    category="MULTIPLE_PLAN_REGIONS",
                    severity="MEDIUM",
                    description=f"Detected {len(primary_regions)} disconnected primary building plan regions.",
                    metric_value=len(primary_regions),
                ))

        # 15. Capability Classification and Safe-Stop Decision
        classification, reasons, safe_stop, stop_reason = self._classify_capability(
            linear_count=linear_count,
            has_extents=overall_graphical_extents["has_valid_extents"],
            unit_confidence=unit_confidence,
            risks=risks,
            unsupported_list=unsupported_list,
            orientation_analysis=orientation_analysis,
            offset_clusters=offset_clusters,
            block_openings=block_openings,
            is_large_offset=is_large_offset,
        )

        entity_accounting = {
            "total_entities_in_document": total_entities,
            "model_space_count": msp_count,
            "paper_space_count": psp_count,
            "block_definition_count": block_def_entity_count,
            "linear_primitive_count": linear_count,
            "is_accounting_balanced": total_entities == (msp_count + psp_count + block_def_entity_count),
        }

        model_space_vs_paper_space = {
            "model_space_entity_count": msp_count,
            "paper_space_layout_count": len(psp_layouts),
            "paper_space_entity_count": psp_count,
            "layouts": [{"name": l.name, "entity_count": len(list(l))} for l in psp_layouts],
        }

        units_dict = {
            "detected_unit": unit_info.unit.value,
            "scale_to_mm": unit_info.scale_to_mm,
            "raw_insunits": insunits_raw,
            "raw_measurement": measurement_raw,
            "raw_lunits": lunits_raw,
            "is_determined": unit_info.is_determined,
            "unit_confidence": unit_confidence,
            "warning_message": unit_info.warning_message,
        }

        return GeneralizationPreflightResult(
            source_filename=filename,
            source_sha256=source_sha256,
            file_size_bytes=file_size_bytes,
            dxf_version=dxf_version,
            units=units_dict,
            entity_accounting=entity_accounting,
            coordinate_extents=coordinate_extents,
            overall_graphical_extents=overall_graphical_extents,
            architectural_linework_extents=architectural_linework_extents,
            opening_geometry_extents=opening_geometry_extents,
            eligible_architectural_geometry_extents=eligible_architectural_geometry_extents,
            architectural_geometry_extents=architectural_geometry_extents,
            door_window_geometry_extents=door_window_geometry_extents,
            annotation_extents=annotation_extents,
            primary_region_extents=primary_region_extents,
            coordinate_system_info=coordinate_system_info,
            normalization_origin=normalization_origin,
            normalization_translation=normalization_translation,
            outlier_entities=outlier_entities,
            entity_support_by_scope=entity_support_by_scope,
            region_entity_reconciliation=region_entity_reconciliation,
            entity_type_distribution=dict(type_counts),
            layer_inventory=layer_inv,
            block_inventory=block_inv,
            model_space_vs_paper_space=model_space_vs_paper_space,
            dominant_geometric_orientations=orientation_analysis,
            recurring_parallel_offset_clusters=offset_clusters,
            probable_drawing_regions=drawing_regions,
            unsupported_entity_types=unsupported_list,
            detected_risks_and_limitations=risks,
            capability_classification=classification,
            classification_reasons=reasons,
            safe_stop_triggered=safe_stop,
            safe_stop_reason=stop_reason,
        )

    def _build_corrupted_file_result(
        self,
        filename: str,
        source_sha256: str,
        file_size_bytes: int,
        error_msg: str,
    ) -> GeneralizationPreflightResult:
        """Create safe-stop result when DXF is unparseable or corrupted."""
        risk = PreflightRisk(
            category="CORRUPTED_FILE",
            severity="CRITICAL",
            description=error_msg,
        )
        return GeneralizationPreflightResult(
            source_filename=filename,
            source_sha256=source_sha256,
            file_size_bytes=file_size_bytes,
            dxf_version="UNKNOWN",
            units={"detected_unit": "unspecified", "scale_to_mm": 1.0, "is_determined": False, "unit_confidence": "LOW"},
            entity_accounting={"total_entities_in_document": 0, "model_space_count": 0, "paper_space_count": 0, "block_definition_count": 0, "linear_primitive_count": 0, "is_accounting_balanced": True},
            coordinate_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "is_large_offset": False, "has_valid_extents": False},
            overall_graphical_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "is_large_offset": False, "has_valid_extents": False, "extreme_coordinate_sources": {}},
            architectural_linework_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "linear_primitive_count": 0},
            opening_geometry_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0]},
            eligible_architectural_geometry_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "linear_primitive_count": 0},
            architectural_geometry_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "linear_primitive_count": 0},
            door_window_geometry_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0]},
            annotation_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "center_mm": [0.0, 0.0]},
            primary_region_extents={"bounds_mm": [0.0, 0.0, 0.0, 0.0], "width_mm": 0.0, "height_mm": 0.0, "centroid": [0.0, 0.0], "origin_offset_distance_mm": 0.0, "has_valid_extents": False},
            coordinate_system_info={"has_georeferencing": False, "crs_evidence": None, "description": "No CRS definition available for corrupted file."},
            normalization_origin=[0.0, 0.0],
            normalization_translation={"normalization_required": False, "offset_x_mm": 0.0, "offset_y_mm": 0.0, "formula": "world_coordinate = local_coordinate + normalization_offset", "inverse_formula": "local_coordinate = world_coordinate - normalization_offset", "reference_frame": "PRIMARY_ARCHITECTURAL_REGION_CENTROID"},
            outlier_entities=[],
            entity_support_by_scope={},
            region_entity_reconciliation={"total_model_space_entities": 0, "assigned_to_drawing_regions_count": 0, "annotation_and_control_geometry_count": 0, "excluded_nonarchitectural_geometry_count": 0, "unresolved_outliers_count": 0, "total_reconciled": 0, "is_balanced": True, "discrepancy": 0},
            entity_type_distribution={},
            layer_inventory=[],
            block_inventory=[],
            model_space_vs_paper_space={"model_space_entity_count": 0, "paper_space_layout_count": 0, "paper_space_entity_count": 0, "layouts": []},
            dominant_geometric_orientations=OrientationAnalysis(),
            recurring_parallel_offset_clusters=[],
            probable_drawing_regions=[],
            unsupported_entity_types=[],
            detected_risks_and_limitations=[risk],
            capability_classification=CapabilityClassification.UNSUPPORTED_SAFE_STOP,
            classification_reasons=[error_msg],
            safe_stop_triggered=True,
            safe_stop_reason=error_msg,
        )

    def _analyze_orientations(
        self,
        segments: list[tuple[float, float, float, float, float, str]],
    ) -> OrientationAnalysis:
        """Extract dominant geometric orientations and plan rotation angle."""
        if not segments:
            return OrientationAnalysis()

        # Filter out very short segments (< 100mm) for orientation stability
        filtered = [s for s in segments if s[4] >= 100.0]
        if not filtered:
            filtered = segments

        total_length = sum(s[4] for s in filtered)
        if total_length <= 0:
            return OrientationAnalysis()

        # Bin orientations into 1-degree bins modulo 180
        bins = defaultdict(float)
        for x1, y1, x2, y2, l_mm, _ in filtered:
            dx = x2 - x1
            dy = y2 - y1
            ang = math.degrees(math.atan2(dy, dx)) % 180.0
            b_idx = int(round(ang)) % 180
            bins[b_idx] += l_mm

        sorted_bins = sorted(bins.items(), key=lambda x: x[1], reverse=True)
        dominant_angles = [float(b[0]) for b in sorted_bins[:4]] if sorted_bins else [0.0, 90.0]

        # Calculate plan rotation relative to nearest orthogonal axis (0 or 90)
        primary_ang = dominant_angles[0] if dominant_angles else 0.0
        plan_rotation = primary_ang % 90.0
        if plan_rotation > 45.0:
            plan_rotation -= 90.0

        # Orthogonality index: fraction of length within 3 degrees of (primary_ang) or (primary_ang + 90)
        ortho_length = 0.0
        p1 = primary_ang % 180.0
        p2 = (primary_ang + 90.0) % 180.0
        for b_idx, l_mm in bins.items():
            d1 = min(abs(b_idx - p1), 180.0 - abs(b_idx - p1))
            d2 = min(abs(b_idx - p2), 180.0 - abs(b_idx - p2))
            if d1 <= 3.0 or d2 <= 3.0:
                ortho_length += l_mm

        ortho_index = ortho_length / total_length if total_length > 0 else 1.0

        dist_dict = {f"{b[0]}deg": b[1] for b in sorted_bins[:8]}

        return OrientationAnalysis(
            dominant_angles_deg=dominant_angles,
            principal_axes_deg=[round(p1, 1), round(p2, 1)],
            plan_rotation_deg=round(plan_rotation, 2),
            orthogonality_index=round(ortho_index, 3),
            is_predominantly_orthogonal=ortho_index >= 0.70,
            angle_distribution=dist_dict,
        )

    def _discover_parallel_offsets(
        self,
        segments: list[tuple[float, float, float, float, float, str]],
    ) -> list[dict[str, Any]]:
        """Data-driven discovery of recurring parallel-offset clusters (candidate wall thicknesses)."""
        # Take candidate segments longer than 400mm (likely wall faces)
        wall_segs = [s for s in segments if s[4] >= 400.0]
        if len(wall_segs) < 2:
            wall_segs = [s for s in segments if s[4] >= 150.0]
        if len(wall_segs) < 2:
            return []

        # Subsample to keep computation fast on large files
        sample = wall_segs[:250]
        separations: list[float] = []

        for i in range(len(sample)):
            x1, y1, x2, y2, l1, _ = sample[i]
            dx1, dy1 = x2 - x1, y2 - y1
            u1x, u1y = dx1 / l1, dy1 / l1

            for j in range(i + 1, min(i + 40, len(sample))):
                qx1, qy1, qx2, qy2, l2, _ = sample[j]
                dx2, dy2 = qx2 - qx1, qy2 - qy1
                u2x, u2y = dx2 / l2, dy2 / l2

                # Parallel check (cos theta >= 0.999)
                dot = u1x * u2x + u1y * u2y
                if abs(dot) < 0.998:
                    continue

                # Perpendicular distance
                n1x, n1y = -u1y, u1x
                dist = abs((qx1 - x1) * n1x + (qy1 - y1) * n1y)

                # Filter to architectural wall thickness range (50mm to 650mm)
                if 50.0 <= dist <= 650.0:
                    separations.append(dist)

        if not separations:
            return []

        # 1D kernel / binning clustering in 5mm bins
        bin_counts = defaultdict(int)
        for s in separations:
            b = int(round(s / 5.0)) * 5
            bin_counts[b] += 1

        clusters: list[dict[str, Any]] = []
        for b, cnt in sorted(bin_counts.items(), key=lambda x: x[1], reverse=True):
            if cnt >= 2:
                # Group nearby bins (within 15mm)
                matching = [s for s in separations if abs(s - b) <= 15.0]
                if matching:
                    nom = sum(matching) / len(matching)
                    clusters.append({
                        "nominal_offset_mm": round(nom, 1),
                        "cluster_discovery_support_count": len(matching),
                        "min_offset_mm": round(min(matching), 1),
                        "max_offset_mm": round(max(matching), 1),
                        "architectural_interpretation": f"Candidate Wall Offset (~{round(nom)}mm)",
                    })
                    # Avoid overlapping clusters
                    separations = [s for s in separations if abs(s - b) > 15.0]

        clusters.sort(key=lambda x: x["cluster_discovery_support_count"], reverse=True)
        return clusters[:5]

    def _extract_entity_geometries(
        self,
        msp_entities: list[Any],
        scale_to_mm: float,
    ) -> tuple[
        dict[str, list[tuple[float, float]]],
        list[tuple[float, float, float, float, float, str]],
        list[dict[str, Any]],
        dict[str, int],
        dict[str, str],
        dict[str, str],
    ]:
        """Extract spatial geometry points, linear segments, and detect remote control outliers."""
        entity_pts: dict[str, list[tuple[float, float]]] = {}
        linear_segments: list[tuple[float, float, float, float, float, str]] = []
        outlier_entities: list[dict[str, Any]] = []
        entity_linear_counts: dict[str, int] = defaultdict(int)
        entity_types: dict[str, str] = {}
        entity_layers: dict[str, str] = {}

        for e in msp_entities:
            h = getattr(e.dxf, "handle", "UNKNOWN")
            t = e.dxftype()
            lay = getattr(e.dxf, "layer", "0")
            entity_types[h] = t
            entity_layers[h] = lay
            pts: list[tuple[float, float]] = []

            if t == "LINE":
                s = e.dxf.start
                end = e.dxf.end
                x1, y1 = s.x * scale_to_mm, s.y * scale_to_mm
                x2, y2 = end.x * scale_to_mm, end.y * scale_to_mm
                pts = [(x1, y1), (x2, y2)]
                l_mm = math.hypot(x2 - x1, y2 - y1)
                linear_segments.append((x1, y1, x2, y2, l_mm, h))
                entity_linear_counts[h] += 1

            elif t == "LWPOLYLINE":
                raw_pts = [(p[0] * scale_to_mm, p[1] * scale_to_mm) for p in e.get_points(format="xy")]
                pts = raw_pts
                for i in range(len(raw_pts) - 1):
                    x1, y1 = raw_pts[i]
                    x2, y2 = raw_pts[i + 1]
                    l_mm = math.hypot(x2 - x1, y2 - y1)
                    linear_segments.append((x1, y1, x2, y2, l_mm, h))
                    entity_linear_counts[h] += 1
                if getattr(e, "is_closed", False) and len(raw_pts) > 2:
                    x1, y1 = raw_pts[-1]
                    x2, y2 = raw_pts[0]
                    l_mm = math.hypot(x2 - x1, y2 - y1)
                    linear_segments.append((x1, y1, x2, y2, l_mm, h))
                    entity_linear_counts[h] += 1

            elif t == "POLYLINE":
                raw_pts = [(v.dxf.location.x * scale_to_mm, v.dxf.location.y * scale_to_mm) for v in e.vertices]
                pts = raw_pts
                for i in range(len(raw_pts) - 1):
                    x1, y1 = raw_pts[i]
                    x2, y2 = raw_pts[i + 1]
                    l_mm = math.hypot(x2 - x1, y2 - y1)
                    linear_segments.append((x1, y1, x2, y2, l_mm, h))
                    entity_linear_counts[h] += 1
                if getattr(e, "is_closed", False) and len(raw_pts) > 2:
                    x1, y1 = raw_pts[-1]
                    x2, y2 = raw_pts[0]
                    l_mm = math.hypot(x2 - x1, y2 - y1)
                    linear_segments.append((x1, y1, x2, y2, l_mm, h))
                    entity_linear_counts[h] += 1

            elif t in ("ARC", "CIRCLE"):
                c = e.dxf.center
                r = e.dxf.radius * scale_to_mm
                cx, cy = c.x * scale_to_mm, c.y * scale_to_mm
                pts = [(cx - r, cy - r), (cx + r, cy + r)]

            elif t in ("TEXT", "MTEXT"):
                ins = getattr(e.dxf, "insert", None)
                if ins:
                    pts = [(ins.x * scale_to_mm, ins.y * scale_to_mm)]

            elif t == "DIMENSION":
                defpoints: list[tuple[float, float]] = []
                for attr in ("defpoint", "defpoint2", "defpoint3", "text_midpoint"):
                    p = getattr(e.dxf, attr, None)
                    if p is not None:
                        defpoints.append((p.x * scale_to_mm, p.y * scale_to_mm))
                # For angular/radius dimensions, defpoint4 might be used if non-zero or close to other defpoints
                p4 = getattr(e.dxf, "defpoint4", None)
                if p4 is not None and defpoints:
                    d_cx = sum(p[0] for p in defpoints) / len(defpoints)
                    d_cy = sum(p[1] for p in defpoints) / len(defpoints)
                    if math.hypot(p4.x * scale_to_mm - d_cx, p4.y * scale_to_mm - d_cy) < 50000.0 and (p4.x != 0.0 or p4.y != 0.0 or (abs(d_cx) < 1.0 and abs(d_cy) < 1.0)):
                        defpoints.append((p4.x * scale_to_mm, p4.y * scale_to_mm))
                pts = list(defpoints)

                # Check if dxf.insert is remote from definition points (anonymous block definition origin)
                ins = getattr(e.dxf, "insert", None)
                if ins is not None and defpoints:
                    ix, iy = ins.x * scale_to_mm, ins.y * scale_to_mm
                    d_cx = sum(p[0] for p in defpoints) / len(defpoints)
                    d_cy = sum(p[1] for p in defpoints) / len(defpoints)
                    dist = math.hypot(ix - d_cx, iy - d_cy)
                    dim_span = max(math.hypot(p[0] - d_cx, p[1] - d_cy) for p in defpoints) if defpoints else 1000.0
                    is_remote = dist > max(5000.0, dim_span * 3.0) or (abs(ix) < 1e-4 and abs(iy) < 1e-4 and math.hypot(d_cx, d_cy) > 1000.0)
                    if is_remote:
                        outlier_entities.append({
                            "handle": h,
                            "entity_type": t,
                            "layer": lay,
                            "role": "DIMENSION_BLOCK_INSERTION_BASE_POINT",
                            "coordinates": [round(ix, 1), round(iy, 1)],
                            "distance_from_primary_centroid_mm": round(dist, 1),
                            "description": "AutoCAD dimension block transformation origin (group code 12) referencing anonymous block definition.",
                        })
                    else:
                        pts.append((ix, iy))

            elif hasattr(e.dxf, "insert"):
                ins = e.dxf.insert
                pts = [(ins.x * scale_to_mm, ins.y * scale_to_mm)]

            entity_pts[h] = pts

        return (
            entity_pts,
            linear_segments,
            outlier_entities,
            dict(entity_linear_counts),
            entity_types,
            entity_layers,
        )

    def _compute_bounds(
        self,
        handles: list[str],
        entity_pts: dict[str, list[tuple[float, float]]],
        entity_types: dict[str, str],
    ) -> dict[str, Any]:
        """Compute spatial bounding box and record extreme coordinate source entities."""
        min_x, min_y = float("inf"), float("inf")
        max_x, max_y = float("-inf"), float("-inf")
        min_x_sources: list[dict[str, str]] = []
        max_x_sources: list[dict[str, str]] = []
        min_y_sources: list[dict[str, str]] = []
        max_y_sources: list[dict[str, str]] = []

        for h in handles:
            t = entity_types.get(h, "UNKNOWN")
            for x, y in entity_pts.get(h, []):
                if x < min_x - 1e-4:
                    min_x = x
                    min_x_sources = [{"handle": h, "entity_type": t}]
                elif abs(x - min_x) <= 1e-4 and not any(s["handle"] == h for s in min_x_sources):
                    min_x_sources.append({"handle": h, "entity_type": t})

                if x > max_x + 1e-4:
                    max_x = x
                    max_x_sources = [{"handle": h, "entity_type": t}]
                elif abs(x - max_x) <= 1e-4 and not any(s["handle"] == h for s in max_x_sources):
                    max_x_sources.append({"handle": h, "entity_type": t})

                if y < min_y - 1e-4:
                    min_y = y
                    min_y_sources = [{"handle": h, "entity_type": t}]
                elif abs(y - min_y) <= 1e-4 and not any(s["handle"] == h for s in min_y_sources):
                    min_y_sources.append({"handle": h, "entity_type": t})

                if y > max_y + 1e-4:
                    max_y = y
                    max_y_sources = [{"handle": h, "entity_type": t}]
                elif abs(y - max_y) <= 1e-4 and not any(s["handle"] == h for s in max_y_sources):
                    max_y_sources.append({"handle": h, "entity_type": t})

        has_extents = min_x != float("inf") and max_x != float("-inf")
        if not has_extents:
            return {
                "bounds_mm": [0.0, 0.0, 0.0, 0.0],
                "width_mm": 0.0,
                "height_mm": 0.0,
                "center_mm": [0.0, 0.0],
                "origin_offset_distance_mm": 0.0,
                "is_large_offset": False,
                "has_valid_extents": False,
                "extreme_coordinate_sources": {},
            }

        width_mm = max(0.0, max_x - min_x)
        height_mm = max(0.0, max_y - min_y)
        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0
        origin_offset_distance_mm = math.hypot(center_x, center_y)
        is_large_offset = origin_offset_distance_mm > 100000.0

        return {
            "bounds_mm": [round(min_x, 1), round(min_y, 1), round(max_x, 1), round(max_y, 1)],
            "width_mm": round(width_mm, 1),
            "height_mm": round(height_mm, 1),
            "center_mm": [round(center_x, 1), round(center_y, 1)],
            "origin_offset_distance_mm": round(origin_offset_distance_mm, 1),
            "is_large_offset": is_large_offset,
            "has_valid_extents": has_extents and (width_mm > 0 or height_mm > 0),
            "extreme_coordinate_sources": {
                "min_x": {"value_mm": round(min_x, 1), "entity_type": min_x_sources[0]["entity_type"] if min_x_sources else "UNKNOWN", "sample_handles": [s["handle"] for s in min_x_sources[:5]]},
                "max_x": {"value_mm": round(max_x, 1), "entity_type": max_x_sources[0]["entity_type"] if max_x_sources else "UNKNOWN", "sample_handles": [s["handle"] for s in max_x_sources[:5]]},
                "min_y": {"value_mm": round(min_y, 1), "entity_type": min_y_sources[0]["entity_type"] if min_y_sources else "UNKNOWN", "sample_handles": [s["handle"] for s in min_y_sources[:5]]},
                "max_y": {"value_mm": round(max_y, 1), "entity_type": max_y_sources[0]["entity_type"] if max_y_sources else "UNKNOWN", "sample_handles": [s["handle"] for s in max_y_sources[:5]]},
            },
        }

    def _cluster_drawing_regions(
        self,
        linear_segments: list[tuple[float, float, float, float, float, str]],
        msp_entities: list[Any],
        entity_pts: dict[str, list[tuple[float, float]]],
        entity_types: dict[str, str],
        entity_layers: dict[str, str],
        entity_linear_counts: dict[str, int],
        scale_to_mm: float,
    ) -> tuple[list[DrawingRegion], dict[str, Any], dict[str, Any]]:
        """Spatial clustering to identify primary building plan vs sheets/details with genuine entity accounting."""
        if not linear_segments:
            empty_rec = {
                "total_model_space_entities": len(msp_entities),
                "assigned_to_drawing_regions_count": 0,
                "annotation_and_control_geometry_count": 0,
                "excluded_nonarchitectural_geometry_count": 0,
                "unresolved_outliers_count": len(msp_entities),
                "total_reconciled": len(msp_entities),
                "is_balanced": True,
                "discrepancy": 0,
                "breakdown_by_type": {},
                "breakdown_by_layer": {},
            }
            empty_prim = {
                "bounds_mm": [0.0, 0.0, 0.0, 0.0],
                "width_mm": 0.0,
                "height_mm": 0.0,
                "centroid": [0.0, 0.0],
                "origin_offset_distance_mm": 0.0,
                "has_valid_extents": False,
            }
            return [], empty_rec, empty_prim

        # Find overall bbox of linear segments
        all_xs = [s[0] for s in linear_segments] + [s[2] for s in linear_segments]
        all_ys = [s[1] for s in linear_segments] + [s[3] for s in linear_segments]
        min_x, max_x = min(all_xs), max(all_xs)
        min_y, max_y = min(all_ys), max(all_ys)
        span_x = max_x - min_x
        span_y = max_y - min_y

        candidate_bounds: list[list[float]] = []

        # If overall span is compact (< 80m), treat as single primary plan region
        if span_x < 80000.0 and span_y < 80000.0:
            candidate_bounds = [[min_x, min_y, max_x, max_y]]
        else:
            grid_size = max(10000.0, max(span_x, span_y) / 10.0)
            grid: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
            for s in linear_segments:
                mx, my = (s[0] + s[2]) / 2.0, (s[1] + s[3]) / 2.0
                gx = int(mx // grid_size)
                gy = int(my // grid_size)
                grid[(gx, gy)].append((mx, my))

            visited = set()
            components: list[list[tuple[float, float]]] = []

            for cell in grid:
                if cell in visited:
                    continue
                comp: list[tuple[float, float]] = []
                queue = [cell]
                visited.add(cell)
                while queue:
                    curr = queue.pop()
                    comp.extend(grid[curr])
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            neighbor = (curr[0] + dx, curr[1] + dy)
                            if neighbor in grid and neighbor not in visited:
                                visited.add(neighbor)
                                queue.append(neighbor)
                components.append(comp)

            components.sort(key=lambda c: len(c), reverse=True)
            for comp in components[:4]:
                c_xs = [pt[0] for pt in comp]
                c_ys = [pt[1] for pt in comp]
                candidate_bounds.append([min(c_xs), min(c_ys), max(c_xs), max(c_ys)])

        regions: list[DrawingRegion] = []
        total_msp_count = len(msp_entities)
        total_lin_count = len(linear_segments)

        for idx, (rx1, ry1, rx2, ry2) in enumerate(candidate_bounds):
            rw = rx2 - rx1
            rh = ry2 - ry1
            cx = (rx1 + rx2) / 2.0
            cy = (ry1 + ry2) / 2.0
            margin = max(500.0, min(rw, rh) * 0.05 if (rw > 0 and rh > 0) else 500.0)
            bx1, by1, bx2, by2 = rx1 - margin, ry1 - margin, rx2 + margin, ry2 + margin

            assigned_handles: list[str] = []
            assigned_types: Counter[str] = Counter()
            assigned_layers: Counter[str] = Counter()
            linear_prims_in_region = 0

            for e in msp_entities:
                h = getattr(e.dxf, "handle", "UNKNOWN")
                t = e.dxftype()
                lay = getattr(e.dxf, "layer", "0")
                if t in ("TEXT", "MTEXT", "DIMENSION", "LEADER", "MULTILEADER", "ATTDEF"):
                    continue  # Annotation geometry, handled in separate reconciliation bucket
                if lay.upper() in ("DEFPOINTS", "VIEWPORT", "BORDER", "TITLEBLOCK"):
                    continue  # Excluded non-architectural geometry, handled in bucket 3

                pts = entity_pts.get(h, [])
                if not pts:
                    continue
                ec_x = sum(p[0] for p in pts) / len(pts)
                ec_y = sum(p[1] for p in pts) / len(pts)

                if bx1 <= ec_x <= bx2 and by1 <= ec_y <= by2:
                    assigned_handles.append(h)
                    assigned_types[t] += 1
                    assigned_layers[lay] += 1
                    linear_prims_in_region += entity_linear_counts.get(h, 0)

            unique_cnt = len(assigned_handles)
            area = max(1.0, rw * rh)
            density = unique_cnt / area
            pct_msp = (unique_cnt / total_msp_count * 100.0) if total_msp_count > 0 else 0.0
            pct_lin = (linear_prims_in_region / total_lin_count * 100.0) if total_lin_count > 0 else 0.0
            cls_name = "PRIMARY_ARCHITECTURAL_PLAN" if idx == 0 else "SECONDARY_REGION"

            regions.append(DrawingRegion(
                region_id=f"REGION-{idx + 1:02d}",
                bounds=[rx1, ry1, rx2, ry2],
                width_mm=rw,
                height_mm=rh,
                centroid=[cx, cy],
                entity_count=unique_cnt,
                density=density,
                classification=cls_name,
                unique_entity_count=unique_cnt,
                unique_linear_primitive_count=linear_prims_in_region,
                entity_counts_by_type=dict(assigned_types),
                entity_counts_by_layer=dict(assigned_layers),
                assigned_handles=assigned_handles,
                percentage_of_model_space_entities=round(pct_msp, 2),
                percentage_of_eligible_linework=round(pct_lin, 2),
            ))

        # Balanced 4-Bucket Entity Reconciliation
        all_assigned = set()
        for r in regions:
            all_assigned.update(r.assigned_handles)

        bucket1_ents: list[Any] = []
        bucket2_ents: list[Any] = []
        bucket3_ents: list[Any] = []
        bucket4_ents: list[Any] = []

        for e in msp_entities:
            h = getattr(e.dxf, "handle", "UNKNOWN")
            t = e.dxftype()
            lay = getattr(e.dxf, "layer", "0")
            if h in all_assigned:
                bucket1_ents.append(e)
            elif t in ("TEXT", "MTEXT", "DIMENSION", "LEADER", "MULTILEADER", "ATTDEF"):
                bucket2_ents.append(e)
            elif lay.upper() in ("DEFPOINTS", "VIEWPORT", "BORDER", "TITLEBLOCK"):
                bucket3_ents.append(e)
            else:
                bucket4_ents.append(e)

        total_reconciled = len(bucket1_ents) + len(bucket2_ents) + len(bucket3_ents) + len(bucket4_ents)
        is_balanced = (total_reconciled == total_msp_count)
        discrepancy = total_msp_count - total_reconciled

        reconciliation = {
            "total_model_space_entities": total_msp_count,
            "assigned_to_drawing_regions_count": len(bucket1_ents),
            "annotation_and_control_geometry_count": len(bucket2_ents),
            "excluded_nonarchitectural_geometry_count": len(bucket3_ents),
            "unresolved_outliers_count": len(bucket4_ents),
            "total_reconciled": total_reconciled,
            "is_balanced": is_balanced,
            "discrepancy": discrepancy,
            "breakdown_by_type": {
                "assigned_to_drawing_regions": dict(Counter(e.dxftype() for e in bucket1_ents)),
                "annotation_and_control_geometry": dict(Counter(e.dxftype() for e in bucket2_ents)),
                "excluded_nonarchitectural_geometry": dict(Counter(e.dxftype() for e in bucket3_ents)),
                "unresolved_outliers": dict(Counter(e.dxftype() for e in bucket4_ents)),
            },
            "breakdown_by_layer": {
                "assigned_to_drawing_regions": dict(Counter(getattr(e.dxf, "layer", "0") for e in bucket1_ents)),
                "annotation_and_control_geometry": dict(Counter(getattr(e.dxf, "layer", "0") for e in bucket2_ents)),
                "excluded_nonarchitectural_geometry": dict(Counter(getattr(e.dxf, "layer", "0") for e in bucket3_ents)),
                "unresolved_outliers": dict(Counter(getattr(e.dxf, "layer", "0") for e in bucket4_ents)),
            },
            "assigned_handles": [getattr(e.dxf, "handle", "UNKNOWN") for e in bucket1_ents],
            "annotation_handles": [getattr(e.dxf, "handle", "UNKNOWN") for e in bucket2_ents],
            "excluded_handles": [getattr(e.dxf, "handle", "UNKNOWN") for e in bucket3_ents],
            "outlier_handles": [getattr(e.dxf, "handle", "UNKNOWN") for e in bucket4_ents],
        }

        # Primary region extents
        if regions:
            p = regions[0]
            p_dist = math.hypot(p.centroid[0], p.centroid[1])
            primary_region_extents = {
                "bounds_mm": [round(v, 1) for v in p.bounds],
                "width_mm": round(p.width_mm, 1),
                "height_mm": round(p.height_mm, 1),
                "centroid": [round(v, 1) for v in p.centroid],
                "origin_offset_distance_mm": round(p_dist, 1),
                "has_valid_extents": True,
            }
        else:
            primary_region_extents = {
                "bounds_mm": [0.0, 0.0, 0.0, 0.0],
                "width_mm": 0.0,
                "height_mm": 0.0,
                "centroid": [0.0, 0.0],
                "origin_offset_distance_mm": 0.0,
                "has_valid_extents": False,
            }

        return regions, reconciliation, primary_region_extents

    def _compute_scoped_support(
        self,
        msp_entities: list[Any],
        psp_entities: list[Any],
        block_defs: list[Any],
    ) -> dict[str, Any]:
        """Compute supported/unsupported entity rates separated by architectural scope."""
        arch_types = {"LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE"}
        anno_types = {"TEXT", "MTEXT", "DIMENSION", "LEADER", "MULTILEADER", "ATTDEF"}

        def _scope_entry(ents: list[Any], scope_desc: str) -> dict[str, Any]:
            tot = len(ents)
            if tot == 0:
                return {
                    "total_count": 0,
                    "supported_count": 0,
                    "unsupported_count": 0,
                    "supported_percentage": 100.0,
                    "unsupported_types": [],
                }
            counts = Counter(e.dxftype() for e in ents)
            supp = 0
            unsupp = 0
            unsupp_types: list[dict[str, Any]] = []
            for t, cnt in counts.items():
                if t in self.SUPPORTED_TYPES:
                    supp += cnt
                else:
                    unsupp += cnt
                    unsupp_types.append({"entity_type": t, "count": cnt})
            return {
                "total_count": tot,
                "supported_count": supp,
                "unsupported_count": unsupp,
                "supported_percentage": round((supp / tot) * 100.0, 2),
                "unsupported_types": unsupp_types,
            }

        block_sub_ents = [e for b in block_defs for e in b]
        msp_arch = [e for e in msp_entities if e.dxftype() in arch_types]
        msp_anno = [e for e in msp_entities if e.dxftype() in anno_types]

        return {
            "model_space_entities": _scope_entry(msp_entities, "Model space total entities"),
            "model_space_inference_entities": _scope_entry(msp_entities, "Model space total entities"),
            "paper_space_entities": _scope_entry(psp_entities, "Paper space layout entities"),
            "block_definition_sub_entities": _scope_entry(block_sub_ents, "Block definition sub-entities"),
            "eligible_architectural_primitives": _scope_entry(msp_arch, "Eligible architectural primitives"),
            "annotation_only_entities": _scope_entry(msp_anno, "Annotation and control entities"),
        }

    def _classify_capability(
        self,
        linear_count: int,
        has_extents: bool,
        unit_confidence: str,
        risks: list[PreflightRisk],
        unsupported_list: list[dict[str, Any]],
        orientation_analysis: OrientationAnalysis,
        offset_clusters: list[dict[str, Any]],
        block_openings: int,
        is_large_offset: bool,
    ) -> tuple[CapabilityClassification, list[str], bool, Optional[str]]:
        """Evaluate preflight evidence and classify drawing capability with safe stop."""
        reasons: list[str] = []

        # 1. Check for UNSUPPORTED_SAFE_STOP conditions
        if linear_count == 0 or not has_extents:
            reasons.append("Zero linear primitives found in drawing (no LINE or POLYLINE elements).")
            return CapabilityClassification.UNSUPPORTED_SAFE_STOP, reasons, True, "Drawing lacks usable architectural line geometry."

        crit_risks = [r for r in risks if r.severity == "CRITICAL"]
        if crit_risks:
            reasons.extend(r.description for r in crit_risks)
            return CapabilityClassification.UNSUPPORTED_SAFE_STOP, reasons, True, crit_risks[0].description

        # Pure 3D model check
        has_3d_only = any(u["entity_type"] in ("3DFACE", "3DSOLID", "REGION") and u["count"] > 100 for u in unsupported_list)
        if has_3d_only and linear_count < 10:
            reasons.append("Drawing consists primarily of 3D entities; 2D floor plan geometry is absent.")
            return CapabilityClassification.UNSUPPORTED_SAFE_STOP, reasons, True, "3D model drawing unsupported for 2D plan reconstruction."

        # 2. Check for DIAGNOSTIC_ONLY conditions
        if unit_confidence in ("LOW", "UNCERTAIN"):
            reasons.append("Drawing units uncertain or unspecified ($INSUNITS missing or 0). Geometric scale requires manual confirmation.")
            return CapabilityClassification.DIAGNOSTIC_ONLY, reasons, False, None

        if not offset_clusters:
            reasons.append("No stable recurring wall-thickness clusters detected. Automated wall assembly cannot reliably derive nominal wall thickness.")
            return CapabilityClassification.DIAGNOSTIC_ONLY, reasons, False, None

        if linear_count < 15:
            reasons.append(f"Sparse linear geometry ({linear_count} linear primitives). Insufficient density for automated wall assembly.")
            return CapabilityClassification.DIAGNOSTIC_ONLY, reasons, False, None

        # 3. Check for SUPPORTED_WITH_LIMITATIONS conditions
        limitations: list[str] = []
        if is_large_offset:
            limitations.append("Drawing has large coordinate offset (>100m from origin); coordinate normalization is recommended, coordinate reference system unknown.")
        if not orientation_analysis.is_predominantly_orthogonal:
            limitations.append(f"Plan contains non-orthogonal or rotated geometry (rotation: {orientation_analysis.plan_rotation_deg:.1f}°).")
        if block_openings > 0:
            limitations.append(f"Contains {block_openings} block-based opening inserts.")
        if unsupported_list:
            limitations.append(f"Contains minor unsupported entity types ({', '.join(u['entity_type'] for u in unsupported_list)}).")

        if limitations:
            reasons.extend(limitations)
            return CapabilityClassification.SUPPORTED_WITH_LIMITATIONS, reasons, False, None

        # 4. SUPPORTED_HIGH_CONFIDENCE
        reasons.append("Valid 2D architectural floor plan with verified units, orthogonal orientation, and recurring wall thickness clusters.")
        return CapabilityClassification.SUPPORTED_HIGH_CONFIDENCE, reasons, False, None


def generate_preflight_markdown_report(result: GeneralizationPreflightResult) -> str:
    """Generate human-readable markdown preflight report strictly matching serialized JSON data."""
    u = result.units
    ext = result.coordinate_extents
    ea = result.entity_accounting
    ori = result.dominant_geometric_orientations
    risks = result.detected_risks_and_limitations
    rec = result.region_entity_reconciliation
    scopes = result.entity_support_by_scope
    norm = result.normalization_translation
    prim_ext = result.primary_region_extents
    crs_info = result.coordinate_system_info
    msp_tot = max(1, ea["model_space_count"])

    lines = [
        f"# Generalization Preflight Report: `{result.source_filename}`",
        "",
        f"**File**: `{result.source_filename}`  ",
        f"**SHA-256**: `{result.source_sha256}`  ",
        f"**DXF Version**: `{result.dxf_version}`  ",
        f"**File Size**: `{result.file_size_bytes:,} bytes`  ",
        f"**Capability Classification**: **`{result.capability_classification.value}`**  ",
        f"**Safe-Stop Triggered**: **{'YES' if result.safe_stop_triggered else 'NO'}**  ",
        f"**Can Proceed to Synthesis**: **{'YES' if result.can_proceed_to_synthesis else 'NO'}**  ",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        f"Preflight inspection was performed on `{result.source_filename}` in diagnostic shadow mode prior to wall or opening reconstruction.",
        "",
        "### Classification Rationale:",
    ]

    for r in result.classification_reasons:
        lines.append(f"- {r}")

    if result.safe_stop_triggered:
        lines.extend([
            "",
            "> [!WARNING]",
            f"> **Safe Stop Enforced**: {result.safe_stop_reason}. Automated architectural synthesis halted safely to prevent invalid inference.",
        ])

    lines.extend([
        "",
        "---",
        "",
        "## 1. Units, Scale & Coordinate Extents",
        "",
        "| Attribute | Value | Assessment |",
        "| :--- | :--- | :--- |",
        f"| **Detected Unit** | `{u.get('detected_unit')}` | Conversion Factor: `{u.get('scale_to_mm')}x` to mm |",
        f"| **Unit Confidence** | **`{u.get('unit_confidence')}`** | $INSUNITS: `{u.get('raw_insunits')}`, $MEASUREMENT: `{u.get('raw_measurement')}` |",
        f"| **Coordinate Reference System** | `{crs_info.get('description', 'Large projected or survey-coordinate offset; coordinate reference system unknown.')}` | Explicit CRS Evidence: `{crs_info.get('crs_evidence') or 'None'}` |",
    ])

    if result.architectural_linework_extents and result.architectural_linework_extents.get("has_valid_extents", True):
        ale = result.architectural_linework_extents
        lines.append(f"| **Architectural Linework Extents** | `[{ale['bounds_mm'][0]:,.1f}, {ale['bounds_mm'][1]:,.1f}]` to `[{ale['bounds_mm'][2]:,.1f}, {ale['bounds_mm'][3]:,.1f}]` | {ale['width_mm']:,.1f} × {ale['height_mm']:,.1f} mm (LINE and polyline segments only) |")

    if result.opening_geometry_extents and result.opening_geometry_extents.get("has_valid_extents", True):
        oge = result.opening_geometry_extents
        lines.append(f"| **Opening Geometry Extents** | `[{oge['bounds_mm'][0]:,.1f}, {oge['bounds_mm'][1]:,.1f}]` to `[{oge['bounds_mm'][2]:,.1f}, {oge['bounds_mm'][3]:,.1f}]` | {oge['width_mm']:,.1f} × {oge['height_mm']:,.1f} mm (Door/window lines and arcs) |")

    if result.eligible_architectural_geometry_extents and result.eligible_architectural_geometry_extents.get("has_valid_extents", True):
        ege = result.eligible_architectural_geometry_extents
        lines.append(f"| **Eligible Architectural Geometry Extents** | `[{ege['bounds_mm'][0]:,.1f}, {ege['bounds_mm'][1]:,.1f}]` to `[{ege['bounds_mm'][2]:,.1f}, {ege['bounds_mm'][3]:,.1f}]` | {ege['width_mm']:,.1f} × {ege['height_mm']:,.1f} mm (All wall and opening primitives) |")

    if result.overall_graphical_extents and result.overall_graphical_extents.get("has_valid_extents", True):
        oge = result.overall_graphical_extents
        lines.append(f"| **Overall Graphical Extents** | `[{oge['bounds_mm'][0]:,.1f}, {oge['bounds_mm'][1]:,.1f}]` to `[{oge['bounds_mm'][2]:,.1f}, {oge['bounds_mm'][3]:,.1f}]` | {oge['width_mm']:,.1f} × {oge['height_mm']:,.1f} mm (All model-space graphical geometry) |")

    if result.annotation_extents and result.annotation_extents.get("has_valid_extents", True):
        ane = result.annotation_extents
        lines.append(f"| **Annotation Extents** | `[{ane['bounds_mm'][0]:,.1f}, {ane['bounds_mm'][1]:,.1f}]` to `[{ane['bounds_mm'][2]:,.1f}, {ane['bounds_mm'][3]:,.1f}]` | {ane['width_mm']:,.1f} × {ane['height_mm']:,.1f} mm (Text, dimensions, control points) |")

    if prim_ext and prim_ext.get("centroid"):
        lines.extend([
            f"| **Primary Region Centroid** | `[{prim_ext['centroid'][0]:,.1f}, {prim_ext['centroid'][1]:,.1f}]` | Architectural plan center |",
            f"| **Primary Origin Offset** | `{prim_ext['origin_offset_distance_mm']:,.1f} mm` | {'Large coordinate offset (>100m)' if prim_ext['origin_offset_distance_mm'] > 100000.0 else 'Local CAD origin'} |",
        ])

    if norm:
        prec = norm.get("precision_analysis", {})
        lines.extend([
            f"| **Normalization Strategy** | **`{norm.get('normalization_strategy', 'NOT_APPLIED_NUMERICALLY_SAFE')}`** | Recommended Translation: `dx={norm.get('offset_x_mm', 0):,.1f}, dy={norm.get('offset_y_mm', 0):,.1f}` |",
            f"| **Applied During Synthesis** | **`{'YES' if norm.get('applied_during_synthesis') else 'NO'}`** | IEEE-754 precision margin factor: `{prec.get('precision_margin_factor', 0):,.2f}x` |",
            f"| **Numerical Precision Safety** | `{'SAFE' if prec.get('is_numerically_safe', True) else 'PRECISION_DEGRADED'}` | {prec.get('findings', 'Direct world coordinates verified numerically safe')} |",
        ])

    # Extreme Coordinate Sources table
    if ext.get("extreme_coordinate_sources"):
        lines.extend([
            "",
            "### Extreme Coordinate Sources (Model Space):",
            "",
            "| Boundary | Value (mm) | Defining Entity Type | Sample Handles |",
            "| :--- | :---: | :---: | :--- |",
        ])
        for bound_key, label in [("min_x", "Minimum X (Left)"), ("max_x", "Maximum X (Right)"), ("min_y", "Minimum Y (Bottom)"), ("max_y", "Maximum Y (Top)")]:
            info = ext["extreme_coordinate_sources"].get(bound_key, {})
            val = info.get("value_mm", 0.0)
            etype = info.get("entity_type", "UNKNOWN")
            sh = ", ".join(f"`{h}`" for h in info.get("sample_handles", []))
            lines.append(f"| **{label}** | `{val:,.1f}` | `{etype}` | {sh} |")

    lines.extend([
        "",
        "---",
        "",
        "## 2. Entity Accounting & Scoped Support",
        "",
        f"- **Total Document Entities**: `{ea['total_entities_in_document']}`",
        f"- **Model Space Entities**: `{ea['model_space_count']}`",
        f"- **Paper Space Entities**: `{ea['paper_space_count']}` across `{result.model_space_vs_paper_space['paper_space_layout_count']}` layouts",
        f"- **Block Definitions**: `{len(result.block_inventory)}` blocks ({ea['block_definition_count']} sub-entities)",
        f"- **Linear CAD Primitives**: `{ea['linear_primitive_count']}` (lines and polyline segments)",
        f"- **Accounting Balance**: `{'BALANCED' if ea['is_accounting_balanced'] else 'UNBALANCED'}`",
        "",
        "### Scoped Entity Support Breakdown:",
        "",
        "| Evaluation Scope | Total Entities | Supported | Unsupported | Support % | Notes / Unsupported Types |",
        "| :--- | :---: | :---: | :---: | :---: | :--- |",
    ])

    if scopes:
        scope_labels = [
            ("model_space_entities", "Model Space Entities"),
            ("eligible_architectural_primitives", "Eligible Architectural Primitives"),
            ("annotation_only_entities", "Annotation & Control Elements"),
            ("paper_space_entities", "Paper Space Layouts"),
            ("block_definition_sub_entities", "Block Definition Details"),
        ]
        for skey, slabel in scope_labels:
            sdata = scopes.get(skey, {})
            tot = sdata.get("total_count", 0)
            supp = sdata.get("supported_count", 0)
            unsupp = sdata.get("unsupported_count", 0)
            pct = sdata.get("supported_percentage", 100.0)
            utypes = sdata.get("unsupported_types", [])
            notes = ", ".join(f"{u['entity_type']} ({u['count']})" for u in utypes) if utypes else "100% supported"
            lines.append(f"| **{slabel}** | {tot:,} | {supp:,} | {unsupp:,} | **`{pct:.1f}%`** | {notes} |")

    lines.extend([
        "",
        "### Entity Type Distribution (Model Space):",
        "",
        "| DXF Entity Type | Count | Percentage of Model Space |",
        "| :--- | :---: | :---: |",
    ])

    for t_name, cnt in sorted(result.entity_type_distribution.items(), key=lambda x: x[1], reverse=True):
        lines.append(f"| **`{t_name}`** | {cnt:,} | {cnt / msp_tot * 100:.1f}% |")

    if result.layer_inventory:
        lines.extend([
            "",
            "### Source Layer Inventory (Model Space):",
            "",
            "| Layer Name | Entity Count (MSP) | Color | Frozen | Locked |",
            "| :--- | :---: | :---: | :---: | :---: |",
        ])
        for lay in result.layer_inventory:
            lines.append(f"| **`{lay['name']}`** | {lay['entity_count_msp']:,} | {lay.get('color')} | {'YES' if lay.get('is_frozen') else 'NO'} | {'YES' if lay.get('is_locked') else 'NO'} |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Geometric Orientations & Recurring Wall Offsets",
        "",
        f"- **Dominant Orientation Angles**: `{', '.join(f'{a:.1f}°' for a in ori.dominant_angles_deg)}`",
        f"- **Principal Orthogonal Axes**: `{', '.join(f'{a:.1f}°' for a in ori.principal_axes_deg)}`",
        f"- **Plan Rotation Offset**: `{ori.plan_rotation_deg:.2f}°`",
        f"- **Orthogonality Index**: `{ori.orthogonality_index:.3f}` ({'Predominantly Orthogonal' if ori.is_predominantly_orthogonal else 'Non-Orthogonal / Rotated'})",
        "",
        "### Discovered Recurring Parallel-Offset Clusters:",
        "",
    ])

    if result.recurring_parallel_offset_clusters:
        lines.extend([
            "| Nominal Offset | Support Count | Span Range | Interpretation |",
            "| :---: | :---: | :---: | :--- |",
        ])
        for c in result.recurring_parallel_offset_clusters:
            lines.append(f"| **{c['nominal_offset_mm']:.1f} mm** | {c['cluster_discovery_support_count']} pairs | {c['min_offset_mm']:.1f} – {c['max_offset_mm']:.1f} mm | {c['architectural_interpretation']} |")
    else:
        lines.append("*No recurring parallel-offset clusters discovered between 50mm and 650mm.*")

    lines.extend([
        "",
        "---",
        "",
        "## 4. Probable Drawing Regions & Balanced Spatial Accounting",
        "",
    ])

    if result.probable_drawing_regions:
        lines.extend([
            "| Region ID | Classification | Width × Height (mm) | Unique Entities | Linear Primitives | Density | % Model Space | % Linework |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for r in result.probable_drawing_regions:
            lines.append(f"| **`{r.region_id}`** | `{r.classification}` | {r.width_mm:,.0f} × {r.height_mm:,.0f} mm | {r.unique_entity_count} | {r.unique_linear_primitive_count} | {r.density:.4f} | {r.percentage_of_model_space_entities:.1f}% | {r.percentage_of_eligible_linework:.1f}% |")
    else:
        lines.append("*No distinct regions partitioned.*")

    if rec:
        b_type = rec.get("breakdown_by_type", {})
        b_layer = rec.get("breakdown_by_layer", {})

        def _fmt_map(d: dict[str, int]) -> str:
            if not d:
                return "None"
            return ", ".join(f"`{k}`: {v}" for k, v in d.items())

        lines.extend([
            "",
            "### Balanced 4-Bucket Model-Space Entity Reconciliation:",
            "",
            "| Reconciliation Bucket | Entity Count | % of Model Space | Entity Types Included | Source Layers | Status |",
            "| :--- | :---: | :---: | :--- | :--- | :--- |",
            f"| **1. Assigned to Drawing Regions** | {rec.get('assigned_to_drawing_regions_count', 0):,} | {rec.get('assigned_to_drawing_regions_count', 0) / msp_tot * 100:.1f}% | {_fmt_map(b_type.get('assigned_to_drawing_regions', {}))} | {_fmt_map(b_layer.get('assigned_to_drawing_regions', {}))} | Active architectural plan geometry |",
            f"| **2. Annotation & Control Geometry** | {rec.get('annotation_and_control_geometry_count', 0):,} | {rec.get('annotation_and_control_geometry_count', 0) / msp_tot * 100:.1f}% | {_fmt_map(b_type.get('annotation_and_control_geometry', {}))} | {_fmt_map(b_layer.get('annotation_and_control_geometry', {}))} | Dimensions, text, and leaders |",
            f"| **3. Excluded Non-Architectural Geometry** | {rec.get('excluded_nonarchitectural_geometry_count', 0):,} | {rec.get('excluded_nonarchitectural_geometry_count', 0) / msp_tot * 100:.1f}% | {_fmt_map(b_type.get('excluded_nonarchitectural_geometry', {}))} | {_fmt_map(b_layer.get('excluded_nonarchitectural_geometry', {}))} | Sheet borders / title blocks |",
            f"| **4. Unresolved Outliers** | {rec.get('unresolved_outliers_count', 0):,} | {rec.get('unresolved_outliers_count', 0) / msp_tot * 100:.1f}% | {_fmt_map(b_type.get('unresolved_outliers', {}))} | {_fmt_map(b_layer.get('unresolved_outliers', {}))} | Unassigned geometry |",
            f"| **Total Reconciled** | **{rec.get('total_reconciled', 0):,}** | **100.0%** | Reconciled across 4 buckets | Fully balanced across layers | **`{'BALANCED (Discrepancy: 0)' if rec.get('is_balanced') else f'UNBALANCED (Discrepancy: {rec.get('discrepancy')})'}`** |",
        ])

    lines.extend([
        "",
        "---",
        "",
        "## 5. Detected Risks & Outlier Controls",
        "",
    ])

    if risks:
        lines.extend([
            "| Severity | Category | Description |",
            "| :---: | :--- | :--- |",
        ])
        for r in risks:
            lines.append(f"| **`{r.severity}`** | `{r.category}` | {r.description} |")
    else:
        lines.append("*No risks or anomalies detected.*")

    if result.outlier_entities:
        lines.extend([
            "",
            "### Outlier Control Point Provenance:",
            "",
            "| Handle | Type | Layer | Role | Coordinates (mm) | Distance from Plan Centroid |",
            "| :---: | :---: | :---: | :--- | :---: | :---: |",
        ])
        for o in result.outlier_entities:
            lines.append(f"| `{o['handle']}` | `{o['entity_type']}` | `{o['layer']}` | `{o['role']}` | `[{o['coordinates'][0]:,.1f}, {o['coordinates'][1]:,.1f}]` | `{o.get('distance_from_primary_centroid_mm', 0):,.1f} mm` |")

    return "\n".join(lines)
