from __future__ import annotations

"""Opt-in read-only downstream evidence package exporter.

Converts a digest-pinned shadow-readiness contract JSON and its verified baseline
and shadow source artifacts into a non-authoritative downstream reporting package
(JSON, concise Markdown summary, and verification manifest).

Fail-closed guarantees:
- Trusted SHA-256 contract digest is mandatory (both CLI and API); the same raw
  bytes that are hashed are decoded and validated (no hash-then-re-read race).
- Required bound source artifacts (DXF source, completion JSON, opening clusters
  JSON, pre-completion associations JSON, and primary shadow comparison JSON) must
  all exist inside the contract bindings with matching live disk SHA-256 digests
  and internally consistent IDs, provisional gaps, associations, endpoints,
  virtual junctions, and graph components.
- Evidence-level unique host must remain null; no edges, walls, through-aperture
  continuity, or promoted virtual attachments may appear.
- Destination folder is reserved atomically (`mkdir(..., exist_ok=False)`) and all
  outputs are created exclusively (`O_CREAT | O_EXCL`), never overwriting prior
  artifacts or aliasing protected paths. Verification manifest is finalized last.
"""

from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Optional


class DownstreamEvidenceReportError(ValueError):
    """Raised when downstream evidence inputs, invariants, or output paths fail validation."""


_HEX64_RE = re.compile(r"^[0-9A-Fa-f]{64}$")


def compute_sha256_upper(path: str | Path) -> str:
    return compute_bytes_sha256_upper(Path(path).read_bytes())


