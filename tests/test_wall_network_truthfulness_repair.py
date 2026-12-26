"""Unit and regression tests for Phase 1.5E2B2R Wall-Network Diagnostic Truthfulness Repair."""

import math
import pytest
import shapely.geometry as sg

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyMethod,
    PrimitiveProvenance,
    WallAssembly,
    generate_deterministic_object_id,
)
from cad_automation.assembly.wall_candidate import (
    WallCandidate,
    WallCandidateDiagnosticResult,
)
from cad_automation.assembly.wall_network import (
    AcceptedExtensionRecord,
    DemotedCandidateRecord,
    WallNetworkReconstructor,
    WallNetworkResult,
    WallNodeType,
    format_thickness_key,
)
from cad_automation.models.geometry import CADEntity


def _make_dummy_entity(handle: str, layer: str = "0") -> CADEntity:
    return CADEntity(
        handle=handle,
        original_layer=layer,
        entity_type="LINE",
        original_coordinates=[(0.0, 0.0), (100.0, 0.0)],
        source_filename="test.dxf",
    )


def test_format_thickness_key_preserves_exact_values():
    """Verify thickness formatting preserves calibrated and half-step values without nearest-5 distortion."""
    assert format_thickness_key(112.5) == "112.5mm"
    assert format_thickness_key(225.0) == "225.0mm"
    assert format_thickness_key(224.5) == "225.0mm"
    assert format_thickness_key(115.0) == "115.0mm"
    assert format_thickness_key(230.0) == "230.0mm"

    # With calibrated cluster objects
    class DummyCluster:
        def __init__(self, target):
            self.target_thickness_mm = target

    clusters = [DummyCluster(112.5), DummyCluster(225.0)]
    assert format_thickness_key(112.8, clusters) == "112.5mm"
    assert format_thickness_key(224.7, clusters) == "225.0mm"


def test_accepted_extension_record_schema_and_serialization():
    """Verify AcceptedExtensionRecord schema expansion and truthful rationale text."""
    # 1. Same-thickness match
    rec_same = AcceptedExtensionRecord(
        candidate_id="CAND-01",
        original_confidence_band="MEDIUM",
        supporting_seed_ids=["WALL-SEED-01"],
        topology_evidence="Corner junction (dist=150.0mm, angle=90.0deg)",
        thickness_agreement_mm=0.0,
        competing_candidates_rejected=["CAND-COMP-01"],
        acceptance_confidence=0.85,
        acceptance_rationale="Corroborated by Corner junction with assembly WALL-SEED-01 (thickness match: 225.0mm vs 225.0mm)",
        thickness_relationship="SAME_THICKNESS_BAND",
        supporting_thickness_mm=225.0,
        candidate_thickness_mm=225.0,
        within_same_band=True,
    )
    d_same = rec_same.to_dict()
    assert d_same["thickness_relationship"] == "SAME_THICKNESS_BAND"
    assert d_same["within_same_band"] is True
    assert d_same["supporting_thickness_mm"] == 225.0
    assert d_same["candidate_thickness_mm"] == 225.0
    assert "cross_thickness_junction_evidence" not in d_same
    assert "thickness match" in d_same["acceptance_rationale"]

    # 2. Cross-thickness junction
    rec_cross = AcceptedExtensionRecord(
        candidate_id="CAND-02",
        original_confidence_band="MEDIUM",
        supporting_seed_ids=["WALL-SEED-01"],
        topology_evidence="T-junction (dist=100.0mm, angle=90.0deg)",
        thickness_agreement_mm=112.5,
        competing_candidates_rejected=[],
        acceptance_confidence=0.80,
        acceptance_rationale="Corroborated by T-junction with assembly WALL-SEED-01 (cross-thickness junction: 112.5mm partition/wall meeting 225.0mm assembly)",
        thickness_relationship="CROSS_THICKNESS_JUNCTION",
        supporting_thickness_mm=225.0,
        candidate_thickness_mm=112.5,
        within_same_band=False,
        cross_thickness_junction_evidence="Cross-thickness junction: 112.5mm candidate meeting 225.0mm wall via T-junction",
    )
    d_cross = rec_cross.to_dict()
    assert d_cross["thickness_relationship"] == "CROSS_THICKNESS_JUNCTION"
    assert d_cross["within_same_band"] is False
    assert d_cross["supporting_thickness_mm"] == 225.0
    assert d_cross["candidate_thickness_mm"] == 112.5
    assert d_cross["cross_thickness_junction_evidence"] == "Cross-thickness junction: 112.5mm candidate meeting 225.0mm wall via T-junction"
    assert "thickness match" not in d_cross["acceptance_rationale"]
    assert "cross-thickness junction" in d_cross["acceptance_rationale"]


