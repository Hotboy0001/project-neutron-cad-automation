from __future__ import annotations

import shapely.geometry as sg

from cad_automation.assembly.local_interior_wall_reconstruction import (
    LocalInteriorWallReconstructor,
)
from cad_automation.assembly.two_flank_window_gap_annotation import (
    TwoFlankWindowGapAnnotator,
)
from cad_automation.assembly.virtual_junctions import VirtualJunctionReconstructor
from cad_automation.generalization.calibration import DrawingCalibration
from cad_automation.models.geometry import CADEntity
from cad_automation.parser.dxf_parser import ParsedDXF
from cad_automation.units import resolve_drawing_units


def _make_calibration(thickness_mm: float = 120.0) -> DrawingCalibration:
    return DrawingCalibration(
        source_filename="synthetic_pier.dxf",
        source_sha256="SYNTHETIC_TEST_SHA256",
        scale_to_mm=1.0,
        calibration_status="CALIBRATED",
        is_thickness_resolved=True,
        default_wall_thickness_mm=thickness_mm,
        tolerances={
            "wall_thickness_tolerance_mm": 15.0,
            "junction_tolerance_mm": 12.0,
            "min_opening_width_mm": 500.0,
            "min_wall_length_mm": 250.0,
            "opening_intrusion_tolerance_mm": 5.0,
        },
    )


def _line_prim(handle: str, p1: tuple[float, float], p2: tuple[float, float]) -> CADEntity:
    line = sg.LineString([p1, p2])
    return CADEntity(
        handle=handle,
        original_layer="0",
        entity_type="LINE",
        original_coordinates=[p1, p2],
        source_filename="synthetic_pier.dxf",
        normalized_geometry=line,
        normalized_coordinates=[p1, p2],
    )


def _wall_dict(
    wall_id: str,
    p1: tuple[float, float],
    p2: tuple[float, float],
    thickness_mm: float = 120.0,
    handles: list[str] | None = None,
) -> dict:
    line = sg.LineString([p1, p2])
    return {
        "id": wall_id,
        "object_type": "WALL",
        "primitives": [{"handle": h, "entity_type": "LINE"} for h in (handles or [])],
        "geometry_wkt": line.wkt,
        "wall_centerline_wkt": line.wkt,
        "thickness_mm": thickness_mm,
        "length_mm": float(line.length),
        "metadata": {"is_seed": True},
    }


def _build_local_pier_scene(thickness_mm: float = 120.0):
    """Build generic synthetic scene: vertical pier [x=940..1060, center=1000] connecting top horizontal wall END corner to bottom horizontal wall T interior."""
    half = thickness_mm / 2.0
    # Top horizontal wall ending at x=940, centerline y=2000+half=2060 (faces y=2000 and y=2120)
    top_wall = _wall_dict("W-TOP", (0.0, 2000.0 + half), (1000.0 - half, 2000.0 + half), thickness_mm, ["T1", "T2"])
    # Bottom continuous horizontal wall along y=-half (faces y=-120 and y=0)
    bot_wall = _wall_dict("W-BOT", (0.0, -half), (2000.0, -half), thickness_mm, ["B1", "B2"])
    # Unassigned vertical pier faces: F1 at x=1060 (y=0..2120, stepped) and F2 at x=940 (y=0..2000)
    # Overlap on y=[0..2000] -> length 2000, spacing 120
    prims = [
        _line_prim("T1", (0.0, 2000.0 + thickness_mm), (1000.0 + half, 2000.0 + thickness_mm)),
        _line_prim("T2", (0.0, 2000.0), (1000.0 - half, 2000.0)),
        _line_prim("B1", (0.0, 0.0), (1000.0 - half, 0.0)),
        _line_prim("B2", (1000.0 + half, 0.0), (2000.0, 0.0)),
        _line_prim("P1", (1000.0 + half, 2000.0 + thickness_mm), (1000.0 + half, 0.0)),
        _line_prim("P2", (1000.0 - half, 2000.0), (1000.0 - half, 0.0)),
    ]
    parsed = ParsedDXF(
        filename="synthetic_pier.dxf",
        dxf_version="AC1027",
        unit_info=resolve_drawing_units(4),
        entities=prims,
    )
    return parsed, [top_wall, bot_wall], prims


