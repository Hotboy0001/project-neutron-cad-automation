from __future__ import annotations

"""Generic, opt-in, read-only exporter for non-owning two-flank aperture shadow evidence.

Evaluates two-flank window apertures for any calibrated drawing without hardcoded
filenames, IDs, counts, hashes, or millimetre constants:
  (a) Unprotected non-confirmed, non-quarantined window openings passing calibrated
      longitudinal bracketing, symmetry, interference, disjoint primitive ownership,
      and independent transverse CAD jamb/end-cap evidence.
  (b) Existing protected PROVISIONAL_GAP / CONFIRMED_GAP window gaps ONLY when
      separately corroborated by all non-circular bracketing, interference,
      disjoint flank ownership, and independent CAD jamb/end-cap checks.

Fail-closed guarantees:
- Mandatory expected SHA-256 on active DXF (and shadow comparison JSON if provided).
- Full cryptographic hash & source verification across completion JSON and all bound
  dependency artifacts (`seed_wall_network`, `opening_clusters`,
  `opening_wall_associations`) before reading geometry; hashes exact file bytes.
- Strict stage provenance separation between `frozen_pre_completion_association`
  (28-level immutable pre-completion baseline) and `shadow_or_post_stage_association`
  (post-completion or shadow post-repair evaluation); never mislabels post/shadow
  associations as original.
- Always keeps `shadow_unique_host_wall_id = None`, `adds_graph_edge = False`,
  `physical_attachment_promoted = False`, `continuity_through_aperture = False`, and
  `production_readiness_gate = "REVIEW_REQUIRED"`.
- Fails closed on duplicate opening IDs, invalid wall/aperture geometry, shared flank
  ownership, missing end caps, aperture interference, or existing output directories.
"""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
from typing import Any, Optional

import shapely.geometry as sg
from shapely.wkt import loads as load_wkt

from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
from cad_automation.assembly.two_flank_window_gap_annotation import (
    TwoFlankWindowGapAnnotator,
)
from cad_automation.assembly.wall_network_completion import (
    BracketingTolerances,
    evaluate_aperture_longitudinal_bracketing,
)
from cad_automation.generalization.calibration import (
    DrawingCalibration,
    UnresolvedCalibrationError,
)
from cad_automation.reporting.downstream_evidence_report import (
    DownstreamEvidenceReportError,
    _normalize_sha256 as _base_normalize_sha256,
    _parse_json_bytes as _base_parse_json_bytes,
    _read_and_hash_verified_bytes as _base_read_and_hash_verified_bytes,
    _resolve_repo_or_local,
    _write_bytes_exclusive,
    compute_bytes_sha256_upper,
)


class TwoFlankApertureShadowError(ValueError):
    """Raised fail-closed when inputs, dependency bindings, invariants, or output paths fail."""


def _normalize_sha256(val: Any, label: str) -> str:
    try:
        return _base_normalize_sha256(val, label)
    except DownstreamEvidenceReportError as exc:
        raise TwoFlankApertureShadowError(str(exc)) from exc


def _parse_json_bytes(raw: bytes, label: str) -> dict[str, Any]:
    try:
        return _base_parse_json_bytes(raw, label)
    except DownstreamEvidenceReportError as exc:
        raise TwoFlankApertureShadowError(str(exc)) from exc


def _read_and_hash_verified_bytes(path: Path, expected_sha256: Optional[str], label: str) -> tuple[bytes, str]:
    try:
        return _base_read_and_hash_verified_bytes(path, expected_sha256, label)
    except DownstreamEvidenceReportError as exc:
        raise TwoFlankApertureShadowError(str(exc)) from exc


def _enum_str(val: Any) -> str:
    if hasattr(val, "value"):
        return str(val.value)
    s = str(val or "")
    return s.split(".")[-1] if "." in s else s


def _reserve_fresh_output_dir(
    out_dir: Path,
    protected_paths: list[Path],
    base_dir: Path,
) -> Path:
    resolved_out = out_dir.resolve()
    forbidden_roots = {
        (base_dir / "input").resolve(),
        (base_dir / "src").resolve(),
        (base_dir / "tests").resolve(),
        (base_dir / "reports").resolve(),
    }
    if resolved_out in forbidden_roots:
        raise TwoFlankApertureShadowError(f"Refusing output directory aliasing protected root: {out_dir}")
    for tree in ((base_dir / "input").resolve(), (base_dir / "src").resolve(), (base_dir / "tests").resolve()):
        if resolved_out == tree or tree in resolved_out.parents:
            raise TwoFlankApertureShadowError(f"Refusing output directory inside protected tree '{tree}': {out_dir}")
    for pp in protected_paths:
        rp = pp.resolve()
        if resolved_out == rp or resolved_out == rp.parent:
            raise TwoFlankApertureShadowError(f"Refusing output directory aliasing protected input artifact: {pp}")
    if resolved_out.exists():
        raise TwoFlankApertureShadowError(f"Refusing existing destination directory (must be fresh): {out_dir}")
    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.mkdir(resolved_out)
    except FileExistsError as exc:
        raise TwoFlankApertureShadowError(f"Destination directory already exists: {out_dir}") from exc
    return resolved_out


def find_independent_jamb_end_caps(
    flank_wall: dict[str, Any],
    jamb_point: tuple[float, float],
    parsed_entities: list[Any],
    opening_handles: set[str],
    calibration: DrawingCalibration,
    tolerances: BracketingTolerances,
) -> list[dict[str, Any]]:
    """Detect transverse DXF end-cap primitives near a flank jamb using calibrated wall geometry."""
    wl, pts, geom_err = TwoFlankWindowGapAnnotator._extract_normalized_wall_centerline(flank_wall)
    if geom_err is not None or wl is None or pts is None or wl.length <= 0:
        return []

    q1, q2 = pts[0], pts[-1]
    wu = ((q2[0] - q1[0]) / wl.length, (q2[1] - q1[1]) / wl.length)
    wall_thick = float(flank_wall.get("thickness_mm") or calibration.default_wall_thickness_mm or 0.0)
    if wall_thick <= 0.0 or not math.isfinite(wall_thick):
        return []

    wall_layers = set(str(x) for x in (flank_wall.get("source_layers") or []) if x is not None)
    wall_own_handles = {
        str(p.get("handle") if isinstance(p, dict) else p)
        for p in (flank_wall.get("primitives") or [])
    }
    thick_tol = max(15.0, 0.15 * wall_thick)
    snap_tol = max(12.0, float(tolerances.aperture_interior_overlap_tolerance_mm) + 0.06 * wall_thick)
    ang_tol = min(10.0, float(tolerances.angular_tolerance_deg))
    jpt = sg.Point(jamb_point)

    caps: list[dict[str, Any]] = []
    for ent in parsed_entities:
        handle = str(getattr(ent, "handle", ""))
        if not handle or handle in opening_handles or handle in wall_own_handles:
            continue
        layer = str(getattr(ent, "original_layer", ""))
        if wall_layers and layer not in wall_layers:
            continue
        geom = getattr(ent, "normalized_geometry", None)
        if geom is None or geom.is_empty or geom.geom_type != "LineString" or geom.length <= 0:
            continue
        coords = list(geom.coords)
        if len(coords) < 2:
            continue
        dx = float(coords[-1][0]) - float(coords[0][0])
        dy = float(coords[-1][1]) - float(coords[0][1])
        elen = math.hypot(dx, dy)
        if elen <= 0:
            continue
        dist_jamb = float(jpt.distance(geom))
        if dist_jamb > snap_tol:
            continue
        eu = (dx / elen, dy / elen)
        ang_to_wall = math.degrees(math.acos(min(1.0, abs(wu[0] * eu[0] + wu[1] * eu[1]))))
        if abs(ang_to_wall - 90.0) <= ang_tol and abs(float(geom.length) - wall_thick) <= thick_tol:
            caps.append(
                {
                    "handle": handle,
                    "layer": layer,
                    "length_mm": round(float(geom.length), 2),
                    "distance_to_jamb_mm": round(dist_jamb, 2),
                    "angle_to_wall_deg": round(ang_to_wall, 2),
                }
            )
    caps.sort(key=lambda c: (c["distance_to_jamb_mm"], c["handle"]))
    return caps


