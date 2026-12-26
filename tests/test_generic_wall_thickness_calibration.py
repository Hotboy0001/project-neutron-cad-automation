"""Generic tests for evidence-based wall-thickness calibration and typed completion-contract closure (Phase 1.5E3D2R1).

Validates:
1. Deterministic evidence ranking across all positive clusters without hard 75mm / 150mm cutoffs.
2. Legitimate thin wall (< 75mm) corroborated by strong wall evidence wins over thicker detail clusters.
3. Weak thick cluster in preferred size band cannot outrank strongly corroborated thin wall cluster.
4. Thick detail/spatial offsets and frame/mullion offsets fail closed on independent evidence.
5. Typed machine-readable completion blockers & explicit completion_eligibility (no free-text keyword gating).
6. DEGRADED calibration cannot bypass gating via benign keyword-free text.
7. Sparse, noise-only, annotation-only, ambiguous conflicting, and unverified-unit cases fail closed.
8. Unified fail-closed contract across calibration, BracketingTolerances, and WallNetworkCompleter (no fallback broadening).
9. Unit scale independence (inches vs mm) and v1.0/v1.1 serialization backward compatibility.
"""

from pathlib import Path
import json
import pytest

from cad_automation.units import DrawingUnit, UnitInfo, resolve_drawing_units
from cad_automation.parser.dxf_parser import ParsedDXF
from cad_automation.generalization.calibration import (
    CalibrationBlockerCode,
    CompletionEligibility,
    DrawingCalibration,
    ThicknessBand,
    UnresolvedCalibrationError,
    calibrate_drawing,
)
from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    WallNetworkCompleter,
)


