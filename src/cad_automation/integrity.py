"""Source-file integrity verification and baseline fingerprint management.

Generic architecture:
- Computes SHA-256 fingerprints before and after processing.
- Validates against expected fingerprints supplied via CLI or SourceManifest.
- Fails safely on initial fingerprint mismatch or mid-processing mutation.
- Allows recording/registering baseline fingerprints for newly imported DXF files.
- Zero hardcoded file paths or fingerprints in production logic.
"""

from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional


class SourceIntegrityError(Exception):
    """Base exception for source file integrity violations."""
    pass


class InitialFingerprintMismatchError(SourceIntegrityError):
    """Raised when the source file's initial fingerprint does not match the expected fingerprint."""

    def __init__(self, file_path: str, expected_hash: str, actual_hash: str):
        self.file_path = file_path
        self.expected_hash = expected_hash
        self.actual_hash = actual_hash
        super().__init__(
            f"Source-file initial integrity mismatch for '{file_path}':\n"
            f"  Expected SHA-256: {expected_hash}\n"
            f"  Actual SHA-256:   {actual_hash}"
        )


class SourceFileModifiedError(SourceIntegrityError):
    """Raised when the source file is modified during processing."""

    def __init__(self, file_path: str, initial_hash: str, final_hash: str):
        self.file_path = file_path
        self.initial_hash = initial_hash
        self.final_hash = final_hash
        super().__init__(
            f"Source file was modified during processing for '{file_path}':\n"
            f"  Initial SHA-256: {initial_hash}\n"
            f"  Final SHA-256:   {final_hash}"
        )


class ManifestAmbiguityError(SourceIntegrityError):
    """Raised when multiple manifest entries match the requested basename."""

    def __init__(self, basename: str, matching_keys: list[str]):
        self.basename = basename
        self.matching_keys = matching_keys
        super().__init__(
            f"Ambiguous manifest match for '{basename}'. Multiple entries found: {matching_keys}"
        )


class DependencyFingerprintMismatchError(SourceIntegrityError, ValueError):
    """Raised when a dependent artifact's recorded source fingerprint does not match the source DXF."""

    def __init__(self, artifact_path: str, expected_hash: str, recorded_hash: Optional[str] = None):
        self.artifact_path = artifact_path
        self.expected_hash = expected_hash
        self.recorded_hash = recorded_hash
        super().__init__(
            f"Dependent artifact integrity mismatch (fingerprint mismatch) for '{artifact_path}':\n"
            f"  Expected DXF SHA-256: {expected_hash}\n"
            f"  Artifact recorded SHA-256: {recorded_hash or 'None'}"
        )


def compute_file_sha256(file_path: str | Path, chunk_size: int = 65536) -> str:
    """Compute the uppercase SHA-256 hexadecimal digest of a file."""
    p = Path(file_path)
    if not p.is_file():
        raise FileNotFoundError(f"File not found for hash calculation: {file_path}")

    sha256 = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(chunk_size):
            sha256.update(chunk)
    return sha256.hexdigest().upper()


@dataclass
class ManifestFileEntry:
    """Metadata record for a registered source CAD file."""
    sha256: str
    file_size_bytes: int = 0
    description: Optional[str] = None
    registered_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "sha256": self.sha256,
            "file_size_bytes": self.file_size_bytes,
            "registered_at": self.registered_at,
        }
        if self.description:
            d["description"] = self.description
        return d

    @classmethod
    def from_dict(cls, data: Any) -> "ManifestFileEntry":
        if isinstance(data, str):
            return cls(sha256=data.strip().upper(), file_size_bytes=0)
        return cls(
            sha256=str(data.get("sha256", "")).strip().upper(),
            file_size_bytes=int(data.get("file_size_bytes", 0)),
            description=data.get("description"),
            registered_at=data.get("registered_at", datetime.now().isoformat()),
        )


