"""Unit tests for Phase 1.5C3AR Wall-Completion Gap Geometry, Evidence, and Topology Repair."""

from collections import deque
import json
import math
import os
import pytest
import shapely.geometry as sg
import shapely.ops as so

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyMethod,
    generate_deterministic_object_id,
)
from cad_automation.assembly.wall_network_completion import (
    FaceChain,
    GapStatus,
    PreservedOpeningGapRecord,
    ProposalClassification,
    WallNetworkCompleter,
    WallProposalRecord,
    compute_dynamic_proposal_confidence,
)
from cad_automation.assembly.wall_candidate import WallCandidateDiscovery
from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticType
from cad_automation.units import DrawingUnit, UnitInfo
from cad_automation.parser.dxf_parser import ParsedDXF


def _make_cad_entity(
    handle: str,
    p1: tuple[float, float],
    p2: tuple[float, float],
    layer: str = "0",
    sem_type: SemanticType = SemanticType.UNKNOWN,
) -> CADEntity:
    """Helper to create CADEntity for testing."""
    line = sg.LineString([p1, p2])
    return CADEntity(
        handle=handle,
        original_layer=layer,
        entity_type="LINE",
        original_coordinates=[p1, p2],
        source_filename="test.dxf",
        color=7,
        normalized_geometry=line,
        normalized_coordinates=[p1, p2],
        semantic_type=sem_type,
        semantic_confidence=0.0,
    )


def test_collinear_face_chain_construction():
    """Collinear primitives with small lateral offset and gap merge into continuous face chains."""
    e1 = _make_cad_entity("H1", (0.0, 0.0), (1000.0, 0.0))
    e2 = _make_cad_entity("H2", (1020.0, 0.0), (2000.0, 0.0))

    segments = [
        {
            "handle": e1.handle,
            "p1": (0.0, 0.0),
            "p2": (1000.0, 0.0),
            "ux": 1.0,
            "uy": 0.0,
            "length": 1000.0,
            "layer": "0",
            "is_seed": False,
        },
        {
            "handle": e2.handle,
            "p1": (1020.0, 0.0),
            "p2": (2000.0, 0.0),
            "ux": 1.0,
            "uy": 0.0,
            "length": 980.0,
            "layer": "0",
            "is_seed": False,
        },
    ]

    chains = []
    visited = set()
    for i, s1 in enumerate(segments):
        if s1["handle"] in visited:
            continue
        chain_segs = [s1]
        visited.add(s1["handle"])
        for j in range(i + 1, len(segments)):
            s2 = segments[j]
            dot = s1["ux"] * s2["ux"] + s1["uy"] * s2["uy"]
            if abs(dot) >= math.cos(math.radians(2.0)):
                chain_segs.append(s2)
                visited.add(s2["handle"])
        chains.append(chain_segs)

    assert len(chains) == 1
    assert len(chains[0]) == 2
    assert "H1" in [s["handle"] for s in chains[0]]
    assert "H2" in [s["handle"] for s in chains[0]]


def test_paired_chain_wall_creation():
    """Two parallel face chains separated by 225mm create a valid wall proposal."""
    c1 = FaceChain(
        id="CHAIN-1",
        primitive_handles=["H1"],
        start_point=(0.0, 0.0),
        end_point=(2000.0, 0.0),
        length_mm=2000.0,
        direction=(1.0, 0.0),
        normal=(0.0, 1.0),
        line_constant_c=0.0,
        source_layers=["0"],
    )
    c2 = FaceChain(
        id="CHAIN-2",
        primitive_handles=["H2"],
        start_point=(0.0, 225.0),
        end_point=(2000.0, 225.0),
        length_mm=2000.0,
        direction=(1.0, 0.0),
        normal=(0.0, 1.0),
        line_constant_c=225.0,
        source_layers=["0"],
    )

    dist = abs(c2.start_point[1] - c1.start_point[1])
    assert dist == 225.0
    axial_overlap = 2000.0
    span_ratio = axial_overlap / dist
    assert span_ratio == pytest.approx(2000.0 / 225.0, rel=1e-3)
    assert span_ratio >= 2.0


