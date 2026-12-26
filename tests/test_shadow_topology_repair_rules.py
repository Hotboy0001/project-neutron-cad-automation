from __future__ import annotations

"""Focused regression tests for generic bounded-overshoot corner and perimeter host rules."""

import math
import pytest

from cad_automation.assembly.perimeter_host_reconstruction import (
    PerimeterHostSpanReconstructor,
)
from cad_automation.assembly.virtual_junctions import (
    VirtualJunctionReconstructor,
)
from cad_automation.generalization.calibration import DrawingCalibration, ThicknessBand


def _make_cal(thickness_mm: float = 120.0) -> DrawingCalibration:
    band = ThicknessBand(
        band_id="PRIMARY_WALL",
        nominal_mm=thickness_mm,
        min_mm=thickness_mm * 0.85,
        max_mm=thickness_mm * 1.15,
        support_count=12,
        interpretation="PRIMARY_WALL",
        is_primary=True,
    )
    tols = {
        "collinear_angle_tolerance_deg": 2.0,
        "collinear_lateral_tolerance_mm": 15.0,
        "junction_snap_tol_mm": max(50.0, round(0.25 * thickness_mm, 1)),
        "endpoint_snap_tolerance_mm": max(15.0, min(25.0, round(0.08 * thickness_mm, 1))),
        "virtual_junction_max_extension_mm": max(120.0, round(0.75 * thickness_mm + 25.0, 1)),
        "virtual_junction_drafting_margin_mm": max(20.0, min(50.0, round(0.15 * thickness_mm + 2.0, 1))),
        "virtual_junction_forward_direction_allowance_mm": max(10.0, min(25.0, round(0.07 * thickness_mm, 1))),
        "virtual_junction_aperture_clearance_mm": max(3.0, min(10.0, round(0.025 * thickness_mm, 1))),
    }
    return DrawingCalibration(
        calibration_status="CALIBRATED",
        detected_unit="millimetres",
        scale_to_mm=1.0,
        unit_confidence="HIGH",
        default_wall_thickness_mm=thickness_mm,
        is_thickness_resolved=True,
        thickness_bands=[band],
        tolerances=tols,
        source_sha256="B" * 64,
        source_filename="synthetic_shadow_test.dxf",
    )


def _overshoot_corner_walls(overshoot_mm: float = 60.0):
    """Build two perpendicular 120mm walls where W_VERT overshoots corner (1000, 1000)."""
    # W_VERT: x=1000, y=[1000 + overshoot, -1000] (START at top overlaps horizontally-turning outer face)
    # W_HORIZ: y=1000, x=[1060, 3000] (START at inner face x=1060, 60mm from corner centerline x=1000)
    top_y = 1000.0 + overshoot_mm
    w_vert = {
        "id": "WALL-VERT",
        "wall_centerline_wkt": f"LINESTRING (1000 {top_y}, 1000 -1000)",
        "thickness_mm": 120.0,
        "length_mm": top_y + 1000.0,
        "primitives": [{"handle": "V_OUT"}, {"handle": "V_IN"}],
    }
    w_horiz = {
        "id": "WALL-HORIZ",
        "wall_centerline_wkt": "LINESTRING (1060 1000, 3000 1000)",
        "thickness_mm": 120.0,
        "length_mm": 1940.0,
        "primitives": [{"handle": "H_OUT"}, {"handle": "H_IN"}],
    }
    prim_geoms = {
        "V_OUT": ((940.0, 1060.0), (940.0, -1000.0)),
        "V_IN": ((1060.0, 940.0), (1060.0, -1000.0)),
        "H_OUT": ((940.0, 1060.0), (3000.0, 1060.0)),
        "H_IN": ((1060.0, 940.0), (3000.0, 940.0)),
    }
    return [w_vert, w_horiz], prim_geoms


def test_bounded_overshoot_corner_positive_two_face_turns():
    cal = _make_cal(120.0)
    walls, prim_geoms = _overshoot_corner_walls(overshoot_mm=60.0)
    reconstructor = VirtualJunctionReconstructor(calibration=cal)

    res = reconstructor.reconstruct(
        wall_assemblies=walls,
        primitive_geometries=prim_geoms,
    )

    assert len(res["overshoot_corner_reclassifications"]) == 1
    assert len(res["virtual_junction_nodes"]) == 1
    node = res["virtual_junction_nodes"][0]
    assert node["junction_type"] == "CORNER_L"
    assert math.isclose(node["coordinate"][0], 1000.0, abs_tol=0.5)
    assert math.isclose(node["coordinate"][1], 1000.0, abs_tol=0.5)

    # Topology invariants: 1 edge, 1 component, no duplicate node, physical nodes kept separate
    top = res["confirmed_topology"]
    assert top["corners_count"] == 1
    assert top["t_junctions_count"] == 0
    assert top["edges_count"] == 1
    assert top["connected_components_count"] == 1
    assert res["physical_connected_components_count"] == 2
    assert all(pn["junction_type"] == "UNRESOLVED_ENDPOINT" for pn in res["physical_nodes"])

    att_by_wall = {ar["wall_id"]: ar for ar in node["attachment_records"]}
    assert att_by_wall["WALL-VERT"]["attachment_role"] == "START_ENDPOINT"
    assert att_by_wall["WALL-VERT"].get("reclassified_from_segment_interior") is True
    assert att_by_wall["WALL-HORIZ"]["attachment_role"] == "START_ENDPOINT"