def test_dominant_sub_150mm_wall_band_calibrated():
    """Verify a dominant well-supported sub-150mm wall band resolves as primary wall band."""
    clusters = [
        {
            "nominal_offset_mm": 112.5,
            "cluster_discovery_support_count": 55,
            "min_offset_mm": 105.0,
            "max_offset_mm": 120.0,
            "assigned_candidate_count": 60,
            "candidate_counts_by_band": {"HIGH": 15, "MEDIUM": 20, "LOW": 25},
            "architectural_interpretation": "Candidate Wall Offset (~113mm)",
        },
        {
            "nominal_offset_mm": 50.0,
            "cluster_discovery_support_count": 25,
            "min_offset_mm": 48.0,
            "max_offset_mm": 52.0,
            "assigned_candidate_count": 30,
            "candidate_counts_by_band": {"LOW": 30},
            "architectural_interpretation": "Candidate Frame Offset (~50mm)",
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing(
        file_path="synthetic_plan.dxf",
        source_sha256="1" * 64,
        unit_info=unit_info,
        offset_clusters=clusters,
    )

    assert calib.is_thickness_resolved is True
    assert calib.calibration_status == "CALIBRATED"
    assert calib.completion_eligibility == CompletionEligibility.ELIGIBLE.value
    assert calib.is_completion_eligible is True
    assert calib.blocking_codes == []
    assert calib.default_wall_thickness_mm == 112.5
    assert calib.primary_wall_band is not None
    assert calib.primary_wall_band.band_id == "112_PRIMARY"
    assert "Single-Leaf Masonry / Partition Dominant" in calib.primary_wall_band.interpretation
    assert len(calib.scored_cluster_ledger) == 2
    assert calib.scored_cluster_ledger[0]["disposition"] == "SELECTED_PRIMARY"
    assert calib.scored_cluster_ledger[1]["disposition"] == "REJECTED_AS_DETAIL"

    calib.validate_completion_contract()
    tols = BracketingTolerances.from_calibration(calib)
    assert tols.default_wall_thickness_mm == 112.5


def test_normal_structural_wall_band_unchanged():
    """Verify normal structural 225/230mm primary band maintains exact unchanged behavior."""
    clusters = [
        {
            "nominal_offset_mm": 230.0,
            "cluster_discovery_support_count": 60,
            "min_offset_mm": 220.0,
            "max_offset_mm": 240.0,
            "assigned_candidate_count": 70,
            "candidate_counts_by_band": {"HIGH": 25, "MEDIUM": 20, "LOW": 25},
            "architectural_interpretation": "Primary wall separation",
        },
        {
            "nominal_offset_mm": 115.0,
            "cluster_discovery_support_count": 35,
            "min_offset_mm": 110.0,
            "max_offset_mm": 120.0,
            "assigned_candidate_count": 40,
            "candidate_counts_by_band": {"MEDIUM": 10, "LOW": 30},
            "architectural_interpretation": "Partition wall separation",
        },
        {
            "nominal_offset_mm": 50.0,
            "cluster_discovery_support_count": 20,
            "min_offset_mm": 48.0,
            "max_offset_mm": 52.0,
            "assigned_candidate_count": 25,
            "candidate_counts_by_band": {"LOW": 25},
            "architectural_interpretation": "Frame offset",
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing(
        file_path="synthetic_structural.dxf",
        source_sha256="2" * 64,
        unit_info=unit_info,
        offset_clusters=clusters,
    )

    assert calib.is_thickness_resolved is True
    assert calib.calibration_status == "CALIBRATED"
    assert calib.default_wall_thickness_mm == 230.0
    assert calib.primary_wall_band is not None
    assert calib.primary_wall_band.band_id == "230_PRIMARY"
    assert "Primary Structural Wall Band" in calib.primary_wall_band.interpretation
    assert len(calib.partition_wall_bands) == 1
    assert calib.partition_wall_bands[0].band_id == "115_PARTITION"

    calib.validate_completion_contract()
    tols = BracketingTolerances.from_calibration(calib)
    assert tols.default_wall_thickness_mm == 230.0


def test_multiple_credible_wall_bands():
    """Verify multiple wall bands are preserved distinctly without collision."""
    clusters = [
        {"nominal_offset_mm": 300.0, "cluster_discovery_support_count": 45},
        {"nominal_offset_mm": 200.0, "cluster_discovery_support_count": 35},
        {"nominal_offset_mm": 100.0, "cluster_discovery_support_count": 25},
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing(
        file_path="synthetic_multi.dxf",
        source_sha256="3" * 64,
        unit_info=unit_info,
        offset_clusters=clusters,
    )

    assert calib.is_thickness_resolved is True
    assert calib.primary_wall_band.nominal_mm == 300.0
    assert calib.primary_wall_band.band_id == "300_PRIMARY"
    band_ids = {b.band_id for b in calib.thickness_bands}
    assert {"300_PRIMARY", "200_SECONDARY", "100_PARTITION"}.issubset(band_ids)


def test_sub_75mm_legitimate_thin_wall_wins_over_thicker_detail_cluster():
    """Verify a genuine sub-75mm thin wall wins on strong evidence while a thicker detail cluster loses."""
    clusters = [
        {
            "nominal_offset_mm": 64.0,
            "cluster_discovery_support_count": 40,
            "assigned_candidate_count": 35,
            "candidate_counts_by_band": {"HIGH": 18, "MEDIUM": 12, "LOW": 5},
            "mean_length_mm": 1800.0,
            "max_length_mm": 4200.0,
            "mean_span_ratio": 28.1,
            "architectural_interpretation": "Thin dry-lined partition offset",
        },
        {
            "nominal_offset_mm": 165.0,
            "cluster_discovery_support_count": 15,
            "assigned_candidate_count": 24,
            "candidate_counts_by_band": {"LOW": 24},
            "mean_length_mm": 180.0,
            "max_length_mm": 300.0,
            "mean_span_ratio": 1.1,
            "semantic_rejection_ratio": 1.0,
            "architectural_interpretation": "Casing / frame box detail",
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing(
        file_path="synthetic_sub75_wall.dxf",
        source_sha256="A" * 64,
        unit_info=unit_info,
        offset_clusters=clusters,
    )

    assert calib.is_thickness_resolved is True
    assert calib.calibration_status == "CALIBRATED"
    assert calib.completion_eligibility == CompletionEligibility.ELIGIBLE.value
    assert calib.default_wall_thickness_mm == 64.0
    assert calib.primary_wall_band.band_id == "64_PRIMARY"
    assert calib.scored_cluster_ledger[0]["nominal_offset_mm"] == 64.0
    assert calib.scored_cluster_ledger[0]["disposition"] == "SELECTED_PRIMARY"
    assert calib.scored_cluster_ledger[1]["nominal_offset_mm"] == 165.0
    assert calib.scored_cluster_ledger[1]["disposition"] == "REJECTED_AS_DETAIL"
    calib.validate_completion_contract()


def test_weak_thick_cluster_cannot_outrank_strong_thin_cluster():
    """Verify size category never overrides evidence: a strong thin cluster beats a weak thick cluster."""
    # Case 1: Full candidate & continuity evidence
    clusters_full = [
        {
            "nominal_offset_mm": 230.0,
            "cluster_discovery_support_count": 4,
            "assigned_candidate_count": 6,
            "candidate_counts_by_band": {"MEDIUM": 1, "LOW": 5},
            "mean_length_mm": 350.0,
            "max_length_mm": 500.0,
            "mean_span_ratio": 1.5,
        },
        {
            "nominal_offset_mm": 108.0,
            "cluster_discovery_support_count": 75,
            "assigned_candidate_count": 80,
            "candidate_counts_by_band": {"HIGH": 30, "MEDIUM": 28, "LOW": 22},
            "mean_length_mm": 1500.0,
            "max_length_mm": 5000.0,
            "mean_span_ratio": 13.8,
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing("weak_thick_vs_strong_thin.dxf", "B" * 64, unit_info, clusters_full)

    assert calib.default_wall_thickness_mm == 108.0
    assert calib.primary_wall_band.band_id == "108_PRIMARY"
    assert calib.scored_cluster_ledger[0]["nominal_offset_mm"] == 108.0
    assert calib.scored_cluster_ledger[1]["nominal_offset_mm"] == 230.0

    # Case 2: Minimal cluster dicts (support dominance still wins over preferred 230mm size band)
    clusters_minimal = [
        {"nominal_offset_mm": 230.0, "cluster_discovery_support_count": 3},
        {"nominal_offset_mm": 95.0, "cluster_discovery_support_count": 60},
    ]
    calib_min = calibrate_drawing("weak_thick_minimal.dxf", "C" * 64, unit_info, clusters_minimal)
    assert calib_min.default_wall_thickness_mm == 95.0
    assert calib_min.primary_wall_band.band_id == "95_PRIMARY"


def test_frame_mullion_and_thick_detail_rejected_by_independent_evidence():
    """Verify both thin mullions and thick non-wall details fail closed on independent evidence."""
    clusters = [
        {
            "nominal_offset_mm": 45.0,
            "cluster_discovery_support_count": 80,
            "assigned_candidate_count": 80,
            "candidate_counts_by_band": {"LOW": 80},
            "mean_length_mm": 220.0,
            "max_length_mm": 350.0,
            "mean_span_ratio": 4.9,
            "semantic_rejection_ratio": 1.0,
        },
        {
            "nominal_offset_mm": 280.0,
            "cluster_discovery_support_count": 20,
            "assigned_candidate_count": 30,
            "candidate_counts_by_band": {"LOW": 30},
            "mean_length_mm": 210.0,
            "max_length_mm": 280.0,
            "mean_span_ratio": 0.75,
            "semantic_rejection_ratio": 0.95,
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)
    calib = calibrate_drawing("details_only.dxf", "D" * 64, unit_info, clusters)

    assert calib.is_thickness_resolved is False
    assert calib.calibration_status == "UNRESOLVED"
    assert calib.completion_eligibility == CompletionEligibility.BLOCKED.value
    assert calib.is_completion_eligible is False
    assert CalibrationBlockerCode.NO_CREDIBLE_WALL_CANDIDATES.value in calib.blocking_codes
    assert calib.primary_wall_band is None

    with pytest.raises(UnresolvedCalibrationError):
        calib.validate_completion_contract()
    with pytest.raises(UnresolvedCalibrationError):
        BracketingTolerances.from_calibration(calib)


def test_sparse_noise_empty_and_annotation_only_fail_closed_with_typed_blockers():
    """Verify empty, sparse, and annotation-only drawings fail closed with typed blockers."""
    unit_info = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=True, raw_insunits=4)

    # 1. Empty / noise-only (no clusters)
    calib_empty = calibrate_drawing("empty.dxf", "E" * 64, unit_info, [])
    assert calib_empty.completion_eligibility == CompletionEligibility.BLOCKED.value
    assert CalibrationBlockerCode.NO_RECURRING_CLUSTERS.value in calib_empty.blocking_codes
    with pytest.raises(UnresolvedCalibrationError):
        calib_empty.validate_completion_contract()

    # 2. Sparse low support (< 2)
    calib_sparse = calibrate_drawing(
        "sparse.dxf", "F" * 64, unit_info,
        [{"nominal_offset_mm": 215.0, "cluster_discovery_support_count": 1}],
    )
    assert calib_sparse.calibration_status == "UNRESOLVED"
    assert CalibrationBlockerCode.INSUFFICIENT_SUPPORT.value in calib_sparse.blocking_codes
    assert any("Low support count (1)" in r for r in calib_sparse.uncertainty_reasons)
    with pytest.raises(UnresolvedCalibrationError):
        calib_sparse.validate_completion_contract()

    # 3. Annotation-only drawing
    calib_anno = calibrate_drawing(
        "annotation_only.dxf", "0" * 64, unit_info,
        [
            {
                "nominal_offset_mm": 120.0,
                "cluster_discovery_support_count": 15,
                "assigned_candidate_count": 15,
                "candidate_counts_by_band": {"LOW": 15},
                "is_annotation_only": True,
                "architectural_interpretation": "Dimension callout box spacing",
            }
        ],
    )
    assert calib_anno.calibration_status == "UNRESOLVED"
    assert calib_anno.completion_eligibility == CompletionEligibility.BLOCKED.value
    assert CalibrationBlockerCode.ANNOTATION_OR_DETAIL_ONLY.value in calib_anno.blocking_codes
    with pytest.raises(UnresolvedCalibrationError):
        calib_anno.validate_completion_contract()

    # 4. Ambiguous conflicting primary bands
    calib_ambig = calibrate_drawing(
        "ambiguous_tie.dxf", "9" * 64, unit_info,
        [
            {
                "nominal_offset_mm": 210.0,
                "cluster_discovery_support_count": 30,
                "assigned_candidate_count": 30,
                "candidate_counts_by_band": {"HIGH": 10, "MEDIUM": 10, "LOW": 10},
            },
            {
                "nominal_offset_mm": 115.0,
                "cluster_discovery_support_count": 30,
                "assigned_candidate_count": 30,
                "candidate_counts_by_band": {"HIGH": 10, "MEDIUM": 10, "LOW": 10},
            },
        ],
    )
    assert calib_ambig.calibration_status == "DEGRADED"
    assert calib_ambig.completion_eligibility == CompletionEligibility.BLOCKED.value
    assert CalibrationBlockerCode.AMBIGUOUS_COMPETING_BANDS.value in calib_ambig.blocking_codes
    with pytest.raises(UnresolvedCalibrationError):
        calib_ambig.validate_completion_contract()


def test_degraded_cannot_bypass_contract_via_benign_free_text():
    """Verify DEGRADED status fails closed even when uncertainty_reasons contains zero blocker keywords."""
    band = ThicknessBand(
        band_id="200_PRIMARY",
        nominal_mm=200.0,
        min_mm=190.0,
        max_mm=210.0,
        support_count=20,
        interpretation="200mm Primary Wall Band",
        is_primary=True,
    )
    # Intentionally omit any keyword like 'uncertain', 'unresolved', 'low support', 'blocking'
    degraded_benign = DrawingCalibration(
        source_filename="degraded_benign.dxf",
        source_sha256="A" * 64,
        detected_unit="mm",
        scale_to_mm=1.0,
        unit_confidence="HIGH",
        primary_wall_band=band,
        thickness_bands=[band],
        is_thickness_resolved=True,
        default_wall_thickness_mm=200.0,
        calibration_status="DEGRADED",
        uncertainty_reasons=["Minor geometric variance noted across secondary wing"],
    )

    assert degraded_benign.completion_eligibility == CompletionEligibility.BLOCKED.value
    assert degraded_benign.is_completion_eligible is False
    assert CalibrationBlockerCode.DEGRADED_WITHOUT_ELIGIBILITY.value in degraded_benign.blocking_codes

    with pytest.raises(UnresolvedCalibrationError, match="DEGRADED_WITHOUT_ELIGIBILITY"):
        degraded_benign.validate_completion_contract()
    with pytest.raises(UnresolvedCalibrationError, match="DEGRADED_WITHOUT_ELIGIBILITY"):
        BracketingTolerances.from_calibration(degraded_benign)


def test_inch_unit_equivalence():
    """Verify drawing expressed in inches resolves equivalently to metric construction."""
    # 4.5 inches = 114.3 mm
    clusters = [
        {
            "nominal_offset_mm": 114.3,
            "cluster_discovery_support_count": 40,
            "assigned_candidate_count": 42,
            "candidate_counts_by_band": {"HIGH": 15, "MEDIUM": 15, "LOW": 12},
        },
        {
            "nominal_offset_mm": 50.8,
            "cluster_discovery_support_count": 15,
            "assigned_candidate_count": 20,
            "candidate_counts_by_band": {"LOW": 20},
        },
    ]

    unit_info = UnitInfo(unit=DrawingUnit.INCHES, scale_to_mm=25.4, is_determined=True, raw_insunits=1)
    calib = calibrate_drawing(
        file_path="synthetic_imperial.dxf",
        source_sha256="6" * 64,
        unit_info=unit_info,
        offset_clusters=clusters,
    )

    assert calib.detected_unit == "inches"
    assert calib.scale_to_mm == 25.4
    assert calib.is_thickness_resolved is True
    assert calib.calibration_status == "CALIBRATED"
    assert calib.completion_eligibility == CompletionEligibility.ELIGIBLE.value
    assert calib.default_wall_thickness_mm == 114.3
    assert calib.primary_wall_band.band_id == "114_PRIMARY"

    calib.validate_completion_contract()
    tols = BracketingTolerances.from_calibration(calib)
    assert tols.default_wall_thickness_mm == 114.3


def test_contract_agreement_and_no_fallback_broadening(tmp_path):
    """Verify identical typed contract gating across BracketingTolerances and WallNetworkCompleter."""
    clusters_ok = [{"nominal_offset_mm": 120.0, "cluster_discovery_support_count": 25}]
    calib_ok = calibrate_drawing("synthetic_ok.dxf", "7" * 64, offset_clusters=clusters_ok)
    calib_ok.validate_completion_contract()
    tols_ok = BracketingTolerances.from_calibration(calib_ok)
    assert tols_ok.default_wall_thickness_mm == 120.0

    # Unverified units must fail closed in calibration, bracketing tolerances, AND completer
    unit_unverified = UnitInfo(unit=DrawingUnit.MILLIMETERS, scale_to_mm=1.0, is_determined=False, raw_insunits=None)
    calib_unverified = calibrate_drawing("synthetic_bad_unit.dxf", "8" * 64, unit_unverified, clusters_ok)
    assert CalibrationBlockerCode.UNVERIFIED_UNITS.value in calib_unverified.blocking_codes
    assert calib_unverified.completion_eligibility == CompletionEligibility.BLOCKED.value

    with pytest.raises(UnresolvedCalibrationError, match="UNVERIFIED_UNITS"):
        calib_unverified.validate_completion_contract()
    with pytest.raises(UnresolvedCalibrationError, match="UNVERIFIED_UNITS"):
        BracketingTolerances.from_calibration(calib_unverified)

    # Object without validate_completion_contract() must NOT get fallback-broadened acceptance
    class FakeLegacyDegraded:
        is_thickness_resolved = True
        calibration_status = "DEGRADED"
        scale_to_mm = 1.0
        detected_unit = "mm"
        default_wall_thickness_mm = 200.0
        uncertainty_reasons = []

    with pytest.raises(UnresolvedCalibrationError, match="validate_completion_contract"):
        BracketingTolerances.from_calibration(FakeLegacyDegraded())

    # Full WallNetworkCompleter fail-closed check against DEGRADED / unverified calibration
    sha_f = "7" * 64
    seed_p = tmp_path / "m_wall_network.json"
    op_p = tmp_path / "m_opening_clusters.json"
    as_p = tmp_path / "m_opening_wall_associations.json"
    seed_p.write_text(json.dumps({"source_filename": "m.dxf", "source_sha256": sha_f, "building_region_bounds": [0.0, 0.0, 10000.0, 10000.0], "wall_assemblies": []}), encoding="utf-8")
    op_p.write_text(json.dumps({"source_filename": "m.dxf", "source_sha256": sha_f, "door_openings": [], "window_openings": []}), encoding="utf-8")
    as_p.write_text(json.dumps({"source_filename": "m.dxf", "source_sha256": sha_f, "associations": [], "total_openings_evaluated": 0, "status_counts": {}}), encoding="utf-8")

    completer = WallNetworkCompleter(seed_p, op_p, as_p)
    parsed = ParsedDXF(filename="m.dxf", dxf_version="AC1027", unit_info=resolve_drawing_units(4), entities=[], layers=[])
    bad_calib = DrawingCalibration(
        source_filename="m.dxf",
        source_sha256=sha_f,
        calibration_status="DEGRADED",
        is_thickness_resolved=True,
        default_wall_thickness_mm=120.0,
        uncertainty_reasons=["no keyword reason"],
    )
    with pytest.raises(UnresolvedCalibrationError, match="DEGRADED_WITHOUT_ELIGIBILITY"):
        completer.complete_network(parsed, calibration=bad_calib, source_sha256=sha_f)


def test_scored_ledger_serialization_and_backward_compatibility():
    """Verify round-trip serialization of scored ledger & backward compatibility with v1.0 calibration JSON."""
    clusters = [
        {
            "nominal_offset_mm": 140.0,
            "cluster_discovery_support_count": 45,
            "assigned_candidate_count": 50,
            "candidate_counts_by_band": {"HIGH": 15, "MEDIUM": 20, "LOW": 15},
        },
        {
            "nominal_offset_mm": 52.0,
            "cluster_discovery_support_count": 30,
            "assigned_candidate_count": 40,
            "candidate_counts_by_band": {"LOW": 40},
        },
    ]
    calib = calibrate_drawing("roundtrip.dxf", "D" * 64, offset_clusters=clusters)
    d = calib.to_dict()
    assert d["completion_eligibility"] == "ELIGIBLE"
    assert d["is_completion_eligible"] is True
    assert d["blocking_codes"] == []
    assert len(d["scored_cluster_ledger"]) == 2
    assert "scoring_components" in d["scored_cluster_ledger"][0]

    reloaded = DrawingCalibration.from_dict(d)
    assert reloaded.completion_eligibility == "ELIGIBLE"
    assert reloaded.is_completion_eligible is True
    assert reloaded.scored_cluster_ledger == d["scored_cluster_ledger"]
    reloaded.validate_completion_contract()

    # Legacy v1.0 dictionary without completion_eligibility / blocking_codes must remain compatible if CALIBRATED
    legacy_v1_dict = {
        "schema_version": "1.0",
        "source_filename": "legacy.dxf",
        "source_sha256": "E" * 64,
        "detected_unit": "mm",
        "scale_to_mm": 1.0,
        "unit_confidence": "HIGH",
        "is_thickness_resolved": True,
        "calibration_status": "CALIBRATED",
        "default_wall_thickness_mm": 220.0,
        "thickness_bands": [
            {
                "band_id": "220_PRIMARY",
                "nominal_mm": 220.0,
                "min_mm": 207.9,
                "max_mm": 232.1,
                "support_count": 40,
                "interpretation": "220mm Primary Structural Wall Band",
                "is_primary": True,
                "is_partition": False,
            }
        ],
    }
    legacy_cal = DrawingCalibration.from_dict(legacy_v1_dict)
    assert legacy_cal.completion_eligibility == "ELIGIBLE"
    assert legacy_cal.is_completion_eligible is True
    legacy_cal.validate_completion_contract()