def test_local_interior_wall_positive_and_unrelated_chain_excluded():
    cal = _make_calibration(120.0)
    parsed, walls, prims = _build_local_pier_scene(120.0)
    # Add an unrelated far-away face on the same collinear line x=1060 separated by a large gap
    prims.append(_line_prim("FAR1", (1060.0, 5000.0), (1060.0, 5700.0)))
    # Also add an unconnected single-line break gap elsewhere (must NOT trigger wall creation)
    prims.append(_line_prim("SOLO_BREAK", (3000.0, 0.0), (3000.0, 100.0)))

    rec = LocalInteriorWallReconstructor(calibration=cal)
    res = rec.evaluate_and_reconstruct(existing_walls=walls, parsed_dxf=parsed)

    assert res["summary"]["accepted_count"] == 1
    pier = res["accepted_interior_walls"][0]
    handles = {p["handle"] for p in pier["primitives"]}
    assert handles == {"P1", "P2"}
    assert "FAR1" not in handles
    assert "SOLO_BREAK" not in handles
    assert abs(pier["length_mm"] - 2000.0) < 0.5
    assert abs(pier["thickness_mm"] - 120.0) < 0.5

    # Verify virtual junction classification yields 1 L-corner (W-TOP) and 1 T-junction (W-BOT)
    vjr = VirtualJunctionReconstructor(calibration=cal)
    vj = vjr.reconstruct(wall_assemblies=res["completed_walls"], parsed_dxf=parsed)
    jtypes = sorted(j["junction_type"] for j in vj["virtual_junction_nodes"])
    assert "CORNER_L" in jtypes
    assert "T_JUNCTION" in jtypes


def test_local_interior_wall_rejects_one_sided_returns():
    cal = _make_calibration(120.0)
    parsed, walls, prims = _build_local_pier_scene(120.0)
    # Remove one side return (T2) and shorten bottom return B1 away from P2
    filtered = [p for p in prims if p.handle not in ("T2", "B1")]
    parsed.entities = filtered

    rec = LocalInteriorWallReconstructor(calibration=cal)
    res = rec.evaluate_and_reconstruct(existing_walls=walls, parsed_dxf=parsed)
    assert res["summary"]["accepted_count"] == 0


def test_local_interior_wall_rejects_exclusive_ownership_and_quarantine():
    cal = _make_calibration(120.0)
    parsed, walls, prims = _build_local_pier_scene(120.0)
    # Exclude P1 as quarantined/opening primitive
    rec = LocalInteriorWallReconstructor(calibration=cal)
    res = rec.evaluate_and_reconstruct(existing_walls=walls, parsed_dxf=parsed, excluded_handles={"P1"})
    assert res["summary"]["accepted_count"] == 0

    # Also test P1 already owned by another wall
    walls_with_owner = list(walls) + [_wall_dict("W-OWN", (1060.0, 0.0), (1060.0, 2120.0), 120.0, ["P1"])]
    res2 = rec.evaluate_and_reconstruct(existing_walls=walls_with_owner, parsed_dxf=parsed)
    assert res2["summary"]["accepted_count"] == 0


def test_local_interior_wall_rejects_duplicate_collinear_face_and_aperture_conflict():
    cal = _make_calibration(120.0)
    parsed, walls, prims = _build_local_pier_scene(120.0)
    # Aperture crossing the middle of the pier
    aperture_op = [
        {
            "id": "OBJ-WIN-CROSS",
            "opening_type": "WINDOW",
            "aperture_segment_wkt": sg.LineString([(900.0, 1000.0), (1100.0, 1000.0)]).wkt,
        }
    ]
    rec = LocalInteriorWallReconstructor(calibration=cal)
    res_ap = rec.evaluate_and_reconstruct(existing_walls=walls, parsed_dxf=parsed, openings=aperture_op)
    assert res_ap["summary"]["accepted_count"] == 0

    # Duplicate parallel face very close to P1 (multi-face ambiguity)
    parsed2, walls2, prims2 = _build_local_pier_scene(120.0)
    prims2.append(_line_prim("P1_DUP", (1060.0 + 4.0, 0.0), (1060.0 + 4.0, 2000.0)))
    res_dup = rec.evaluate_and_reconstruct(existing_walls=walls2, parsed_dxf=parsed2)
    assert res_dup["summary"]["accepted_count"] == 0