def test_bounded_overshoot_negative_missing_inner_face_turn():
    cal = _make_cal(120.0)
    walls, prim_geoms = _overshoot_corner_walls(overshoot_mm=60.0)
    # Break the inner face so V_IN does not meet H_IN at inner corner (1060, 940)
    prim_geoms["V_IN"] = ((1060.0, 880.0), (1060.0, -1000.0))

    res = VirtualJunctionReconstructor(calibration=cal).reconstruct(
        wall_assemblies=walls,
        primitive_geometries=prim_geoms,
    )

    assert len(res["overshoot_corner_reclassifications"]) == 0
    assert res["confirmed_topology"]["t_junctions_count"] == 1
    assert res["confirmed_topology"]["corners_count"] == 0


def test_bounded_overshoot_negative_excess_overshoot():
    cal = _make_cal(120.0)
    # 110mm overshoot exceeds 0.5*120 + forward_allowance (60 + 10 = 70mm)
    walls, prim_geoms = _overshoot_corner_walls(overshoot_mm=110.0)

    res = VirtualJunctionReconstructor(calibration=cal).reconstruct(
        wall_assemblies=walls,
        primitive_geometries=prim_geoms,
    )

    assert len(res["overshoot_corner_reclassifications"]) == 0
    assert res["confirmed_topology"]["t_junctions_count"] == 1
    assert res["confirmed_topology"]["corners_count"] == 0


def test_bounded_overshoot_negative_aperture_interference():
    cal = _make_cal(120.0)
    walls, prim_geoms = _overshoot_corner_walls(overshoot_mm=60.0)
    openings = [
        {
            "id": "OP-BLOCKING-1",
            "aperture_segment_wkt": "LINESTRING (960 1030, 1040 1030)",
        }
    ]

    res = VirtualJunctionReconstructor(calibration=cal).reconstruct(
        wall_assemblies=walls,
        openings=openings,
        primitive_geometries=prim_geoms,
    )

    assert len(res["overshoot_corner_reclassifications"]) == 0
    assert res["confirmed_topology"]["t_junctions_count"] == 1


def test_bounded_overshoot_negative_true_t_with_through_face():
    cal = _make_cal(120.0)
    walls, prim_geoms = _overshoot_corner_walls(overshoot_mm=60.0)
    # Add a continuing wall-layer face collinear with V_OUT continuing straight north past (940, 1060)
    prim_geoms["V_CONT"] = ((940.0, 1060.0), (940.0, 2200.0))

    res = VirtualJunctionReconstructor(calibration=cal).reconstruct(
        wall_assemblies=walls,
        primitive_geometries=prim_geoms,
    )

    assert len(res["overshoot_corner_reclassifications"]) == 0
    assert res["confirmed_topology"]["t_junctions_count"] == 1


def _build_perimeter_host_fixture():
    # Horizontal stem wall terminating at x=2000, y=1000 with thickness=120mm
    w_stem = {
        "id": "WALL-STEM",
        "wall_centerline_wkt": "LINESTRING (0 1000, 2000 1000)",
        "thickness_mm": 120.0,
        "length_mm": 2000.0,
        "primitives": [{"handle": "S_TOP"}, {"handle": "S_BOT"}],
    }
    # Perimeter pier from y=400 to y=1700 (length 1300mm), outer face at x=2120,
    # inner split across y in [940, 1060] -> y=[1060..1700] (640mm) and y=[400..940] (540mm)
    prims = [
        {"handle": "P_OUT", "layer": "0", "start": (2120.0, 400.0), "end": (2120.0, 1700.0)},
        {"handle": "P_IN_UP", "layer": "0", "start": (2000.0, 1060.0), "end": (2000.0, 1700.0)},
        {"handle": "P_IN_DN", "layer": "0", "start": (2000.0, 400.0), "end": (2000.0, 940.0)},
    ]
    openings = [
        {"id": "WIN-UP", "aperture_segment_wkt": "LINESTRING (2060 1700, 2060 2500)"},
        {"id": "WIN-DN", "aperture_segment_wkt": "LINESTRING (2060 -200, 2060 398)"},
    ]
    return [w_stem], prims, openings