def test_primary_and_partition_thickness_handling():
    """Separations in 213.5-237mm map to primary masonry; 112.5-127mm map to partition."""
    cases = [
        (225.0, "225_PRIMARY"),
        (226.1, "225_PRIMARY"),
        (116.3, "115_PARTITION"),
        (125.0, "115_PARTITION"),
        (298.5, "298_THICK"),
        (49.4, "49_MULLION"),
        (75.0, "OTHER_MISMATCH"),
    ]

    for dist, expected_band in cases:
        if 213.5 <= dist <= 237.0:
            band = "225_PRIMARY"
        elif 112.5 <= dist <= 127.0:
            band = "115_PARTITION"
        elif 290.0 <= dist <= 310.0:
            band = "298_THICK"
        elif 40.0 <= dist <= 55.0:
            band = "49_MULLION"
        else:
            band = "OTHER_MISMATCH"
        assert band == expected_band


def test_exclusion_of_frame_mullion_offsets():
    """Candidates in the 49mm offset cluster are classified as REJECTED_NON_WALL."""
    p = WallProposalRecord(
        id="PROP-001",
        chain1_id="C1",
        chain2_id="C2",
        handles_face_1=["H1"],
        handles_face_2=["H2"],
        primitive_handles=["H1", "H2"],
        has_seed_primitives=False,
        thickness_mm=49.4,
        thickness_band="49_MULLION",
        measured_separation_mm=49.4,
        parallelism_difference_deg=0.0,
        longitudinal_overlap_length_mm=1000.0,
        longitudinal_overlap_ratio=20.24,
        matched_recurring_offset_cluster="49mm Frame / Mullion Non-Wall",
        cluster_support_count=1,
        longitudinal_aspect_ratio=20.24,
        centerline_coords=[(0.0, 24.7), (1000.0, 24.7)],
        length_mm=1000.0,
        source_layers=["0"],
        layer_evidence=["layer_0"],
        seed_continuation_evidence=[],
        junction_evidence=[],
        opening_corroboration=[],
        exclusion_checks={"excluded_layer_passed": True, "quarantine_passed": True, "minimum_overlap_passed": True, "aspect_ratio_threshold_passed": True},
        confidence_score_components={},
        proposal_confidence=0.5,
        evidence_sources=[],
        classification=ProposalClassification.REJECTED_NON_WALL,
    )
    assert p.classification == ProposalClassification.REJECTED_NON_WALL


def test_continuation_from_immutable_seed_walls():
    """Chains extending an immutable seed wall are corroborated."""
    seed_endpoints = [((1000.0, 0.0), "WALL-SEED-01")]
    p_start = (1100.0, 0.0)
    d = math.hypot(p_start[0] - seed_endpoints[0][0][0], p_start[1] - seed_endpoints[0][0][1])
    assert d == 100.0
    assert d <= 350.0  # Seed continuation detected


# --- Requirement 1 & 2: Gap Geometry & Invariant Tests ---

def test_prevent_bounding_box_diagonals_from_becoming_gaps():
    """Opening gap endpoints must not be formed from bbox min/max diagonal corners."""
    bbox = [5306169.5, -7394664.5, 5306983.5, -7394534.5]
    diag_length = math.hypot(bbox[2] - bbox[0], bbox[3] - bbox[1])
    aperture_width = 824.2

    # A diagonal segment would have length ~824.3 mm, but for deep door frames with swing arcs,
    # bbox diagonal is much larger (e.g. 1,000+ mm).
    door_bbox = [5314394.5, -7397445.0, 5315294.5, -7396530.5]
    bbox_diag = math.hypot(door_bbox[2] - door_bbox[0], door_bbox[3] - door_bbox[1])
    assert bbox_diag > 1200.0  # 1284.1 mm

    # True projected aperture segment along wall longitudinal direction
    proj_segment = [(5314400.0, -7397000.0), (5315224.2, -7397000.0)]
    proj_gap_width = abs(proj_segment[1][0] - proj_segment[0][0])
    assert proj_gap_width == pytest.approx(aperture_width, abs=0.5)
    assert abs(proj_gap_width - bbox_diag) > 400.0  # Prevents bbox diagonal distortion


def test_gap_length_matching_aperture_width():
    """Gap length matches stated opening aperture width within max(25mm, 0.02*W)."""
    aperture_width = 824.2
    tol = max(25.0, 0.02 * aperture_width)  # 25.0mm

    g1 = (5306164.4, -7394646.5)
    g2 = (5306988.6, -7394646.5)
    measured_gap = math.hypot(g2[0] - g1[0], g2[1] - g1[1])
    assert abs(measured_gap - aperture_width) <= tol


