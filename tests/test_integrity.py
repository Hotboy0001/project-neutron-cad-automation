"""Tests for source-file integrity verification and baseline fingerprint management."""

import json
import os
import tempfile
import pytest
import ezdxf

from cad_automation.integrity import (
    compute_file_sha256,
    SourceManifest,
    ManifestFileEntry,
    SourceIntegrityVerifier,
    SourceIntegrityError,
    InitialFingerprintMismatchError,
    SourceFileModifiedError,
)
from cad_automation.cli import run_cli
from cad_automation.engine import ValidationEngine


def test_compute_file_sha256_known_content():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"CAD_AUTOMATION_TEST_CONTENT")
        tmp_path = f.name

    try:
        hash_val = compute_file_sha256(tmp_path)
        # SHA-256 of "CAD_AUTOMATION_TEST_CONTENT"
        import hashlib
        expected_direct = hashlib.sha256(b"CAD_AUTOMATION_TEST_CONTENT").hexdigest().upper()
        assert hash_val == expected_direct
        assert hash_val == "66CB0C3FC161880287A1713481830F109BA6FE20FED5B5AC45DC766C12BF3B03"
    finally:
        os.remove(tmp_path)


def test_compute_file_sha256_missing_file():
    with pytest.raises(FileNotFoundError):
        compute_file_sha256("non_existent_file.dxf")


def test_manifest_register_and_save_load():
    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "imported_plan.dxf")
        manifest_path = os.path.join(tmpdir, "custom_manifest.json")

        doc = ezdxf.new("R2010")
        doc.saveas(dxf_path)

        manifest = SourceManifest()
        entry = manifest.register_file(
            dxf_path,
            description="Newly imported ground floor plan",
            key="input/imported_plan.dxf",
        )
        assert entry.sha256 == compute_file_sha256(dxf_path)
        assert entry.file_size_bytes > 0
        assert entry.description == "Newly imported ground floor plan"

        manifest.save(manifest_path)
        assert os.path.exists(manifest_path)

        # Reload manifest
        loaded_manifest = SourceManifest(manifest_path)
        assert loaded_manifest.get_expected_sha256("input/imported_plan.dxf") == entry.sha256
        assert loaded_manifest.get_expected_sha256("imported_plan.dxf") == entry.sha256


def test_verifier_success_context_manager():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"IMMUTABLE_DXF_BYTES")
        tmp_path = f.name

    try:
        expected = compute_file_sha256(tmp_path)
        with SourceIntegrityVerifier(tmp_path, expected_sha256=expected) as verifier:
            # Simulated read-only processing
            with open(tmp_path, "rb") as rf:
                _ = rf.read()
            verifier.verify_after()

        report = verifier.get_report()
        assert report.status == "PASSED"
        assert report.is_initial_valid is True
        assert report.is_unmodified is True
        assert report.initial_sha256 == expected
        assert report.final_sha256 == expected
    finally:
        os.remove(tmp_path)


def test_verifier_fails_on_initial_fingerprint_mismatch():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"CORRUPTED_OR_UNEXPECTED_DXF")
        tmp_path = f.name

    try:
        bogus_hash = "0000000000000000000000000000000000000000000000000000000000000000"
        with pytest.raises(InitialFingerprintMismatchError) as exc_info:
            with SourceIntegrityVerifier(tmp_path, expected_sha256=bogus_hash):
                pass

        assert bogus_hash in str(exc_info.value)
        assert tmp_path in str(exc_info.value)
    finally:
        os.remove(tmp_path)


def test_verifier_fails_if_file_modified_during_processing():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"ORIGINAL_DXF_CONTENT")
        tmp_path = f.name

    try:
        expected = compute_file_sha256(tmp_path)
        with pytest.raises(SourceFileModifiedError) as exc_info:
            with SourceIntegrityVerifier(tmp_path, expected_sha256=expected):
                # Simulated mutation during processing!
                with open(tmp_path, "ab") as wf:
                    wf.write(b"_UNAUTHORIZED_MUTATION")

        assert "modified during processing" in str(exc_info.value)
    finally:
        os.remove(tmp_path)


def test_engine_validate_file_includes_integrity_metadata():
    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "valid_sample.dxf")
        report_path = os.path.join(tmpdir, "report.json")

        doc = ezdxf.new("R2010")
        doc.header["$INSUNITS"] = 4
        msp = doc.modelspace()
        doc.layers.new(name="A-WALL")
        msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "A-WALL"})
        doc.saveas(dxf_path)

        expected_hash = compute_file_sha256(dxf_path)
        engine = ValidationEngine()
        report = engine.validate_file(
            dxf_path,
            output_report_path=report_path,
            expected_sha256=expected_hash,
        )

        assert report.metadata.get("source_file_sha256") == expected_hash
        integrity = report.metadata.get("source_integrity", {})
        assert integrity.get("status") == "PASSED"
        assert integrity.get("initial_sha256") == expected_hash
        assert integrity.get("final_sha256") == expected_hash


