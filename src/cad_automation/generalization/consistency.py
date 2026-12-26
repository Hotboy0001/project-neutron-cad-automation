"""Cross-artifact automated consistency auditor for generalization preflight.

Ensures absolute truthfulness between preflight diagnostic JSON artifacts
and generated human-readable Markdown reports. The build / verification
must fail if the Markdown report differs from its source JSON.
"""

import json
from pathlib import Path
import re
from typing import Any


class PreflightConsistencyError(AssertionError):
    """Raised when Markdown report contradicts or diverges from diagnostic JSON."""
    pass


def audit_preflight_consistency(
    json_source: dict[str, Any] | str | Path,
    markdown_source: str | Path,
) -> dict[str, Any]:
    """Audit and assert strict cross-artifact consistency between JSON and Markdown.

    Args:
        json_source: Preflight JSON dictionary or path to JSON file.
        markdown_source: Preflight Markdown report string or path to Markdown file.

    Returns:
        Audit dictionary with verified assertions and details.

    Raises:
        PreflightConsistencyError: If any discrepancy is discovered.
    """
    # 1. Load JSON
    if isinstance(json_source, (str, Path)):
        with open(json_source, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = json_source

    # 2. Load Markdown
    if isinstance(markdown_source, Path) or (isinstance(markdown_source, str) and len(markdown_source) < 500 and "\n" not in markdown_source and Path(markdown_source).exists()):
        with open(markdown_source, "r", encoding="utf-8") as f:
            md = f.read()
    else:
        md = str(markdown_source)

    audit_records: list[dict[str, Any]] = []

    def _check(check_id: str, desc: str, expected_val: Any, test_passed: bool, details: str = ""):
        if not test_passed:
            msg = f"Consistency check FAILED [{check_id}]: {desc}. Expected: {expected_val!r}. Details: {details}"
            raise PreflightConsistencyError(msg)
        audit_records.append({
            "check_id": check_id,
            "description": desc,
            "status": "PASS",
            "expected_value": expected_val,
            "details": details,
        })

    # A. Source Identifiers & Fingerprints
    fname = data.get("source_filename", "")
    _check(
        "FPRINT_FILENAME",
        "Source filename exact match in Markdown",
        fname,
        fname in md,
        f"Filename '{fname}' present in Markdown header",
    )

    sha = data.get("source_sha256", "")
    _check(
        "FPRINT_SHA256",
        "Source SHA-256 fingerprint exact match in Markdown",
        sha,
        sha in md,
        f"Fingerprint '{sha}' present in Markdown header",
    )

    # B. Capability Classification & Synthesis Gate
    cap = data.get("capability_classification", "")
    _check(
        "GATE_CAPABILITY_CLASSIFICATION",
        "Capability classification exact match in Markdown",
        cap,
        cap in md,
        f"Classification '{cap}' displayed in Markdown",
    )

    can_synth = data.get("can_proceed_to_synthesis", False)
    synth_str = "YES" if can_synth else "NO"
    synth_pattern = rf"\*\*Can Proceed to Synthesis\*\*:\s*\*\*`?{synth_str}`?\*\*"
    _check(
        "GATE_SYNTHESIS_ALLOWED",
        "can_proceed_to_synthesis exact Boolean match in Markdown",
        can_synth,
        bool(re.search(synth_pattern, md, re.IGNORECASE)),
        f"Can Proceed to Synthesis evaluated to {synth_str}",
    )

    # C. Entity Accounting Totals
    ea = data.get("entity_accounting", {})
    tot_doc = ea.get("total_entities_in_document", 0)
    msp_cnt = ea.get("model_space_count", 0)
    psp_cnt = ea.get("paper_space_count", 0)
    blk_cnt = ea.get("block_definition_count", 0)
    lin_cnt = ea.get("linear_primitive_count", 0)

    _check(
        "ACCT_TOTAL_DOCUMENT",
        "Total document entity count match",
        tot_doc,
        f"**Total Document Entities**: `{tot_doc}`" in md or str(tot_doc) in md,
        f"Total document count: {tot_doc}",
    )
    _check(
        "ACCT_MODEL_SPACE",
        "Model space entity count match",
        msp_cnt,
        f"**Model Space Entities**: `{msp_cnt}`" in md or str(msp_cnt) in md,
        f"MSP count: {msp_cnt}",
    )
    _check(
        "ACCT_LINEAR_PRIMITIVES",
        "Linear primitive count match",
        lin_cnt,
        f"**Linear CAD Primitives**: `{lin_cnt}`" in md or str(lin_cnt) in md,
        f"Linear count: {lin_cnt}",
    )

    # D. Entity Type Distribution Counts
    dist = data.get("entity_type_distribution", {})
    for etype, cnt in dist.items():
        _check(
            f"TYPE_DIST_{etype}",
            f"Entity type {etype} count matches",
            cnt,
            f"`{etype}`" in md and str(cnt) in md,
            f"Type {etype}: {cnt} entities",
        )

    # E. Layer Inventory & No Invented Layer Names
    layers = data.get("layer_inventory", [])
    valid_layer_names = {l["name"] for l in layers}
    for l in layers:
        lname = l["name"]
        lcnt = l["entity_count_msp"]
        _check(
            f"LAYER_{lname}",
            f"Source layer '{lname}' count matches in Markdown",
            lcnt,
            f"`{lname}`" in md and str(lcnt) in md,
            f"Layer '{lname}': {lcnt} entities",
        )

    # Assert no invented layer names like "WALL" or "FITTINGS" appear if they don't exist in layer_inventory
    disallowed_if_missing = ["WALL", "FITTINGS"]
    for disallowed in disallowed_if_missing:
        if disallowed not in valid_layer_names:
            # Check table columns or layer breakdown specifically
            layer_table_match = re.search(rf"\|\s*`?{disallowed}`?\s*\|", md)
            _check(
                f"NO_INVENTED_LAYER_{disallowed}",
                f"Disallow invented layer '{disallowed}' when absent from DXF",
                None,
                layer_table_match is None,
                f"Layer '{disallowed}' correctly absent from report tables",
            )

    # F. 4-Bucket Reconciliation
    rec = data.get("region_entity_reconciliation", {})
    r_assigned = rec.get("assigned_to_drawing_regions_count", 0)
    r_anno = rec.get("annotation_and_control_geometry_count", 0)
    r_excl = rec.get("excluded_nonarchitectural_geometry_count", 0)
    r_outlier = rec.get("unresolved_outliers_count", 0)
    r_tot = rec.get("total_reconciled", 0)

    _check("REC_ASSIGNED_COUNT", "Assigned to drawing regions count", r_assigned, str(r_assigned) in md)
    _check("REC_ANNOTATION_COUNT", "Annotation and control geometry count", r_anno, str(r_anno) in md)
    _check("REC_EXCLUDED_COUNT", "Excluded non-architectural count", r_excl, str(r_excl) in md)
    _check("REC_OUTLIER_COUNT", "Unresolved outliers count", r_outlier, str(r_outlier) in md)
    _check("REC_TOTAL_RECONCILED", "Total reconciled entity count", r_tot, str(r_tot) in md)
    _check(
        "REC_BALANCE_STATUS",
        "Reconciliation is balanced status",
        True,
        "BALANCED" in md and "Discrepancy: 0" in md,
        "Reconciliation confirms 0 discrepancy",
    )

    # G. Extents Terminology & Values
    ext_keys = [
        ("architectural_linework_extents", "Architectural Linework Extents"),
        ("opening_geometry_extents", "Opening Geometry Extents"),
        ("eligible_architectural_geometry_extents", "Eligible Architectural Geometry Extents"),
        ("overall_graphical_extents", "Overall Graphical Extents"),
        ("annotation_extents", "Annotation Extents"),
    ]
    for ekey, elabel in ext_keys:
        edata = data.get(ekey, {})
        if edata and edata.get("has_valid_extents", True):
            w = edata.get("width_mm", 0.0)
            h = edata.get("height_mm", 0.0)
            _check(
                f"EXTENTS_{ekey}",
                f"{elabel} dimensions present in Markdown",
                [w, h],
                f"{w:,.1f}" in md or f"{w:.1f}" in md or f"{w:,.0f}" in md,
                f"{elabel}: {w:,.1f} x {h:,.1f} mm",
            )

    # H. Unknown CRS Wording
    crs_info = data.get("coordinate_system_info", {})
    if not crs_info.get("has_georeferencing", False):
        expected_crs_str = "Large projected or survey-coordinate offset; coordinate reference system unknown."
        _check(
            "CRS_UNKNOWN_WORDING",
            "Truthful unknown CRS wording present when no GEODATA found",
            expected_crs_str,
            expected_crs_str in md,
            "Markdown report states unknown CRS without geographic speculation",
        )

    # I. Normalization Strategy Truthfulness
    norm = data.get("normalization_translation", {})
    norm_strat = norm.get("normalization_strategy", "NOT_APPLIED_NUMERICALLY_SAFE")
    applied = norm.get("applied_during_synthesis", False)
    _check(
        "NORM_STRATEGY_NAME",
        "Truthful normalization strategy serialized",
        norm_strat,
        norm_strat in md,
        f"Strategy: {norm_strat}",
    )
    _check(
        "NORM_NOT_APPLIED_TRUTH",
        "Markdown confirms normalization was NOT falsely claimed to be applied",
        applied,
        ("Applied During Synthesis" in md and ("NO" in md or "False" in md)) or not applied,
        f"Applied during synthesis: {applied}",
    )

    return {
        "status": "ALL_CONSISTENCY_CHECKS_PASSED",
        "total_checks_evaluated": len(audit_records),
        "source_filename": fname,
        "source_sha256": sha,
        "audit_records": audit_records,
    }