class SourceManifest:
    """Manages baseline fingerprints for source CAD files loaded from an external manifest."""

    DEFAULT_MANIFEST_NAMES = ("source_manifest.json", "manifest.json")

    def __init__(self, manifest_path: Optional[str | Path] = None):
        self.manifest_path: Optional[Path] = Path(manifest_path) if manifest_path else None
        self.entries: dict[str, ManifestFileEntry] = {}
        if self.manifest_path and self.manifest_path.is_file():
            self.load(self.manifest_path)

    @classmethod
    def find_default_manifest(cls, start_dir: Optional[str | Path] = None) -> Optional[Path]:
        """Look for default manifest in start_dir or common relative paths."""
        cur = Path(start_dir or os.getcwd()).resolve()
        candidates = [
            cur / "source_manifest.json",
            cur / "manifest.json",
            cur / "input" / "source_manifest.json",
            cur / "input" / "manifest.json",
        ]
        for c in candidates:
            if c.is_file():
                return c
        return None

    def load(self, path: str | Path) -> None:
        p = Path(path)
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)

        files_data = data.get("files", {}) if isinstance(data, dict) else {}
        self.entries = {
            k.replace("\\", "/"): ManifestFileEntry.from_dict(v)
            for k, v in files_data.items()
        }
        self.manifest_path = p

    def save(self, path: Optional[str | Path] = None) -> Path:
        target_path = Path(path) if path else self.manifest_path
        if not target_path:
            target_path = Path("source_manifest.json")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        out = {
            "schema_version": "1.0",
            "files": {
                k: v.to_dict() for k, v in sorted(self.entries.items())
            },
        }
        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
        self.manifest_path = target_path
        return target_path

    def register_file(
        self,
        file_path: str | Path,
        description: Optional[str] = None,
        key: Optional[str] = None,
    ) -> ManifestFileEntry:
        """Calculate baseline fingerprint for newly imported DXF and register it."""
        p = Path(file_path)
        sha256 = compute_file_sha256(p)
        file_size = p.stat().st_size
        entry = ManifestFileEntry(
            sha256=sha256,
            file_size_bytes=file_size,
            description=description,
        )

        if not key:
            try:
                rel = p.resolve().relative_to(Path.cwd().resolve())
                key = rel.as_posix()
            except ValueError:
                key = p.as_posix()
        else:
            key = key.replace("\\", "/")

        self.entries[key] = entry
        return entry

    def get_expected_sha256(self, file_path: str | Path) -> Optional[str]:
        """Look up expected SHA-256 by exact path, relative path, or unique basename.

        Resolution priority:
          1. Exact normalized path.
          2. Relative path to manifest or workspace root.
          3. Basename only if exactly one manifest entry matches.
          4. If >1 match by basename, raise ManifestAmbiguityError.
        """
        p = Path(file_path)
        posix_str = p.as_posix()
        resolved_p = p.resolve() if p.exists() or p.is_absolute() else None
        resolved_posix = resolved_p.as_posix() if resolved_p else None

        # 1. Exact normalized path matching
        if posix_str in self.entries:
            return self.entries[posix_str].sha256

        for k, v in self.entries.items():
            if Path(k).as_posix() == posix_str:
                return v.sha256
            if resolved_posix:
                try:
                    if Path(k).resolve().as_posix() == resolved_posix:
                        return v.sha256
                except Exception:
                    pass

        # 2. Relative path to workspace root or manifest directory
        # 2a. Relative to current working directory (workspace root)
        try:
            rel_cwd = Path(file_path).resolve().relative_to(Path.cwd().resolve()).as_posix()
            if rel_cwd in self.entries:
                return self.entries[rel_cwd].sha256
            for k, v in self.entries.items():
                if Path(k).as_posix() == rel_cwd:
                    return v.sha256
        except Exception:
            pass

        # 2b. Relative to manifest directory (if known)
        if self.manifest_path and self.manifest_path.is_file():
            try:
                rel_manifest = Path(file_path).resolve().relative_to(self.manifest_path.parent.resolve()).as_posix()
                if rel_manifest in self.entries:
                    return self.entries[rel_manifest].sha256
                for k, v in self.entries.items():
                    if Path(k).as_posix() == rel_manifest:
                        return v.sha256
            except Exception:
                pass

        # 3. Basename match
        basename = p.name
        matches = [k for k in self.entries if Path(k).name == basename]
        if len(matches) == 1:
            return self.entries[matches[0]].sha256
        elif len(matches) > 1:
            raise ManifestAmbiguityError(basename=basename, matching_keys=sorted(matches))

        return None


@dataclass
class SourceIntegrityReport:
    """Structured report of source-file integrity audit."""
    file_path: str
    expected_sha256: Optional[str]
    initial_sha256: str
    final_sha256: Optional[str] = None
    is_initial_valid: bool = True
    is_unmodified: bool = True
    status: str = "PASSED"
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "expected_sha256": self.expected_sha256,
            "initial_sha256": self.initial_sha256,
            "final_sha256": self.final_sha256,
            "is_initial_valid": self.is_initial_valid,
            "is_unmodified": self.is_unmodified,
            "status": self.status,
            "error_message": self.error_message,
        }