def test_cross_thickness_weak_short_stub_demoted():
    """Verify that a short cross-thickness candidate with only one end supported is demoted to REVIEW_REQUIRED."""
    # Create an existing 225mm wall assembly (Seed)
    e1 = _make_dummy_entity("H1")
    e2 = _make_dummy_entity("H2")
    p1 = PrimitiveProvenance.from_cad_entity(e1)
    p2 = PrimitiveProvenance.from_cad_entity(e2)

    seed_cand = WallCandidate(
        id="CAND-SEED-01",
        primitive_handles=["H1", "H2"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (0.0, 4000.0)],
        face2_coords=[(225.0, 0.0), (225.0, 4000.0)],
        centerline_coords=[(112.5, 0.0), (112.5, 4000.0)],
        length_mm=4000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=4000.0,
        span_ratio=17.7,
    )

    # Weak short stub: 225mm long, 112.5mm thick, meeting seed at (112.5, 2000.0) but floating at other end
    e3 = _make_dummy_entity("H3")
    e4 = _make_dummy_entity("H4")
    stub_cand = WallCandidate(
        id="CAND-STUB-01",
        primitive_handles=["H3", "H4"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(112.5, 2000.0), (337.5, 2000.0)],
        face2_coords=[(112.5, 2112.5), (337.5, 2112.5)],
        centerline_coords=[(112.5, 2056.25), (337.5, 2056.25)],
        length_mm=225.0,
        thickness_mm=112.5,
        confidence=0.60,
        confidence_band="MEDIUM",
        evidence={},
        axial_overlap_length_mm=225.0,
        span_ratio=2.0,
    )

    class DummyParsed:
        filename = "test_stub.dxf"
        entities = [e1, e2, e3, e4]

    cand_res = WallCandidateDiagnosticResult(
        filename="test_stub.dxf",
        total_linear_primitives=4,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 1000.0, 4000.0),
        counts_by_confidence_band={"HIGH": 1, "MEDIUM": 1},
        total_candidates=2,
        candidates=[seed_cand, stub_cand],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(DummyParsed(), candidate_result=cand_res)

    # Stub must NOT be in accepted assemblies
    assert len(result.wall_assemblies) == 1
    assert result.wall_assemblies[0].thickness_mm == pytest.approx(225.0, abs=1.0)
    assert len(result.accepted_ambiguous_extensions) == 0

    # Stub must be recorded in demoted_candidates
    assert len(result.demoted_candidates) == 1
    dem = result.demoted_candidates[0]
    assert dem.candidate_id == "CAND-STUB-01"
    assert dem.disposition == "REVIEW_REQUIRED"
    assert "Short cross-thickness candidate" in dem.demotion_reason