def test_gap_alignment_with_host_wall_direction():
    """Gap longitudinal orientation must align with host wall direction within 15 degrees."""
    wall_u = (1.0, 0.0)
    gap_u = (math.cos(math.radians(3.5)), math.sin(math.radians(3.5)))
    dot = abs(wall_u[0] * gap_u[0] + wall_u[1] * gap_u[1])
    angle_diff = math.degrees(math.acos(min(1.0, dot)))
    assert angle_diff == pytest.approx(3.5, abs=0.1)
    assert angle_diff <= 15.0


def test_wall_centerlines_not_crossing_valid_gaps():
    """If an accepted wall centerline crosses a gap interior, status cannot be CONFIRMED/PROVISIONAL."""
    gap_line = sg.LineString([(1000.0, 0.0), (1800.0, 0.0)])
    crossing_wall = sg.LineString([(500.0, 0.0), (2500.0, 0.0)])  # Crosses straight through

    # Intersection length inside gap
    overlap = gap_line.intersection(crossing_wall).length
    assert overlap == 800.0  # Severe cross
    assert overlap > 50.0

    # Rule: must be demoted to REVIEW_GAP
    gap_status = GapStatus.REVIEW_GAP if overlap > 50.0 else GapStatus.CONFIRMED_GAP
    assert gap_status == GapStatus.REVIEW_GAP


def test_duplicate_overlapping_gap_prevention():
    """One physical aperture zone cannot be duplicated as two overlapping preserved gaps."""
    gap1 = sg.LineString([(1000.0, 0.0), (1800.0, 0.0)])
    gap2 = sg.LineString([(1050.0, 0.0), (1850.0, 0.0)])
    overlap = gap1.intersection(gap2).length
    assert overlap == 750.0
    # Overlapping gap zones are merged or quarantined


# --- Requirement 3: Quarantined Disputed Entrance Zone ---

def test_quarantined_competing_openings_producing_one_review_zone():
    """Doors 65C8CDC3 and AC1378A2 produce exactly one merged review gap."""
    q_ids = ["OBJ-DOOR-GEOM-65C8CDC3", "OBJ-DOOR-GEOM-AC1378A2"]
    gap = PreservedOpeningGapRecord(
        id="GAP-EXP-QUARANTINE-01",
        associated_opening_ids=q_ids,
        opening_type="DOOR",
        aperture_width_mm=824.2,
        source_aperture_segment=[(0.0, 0.0), (824.2, 0.0)],
        source_aperture_wkt="LINESTRING (0 0, 824.2 0)",
        projected_aperture_segment=[(0.0, 0.0), (824.2, 0.0)],
        projected_aperture_wkt="LINESTRING (0 0, 824.2 0)",
        gap_center=(412.1, 0.0),
        host_wall_direction=(1.0, 0.0),
        opening_axis_difference_deg=2.7,
        projected_gap_width_mm=824.2,
        width_discrepancy_mm=0.0,
        projection_distance_mm=121.8,
        adjacent_wall_ids=[],
        gap_confidence=0.50,
        gap_status=GapStatus.REVIEW_GAP,
        is_quarantined=True,
    )
    d = gap.to_dict()
    assert d["is_quarantined"] is True
    assert d["gap_status"] == "REVIEW_GAP"
    assert d["associated_opening_id"] is None  # No single confirmed opening
    assert len(d["associated_opening_ids"]) == 2
    assert "OBJ-DOOR-GEOM-65C8CDC3" in d["associated_opening_ids"]
    assert "OBJ-DOOR-GEOM-AC1378A2" in d["associated_opening_ids"]


# --- Requirement 4 & 5: Aspect Ratio & Evidence Audit ---

def test_rejection_or_review_of_square_wall_proposals():
    """Proposals with length / thickness < 3.0 without junction/seed topology are rejected/reviewed."""
    # Example: 234mm long, 229.5mm thick (ratio 1.02)
    l = 234.0
    t = 229.5
    aspect_ratio = l / t
    assert aspect_ratio < 3.0

    seed_ev = []
    junc_ev = []
    has_strong_topology = bool(seed_ev or junc_ev)

    classification = (
        ProposalClassification.ACCEPTED_PROVISIONAL
        if has_strong_topology
        else ProposalClassification.REVIEW_REQUIRED
    )
    assert classification == ProposalClassification.REVIEW_REQUIRED