def test_perimeter_host_span_reconstruction_positive():
    cal = _make_cal(120.0)
    walls, prims, openings = _build_perimeter_host_fixture()
    reconstructor = PerimeterHostSpanReconstructor(calibration=cal)

    res = reconstructor.evaluate_and_reconstruct(
        existing_walls=walls,
        primitive_entities=prims,
        openings=openings,
    )

    assert res["summary"]["accepted_count"] == 1
    host = res["accepted_host_walls"][0]
    assert math.isclose(host["length_mm"], 1300.0, abs_tol=0.5)
    assert math.isclose(host["thickness_mm"], 120.0, abs_tol=0.5)
    assert {p["handle"] for p in host["primitives"]} == {"P_OUT", "P_IN_UP", "P_IN_DN"}
    acct = host["metadata"]["mouth_interruption_accounting"]
    assert math.isclose(acct["mouth_gap_mm"], 120.0, abs_tol=1.0)

    # Verify reconstructed pier resolves stem endpoint into T_JUNCTION
    vj_res = VirtualJunctionReconstructor(calibration=cal).reconstruct(
        wall_assemblies=res["completed_walls"],
        openings=openings,
    )
    assert vj_res["confirmed_topology"]["t_junctions_count"] == 1
    assert vj_res["confirmed_topology"]["connected_components_count"] == 1


def test_perimeter_host_negative_missing_one_inner_flank_flagged_uncertain():
    cal = _make_cal(120.0)
    walls, prims, openings = _build_perimeter_host_fixture()
    prims = [p for p in prims if p["handle"] != "P_IN_DN"]

    res = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls,
        primitive_entities=prims,
        openings=openings,
    )

    assert res["summary"]["accepted_count"] == 0
    assert res["uncertain_or_rejected_candidates"][0]["status"] == "UNCERTAIN_MISSING_TWO_SIDED_INNER_EVIDENCE"


def test_perimeter_host_negative_duplicate_inner_and_short_stub_flagged():
    cal = _make_cal(120.0)
    walls, prims, openings = _build_perimeter_host_fixture()
    # Add duplicate overlapping upper inner handle
    prims.append({"handle": "P_IN_UP_DUP", "layer": "0", "start": (2000.0, 1060.0), "end": (2000.0, 1700.0)})
    res_dup = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls,
        primitive_entities=prims,
        openings=openings,
    )
    assert res_dup["summary"]["accepted_count"] == 0
    assert res_dup["uncertain_or_rejected_candidates"][0]["status"] == "UNCERTAIN_DUPLICATE_INNER_FACES"

    # Short flank (< 1.5 * 120 = 180mm) on bottom flank -> flagged uncertain stub
    prims_stub = [
        {"handle": "P_OUT", "layer": "0", "start": (2120.0, 820.0), "end": (2120.0, 1700.0)},
        {"handle": "P_IN_UP", "layer": "0", "start": (2000.0, 1060.0), "end": (2000.0, 1700.0)},
        {"handle": "P_IN_DN", "layer": "0", "start": (2000.0, 820.0), "end": (2000.0, 940.0)},
    ]
    res_stub = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls,
        primitive_entities=prims_stub,
        openings=openings,
    )
    assert res_stub["summary"]["accepted_count"] == 0
    assert res_stub["uncertain_or_rejected_candidates"][0]["status"] == "UNCERTAIN_SHORT_FLANK_STUB"


def test_perimeter_host_negative_aperture_interference_and_interior_wall():
    cal = _make_cal(120.0)
    walls, prims, openings = _build_perimeter_host_fixture()

    # Aperture encroaching > 5mm inside host span
    openings_bad = openings + [
        {"id": "WIN-INTRUDE", "aperture_segment_wkt": "LINESTRING (2060 1500, 2060 2200)"}
    ]
    res_ap = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls,
        primitive_entities=prims,
        openings=openings_bad,
    )
    assert res_ap["summary"]["accepted_count"] == 0
    assert res_ap["uncertain_or_rejected_candidates"][0]["status"] == "REJECTED_APERTURE_INTERFERENCE"

    # Wall lying exterior to outer boundary -> interior partition, not perimeter
    walls_int = walls + [
        {
            "id": "WALL-EXTERIOR-ROOM",
            "wall_centerline_wkt": "LINESTRING (2600 400, 2600 1700)",
            "thickness_mm": 120.0,
            "length_mm": 1300.0,
            "primitives": [{"handle": "R1"}, {"handle": "R2"}],
        }
    ]
    res_int = PerimeterHostSpanReconstructor(calibration=cal).evaluate_and_reconstruct(
        existing_walls=walls_int,
        primitive_entities=prims,
        openings=openings,
    )
    assert res_int["summary"]["accepted_count"] == 0
    assert res_int["uncertain_or_rejected_candidates"][0]["status"] == "UNCERTAIN_NON_PERIMETER_INTERIOR"
