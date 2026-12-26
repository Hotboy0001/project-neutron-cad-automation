"""Unit and regression tests for Phase 1.5D1 Opening Clustering."""

import json
import math
import shapely.geometry as sg
from shapely.ops import unary_union
import pytest

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyContext,
    AssemblyMethod,
    DuplicatePrimitiveMembershipError,
    OpeningType,
    PrimitiveProvenance,
    ArchitecturalOpening,
    WallAssembly,
    generate_deterministic_object_id,
)
from cad_automation.assembly.opening_clustering import (
    OpeningClusterer,
    OpeningDiagnosticMetrics,
    OpeningDiagnosticResult,
    OpeningVisualizer,
)
from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticType


def _make_line(handle: str, p1: tuple[float, float], p2: tuple[float, float], layer: str, sem_type: SemanticType) -> CADEntity:
    ent = CADEntity(
        handle=handle,
        original_layer=layer,
        entity_type="LINE",
        source_filename="test.dxf",
        original_coordinates=[(p1[0], p1[1]), (p2[0], p2[1])],
        normalized_coordinates=[(p1[0], p1[1]), (p2[0], p2[1])],
        normalized_geometry=sg.LineString([p1, p2]),
        semantic_type=sem_type,
        semantic_confidence=1.0,
    )
    return ent


def _make_arc(handle: str, center: tuple[float, float], radius: float, start_deg: float, end_deg: float, layer: str, sem_type: SemanticType) -> CADEntity:
    steps = 16
    sa_rad = math.radians(start_deg)
    ea_rad = math.radians(end_deg)
    if ea_rad < sa_rad:
        ea_rad += 2 * math.pi
    pts = [
        (
            center[0] + radius * math.cos(sa_rad + (ea_rad - sa_rad) * (i / steps)),
            center[1] + radius * math.sin(sa_rad + (ea_rad - sa_rad) * (i / steps)),
        )
        for i in range(steps + 1)
    ]
    ent = CADEntity(
        handle=handle,
        original_layer=layer,
        entity_type="ARC",
        source_filename="test.dxf",
        original_coordinates=[center],
        normalized_coordinates=[center],
        normalized_geometry=sg.LineString(pts),
        semantic_type=sem_type,
        semantic_confidence=1.0,
        raw_attribs={
            "center": center,
            "radius": radius,
            "start_angle": start_deg,
            "end_angle": end_deg,
        },
    )
    return ent