def compute_bytes_sha256_upper(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest().upper()


def _read_and_hash_verified_bytes(
    path: Path,
    expected_sha256: Optional[str],
    label: str,
) -> tuple[bytes, str]:
    if not path.exists() or not path.is_file():
        raise DownstreamEvidenceReportError(f"{label} not found: {path}")
    raw = path.read_bytes()
    actual = compute_bytes_sha256_upper(raw)
    if expected_sha256 is not None:
        exp = _normalize_sha256(expected_sha256, label)
        if actual != exp:
            raise DownstreamEvidenceReportError(
                f"{label} SHA-256 mismatch: expected {exp}, actual {actual}"
            )
    return raw, actual


def _normalize_sha256(val: Any, label: str) -> str:
    if not isinstance(val, str) or not _HEX64_RE.match(val.strip()):
        raise DownstreamEvidenceReportError(
            f"Valid 64-hex SHA-256 digest required for {label}"
        )
    return val.strip().upper()


def _parse_json_bytes(raw: bytes, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise DownstreamEvidenceReportError(f"Malformed UTF-8/JSON in {label}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise DownstreamEvidenceReportError(
            f"Expected JSON object in {label}, got {type(parsed).__name__}"
        )
    return parsed


def _resolve_repo_or_local(path_str: str, base_dir: Path) -> Path:
    p = Path(path_str)
    if p.is_absolute():
        return p.resolve()
    cand = (base_dir / p).resolve()
    if cand.exists():
        return cand
    return Path(path_str).resolve()


def _validate_and_reserve_output_dir(
    out_dir: Path,
    contract_path: Path,
    binding_paths: list[Path],
    base_dir: Path,
) -> Path:
    """Validate non-aliasing constraints and atomically reserve a fresh destination folder."""
    resolved_out = out_dir.resolve()
    forbidden_roots = {
        (base_dir / "input").resolve(),
        (base_dir / "src").resolve(),
        (base_dir / "tests").resolve(),
        (base_dir / "reports").resolve(),
    }
    if resolved_out in forbidden_roots:
        raise DownstreamEvidenceReportError(
            f"Refusing unsafe output directory aliasing protected root: {out_dir}"
        )
    for protected_tree in (
        (base_dir / "input").resolve(),
        (base_dir / "src").resolve(),
        (base_dir / "tests").resolve(),
    ):
        if resolved_out == protected_tree or protected_tree in resolved_out.parents:
            raise DownstreamEvidenceReportError(
                f"Refusing output directory inside protected workspace tree '{protected_tree}': {out_dir}"
            )

    protected_files = {contract_path.resolve()} | {bp.resolve() for bp in binding_paths}
    if resolved_out == contract_path.resolve().parent:
        raise DownstreamEvidenceReportError(
            f"Refusing output directory aliasing authoritative contract directory: {out_dir}"
        )
    if resolved_out in protected_files:
        raise DownstreamEvidenceReportError(
            f"Refusing output directory aliasing a bound input file: {out_dir}"
        )
    for bp in protected_files:
        if resolved_out == bp.parent:
            raise DownstreamEvidenceReportError(
                f"Refusing output directory aliasing bound artifact folder '{bp.parent}': {out_dir}"
            )

    # Reject if target already exists BEFORE creating parents, and reserve atomically with exist_ok=False
    if resolved_out.exists():
        raise DownstreamEvidenceReportError(
            f"Refusing existing destination directory (must be fresh and non-overwriting): {out_dir}"
        )
    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.mkdir(resolved_out)
    except FileExistsError as exc:
        raise DownstreamEvidenceReportError(
            f"Destination directory already exists or was claimed concurrently (leaving untouched): {out_dir}"
        ) from exc
    return resolved_out


def _write_bytes_exclusive(path: Path, payload: bytes) -> None:
    """Atomically create a new file (O_CREAT | O_EXCL); never overwrite existing files."""
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(str(path), flags, 0o644)
    except FileExistsError as exc:
        raise DownstreamEvidenceReportError(
            f"Refusing exclusive write to existing file (leaving untouched): {path}"
        ) from exc
    with os.fdopen(fd, "wb") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())


def _require_dict(obj: Any, ctx: str) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise DownstreamEvidenceReportError(f"Expected object for {ctx}, got {type(obj).__name__}")
    return obj


def _require_list(obj: Any, ctx: str) -> list[Any]:
    if not isinstance(obj, list):
        raise DownstreamEvidenceReportError(f"Expected list for {ctx}, got {type(obj).__name__}")
    return obj


def _locate_bound_roles_and_verify(
    verified_bindings: dict[str, str],
    binding_bytes_by_key: dict[str, bytes],
    binding_paths_by_key: dict[str, Path],
) -> dict[str, Any]:
    """Identify required primary shadow/baseline source roles generically via verified schema/bindings."""
    parsed_jsons: dict[str, dict[str, Any]] = {}
    shadow_candidates: list[tuple[str, dict[str, Any]]] = []
    for k, raw in binding_bytes_by_key.items():
        if k.lower().endswith(".json"):
            obj = _parse_json_bytes(raw, f"bound JSON '{k}'")
            parsed_jsons[k] = obj
            if (
                obj.get("label") == "primary"
                and "candidate_shadow_summary" in obj
                and "post_repair_virtual_junctions" in obj
                and "input_sha256_verified" in obj
            ):
                shadow_candidates.append((k, obj))

    if len(shadow_candidates) != 1:
        raise DownstreamEvidenceReportError(
            f"Expected exactly 1 primary shadow comparison JSON in bound artifacts, found {len(shadow_candidates)}"
        )
    sc_key, sc_data = shadow_candidates[0]

    sc_verified_inputs = _require_dict(sc_data.get("input_sha256_verified"), f"{sc_key}.input_sha256_verified")
    norm_to_binding_key = {str(Path(k)).replace("\\", "/"): k for k in verified_bindings}
    resolved_to_binding_key = {binding_paths_by_key[k].resolve(): k for k in verified_bindings}

    def _find_binding_key(path_hint: str) -> Optional[str]:
        norm = str(Path(path_hint)).replace("\\", "/")
        if norm in norm_to_binding_key:
            return norm_to_binding_key[norm]
        for bkey, bpath in binding_paths_by_key.items():
            if bpath.resolve() == Path(path_hint).resolve():
                return bkey
        return None

    # Resolve primary DXF and 3 core baseline artifacts declared inside primary shadow comparison
    dxf_key: Optional[str] = None
    comp_key: Optional[str] = None
    oc_key: Optional[str] = None
    assoc_key: Optional[str] = None

    for dep_path_str, dep_sha in sc_verified_inputs.items():
        bkey = _find_binding_key(dep_path_str)
        if bkey is None:
            raise DownstreamEvidenceReportError(
                f"Shadow comparison source binding '{dep_path_str}' missing from contract input_and_frozen_integrity"
            )
        exp_sha = _normalize_sha256(dep_sha, f"{sc_key}.input_sha256_verified['{dep_path_str}']")
        if verified_bindings[bkey] != exp_sha:
            raise DownstreamEvidenceReportError(
                f"Cross-binding SHA-256 mismatch on '{bkey}': contract={verified_bindings[bkey]} vs shadow_comparison={exp_sha}"
            )
        if bkey.lower().endswith(".dxf"):
            dxf_key = bkey
        elif bkey in parsed_jsons:
            j = parsed_jsons[bkey]
            if "all_completed_walls" in j and "preserved_opening_gaps" in j:
                comp_key = bkey
            elif "door_openings" in j and "window_openings" in j:
                oc_key = bkey
            elif "associations" in j and "total_openings_evaluated" in j:
                assoc_key = bkey

    missing_roles = [
        name
        for name, val in (
            ("primary_dxf", dxf_key),
            ("completion_json", comp_key),
            ("opening_clusters_json", oc_key),
            ("associations_json", assoc_key),
        )
        if val is None
    ]
    if missing_roles:
        raise DownstreamEvidenceReportError(
            f"Missing required bound baseline source role(s): {missing_roles}"
        )

    assert dxf_key and comp_key and oc_key and assoc_key
    dxf_sha = verified_bindings[dxf_key]
    comp_data = parsed_jsons[comp_key]
    oc_data = parsed_jsons[oc_key]
    assoc_data = parsed_jsons[assoc_key]

    for role_name, obj in (
        (comp_key, comp_data),
        (oc_key, oc_data),
        (assoc_key, assoc_data),
    ):
        src_sha = obj.get("source_sha256")
        if src_sha and _normalize_sha256(src_sha, f"{role_name}.source_sha256") != dxf_sha:
            raise DownstreamEvidenceReportError(
                f"Artifact '{role_name}' source_sha256 mismatch against bound DXF '{dxf_key}' ({dxf_sha})"
            )

    return {
        "dxf": {"key": dxf_key, "sha256": dxf_sha},
        "shadow_comparison": {"key": sc_key, "sha256": verified_bindings[sc_key], "data": sc_data},
        "completion": {"key": comp_key, "sha256": verified_bindings[comp_key], "data": comp_data},
        "openings": {"key": oc_key, "sha256": verified_bindings[oc_key], "data": oc_data},
        "associations": {"key": assoc_key, "sha256": verified_bindings[assoc_key], "data": assoc_data},
    }


def validate_authoritative_contract_and_bindings(
    contract_path: str | Path,
    expected_contract_sha256: str,
    base_dir: Optional[str | Path] = None,
) -> tuple[dict[str, Any], str, dict[str, str], list[Path], dict[str, Any]]:
    """Validate mandatory digest-pinned contract, parse exact hashed bytes, and verify bound baseline/shadow consistency."""
    expected_sha_norm = _normalize_sha256(expected_contract_sha256, "expected_contract_sha256")
    cpath = Path(contract_path).resolve()
    raw_contract, actual_contract_sha = _read_and_hash_verified_bytes(
        cpath, expected_sha_norm, "authoritative contract JSON"
    )
    data = _parse_json_bytes(raw_contract, f"authoritative contract '{cpath}'")

    meta = _require_dict(data.get("contract_metadata"), "contract_metadata")
    if meta.get("shadow_mode") is not True:
        raise DownstreamEvidenceReportError("Authoritative contract must declare shadow_mode=True")
    if meta.get("production_readiness_gate") != "REVIEW_REQUIRED":
        raise DownstreamEvidenceReportError(
            f"Unsupported production_readiness_gate '{meta.get('production_readiness_gate')}'; expected REVIEW_REQUIRED"
        )

    bindings_raw = _require_dict(data.get("input_and_frozen_integrity"), "input_and_frozen_integrity")
    if not bindings_raw:
        raise DownstreamEvidenceReportError("Missing declared source bindings in input_and_frozen_integrity")

    root = Path(base_dir).resolve() if base_dir is not None else Path.cwd().resolve()
    verified_bindings: dict[str, str] = {}
    binding_bytes_by_key: dict[str, bytes] = {}
    binding_paths_by_key: dict[str, Path] = {}
    resolved_binding_paths: list[Path] = []
    for rel_or_abs, expected_hash in bindings_raw.items():
        bpath = _resolve_repo_or_local(rel_or_abs, root)
        raw_b, actual_hash = _read_and_hash_verified_bytes(
            bpath, expected_hash, f"source binding '{rel_or_abs}'"
        )
        verified_bindings[rel_or_abs] = actual_hash
        binding_bytes_by_key[rel_or_abs] = raw_b
        binding_paths_by_key[rel_or_abs] = bpath
        resolved_binding_paths.append(bpath)

    bound_sources = _locate_bound_roles_and_verify(
        verified_bindings=verified_bindings,
        binding_bytes_by_key=binding_bytes_by_key,
        binding_paths_by_key=binding_paths_by_key,
    )
    sc_data = bound_sources["shadow_comparison"]["data"]
    comp_data = bound_sources["completion"]["data"]
    oc_data = bound_sources["openings"]["data"]
    assoc_data = bound_sources["associations"]["data"]

    # Validate invariance guarantees against actual bound baseline & completion JSON records
    inv_guar = _require_dict(data.get("invariance_guarantees"), "invariance_guarantees")
    if inv_guar.get("cutoff_600mm_widened") is not False:
        raise DownstreamEvidenceReportError("Contract invariance violation: cutoff_600mm_widened must be False")
    baseline_counts = _require_dict(inv_guar.get("immutable_28_baseline_preserved"), "immutable_28_baseline_preserved")
    if not baseline_counts:
        raise DownstreamEvidenceReportError("Missing immutable_28_baseline_preserved status counts")

    pre_assocs = _require_list(assoc_data.get("associations"), "bound associations.associations")
    pre_status_actual: dict[str, int] = {}
    pre_by_id: dict[str, dict[str, Any]] = {}
    for row in pre_assocs:
        rd = _require_dict(row, "pre-completion association record")
        oid = str(rd.get("opening_id", ""))
        st = str(rd.get("association_status", ""))
        if not oid or oid in pre_by_id or not st:
            raise DownstreamEvidenceReportError(f"Invalid/duplicate association record in bound associations: {oid}")
        pre_by_id[oid] = rd
        pre_status_actual[st] = pre_status_actual.get(st, 0) + 1
    if len(pre_assocs) != int(assoc_data.get("total_openings_evaluated", -1)):
        raise DownstreamEvidenceReportError("Bound associations total_openings_evaluated mismatch against array length")
    if pre_status_actual != assoc_data.get("status_counts") or pre_status_actual != baseline_counts:
        raise DownstreamEvidenceReportError(
            f"Original association status counts mismatch: disk={pre_status_actual} vs contract={baseline_counts}"
        )
    if sc_data.get("pre_completion_association_baseline", {}).get("status_counts") != pre_status_actual:
        raise DownstreamEvidenceReportError("Shadow comparison pre_completion_association_baseline mismatch against disk baseline")

    # Verify post-completion shadow status counts match total baseline count
    post_counts = _require_dict(inv_guar.get("post_completion_association_counts_unchanged"), "post_completion_association_counts_unchanged")
    if sum(int(v) for v in post_counts.values()) != len(pre_assocs):
        raise DownstreamEvidenceReportError("Post-completion association counts sum does not match original baseline total")
    if post_counts != sc_data.get("non_circular_opening_association_status_counts"):
        raise DownstreamEvidenceReportError("Post-completion association counts mismatch against bound shadow comparison")

    # Verify legacy preserved provisional gap IDs against disk completion preserved_opening_gaps
    declared_gap_ids = [
        str(x)
        for x in _require_list(inv_guar.get("preserved_provisional_gaps_unchanged"), "preserved_provisional_gaps_unchanged")
    ]
    sc_gap_ids = [str(x) for x in _require_list(sc_data.get("retained_provisional_gap_ids"), "sc.retained_provisional_gap_ids")]
    comp_gaps = _require_list(comp_data.get("preserved_opening_gaps"), "comp.preserved_opening_gaps")
    disk_prov_gap_ids: list[str] = []
    protected_opening_ids: set[str] = set()
    for g in comp_gaps:
        gd = _require_dict(g, "completion preserved_opening_gap")
        gid = gd.get("id") or gd.get("gap_id")
        gst = gd.get("gap_status")
        if gst == "PROVISIONAL_GAP" and gid:
            disk_prov_gap_ids.append(str(gid))
        if gst in ("CONFIRMED_GAP", "PROVISIONAL_GAP", "AMBIGUOUS_GAP") or gd.get("is_quarantined"):
            if gd.get("associated_opening_id"):
                protected_opening_ids.add(str(gd["associated_opening_id"]))
            for oid in gd.get("associated_opening_ids") or []:
                if oid:
                    protected_opening_ids.add(str(oid))
    if sorted(declared_gap_ids) != sorted(disk_prov_gap_ids) or sorted(declared_gap_ids) != sorted(sc_gap_ids):
        raise DownstreamEvidenceReportError(
            f"Preserved provisional gap IDs mismatch: disk={disk_prov_gap_ids}, shadow={sc_gap_ids}, contract={declared_gap_ids}"
        )

    # Index bound walls and openings for cross-checking admitted records and inventory
    base_walls = _require_list(comp_data.get("all_completed_walls"), "comp.all_completed_walls")
    r2_walls = _require_list(sc_data.get("accepted_host_walls_r2", []), "sc.accepted_host_walls_r2")
    r3_walls = _require_list(sc_data.get("accepted_interior_walls_r3", []), "sc.accepted_interior_walls_r3")
    all_shadow_walls = base_walls + r2_walls + r3_walls
    wall_by_id: dict[str, dict[str, Any]] = {}
    wall_handles_by_id: dict[str, set[str]] = {}
    for w in all_shadow_walls:
        wd = _require_dict(w, "shadow wall assembly")
        wid = str(wd.get("id", ""))
        if not wid or wid in wall_by_id:
            raise DownstreamEvidenceReportError(f"Duplicate or missing wall ID in bound walls: '{wid}'")
        wall_by_id[wid] = wd
        wall_handles_by_id[wid] = {
            str(p.get("handle") if isinstance(p, dict) else p)
            for p in wd.get("primitives", [])
        }

    openings_by_id: dict[str, dict[str, Any]] = {}
    for op in _require_list(oc_data.get("door_openings"), "oc.door_openings") + _require_list(oc_data.get("window_openings"), "oc.window_openings"):
        od = _require_dict(op, "opening cluster record")
        oid = str(od.get("id", ""))
        if oid:
            openings_by_id[oid] = od

    # Validate two-flank shadow evidence records against contract invariants AND bound walls/openings/gaps
    contract_sec = _require_dict(data.get("two_flank_shadow_contract"), "two_flank_shadow_contract")
    sweep = _require_dict(contract_sec.get("unscoped_full_drawing_sweep"), "unscoped_full_drawing_sweep")
    if sweep.get("creates_wall") is not False or sweep.get("creates_graph_edge") is not False:
        raise DownstreamEvidenceReportError("Contract violation: two-flank evidence must not create walls or graph edges")
    if sweep.get("implies_wall_continuity_through_aperture") is not False:
        raise DownstreamEvidenceReportError("Contract violation: two-flank evidence must not imply through-aperture continuity")
    if sweep.get("association_records_mutated") is not False:
        raise DownstreamEvidenceReportError("Contract violation: association records must remain unmutated")

    sweep_sum = _require_dict(sweep.get("summary"), "unscoped_full_drawing_sweep.summary")
    admitted = _require_list(sweep.get("admitted_records"), "unscoped_full_drawing_sweep.admitted_records")
    if len(admitted) != sweep_sum.get("admitted_count"):
        raise DownstreamEvidenceReportError(
            f"Admitted record count mismatch: list={len(admitted)} vs summary={sweep_sum.get('admitted_count')}"
        )

    seen_oids: set[str] = set()
    for rec in admitted:
        rec_d = _require_dict(rec, "admitted two-flank record")
        oid = str(rec_d.get("opening_id", ""))
        if not oid or oid in seen_oids:
            raise DownstreamEvidenceReportError(f"Invalid or duplicate opening_id in admitted records: '{oid}'")
        seen_oids.add(oid)
        if oid not in openings_by_id or oid not in pre_by_id:
            raise DownstreamEvidenceReportError(f"Admitted opening '{oid}' not found in bound openings/associations")
        if oid in protected_opening_ids:
            raise DownstreamEvidenceReportError(f"Admitted opening '{oid}' violates protected preserved gap exclusion")
        if rec_d.get("shadow_evidence_unique_host_wall_id") is not None:
            raise DownstreamEvidenceReportError(
                f"Evidence-level unique host must be null for '{oid}', got '{rec_d.get('shadow_evidence_unique_host_wall_id')}'"
            )
        if (
            rec_d.get("creates_wall") is not False
            or rec_d.get("creates_graph_edge") is not False
            or rec_d.get("implies_wall_continuity_through_aperture") is not False
            or rec_d.get("association_record_mutated") is not False
        ):
            raise DownstreamEvidenceReportError(f"Record '{oid}' violates no-edge / no-continuity / no-mutation invariants")

        sse = _require_dict(rec_d.get("side_specific_evidence"), f"side_specific_evidence for '{oid}'")
        if sse.get("disjoint_primitive_ownership") is not True:
            raise DownstreamEvidenceReportError(f"Record '{oid}' lacks disjoint_primitive_ownership=True")
        bf = _require_dict(sse.get("before_flank"), f"before_flank for '{oid}'")
        af = _require_dict(sse.get("after_flank"), f"after_flank for '{oid}'")
        bw, aw = str(bf.get("wall_id", "")), str(af.get("wall_id", ""))
        if not bw or not aw or bw == aw:
            raise DownstreamEvidenceReportError(f"Record '{oid}' lacks distinct flank wall IDs: {bw} vs {aw}")
        if bw not in wall_by_id or aw not in wall_by_id:
            raise DownstreamEvidenceReportError(f"Record '{oid}' references non-existent flank wall(s): {bw}, {aw}")
        bh = set(str(x) for x in _require_list(bf.get("primitive_handles"), f"{oid}.before.primitives"))
        ah = set(str(x) for x in _require_list(af.get("primitive_handles"), f"{oid}.after.primitives"))
        if not bh or not ah or not bh.issubset(wall_handles_by_id[bw]) or not ah.issubset(wall_handles_by_id[aw]):
            raise DownstreamEvidenceReportError(f"Record '{oid}' flank primitives mismatch bound wall ownership")
        if not _require_list(bf.get("jamb_end_caps"), f"{oid}.before.caps") or not _require_list(af.get("jamb_end_caps"), f"{oid}.after.caps"):
            raise DownstreamEvidenceReportError(f"Record '{oid}' lacks CAD jamb end-cap provenance")

    # Validate physical / virtual / unattached accounting & graph connectivity invariants
    inv = _require_dict(data.get("downstream_input_inventory"), "downstream_input_inventory")
    inv_meta = _require_dict(inv.get("inventory_metadata"), "inventory_metadata")
    if inv_meta.get("promoted_to_physical_attachment") is not False:
        raise DownstreamEvidenceReportError("Inventory violation: virtual junctions must not promote to physical attachment")
    if inv_meta.get("downstream_readiness_gate") != "REVIEW_REQUIRED":
        raise DownstreamEvidenceReportError("Inventory violation: downstream_readiness_gate must remain REVIEW_REQUIRED")
    if inv_meta.get("evidence_tier_separation_enforced") is not True:
        raise DownstreamEvidenceReportError("Inventory violation: evidence_tier_separation_enforced must be True")

    totals = _require_dict(inv.get("reconciliation_totals"), "reconciliation_totals")
    phys_sec = _require_dict(inv.get("physical_connections"), "physical_connections")
    phys_rows = _require_list(phys_sec.get("all_70_physical_endpoints"), "all_70_physical_endpoints")
    vj_sec = _require_dict(inv.get("virtual_junction_evidence"), "virtual_junction_evidence")
    vjs = _require_list(vj_sec.get("junctions"), "virtual_junction_evidence.junctions")
    comps = _require_list(vj_sec.get("components"), "virtual_junction_evidence.components")
    exp_sec = _require_dict(inv.get("expected_ends"), "expected_ends")
    exp_rows = _require_list(exp_sec.get("records"), "expected_ends.records")
    unc_sec = _require_dict(inv.get("unresolved_defects_and_uncertainties"), "unresolved_defects_and_uncertainties")
    unc_rows = _require_list(unc_sec.get("records"), "unresolved_defects_and_uncertainties.records")

    walls_count = int(totals.get("walls_count", -1))
    phys_total = int(totals.get("physical_total_endpoints", -1))
    phys_att = int(totals.get("physical_attached_count", -1))
    phys_unres = int(totals.get("physical_unresolved_count", -1))
    if walls_count != len(wall_by_id) or phys_total != 2 * walls_count or len(phys_rows) != phys_total:
        raise DownstreamEvidenceReportError(
            f"Physical wall/endpoint count mismatch: bound_walls={len(wall_by_id)}, declared_walls={walls_count}, total={phys_total}, rows={len(phys_rows)}"
        )
    if phys_att != 0 or phys_unres != phys_total or phys_sec.get("attached_count") != 0:
        raise DownstreamEvidenceReportError(
            f"Physical attachment contradiction: attached={phys_att}, unresolved={phys_unres}, total={phys_total}"
        )

    roles_by_wall: dict[str, set[str]] = defaultdict(set)
    phys_row_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    virt_attached_keys: set[tuple[str, str]] = set()
    unattached_keys: set[tuple[str, str]] = set()
    for row in phys_rows:
        rd = _require_dict(row, "physical endpoint row")
        if rd.get("physical_status") != "UNRESOLVED_ENDPOINT":
            raise DownstreamEvidenceReportError(
                f"Endpoint {rd.get('wall_id')} {rd.get('endpoint_role')} has contradictory physical_status '{rd.get('physical_status')}'"
            )
        wid = str(rd.get("wall_id", ""))
        erole = str(rd.get("endpoint_role", ""))
        if wid not in wall_by_id:
            raise DownstreamEvidenceReportError(f"Physical endpoint references unknown wall_id '{wid}'")
        if erole not in ("START", "END") or erole in roles_by_wall[wid]:
            raise DownstreamEvidenceReportError(f"Invalid/duplicate endpoint_role '{erole}' for wall '{wid}'")
        roles_by_wall[wid].add(erole)
        key = (wid, erole)
        phys_row_by_key[key] = rd
        if rd.get("virtual_attached") is True:
            virt_attached_keys.add(key)
        else:
            unattached_keys.add(key)

    if set(roles_by_wall.keys()) != set(wall_by_id.keys()) or any(roles != {"START", "END"} for roles in roles_by_wall.values()):
        raise DownstreamEvidenceReportError("Every bound wall must have exact START and END physical endpoint entries")

    if len(virt_attached_keys) != int(totals.get("virtual_attached_endpoints_count", -1)):
        raise DownstreamEvidenceReportError("Virtual attached endpoint count contradicts physical endpoint table")
    if len(unattached_keys) != int(totals.get("unattached_endpoints_count", -1)):
        raise DownstreamEvidenceReportError("Unattached endpoint count contradicts physical endpoint table")

    # Cross-check unattached keys against shadow_comparison.remaining_unresolved_virtual_endpoints
    sc_unres_keys = {
        (str(r.get("wall_id", "")), str(r.get("endpoint_role", "")))
        for r in _require_list(sc_data.get("remaining_unresolved_virtual_endpoints"), "sc.remaining_unresolved_virtual_endpoints")
    }
    if sc_unres_keys != unattached_keys:
        raise DownstreamEvidenceReportError("Contract unattached endpoints differ from bound shadow_comparison unresolved endpoints")

    # Cross-check unique VJ node IDs, participating walls, attachment records, and connected components
    sc_vjs = _require_list(sc_data.get("post_repair_virtual_junctions"), "sc.post_repair_virtual_junctions")
    if len(vjs) != int(totals.get("virtual_junctions_count", -1)) or len(vjs) != len(sc_vjs):
        raise DownstreamEvidenceReportError("Virtual junctions count mismatch against bound shadow_comparison")

    sc_vj_by_id: dict[str, dict[str, Any]] = {}
    for svj in sc_vjs:
        svd = _require_dict(svj, "shadow_comparison virtual junction")
        nid = str(svd.get("node_id", ""))
        if not nid or nid in sc_vj_by_id:
            raise DownstreamEvidenceReportError(f"Invalid or duplicate node_id in shadow_comparison VJs: '{nid}'")
        sc_vj_by_id[nid] = svd

    seen_vj_ids: set[str] = set()
    adj: dict[str, set[str]] = {wid: set() for wid in wall_by_id}
    att_endpoints_from_vjs: dict[tuple[str, str], tuple[str, str]] = {}
    vjs_touching_wall: dict[str, set[str]] = defaultdict(set)

    for vj in vjs:
        vjd = _require_dict(vj, "virtual junction record")
        nid = str(vjd.get("node_id", ""))
        if not nid or nid in seen_vj_ids:
            raise DownstreamEvidenceReportError(f"Invalid or duplicate virtual junction node_id: '{nid}'")
        seen_vj_ids.add(nid)
        if nid not in sc_vj_by_id:
            raise DownstreamEvidenceReportError(f"Virtual junction '{nid}' missing from bound shadow_comparison")
        if vjd.get("evidence_tier") != "LABELED_SHADOW_VIRTUAL_ONLY":
            raise DownstreamEvidenceReportError(f"Virtual junction '{nid}' lacks LABELED_SHADOW_VIRTUAL_ONLY tag")
        if vjd.get("promoted_to_physical_attachment") is not False:
            raise DownstreamEvidenceReportError(f"Virtual junction '{nid}' improperly promoted to physical attachment")

        p_walls = [str(w) for w in _require_list(vjd.get("participating_wall_ids"), f"vj[{nid}].participating_wall_ids")]
        if len(p_walls) < 2 or any(w not in wall_by_id for w in p_walls):
            raise DownstreamEvidenceReportError(f"Virtual junction '{nid}' has invalid participating_wall_ids: {p_walls}")
        svj = sc_vj_by_id[nid]
        if set(p_walls) != {str(w) for w in svj.get("participating_wall_ids", [])} or vjd.get("junction_type") != svj.get("junction_type"):
            raise DownstreamEvidenceReportError(f"Virtual junction '{nid}' disagrees with bound shadow_comparison")

        for i in range(len(p_walls)):
            vjs_touching_wall[p_walls[i]].add(nid)
            for k in range(i + 1, len(p_walls)):
                adj[p_walls[i]].add(p_walls[k])
                adj[p_walls[k]].add(p_walls[i])

        atts = _require_list(svj.get("attachment_records"), f"sc_vj[{nid}].attachment_records")
        for att in atts:
            ad = _require_dict(att, f"attachment_record in {nid}")
            awid = str(ad.get("wall_id", ""))
            arole = str(ad.get("attachment_role", ""))
            if awid not in p_walls:
                raise DownstreamEvidenceReportError(f"Attachment wall '{awid}' missing from '{nid}' participating walls")
            if arole in ("START_ENDPOINT", "END_ENDPOINT"):
                erole = "START" if arole == "START_ENDPOINT" else "END"
                akey = (awid, erole)
                if akey in att_endpoints_from_vjs:
                    raise DownstreamEvidenceReportError(f"Physical endpoint {akey} attached in multiple VJs")
                att_endpoints_from_vjs[akey] = (nid, str(vjd.get("junction_type")))

    # Exact reconciliation between VJ attachment_records and physical_rows virtual_attached/node_id
    if set(att_endpoints_from_vjs.keys()) != virt_attached_keys:
        raise DownstreamEvidenceReportError(
            "Virtual junction endpoint attachment identities do not match physical endpoint table virtual_attached rows"
        )
    for key, (nid, jtype) in att_endpoints_from_vjs.items():
        pr = phys_row_by_key[key]
        if pr.get("virtual_node_id") != nid or pr.get("virtual_junction_type") != jtype:
            raise DownstreamEvidenceReportError(
                f"Endpoint {key} metadata ({pr.get('virtual_node_id')}, {pr.get('virtual_junction_type')}) contradicts VJ attachment ({nid}, {jtype})"
            )

    # Compute actual graph connected components and verify declared components match identically
    visited: set[str] = set()
    actual_components: list[frozenset[str]] = []
    for wid in sorted(wall_by_id):
        if wid in visited:
            continue
        q = deque([wid])
        visited.add(wid)
        comp_set: set[str] = set()
        while q:
            cur = q.popleft()
            comp_set.add(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    visited.add(nb)
                    q.append(nb)
        actual_components.append(frozenset(comp_set))

    if len(comps) != int(totals.get("virtual_connected_components_count", -1)) or len(comps) != len(actual_components):
        raise DownstreamEvidenceReportError(
            f"Virtual connected components count mismatch: declared={len(comps)}, graph={len(actual_components)}"
        )

    declared_comp_sets: list[frozenset[str]] = []
    for c in comps:
        cd = _require_dict(c, "virtual component")
        cw = [str(w) for w in _require_list(cd.get("wall_ids"), "component.wall_ids")]
        if any(w not in wall_by_id for w in cw) or len(cw) != len(set(cw)) or int(cd.get("wall_count", -1)) != len(cw):
            raise DownstreamEvidenceReportError(f"Invalid wall membership in component: {cw}")
        if bool(cd.get("is_isolated_wall")) != (len(cw) == 1):
            raise DownstreamEvidenceReportError(f"Invalid is_isolated_wall flag on component {cw}")
        cset = frozenset(cw)
        if cset in declared_comp_sets:
            raise DownstreamEvidenceReportError(f"Duplicate component entry for walls: {sorted(cset)}")
        if "virtual_junction_ids" in cd:
            exp_vjs = set().union(*(vjs_touching_wall[w] for w in cset))
            if set(str(x) for x in _require_list(cd["virtual_junction_ids"], "component.virtual_junction_ids")) != exp_vjs:
                raise DownstreamEvidenceReportError(f"Component {sorted(cset)} virtual_junction_ids mismatch graph")
        declared_comp_sets.append(cset)

    if set(declared_comp_sets) != set(actual_components):
        raise DownstreamEvidenceReportError("Declared component membership does not match virtual junction graph connectivity")

    exp_keys = {(str(r.get("wall_id", "")), str(r.get("endpoint_role", ""))) for r in exp_rows}
    unc_keys = {(str(r.get("wall_id", "")), str(r.get("endpoint_role", ""))) for r in unc_rows}
    if len(exp_rows) != int(totals.get("expected_unattached_count", -1)) or len(unc_rows) != int(totals.get("residual_uncertainties_count", -1)):
        raise DownstreamEvidenceReportError("Expected/uncertain unattached record counts do not match reconciliation_totals")
    if not exp_keys.isdisjoint(unc_keys) or (exp_keys | unc_keys) != unattached_keys:
        raise DownstreamEvidenceReportError(
            "Expected + uncertain endpoint keys do not form an exact disjoint partition of unattached endpoints"
        )

    bound_sources["pre_associations_list"] = [
        {
            "opening_id": a["opening_id"],
            "opening_type": a.get("opening_type"),
            "association_status": a["association_status"],
            "host_wall_id": a.get("host_wall_id"),
        }
        for a in pre_assocs
    ]
    bound_sources["preserved_provisional_gap_records"] = [
        {
            "gap_id": g.get("id") or g.get("gap_id"),
            "associated_opening_id": g.get("associated_opening_id"),
            "gap_status": g.get("gap_status"),
            "gap_width_mm": g.get("gap_width_mm"),
            "host_wall_assembly_id": g.get("host_wall_assembly_id"),
            "verified_flank_wall_ids": g.get("verified_flank_wall_ids"),
        }
        for g in comp_gaps
        if g.get("gap_status") == "PROVISIONAL_GAP"
    ]
    return data, actual_contract_sha, verified_bindings, resolved_binding_paths, bound_sources


def export_downstream_evidence_package(
    contract_json_path: str | Path,
    output_dir: str | Path,
    expected_contract_sha256: str,
    base_dir: Optional[str | Path] = None,
    invocation_command: Optional[str] = None,
) -> dict[str, Any]:
    """Validate digest-pinned contract + bound sources and atomically export downstream reporting package."""
    root = Path(base_dir).resolve() if base_dir is not None else Path.cwd().resolve()
    data, contract_sha, verified_bindings, resolved_binding_paths, bound_sources = validate_authoritative_contract_and_bindings(
        contract_path=contract_json_path,
        expected_contract_sha256=expected_contract_sha256,
        base_dir=root,
    )

    out_dir = _validate_and_reserve_output_dir(
        out_dir=Path(output_dir),
        contract_path=Path(contract_json_path),
        binding_paths=resolved_binding_paths,
        base_dir=root,
    )

    sweep = data["two_flank_shadow_contract"]["unscoped_full_drawing_sweep"]
    inv_guar = data["invariance_guarantees"]
    inv = data["downstream_input_inventory"]
    totals = inv["reconciliation_totals"]
    policy = data.get("policy_and_readiness_assessment", {})
    admitted_records = sweep["admitted_records"]

    exported_two_flank: list[dict[str, Any]] = []
    for rec in admitted_records:
        sse = rec["side_specific_evidence"]
        exported_two_flank.append({
            "opening_id": rec["opening_id"],
            "opening_type": rec["opening_type"],
            "opening_primitive_handles": list(rec.get("opening_primitive_handles", [])),
            "aperture_width_mm": rec["aperture_width_mm"],
            "aperture_endpoints": sse["aperture_endpoints"],
            "evidence_unique_host_wall_id": None,
            "evidence_status": rec["shadow_evidence_status"],
            "adds_graph_edge": False,
            "implies_wall_continuity_through_aperture": False,
            "read_only_original_association": {
                "association_status": rec["existing_post_completion_association_status"],
                "host_wall_id": rec["existing_post_completion_host_wall_id"],
                "record_mutated": False,
            },
            "uncertainty_and_scoring": rec.get("association_score_context", {}),
            "calibrated_bracketing": {
                "max_interior_overlap_mm": sse["max_interior_overlap_mm"],
                "reversal_direction_invariant": sse["reversal_direction_invariant"],
                "disjoint_primitive_ownership": sse["disjoint_primitive_ownership"],
                "before_flank": sse["before_flank"],
                "after_flank": sse["after_flank"],
            },
        })

    vj_raw = inv["virtual_junction_evidence"]
    vj_export = {
        "evidence_tier": "LABELED_SHADOW_VIRTUAL_ONLY",
        "promoted_to_physical_attachment": False,
        "allowable_shadow_use": vj_raw.get("allowable_shadow_use"),
        "preserved_e34_wall": vj_raw.get("preserved_e34_wall"),
        "preserved_e16_e22_no_span": vj_raw.get("preserved_e16_e22_no_span"),
        "preserved_e20_no_promotion": vj_raw.get("preserved_e20_no_promotion"),
        "preserved_e21_e35_unresolved": vj_raw.get("preserved_e21_e35_unresolved"),
        "junctions_count": totals["virtual_junctions_count"],
        "corners_count": totals["virtual_corners_count"],
        "t_junctions_count": totals["virtual_t_junctions_count"],
        "components_count": totals["virtual_connected_components_count"],
        "isolated_components_count": totals["virtual_isolated_components_count"],
        "endpoint_attachments_count": totals["virtual_attached_endpoints_count"],
        "segment_interior_contacts_count": totals["virtual_segment_interior_contacts_count"],
        "junctions": vj_raw["junctions"],
        "components": vj_raw["components"],
    }

    pkg_path = out_dir / "downstream_evidence_package.json"
    sum_path = out_dir / "summary.md"
    man_path = out_dir / "verification_manifest.json"

    package = {
        "package_metadata": {
            "report_type": "OPT_IN_DOWNSTREAM_EVIDENCE_REPORT",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "shadow_reporting_only": True,
            "production_readiness_gate": "REVIEW_REQUIRED",
            "default_cad_outputs_changed": False,
            "semantic_synthesis_or_auto_correction_enabled": False,
            "authoritative_contract_path": str(contract_json_path),
            "authoritative_contract_sha256": contract_sha,
        },
        "source_integrity_and_bindings": {
            "authoritative_contract_sha256": contract_sha,
            "verified_bindings_sha256": verified_bindings,
            "resolved_primary_roles": {
                "dxf": {"path": bound_sources["dxf"]["key"], "sha256": bound_sources["dxf"]["sha256"]},
                "shadow_comparison": {"path": bound_sources["shadow_comparison"]["key"], "sha256": bound_sources["shadow_comparison"]["sha256"]},
                "completion": {"path": bound_sources["completion"]["key"], "sha256": bound_sources["completion"]["sha256"]},
                "openings": {"path": bound_sources["openings"]["key"], "sha256": bound_sources["openings"]["sha256"]},
                "associations": {"path": bound_sources["associations"]["key"], "sha256": bound_sources["associations"]["sha256"]},
            },
        },
        "verified_two_flank_opening_evidence": {
            "admitted_count": len(exported_two_flank),
            "admitted_ids": [r["opening_id"] for r in exported_two_flank],
            "evidence_unique_host_wall_id_always_null": True,
            "adds_graph_edge": False,
            "implies_wall_continuity_through_aperture": False,
            "tolerances": sweep.get("tolerances", {}),
            "records": exported_two_flank,
        },
        "opening_baseline_and_legacy_gaps_preserved": {
            "immutable_opening_baseline_count": len(bound_sources["pre_associations_list"]),
            "immutable_opening_baseline_status_counts": inv_guar["immutable_28_baseline_preserved"],
            "immutable_opening_baseline_records": bound_sources["pre_associations_list"],
            "post_completion_association_counts": inv_guar.get("post_completion_association_counts_unchanged"),
            "preserved_provisional_gap_ids": inv_guar["preserved_provisional_gaps_unchanged"],
            "preserved_provisional_gap_records": bound_sources["preserved_provisional_gap_records"],
            "cutoff_600mm_widened": False,
        },
        "virtual_junction_evidence": vj_export,
        "physical_endpoint_accounting": {
            "walls_count": totals["walls_count"],
            "total_physical_endpoints": totals["physical_total_endpoints"],
            "physically_attached_endpoints": totals["physical_attached_count"],
            "physically_unresolved_endpoints": totals["physical_unresolved_count"],
            "kept_strictly_separate_from_virtual": True,
            "all_physical_endpoints": inv["physical_connections"]["all_70_physical_endpoints"],
        },
        "unattached_endpoint_inventory": {
            "total_unattached": totals["unattached_endpoints_count"],
            "expected_unattached_count": totals["expected_unattached_count"],
            "protected_opening_boundaries_count": totals["expected_protected_opening_boundaries_count"],
            "source_backed_intentional_ends_count": totals["expected_intentional_ends_count"],
            "uncertain_endpoints_count": totals["residual_uncertainties_count"],
            "expected_unattached_records": inv["expected_ends"]["records"],
            "uncertain_endpoint_records": inv["unresolved_defects_and_uncertainties"]["records"],
        },
        "remaining_blockers": {
            "remains_review_required": policy.get("remains_review_required", []),
            "authority_needed_to_advance": policy.get("authority_needed_to_advance"),
        },
    }
    pkg_bytes = (json.dumps(package, indent=2) + "\n").encode("utf-8")
    _write_bytes_exclusive(pkg_path, pkg_bytes)

    md_lines = [
        "# Downstream Evidence Reporting Package",
        "",
        "> **Scope & Gate:** Opt-in read-only downstream reporting only. Production readiness gate remains `REVIEW_REQUIRED`; default CLI outputs, ordinary validation, semantic synthesis, inference, DXFs, and frozen baselines are untouched.",
        "",
        "## 1. Accounting Summary (Physical vs. Virtual Kept Strictly Separate)",
        "",
        "| Category | Verified Value | Status / Constraint |",
        "|---|---:|---|",
        f"| Walls / Physical Endpoints | {totals['walls_count']} / {totals['physical_total_endpoints']} | Complete disjoint partition |",
        f"| Physically Attached Endpoints | **{totals['physical_attached_count']}/{totals['physical_total_endpoints']}** | Unpromoted (`PHYSICAL` kept separate) |",
        f"| Virtually Attached Endpoints | **{totals['virtual_attached_endpoints_count']}/{totals['physical_total_endpoints']}** | Tagged `VIRTUAL_ONLY` |",
        f"| Virtual Junctions / Components | **{totals['virtual_junctions_count']}** (`{totals['virtual_corners_count']}` L, `{totals['virtual_t_junctions_count']}` T) / **{totals['virtual_connected_components_count']}** | `promoted_to_physical_attachment=False` |",
        f"| Unattached Expected Ends | **{totals['expected_unattached_count']}** (`{totals['expected_protected_opening_boundaries_count']}` opening bounds + `{totals['expected_intentional_ends_count']}` intentional) | Expected terminations |",
        f"| Unattached Uncertain Ends | **{totals['residual_uncertainties_count']}** | Residual uncertainties (`REVIEW_REQUIRED`) |",
        f"| Verified Two-Flank Openings | **{len(exported_two_flank)}** | `unique_host=null`, `adds_edge=False`, `continuity=False` |",
        f"| Preserved Legacy Gaps / Baseline | `{inv_guar['preserved_provisional_gaps_unchanged']}` / `{len(bound_sources['pre_associations_list'])}` | Read-only unchanged |",
        "",
        "## 2. Verified Two-Flank Opening Evidence (`evidence_unique_host_wall_id = null`)",
        "",
        "| Opening ID | Width (mm) | Read-Only Original Assoc / Host | Before Flank (Handles / Caps) | After Flank (Handles / Caps) | Overlap (mm) | Margin |",
        "|---|---:|---|---|---|---|---:|",
    ]
    for r in exported_two_flank:
        ro = r["read_only_original_association"]
        bf = r["calibrated_bracketing"]["before_flank"]
        af = r["calibrated_bracketing"]["after_flank"]
        unc = r["uncertainty_and_scoring"]
        md_lines.append(
            f"| `{r['opening_id']}` | {r['aperture_width_mm']} | `{ro['association_status']}` (`{ro['host_wall_id']}`) | "
            f"`{bf['wall_id']}` ({bf['primitive_handles']} / {[c['handle'] for c in bf['jamb_end_caps']]}) | "
            f"`{af['wall_id']}` ({af['primitive_handles']} / {[c['handle'] for c in af['jamb_end_caps']]}) | "
            f"{r['calibrated_bracketing']['max_interior_overlap_mm']} | {unc.get('score_margin')} |"
        )

    md_lines.extend([
        "",
        "## 3. Verified Source & Binding SHA-256 References",
        "",
        f"- **Authoritative Contract (`{contract_json_path}`):** `{contract_sha}`",
    ])
    for b_name, b_sha in verified_bindings.items():
        md_lines.append(f"- `{b_name}`: `{b_sha}`")

    md_lines.extend(["", "## 4. Remaining Blockers (`REVIEW_REQUIRED` Unchanged)", ""])
    for blk in policy.get("remains_review_required", []):
        md_lines.append(f"- {blk}")
    if invocation_command:
        md_lines.extend(["", "## 5. Repeatable Invocation", "", f"```text\n{invocation_command}\n```"])

    sum_bytes = ("\n".join(md_lines) + "\n").encode("utf-8")
    _write_bytes_exclusive(sum_path, sum_bytes)

    # Re-verify authoritative contract and every binding remained unmodified before finalizing manifest
    _read_and_hash_verified_bytes(Path(contract_json_path), contract_sha, "authoritative contract JSON (post-write)")
    for rel_or_abs, expected_hash in verified_bindings.items():
        _read_and_hash_verified_bytes(
            _resolve_repo_or_local(rel_or_abs, root),
            expected_hash,
            f"source binding '{rel_or_abs}' (post-write)",
        )

    pkg_sha = compute_bytes_sha256_upper(pkg_path.read_bytes())
    sum_sha = compute_bytes_sha256_upper(sum_path.read_bytes())
    manifest = {
        "manifest_type": "DOWNSTREAM_EVIDENCE_REPORT_VERIFICATION_MANIFEST",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "production_readiness_gate": "REVIEW_REQUIRED",
        "authoritative_contract": {
            "path": str(contract_json_path),
            "sha256": contract_sha,
        },
        "verified_source_bindings_sha256": verified_bindings,
        "fail_closed_checks_passed": {
            "mandatory_contract_digest_pinned": True,
            "same_bytes_hashed_and_parsed": True,
            "bound_baseline_and_shadow_sources_cross_checked": True,
            "wall_start_end_and_graph_components_verified": True,
            "vj_node_ids_unique_and_attachments_reconciled": True,
            "non_null_evidence_host_absent": True,
            "no_added_edges_or_through_continuity": True,
            "no_promoted_virtual_attachments": True,
            "exclusive_destination_and_file_creation_verified": True,
            "post_write_source_invariance_verified": True,
        },
        "verified_totals": {
            "two_flank_opening_records": len(exported_two_flank),
            "physical_endpoints": totals["physical_total_endpoints"],
            "physical_attached": totals["physical_attached_count"],
            "virtual_attached": totals["virtual_attached_endpoints_count"],
            "virtual_junctions": totals["virtual_junctions_count"],
            "virtual_components": totals["virtual_connected_components_count"],
            "expected_unattached": totals["expected_unattached_count"],
            "uncertain_endpoints": totals["residual_uncertainties_count"],
        },
        "repeatable_invocation": invocation_command,
        "outputs": {
            pkg_path.name: {"path": str(pkg_path), "sha256": pkg_sha},
            sum_path.name: {"path": str(sum_path), "sha256": sum_sha},
        },
    }
    man_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    _write_bytes_exclusive(man_path, man_bytes)

    return {
        "output_dir": str(out_dir),
        "downstream_evidence_package": str(pkg_path),
        "summary_md": str(sum_path),
        "verification_manifest": str(man_path),
        "sha256": {
            "contract": contract_sha,
            pkg_path.name: pkg_sha,
            sum_path.name: sum_sha,
            man_path.name: compute_bytes_sha256_upper(man_bytes),
        },
        "totals": manifest["verified_totals"],
    }