def test_cross_thickness_bracketed_short_wall_accepted():
    """Verify that a short cross-thickness wall bracketed between two parallel walls IS accepted."""
    e1, e2 = _make_dummy_entity("H1"), _make_dummy_entity("H2")
    e3, e4 = _make_dummy_entity("H3"), _make_dummy_entity("H4")
    e5, e6 = _make_dummy_entity("H5"), _make_dummy_entity("H6")

    # Wall 1 at x = 0
    w1 = WallCandidate(
        id="CAND-W1",
        primitive_handles=["H1", "H2"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (0.0, 3000.0)],
        face2_coords=[(225.0, 0.0), (225.0, 3000.0)],
        centerline_coords=[(112.5, 0.0), (112.5, 3000.0)],
        length_mm=3000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=3000.0,
        span_ratio=13.3,
    )
    # Wall 2 at x = 400
    w2 = WallCandidate(
        id="CAND-W2",
        primitive_handles=["H3", "H4"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(400.0, 0.0), (400.0, 3000.0)],
        face2_coords=[(625.0, 0.0), (625.0, 3000.0)],
        centerline_coords=[(512.5, 0.0), (512.5, 3000.0)],
        length_mm=3000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=3000.0,
        span_ratio=13.3,
    )
    # Bracketed partition spanning between Wall 1 and Wall 2 (centerline from 112.5 to 512.5, length = 400mm)
    w_part = WallCandidate(
        id="CAND-BRACKETED",
        primitive_handles=["H5", "H6"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(112.5, 1500.0), (512.5, 1500.0)],
        face2_coords=[(112.5, 1612.5), (512.5, 1612.5)],
        centerline_coords=[(112.5, 1556.25), (512.5, 1556.25)],
        length_mm=400.0,
        thickness_mm=112.5,
        confidence=0.75,
        confidence_band="MEDIUM",
        evidence={},
        axial_overlap_length_mm=400.0,
        span_ratio=3.5,
    )

    class DummyParsed:
        filename = "bracketed.dxf"
        entities = [e1, e2, e3, e4, e5, e6]

    cand_res = WallCandidateDiagnosticResult(
        filename="bracketed.dxf",
        total_linear_primitives=6,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 625.0, 3000.0),
        counts_by_confidence_band={"HIGH": 2, "MEDIUM": 1},
        total_candidates=3,
        candidates=[w1, w2, w_part],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(DummyParsed(), candidate_result=cand_res)

    # Bracketed partition must be accepted!
    assert len(result.wall_assemblies) == 3
    assert len(result.accepted_ambiguous_extensions) == 1
    assert result.accepted_ambiguous_extensions[0].candidate_id == "CAND-BRACKETED"
    assert len(result.demoted_candidates) == 0


def test_cross_thickness_long_partition_accepted():
    """Verify that a long partition wall meeting a perpendicular wall IS accepted."""
    e1, e2 = _make_dummy_entity("H1"), _make_dummy_entity("H2")
    e3, e4 = _make_dummy_entity("H3"), _make_dummy_entity("H4")

    # Continuous 225mm wall
    w_main = WallCandidate(
        id="CAND-MAIN",
        primitive_handles=["H1", "H2"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (6000.0, 0.0)],
        face2_coords=[(0.0, 225.0), (6000.0, 225.0)],
        centerline_coords=[(0.0, 112.5), (6000.0, 112.5)],
        length_mm=6000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=6000.0,
        span_ratio=26.6,
    )
    # Long 112.5mm partition meeting w_main at (3000, 112.5), length = 2500mm (> 350mm, > 2.5*t)
    w_part = WallCandidate(
        id="CAND-LONG-PART",
        primitive_handles=["H3", "H4"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(3000.0, 112.5), (3000.0, 2612.5)],
        face2_coords=[(3112.5, 112.5), (3112.5, 2612.5)],
        centerline_coords=[(3056.25, 112.5), (3056.25, 2612.5)],
        length_mm=2500.0,
        thickness_mm=112.5,
        confidence=0.80,
        confidence_band="MEDIUM",
        evidence={},
        axial_overlap_length_mm=2500.0,
        span_ratio=22.2,
    )

    class DummyParsed:
        filename = "long_part.dxf"
        entities = [e1, e2, e3, e4]

    cand_res = WallCandidateDiagnosticResult(
        filename="long_part.dxf",
        total_linear_primitives=4,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 6000.0, 3000.0),
        counts_by_confidence_band={"HIGH": 1, "MEDIUM": 1},
        total_candidates=2,
        candidates=[w_main, w_part],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(DummyParsed(), candidate_result=cand_res)

    # Long partition must be accepted!
    assert len(result.wall_assemblies) == 2
    assert len(result.accepted_ambiguous_extensions) == 1
    ext = result.accepted_ambiguous_extensions[0]
    assert ext.candidate_id == "CAND-LONG-PART"
    assert ext.thickness_relationship == "CROSS_THICKNESS_JUNCTION"
    assert ext.within_same_band is False
    assert len(result.demoted_candidates) == 0