def test_door_one_arc_several_lines():
    """1. One door represented by one swing arc and several frame lines."""
    clusterer = OpeningClusterer()
    # Arc radius 800 at center (1000, 2000)
    arc = _make_arc("D_ARC1", (1000.0, 2000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    # Hinge line, leaf line, jamb lines
    l1 = _make_line("D_L1", (1000.0, 2000.0), (1800.0, 2000.0), "DOORS", SemanticType.DOOR)
    l2 = _make_line("D_L2", (1000.0, 2000.0), (1000.0, 2800.0), "DOORS", SemanticType.DOOR)
    l3 = _make_line("D_L3", (950.0, 1950.0), (950.0, 2050.0), "DOORS", SemanticType.DOOR)
    l4 = _make_line("D_L4", (1850.0, 1950.0), (1850.0, 2050.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, l1, l2, l3, l4])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    assert door.opening_type == OpeningType.DOOR
    assert door.leaf_count == 1
    assert len(door.primitives) == 5
    assert len(res.unassigned_primitives) == 0
    assert door.width_mm == pytest.approx(800.0, abs=5.0)


def test_multiple_components_become_one_door_assembly():
    """2. Multiple components becoming one door assembly."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_ARC", (5000.0, 5000.0), 850.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    lines = [
        _make_line(f"D_L{i}", (5000.0 + i * 20, 5000.0), (5000.0 + i * 20, 5200.0), "DOORS", SemanticType.DOOR)
        for i in range(10)
    ]
    res = clusterer.cluster_openings([arc] + lines)
    assert len(res.door_openings) == 1
    assert len(res.door_openings[0].primitives) == 11
    assert res.door_openings[0].assembly_method == AssemblyMethod.GEOMETRIC_INFERENCE


def test_two_adjacent_doors_remain_separate():
    """3. Two adjacent doors remaining separate along a corridor."""
    clusterer = OpeningClusterer()
    # Door A at X=1000
    arc_a = _make_arc("DA_ARC", (1000.0, 2000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    la1 = _make_line("DA_L1", (1000.0, 2000.0), (1800.0, 2000.0), "DOORS", SemanticType.DOOR)
    la2 = _make_line("DA_L2", (1000.0, 2000.0), (1000.0, 2800.0), "DOORS", SemanticType.DOOR)

    # Door B at X=3500 (1.7m separation)
    arc_b = _make_arc("DB_ARC", (3500.0, 2000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    lb1 = _make_line("DB_L1", (3500.0, 2000.0), (4300.0, 2000.0), "DOORS", SemanticType.DOOR)
    lb2 = _make_line("DB_L2", (3500.0, 2000.0), (3500.0, 2800.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc_a, la1, la2, arc_b, lb1, lb2])
    assert len(res.door_openings) == 2
    handles_a = set(res.door_openings[0].primitive_handles)
    handles_b = set(res.door_openings[1].primitive_handles)
    assert handles_a.isdisjoint(handles_b)
    assert len(res.unassigned_primitives) == 0


def test_double_leaf_door_becomes_one_opening():
    """4. A genuine double-leaf door becoming one opening with two leaves."""
    clusterer = OpeningClusterer()
    # Leaf 1 at (2000, 2000) swinging left with radius 800mm
    arc1 = _make_arc("D1_ARC", (2000.0, 2000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    # Leaf 2 at (3600, 2000) swinging right with radius 800mm (centers separated by 1600mm = sum of radii)
    arc2 = _make_arc("D2_ARC", (3600.0, 2000.0), 800.0, 90.0, 180.0, "DOORS", SemanticType.DOOR)
    l_thresh = _make_line("DL_TH", (2000.0, 2000.0), (3600.0, 2000.0), "DOORS", SemanticType.DOOR)
    l_jamb1 = _make_line("DL_J1", (1950.0, 1950.0), (1950.0, 2050.0), "DOORS", SemanticType.DOOR)
    l_jamb2 = _make_line("DL_J2", (3650.0, 1950.0), (3650.0, 2050.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, arc2, l_thresh, l_jamb1, l_jamb2])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    assert door.leaf_count == 2
    assert len(door.hinge_points) == 2
    assert door.width_mm == pytest.approx(1600.0, abs=10.0)
    assert len(door.primitives) == 5



def test_door_without_swing_arc():
    """5. A cased opening door without a swing arc."""
    clusterer = OpeningClusterer()
    # Parallel jamb lines separated by 900mm
    jamb1 = _make_line("CJ_1", (1000.0, 1000.0), (1000.0, 1225.0), "DOORS", SemanticType.DOOR)
    jamb2 = _make_line("CJ_2", (1900.0, 1000.0), (1900.0, 1225.0), "DOORS", SemanticType.DOOR)
    head1 = _make_line("CJ_3", (1000.0, 1000.0), (1900.0, 1000.0), "DOORS", SemanticType.DOOR)
    head2 = _make_line("CJ_4", (1000.0, 1225.0), (1900.0, 1225.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([jamb1, jamb2, head1, head2])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    assert door.opening_type == OpeningType.DOOR
    assert door.leaf_count == 0
    assert door.width_mm == pytest.approx(900.0, abs=5.0)


def test_one_multiline_window_becomes_one_assembly():
    """6. One multi-line window becoming one assembly."""
    clusterer = OpeningClusterer()
    # 4 horizontal glazing/frame lines and 2 vertical returns
    w_lines = [
        _make_line(f"W_H{i}", (3000.0, 4000.0 + i * 40), (4200.0, 4000.0 + i * 40), "WINDOWS", SemanticType.WINDOW)
        for i in range(4)
    ] + [
        _make_line("W_V1", (3000.0, 4000.0), (3000.0, 4120.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("W_V2", (4200.0, 4000.0), (4200.0, 4120.0), "WINDOWS", SemanticType.WINDOW),
    ]
    res = clusterer.cluster_openings(w_lines)
    assert len(res.window_openings) == 1
    win = res.window_openings[0]
    assert win.opening_type == OpeningType.WINDOW
    assert win.width_mm == pytest.approx(1200.0, abs=5.0)
    assert len(win.primitives) == 6


def test_adjacent_windows_remain_separate():
    """7. Adjacent windows along the same exterior wall remaining separate."""
    clusterer = OpeningClusterer()
    # Window A: X=1000 to 2000
    win_a = [
        _make_line("WA_1", (1000.0, 5000.0), (2000.0, 5000.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("WA_2", (1000.0, 5225.0), (2000.0, 5225.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("WA_3", (1000.0, 5000.0), (1000.0, 5225.0), "WINDOWS", SemanticType.WINDOW),
    ]
    # Window B: X=3500 to 4500 (separated by 1500mm solid wall)
    win_b = [
        _make_line("WB_1", (3500.0, 5000.0), (4500.0, 5000.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("WB_2", (3500.0, 5225.0), (4500.0, 5225.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("WB_3", (3500.0, 5000.0), (3500.0, 5225.0), "WINDOWS", SemanticType.WINDOW),
    ]
    res = clusterer.cluster_openings(win_a + win_b)
    assert len(res.window_openings) == 2
    handles_a = set(res.window_openings[0].primitive_handles)
    handles_b = set(res.window_openings[1].primitive_handles)
    assert handles_a.isdisjoint(handles_b)


def test_anisotropic_window_clustering():
    """8. Anisotropic window clustering: narrow depth across wall, wide longitudinal span."""
    clusterer = OpeningClusterer()
    lines = [
        _make_line("AN_1", (2000.0, 1000.0), (3500.0, 1000.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("AN_2", (2000.0, 1250.0), (3500.0, 1250.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("AN_3", (2000.0, 1000.0), (2000.0, 1250.0), "WINDOWS", SemanticType.WINDOW),
        _make_line("AN_4", (3500.0, 1000.0), (3500.0, 1250.0), "WINDOWS", SemanticType.WINDOW),
    ]
    res = clusterer.cluster_openings(lines)
    assert len(res.window_openings) == 1
    win = res.window_openings[0]
    assert win.width_mm == pytest.approx(1500.0, abs=5.0)
    assert win.frame_depth_mm == pytest.approx(250.0, abs=5.0)
    assert win.orientation_deg == 0.0


def test_block_instance_isolation():
    """9. Block-instance isolation: distinct insertions remain separate."""
    clusterer = OpeningClusterer()
    # Two INSERT entities representing doors at different locations
    b1 = CADEntity(
        handle="BLK_D1",
        original_layer="DOORS",
        entity_type="INSERT",
        source_filename="test.dxf",
        original_coordinates=[(1000.0, 1000.0)],
        block_name="DOOR_900",
        normalized_coordinates=[(1000.0, 1000.0)],
        normalized_geometry=sg.Point(1000.0, 1000.0).buffer(450.0),
        semantic_type=SemanticType.DOOR,
        semantic_confidence=1.0,
        raw_attribs={"insert": (1000.0, 1000.0), "owner_handle": "OWN1"},
    )
    b2 = CADEntity(
        handle="BLK_D2",
        original_layer="DOORS",
        entity_type="INSERT",
        source_filename="test.dxf",
        original_coordinates=[(5000.0, 1000.0)],
        block_name="DOOR_900",
        normalized_coordinates=[(5000.0, 1000.0)],
        normalized_geometry=sg.Point(5000.0, 1000.0).buffer(450.0),
        semantic_type=SemanticType.DOOR,
        semantic_confidence=1.0,
        raw_attribs={"insert": (5000.0, 1000.0), "owner_handle": "OWN2"},
    )
    res = clusterer.cluster_openings([b1, b2])
    assert len(res.door_openings) == 2
    assert res.door_openings[0].assembly_method == AssemblyMethod.BLOCK_INSTANCE
    assert res.door_openings[1].assembly_method == AssemblyMethod.BLOCK_INSTANCE
    assert res.door_openings[0].id != res.door_openings[1].id


def test_deterministic_assembly_ids():
    """10. Deterministic assembly IDs invariant to input ordering."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_A", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    l2 = _make_line("D_2", (1000.0, 1000.0), (1000.0, 1800.0), "DOORS", SemanticType.DOOR)

    res1 = clusterer.cluster_openings([arc, l1, l2])
    res2 = clusterer.cluster_openings([l2, arc, l1])  # Shuffled order

    assert res1.door_openings[0].id == res2.door_openings[0].id


def test_complete_primitive_provenance():
    """11. Complete primitive provenance preserved on every contributing primitive."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_PROV", (2000.0, 3000.0), 900.0, 0.0, 90.0, "A-DOOR", SemanticType.DOOR)
    l1 = _make_line("L_PROV", (2000.0, 3000.0), (2900.0, 3000.0), "A-DOOR", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, l1])
    door = res.door_openings[0]
    assert len(door.primitives) == 2
    for p in door.primitives:
        assert isinstance(p, PrimitiveProvenance)
        assert p.handle in ("D_PROV", "L_PROV")
        assert p.source_layer == "A-DOOR"
        assert p.primitive_semantic_type == "DOOR"
        assert p.classification_confidence == 1.0


def test_duplicate_membership_prevention():
    """12. Duplicate primitive membership prevented in AssemblyContext."""
    ctx = AssemblyContext()
    p1 = PrimitiveProvenance(handle="E1", entity_type="LINE", source_layer="DOOR", primitive_semantic_type="DOOR", classification_confidence=1.0)
    p2 = PrimitiveProvenance(handle="E2", entity_type="LINE", source_layer="DOOR", primitive_semantic_type="DOOR", classification_confidence=1.0)

    d1 = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.DOOR,
        opening_type=OpeningType.DOOR,
        primitives=[p1, p2],
        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
    )
    ctx.add_object(d1)

    # Attempt to create conflicting object claiming E2
    d2 = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.DOOR,
        opening_type=OpeningType.DOOR,
        primitives=[p2],
        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
    )
    with pytest.raises(DuplicatePrimitiveMembershipError):
        ctx.add_object(d2, reject_duplicates=True)


def test_uncertain_primitive_preservation():
    """13. Uncertain primitive preserved in unassigned list rather than forced into cluster."""
    clusterer = OpeningClusterer()
    # A single isolated line 10 meters away from any opening
    iso_line = _make_line("ISO_1", (100000.0, 100000.0), (100100.0, 100000.0), "WINDOWS", SemanticType.WINDOW)
    res = clusterer.cluster_openings([iso_line])
    assert len(res.window_openings) == 0
    assert len(res.unassigned_primitives) == 1
    assert res.unassigned_primitives[0].handle == "ISO_1"


def test_missing_wall_network_coverage_not_penalizing():
    """14. Absence of nearby wall assembly does not reduce opening confidence or emit error."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_WALL_TEST", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_W_L1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)

    # No wall network provided
    res = clusterer.cluster_openings([arc, l1], wall_network_result=None)
    door = res.door_openings[0]
    assert door.host_wall_id is None
    assert door.provisional_host_wall_id is None
    assert door.is_provisional_host is False
    assert door.assembly_confidence >= 0.90  # Confident opening not penalized


def test_serialization_and_diagnostics():
    """15. Serialization to JSON and visual SVG generation."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_JSON", (2000.0, 2000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_JL1", (2000.0, 2000.0), (2800.0, 2000.0), "DOORS", SemanticType.DOOR)
    w1 = _make_line("W_JL1", (5000.0, 5000.0), (6000.0, 5000.0), "WINDOWS", SemanticType.WINDOW)
    w2 = _make_line("W_JL2", (5000.0, 5200.0), (6000.0, 5200.0), "WINDOWS", SemanticType.WINDOW)
    w3 = _make_line("W_JL3", (5000.0, 5000.0), (5000.0, 5200.0), "WINDOWS", SemanticType.WINDOW)

    res = clusterer.cluster_openings([arc, l1, w1, w2, w3])
    data = res.to_dict()

    # Verify JSON serializability
    json_str = json.dumps(data)
    assert len(json_str) > 0
    assert "door_metrics" in data
    assert "window_metrics" in data
    assert data["total_openings_count"] == 2

    # Verify visualizer
    vis = OpeningVisualizer()
    svg = vis.render_svg(res)
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "door_openings" not in svg  # SVG uses opening_assemblies
    assert 'id="opening_assemblies"' in svg


def test_double_leaf_rejection_small_hinge_separation():
    """16. Two arcs with hinge separation < 400 mm are rejected as double leaf."""
    clusterer = OpeningClusterer()
    # Two arcs with hinges at (1000, 1000) and (1200, 1000) - separation 200 mm < 400 mm
    arc1 = _make_arc("D_ARC1", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    arc2 = _make_arc("D_ARC2", (1200.0, 1000.0), 800.0, 90.0, 180.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_L1", (1000.0, 1000.0), (1000.0, 1800.0), "DOORS", SemanticType.DOOR)
    l2 = _make_line("D_L2", (1200.0, 1000.0), (1200.0, 1800.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, arc2, l1, l2])
    # Must NOT form a double leaf door
    for door in res.door_openings:
        assert door.leaf_count == 1
        assert "hinge separation" in str(door.reasons_for_rejecting_double_leaf).lower() or len(res.door_openings) == 2


def test_double_leaf_rejection_radius_mismatch():
    """17. Two arcs with unequal radii (> 25% difference) are rejected as double leaf."""
    clusterer = OpeningClusterer()
    # Arc 1: radius 900, Arc 2: radius 400. Distance between hinges 1300 mm.
    arc1 = _make_arc("D_ARC1", (1000.0, 1000.0), 900.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    arc2 = _make_arc("D_ARC2", (2300.0, 1000.0), 400.0, 90.0, 180.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_L1", (1000.0, 1000.0), (1000.0, 1900.0), "DOORS", SemanticType.DOOR)
    l2 = _make_line("D_L2", (2300.0, 1000.0), (2300.0, 1400.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, arc2, l1, l2])
    for door in res.door_openings:
        assert door.leaf_count == 1


def test_frame_depth_excluding_swing_extent():
    """18. Door frame depth is bounded by wall jamb thickness (<= 400 mm) and excludes swing radius."""
    clusterer = OpeningClusterer()
    # Door with 900 mm swing radius and jamb return lines of 225 mm
    arc = _make_arc("D_ARC", (1000.0, 2000.0), 900.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    leaf = _make_line("D_LEAF", (1000.0, 2000.0), (1900.0, 2000.0), "DOORS", SemanticType.DOOR)
    # Jamb return lines (225 mm thick)
    jamb1 = _make_line("D_JAMB1", (980.0, 1887.5), (980.0, 2112.5), "DOORS", SemanticType.DOOR)
    jamb2 = _make_line("D_JAMB2", (1920.0, 1887.5), (1920.0, 2112.5), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, leaf, jamb1, jamb2])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    # Frame depth must be ~225 mm, NOT 900 mm or bbox depth
    assert door.frame_depth_mm <= 400.0
    assert door.frame_depth_mm == pytest.approx(225.0, abs=10.0)
    assert door.width_mm <= (door.frame_depth_mm**2 + (door.width_mm + 100)**2)**0.5
    assert len(door.geometry_invariant_failures) == 0


def test_window_confidence_calibration():
    """19. Windows with explicit outer frame returns receive HIGH confidence; parallel glazing only receive MEDIUM."""
    clusterer = OpeningClusterer()
    # Window 1: with returns (glazing lines + transverse end caps)
    w1_g1 = _make_line("W1_G1", (1000.0, 1000.0), (2200.0, 1000.0), "WINDOWS", SemanticType.WINDOW)
    w1_g2 = _make_line("W1_G2", (1000.0, 1150.0), (2200.0, 1150.0), "WINDOWS", SemanticType.WINDOW)
    w1_c1 = _make_line("W1_C1", (1000.0, 1000.0), (1000.0, 1150.0), "WINDOWS", SemanticType.WINDOW)
    w1_c2 = _make_line("W1_C2", (2200.0, 1000.0), (2200.0, 1150.0), "WINDOWS", SemanticType.WINDOW)

    # Window 2: glazing lines only, no explicit returns
    w2_g1 = _make_line("W2_G1", (5000.0, 1000.0), (6200.0, 1000.0), "WINDOWS", SemanticType.WINDOW)
    w2_g2 = _make_line("W2_G2", (5000.0, 1150.0), (6200.0, 1150.0), "WINDOWS", SemanticType.WINDOW)

    res = clusterer.cluster_openings([w1_g1, w1_g2, w1_c1, w1_c2, w2_g1, w2_g2])
    assert len(res.window_openings) == 2
    w1 = next(w for w in res.window_openings if "W1_G1" in [p.handle for p in w.primitives])
    w2 = next(w for w in res.window_openings if "W2_G1" in [p.handle for p in w.primitives])

    assert w1.has_explicit_outer_frame is True
    assert w1.confidence_band == "HIGH"

    assert w2.has_explicit_outer_frame is False
    assert w2.confidence_band == "MEDIUM"


def test_opening_geometry_invariant_enforcement():
    """20. Opening invariant: width_mm <= bbox diagonal is strictly validated."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_ARC_INV", (3000.0, 3000.0), 900.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_L_INV", (3000.0, 3000.0), (3900.0, 3000.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, l1])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    # Check invariant
    poly = sg.box(*door.bounding_box)
    diag = ((poly.bounds[2] - poly.bounds[0])**2 + (poly.bounds[3] - poly.bounds[1])**2)**0.5
    assert door.width_mm <= diag + 1e-3
    assert len(door.geometry_invariant_failures) == 0


def test_unassigned_primitive_tracking():
    """21. Primitives that do not satisfy positive membership evidence are retained with clear reasons."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_ARC_OK", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    leaf = _make_line("D_LEAF_OK", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    # Stray line near the door (e.g. 50mm tick mark) but outside jamb/threshold/leaf/arc tolerance
    stray = _make_line("D_STRAY", (1200.0, 800.0), (1250.0, 800.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, leaf, stray])
    assert len(res.door_openings) == 1
    assert any(u.handle == "D_STRAY" for u in res.unassigned_primitives)
    # Stray line should be documented in unassigned primitives
    assert len(res.unassigned_primitives) >= 1


def test_cross_assembly_collision_audit_review_required():
    """22. Two overlapping door assemblies with close centers are audited as REVIEW_REQUIRED."""
    clusterer = OpeningClusterer()
    # Door 1: 800mm door at (1000, 1000)
    arc1 = _make_arc("D1_ARC", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D1_L1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    j1 = _make_line("D1_J1", (980.0, 890.0), (980.0, 1115.0), "DOORS", SemanticType.DOOR)
    # Door 2: overlapping door at center (1300, 1000) - center dist 300mm, bbox overlap
    arc2 = _make_arc("D2_ARC", (1300.0, 1000.0), 400.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l2 = _make_line("D2_L2", (1300.0, 1000.0), (1700.0, 1000.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, l1, j1, arc2, l2])
    assert len(res.door_openings) == 2
    # Check collision audit
    assert len(res.door_cross_assembly_audit) >= 1
    audit = res.door_cross_assembly_audit[0]
    assert audit["disposition"] == "REVIEW_REQUIRED"
    assert audit["bbox_intersection"] is True

    # Check confidence caps
    d_review = next(d for d in res.door_openings if d.width_mm < 600)
    assert d_review.confidence_band == "REVIEW"
    assert d_review.assembly_confidence <= 0.50
    assert any("collision" in str(r).lower() for r in d_review.uncertainty_reasons)


def test_legitimate_adjacent_doors_remain_separate():
    """23. Legitimate adjacent doors separated by a wall pier are audited as VALID_ADJACENT_DOORS."""
    clusterer = OpeningClusterer()
    # Door 1 at (1000, 1000), Door 2 at (2400, 1000) - center dist 1400mm, non-overlapping bboxes
    arc1 = _make_arc("D1_ARC", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D1_L1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    j1 = _make_line("D1_J1", (980.0, 890.0), (980.0, 1115.0), "DOORS", SemanticType.DOOR)

    arc2 = _make_arc("D2_ARC", (2400.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l2 = _make_line("D2_L2", (2400.0, 1000.0), (3200.0, 1000.0), "DOORS", SemanticType.DOOR)
    j2 = _make_line("D2_J2", (2380.0, 890.0), (2380.0, 1115.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, l1, j1, arc2, l2, j2])
    assert len(res.door_openings) == 2
    audit = next(r for r in res.door_cross_assembly_audit if "D1" in r["pair_id"] or "D2" in r["pair_id"] or r["center_distance_mm"] < 2000)
    assert audit["disposition"] == "VALID_ADJACENT_DOORS"
    assert audit["bbox_intersection"] is False
    # Both remain HIGH confidence
    for d in res.door_openings:
        assert d.confidence_band == "HIGH"


def test_evidence_sensitive_door_confidence():
    """24. Complete jamb returns boost confidence; missing jambs reduce confidence."""
    clusterer = OpeningClusterer()
    # Door with complete returns
    arc1 = _make_arc("D1_ARC", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D1_L1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    j1a = _make_line("D1_J1A", (980.0, 890.0), (980.0, 1115.0), "DOORS", SemanticType.DOOR)
    j1b = _make_line("D1_J1B", (1820.0, 890.0), (1820.0, 1115.0), "DOORS", SemanticType.DOOR)

    # Door without explicit returns
    arc2 = _make_arc("D2_ARC", (5000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l2 = _make_line("D2_L2", (5000.0, 1000.0), (5800.0, 1000.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc1, l1, j1a, j1b, arc2, l2])
    d1 = next(d for d in res.door_openings if "D1_ARC" in d.primitive_handles)
    d2 = next(d for d in res.door_openings if "D2_ARC" in d.primitive_handles)

    assert d1.assembly_confidence >= 0.95
    assert d2.assembly_confidence < d1.assembly_confidence
    assert any("jamb" in str(r).lower() for r in d2.uncertainty_reasons)


def test_confidence_reduction_for_weakly_hosted_unusual_hatches():
    """25. Unusual narrow hatch (<600mm) receives confidence reduction and explicit uncertainty reasons."""
    clusterer = OpeningClusterer()
    arc = _make_arc("HATCH_ARC", (1000.0, 1000.0), 350.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    leaf = _make_line("HATCH_LEAF", (1000.0, 1000.0), (1350.0, 1000.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, leaf])
    assert len(res.door_openings) == 1
    door = res.door_openings[0]
    assert door.width_mm < 600.0
    assert any("narrow" in str(r).lower() for r in door.uncertainty_reasons)
    assert door.assembly_confidence < 0.90


def test_unassigned_primitive_diagnostics_serialization():
    """26. Unassigned primitives serialize full spatial diagnostics and reasons."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_MAIN_ARC", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    leaf = _make_line("D_MAIN_LEAF", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    # 50mm reveal tick
    tick = _make_line("D_TICK", (1200.0, 750.0), (1250.0, 750.0), "DOORS", SemanticType.DOOR)

    res = clusterer.cluster_openings([arc, leaf, tick])
    data = res.to_dict()
    assert "unassigned_primitive_diagnostics" in data
    assert len(data["unassigned_primitive_diagnostics"]) == 1
    diag = data["unassigned_primitive_diagnostics"][0]
    assert diag["handle"] == "D_TICK"
    assert diag["classification_category"] == "WALL_REVEAL_TICK"
    assert diag["length_mm"] == pytest.approx(50.0, abs=1.0)
    assert diag["nearest_assembly_id"] is not None
    assert diag["distance_to_nearest_assembly_mm"] is not None
    assert "rejection_reason" in diag


def test_narrow_window_claims_without_wall_host_coverage():
    """27. Narrow window (<600mm) without explicit returns is classified as PROVISIONALLY_INDEPENDENT."""
    clusterer = OpeningClusterer()
    # 300mm narrow slit window without returns
    w1 = _make_line("W_SLIT_1", (1000.0, 1000.0), (1300.0, 1000.0), "WINDOWS", SemanticType.WINDOW)
    w2 = _make_line("W_SLIT_2", (1000.0, 1150.0), (1300.0, 1150.0), "WINDOWS", SemanticType.WINDOW)

    res = clusterer.cluster_openings([w1, w2])
    assert len(res.window_openings) == 1
    win = res.window_openings[0]
    assert win.width_mm == pytest.approx(300.0, abs=5.0)
    assert win.window_narrow_classification == "PROVISIONALLY_INDEPENDENT_LACKING_HOST_WALL_PROOF"
    assert "5.39%" in win.diagnostics[0] or "provisional" in win.diagnostics[0].lower()


def test_deterministic_ids_and_complete_primitive_accounting():
    """28. Object IDs are deterministic and primitive accounting is 100% balanced with 0 conflicts."""
    clusterer = OpeningClusterer()
    arc = _make_arc("D_DET_ARC", (1000.0, 1000.0), 800.0, 0.0, 90.0, "DOORS", SemanticType.DOOR)
    l1 = _make_line("D_DET_L1", (1000.0, 1000.0), (1800.0, 1000.0), "DOORS", SemanticType.DOOR)
    w1 = _make_line("W_DET_1", (3000.0, 3000.0), (4000.0, 3000.0), "WINDOWS", SemanticType.WINDOW)
    w2 = _make_line("W_DET_2", (3000.0, 3150.0), (4000.0, 3150.0), "WINDOWS", SemanticType.WINDOW)
    stray = _make_line("ISO_STRAY", (9000.0, 9000.0), (9050.0, 9000.0), "DOORS", SemanticType.DOOR)

    all_prims = [arc, l1, w1, w2, stray]
    res1 = clusterer.cluster_openings(all_prims)
    res2 = clusterer.cluster_openings(all_prims)

    # Determinism
    assert [o.id for o in res1.all_openings] == [o.id for o in res2.all_openings]

    # Accounting
    assigned = sum(len(o.primitives) for o in res1.all_openings)
    unassigned = len(res1.unassigned_primitives)
    assert assigned + unassigned == len(all_prims)
    assert len(res1.membership_conflicts) == 0