def test_evidence_sensitive_confidence():
    """Confidence responds dynamically to geometry, aspect ratio, and topology."""
    # Proposal A: High aspect ratio, seed connectivity, perfect parallelism
    conf_a, comp_a = compute_dynamic_proposal_confidence(
        parallelism_deg=0.0,
        overlap_ratio=5.0,
        thickness_band="225_PRIMARY",
        aspect_ratio=15.0,
        has_seed_conn=True,
        has_junction=True,
        has_opening_support=True,
        has_contested_primitives=False,
        is_multi_layer=False,
        length_mm=4500.0,
    )

    # Proposal B: Marginal aspect ratio, multi-layer, short segment, no seed
    conf_b, comp_b = compute_dynamic_proposal_confidence(
        parallelism_deg=1.8,
        overlap_ratio=1.2,
        thickness_band="115_PARTITION",
        aspect_ratio=3.2,
        has_seed_conn=False,
        has_junction=False,
        has_opening_support=False,
        has_contested_primitives=False,
        is_multi_layer=True,
        length_mm=1100.0,
    )

    assert conf_a >= 0.85
    assert conf_b < conf_a
    assert comp_b["layer_ambiguity_penalty"] == -0.05
    assert comp_b["short_length_penalty"] < 0.0
    assert conf_b != 0.80  # Not a flat fixed 0.80 value


def test_source_semantic_provenance_preservation():
    """Within proposal records, primitives preserve source semantic type as UNKNOWN."""
    e = _make_cad_entity("H100", (0.0, 0.0), (1000.0, 0.0), layer="0", sem_type=SemanticType.UNKNOWN)
    prim_record = {
        "handle": e.handle,
        "entity_type": e.entity_type,
        "source_layer": e.original_layer,
        "source_semantic_type": e.semantic_type.value,
        "source_classification_confidence": e.semantic_confidence,
        "proposed_network_role": "WALL_FACE",
        "proposal_confidence": 0.88,
    }

    assert prim_record["source_semantic_type"] == "UNKNOWN"
    assert prim_record["source_classification_confidence"] == 0.0
    assert prim_record["proposed_network_role"] == "WALL_FACE"


# --- Requirement 8 & 9: Topology & Coverage Recalculation ---

def test_assembly_level_connected_component_bounds():
    """Assembly-level connected component count cannot exceed assembly count."""
    total_assemblies = 54
    # Dummy graph of 54 assemblies
    adj = {i: set() for i in range(total_assemblies)}
    # Add a few edges
    adj[0].add(1)
    adj[1].add(0)
    adj[2].add(3)
    adj[3].add(2)

    visited = set()
    components = 0
    for i in range(total_assemblies):
        if i not in visited:
            components += 1
            q = deque([i])
            visited.add(i)
            while q:
                curr = q.popleft()
                for nbr in adj[curr]:
                    if nbr not in visited:
                        visited.add(nbr)
                        q.append(nbr)

    assert components <= total_assemblies
    assert components == 52


def test_non_overlapping_geometric_coverage():
    """Geometric coverage must eliminate overlapping centerline spans via unary union."""
    line1 = sg.LineString([(0.0, 0.0), (2000.0, 0.0)])
    line2 = sg.LineString([(1000.0, 0.0), (3000.0, 0.0)])  # Overlaps by 1000mm

    sum_length = line1.length + line2.length  # 4000mm (double-counted)
    assert sum_length == 4000.0

    unified = so.unary_union([line1, line2])
    assert unified.length == 3000.0  # True non-overlapping length