def _window_scene_walls():
    w_before = _wall_dict("W-BEFORE", (0.0, 0.0), (2000.0, 0.0), 120.0, ["WB1"])
    w_after = _wall_dict("W-AFTER", (3200.0, 0.0), (5200.0, 0.0), 120.0, ["WA1"])
    return [w_before, w_after]


def _ambig_assoc(oid: str) -> dict:
    return {
        "opening_id": oid,
        "opening_type": "WINDOW",
        "association_status": "AMBIGUOUS_HOST",
        "host_wall_id": None,
        "host_candidate_evaluations": [],
    }


def _window_op(oid: str, p1: tuple[float, float], p2: tuple[float, float]) -> dict:
    line = sg.LineString([p1, p2])
    return {
        "id": oid,
        "opening_type": "WINDOW",
        "width_mm": float(line.length),
        "aperture_segment_wkt": line.wkt,
        "primitives": [{"handle": "OP1"}, {"handle": "OP2"}],
    }


def test_two_flank_window_gap_positive_and_orientation_invariance():
    cal = _make_calibration(120.0)
    ann = TwoFlankWindowGapAnnotator(calibration=cal)
    walls = _window_scene_walls()
    # Window spanning [2000 .. 3200] at y=0
    op_fwd = _window_op("WIN-1", (2000.0, 0.0), (3200.0, 0.0))
    op_rev = _window_op("WIN-1", (3200.0, 0.0), (2000.0, 0.0))

    res_fwd = ann.annotate_window_gaps([op_fwd], [_ambig_assoc("WIN-1")], walls)
    res_rev = ann.annotate_window_gaps([op_rev], [_ambig_assoc("WIN-1")], walls)

    assert res_fwd["creates_wall_or_graph_edge"] is False
    assert res_fwd["single_host_associations_modified"] is False
    assert res_fwd["summary"]["accepted_count"] == 1
    rec_f = res_fwd["accepted_annotations"][0]
    assert rec_f["shadow_gap_status"] == "SUPPORTED_TWO_FLANK_WINDOW_GAP"
    assert rec_f["single_host_wall_id"] is None
    assert rec_f["single_host_association_status"] == "AMBIGUOUS_HOST"
    assert rec_f["reversal_direction_invariant"] is True
    assert {rec_f["before_flank"]["wall_id"], rec_f["after_flank"]["wall_id"]} == {"W-BEFORE", "W-AFTER"}

    assert res_rev["summary"]["accepted_count"] == 1
    rec_r = res_rev["accepted_annotations"][0]
    assert rec_r["before_flank"]["wall_id"] == rec_f["after_flank"]["wall_id"]
    assert rec_r["after_flank"]["wall_id"] == rec_f["before_flank"]["wall_id"]


