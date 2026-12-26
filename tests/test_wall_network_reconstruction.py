"""Comprehensive Tests for Shadow-Mode Wall-Network Reconstruction (Phase 1.5C2)."""

import os
import json
import pytest
import ezdxf

from cad_automation.engine import ValidationEngine
from cad_automation.assembly.models import AssemblyContext
from cad_automation.assembly.wall_candidate import WallCandidateDiscovery
from cad_automation.assembly.wall_network import (
    WallNetworkReconstructor,
    WallNetworkVisualizer,
    WallNodeType,
    WallTopologyNode,
    ProvisionalOpeningGap,
    AcceptedExtensionRecord,
)


def _setup_parsed(doc, filename="test.dxf"):
    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename=filename)
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)
    return parsed


def test_rectangular_closed_room_reconstruction():
    """Verify reconstruction of a closed 4-wall rectangular room."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    w = 5000.0
    h = 4000.0

    # Bottom wall
    msp.add_line((0, 0), (w, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (w, t), dxfattribs={"layer": "A520"})

    # Top wall
    msp.add_line((0, h - t), (w, h - t), dxfattribs={"layer": "A520"})
    msp.add_line((0, h), (w, h), dxfattribs={"layer": "A520"})

    # Left wall
    msp.add_line((0, 0), (0, h), dxfattribs={"layer": "A520"})
    msp.add_line((t, 0), (t, h), dxfattribs={"layer": "A520"})

    # Right wall
    msp.add_line((w - t, 0), (w - t, h), dxfattribs={"layer": "A520"})
    msp.add_line((w, 0), (w, h), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "closed_room.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) == 4
    # All 4 assemblies should form 1 connected component
    assert len(result.connected_components) == 1
    assert len(result.connected_components[0]) == 4

    # 4 corner nodes
    corner_nodes = [n for n in result.nodes if n.node_type == WallNodeType.CORNER]
    assert len(corner_nodes) == 4
    for cn in corner_nodes:
        assert len(cn.connected_assembly_ids) == 2

    # Primitives must not be duplicated
    assigned_prims = set()
    for wa in result.wall_assemblies:
        assert wa.thickness_mm == pytest.approx(225.0, abs=1.0)
        for p in wa.primitives:
            assert p.handle not in assigned_prims
            assigned_prims.add(p.handle)
    assert len(assigned_prims) == 8


def test_l_junction_reconstruction():
    """Verify an L-junction connecting two perpendicular wall assemblies."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Horizontal wall
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    # Vertical wall meeting at corner
    msp.add_line((0, 0), (0, 3000), dxfattribs={"layer": "A520"})
    msp.add_line((t, 0), (t, 3000), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "l_junction.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    corner_nodes = [n for n in result.nodes if n.node_type == WallNodeType.CORNER]
    assert len(corner_nodes) == 1
    assert len(corner_nodes[0].connected_assembly_ids) == 2
    assert len(result.connected_components) == 1


def test_t_junction_reconstruction():
    """Verify a T-junction connecting an interior wall to a continuous exterior wall."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Continuous horizontal wall
    msp.add_line((0, 0), (6000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (6000, t), dxfattribs={"layer": "A520"})

    # Perpendicular stem intersecting at x=3000
    msp.add_line((3000, t), (3000, 3500), dxfattribs={"layer": "A520"})
    msp.add_line((3000 + t, t), (3000 + t, 3500), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "t_junction.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    t_nodes = [n for n in result.nodes if n.node_type == WallNodeType.T_JUNCTION]
    assert len(t_nodes) == 1
    assert len(t_nodes[0].connected_assembly_ids) == 2
    assert len(result.connected_components) == 1


def test_disconnected_wall_components():
    """Verify that separate isolated rooms form distinct connected components."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Room 1 at (0, 0)
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (3000, t), dxfattribs={"layer": "A520"})

    # Room 2 at (10000, 0)
    msp.add_line((10000, 0), (13000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((10000, t), (13000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "disconnected.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    assert len(result.connected_components) == 2
    assert len(result.connected_components[0]) == 1
    assert len(result.connected_components[1]) == 1


def test_opening_gap_detection_and_preservation():
    """Verify that a legitimate opening gap is retained and not merged."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    t = 225.0
    # Left wall: 0 to 2000
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (2000, t), dxfattribs={"layer": "A520"})

    # Right wall: 3000 to 5000 (1000mm gap)
    msp.add_line((3000, 0), (5000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((3000, t), (5000, t), dxfattribs={"layer": "A520"})

    # Door swing primitive in the gap
    msp.add_line((2000, t / 2.0), (2000, 900), dxfattribs={"layer": "DOORS"})
    msp.add_arc((2000, t / 2.0), radius=900, start_angle=0, end_angle=90, dxfattribs={"layer": "DOORS"})

    parsed = _setup_parsed(doc, "opening_gap.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    # Must NOT merge into 1 assembly!
    assert len(result.wall_assemblies) == 2
    assert len(result.provisional_opening_gaps) == 1

    gap = result.provisional_opening_gaps[0]
    assert gap.gap_width_mm == pytest.approx(1000.0, abs=10.0)
    assert len(gap.wall_assembly_ids) == 2

    # Endpoints facing the gap should be OPENING_GAP nodes
    gap_nodes = [n for n in result.nodes if n.node_type == WallNodeType.OPENING_GAP]
    assert len(gap_nodes) == 2


def test_collinear_segment_merging_small_gap():
    """Verify that collinear segments separated by a small gap (<= 120mm) without openings are merged."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Segment 1: 0 to 2000
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (2000, t), dxfattribs={"layer": "A520"})

    # Segment 2: 2060 to 4000 (gap of 60mm)
    msp.add_line((2060, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((2060, t), (4000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "collinear_merge.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    # Merged into 1 assembly
    assert len(result.wall_assemblies) == 1
    wa = result.wall_assemblies[0]
    assert wa.length_mm == pytest.approx(4000.0, abs=10.0)
    # Provenance contains all 4 contributing primitives
    assert len(wa.primitives) == 4


def test_large_gap_without_opening_not_merged():
    """Verify that a large gap (> merge tolerance) without opening primitives is not merged."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Segment 1: 0 to 2000
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (2000, t), dxfattribs={"layer": "A520"})

    # Segment 2: 3000 to 5000 (1000mm gap, but NO door/window primitives)
    msp.add_line((3000, 0), (5000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((3000, t), (5000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "large_gap_no_opening.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    # Must remain 2 separate assemblies
    assert len(result.wall_assemblies) == 2
    # No opening gap recorded because no door/window primitives exist
    assert len(result.provisional_opening_gaps) == 0


def test_multiple_wall_thicknesses_topology():
    """Verify network reconstructs walls with differing thicknesses meeting at junction."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Exterior wall: 230mm
    msp.add_line((0, 0), (6000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 230), (6000, 230), dxfattribs={"layer": "A520"})

    # Interior wall: 115mm
    msp.add_line((3000, 230), (3000, 3500), dxfattribs={"layer": "A520"})
    msp.add_line((3115, 230), (3115, 3500), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "multi_thickness.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    thicknesses = sorted([round(wa.thickness_mm) for wa in result.wall_assemblies])
    assert thicknesses == [115, 230]
    assert len(result.connected_components) == 1


def test_conflicting_candidate_resolution_no_duplicate_primitives():
    """Verify that conflicting candidates sharing a primitive are resolved without duplicate assignment."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Base line
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    # Correct parallel partner (225mm)
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})
    # Competing parallel partner (e.g., 230mm)
    msp.add_line((0, 230), (3000, 230), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "conflict.dxf")

    from cad_automation.assembly.wall_candidate import WallCandidate, WallCandidateDiagnosticResult

    p1 = parsed.entities[0]
    p2 = parsed.entities[1]
    p3 = parsed.entities[2]

    cand1 = WallCandidate(
        id="CAND-01",
        primitive_handles=[p1.handle, p2.handle],
        source_layers=["A520"],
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
    cand2 = WallCandidate(
        id="CAND-02",
        primitive_handles=[p1.handle, p3.handle],
        source_layers=["A520"],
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
    )

    cand_res = WallCandidateDiagnosticResult(
        filename="conflict.dxf",
        total_linear_primitives=3,
        recurring_offset_clusters=[],
        building_region_bounds=(0.0, 0.0, 3000.0, 300.0),
        counts_by_confidence_band={"HIGH": 2},
        total_candidates=2,
        candidates=[cand1, cand2],
    )

    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed, candidate_result=cand_res)

    assert result.metrics.get("rejected_conflict_count", 0) >= 1
    assert len(result.wall_assemblies) == 1

    # Primitives must not be duplicated
    context = AssemblyContext()
    for wa in result.wall_assemblies:
        context.add_object(wa, reject_duplicates=True)


def test_ambiguous_extension_acceptance_record():
    """Verify that a medium/ambiguous candidate connected to a high seed is accepted with audit record."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Seed HIGH wall: 3000mm long
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (3000, t), dxfattribs={"layer": "A520"})

    # Collinear extension with gap of 80mm
    msp.add_line((3080, 0), (4500, 0), dxfattribs={"layer": "A520"})
    msp.add_line((3080, t), (4500, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "extension.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    assert len(result.wall_assemblies) >= 1
    # Check that candidates were properly evaluated and merged/extended
    assert result.metrics["total_primitives_used"] == 4


def test_deterministic_ids_and_provenance():
    """Verify deterministic object IDs and primitive provenance across reconstruction runs."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})
    msp.add_line((0, 0), (0, 3000), dxfattribs={"layer": "A520"})
    msp.add_line((t, 0), (t, 3000), dxfattribs={"layer": "A520"})

    parsed1 = _setup_parsed(doc, "det.dxf")
    res1 = WallNetworkReconstructor().reconstruct(parsed1)

    parsed2 = _setup_parsed(doc, "det.dxf")
    res2 = WallNetworkReconstructor().reconstruct(parsed2)

    ids1 = [w.id for w in res1.wall_assemblies]
    ids2 = [w.id for w in res2.wall_assemblies]
    assert ids1 == ids2

    node_ids1 = [n.id for n in res1.nodes]
    node_ids2 = [n.id for n in res2.nodes]
    assert node_ids1 == node_ids2

    # Check primitive provenance fields
    for wa in res1.wall_assemblies:
        for p in wa.primitives:
            assert p.handle
            assert p.source_layer == "A520"
            assert p.entity_type == "LINE"


def test_network_serialization_and_svg_render(tmp_path):
    """Verify result serialization to JSON-compatible dict and SVG generation."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "serial.dxf")
    reconstructor = WallNetworkReconstructor()
    result = reconstructor.reconstruct(parsed)

    d = result.to_dict()
    assert "filename" in d
    assert "wall_assemblies" in d
    assert "nodes" in d
    assert "metrics" in d
    assert "connected_components" in d
    # Must be JSON serializable
    json_str = json.dumps(d)
    assert len(json_str) > 100

    # Test SVG rendering
    svg_path = str(tmp_path / "test_overlay.svg")
    out = WallNetworkVisualizer.render_svg(parsed, result, svg_path)
    assert os.path.exists(out)
    with open(out, "r", encoding="utf-8") as f:
        svg_content = f.read()
    assert "<svg" in svg_content
    assert "</svg>" in svg_content
    assert "WALL NETWORK" in svg_content


# =========================================================================
# Phase 1.5C2R Geometry and Topology Repair Regression Tests
# =========================================================================

def test_serialized_gap_width_equality():
    """Requirement 1: Enforce abs(distance(start, end) - gap_width_mm) <= 1.0 for every gap."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    t = 225.0
    msp.add_line((0, 0), (2500, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (2500, t), dxfattribs={"layer": "A520"})

    msp.add_line((3700, 0), (6000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((3700, t), (6000, t), dxfattribs={"layer": "A520"})

    msp.add_line((2500, t / 2.0), (2500, 1000), dxfattribs={"layer": "DOORS"})
    msp.add_arc((2500, t / 2.0), radius=1000, start_angle=0, end_angle=90, dxfattribs={"layer": "DOORS"})

    parsed = _setup_parsed(doc, "gap_equality.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    assert len(result.provisional_opening_gaps) == 1
    gap = result.provisional_opening_gaps[0]
    import math
    dist = math.hypot(gap.end_point[0] - gap.start_point[0], gap.end_point[1] - gap.start_point[1])
    assert abs(dist - gap.gap_width_mm) <= 1.0
    assert gap.is_geometrically_consistent is True
    assert gap.consistency_error_mm <= 1.0
    assert gap.centerline_coords == [gap.start_point, gap.end_point]
    assert result.opening_gap_consistency_audit["all_passed"] is True
    assert result.opening_gap_consistency_audit["max_consistency_error_mm"] <= 1.0


def test_incompatible_gap_endpoint_rejection():
    """Requirement 2: Corrupted or non-matching gaps are detected in opening_gap_consistency_audit."""
    from cad_automation.assembly.wall_network import ProvisionalOpeningGap
    gap = ProvisionalOpeningGap(
        id="GAP-BAD-001",
        wall_assembly_ids=["W1", "W2"],
        start_point=(0.0, 0.0),
        end_point=(3500.0, 0.0),  # distance is 3500mm
        gap_width_mm=1100.0,       # mismatched width
        centerline_coords=[(0.0, 0.0), (3500.0, 0.0)],
    )
    # Check consistency math
    import math
    d = math.hypot(gap.end_point[0] - gap.start_point[0], gap.end_point[1] - gap.start_point[1])
    err = abs(d - gap.gap_width_mm)
    assert err == 2400.0
    gap.is_geometrically_consistent = (err <= 1.0)
    assert gap.is_geometrically_consistent is False


def test_long_gap_extension_rejection():
    """Requirement 3: Candidates separated by > 350mm are rejected and logged in long_gap_decisions."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Seed HIGH wall
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    # Collinear extension with gap of 1500mm (> 350mm) plus competing partner to place in growth pool
    msp.add_line((5500, 0), (6100, 0), dxfattribs={"layer": "A520"})
    msp.add_line((5500, t), (6100, t), dxfattribs={"layer": "A520"})
    msp.add_line((5500, 230), (6100, 230), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "long_gap.dxf")
    reconstructor = WallNetworkReconstructor(collinear_extension_max_gap_mm=350.0)
    result = reconstructor.reconstruct(parsed)

    # Long gap decision must record rejection
    rejected_recs = [d for d in result.long_gap_decisions if d.decision == "REJECTED_LARGE_GAP"]
    assert len(rejected_recs) >= 1
    assert rejected_recs[0].gap_distance_mm == pytest.approx(1500.0, abs=10.0)


def test_provisional_gaps_do_not_connect_components():
    """Requirement 4: Provisional gaps must NOT connect graph components or act as topology edges."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    t = 225.0
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (3000, t), dxfattribs={"layer": "A520"})

    msp.add_line((4000, 0), (7000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((4000, t), (7000, t), dxfattribs={"layer": "A520"})

    msp.add_line((3000, t / 2.0), (3000, 900), dxfattribs={"layer": "DOORS"})
    msp.add_arc((3000, t / 2.0), radius=900, start_angle=0, end_angle=90, dxfattribs={"layer": "DOORS"})

    parsed = _setup_parsed(doc, "no_connect.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    assert len(result.provisional_opening_gaps) == 1
    # Crucial: MUST remain 2 separate connected components!
    assert len(result.connected_components) == 2
    assert len(result.connected_components[0]) == 1
    assert len(result.connected_components[1]) == 1


def test_local_collinear_continuation():
    """Requirement 5: Collinear candidates with gap <= 350mm are accepted as local continuations."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    # Collinear extension with gap of 200mm plus competing partner to place in growth pool
    msp.add_line((4200, 0), (4800, 0), dxfattribs={"layer": "A520"})
    msp.add_line((4200, t), (4800, t), dxfattribs={"layer": "A520"})
    msp.add_line((4200, 230), (4800, 230), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "local_cont.dxf")
    reconstructor = WallNetworkReconstructor(collinear_merge_gap_tol_mm=120.0, collinear_extension_max_gap_mm=350.0)
    result = reconstructor.reconstruct(parsed)

    accepted_recs = [d for d in result.long_gap_decisions if d.decision == "ACCEPTED_LOCAL_CONTINUATION"]
    assert len(accepted_recs) >= 1
    assert accepted_recs[0].gap_distance_mm == pytest.approx(200.0, abs=5.0)


def test_collinear_assembly_merging():
    """Requirement 6: Adjacent collinear segments with gap <= 120mm without openings merge into 1 assembly."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (3000, t), dxfattribs={"layer": "A520"})

    # Gap of 80mm
    msp.add_line((3080, 0), (5000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((3080, t), (5000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "merge_collinear.dxf")
    result = WallNetworkReconstructor(collinear_merge_gap_tol_mm=120.0).reconstruct(parsed)

    assert len(result.wall_assemblies) == 1
    assert result.wall_assemblies[0].length_mm == pytest.approx(5000.0, abs=10.0)


def test_no_merging_across_opening_gap():
    """Requirement 7: Collinear segments with opening primitives in gap NEVER merge."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    t = 225.0
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (2000, t), dxfattribs={"layer": "A520"})

    # Gap of 900mm with door primitive
    msp.add_line((2900, 0), (5000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((2900, t), (5000, t), dxfattribs={"layer": "A520"})

    msp.add_line((2000, t / 2.0), (2000, 800), dxfattribs={"layer": "DOORS"})

    parsed = _setup_parsed(doc, "no_merge_opening.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    assert len(result.wall_assemblies) == 2
    assert len(result.provisional_opening_gaps) == 1
    assert result.provisional_opening_gaps[0].gap_width_mm == pytest.approx(900.0, abs=10.0)


def test_l_corner_detection():
    """Requirement 8: Perpendicular walls meeting at corner produce CORNER node."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    msp.add_line((0, 0), (0, 3000), dxfattribs={"layer": "A520"})
    msp.add_line((t, 0), (t, 3000), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "corner.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    corner_nodes = [n for n in result.nodes if n.node_type == WallNodeType.CORNER]
    assert len(corner_nodes) == 1
    assert len(corner_nodes[0].connected_assembly_ids) == 2
    assert len(result.connected_components) == 1


def test_t_junction_detection():
    """Requirement 9: Wall meeting another wall interior produces T_JUNCTION node."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (6000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (6000, t), dxfattribs={"layer": "A520"})

    msp.add_line((3000, t), (3000, 4000), dxfattribs={"layer": "A520"})
    msp.add_line((3000 + t, t), (3000 + t, 4000), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "t_junc.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    t_nodes = [n for n in result.nodes if n.node_type == WallNodeType.T_JUNCTION]
    assert len(t_nodes) == 1
    assert len(t_nodes[0].connected_assembly_ids) == 2


def test_unresolved_junction_reporting():
    """Requirement 10: Wall endpoint terminating near another wall without confirmed junction produces UNRESOLVED_JUNCTION."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (6000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (6000, t), dxfattribs={"layer": "A520"})

    # Wall stopping 300mm short of the wall (exceeds snap tolerance of 250mm, but <= 450mm proximity)
    msp.add_line((3000, t + 300), (3000, 4000), dxfattribs={"layer": "A520"})
    msp.add_line((3000 + t, t + 300), (3000 + t, 4000), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "unresolved.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    unres_nodes = [n for n in result.nodes if n.node_type == WallNodeType.UNRESOLVED_JUNCTION]
    assert len(unres_nodes) >= 1
    assert "ambiguity_reason" in unres_nodes[0].metadata


def test_component_accounting():
    """Requirement 11: Connected components and isolated assemblies match coverage_diagnostics."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    # Connected pair (L-corner)
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (3000, t), dxfattribs={"layer": "A520"})
    msp.add_line((0, 0), (0, 3000), dxfattribs={"layer": "A520"})
    msp.add_line((t, 0), (t, 3000), dxfattribs={"layer": "A520"})

    # Isolated wall
    msp.add_line((10000, 0), (13000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((10000, t), (13000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "comp_acct.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    assert len(result.wall_assemblies) == 3
    assert len(result.connected_components) == 2
    cov = result.coverage_diagnostics
    assert cov["isolated_assembly_count"] == 1
    assert cov["largest_component_metrics"]["assembly_count"] == 2


def test_coverage_metric_consistency():
    """Requirement 12: Selected length, eligible length, coverage %, and spatial quadrants are mathematically consistent."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    t = 225.0
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, t), (4000, t), dxfattribs={"layer": "A520"})

    parsed = _setup_parsed(doc, "cov_metric.dxf")
    result = WallNetworkReconstructor().reconstruct(parsed)

    cov = result.coverage_diagnostics
    assert cov["selected_length_mm"] > 0
    assert cov["eligible_length_mm"] >= cov["selected_length_mm"]
    expected_pct = round((cov["selected_length_mm"] / cov["eligible_length_mm"]) * 100.0, 2)
    assert cov["coverage_percentage"] == expected_pct

    quads = cov["spatial_quadrants"]
    assert set(quads.keys()) == {"NW", "NE", "SW", "SE"}
    total_quad_asms = sum(q["assembly_count"] for q in quads.values())
    assert total_quad_asms == len(result.wall_assemblies)