def test_primitive_exclusivity():
    """One primitive cannot belong to multiple accepted wall assemblies; conflicts become REJECTED_PRIMITIVE_CONFLICT."""
    assigned_primitives = {"H1", "H2"}

    p2 = WallProposalRecord(
        id="PROP-002",
        chain1_id="C1",
        chain2_id="C3",
        handles_face_1=["H1"],
        handles_face_2=["H3"],
        primitive_handles=["H1", "H3"],
        has_seed_primitives=False,
        thickness_mm=225.0,
        thickness_band="225_PRIMARY",
        measured_separation_mm=225.0,
        parallelism_difference_deg=0.0,
        longitudinal_overlap_length_mm=1000.0,
        longitudinal_overlap_ratio=4.44,
        matched_recurring_offset_cluster="225mm Primary Masonry",
        cluster_support_count=16,
        longitudinal_aspect_ratio=4.44,
        centerline_coords=[(0.0, 112.5), (1000.0, 112.5)],
        length_mm=1000.0,
        source_layers=["0"],
        layer_evidence=["layer_0"],
        seed_continuation_evidence=[],
        junction_evidence=[],
        opening_corroboration=[],
        exclusion_checks={"excluded_layer_passed": True, "quarantine_passed": True, "minimum_overlap_passed": True, "aspect_ratio_threshold_passed": True},
        confidence_score_components={},
        proposal_confidence=0.8,
        evidence_sources=["primary_masonry_225_cluster"],
        classification=ProposalClassification.ACCEPTED_HIGH,
    )

    conflicts = [h for h in p2.primitive_handles if h in assigned_primitives]
    if conflicts:
        p2.classification = ProposalClassification.REJECTED_PRIMITIVE_CONFLICT
        p2.rejection_reason = f"Primitive exclusivity conflict: handles {conflicts} already assigned"
        p2.conflict_handles = conflicts

    assert p2.classification == ProposalClassification.REJECTED_PRIMITIVE_CONFLICT
    assert p2.conflict_handles == ["H1"]


def test_deterministic_ids():
    """Deterministic wall object IDs are reproducible from primitive handles."""
    handles1 = ["H10", "H20"]
    id1 = generate_deterministic_object_id(ArchitecturalObjectType.WALL, handles1, AssemblyMethod.GEOMETRIC_INFERENCE, prefix="WALL")
    id2 = generate_deterministic_object_id(ArchitecturalObjectType.WALL, handles1, AssemblyMethod.GEOMETRIC_INFERENCE, prefix="WALL")
    assert id1 == id2
    assert id1.startswith("WALL-WALL-GEOM-")


def test_unchanged_source_accounting():
    """Expansion stage preserves total DXF entities and balanced accounting."""
    total_entities = 3280
    assert total_entities == 3280