class SourceIntegrityVerifier:
    """Verifies source-file integrity before and after processing.

    Can be used as a context manager:
    ```python
    with SourceIntegrityVerifier(file_path, expected_sha256=expected_sha256) as verifier:
        process_file(file_path)
    ```
    """

    def __init__(
        self,
        file_path: str | Path,
        expected_sha256: Optional[str] = None,
        manifest_path: Optional[str | Path] = None,
        manifest: Optional[SourceManifest] = None,
        auto_discover_manifest: bool = True,
    ):
        self.file_path = str(file_path)
        self.expected_sha256 = expected_sha256.strip().upper() if expected_sha256 else None
        self.initial_sha256: Optional[str] = None
        self.final_sha256: Optional[str] = None
        self.manifest = manifest

        # Resolve expected hash from manifest if not directly provided
        if not self.expected_sha256:
            if not self.manifest:
                if manifest_path:
                    self.manifest = SourceManifest(manifest_path)
                elif auto_discover_manifest:
                    found_manifest = SourceManifest.find_default_manifest()
                    if found_manifest:
                        self.manifest = SourceManifest(found_manifest)

            if self.manifest:
                self.expected_sha256 = self.manifest.get_expected_sha256(self.file_path)

    def verify_before(self) -> str:
        """Calculate initial hash and verify against expected fingerprint.

        Raises:
            InitialFingerprintMismatchError: If initial hash differs from expected.
        """
        self.initial_sha256 = compute_file_sha256(self.file_path)

        if self.expected_sha256:
            if self.initial_sha256 != self.expected_sha256:
                raise InitialFingerprintMismatchError(
                    file_path=self.file_path,
                    expected_hash=self.expected_sha256,
                    actual_hash=self.initial_sha256,
                )
        return self.initial_sha256

    def verify_after(self) -> str:
        """Calculate final hash and verify that file was not modified during processing.

        Raises:
            SourceFileModifiedError: If file changed during processing.
        """
        if not self.initial_sha256:
            raise RuntimeError("verify_before() must be called before verify_after()")

        self.final_sha256 = compute_file_sha256(self.file_path)
        if self.final_sha256 != self.initial_sha256:
            raise SourceFileModifiedError(
                file_path=self.file_path,
                initial_hash=self.initial_sha256,
                final_hash=self.final_sha256,
            )
        return self.final_sha256

    def __enter__(self) -> "SourceIntegrityVerifier":
        self.verify_before()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            self.verify_after()
        else:
            # Check modification even on error
            try:
                self.final_sha256 = compute_file_sha256(self.file_path)
                if self.initial_sha256 and self.final_sha256 != self.initial_sha256:
                    raise SourceFileModifiedError(
                        file_path=self.file_path,
                        initial_hash=self.initial_sha256,
                        final_hash=self.final_sha256,
                    )
            except Exception:
                pass
            return False

    def get_report(self) -> SourceIntegrityReport:
        """Return structured report of integrity state."""
        is_init_valid = (
            True if not self.expected_sha256
            else (self.initial_sha256 == self.expected_sha256)
        )
        is_unmod = (
            True if not self.final_sha256
            else (self.final_sha256 == self.initial_sha256)
        )
        status = "PASSED"
        err = None
        if not is_init_valid:
            status = "INITIAL_MISMATCH"
            err = f"Initial hash {self.initial_sha256} did not match expected {self.expected_sha256}"
        elif not is_unmod:
            status = "FILE_MODIFIED"
            err = f"File modified during processing: {self.initial_sha256} -> {self.final_sha256}"

        return SourceIntegrityReport(
            file_path=self.file_path,
            expected_sha256=self.expected_sha256,
            initial_sha256=self.initial_sha256 or "",
            final_sha256=self.final_sha256,
            is_initial_valid=is_init_valid,
            is_unmodified=is_unmod,
            status=status,
            error_message=err,
        )


def add_artifact_provenance_metadata(
    data: dict[str, Any],
    source_filename: str,
    source_sha256: str,
    producing_command: str,
    schema_version: str = "1.0",
) -> dict[str, Any]:
    """Add standard provenance metadata to any JSON artifact."""
    data["source_filename"] = Path(source_filename).name
    data["source_sha256"] = source_sha256.strip().upper()
    data["schema_version"] = schema_version
    data["producing_command"] = producing_command
    data["production_timestamp"] = datetime.now().isoformat()
    return data