def _resolve_association_id(rec: dict[str, Any]) -> Optional[str]:
    """Resolve authoritative association ID from either 'association_id' or 'id' without inventing one."""
    assoc_id = rec.get("association_id")
    raw_id = rec.get("id")
    has_assoc = assoc_id is not None and str(assoc_id) != ""
    has_raw = raw_id is not None and str(raw_id) != ""
    if has_assoc and has_raw and str(assoc_id) != str(raw_id):
        raise TwoFlankApertureShadowError(
            f"Conflicting association identifiers for opening '{rec.get('opening_id')}': "
            f"association_id='{assoc_id}' vs id='{raw_id}'"
        )
    if has_assoc:
        return str(assoc_id)
    if has_raw:
        return str(raw_id)
    return None


def _build_association_snapshot(rec: dict[str, Any]) -> dict[str, Any]:
    return {
        "association_id": _resolve_association_id(rec),
        "opening_id": rec.get("opening_id"),
        "opening_type": rec.get("opening_type"),
        "association_status": _enum_str(rec.get("association_status")),
        "host_wall_id": rec.get("host_wall_id"),
        "winning_candidate_id": rec.get("winning_candidate_id"),
        "winning_candidate_score": rec.get("winning_candidate_score"),
        "runner_up_candidate_id": rec.get("runner_up_candidate_id"),
        "runner_up_candidate_score": rec.get("runner_up_candidate_score"),
        "score_margin": rec.get("score_margin"),
        "status_selection_reason": rec.get("status_selection_reason"),
        "matched_gap_id": rec.get("matched_gap_id"),
    }


def validate_two_flank_stage_separation(
    records: list[dict[str, Any]],
    frozen_assoc_by_id: dict[str, dict[str, Any]],
    post_or_shadow_assoc_by_id: dict[str, dict[str, Any]],
    expected_frozen_sha256: str,
    expected_post_or_shadow_stage: str,
) -> None:
    """Fail-closed guard verifying frozen baseline and post/shadow associations never conflate."""
    seen_ids: set[str] = set()
    errors: list[str] = []

    for rec in records:
        oid = str(rec.get("opening_id", ""))
        if not oid or oid in seen_ids:
            errors.append(f"Duplicate or empty opening_id: '{oid}'")
            continue
        seen_ids.add(oid)

        if rec.get("shadow_unique_host_wall_id") is not None:
            errors.append(f"{oid}: shadow_unique_host_wall_id must be None")
        if (
            rec.get("adds_graph_edge") is not False
            or rec.get("physical_attachment_promoted") is not False
            or rec.get("continuity_through_aperture") is not False
        ):
            errors.append(f"{oid}: violates no-edge / no-physical / no-continuity invariants")

        f_blk = rec.get("frozen_pre_completion_association")
        s_blk = rec.get("shadow_or_post_stage_association")
        if not isinstance(f_blk, dict) or not isinstance(s_blk, dict):
            errors.append(f"{oid}: missing frozen_pre_completion_association or shadow_or_post_stage_association")
            continue

        if f_blk.get("stage") != "FROZEN_PRE_COMPLETION_BASELINE":
            errors.append(f"{oid}: invalid frozen stage label '{f_blk.get('stage')}'")
        if f_blk.get("source_artifact_sha256") != expected_frozen_sha256:
            errors.append(f"{oid}: frozen source_artifact_sha256 mismatch")
        if s_blk.get("stage") != expected_post_or_shadow_stage:
            errors.append(f"{oid}: invalid post/shadow stage label '{s_blk.get('stage')}'")
        if not s_blk.get("source_artifact_sha256"):
            errors.append(f"{oid}: missing shadow_or_post_stage_association source_artifact_sha256")

        exp_f = frozen_assoc_by_id.get(oid)
        if exp_f is None:
            errors.append(f"{oid}: missing from frozen pre-completion associations")
        elif (
            f_blk.get("association_status") != _enum_str(exp_f.get("association_status"))
            or f_blk.get("host_wall_id") != exp_f.get("host_wall_id")
            or (f_blk.get("snapshot") or {}).get("association_id") != _resolve_association_id(exp_f)
        ):
            errors.append(
                f"{oid}: frozen_pre_completion_association ({f_blk.get('association_status')}, {f_blk.get('host_wall_id')}, "
                f"id={(f_blk.get('snapshot') or {}).get('association_id')}) "
                f"disagrees with baseline ({_enum_str(exp_f.get('association_status'))}, {exp_f.get('host_wall_id')}, "
                f"id={_resolve_association_id(exp_f)})"
            )

        exp_s = post_or_shadow_assoc_by_id.get(oid)
        if exp_s is None:
            errors.append(f"{oid}: missing from post/shadow stage associations")
        elif (
            s_blk.get("association_status") != _enum_str(exp_s.get("association_status"))
            or s_blk.get("host_wall_id") != exp_s.get("host_wall_id")
            or (s_blk.get("snapshot") or {}).get("association_id") != _resolve_association_id(exp_s)
        ):
            errors.append(
                f"{oid}: shadow_or_post_stage_association ({s_blk.get('association_status')}, {s_blk.get('host_wall_id')}, "
                f"id={(s_blk.get('snapshot') or {}).get('association_id')}) "
                f"disagrees with evaluated stage ({_enum_str(exp_s.get('association_status'))}, {exp_s.get('host_wall_id')}, "
                f"id={_resolve_association_id(exp_s)})"
            )

        tier = rec.get("evidence_tier")
        if tier == "LEGACY_PROTECTED_GAP_CORROBORATED_TWO_FLANK" and not isinstance(rec.get("original_gap"), dict):
            errors.append(f"{oid}: legacy corroborated gap record missing original_gap")
        elif tier == "VERIFIED_UNPROTECTED_TWO_FLANK_WINDOW" and "original_gap" in rec:
            errors.append(f"{oid}: unprotected window must not carry original_gap")

    if errors:
        raise TwoFlankApertureShadowError("; ".join(errors))