def test_coverage_diagnostics_truthful_naming():
    """Verify coverage diagnostics has candidate_hypothesis_length_selection_ratio and geometric_span_coverage."""
    e1, e2 = _make_dummy_entity("H1"), _make_dummy_entity("H2")
    cand = WallCandidate(
        id="CAND-01",
        primitive_handles=["H1", "H2"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (3000.0, 0.0)],
        face2_coords=[(0.0, 225.0), (3000.0, 225.0)],
        centerline_coords=[(0.0, 112.5), (3000.0, 112.5)],
        length_mm=3000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=3000.0,
        span_ratio=13.3,
    )

    class DummyParsed:
        filename = "cov_test.dxf"
        entities = [e1, e2]

    cand_res = WallCandidateDiagnosticResult(
        filename="cov_test.dxf",
        total_linear_primitives=2,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 3000.0, 225.0),
        counts_by_confidence_band={"HIGH": 1},
        total_candidates=1,
        candidates=[cand],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(DummyParsed(), candidate_result=cand_res)

    cov = result.coverage_diagnostics
    assert "candidate_hypothesis_length_selection_ratio" in cov
    assert "geometric_span_coverage" in cov
    assert cov["geometric_span_coverage"] == "NOT_AVAILABLE"
    assert "coverage_definition" in cov
    assert cov["candidate_hypothesis_length_selection_ratio"] == cov["coverage_percentage"]
    assert cov["candidate_hypothesis_length_selection_ratio"] == 100.0


def test_conflict_accounting_metrics():
    """Verify runtime selection rejections are differentiated from referenced competitor IDs."""
    e1, e2, e3 = _make_dummy_entity("H1"), _make_dummy_entity("H2"), _make_dummy_entity("H3")

    cand1 = WallCandidate(
        id="CAND-01",
        primitive_handles=["H1", "H2"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (3000.0, 0.0)],
        face2_coords=[(0.0, 225.0), (3000.0, 225.0)],
        centerline_coords=[(0.0, 112.5), (3000.0, 112.5)],
        length_mm=3000.0,
        thickness_mm=225.0,
        confidence=0.95,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=3000.0,
        span_ratio=13.3,
        competing_candidate_ids=["CAND-COMP-A", "CAND-COMP-B"],
    )
    # Competitor sharing H1
    cand2 = WallCandidate(
        id="CAND-02",
        primitive_handles=["H1", "H3"],
        source_layers=["0"],
        source_dxf_types=["LINE"],
        face1_coords=[(0.0, 0.0), (3000.0, 0.0)],
        face2_coords=[(0.0, 230.0), (3000.0, 230.0)],
        centerline_coords=[(0.0, 115.0), (3000.0, 115.0)],
        length_mm=3000.0,
        thickness_mm=230.0,
        confidence=0.90,
        confidence_band="HIGH",
        evidence={},
        axial_overlap_length_mm=3000.0,
        span_ratio=13.0,
        competing_candidate_ids=["CAND-01"],
    )

    class DummyParsed:
        filename = "conflict_test.dxf"
        entities = [e1, e2, e3]

    cand_res = WallCandidateDiagnosticResult(
        filename="conflict_test.dxf",
        total_linear_primitives=3,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 3000.0, 300.0),
        counts_by_confidence_band={"HIGH": 2},
        total_candidates=2,
        candidates=[cand1, cand2],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(DummyParsed(), candidate_result=cand_res)

    m = result.metrics
    assert m["rejected_conflict_count"] == 1
    assert m["candidates_actually_rejected_by_selection"] == ["CAND-02"]
    assert "competitor_ids_referenced_by_accepted" in m
    assert "competitor_ids_referenced_count" in m