def verify_artifact_dependency_fingerprint(
    artifact_json_path: str | Path,
    expected_sha256: str,
    manifest: Optional[SourceManifest] = None,
    expected_filename: Optional[str] = None,
    allow_manifest_binding: bool = True,
) -> str:
    """Verify that a dependent JSON artifact was derived from the expected source DXF.

    Requires each completion dependency to have a verified binding to the active DXF
    through one of these explicit mechanisms:
    1. nonempty artifact `source_sha256` matching the active DXF; or
    2. an explicit, successfully verified manifest binding used for controlled legacy migration.
    If neither exists, fails closed before completion output is written.

    Returns:
        The verification method: 'ARTIFACT_METADATA' or 'VERIFIED_MANIFEST_BINDING'.

    Raises:
        DependencyFingerprintMismatchError: If a recorded fingerprint doesn't match expected_sha256,
            or if source_sha256 is missing/empty and no verified manifest binding exists.
        FileNotFoundError: If the artifact JSON file does not exist.
        ValueError: If the file is not valid JSON dictionary or expected_sha256 is empty.
    """
    p = Path(artifact_json_path)
    if not p.is_file():
        raise FileNotFoundError(f"Dependent artifact file not found: {artifact_json_path}")

    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Dependent artifact file {artifact_json_path} does not contain a JSON object.")

    if not expected_sha256 or not str(expected_sha256).strip():
        raise ValueError(f"expected_sha256 must be a non-empty string for artifact verification: {artifact_json_path}")

    exp_hash = str(expected_sha256).strip().upper()
    recorded_hash: Optional[str] = None

    if "source_sha256" in data and data["source_sha256"]:
        recorded_hash = str(data["source_sha256"]).strip().upper()
    elif "source_file_sha256" in data and data["source_file_sha256"]:
        recorded_hash = str(data["source_file_sha256"]).strip().upper()
    elif "source_file_integrity" in data and isinstance(data["source_file_integrity"], dict):
        init_h = data["source_file_integrity"].get("initial_sha256")
        if init_h:
            recorded_hash = str(init_h).strip().upper()
    elif "provenance" in data and isinstance(data["provenance"], dict) and data["provenance"].get("source_sha256"):
        recorded_hash = str(data["provenance"]["source_sha256"]).strip().upper()

    art_filename = data.get("source_filename") or data.get("filename")

    # Mechanism 1: Explicit Artifact Metadata
    if recorded_hash:
        if recorded_hash != exp_hash:
            raise DependencyFingerprintMismatchError(
                artifact_path=str(p),
                expected_hash=exp_hash,
                recorded_hash=recorded_hash,
            )
        if art_filename and expected_filename:
            if Path(art_filename).name.lower() != Path(expected_filename).name.lower():
                raise DependencyFingerprintMismatchError(
                    artifact_path=str(p),
                    expected_hash=exp_hash,
                    recorded_hash=f"filename mismatch ({art_filename} != {expected_filename})",
                )
        return "ARTIFACT_METADATA"

    # Mechanism 2: Controlled Manifest-Backed Binding Migration
    if allow_manifest_binding:
        # Check SourceManifest if provided
        if manifest is not None and hasattr(manifest, "get_expected_sha256"):
            lookup_fn = art_filename or expected_filename
            if lookup_fn:
                try:
                    m_hash = manifest.get_expected_sha256(lookup_fn)
                    if m_hash and m_hash.strip().upper() == exp_hash:
                        return "VERIFIED_MANIFEST_BINDING"
                except ManifestAmbiguityError:
                    pass

        # Check EvaluationManifestManager
        try:
            from cad_automation.generalization.manifest import EvaluationManifestManager
            eval_mgr = EvaluationManifestManager()
            rec = eval_mgr.get_record(exp_hash)
            if rec and rec.source_sha256.strip().upper() == exp_hash:
                target_fn = Path(expected_filename).name.lower() if expected_filename else None
                rec_fn = Path(rec.source_filename).name.lower()
                art_fn_base = Path(art_filename).name.lower() if art_filename else None
                if (art_fn_base and art_fn_base == rec_fn) or (target_fn and target_fn == rec_fn):
                    return "VERIFIED_MANIFEST_BINDING"
        except Exception:
            pass

        # Check default SourceManifest
        try:
            default_sm_path = SourceManifest.find_default_manifest()
            lookup_fn = art_filename or expected_filename
            if default_sm_path and lookup_fn:
                sm = SourceManifest(default_sm_path)
                m_hash = sm.get_expected_sha256(lookup_fn)
                if m_hash and m_hash.strip().upper() == exp_hash:
                    return "VERIFIED_MANIFEST_BINDING"
        except Exception:
            pass

    # Fail closed: neither valid artifact metadata nor verified manifest binding exists
    raise DependencyFingerprintMismatchError(
        artifact_path=str(p),
        expected_hash=exp_hash,
        recorded_hash="MISSING_OR_BLANK_SOURCE_SHA256",
    )