def test_two_flank_window_gap_negative_controls():
    cal = _make_calibration(120.0)
    ann = TwoFlankWindowGapAnnotator(calibration=cal)

    # 1. Missing flank (only W-BEFORE)
    res_missing = ann.annotate_window_gaps(
        [_window_op("WIN-M", (2000.0, 0.0), (3200.0, 0.0))],
        [_ambig_assoc("WIN-M")],
        [_window_scene_walls()[0]],
    )
    assert res_missing["summary"]["accepted_count"] == 0
    assert res_missing["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_MISSING_FLANK"

    # 2. Out-of-tolerance intrusion (>5 mm overlap into W-BEFORE)
    res_int = ann.annotate_window_gaps(
        [_window_op("WIN-I", (1975.0, 0.0), (3200.0, 0.0))],
        [_ambig_assoc("WIN-I")],
        _window_scene_walls(),
    )
    assert res_int["summary"]["accepted_count"] == 0
    assert res_int["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_APERTURE_INTERFERENCE"

    # 3. Transverse wall crossing aperture interior
    walls_cross = _window_scene_walls() + [_wall_dict("W-CROSS", (2600.0, -500.0), (2600.0, 500.0), 120.0, ["WC"])]
    res_cross = ann.annotate_window_gaps(
        [_window_op("WIN-X", (2000.0, 0.0), (3200.0, 0.0))],
        [_ambig_assoc("WIN-X")],
        walls_cross,
    )
    assert res_cross["summary"]["accepted_count"] == 0
    assert res_cross["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_APERTURE_INTERFERENCE"

    # 4. Competing flank pairs on same side (two aligned candidate flanks within tolerance)
    walls_comp = _window_scene_walls() + [_wall_dict("W-COMPETE", (200.0, 10.0), (1990.0, 10.0), 120.0, ["WCP"])]
    res_comp = ann.annotate_window_gaps(
        [_window_op("WIN-C", (2000.0, 0.0), (3200.0, 0.0))],
        [_ambig_assoc("WIN-C")],
        walls_comp,
    )
    assert res_comp["summary"]["accepted_count"] == 0
    assert res_comp["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_COMPETING_FLANK_PAIRS"


def test_two_flank_window_gap_target_scope_never_bypasses_preconditions():
    cal = _make_calibration(120.0)
    ann = TwoFlankWindowGapAnnotator(calibration=cal)
    walls = _window_scene_walls()

    openings = [
        _window_op("WIN-AMBIG-OK", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-CONFIRMED", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-PROVISIONAL", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-QUAR-ASSOC", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-PROT-SINGULAR", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-PROT-PLURAL-A", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-PROT-PLURAL-QUAR", (2000.0, 0.0), (3200.0, 0.0)),
        _window_op("WIN-AMBIG-REJECTED", (2000.0, 0.0), (3200.0, 0.0)),
    ]
    # Remove AFTER flank for WIN-AMBIG-REJECTED only by moving it to x=[10000..11200] with no after flank
    openings[-1] = _window_op("WIN-AMBIG-REJECTED", (10000.0, 0.0), (11200.0, 0.0))

    associations = [
        _ambig_assoc("WIN-AMBIG-OK"),
        {"opening_id": "WIN-CONFIRMED", "opening_type": "WINDOW", "association_status": "CONFIRMED_HOST", "host_wall_id": "W-BEFORE"},
        {"opening_id": "WIN-PROVISIONAL", "opening_type": "WINDOW", "association_status": "PROVISIONAL_HOST", "host_wall_id": "W-BEFORE"},
        {"opening_id": "WIN-QUAR-ASSOC", "opening_type": "WINDOW", "association_status": "AMBIGUOUS_HOST", "host_wall_id": None, "is_quarantined": True},
        _ambig_assoc("WIN-PROT-SINGULAR"),
        _ambig_assoc("WIN-PROT-PLURAL-A"),
        _ambig_assoc("WIN-PROT-PLURAL-QUAR"),
        _ambig_assoc("WIN-AMBIG-REJECTED"),
    ]
    preserved_gaps = [
        {"id": "GAP-S", "gap_status": "CONFIRMED_GAP", "associated_opening_id": "WIN-PROT-SINGULAR"},
        {"id": "GAP-P", "gap_status": "PROVISIONAL_GAP", "associated_opening_id": None, "associated_opening_ids": ["OTHER-WIN", "WIN-PROT-PLURAL-A"]},
        {"id": "GAP-Q", "gap_status": "REVIEW_GAP", "is_quarantined": True, "associated_opening_id": None, "associated_opening_ids": ["WIN-PROT-PLURAL-QUAR"]},
    ]

    all_ids = {op["id"] for op in openings}
    res_untargeted = ann.annotate_window_gaps(openings, associations, walls, preserved_gaps=preserved_gaps)
    res_targeted_all = ann.annotate_window_gaps(
        openings, associations, walls, preserved_gaps=preserved_gaps, target_opening_ids=all_ids
    )
    res_targeted_nonqual = ann.annotate_window_gaps(
        openings,
        associations,
        walls,
        preserved_gaps=preserved_gaps,
        target_opening_ids={
            "WIN-CONFIRMED",
            "WIN-PROVISIONAL",
            "WIN-QUAR-ASSOC",
            "WIN-PROT-SINGULAR",
            "WIN-PROT-PLURAL-A",
            "WIN-PROT-PLURAL-QUAR",
        },
    )

    assert [a["opening_id"] for a in res_untargeted["accepted_annotations"]] == ["WIN-AMBIG-OK"]
    assert [r["opening_id"] for r in res_untargeted["rejected_annotations"]] == ["WIN-AMBIG-REJECTED"]
    assert res_targeted_all == res_untargeted
    assert res_targeted_nonqual["summary"] == {"evaluated_count": 0, "accepted_count": 0, "rejected_count": 0}


def test_two_flank_window_gap_30deg_crossing_metadata_only_and_malformed():
    cal = _make_calibration(120.0)
    ann = TwoFlankWindowGapAnnotator(calibration=cal)
    ap_op = [_window_op("WIN-30", (2000.0, 0.0), (3200.0, 0.0))]
    assoc = [_ambig_assoc("WIN-30")]

    # 1. 30-degree proper interior crossing MUST reject (previously escaped 20-45 deg window)
    # Centerline crosses (2600, 0) at 30 deg slope (tan 30 ~= 0.57735)
    walls_30 = _window_scene_walls() + [_wall_dict("W-30DEG", (2200.0, -230.94), (3000.0, 230.94), 120.0, ["W30"])]
    res_30 = ann.annotate_window_gaps(ap_op, assoc, walls_30)
    assert res_30["summary"]["accepted_count"] == 0
    assert res_30["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_APERTURE_INTERFERENCE"

    # 2. Calibrated jamb tolerance boundary check (4.0mm <= 5.0mm tol accepted vs 8.0mm > 5.0mm rejected)
    walls_jamb_ok = _window_scene_walls() + [_wall_dict("W-JAMB-OK", (2004.0, -400.0), (2004.0, 400.0), 120.0, ["WJO"])]
    walls_jamb_bad = _window_scene_walls() + [_wall_dict("W-JAMB-BAD", (2008.0, -400.0), (2008.0, 400.0), 120.0, ["WJB"])]
    assert ann.annotate_window_gaps(ap_op, assoc, walls_jamb_ok)["summary"]["accepted_count"] == 1
    assert ann.annotate_window_gaps(ap_op, assoc, walls_jamb_bad)["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_APERTURE_INTERFERENCE"

    # 3. Metadata-only wall centerlines (no geometry_wkt / wall_centerline_wkt) match bracketing behavior
    def _meta_wall(wid: str, p1: tuple[float, float], p2: tuple[float, float]) -> dict:
        return {"id": wid, "object_type": "WALL", "primitives": [], "metadata": {"centerline_coords": [list(p1), list(p2)]}}

    meta_flanks = [_meta_wall("M-BEFORE", (0.0, 0.0), (2000.0, 0.0)), _meta_wall("M-AFTER", (3200.0, 0.0), (5200.0, 0.0))]
    assert ann.annotate_window_gaps(ap_op, assoc, meta_flanks)["summary"]["accepted_count"] == 1

    meta_cross_30 = meta_flanks + [_meta_wall("M-30DEG", (2200.0, -230.94), (3000.0, 230.94))]
    res_meta_30 = ann.annotate_window_gaps(ap_op, assoc, meta_cross_30)
    assert res_meta_30["summary"]["accepted_count"] == 0
    assert res_meta_30["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_APERTURE_INTERFERENCE"

    meta_compete = meta_flanks + [_meta_wall("M-COMPETE", (300.0, 5.0), (1995.0, 5.0))]
    res_meta_comp = ann.annotate_window_gaps(ap_op, assoc, meta_compete)
    assert res_meta_comp["summary"]["accepted_count"] == 0
    assert res_meta_comp["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_COMPETING_FLANK_PAIRS"

    # 4. Malformed / unsupported aperture & wall geometry fail closed
    bad_poly_op = [{"id": "WIN-POLY", "opening_type": "WINDOW", "width_mm": 1200.0, "aperture_segment_wkt": sg.Point(2000.0, 0.0).buffer(10.0).wkt}]
    res_poly = ann.annotate_window_gaps(bad_poly_op, [_ambig_assoc("WIN-POLY")], _window_scene_walls())
    assert res_poly["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_INVALID_APERTURE"

    bad_multi_vert_op = [{"id": "WIN-3PT", "opening_type": "WINDOW", "width_mm": 1200.0, "aperture_segment_wkt": sg.LineString([(2000.0, 0.0), (2600.0, 50.0), (3200.0, 0.0)]).wkt}]
    res_3pt = ann.annotate_window_gaps(bad_multi_vert_op, [_ambig_assoc("WIN-3PT")], _window_scene_walls())
    assert res_3pt["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_INVALID_APERTURE"

    bad_wall = _window_scene_walls() + [{"id": "W-NAN", "metadata": {"centerline_coords": [[float("nan"), 0.0], [100.0, 0.0]]}}]
    res_nan = ann.annotate_window_gaps(ap_op, assoc, bad_wall)
    assert res_nan["rejected_annotations"][0]["shadow_gap_status"] == "REJECTED_INVALID_WALL_GEOMETRY"