def evaluate_two_flank_aperture_evidence(
    openings: list[dict[str, Any]],
    frozen_associations: list[dict[str, Any]],
    post_or_shadow_associations: list[dict[str, Any]],
    wall_assemblies: list[dict[str, Any]],
    preserved_gaps: list[dict[str, Any]],
    parsed_entities: list[Any],
    calibration: DrawingCalibration,
    *,
    dxf_path_str: str,
    dxf_sha256: str,
    completion_path_str: str,
    completion_sha256: str,
    frozen_assoc_path_str: str,
    frozen_assoc_sha256: str,
    post_or_shadow_stage: str,
    post_or_shadow_source_path: str,
    post_or_shadow_source_sha256: str,
    derived_from_shadow_evaluation: bool,
    shadow_comparison_path_str: Optional[str] = None,
    shadow_comparison_sha256: Optional[str] = None,
) -> dict[str, Any]:
    """Generic evaluator admitting unprotected two-flank windows and corroborated provisional/confirmed gaps."""
    if (
        calibration is None
        or getattr(calibration, "calibration_status", None) == "UNRESOLVED"
        or not getattr(calibration, "is_thickness_resolved", False)
        or not getattr(calibration, "default_wall_thickness_mm", None)
    ):
        raise UnresolvedCalibrationError("Drawing calibration is unresolved; cannot evaluate two-flank evidence.")

    annotator = TwoFlankWindowGapAnnotator(calibration=calibration)
    tolerances = annotator.tolerances

    # Fail closed on duplicate opening IDs in clusters or associations
    openings_by_id: dict[str, dict[str, Any]] = {}
    for op in openings:
        oid = str(op.get("id", ""))
        if not oid:
            raise TwoFlankApertureShadowError("Opening cluster entry is missing 'id'")
        if oid in openings_by_id:
            raise TwoFlankApertureShadowError(f"Duplicate opening_id in opening clusters: '{oid}'")
        openings_by_id[oid] = op

    def _index_assocs(items: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for a in items:
            oid = str(a.get("opening_id", ""))
            if not oid:
                raise TwoFlankApertureShadowError(f"Missing opening_id in {label}")
            if oid in out:
                raise TwoFlankApertureShadowError(f"Duplicate opening_id '{oid}' in {label}")
            out[oid] = a
        return out

    frozen_by_id = _index_assocs(frozen_associations, "frozen_pre_completion_associations")
    post_shadow_by_id = _index_assocs(post_or_shadow_associations, "post_or_shadow_associations")

    # Fail closed on malformed/duplicate walls
    wall_by_id: dict[str, dict[str, Any]] = {}
    wall_geoms: list[tuple[dict[str, Any], sg.LineString, tuple[float, float], tuple[float, float]]] = []
    for w in wall_assemblies:
        wid = str(w.get("id", ""))
        if not wid or wid in wall_by_id:
            raise TwoFlankApertureShadowError(f"Invalid or duplicate wall_id: '{wid}'")
        wl, pts, gerr = TwoFlankWindowGapAnnotator._extract_normalized_wall_centerline(w)
        if gerr is not None or wl is None or pts is None:
            raise TwoFlankApertureShadowError(f"Invalid wall geometry for '{wid}': {gerr}")
        wall_by_id[wid] = w
        wall_geoms.append((w, wl, pts[0], pts[-1]))

    # Index preserved gaps by opening_id (both singular and plural association references)
    gaps_by_oid: dict[str, list[dict[str, Any]]] = {}
    for g in preserved_gaps:
        oids_ref: list[str] = []
        if g.get("associated_opening_id"):
            oids_ref.append(str(g["associated_opening_id"]))
        for item in g.get("associated_opening_ids") or []:
            if item and str(item) not in oids_ref:
                oids_ref.append(str(item))
        for oid in oids_ref:
            gaps_by_oid.setdefault(oid, []).append(g)

    admitted: list[dict[str, Any]] = []
    excluded_or_review: list[dict[str, Any]] = []
    seen_admitted_oids: set[str] = set()

    for op in openings:
        oid = str(op["id"])
        otype = _enum_str(op.get("opening_type", "")).upper()
        op_handles = [str(p.get("handle") if isinstance(p, dict) else p) for p in (op.get("primitives") or [])]

        frozen_rec = frozen_by_id.get(oid)
        post_shadow_rec = post_shadow_by_id.get(oid)
        if frozen_rec is None or post_shadow_rec is None:
            raise TwoFlankApertureShadowError(f"Opening '{oid}' missing required association provenance record")

        stage_assoc_status = _enum_str(post_shadow_rec.get("association_status"))
        stage_is_quar = bool(
            post_shadow_rec.get("is_quarantined", False)
            or (post_shadow_rec.get("metadata") or {}).get("is_quarantined", False)
        )
        raw_width = op.get("width_mm")
        width_val = float(raw_width) if raw_width is not None else 0.0

        def _reject(status_code: str, reason: str, gap_meta: Optional[dict[str, Any]] = None) -> None:
            excluded_or_review.append(
                {
                    "opening_id": oid,
                    "opening_type": otype,
                    "exclusion_status": status_code,
                    "reason": reason,
                    "frozen_pre_completion_status": _enum_str(frozen_rec.get("association_status")),
                    "frozen_pre_completion_host": frozen_rec.get("host_wall_id"),
                    "shadow_or_post_stage_status": stage_assoc_status,
                    "shadow_or_post_stage_host": post_shadow_rec.get("host_wall_id"),
                    "gap_id": (gap_meta.get("gap_id") or gap_meta.get("id")) if gap_meta else None,
                    "gap_status": gap_meta.get("gap_status") if gap_meta else None,
                }
            )

        if otype != "WINDOW":
            _reject("REJECTED_NON_WINDOW_OPENING", f"Opening type '{otype}' is excluded from two-flank window evidence")
            continue

        # Classify whether opening belongs to a protected formed/quarantined gap vs diagnostic non-gap record
        linked_gaps = gaps_by_oid.get(oid, [])
        qualifying_gap: Optional[dict[str, Any]] = None
        if linked_gaps:
            if any(bool(g.get("is_quarantined", False)) for g in linked_gaps):
                q0 = next(g for g in linked_gaps if bool(g.get("is_quarantined", False)))
                _reject(
                    "EXCLUDED_QUARANTINED_GAP",
                    f"Existing quarantined gap {q0.get('gap_id') or q0.get('id')} is protected",
                    gap_meta=q0,
                )
                continue
            ambig_gaps = [g for g in linked_gaps if str(g.get("gap_status", "")) == "AMBIGUOUS_GAP"]
            if ambig_gaps:
                a0 = ambig_gaps[0]
                _reject(
                    "EXCLUDED_PROTECTED_AMBIGUOUS_GAP",
                    f"Existing protected gap {a0.get('gap_id') or a0.get('id')} (status=AMBIGUOUS_GAP) is excluded",
                    gap_meta=a0,
                )
                continue
            formed_gaps = [g for g in linked_gaps if str(g.get("gap_status", "")) in ("PROVISIONAL_GAP", "CONFIRMED_GAP")]
            if len(formed_gaps) > 1:
                _reject("EXCLUDED_AMBIGUOUS_MULTIPLE_GAPS", "Multiple provisional/confirmed gaps reference the same opening")
                continue
            if len(formed_gaps) == 1:
                qualifying_gap = formed_gaps[0]

        if qualifying_gap is not None:
            evidence_tier = "LEGACY_PROTECTED_GAP_CORROBORATED_TWO_FLANK"
        else:
            if stage_is_quar or stage_assoc_status in ("CONFIRMED_HOST", "REJECTED_OPENING_REVIEW"):
                _reject(
                    f"EXCLUDED_{stage_assoc_status or 'QUARANTINED'}",
                    f"Opening has status '{stage_assoc_status}' (quarantined={stage_is_quar}) and does not require two-flank gap evidence",
                )
                continue
            evidence_tier = "VERIFIED_UNPROTECTED_TWO_FLANK_WINDOW"

        # Validate aperture geometry
        ap_wkt = op.get("aperture_segment_wkt")
        if not ap_wkt:
            _reject("REJECTED_INVALID_APERTURE", "Missing aperture_segment_wkt", qualifying_gap)
            continue
        try:
            ap_line = load_wkt(ap_wkt)
        except Exception as exc:
            _reject("REJECTED_INVALID_APERTURE", f"Unparseable aperture geometry: {exc}", qualifying_gap)
            continue
        if ap_line.is_empty or ap_line.geom_type != "LineString":
            _reject("REJECTED_INVALID_APERTURE", f"Unsupported aperture geometry type: {ap_line.geom_type}", qualifying_gap)
            continue
        ap_pts = list(ap_line.coords)
        if len(ap_pts) != 2 or ap_line.length <= 0 or not math.isfinite(ap_line.length):
            _reject("REJECTED_INVALID_APERTURE", "Degenerate or multi-vertex aperture geometry", qualifying_gap)
            continue

        p1 = (float(ap_pts[0][0]), float(ap_pts[0][1]))
        p2 = (float(ap_pts[-1][0]), float(ap_pts[-1][1]))
        if any(not (math.isfinite(c[0]) and math.isfinite(c[1])) for c in (p1, p2)):
            _reject("REJECTED_INVALID_APERTURE", "Non-finite aperture coordinates", qualifying_gap)
            continue
        eff_width = width_val if (math.isfinite(width_val) and width_val > 0.0) else float(ap_line.length)
        tol_width = max(tolerances.aperture_interior_overlap_tolerance_mm, 0.05 * ap_line.length)
        if raw_width is not None and abs(float(raw_width) - ap_line.length) > tol_width:
            _reject(
                "REJECTED_INVALID_APERTURE",
                f"Aperture width {float(raw_width):.1f} disagrees with centerline length {ap_line.length:.1f}",
                qualifying_gap,
            )
            continue
        if eff_width < annotator.min_opening_width_mm:
            _reject(
                "REJECTED_SUB_THRESHOLD_WIDTH",
                f"Aperture width {eff_width:.1f} < calibrated min_opening_width_mm {annotator.min_opening_width_mm:.1f}",
                qualifying_gap,
            )
            continue

        # 1. Angle-independent full-network aperture interference scan
        ap_conflict = annotator._scan_full_network_interference(p1, p2, ap_line, eff_width, wall_geoms)
        if ap_conflict is not None:
            _reject("REJECTED_APERTURE_INTERFERENCE", ap_conflict, qualifying_gap)
            continue

        # 2. Calibrated non-circular longitudinal bracketing (forward and reversed)
        fwd = evaluate_aperture_longitudinal_bracketing((p1, p2), eff_width, wall_assemblies, tolerances)
        rev = evaluate_aperture_longitudinal_bracketing((p2, p1), eff_width, wall_assemblies, tolerances)
        bb, ba = fwd.get("best_before"), fwd.get("best_after")
        rbb, rba = rev.get("best_before"), rev.get("best_after")
        max_ov = float(fwd.get("max_interior_overlap_seen", 0.0))

        if max_ov > tolerances.aperture_interior_overlap_tolerance_mm:
            _reject(
                "REJECTED_OUT_OF_TOLERANCE_INTRUSION",
                f"Interior overlap {max_ov:.2f} exceeds calibrated limit {tolerances.aperture_interior_overlap_tolerance_mm:.2f}",
                qualifying_gap,
            )
            continue
        if bb is None or ba is None:
            _reject("REJECTED_ONE_SIDED_OR_MISSING_FLANK", str(fwd.get("evidence_description")), qualifying_gap)
            continue
        if not fwd.get("distinct_flanks") or bb["wall_id"] == ba["wall_id"]:
            _reject("REJECTED_NON_DISTINCT_FLANKS", "Flanks do not resolve to two distinct walls", qualifying_gap)
            continue
        if not fwd.get("bracketing_predicate_passed"):
            _reject("REJECTED_BRACKETING_FAILED", str(fwd.get("evidence_description")), qualifying_gap)
            continue
        rev_ok = bool(
            rev.get("bracketing_predicate_passed")
            and rev.get("distinct_flanks")
            and rbb is not None
            and rba is not None
            and rbb["wall_id"] == ba["wall_id"]
            and rba["wall_id"] == bb["wall_id"]
        )
        if not rev_ok:
            _reject("REJECTED_DIRECTIONAL_ASYMMETRY", "Bracketing is not symmetric under reversed aperture endpoints", qualifying_gap)
            continue

        # 3. Competing flank pairs check
        comp_err = annotator._check_competing_flank_pairs(p1, p2, eff_width, wall_geoms)
        if comp_err is not None:
            _reject("REJECTED_COMPETING_FLANK_PAIRS", comp_err, qualifying_gap)
            continue

        # 4. Disjoint primitive ownership between before/after flanks
        wb = wall_by_id[bb["wall_id"]]
        wa = wall_by_id[ba["wall_id"]]
        hb = {str(p.get("handle") if isinstance(p, dict) else p) for p in (wb.get("primitives") or [])}
        ha = {str(p.get("handle") if isinstance(p, dict) else p) for p in (wa.get("primitives") or [])}
        if not hb or not ha or not hb.isdisjoint(ha):
            _reject(
                "REJECTED_SHARED_FLANK_OWNERSHIP",
                f"Flanking walls {bb['wall_id']} and {ba['wall_id']} share CAD primitives or lack primitive ownership",
                qualifying_gap,
            )
            continue

        # 5. If corroborating a protected gap, verify declared flanks match independently derived flanks
        if qualifying_gap is not None:
            declared_flanks = {
                str(x)
                for x in (
                    qualifying_gap.get("verified_flank_wall_ids")
                    or qualifying_gap.get("adjacent_wall_ids")
                    or qualifying_gap.get("wall_assembly_ids")
                    or []
                )
                if x
            }
            derived_flanks = {bb["wall_id"], ba["wall_id"]}
            if declared_flanks and derived_flanks != declared_flanks:
                _reject(
                    "REJECTED_GAP_FLANK_MISMATCH",
                    f"Declared gap flanks {sorted(declared_flanks)} disagree with independently derived flanks {sorted(derived_flanks)}",
                    qualifying_gap,
                )
                continue

        # 6. Independent CAD jamb / end-cap verification
        op_hset = set(op_handles)
        caps_before = find_independent_jamb_end_caps(wb, p1, parsed_entities, op_hset, calibration, tolerances)
        caps_after = find_independent_jamb_end_caps(wa, p2, parsed_entities, op_hset, calibration, tolerances)
        if not caps_before or not caps_after:
            _reject(
                "REJECTED_ABSENT_CAD_END_CAPS",
                f"Absent independent transverse CAD end-cap evidence (before={len(caps_before)}, after={len(caps_after)})",
                qualifying_gap,
            )
            continue

        if oid in seen_admitted_oids:
            raise TwoFlankApertureShadowError(f"Duplicate admitted opening_id '{oid}'")
        seen_admitted_oids.add(oid)

        frozen_blk = {
            "stage": "FROZEN_PRE_COMPLETION_BASELINE",
            "source_artifact": frozen_assoc_path_str,
            "source_artifact_sha256": frozen_assoc_sha256,
            "association_status": _enum_str(frozen_rec.get("association_status")),
            "host_wall_id": frozen_rec.get("host_wall_id"),
            "winning_candidate_id": frozen_rec.get("winning_candidate_id"),
            "runner_up_candidate_id": frozen_rec.get("runner_up_candidate_id"),
            "score_margin": frozen_rec.get("score_margin"),
            "matched_gap_id": frozen_rec.get("matched_gap_id"),
            "record_mutated": False,
            "snapshot": _build_association_snapshot(frozen_rec),
        }

        shadow_blk = {
            "stage": post_or_shadow_stage,
            "derived_from_shadow_evaluation": derived_from_shadow_evaluation,
            "source_artifact": post_or_shadow_source_path,
            "source_artifact_sha256": post_or_shadow_source_sha256,
            "association_status": stage_assoc_status,
            "host_wall_id": post_shadow_rec.get("host_wall_id"),
            "winning_candidate_id": post_shadow_rec.get("winning_candidate_id"),
            "runner_up_candidate_id": post_shadow_rec.get("runner_up_candidate_id"),
            "score_margin": post_shadow_rec.get("score_margin"),
            "matched_gap_id": post_shadow_rec.get("matched_gap_id"),
            "snapshot": _build_association_snapshot(post_shadow_rec),
        }

        rec_out: dict[str, Any] = {
            "opening_id": oid,
            "opening_type": otype,
            "evidence_tier": evidence_tier,
            "source_primitive_handles": op_handles,
            "aperture_endpoints": [[round(p1[0], 2), round(p1[1], 2)], [round(p2[0], 2), round(p2[1], 2)]],
            "aperture_width_mm": round(eff_width, 2),
            "before_flank": {
                "wall_id": bb["wall_id"],
                "primitive_handles": sorted(hb),
                "projected_interval_mm": [round(bb["interval"][0], 2), round(bb["interval"][1], 2)],
                "distance_to_jamb_mm": round(bb["dist"], 2),
                "normal_offset_mm": round(bb["normal_offset"], 2),
                "angular_difference_deg": round(bb["ang_diff"], 2),
                "jamb_end_caps": caps_before,
            },
            "after_flank": {
                "wall_id": ba["wall_id"],
                "primitive_handles": sorted(ha),
                "projected_interval_mm": [round(ba["interval"][0], 2), round(ba["interval"][1], 2)],
                "distance_to_jamb_mm": round(ba["dist"], 2),
                "normal_offset_mm": round(ba["normal_offset"], 2),
                "angular_difference_deg": round(ba["ang_diff"], 2),
                "jamb_end_caps": caps_after,
            },
            "calibrated_overlap_mm": round(max_ov, 2),
            "max_angular_difference_deg": round(max(float(bb["ang_diff"]), float(ba["ang_diff"])), 2),
            "reversal_direction_invariant": True,
            "disjoint_primitive_ownership": True,
            "aperture_interference_free": True,
            "shadow_unique_host_wall_id": None,
            "adds_graph_edge": False,
            "physical_attachment_promoted": False,
            "continuity_through_aperture": False,
            "frozen_pre_completion_association": frozen_blk,
            "shadow_or_post_stage_association": shadow_blk,
            "stage_difference": {
                "status_changed": frozen_blk["association_status"] != shadow_blk["association_status"],
                "host_changed": frozen_blk["host_wall_id"] != shadow_blk["host_wall_id"],
                "changed_between_stages": (
                    frozen_blk["association_status"] != shadow_blk["association_status"]
                    or frozen_blk["host_wall_id"] != shadow_blk["host_wall_id"]
                ),
                "frozen_pre_completion": f"{frozen_blk['association_status']} / {frozen_blk['host_wall_id']}",
                "shadow_or_post_stage": f"{shadow_blk['association_status']} / {shadow_blk['host_wall_id']}",
            },
            "source_provenance": {
                "dxf_path": dxf_path_str,
                "dxf_sha256": dxf_sha256,
                "completion_path": completion_path_str,
                "completion_sha256": completion_sha256,
                "shadow_comparison_path": shadow_comparison_path_str,
                "shadow_comparison_sha256": shadow_comparison_sha256,
            },
        }
        if qualifying_gap is not None:
            rec_out["original_gap"] = {
                "gap_id": qualifying_gap.get("gap_id") or qualifying_gap.get("id"),
                "gap_status": qualifying_gap.get("gap_status"),
                "host_wall_assembly_id": qualifying_gap.get("host_wall_assembly_id"),
                "matched_oa_gap_id": frozen_rec.get("matched_gap_id"),
                "source_artifact": completion_path_str,
                "source_artifact_sha256": completion_sha256,
                "preserved_unchanged": True,
            }
        admitted.append(rec_out)

    validate_two_flank_stage_separation(
        admitted,
        frozen_assoc_by_id=frozen_by_id,
        post_or_shadow_assoc_by_id=post_shadow_by_id,
        expected_frozen_sha256=frozen_assoc_sha256,
        expected_post_or_shadow_stage=post_or_shadow_stage,
    )

    unprotected_cnt = sum(1 for r in admitted if r["evidence_tier"] == "VERIFIED_UNPROTECTED_TWO_FLANK_WINDOW")
    legacy_gap_cnt = sum(1 for r in admitted if r["evidence_tier"] == "LEGACY_PROTECTED_GAP_CORROBORATED_TWO_FLANK")
    changed_stage_cnt = sum(1 for r in admitted if r["stage_difference"]["changed_between_stages"])

    return {
        "evaluated_openings_count": len(openings),
        "admitted_count": len(admitted),
        "verified_unprotected_two_flank_windows_count": unprotected_cnt,
        "legacy_protected_gap_corroborated_count": legacy_gap_cnt,
        "excluded_or_review_count": len(excluded_or_review),
        "stage_difference_count": changed_stage_cnt,
        "tolerances": tolerances.to_dict(),
        "admitted_records": admitted,
        "excluded_or_review_records": excluded_or_review,
    }


def export_two_flank_aperture_shadow_report(
    dxf_path: str | Path,
    completion_json_path: str | Path,
    output_dir: str | Path,
    expected_dxf_sha256: str,
    shadow_comparison_json_path: Optional[str | Path] = None,
    expected_shadow_comparison_sha256: Optional[str] = None,
    expected_completion_sha256: Optional[str] = None,
    base_dir: Optional[str | Path] = None,
    invocation_command: Optional[str] = None,
) -> dict[str, Any]:
    """Fail-closed CLI/API entry point exporting non-owning two-flank aperture evidence to a fresh directory."""
    root = Path(base_dir).resolve() if base_dir is not None else Path.cwd().resolve()

    dxf_p = _resolve_repo_or_local(str(dxf_path), root)
    comp_p = _resolve_repo_or_local(str(completion_json_path), root)

    dxf_bytes, dxf_sha = _read_and_hash_verified_bytes(dxf_p, expected_dxf_sha256, "active DXF")
    del dxf_bytes
    comp_bytes, comp_sha = _read_and_hash_verified_bytes(comp_p, expected_completion_sha256, "completion JSON")
    comp_data = _parse_json_bytes(comp_bytes, "completion JSON")

    # Verify completion JSON binds cleanly to the exact active DXF
    comp_src_sha = comp_data.get("source_sha256")
    if not comp_src_sha or _normalize_sha256(comp_src_sha, "completion.source_sha256") != dxf_sha:
        raise TwoFlankApertureShadowError("Completion JSON source_sha256 missing or mismatches active DXF")
    comp_fn = comp_data.get("filename") or comp_data.get("source_filename")
    if comp_fn and os.path.basename(str(comp_fn)) != dxf_p.name:
        raise TwoFlankApertureShadowError(f"Completion JSON filename '{comp_fn}' mismatches active DXF '{dxf_p.name}'")

    cal_prov = comp_data.get("calibration_provenance")
    if not isinstance(cal_prov, dict):
        raise TwoFlankApertureShadowError("Completion JSON is missing calibration_provenance")
    cal_sha = cal_prov.get("source_sha256")
    if not cal_sha or _normalize_sha256(cal_sha, "calibration_provenance.source_sha256") != dxf_sha:
        raise TwoFlankApertureShadowError("calibration_provenance.source_sha256 missing or mismatches active DXF")

    # Verify required dependency artifacts (seed_wall_network, opening_clusters, opening_wall_associations)
    deps = comp_data.get("dependency_artifacts")
    if not isinstance(deps, dict):
        raise TwoFlankApertureShadowError("Completion JSON is missing dependency_artifacts")

    bound_dep_paths: dict[str, Path] = {}
    bound_dep_shas: dict[str, str] = {}
    bound_dep_data: dict[str, dict[str, Any]] = {}
    seen_dep_resolved: set[Path] = set()

    for dep_key in ("seed_wall_network", "opening_clusters", "opening_wall_associations"):
        rec = deps.get(dep_key)
        if not isinstance(rec, dict):
            raise TwoFlankApertureShadowError(f"Missing required dependency_artifacts['{dep_key}']")
        dep_path_str = rec.get("path")
        dep_src_sha = rec.get("source_sha256")
        dep_art_sha = rec.get("artifact_sha256")
        if not dep_path_str or not dep_src_sha or not dep_art_sha:
            raise TwoFlankApertureShadowError(f"Dependency '{dep_key}' is missing path, source_sha256, or artifact_sha256")
        if _normalize_sha256(dep_src_sha, f"{dep_key}.source_sha256") != dxf_sha:
            raise TwoFlankApertureShadowError(f"Dependency '{dep_key}' source_sha256 mismatches active DXF")
        dep_p = _resolve_repo_or_local(str(dep_path_str), root)
        if dep_p in seen_dep_resolved or dep_p == comp_p or dep_p == dxf_p:
            raise TwoFlankApertureShadowError(f"Ambiguous aliased dependency path for '{dep_key}': {dep_p}")
        seen_dep_resolved.add(dep_p)
        raw_b, act_sha = _read_and_hash_verified_bytes(dep_p, str(dep_art_sha), f"dependency '{dep_key}'")
        bound_dep_paths[dep_key] = dep_p
        bound_dep_shas[dep_key] = act_sha
        bound_dep_data[dep_key] = _parse_json_bytes(raw_b, f"dependency '{dep_key}'")

    oc_data = bound_dep_data["opening_clusters"]
    oa_data = bound_dep_data["opening_wall_associations"]

    # Verify opening_clusters & opening_wall_associations own source_sha256 match DXF
    for key_lbl, d_obj in (("opening_clusters", oc_data), ("opening_wall_associations", oa_data)):
        s_sha = d_obj.get("source_sha256")
        if not s_sha or _normalize_sha256(s_sha, f"{key_lbl}.source_sha256") != dxf_sha:
            raise TwoFlankApertureShadowError(f"{key_lbl}.source_sha256 missing or mismatches active DXF")

    base_walls = list(comp_data.get("all_completed_walls") or [])
    preserved_gaps = list(comp_data.get("preserved_opening_gaps") or [])
    frozen_assocs = list(oa_data.get("associations") or [])
    all_openings = list(oc_data.get("door_openings") or []) + list(oc_data.get("window_openings") or [])

    # Fail closed early on duplicate opening IDs in source opening_clusters or frozen associations
    seen_cluster_oids: set[str] = set()
    for op in all_openings:
        oid = str(op.get("id", ""))
        if not oid:
            raise TwoFlankApertureShadowError("Opening cluster entry missing 'id'")
        if oid in seen_cluster_oids:
            raise TwoFlankApertureShadowError(f"Duplicate opening_id in opening_clusters: '{oid}'")
        seen_cluster_oids.add(oid)
    seen_assoc_oids: set[str] = set()
    for a in frozen_assocs:
        oid = str(a.get("opening_id", ""))
        if not oid:
            raise TwoFlankApertureShadowError("Association record missing 'opening_id'")
        if oid in seen_assoc_oids:
            raise TwoFlankApertureShadowError(f"Duplicate opening_id in opening_wall_associations: '{oid}'")
        seen_assoc_oids.add(oid)

    cal = DrawingCalibration.from_dict(cal_prov)
    sc_path_resolved: Optional[Path] = None
    sc_sha: Optional[str] = None
    sc_data: Optional[dict[str, Any]] = None

    if shadow_comparison_json_path is not None:
        if not expected_shadow_comparison_sha256:
            raise TwoFlankApertureShadowError(
                "Trusted --expected-shadow-comparison-sha256 is required whenever --shadow-comparison-json is supplied."
            )
        sc_path_resolved = _resolve_repo_or_local(str(shadow_comparison_json_path), root)
        if sc_path_resolved in seen_dep_resolved or sc_path_resolved == comp_p or sc_path_resolved == dxf_p:
            raise TwoFlankApertureShadowError(f"Ambiguous aliased shadow_comparison path: {sc_path_resolved}")
        sc_bytes, sc_sha = _read_and_hash_verified_bytes(sc_path_resolved, expected_shadow_comparison_sha256, "shadow comparison JSON")
        sc_data = _parse_json_bytes(sc_bytes, "shadow comparison JSON")
        sc_inputs = sc_data.get("input_sha256_verified")
        if not isinstance(sc_inputs, dict) or not sc_inputs:
            raise TwoFlankApertureShadowError("Shadow comparison JSON missing input_sha256_verified bindings")
        matched_dxf = any(str(v).strip().upper() == dxf_sha for v in sc_inputs.values())
        matched_comp = any(str(v).strip().upper() == comp_sha for v in sc_inputs.values())
        if not matched_dxf or not matched_comp:
            raise TwoFlankApertureShadowError("Shadow comparison input_sha256_verified does not bind active DXF and completion JSON")

        # Assemble active shadow wall network (base + shadow accepted walls) without mutating completion
        wall_ids_seen = {str(w.get("id")) for w in base_walls}
        active_walls = list(base_walls)
        for w in list(sc_data.get("accepted_host_walls_r2") or []) + list(sc_data.get("accepted_interior_walls_r3") or []):
            wid = str(w.get("id", ""))
            if not wid or wid in wall_ids_seen:
                raise TwoFlankApertureShadowError(f"Duplicate or invalid shadow wall id: '{wid}'")
            wall_ids_seen.add(wid)
            active_walls.append(w)

        shadow_assoc_res = OpeningWallAssociator(
            wall_assemblies=active_walls,
            provisional_opening_gaps=[],
            openings=all_openings,
            calibration=cal,
        ).run_association(filename=dxf_p.name)
        post_or_shadow_assocs = [
            a.model_dump() if hasattr(a, "model_dump") else (a.to_dict() if hasattr(a, "to_dict") else a)
            for a in shadow_assoc_res.associations
        ]
        post_or_shadow_stage = "SHADOW_STAGE_POST_REPAIR"
        post_or_shadow_src_path = str(shadow_comparison_json_path)
        post_or_shadow_src_sha = sc_sha
        derived_eval = True
    else:
        active_walls = base_walls
        post_comp_block = comp_data.get("post_completion_association_without_synthesized_gaps")
        if isinstance(post_comp_block, dict) and isinstance(post_comp_block.get("associations"), list) and len(post_comp_block["associations"]) == len(all_openings):
            post_or_shadow_assocs = list(post_comp_block["associations"])
            post_or_shadow_stage = "POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS"
            post_or_shadow_src_path = str(completion_json_path)
            post_or_shadow_src_sha = comp_sha
            derived_eval = False
        else:
            post_assoc_res = OpeningWallAssociator(
                wall_assemblies=active_walls,
                provisional_opening_gaps=[],
                openings=all_openings,
                calibration=cal,
            ).run_association(filename=dxf_p.name)
            post_or_shadow_assocs = [
                a.model_dump() if hasattr(a, "model_dump") else (a.to_dict() if hasattr(a, "to_dict") else a)
                for a in post_assoc_res.associations
            ]
            post_or_shadow_stage = "POST_COMPLETION_WITHOUT_SYNTHESIZED_GAPS"
            post_or_shadow_src_path = str(completion_json_path)
            post_or_shadow_src_sha = comp_sha
            derived_eval = True

    protected_inputs = [dxf_p, comp_p] + list(bound_dep_paths.values())
    if sc_path_resolved is not None:
        protected_inputs.append(sc_path_resolved)

    # Parse DXF read-only using calibration scale
    from cad_automation.engine import ValidationEngine

    engine = ValidationEngine()
    parsed_dxf = engine.parser.parse_file(str(dxf_p))
    engine.normalizer.normalize_entities(parsed_dxf.entities, scale_to_mm=cal.scale_to_mm)

    eval_res = evaluate_two_flank_aperture_evidence(
        openings=all_openings,
        frozen_associations=frozen_assocs,
        post_or_shadow_associations=post_or_shadow_assocs,
        wall_assemblies=active_walls,
        preserved_gaps=preserved_gaps,
        parsed_entities=parsed_dxf.entities,
        calibration=cal,
        dxf_path_str=str(dxf_path),
        dxf_sha256=dxf_sha,
        completion_path_str=str(completion_json_path),
        completion_sha256=comp_sha,
        frozen_assoc_path_str=str(deps["opening_wall_associations"]["path"]),
        frozen_assoc_sha256=bound_dep_shas["opening_wall_associations"],
        post_or_shadow_stage=post_or_shadow_stage,
        post_or_shadow_source_path=post_or_shadow_src_path,
        post_or_shadow_source_sha256=post_or_shadow_src_sha,
        derived_from_shadow_evaluation=derived_eval,
        shadow_comparison_path_str=str(shadow_comparison_json_path) if shadow_comparison_json_path is not None else None,
        shadow_comparison_sha256=sc_sha,
    )

    out_dir_resolved = _reserve_fresh_output_dir(Path(output_dir), protected_inputs, root)

    evidence_payload = {
        "report_type": "OPT_IN_TWO_FLANK_APERTURE_SHADOW_REPORT",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "shadow_reporting_only": True,
        "production_readiness_gate": "REVIEW_REQUIRED",
        "constraints": {
            "unique_host_promoted": False,
            "frozen_associations_modified": False,
            "frozen_gaps_modified": False,
            "adds_graph_edge": False,
            "physical_attachment_promoted": False,
            "continuity_through_aperture": False,
            "default_cad_outputs_changed": False,
        },
        "source_integrity": {
            "dxf": {"path": str(dxf_path), "sha256": dxf_sha},
            "completion_json": {"path": str(completion_json_path), "sha256": comp_sha},
            "dependencies": {
                k: {"path": str(deps[k]["path"]), "sha256": bound_dep_shas[k]}
                for k in ("seed_wall_network", "opening_clusters", "opening_wall_associations")
            },
            "shadow_comparison_json": (
                {"path": str(shadow_comparison_json_path), "sha256": sc_sha}
                if shadow_comparison_json_path is not None
                else None
            ),
        },
        "calibration": {
            "unit": cal.detected_unit,
            "scale_to_mm": cal.scale_to_mm,
            "default_wall_thickness_mm": cal.default_wall_thickness_mm,
        },
        "wall_network_counts": {
            "base_completed_walls_count": len(base_walls),
            "evaluated_walls_count": len(active_walls),
            "frozen_associations_count": len(frozen_assocs),
            "preserved_gaps_count": len(preserved_gaps),
        },
        "summary": {
            "evaluated_openings_count": eval_res["evaluated_openings_count"],
            "admitted_count": eval_res["admitted_count"],
            "verified_unprotected_two_flank_windows_count": eval_res["verified_unprotected_two_flank_windows_count"],
            "legacy_protected_gap_corroborated_count": eval_res["legacy_protected_gap_corroborated_count"],
            "excluded_or_review_count": eval_res["excluded_or_review_count"],
            "stage_difference_count": eval_res["stage_difference_count"],
            "tolerances": eval_res["tolerances"],
        },
        "admitted_records": eval_res["admitted_records"],
        "excluded_or_review_records": eval_res["excluded_or_review_records"],
    }

    ev_path = out_dir_resolved / "two_flank_aperture_shadow.json"
    ev_bytes = (json.dumps(evidence_payload, indent=2) + "\n").encode("utf-8")
    _write_bytes_exclusive(ev_path, ev_bytes)

    md_text = _render_markdown_summary(evidence_payload)
    sum_path = out_dir_resolved / "summary.md"
    sum_bytes = md_text.encode("utf-8")
    _write_bytes_exclusive(sum_path, sum_bytes)

    # Re-verify source inputs were untouched during execution
    post_source_checks: dict[str, Any] = {}
    for lbl, p, exp in [
        (str(dxf_path), dxf_p, dxf_sha),
        (str(completion_json_path), comp_p, comp_sha),
    ] + [(str(deps[k]["path"]), bound_dep_paths[k], bound_dep_shas[k]) for k in ("seed_wall_network", "opening_clusters", "opening_wall_associations")]:
        _, act = _read_and_hash_verified_bytes(p, exp, lbl)
        post_source_checks[lbl] = {"expected": exp, "actual": act, "matched": True}
    if sc_path_resolved is not None and sc_sha is not None:
        _, act = _read_and_hash_verified_bytes(sc_path_resolved, sc_sha, str(shadow_comparison_json_path))
        post_source_checks[str(shadow_comparison_json_path)] = {"expected": sc_sha, "actual": act, "matched": True}

    ev_sha = compute_bytes_sha256_upper(ev_bytes)
    sum_sha = compute_bytes_sha256_upper(sum_bytes)
    manifest = {
        "manifest_type": "TWO_FLANK_APERTURE_SHADOW_ENGINE_VERIFICATION_MANIFEST",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "production_readiness_gate": "REVIEW_REQUIRED",
        "invocation": invocation_command,
        "post_write_source_invariance_verified": True,
        "verified_source_hashes": post_source_checks,
        "summary": evidence_payload["summary"],
        "wall_network_counts": evidence_payload["wall_network_counts"],
        "outputs": {
            "two_flank_aperture_shadow.json": {"path": str(ev_path), "size_bytes": len(ev_bytes), "sha256": ev_sha},
            "summary.md": {"path": str(sum_path), "size_bytes": len(sum_bytes), "sha256": sum_sha},
        },
    }
    man_path = out_dir_resolved / "verification_manifest.json"
    man_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    _write_bytes_exclusive(man_path, man_bytes)

    return {
        "two_flank_aperture_shadow": str(ev_path),
        "summary_md": str(sum_path),
        "verification_manifest": str(man_path),
        "summary": evidence_payload["summary"],
        "sha256": {
            "two_flank_aperture_shadow.json": ev_sha,
            "summary.md": sum_sha,
            "verification_manifest.json": compute_bytes_sha256_upper(man_bytes),
        },
    }


def _render_markdown_summary(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    wc = payload["wall_network_counts"]
    lines = [
        "# Opt-In Two-Flank Aperture Shadow Evidence Report",
        "",
        f"> **Scope & Gate:** Opt-in read-only engine report. **`production_readiness_gate = {payload['production_readiness_gate']}`**, **`shadow_unique_host_wall_id = null`**, **`adds_graph_edge = false`**, **`continuity_through_aperture = false`**.",
        "",
        f"- **DXF:** `{payload['source_integrity']['dxf']['path']}` (`{payload['source_integrity']['dxf']['sha256']}`)",
        f"- **Completion:** `{payload['source_integrity']['completion_json']['path']}` (`{payload['source_integrity']['completion_json']['sha256']}`)",
        f"- **Walls / Openings / Frozen Assocs / Gaps:** `{wc['evaluated_walls_count']}` evaluated walls (`{wc['base_completed_walls_count']}` base) / `{s['evaluated_openings_count']}` openings / `{wc['frozen_associations_count']}` frozen assocs / `{wc['preserved_gaps_count']}` preserved gaps",
        f"- **Admissions:** **`{s['admitted_count']}`** (`{s['verified_unprotected_two_flank_windows_count']}` unprotected + `{s['legacy_protected_gap_corroborated_count']}` corroborated legacy gaps); excluded/review=`{s['excluded_or_review_count']}`; stage differences=`{s['stage_difference_count']}`.",
        "",
        "| Opening ID | Evidence Tier | Width (mm) | Before Flank (Handles / Caps) | After Flank (Handles / Caps) | Frozen Pre-Completion | Shadow / Post Stage | Legacy Gap | Shadow Host |",
        "|---|---|---:|---|---|---|---|---|---|",
    ]
    for r in payload["admitted_records"]:
        bf, af = r["before_flank"], r["after_flank"]
        sd = r["stage_difference"]
        gap_str = f"`{r['original_gap']['gap_id']}` (`{r['original_gap']['gap_status']}`)" if "original_gap" in r else "—"
        lines.append(
            f"| `{r['opening_id']}` | `{r['evidence_tier']}` | `{r['aperture_width_mm']}` | "
            f"`{bf['wall_id']}` (`{','.join(bf['primitive_handles'])}` / `{','.join(c['handle'] for c in bf['jamb_end_caps'])}`) | "
            f"`{af['wall_id']}` (`{','.join(af['primitive_handles'])}` / `{','.join(c['handle'] for c in af['jamb_end_caps'])}`) | "
            f"`{sd['frozen_pre_completion']}` | `{sd['shadow_or_post_stage']}` | {gap_str} | `null` |"
        )
    lines.append("")
    return "\n".join(lines)