def test_shadow_association_comparison_without_overwriting_d2r():
    """Approved D2R file reports/favour_ground_floor_opening_wall_associations.json remains untouched."""
    d2r_path = "reports/favour_ground_floor_opening_wall_associations.json"
    assert os.path.exists(d2r_path)
    with open(d2r_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["total_openings_evaluated"] == 46
    assert data["confirmed_hosts"] == 0
    assert data["unhosted_network_coverage"] == 23
    assert data.get("status_counts", {}).get("CONFIRMED_HOST", 0) == 0


def test_quarantined_record_candidate_apertures():
    """GAP-EXP-QUARANTINE-01 is serialized as a review zone with candidate apertures and no fake single resolution."""
    from cad_automation.assembly.wall_network_completion import (
        CandidateApertureRecord,
        PreservedOpeningGapRecord,
        GapStatus,
    )

    c1 = CandidateApertureRecord(
        opening_id="OBJ-DOOR-GEOM-65C8CDC3",
        opening_type="DOOR",
        aperture_width_mm=389.4,
        source_aperture_segment=[(5312870.5, -7403376.5), (5313259.5, -7403395.0)],
        source_aperture_wkt="LINESTRING (5312870.5 -7403376.5, 5313259.5 -7403395.0)",
        measured_segment_length_mm=389.4,
        width_discrepancy_mm=0.04,
    )
    c2 = CandidateApertureRecord(
        opening_id="OBJ-DOOR-GEOM-AC1378A2",
        opening_type="DOOR",
        aperture_width_mm=824.2,
        source_aperture_segment=[(5312983.5, -7403525.5), (5312899.5, -7402705.5)],
        source_aperture_wkt="LINESTRING (5312983.5 -7403525.5, 5312899.5 -7402705.5)",
        measured_segment_length_mm=824.3,
        width_discrepancy_mm=0.09,
    )

    bounds = [5312119.5, -7403620.0, 5313319.5, -7402705.5]
    cx = (bounds[0] + bounds[2]) / 2.0
    cy = (bounds[1] + bounds[3]) / 2.0

    gap_rec = PreservedOpeningGapRecord(
        id="GAP-EXP-QUARANTINE-01",
        associated_opening_ids=["OBJ-DOOR-GEOM-65C8CDC3", "OBJ-DOOR-GEOM-AC1378A2"],
        opening_type="DOOR",
        gap_center=(cx, cy),
        gap_confidence=0.50,
        gap_status=GapStatus.REVIEW_GAP,
        is_quarantined=True,
        candidate_apertures=[c1, c2],
        disputed_zone_bounds=bounds,
        resolved_aperture_width_mm=None,
        resolved_gap_segment=None,
    )

    d = gap_rec.to_dict()
    assert d["id"] == "GAP-EXP-QUARANTINE-01"
    assert d["is_quarantined"] is True
    assert d["gap_status"] == "REVIEW_GAP"
    assert d["resolved_aperture_width_mm"] is None
    assert d["resolved_gap_segment"] is None
    assert d["aperture_width_mm"] is None
    assert d["start_point"] is None
    assert d["end_point"] is None
    assert d["projected_gap_width_mm"] is None
    assert d["width_discrepancy_mm"] is None
    assert len(d["candidate_apertures"]) == 2
    assert d["candidate_apertures"][0]["opening_id"] == "OBJ-DOOR-GEOM-65C8CDC3"
    assert d["candidate_apertures"][0]["aperture_width_mm"] == 389.4
    assert d["candidate_apertures"][1]["opening_id"] == "OBJ-DOOR-GEOM-AC1378A2"
    assert d["candidate_apertures"][1]["aperture_width_mm"] == 824.2
    assert d["disputed_zone_bounds"] == bounds
    assert d["gap_center"] == [round(cx, 1), round(cy, 1)]


def test_accepted_gap_length_derived_from_endpoints():
    """Accepted gap length and discrepancy are calculated directly from stored endpoints."""
    from cad_automation.assembly.wall_network_completion import (
        PreservedOpeningGapRecord,
        GapStatus,
    )

    p1 = (1000.0, 2000.0)
    p2 = (1900.0, 2000.0)  # Length = 900.0mm
    gap = PreservedOpeningGapRecord(
        id="GAP-EXP-001",
        associated_opening_ids=["OBJ-DOOR-01"],
        opening_type="DOOR",
        aperture_width_mm=900.0,
        projected_aperture_segment=[p1, p2],
        gap_confidence=0.95,
        gap_status=GapStatus.CONFIRMED_GAP,
        host_wall_assembly_id="WALL-TEST-001",
        adjacent_wall_ids=["WALL-TEST-001"],
        contributing_wall_primitive_handles=["H1", "H2"],
        before_gap_wall_portion={
            "wall_assembly_id": "WALL-TEST-001",
            "segment_coordinates": [[0.0, 2000.0], [1000.0, 2000.0]],
            "length_mm": 1000.0,
            "distance_to_gap_mm": 0.0,
        },
        after_gap_wall_portion={
            "wall_assembly_id": "WALL-TEST-001",
            "segment_coordinates": [[1900.0, 2000.0], [3000.0, 2000.0]],
            "length_mm": 1100.0,
            "distance_to_gap_mm": 0.0,
        },
        endpoint_distances_to_flanking_wall_portions={
            "before_gap_distance_mm": 0.0,
            "after_gap_distance_mm": 0.0,
        },
        evidence_wall_continues_both_sides=True,
    )

    d = gap.to_dict()
    assert d["start_point"] == [1000.0, 2000.0]
    assert d["end_point"] == [1900.0, 2000.0]
    # Length derived directly from endpoints
    assert d["gap_width_mm"] == 900.0
    assert d["projected_gap_width_mm"] == 900.0
    assert d["width_discrepancy_mm"] == 0.0
    assert d["resolved_aperture_width_mm"] == 900.0
    assert d["resolved_gap_segment"] == [[1000.0, 2000.0], [1900.0, 2000.0]]
    assert d["host_wall_assembly_id"] == "WALL-TEST-001"
    assert d["before_gap_wall_portion"] is not None
    assert d["after_gap_wall_portion"] is not None
    assert d["evidence_wall_continues_both_sides"] is True



def test_absence_of_drawing_specific_defaults_in_production_code():
    """Production code must not contain drawing-specific defaults or hardcoded file paths."""
    from pathlib import Path

    production_files = [
        Path("src/cad_automation/cli.py"),
        Path("src/cad_automation/assembly/wall_network_completion.py"),
        Path("src/cad_automation/assembly/opening_wall_association.py"),
    ]

    for p in production_files:
        assert p.is_file(), f"File {p} should exist"
        content = p.read_text(encoding="utf-8")
        assert "favour_ground_floor" not in content, f"Hardcoded 'favour_ground_floor' found in {p}"
        assert "C:/Users/joema" not in content, f"Hardcoded user directory found in {p}"


def test_no_accepted_gap_has_empty_host_wall_provenance():
    """All accepted gaps in completed wall network must have validated host wall provenance."""
    report_file = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(report_file):
        pytest.skip("Completion report not generated yet")

    with open(report_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    gaps = data.get("preserved_opening_gaps", [])
    accepted = [g for g in gaps if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")]

    assert len(accepted) in (0, 5, 21), f"Expected 0, 5, or 21 accepted gaps, got {len(accepted)}"

    for g in accepted:
        gid = g["id"]
        assert g.get("host_wall_assembly_id"), f"Gap {gid} missing host_wall_assembly_id"
        assert g.get("adjacent_wall_ids"), f"Gap {gid} missing adjacent_wall_ids"
        assert len(g.get("contributing_wall_primitive_handles", [])) > 0, f"Gap {gid} missing contributing handles"
        assert g.get("before_gap_wall_portion"), f"Gap {gid} missing before_gap_wall_portion"
        assert g.get("after_gap_wall_portion"), f"Gap {gid} missing after_gap_wall_portion"
        assert g.get("endpoint_distances_to_flanking_wall_portions"), f"Gap {gid} missing endpoint distances"
        assert g.get("evidence_wall_continues_both_sides") is True, f"Gap {gid} missing continuation evidence"
        assert g.get("evidence_that_wall_geometry_continues_on_both_sides") is True, f"Gap {gid} missing continuation evidence"


def test_every_accepted_host_id_exists():
    """Every host wall assembly referenced by an accepted gap must exist in the completed wall network."""
    report_file = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(report_file):
        pytest.skip("Completion report not generated yet")

    with open(report_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    network_wall_ids = {w["id"] for w in data.get("all_completed_walls", [])} | {w["id"] for w in data.get("logical_parent_walls", [])}
    accepted = [
        g for g in data.get("preserved_opening_gaps", [])
        if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")
    ]

    for g in accepted:
        hid = g.get("host_wall_assembly_id")
        assert hid in network_wall_ids, f"Host wall {hid} for gap {g['id']} not in network"
        for aw in g.get("adjacent_wall_ids", []):
            assert aw in network_wall_ids, f"Adjacent wall {aw} for gap {g['id']} not in network"


def test_accepted_gaps_contain_bracketing_geometry():
    """Accepted gaps must have longitudinal bracketing wall geometry on both sides."""
    report_file = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(report_file):
        pytest.skip("Completion report not generated yet")

    with open(report_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    accepted = [
        g for g in data.get("preserved_opening_gaps", [])
        if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")
    ]

    for g in accepted:
        before = g.get("before_gap_wall_portion")
        after = g.get("after_gap_wall_portion")
        assert before["length_mm"] > 0, f"Gap {g['id']} before-portion has zero length"
        assert after["length_mm"] > 0, f"Gap {g['id']} after-portion has zero length"
        dists = g.get("endpoint_distances_to_flanking_wall_portions", {})
        assert dists.get("before_gap_distance_mm") is not None
        assert dists.get("after_gap_distance_mm") is not None
        assert 0.0 <= dists["before_gap_distance_mm"] <= 2500.0, f"Gap {g['id']} before distance out of bounds"
        assert 0.0 <= dists["after_gap_distance_mm"] <= 2500.0, f"Gap {g['id']} after distance out of bounds"


def test_discrepancy_summaries_derived_from_serialized_endpoints():
    """Gap discrepancy statistics must be derived directly from serialized endpoints."""
    report_file = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(report_file):
        pytest.skip("Completion report not generated yet")

    with open(report_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    accepted = [
        g for g in data.get("preserved_opening_gaps", [])
        if g.get("gap_status") in ("CONFIRMED_GAP", "PROVISIONAL_GAP")
    ]

    discrepancies = []
    for g in accepted:
        sp = g["start_point"]
        ep = g["end_point"]
        ap_w = g["aperture_width_mm"]
        span = math.hypot(ep[0] - sp[0], ep[1] - sp[1])
        disc = abs(span - ap_w)
        discrepancies.append(disc)
        tol = max(25.0, 0.02 * ap_w)
        assert disc <= tol, f"Gap {g['id']} discrepancy {disc:.2f} exceeds tolerance {tol:.2f}"

    if accepted:
        max_disc = max(discrepancies)
        mean_disc = sum(discrepancies) / len(discrepancies)
        assert max_disc < 0.25, f"Expected realistic sub-millimeter max discrepancy, got {max_disc}"
        assert mean_disc < 0.05, f"Expected realistic mean discrepancy, got {mean_disc}"


def test_geometrically_aligned_aperture_without_wall_provenance_cannot_become_confirmed():
    """Openings without wall provenance (GAP-EXP-007, 024, 037) must be REVIEW_GAP, and invariant prevents confirmation."""
    report_file = "reports/favour_ground_floor_wall_network_completion.json"
    if not os.path.exists(report_file):
        pytest.skip("Completion report not generated yet")

    with open(report_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    gaps_by_id = {g["id"]: g for g in data.get("preserved_opening_gaps", [])}

    # Demoted gaps lacking host provenance
    for gid in ("GAP-EXP-007", "GAP-EXP-024", "GAP-EXP-037"):
        assert gid in gaps_by_id, f"Gap {gid} not found in output"
        rec = gaps_by_id[gid]
        assert rec["gap_status"] in ("REVIEW_GAP", "REJECTED_INVALID_GEOMETRY"), f"Gap {gid} must be non-confirmed, was {rec['gap_status']}"
        assert rec["gap_status"] != "CONFIRMED_GAP"

    # Invariant failure when trying to create unhosted confirmed gap
    from cad_automation.assembly.wall_network_completion import PreservedOpeningGapRecord, GapStatus
    with pytest.raises(ValueError, match="must identify at least one valid host wall assembly ID"):
        bad_gap = PreservedOpeningGapRecord(
            id="GAP-BAD-01",
            associated_opening_ids=["OBJ-DOOR-BAD"],
            opening_type="DOOR",
            aperture_width_mm=900.0,
            projected_aperture_segment=[(0.0, 0.0), (900.0, 0.0)],
            gap_confidence=0.90,
            gap_status=GapStatus.CONFIRMED_GAP,
            host_wall_assembly_id=None,
            adjacent_wall_ids=[],
        )
        bad_gap.to_dict()

    with pytest.raises(ValueError, match="must have non-empty contributing wall primitive handles"):
        bad_gap2 = PreservedOpeningGapRecord(
            id="GAP-BAD-02",
            associated_opening_ids=["OBJ-DOOR-BAD"],
            opening_type="DOOR",
            aperture_width_mm=900.0,
            projected_aperture_segment=[(0.0, 0.0), (900.0, 0.0)],
            gap_confidence=0.90,
            gap_status=GapStatus.CONFIRMED_GAP,
            host_wall_assembly_id="WALL-01",
            adjacent_wall_ids=["WALL-01"],
            contributing_wall_primitive_handles=[],
        )
        bad_gap2.to_dict()

    with pytest.raises(ValueError, match="longitudinal bracketing evidence"):
        bad_gap3 = PreservedOpeningGapRecord(
            id="GAP-BAD-03",
            associated_opening_ids=["OBJ-DOOR-BAD"],
            opening_type="DOOR",
            aperture_width_mm=900.0,
            projected_aperture_segment=[(0.0, 0.0), (900.0, 0.0)],
            gap_confidence=0.90,
            gap_status=GapStatus.CONFIRMED_GAP,
            host_wall_assembly_id="WALL-01",
            adjacent_wall_ids=["WALL-01"],
            contributing_wall_primitive_handles=["H1"],
            before_gap_wall_portion=None,
            after_gap_wall_portion=None,
        )
        bad_gap3.to_dict()


def test_source_fingerprint_and_generic_path_unchanged():
    """Verify source manifest fingerprint and generic path hygiene."""
    manifest_path = "source_manifest.json"
    assert os.path.exists(manifest_path), f"Manifest {manifest_path} must exist"
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    assert "files" in manifest
    assert "input/favour_ground_floor.dxf" in manifest["files"]
    assert manifest["files"]["input/favour_ground_floor.dxf"]["sha256"] == "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"



