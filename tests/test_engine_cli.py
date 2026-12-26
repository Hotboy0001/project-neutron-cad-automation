"""End-to-end and CLI tests."""

import os
import tempfile
import pytest
import ezdxf
from cad_automation.cli import run_cli


def test_cli_validate_generates_json():
    # Create temporary DXF file
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A-WALL")
    msp.add_line((0, 0), (2000, 0), dxfattribs={"layer": "A-WALL"})

    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "sample.dxf")
        report_path = os.path.join(tmpdir, "reports", "sample_validation.json")
        doc.saveas(dxf_path)

        exit_code = run_cli(["validate", dxf_path, "--output", report_path])
        assert exit_code == 0
        assert os.path.exists(report_path)

        with open(report_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "sample.dxf" in content
            assert "PASS" in content