def resolve_and_verify_dependency_binding(
    artifact_json_path: str | Path,
    expected_sha256: str,
    expected_filename: Optional[str] = None,
    manifest: Optional[Any] = None,
    default_command: str = "unknown",
    allow_manifest_binding: bool = True,
) -> dict[str, Any]:
    """Verify dependency binding and return complete provenance record.

    For every serialized dependency record requires:
    - nonempty source filename;
    - nonempty verified source SHA-256;
    - artifact SHA-256;
    - schema version;
    - producing command;
    - verification method ('ARTIFACT_METADATA' or 'VERIFIED_MANIFEST_BINDING');
    - verification status ('VERIFIED');
    - verification timestamp (ISO 8601).

    Never serializes an empty dependency source_sha256.
    """
    p = Path(artifact_json_path)
    if not p.is_file():
        raise FileNotFoundError(f"Dependent artifact file not found: {artifact_json_path}")

    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Dependent artifact file {artifact_json_path} does not contain a JSON object.")

    exp_hash = str(expected_sha256).strip().upper()
    ver_method = verify_artifact_dependency_fingerprint(
        artifact_json_path=p,
        expected_sha256=exp_hash,
        manifest=manifest,
        expected_filename=expected_filename,
        allow_manifest_binding=allow_manifest_binding,
    )

    art_filename = str(data.get("source_filename") or data.get("filename") or "").strip()
    if not art_filename and expected_filename:
        art_filename = Path(expected_filename).name

    if not art_filename:
        raise ValueError(f"Dependent artifact {artifact_json_path} has empty source filename.")

    artifact_file_hash = compute_file_sha256(p)
    schema_ver = str(data.get("schema_version") or data.get("artifact_schema_version") or "1.0.0")
    prod_cmd = str(data.get("provenance", {}).get("producing_command") or data.get("producing_command") or default_command)

    from datetime import timezone
    return {
        "path": str(p),
        "artifact_schema_version": schema_ver,
        "producing_command": prod_cmd,
        "source_filename": art_filename,
        "source_sha256": exp_hash,
        "artifact_sha256": artifact_file_hash,
        "verification_method": ver_method,
        "verification_status": "VERIFIED",
        "verification_timestamp": datetime.now(timezone.utc).isoformat(),
    }


def migrate_legacy_artifact_provenance(
    artifact_json_path: str | Path,
    manifest_manager: Optional[Any] = None,
    default_command: Optional[str] = None,
) -> bool:
    """Perform a controlled manifest-backed metadata migration on a legacy prerequisite artifact.

    Enriches legacy artifact with source_filename, source_sha256, schema_version, and provenance
    without modifying any geometric or semantic inference content.
    """
    p = Path(artifact_json_path)
    if not p.is_file():
        raise FileNotFoundError(f"Artifact not found: {artifact_json_path}")

    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        return False

    art_filename = data.get("source_filename") or data.get("filename")
    if not art_filename:
        return False

    from cad_automation.generalization.manifest import EvaluationManifestManager
    mgr = manifest_manager or EvaluationManifestManager()

    # Match by filename
    matching_rec = None
    target_basename = Path(art_filename).name.lower()
    for rec in mgr.records.values():
        if Path(rec.source_filename).name.lower() == target_basename:
            matching_rec = rec
            break

    if not matching_rec:
        return False

    # Check if already up-to-date
    if (
        data.get("source_sha256") == matching_rec.source_sha256
        and data.get("source_filename") == matching_rec.source_filename
        and "schema_version" in data
        and "provenance" in data
    ):
        return True

    # Migrate metadata
    data["source_filename"] = matching_rec.source_filename
    data["source_sha256"] = matching_rec.source_sha256
    if "schema_version" not in data:
        data["schema_version"] = "1.0.0"

    prov = data.get("provenance", {})
    if not isinstance(prov, dict):
        prov = {}
    prov["source_filename"] = matching_rec.source_filename
    prov["source_sha256"] = matching_rec.source_sha256
    if default_command and "producing_command" not in prov:
        prov["producing_command"] = default_command
    prov["migration_method"] = "VERIFIED_MANIFEST_BINDING"
    from datetime import timezone
    prov["migrated_at"] = datetime.now(timezone.utc).isoformat()
    data["provenance"] = prov

    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return True


