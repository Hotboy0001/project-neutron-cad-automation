"""Static production-code audit test for decoupled assumptions (Phase 1.5E1R).

Ensures that regression-specific constants and assumptions:
- 458, 237, 221 (regression drawing opening counts)
- 225.0 (universal wall thickness fallback)
- 213.5, 112.5, 127.0 (hardcoded thickness bands)
- favour_ground_floor (regression drawing filename)
- 3280, 1676 (regression drawing entity/findings counts)
do not appear in active production inference logic in src/cad_automation.
"""

import ast
import os
from pathlib import Path
import pytest


FORBIDDEN_NUMERIC_CONSTANTS = {
    458: "Regression total opening primitives",
    237: "Regression door candidate primitives",
    221: "Regression window candidate primitives",
    225.0: "Universal 225mm wall thickness fallback",
    213.5: "Hardcoded 225mm primary band lower bound",
    112.5: "Hardcoded 120mm partition band lower bound",
    127.0: "Hardcoded 120mm partition band upper bound",
    3280: "Regression drawing entity count",
    1676: "Regression drawing baseline findings count",
    5.39: "Regression geometric span coverage percentage",
    6.11: "Regression primitive participation percentage",
}

FORBIDDEN_STRING_LITERALS = [
    "favour_ground_floor",
    "65C8CDC3",
    "AC1378A2",
    "4544BF9D",
    "43170B3E",
    "60EABEDC",
    "GAP-EXP-QUARANTINE",
    "GAP-EXP-007",
    "GAP-EXP-024",
    "GAP-EXP-037",
    "bottom entrance",
    "bottom-area",
    "bottom door",
    "quarantined: 1",
    "44 Individual",
    "45 Records",
    "plan_03_embargo_intact",
    "VERIFIED_ZERO_ACCEPTED_GAPS",
]

# Explicit allowlist of permissible occurrences with justification
ALLOWLIST = [
    # Backward-compatible band tag strings
    ("wall_network_completion.py", "225_PRIMARY"),
    # Informational comments/docstrings in calibration explaining what was decoupled
    ("calibration.py", "225mm"),
    ("calibration.py", "458"),
]

FORBIDDEN_HOLDOUT_02_TOKENS = [
    "holdout_plan_03",
    "9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2",
    "favour plan 03",
]


def test_production_code_assumption_audit():
    """Verify src/cad_automation contains zero un-allowlisted regression-specific constants."""
    src_dir = Path(__file__).resolve().parent.parent / "src" / "cad_automation"
    assert src_dir.is_dir(), f"Source directory {src_dir} not found!"

    violations: list[str] = []

    for py_file in src_dir.rglob("*.py"):
        rel_path = py_file.relative_to(src_dir.parent.parent)
        content = py_file.read_text(encoding="utf-8")

        try:
            tree = ast.parse(content, filename=str(py_file))
        except SyntaxError as e:
            pytest.fail(f"Syntax error in {rel_path}: {e}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                val = node.value

                # Check forbidden numerics
                if isinstance(val, (int, float)):
                    for target, desc in FORBIDDEN_NUMERIC_CONSTANTS.items():
                        is_allowed = any(
                            py_file.name == allow_file and str(target) in allow_tok
                            for allow_file, allow_tok in ALLOWLIST
                        )
                        if is_allowed:
                            continue
                        if isinstance(target, float) and isinstance(val, float) and abs(val - target) < 1e-6:
                            violations.append(f"{rel_path}:{node.lineno}: Numeric constant {val} ({desc})")
                        elif isinstance(target, int) and isinstance(val, int) and val == target and not isinstance(val, bool):
                            violations.append(f"{rel_path}:{node.lineno}: Integer constant {val} ({desc})")

                # Check forbidden string literals
                elif isinstance(val, str):
                    for target in FORBIDDEN_STRING_LITERALS:
                        is_allowed = any(
                            py_file.name == allow_file and target.lower() in allow_tok.lower()
                            for allow_file, allow_tok in ALLOWLIST
                        )
                        if is_allowed:
                            continue
                        if target.lower() in val.lower():
                            violations.append(f"{rel_path}:{node.lineno}: String literal containing '{target}'")

    if violations:
        msg = "\n".join(violations)
        pytest.fail(f"Found {len(violations)} production assumption violations in {src_dir}:\n{msg}")


def test_holdout_contamination_audit():
    """Verify src/ and tests/ contain zero active Holdout-02 filenames, hashes, or evaluation tokens."""
    root_dir = Path(__file__).resolve().parent.parent
    violations: list[str] = []

    for d in ("src", "tests"):
        target_dir = root_dir / d
        for py_file in target_dir.rglob("*.py"):
            if py_file.name == "test_production_assumption_audit.py":
                continue
            content = py_file.read_text(encoding="utf-8").lower()
            for token in FORBIDDEN_HOLDOUT_02_TOKENS:
                if token.lower() in content:
                    violations.append(f"{py_file.relative_to(root_dir)}: Contaminated with holdout token '{token}'")

    if violations:
        msg = "\n".join(violations)
        pytest.fail(f"Found {len(violations)} holdout contamination violations:\n{msg}")