def test_holdout_01_wall_network_consistency_and_demotion():
    """Verify Holdout 01 reconstruction produces 61 assemblies, exact thickness bands, and demotes stub."""
    import os
    from cad_automation.engine import ValidationEngine

    dxf_path = "input/holdout_plan_02.dxf"
    if not os.path.exists(dxf_path):
        pytest.skip(f"Holdout 01 file not found at {dxf_path}")

    engine = ValidationEngine()
    parsed = engine.parser.parse_file(dxf_path)
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    # 1. Assemblies count: exactly 61 (59 at 225.0mm, 2 at 112.5mm)
    assert len(result.wall_assemblies) == 61
    assert result.metrics["wall_assembly_count"] == 61

    # 2. Thickness distribution: exactly 225.0mm and 112.5mm (NO 110.0mm)
    dist = result.metrics["thickness_distribution"]
    assert "225.0mm" in dist
    assert "112.5mm" in dist
    assert "110.0mm" not in dist
    assert dist["225.0mm"]["count"] == 59
    assert dist["112.5mm"]["count"] == 2
    assert dist["225.0mm"]["total_length_mm"] == pytest.approx(64048.5, abs=0.5)
    assert dist["112.5mm"]["total_length_mm"] == pytest.approx(5550.0, abs=0.5)

    # 3. Stub demotion
    demoted = result.demoted_candidates
    assert len(demoted) == 1
    assert demoted[0].candidate_id == "CAND-WALL-41F_420-22A97D"
    assert demoted[0].disposition == "REVIEW_REQUIRED"
    assert "Short cross-thickness candidate" in demoted[0].demotion_reason

    # 4. Primitives used: 122 (124 - 2 from demoted stub)
    assert result.metrics["total_primitives_used"] == 122

    # 5. Total centerline length: 69,598.5 mm
    assert result.metrics["total_wall_centerline_length_mm"] == pytest.approx(69598.5, abs=0.5)

    # 6. Coverage diagnostics truthful naming
    cov = result.coverage_diagnostics
    assert "candidate_hypothesis_length_selection_ratio" in cov
    assert cov["geometric_span_coverage"] == "NOT_AVAILABLE"


def test_holdout_01_aperture_non_interference_audit_51_openings():
    """Verify 4-way aperture non-interference audit across all 51 opening assemblies against accepted walls."""
    import os
    import json
    import shapely.wkt
    from cad_automation.engine import ValidationEngine

    dxf_path = "input/holdout_plan_02.dxf"
    clusters_path = "reports/holdout_plan_02_opening_clusters.json"
    if not os.path.exists(dxf_path) or not os.path.exists(clusters_path):
        pytest.skip("Required input files not found for aperture audit")

    with open(clusters_path, "r", encoding="utf-8") as f:
        openings_data = json.load(f)

    openings = openings_data.get("door_openings", []) + openings_data.get("window_openings", [])
    assert len(openings) == 51

    engine = ValidationEngine()
    parsed = engine.parser.parse_file(dxf_path)
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    results = {
        "PROPER_CENTERLINE_CROSSING": 0,
        "COLLINEAR_OVERLAP": 0,
        "PERMITTED_ENDPOINT_CONTACT": 0,
        "NO_CONTACT": 0,
    }

    for op in openings:
        ap_wkt = op.get("aperture_segment_wkt") or op.get("geometry_wkt")
        op_geom = shapely.wkt.loads(ap_wkt)

        has_contact = False
        has_crossing = False
        has_collinear = False

        for w in result.wall_assemblies:
            w_cl = shapely.wkt.loads(w.wall_centerline_wkt)
            if op_geom.intersects(w_cl):
                inter = op_geom.intersection(w_cl)
                if inter.geom_type in ("LineString", "MultiLineString") and inter.length > 25.0:
                    has_collinear = True
                elif inter.geom_type == "Point":
                    coords = list(w_cl.coords)
                    d1 = sg.Point(coords[0]).distance(inter)
                    d2 = sg.Point(coords[-1]).distance(inter)
                    if min(d1, d2) <= 25.0:
                        has_contact = True
                    else:
                        has_crossing = True
            else:
                coords = list(w_cl.coords)
                d1 = op_geom.distance(sg.Point(coords[0]))
                d2 = op_geom.distance(sg.Point(coords[-1]))
                if min(d1, d2) <= 25.0:
                    has_contact = True

        if has_crossing:
            results["PROPER_CENTERLINE_CROSSING"] += 1
        elif has_collinear:
            results["COLLINEAR_OVERLAP"] += 1
        elif has_contact:
            results["PERMITTED_ENDPOINT_CONTACT"] += 1
        else:
            results["NO_CONTACT"] += 1

    assert results["PROPER_CENTERLINE_CROSSING"] == 0
    assert results["COLLINEAR_OVERLAP"] == 0
    assert results["PERMITTED_ENDPOINT_CONTACT"] == 26
    assert results["NO_CONTACT"] == 25