def test_cli_fingerprint_and_manifest_registration():
    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "new_drawing.dxf")
        manifest_path = os.path.join(tmpdir, "manifest.json")

        doc = ezdxf.new("R2010")
        doc.saveas(dxf_path)

        # 1. Test fingerprint CLI command
        exit_code = run_cli(["fingerprint", dxf_path])
        assert exit_code == 0

        # 2. Test registration of newly imported DXF
        exit_code = run_cli([
            "fingerprint",
            dxf_path,
            "--register",
            "--manifest",
            manifest_path,
            "--description",
            "Newly imported test drawing",
        ])
        assert exit_code == 0
        assert os.path.exists(manifest_path)

        # 3. Test manifest verification command
        exit_code = run_cli([
            "manifest",
            "verify",
            dxf_path,
            "--manifest",
            manifest_path,
        ])
        assert exit_code == 0


def test_cli_validate_safe_failure_on_fingerprint_mismatch():
    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "tampered.dxf")
        doc = ezdxf.new("R2010")
        doc.saveas(dxf_path)

        exit_code = run_cli([
            "validate",
            dxf_path,
            "--expected-sha256",
            "EEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE",
        ])
        # Fail safe exit code 3
        assert exit_code == 3


def test_manifest_ambiguity_error_on_duplicate_basenames():
    """Looking up by basename when multiple entries match raises ManifestAmbiguityError."""
    from cad_automation.integrity import ManifestAmbiguityError

    manifest = SourceManifest()
    manifest.entries = {
        "level1/floor_plan.dxf": ManifestFileEntry(sha256="AAAA" * 16),
        "level2/floor_plan.dxf": ManifestFileEntry(sha256="BBBB" * 16),
    }

    # Basename lookup finds 2 matches -> must raise ManifestAmbiguityError
    with pytest.raises(ManifestAmbiguityError) as exc_info:
        manifest.get_expected_sha256("floor_plan.dxf")

    assert "Ambiguous manifest match for 'floor_plan.dxf'" in str(exc_info.value)
    assert exc_info.value.basename == "floor_plan.dxf"
    assert "level1/floor_plan.dxf" in exc_info.value.matching_keys
    assert "level2/floor_plan.dxf" in exc_info.value.matching_keys

    # Exact path lookup must still succeed without error
    assert manifest.get_expected_sha256("level1/floor_plan.dxf") == "AAAA" * 16
    assert manifest.get_expected_sha256("level2/floor_plan.dxf") == "BBBB" * 16


def test_dependency_fingerprint_verification():
    """Dependent JSON artifacts are verified against the expected DXF fingerprint."""
    from cad_automation.integrity import (
        verify_artifact_dependency_fingerprint,
        DependencyFingerprintMismatchError,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        art_path = os.path.join(tmpdir, "seed_network.json")
        expected_hash = "7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD"

        # 1. Matching source_file_sha256
        with open(art_path, "w", encoding="utf-8") as f:
            json.dump({"source_file_sha256": expected_hash}, f)
        verify_artifact_dependency_fingerprint(art_path, expected_hash)

        # 2. Matching source_file_integrity.initial_sha256
        with open(art_path, "w", encoding="utf-8") as f:
            json.dump({"source_file_integrity": {"initial_sha256": expected_hash}}, f)
        verify_artifact_dependency_fingerprint(art_path, expected_hash)

        # 3. Mismatched source_file_sha256 -> must raise DependencyFingerprintMismatchError
        with open(art_path, "w", encoding="utf-8") as f:
            json.dump({"source_file_sha256": "DIFFERENT_HASH_00000000000000000000000000000000000000000000000000000000"}, f)
        with pytest.raises(DependencyFingerprintMismatchError) as exc_info:
            verify_artifact_dependency_fingerprint(art_path, expected_hash)
        assert "Dependent artifact integrity mismatch" in str(exc_info.value)

        # 4. Mismatched filename against expected_filename
        with open(art_path, "w", encoding="utf-8") as f:
            json.dump({"filename": "other_drawing.dxf"}, f)
        with pytest.raises(DependencyFingerprintMismatchError):
            verify_artifact_dependency_fingerprint(art_path, expected_hash, expected_filename="current_drawing.dxf")


def test_no_silent_loading_of_favour_ground_floor_dependencies():
    """complete-wall-network on arbitrary DXF does not silently load favour_ground_floor dependencies."""
    with tempfile.TemporaryDirectory() as tmpdir:
        dxf_path = os.path.join(tmpdir, "school_building.dxf")
        doc = ezdxf.new("R2010")
        doc.saveas(dxf_path)

        # Running complete-wall-network without seed network should NOT load favour_ground_floor
        # It must search for reports/school_building_wall_network.json and fail cleanly
        exit_code = run_cli(["complete-wall-network", dxf_path])
        assert exit_code == 1  # Fails cleanly because reports/school_building_wall_network.json does not exist

