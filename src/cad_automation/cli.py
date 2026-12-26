"""Command Line Interface for CAD Automation Engine."""

import argparse
import json
import os
from pathlib import Path
import sys
from cad_automation.engine import ValidationEngine
from cad_automation.config import ValidationConfig


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cad_automation",
        description="Modular 2D Architectural CAD Validation Engine",
    )

    # Shared parent parser for source integrity verification
    integrity_parser = argparse.ArgumentParser(add_help=False)
    integrity_parser.add_argument(
        "--expected-sha256",
        dest="expected_sha256",
        help="Expected SHA-256 fingerprint for source-file integrity verification",
    )
    integrity_parser.add_argument(
        "--manifest",
        dest="manifest_path",
        help="Path to source manifest JSON file (default: auto-discover source_manifest.json)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # validate command
    val_parser = subparsers.add_parser("validate", parents=[integrity_parser], help="Validate a 2D DXF floor plan")
    val_parser.add_argument("dxf_path", help="Path to input DXF file to validate")
    val_parser.add_argument(
        "--output",
        "-o",
        dest="output_path",
        help="Path for output validation report JSON (default: reports/<basename>_validation.json)",
    )
    val_parser.add_argument(
        "--html",
        action="store_true",
        help="Also export an HTML version of the report",
    )

    # discover-walls command
    disc_parser = subparsers.add_parser("discover-walls", parents=[integrity_parser], help="Read-only wall candidate discovery and visual diagnostics")
    disc_parser.add_argument("dxf_path", help="Path to input DXF file to analyze")
    disc_parser.add_argument("--json-out", dest="json_path", help="Path for diagnostic JSON")
    disc_parser.add_argument("--svg-out", dest="svg_path", help="Path for visual SVG overlay")

    # reconstruct-wall-network command
    recon_parser = subparsers.add_parser("reconstruct-wall-network", parents=[integrity_parser], help="Shadow-mode wall-network reconstruction and visual overlay")
    recon_parser.add_argument("dxf_path", help="Path to input DXF file to analyze")
    recon_parser.add_argument("--json-out", dest="json_path", help="Path for wall network diagnostic JSON")
    recon_parser.add_argument("--svg-out", dest="svg_path", help="Path for visual SVG overlay")

    # cluster-openings command
    clust_parser = subparsers.add_parser("cluster-openings", parents=[integrity_parser], help="Shadow-mode door and window opening clustering")
    clust_parser.add_argument("dxf_path", help="Path to input DXF file to analyze")
    clust_parser.add_argument("--json-out", dest="json_path", help="Path for diagnostic JSON")
    clust_parser.add_argument("--svg-out", dest="svg_path", help="Path for visual SVG overlay")
    clust_parser.add_argument("--doors-svg", dest="doors_svg_path", help="Path for doors-only SVG overlay")
    clust_parser.add_argument("--windows-svg", dest="windows_svg_path", help="Path for windows-only SVG overlay")
    clust_parser.add_argument("--collision-audit-svg", dest="collision_audit_svg_path", help="Path for door collision audit SVG overlay")

    # associate-openings command
    assoc_parser = subparsers.add_parser("associate-openings", parents=[integrity_parser], help="Shadow-mode opening-to-wall host association and gap reconciliation")
    assoc_parser.add_argument("dxf_path", help="Path to input DXF file to analyze")
    assoc_parser.add_argument("--wall-network-json", dest="wall_network_json_path", help="Path to wall network JSON input")
    assoc_parser.add_argument("--openings-json", dest="openings_json_path", help="Path to opening clusters JSON input")
    assoc_parser.add_argument("--json-out", dest="json_path", help="Path for diagnostic JSON")
    assoc_parser.add_argument("--associations-svg", dest="assoc_svg_path", help="Path for associations SVG overlay")
    assoc_parser.add_argument("--gap-reconciliation-svg", dest="gap_svg_path", help="Path for gap reconciliation SVG overlay")

    # complete-wall-network command (Phase 1.5C3A)
    comp_parser = subparsers.add_parser("complete-wall-network", parents=[integrity_parser], help="Phase 1.5C3A evidence-guided wall-network coverage expansion")
    comp_parser.add_argument("dxf_path", help="Path to input DXF file to analyze")
    comp_parser.add_argument("--seed-network-json", dest="seed_network_json_path", default=None, help="Path to seed wall network JSON (default: reports/<basename>_wall_network.json)")
    comp_parser.add_argument("--openings-json", dest="openings_json_path", default=None, help="Path to opening clusters JSON (default: reports/<basename>_opening_clusters.json)")
    comp_parser.add_argument("--associations-json", dest="associations_json_path", default=None, help="Path to opening-wall associations JSON (default: reports/<basename>_opening_wall_associations.json)")
    comp_parser.add_argument("--json-out", dest="json_path", help="Path for diagnostic JSON")
    comp_parser.add_argument("--report-md", dest="report_md_path", help="Path for markdown report")

    # audit-completion command (Phase 1.5E2C2R1)
    audit_parser = subparsers.add_parser(
        "audit-completion",
        parents=[integrity_parser],
        help="Generic completion bracketing, aperture interference, and consistency audits (Phase 1.5E2C2R1)",
    )
    audit_parser.add_argument("dxf_path", help="Path to input DXF file")
    audit_parser.add_argument("--completion-json", dest="completion_json_path", default=None, help="Path to completion JSON (default: reports/<stem>_wall_network_completion.json)")
    audit_parser.add_argument("--output-dir", dest="output_dir", default="reports", help="Output directory for audit artifacts (default: reports)")

    # generalization-preflight command (Phase 1.5E1)
    preflight_parser = subparsers.add_parser(
        "generalization-preflight",
        parents=[integrity_parser],
        help="Generalization preflight inspection before wall or opening inference (Phase 1.5E1)",
    )
    preflight_parser.add_argument("dxf_path", help="Path to input DXF file to inspect")
    preflight_parser.add_argument("--eval-manifest", dest="eval_manifest_path", default=None, help="Path to evaluation manifest JSON (default: evaluation_manifest.json)")
    preflight_parser.add_argument("--output-dir", dest="output_dir", default=None, help="Directory to save preflight reports (default: reports)")
    preflight_parser.add_argument("--json-out", dest="json_path", help="Path for diagnostic JSON")
    preflight_parser.add_argument("--report-md", dest="report_md_path", help="Path for markdown report")
    preflight_parser.add_argument("--register", action="store_true", help="Register drawing into source manifest and evaluation manifest")

    # fingerprint command
    fp_parser = subparsers.add_parser(
        "fingerprint",
        parents=[integrity_parser],
        help="Calculate source-file SHA-256 fingerprint and optionally register to manifest",
    )
    fp_parser.add_argument("dxf_path", help="Path to input DXF file")
    fp_parser.add_argument(
        "--register",
        action="store_true",
        help="Register / update baseline fingerprint in manifest",
    )
    fp_parser.add_argument(
        "--description",
        dest="description",
        help="Description of the DXF file for manifest",
    )
    fp_parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output fingerprint details in JSON format",
    )

    # manifest command
    manifest_parser = subparsers.add_parser(
        "manifest",
        help="Manage source DXF manifest and baseline fingerprints",
    )
    manifest_subparsers = manifest_parser.add_subparsers(
        dest="manifest_action",
        help="Manifest actions",
    )

    mf_reg = manifest_subparsers.add_parser("register", help="Register a DXF file baseline fingerprint into manifest")
    mf_reg.add_argument("dxf_path", help="Path to DXF file to register")
    mf_reg.add_argument("--manifest", dest="manifest_path", default="source_manifest.json", help="Path to manifest JSON")
    mf_reg.add_argument("--description", dest="description", help="Description of the DXF file")

    mf_ver = manifest_subparsers.add_parser("verify", help="Verify DXF file against registered manifest fingerprint")
    mf_ver.add_argument("dxf_path", help="Path to DXF file to verify")
    mf_ver.add_argument("--manifest", dest="manifest_path", default="source_manifest.json", help="Path to manifest JSON")

    mf_list = manifest_subparsers.add_parser("list", help="List all registered files in manifest")
    mf_list.add_argument("--manifest", dest="manifest_path", default="source_manifest.json", help="Path to manifest JSON")

    # opt-in downstream evidence reporting command
    exp_parser = subparsers.add_parser(
        "export-downstream-evidence",
        help="Opt-in read-only export of verified shadow downstream evidence package",
    )
    exp_parser.add_argument(
        "--contract-json",
        required=True,
        dest="contract_json_path",
        help="Path to verified shadow readiness contract verification.json",
    )
    exp_parser.add_argument(
        "--expected-contract-sha256",
        required=True,
        dest="expected_contract_sha256",
        help="Mandatory trusted SHA-256 fingerprint for authoritative contract verification.json",
    )
    exp_parser.add_argument(
        "--output-dir",
        required=True,
        dest="output_dir",
        help="Dedicated clean output directory for downstream evidence package",
    )
    exp_parser.add_argument(
        "--base-dir",
        dest="base_dir",
        default=None,
        help="Optional workspace root for resolving relative binding paths",
    )

    # opt-in generic two-flank aperture shadow evaluation/export command
    tf_parser = subparsers.add_parser(
        "export-two-flank-shadow",
        help="Opt-in read-only evaluation and export of non-owning two-flank aperture shadow evidence",
    )
    tf_parser.add_argument(
        "--dxf",
        required=True,
        dest="dxf_path",
        help="Path to input DXF drawing",
    )
    tf_parser.add_argument(
        "--expected-dxf-sha256",
        required=True,
        dest="expected_dxf_sha256",
        help="Mandatory trusted 64-hex SHA-256 fingerprint for input DXF",
    )
    tf_parser.add_argument(
        "--completion-json",
        required=True,
        dest="completion_json_path",
        help="Path to wall_network_completion JSON artifact bound to input DXF",
    )
    tf_parser.add_argument(
        "--expected-completion-sha256",
        dest="expected_completion_sha256",
        default=None,
        help="Optional expected SHA-256 fingerprint for completion JSON",
    )
    tf_parser.add_argument(
        "--shadow-comparison-json",
        dest="shadow_comparison_json_path",
        default=None,
        help="Optional shadow comparison JSON to include shadow-repaired wall assemblies",
    )
    tf_parser.add_argument(
        "--expected-shadow-comparison-sha256",
        dest="expected_shadow_comparison_sha256",
        default=None,
        help="Mandatory SHA-256 fingerprint when --shadow-comparison-json is provided",
    )
    tf_parser.add_argument(
        "--output-dir",
        required=True,
        dest="output_dir",
        help="Fresh non-existing output directory for two-flank shadow artifacts",
    )
    tf_parser.add_argument(
        "--base-dir",
        dest="base_dir",
        default=None,
        help="Optional workspace root for resolving relative binding paths",
    )

    return parser


def _dispatch_cli(parsed_args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if parsed_args.command == "validate":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        # Determine output report path
        output_path = parsed_args.output_path
        if not output_path:
            base_name = os.path.splitext(os.path.basename(dxf_path))[0]
            output_path = os.path.join("reports", f"{base_name}_validation.json")

        engine = ValidationEngine()
        from cad_automation.integrity import (
            InitialFingerprintMismatchError,
            SourceFileModifiedError,
            SourceIntegrityError,
        )
        try:
            report = engine.validate_file(
                dxf_path,
                output_report_path=output_path,
                expected_sha256=getattr(parsed_args, "expected_sha256", None),
                manifest_path=getattr(parsed_args, "manifest_path", None),
            )

            if parsed_args.html:
                html_path = os.path.splitext(output_path)[0] + ".html"
                engine.report_generator.to_html(report, html_path)
                print(f"HTML report written to: {html_path}")

            # Print CLI summary
            print("\n" + "=" * 60)
            print(" CAD AUTOMATION 2D VALIDATION REPORT")
            print("=" * 60)
            print(f"File:             {report.filename}")
            print(f"DXF Version:      {report.dxf_version}")
            print(f"Drawing Units:    {report.drawing_units}")
            print(f"Entities Count:   {report.entity_count} (Walls: {report.wall_count}, Doors: {report.door_count}, Windows: {report.window_count}, Unknown: {report.unknown_entity_count})")
            print(f"Accounting:       {report.accounting.status.value} (Counted: {report.accounting.counted_entity_total} / Reported: {report.accounting.reported_entity_total}, Diff: {report.accounting.difference})")
            print(f"Issues Detected:  {len(report.issues)} (Errors: {report.error_count}, Warnings: {report.warning_count}, Info: {report.info_count})")
            print(f"Validation Score: {report.validation_score}/100")
            print(f"Overall Status:   {report.status.value}")
            print(f"Report JSON:      {output_path}")

            integ = report.metadata.get("source_integrity", {})
            if integ:
                print("-" * 60)
                print("Source File Integrity:")
                print(f" - Path:                 {integ.get('file_path')}")
                if integ.get("expected_sha256"):
                    print(f" - Expected SHA-256:     {integ.get('expected_sha256')}")
                print(f" - Pre-process SHA-256:  {integ.get('initial_sha256')} (VERIFIED)")
                print(f" - Post-process SHA-256: {integ.get('final_sha256')} (UNTOUCHED)")
            print("=" * 60)

            if report.issues:
                print("\nKey Issues:")
                for issue in report.issues[:10]:
                    print(f" - [{issue.severity.value}] [{issue.rule_id}] {issue.description}")
                if len(report.issues) > 10:
                    print(f"   ... and {len(report.issues) - 10} more in report.")
            print()

            return 0 if report.error_count == 0 else 1

        except InitialFingerprintMismatchError as e:
            print(f"\n[SOURCE INTEGRITY FAILURE] Initial fingerprint mismatch:\n{e}\nFail-safe: Aborting validation without modifying any files or reports.\n", file=sys.stderr)
            return 3
        except SourceFileModifiedError as e:
            print(f"\n[SOURCE INTEGRITY FAILURE] Source file was modified during processing:\n{e}\nFail-safe: Aborting validation. File mutation detected!\n", file=sys.stderr)
            return 3
        except SourceIntegrityError as e:
            print(f"\n[SOURCE INTEGRITY FAILURE] {e}\n", file=sys.stderr)
            return 3
        except Exception as e:
            print(f"Validation failed with error: {e}", file=sys.stderr)
            return 2

    elif parsed_args.command == "discover-walls":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import SourceIntegrityVerifier

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            base_name = os.path.splitext(os.path.basename(dxf_path))[0]
            json_path = parsed_args.json_path or os.path.join("reports", f"{base_name}_wall_candidates.json")
            svg_path = parsed_args.svg_path or os.path.join("reports", f"{base_name}_wall_candidates.svg")

            from cad_automation.assembly.wall_candidate import WallCandidateDiscovery, WallCandidateVisualizer

            engine = ValidationEngine()
            parsed = engine.parser.parse_file(dxf_path)
            engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

            detector = WallCandidateDiscovery()
            result = detector.discover(parsed)

            # Write diagnostic JSON
            os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
            res_dict = result.to_dict()
            from cad_automation.integrity import add_artifact_provenance_metadata
            add_artifact_provenance_metadata(res_dict, dxf_path, verifier.initial_sha256, "discover-walls")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(res_dict, f, indent=2)

            # Render visual SVG overlay
            WallCandidateVisualizer.render_svg(parsed, result, svg_path)

            # Print summary
            top_clusters = ", ".join(f"{c.nominal_thickness_mm}mm ({c.frequency} pairs)" for c in result.detected_thickness_clusters[:3])
            high_cnt = result.counts_by_confidence_band.get("HIGH", 0)
            high_ambig_cnt = result.counts_by_confidence_band.get("HIGH_AMBIGUOUS", 0)
            med_cnt = result.counts_by_confidence_band.get("MEDIUM", 0)
            low_cnt = result.counts_by_confidence_band.get("LOW", 0)
            high_len_range = result.summary_diagnostics.get("high_candidate_length_range_mm", [0, 0])
            high_span_range = result.summary_diagnostics.get("high_candidate_span_ratio_range", [0, 0])

            print("\n" + "=" * 60)
            print(" WALL CANDIDATE DISCOVERY DIAGNOSTIC (Phase 1.5C1B)")
            print("=" * 60)
            print(f"File:                  {result.filename}")
            print(f"Linear Primitives:     {result.total_linear_primitives}")
            print(f"Candidates Discovered: {result.total_candidates}")
            print(f" - HIGH (Unambiguous): {high_cnt}")
            if high_ambig_cnt > 0:
                print(f" - HIGH_AMBIGUOUS:     {high_ambig_cnt}")
            print(f" - MEDIUM Confidence:  {med_cnt}")
            print(f" - LOW / Rejected:     {low_cnt}")
            if high_cnt > 0:
                print(f"HIGH Length Range:     {high_len_range[0]}mm - {high_len_range[1]}mm")
                print(f"HIGH Span Ratio Range: {high_span_range[0]} - {high_span_range[1]}")
            print(f"Thickness Modes:       {top_clusters}")
            print(f"Diagnostic JSON:       {json_path}")
            print(f"Visual SVG Overlay:    {svg_path}")
            verifier.verify_after()
            if verifier.initial_sha256:
                print("-" * 60)
                print("Source File Integrity:")
                print(f" - Path:                 {dxf_path}")
                if verifier.expected_sha256:
                    print(f" - Expected SHA-256:     {verifier.expected_sha256}")
                print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
                print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "reconstruct-wall-network":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import SourceIntegrityVerifier

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            base_name = os.path.splitext(os.path.basename(dxf_path))[0]
            json_path = parsed_args.json_path or os.path.join("reports", f"{base_name}_wall_network.json")
            svg_path = parsed_args.svg_path or os.path.join("reports", f"{base_name}_wall_network.svg")

            from cad_automation.assembly.wall_network import WallNetworkReconstructor, WallNetworkVisualizer

            engine = ValidationEngine()
            parsed = engine.parser.parse_file(dxf_path)
            engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

            reconstructor = WallNetworkReconstructor()
            result = reconstructor.reconstruct(parsed)

            # Write diagnostic JSON
            os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
            res_dict = result.to_dict()
            from cad_automation.integrity import add_artifact_provenance_metadata
            add_artifact_provenance_metadata(res_dict, dxf_path, verifier.initial_sha256, "reconstruct-wall-network")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(res_dict, f, indent=2)

            # Render visual SVG overlay
            WallNetworkVisualizer.render_svg(parsed, result, svg_path)

            m = result.metrics
            print("\n" + "=" * 60)
            print(" WALL NETWORK RECONSTRUCTION DIAGNOSTIC (Phase 1.5C2)")
            print("=" * 60)
            print(f"File:                      {result.filename}")
            print(f"Wall Assemblies:           {m.get('wall_assembly_count', 0)}")
            print(f"Primitives Used:           {m.get('total_primitives_used', 0)}")
            print(f"Centerline Length:         {round(m.get('total_wall_centerline_length_mm', 0), 1)} mm")
            print(f"Connected Components:      {m.get('connected_component_count', 0)}")
            print(f"Provisional Opening Gaps:  {m.get('provisional_opening_gap_count', 0)}")
            print(f"Seeds (HIGH candidates):   {m.get('selected_candidate_count_by_confidence_band', {}).get('HIGH', 0)}")
            print(f"Ambiguous Extensions:      {len(result.accepted_ambiguous_extensions)}")
            print(f"Conflicting Rejected:      {m.get('rejected_conflict_count', 0)}")
            print(f"Topology Nodes Breakdown:  {m.get('node_counts_by_type', {})}")
            print(f"Thickness Distribution:    {m.get('thickness_distribution', {})}")
            print(f"Diagnostic JSON:       {json_path}")
            print(f"Visual SVG Overlay:    {svg_path}")
            verifier.verify_after()
            if verifier.initial_sha256:
                print("-" * 60)
                print("Source File Integrity:")
                print(f" - Path:                 {dxf_path}")
                if verifier.expected_sha256:
                    print(f" - Expected SHA-256:     {verifier.expected_sha256}")
                print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
                print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "cluster-openings":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import SourceIntegrityVerifier

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            base_name = os.path.splitext(os.path.basename(dxf_path))[0]
            json_path = parsed_args.json_path or os.path.join("reports", f"{base_name}_opening_clusters.json")
            svg_path = parsed_args.svg_path or os.path.join("reports", f"{base_name}_opening_clusters.svg")
            doors_svg_path = parsed_args.doors_svg_path or os.path.join("reports", f"{base_name}_doors.svg")
            windows_svg_path = parsed_args.windows_svg_path or os.path.join("reports", f"{base_name}_windows.svg")
            collision_audit_svg_path = parsed_args.collision_audit_svg_path or os.path.join("reports", f"{base_name}_door_collision_audit.svg")

            from cad_automation.assembly.models import OpeningType
            from cad_automation.assembly.opening_clustering import OpeningClusterer, OpeningVisualizer
            from cad_automation.assembly.wall_network import WallNetworkReconstructor

            engine = ValidationEngine()
            parsed = engine.parser.parse_file(dxf_path)
            engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

            # Build shadow wall network for weak context
            reconstructor = WallNetworkReconstructor()
            wall_net = reconstructor.reconstruct(parsed)

            clusterer = OpeningClusterer()
            result = clusterer.cluster_openings(
                entities=parsed.entities,
                parsed_dxf=parsed,
                wall_network_result=wall_net,
                filename=os.path.basename(dxf_path),
            )

            os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
            res_dict = result.to_dict()
            from cad_automation.integrity import add_artifact_provenance_metadata
            add_artifact_provenance_metadata(res_dict, dxf_path, verifier.initial_sha256, "cluster-openings")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(res_dict, f, indent=2)

            visualizer = OpeningVisualizer()
            # 1. Combined overlay
            svg_content = visualizer.render_svg(result, parsed_dxf=parsed, wall_network_result=wall_net)
            with open(svg_path, "w", encoding="utf-8") as f:
                f.write(svg_content)

            # 2. Door-only overlay
            doors_svg = visualizer.render_svg(result, filter_type=OpeningType.DOOR, parsed_dxf=parsed, wall_network_result=wall_net)
            with open(doors_svg_path, "w", encoding="utf-8") as f:
                f.write(doors_svg)

            # 3. Window-only overlay
            windows_svg = visualizer.render_svg(result, filter_type=OpeningType.WINDOW, parsed_dxf=parsed, wall_network_result=wall_net)
            with open(windows_svg_path, "w", encoding="utf-8") as f:
                f.write(windows_svg)

            # 4. Door collision audit overlay
            collision_svg = visualizer.render_collision_audit_svg(result, parsed_dxf=parsed, wall_network_result=wall_net)
            with open(collision_audit_svg_path, "w", encoding="utf-8") as f:
                f.write(collision_svg)

            dm = result.door_metrics
            wm = result.window_metrics
            print("\n" + "=" * 60)
            print(" OPENING CLUSTERING DIAGNOSTIC (Phase 1.5D1R2)")
            print("=" * 60)
            print(f"File:                      {result.filename}")
            print(f"Total Opening Assemblies:  {len(result.all_openings)}")
            print(f" - Door Assemblies:        {len(result.door_openings)} (from {dm.input_primitive_count} primitives)")
            print(f" - Window Assemblies:      {len(result.window_openings)} (from {wm.input_primitive_count} primitives)")
            print(f"Unassigned Primitives:     {len(result.unassigned_primitives)}")
            print(f"Unassigned Categories:     {dm.unassigned_reason_counts}")
            print(f"Membership Conflicts:      {len(result.membership_conflicts)}")
            print(f"Doors Leaf Breakdown:      {dm.single_vs_multi_leaf_door_counts}")
            print(f"Door Collision Audit:      {dm.door_cross_assembly_audit_summary}")
            print(f"Door Confidence Bands:     {dm.confidence_band_distribution}")
            print(f"Window Narrow Summary:     {wm.narrow_window_classification_summary}")
            print(f"Provisional Wall Links:    {dm.provisional_wall_association_count + wm.provisional_wall_association_count}")
            print(f"Diagnostic JSON:           {json_path}")
            print(f"Visual SVG (All):          {svg_path}")
            print(f"Visual SVG (Doors Only):   {doors_svg_path}")
            print(f"Visual SVG (Windows Only): {windows_svg_path}")
            print(f"Visual SVG (Collision):    {collision_audit_svg_path}")
            verifier.verify_after()
            if verifier.initial_sha256:
                print("-" * 60)
                print("Source File Integrity:")
                print(f" - Path:                 {dxf_path}")
                if verifier.expected_sha256:
                    print(f" - Expected SHA-256:     {verifier.expected_sha256}")
                print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
                print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "associate-openings":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import (
            SourceIntegrityVerifier,
            verify_artifact_dependency_fingerprint,
        )

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            base_name = os.path.splitext(os.path.basename(dxf_path))[0]
            wall_net_path = parsed_args.wall_network_json_path or os.path.join("reports", f"{base_name}_wall_network.json")
            openings_path = parsed_args.openings_json_path or os.path.join("reports", f"{base_name}_opening_clusters.json")
            json_path = parsed_args.json_path or os.path.join("reports", f"{base_name}_opening_wall_associations.json")
            assoc_svg_path = parsed_args.assoc_svg_path or os.path.join("reports", f"{base_name}_opening_wall_associations.svg")
            gap_svg_path = parsed_args.gap_svg_path or os.path.join("reports", f"{base_name}_opening_gap_reconciliation.svg")

            # Load wall network JSON
            if not os.path.exists(wall_net_path):
                print(f"Error: Wall network JSON not found at {wall_net_path}. Please run 'reconstruct-wall-network' first.", file=sys.stderr)
                return 1

            # Load opening clusters JSON
            if not os.path.exists(openings_path):
                print(f"Error: Opening clusters JSON not found at {openings_path}. Please run 'cluster-openings' first.", file=sys.stderr)
                return 1

            if verifier.initial_sha256:
                verify_artifact_dependency_fingerprint(
                    wall_net_path,
                    expected_sha256=verifier.initial_sha256,
                    manifest=verifier.manifest,
                    expected_filename=os.path.basename(dxf_path),
                )
                verify_artifact_dependency_fingerprint(
                    openings_path,
                    expected_sha256=verifier.initial_sha256,
                    manifest=verifier.manifest,
                    expected_filename=os.path.basename(dxf_path),
                )

            with open(wall_net_path, "r", encoding="utf-8") as f:
                wall_net_data = json.load(f)

            with open(openings_path, "r", encoding="utf-8") as f:
                openings_data = json.load(f)

            wall_assemblies = wall_net_data.get("wall_assemblies", [])
            provisional_gaps = wall_net_data.get("provisional_opening_gaps", [])
            door_openings = openings_data.get("door_openings", [])
            window_openings = openings_data.get("window_openings", [])
            all_openings = door_openings + window_openings
            building_bounds = openings_data.get("building_region_bounds") or wall_net_data.get("building_region_bounds")

            unassigned_prims = openings_data.get("unassigned_primitive_diagnostics") or openings_data.get("unassigned_primitives", [])

            from cad_automation.assembly.opening_wall_association import (
                OpeningWallAssociator,
                OpeningAssociationVisualizer,
                generate_association_markdown_report,
                build_opening_association_consistency_audit,
            )

            door_input_count = openings_data.get("door_metrics", {}).get("input_primitive_count")
            if door_input_count is None:
                door_input_count = sum(len(d.get("contributing_primitive_handles", [])) for d in door_openings)

            wind_input_count = openings_data.get("window_metrics", {}).get("input_primitive_count")
            if wind_input_count is None:
                wind_input_count = sum(len(w.get("contributing_primitive_handles", [])) for w in window_openings)

            total_open_prims = door_input_count + wind_input_count

            associator = OpeningWallAssociator(
                wall_assemblies=wall_assemblies,
                provisional_opening_gaps=provisional_gaps,
                openings=all_openings,
                unassigned_primitives=unassigned_prims,
                source_opening_primitive_total=total_open_prims,
                door_candidate_primitive_total=door_input_count,
                window_candidate_primitive_total=wind_input_count,
                building_region_bounds=building_bounds,
            )
            diagnostics = associator.run_association(filename=os.path.basename(dxf_path))

            # Write output JSON
            os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
            out_dict = diagnostics.model_dump()
            from cad_automation.integrity import add_artifact_provenance_metadata
            add_artifact_provenance_metadata(out_dict, dxf_path, verifier.initial_sha256, "associate-openings")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(out_dict, f, indent=2)

            # Write authoritative Markdown report
            report_md_path = os.path.join("reports", f"{base_name}_opening_wall_associations_report.md")
            md_content = generate_association_markdown_report(diagnostics)
            with open(report_md_path, "w", encoding="utf-8") as f:
                f.write(md_content)

            # Write structured consistency audit JSON
            audit_dict = build_opening_association_consistency_audit(
                diagnostics=diagnostics,
                dxf_path=dxf_path,
                dxf_sha256=verifier.initial_sha256,
            )
            add_artifact_provenance_metadata(audit_dict, dxf_path, verifier.initial_sha256, "associate-openings")
            audit_path = os.path.join("reports", f"{base_name}_opening_association_consistency_audit.json")
            with open(audit_path, "w", encoding="utf-8") as f:
                json.dump(audit_dict, f, indent=2)

            # Render SVGs
            visualizer = OpeningAssociationVisualizer(building_region_bounds=building_bounds)
            visualizer.set_openings_cache(all_openings)
            visualizer.render_associations_svg(diagnostics, wall_assemblies, assoc_svg_path)
            visualizer.render_gap_reconciliation_svg(diagnostics, wall_assemblies, gap_svg_path)

            # Print detailed report summary
            acct = diagnostics.accounting
            prov_doors = diagnostics.door_status_counts.get("PROVISIONAL_HOST", 0)
            prov_windows = diagnostics.window_status_counts.get("PROVISIONAL_HOST", 0)

            print("\n" + "=" * 60)
            print(" OPENING-TO-WALL HOST ASSOCIATION DIAGNOSTIC (Phase 1.5D2R)")
            print("=" * 60)
            print(f"File:                      {diagnostics.filename}")
            print(f"Total Openings Evaluated:  {diagnostics.total_openings_evaluated}")
            print(f" - Doors Evaluated:        {diagnostics.doors_evaluated}")
            print(f" - Windows Evaluated:      {diagnostics.windows_evaluated}")
            print("-" * 60)
            print(f"Host Association Statuses:")
            print(f" - CONFIRMED_HOST:         {diagnostics.confirmed_hosts}")
            print(f" - PROVISIONAL_HOST:       {diagnostics.provisional_hosts} (Doors: {prov_doors}, Windows: {prov_windows})")
            print(f" - AMBIGUOUS_HOST:         {diagnostics.ambiguous_hosts}")
            print(f" - UNHOSTED_NETWORK_COVERAGE: {diagnostics.unhosted_network_coverage}")
            print(f" - REJECTED_OPENING_REVIEW: {diagnostics.rejected_opening_review}")
            print(f" - REJECTED_GEOMETRIC_MISMATCH: {diagnostics.rejected_geometric_mismatch}")
            print("-" * 60)
            print(f"Doors Breakdown:           {diagnostics.door_status_counts}")
            print(f"Windows Breakdown:         {diagnostics.window_status_counts}")
            print(f"Multiple Competitive Walls:{diagnostics.openings_with_multiple_competitive_walls}")
            print(f"Close Score Margin (<=0.15):{diagnostics.openings_with_close_score_margin}")
            print(f"Host Wall Confidence Dist: {diagnostics.host_wall_confidence_distribution}")
            print(f"Provisional Gaps Summary:  {diagnostics.provisional_gaps_summary}")
            print("-" * 60)
            print(f"Primitive Accounting:")
            print(f" - Source Opening Total:   {acct.source_opening_primitive_total} (Doors: {acct.door_candidate_primitive_total}, Windows: {acct.window_candidate_primitive_total})")
            print(f" - Assigned to Assemblies: {acct.assembly_assigned_primitive_total}")
            print(f" - Unassigned (Reveals):   {acct.unassigned_opening_primitive_total}")
            print(f" - Accounting Status:      {acct.accounting_status} (Diff: {acct.accounting_difference})")
            print(f" - Wall Primitives:        {acct.wall_primitive_total}")
            print("-" * 60)
            print(f"Diagnostic JSON:           {json_path}")
            print(f"Markdown Report:           {report_md_path}")
            print(f"Visual SVG (Associations): {assoc_svg_path}")
            print(f"Visual SVG (Gap Recon):    {gap_svg_path}")
            verifier.verify_after()
            if verifier.initial_sha256:
                print("-" * 60)
                print("Source File Integrity:")
                print(f" - Path:                 {dxf_path}")
                if verifier.expected_sha256:
                    print(f" - Expected SHA-256:     {verifier.expected_sha256}")
                print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
                print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "complete-wall-network":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        base_name = os.path.splitext(os.path.basename(dxf_path))[0]
        seed_path = parsed_args.seed_network_json_path or os.path.join("reports", f"{base_name}_wall_network.json")
        openings_path = parsed_args.openings_json_path or os.path.join("reports", f"{base_name}_opening_clusters.json")
        assoc_path = parsed_args.associations_json_path or os.path.join("reports", f"{base_name}_opening_wall_associations.json")
        json_path = parsed_args.json_path or os.path.join("reports", f"{base_name}_wall_network_completion.json")
        svg_completed_path = os.path.join("reports", f"{base_name}_wall_network_completion.svg")
        svg_added_path = os.path.join("reports", f"{base_name}_wall_network_completion_added.svg")
        svg_rejected_path = os.path.join("reports", f"{base_name}_wall_network_completion_rejected.svg")
        svg_impact_path = os.path.join("reports", f"{base_name}_wall_network_completion_opening_impact.svg")
        svg_gaps_path = os.path.join("reports", f"{base_name}_wall_network_completion_gaps.svg")
        report_md_path = parsed_args.report_md_path or os.path.join("reports", f"{base_name}_wall_network_completion_report.md")

        if not os.path.exists(seed_path):
            print(f"Error: Seed wall network JSON not found at {seed_path}. Please run 'reconstruct-wall-network' first.", file=sys.stderr)
            return 1
        if not os.path.exists(openings_path):
            print(f"Error: Opening clusters JSON not found at {openings_path}. Please run 'cluster-openings' first.", file=sys.stderr)
            return 1
        if not os.path.exists(assoc_path):
            print(f"Error: Opening-wall associations JSON not found at {assoc_path}. Please run 'associate-openings' first.", file=sys.stderr)
            return 1

        from cad_automation.assembly.wall_network_completion import (
            WallNetworkCompleter,
            WallNetworkCompletionVisualizer,
            generate_completion_markdown_report,
        )
        from cad_automation.assembly.opening_wall_association import OpeningWallAssociator
        from cad_automation.integrity import (
            SourceIntegrityVerifier,
            verify_artifact_dependency_fingerprint,
        )

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            if verifier.initial_sha256:
                verify_artifact_dependency_fingerprint(
                    seed_path,
                    expected_sha256=verifier.initial_sha256,
                    manifest=verifier.manifest,
                    expected_filename=os.path.basename(dxf_path),
                )
                verify_artifact_dependency_fingerprint(
                    openings_path,
                    expected_sha256=verifier.initial_sha256,
                    manifest=verifier.manifest,
                    expected_filename=os.path.basename(dxf_path),
                )
                verify_artifact_dependency_fingerprint(
                    assoc_path,
                    expected_sha256=verifier.initial_sha256,
                    manifest=verifier.manifest,
                    expected_filename=os.path.basename(dxf_path),
                )

            engine = ValidationEngine()
            parsed = engine.parser.parse_file(dxf_path)
            engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

            completer = WallNetworkCompleter(
                seed_network_json_path=seed_path,
                opening_clusters_json_path=openings_path,
                associations_json_path=assoc_path,
            )
            data = completer.complete_network(parsed, source_sha256=verifier.initial_sha256)
            parsed.calibration = completer.calibration
            if completer.calibration and hasattr(completer.calibration, "validate_provenance"):
                completer.calibration.validate_provenance(expected_sha256=verifier.initial_sha256)
            verifier.verify_after()
            data["source_file_integrity"] = verifier.get_report().to_dict()

            # 1. Write JSON
            os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
            from cad_automation.integrity import add_artifact_provenance_metadata
            add_artifact_provenance_metadata(data, dxf_path, verifier.initial_sha256, "complete-wall-network")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

            # Generate Generic Completion Audits (Phase 1.5E2C2R1)
            from cad_automation.assembly.completion_audits import generate_all_completion_audits
            generate_all_completion_audits(
                completion_data=data,
                parsed_dxf=parsed,
                completion_json_path=json_path,
                output_dir=os.path.dirname(os.path.abspath(json_path)),
            )

            # 2. Render 5 SVGs
            vis = WallNetworkCompletionVisualizer(tuple(data["building_region_bounds"]))
            seeds = data["immutable_seeds"]
            new_high = [w for w in data["newly_accepted_walls"] if w.get("metadata", {}).get("proposal_classification") == "ACCEPTED_HIGH"]
            prov = [w for w in data["newly_accepted_walls"] if w.get("metadata", {}).get("proposal_classification") == "ACCEPTED_PROVISIONAL"]
            gaps = data["preserved_opening_gaps"]
            props = data["all_proposals"]

            vis.render_all_completed_svg(seeds, new_high, prov, gaps, svg_completed_path)
            vis.render_added_walls_svg(seeds, new_high, prov, svg_added_path)
            vis.render_rejected_candidates_svg(seeds, props, svg_rejected_path)
            vis.render_gaps_svg(data["all_completed_walls"], gaps, svg_gaps_path)

            with open(completer.opening_clusters_json_path, "r", encoding="utf-8") as f:
                op_data = json.load(f)
            all_ops = op_data.get("door_openings", []) + op_data.get("window_openings", [])
            door_prims = op_data.get("door_metrics", {}).get("input_primitive_count")
            if door_prims is None:
                door_prims = op_data.get("summary", {}).get("total_door_candidate_primitives")
            if door_prims is None:
                door_prims = sum(len(d.get("contributing_primitive_handles", [])) for d in op_data.get("door_openings", []))

            win_prims = op_data.get("window_metrics", {}).get("input_primitive_count")
            if win_prims is None:
                win_prims = op_data.get("summary", {}).get("total_window_candidate_primitives")
            if win_prims is None:
                win_prims = sum(len(w.get("contributing_primitive_handles", [])) for w in op_data.get("window_openings", []))

            tot_prims = op_data.get("summary", {}).get("total_opening_primitives")
            if tot_prims is None:
                tot_prims = door_prims + win_prims

            unassigned_prims = op_data.get("unassigned_primitives", [])

            assoc_runner = OpeningWallAssociator(
                wall_assemblies=data["all_completed_walls"],
                provisional_opening_gaps=[],
                openings=all_ops,
                unassigned_primitives=unassigned_prims,
                source_opening_primitive_total=tot_prims,
                door_candidate_primitive_total=door_prims,
                window_candidate_primitive_total=win_prims,
            )
            shadow_diag = assoc_runner.run_association()
            vis.render_opening_impact_svg(data["all_completed_walls"], shadow_diag.associations, all_ops, svg_impact_path)

            # 3. Write Markdown Report
            md_text = generate_completion_markdown_report(data)
            with open(report_md_path, "w", encoding="utf-8") as f:
                f.write(md_text)

            m = data["metrics"]
            impact = data["shadow_association_impact"]
            print("\n" + "=" * 60)
            print(" WALL-NETWORK COVERAGE EXPANSION DIAGNOSTIC (Phase 1.5C3AR3)")
            print("=" * 60)
            print(f"File:                      {data['filename']}")
            print(f"Original Seed Walls:       {m['original_seed_wall_count']} ({m['original_seed_wall_length_mm']:,.1f} mm)")
            print(f"Newly Accepted Walls:      {m['total_newly_accepted_wall_count']} ({m['total_newly_accepted_wall_length_mm']:,.1f} mm)")
            print(f" - ACCEPTED_HIGH:          {m['newly_accepted_high_wall_count']} ({m['newly_accepted_high_wall_length_mm']:,.1f} mm)")
            print(f" - ACCEPTED_PROVISIONAL:   {m['provisional_wall_count']} ({m['provisional_wall_length_mm']:,.1f} mm)")
            print(f"Total Completed Walls:     {m['total_completed_wall_count']} ({m['total_completed_wall_length_mm']:,.1f} mm)")
            print("-" * 60)
            print(f"Unique Primitives:         {m['total_unique_wall_primitives']} (Seeds: {m['unique_seed_primitives']}, New: {m['unique_newly_assigned_primitives']})")
            print(f"Primitive Conflicts:       {m['primitive_conflicts_count']}")
            cand_ratio = m.get("candidate_hypothesis_length_selection_ratio")
            seed_cand = m.get("seed_candidate_hypothesis_length_selection_ratio")
            cand_was = f" (was {seed_cand:.2f}%)" if seed_cand is not None else ""
            cand_str = f"{cand_ratio:.2f}%{cand_was}" if cand_ratio is not None else "NOT_AVAILABLE"
            seed_prim = m.get("seed_primitive_participation_coverage_pct")
            prim_was = f" (was {seed_prim:.2f}%)" if seed_prim is not None else ""
            print(f"Candidate Selection Ratio: {cand_str}")
            print(f"Geometric Span Coverage:   {m.get('geometric_span_coverage_status', 'NOT_AVAILABLE')} (True deduplicated coverage unavailable)")
            print(f"Primitive Participation:   {m['primitive_participation_coverage_pct']:.2f}%{prim_was}")
            print(f"Assembly Connected Comps:  {m['wall_assembly_connected_components_count']} (<= {m['total_completed_wall_count']})")
            print(f"Topological Nodes / Edges: {m['wall_nodes_count']} Nodes / {m['wall_edges_count']} Edges")
            print(f"Corners / T-Junctions:     {m['corners_count']} Corners / {m['t_junctions_count']} T-Junctions")
            print(f"Cross / Unresolved Ends:   {m['cross_junctions_count']} Cross / {m['unresolved_endpoints_count']} Unresolved Endpoints")
            print(f"Opening Gaps Statuses:     {m['gap_status_counts']} (Total: {m['preserved_opening_gaps_count']})")
            print("-" * 60)
            orig_counts = impact.get("original_status_counts", {})
            exp_counts = impact.get("expanded_status_counts", {})
            impact_deltas = impact.get("deltas", {})
            print(f"Shadow Association Impact on {len(all_ops)} Openings:")
            for status_key in [
                "CONFIRMED_HOST",
                "PROVISIONAL_HOST",
                "AMBIGUOUS_HOST",
                "UNHOSTED_NETWORK_COVERAGE",
                "REJECTED_OPENING_REVIEW",
                "REJECTED_GEOMETRIC_MISMATCH",
            ]:
                curr = exp_counts.get(status_key, 0)
                was = orig_counts.get(status_key, 0)
                d = impact_deltas.get(status_key, curr - was)
                d_str = f"+{d}" if d > 0 else f"{d}"
                print(f" - {status_key:<23} {curr} (was {was}, delta: {d_str})")
            print("-" * 60)
            print("Source File Integrity:")
            print(f" - Path:                 {dxf_path}")
            if verifier.expected_sha256:
                print(f" - Expected SHA-256:     {verifier.expected_sha256}")
            print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
            print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("-" * 60)
            print(f"Diagnostic JSON:           {json_path}")
            print(f"Markdown Report:           {report_md_path}")
            print(f"SVG (Completed Network):   {svg_completed_path}")
            print(f"SVG (Newly Added Walls):   {svg_added_path}")
            print(f"SVG (Rejected Candidates): {svg_rejected_path}")
            print(f"SVG (Opening Gaps):        {svg_gaps_path}")
            print(f"SVG (Opening Impact):      {svg_impact_path}")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "generalization-preflight":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import (
            SourceIntegrityVerifier,
            SourceManifest,
            add_artifact_provenance_metadata,
        )
        from cad_automation.generalization.preflight import (
            GeneralizationPreflightEngine,
            generate_preflight_markdown_report,
        )
        from cad_automation.generalization.manifest import EvaluationManifestManager

        base_name = os.path.splitext(os.path.basename(dxf_path))[0]
        out_dir = parsed_args.output_dir or "reports"
        os.makedirs(out_dir, exist_ok=True)

        json_path = parsed_args.json_path or os.path.join(out_dir, f"{base_name}_preflight.json")
        report_md_path = parsed_args.report_md_path or os.path.join(out_dir, f"{base_name}_preflight_report.md")

        with SourceIntegrityVerifier(
            dxf_path,
            expected_sha256=getattr(parsed_args, "expected_sha256", None),
            manifest_path=getattr(parsed_args, "manifest_path", None),
        ) as verifier:
            engine = GeneralizationPreflightEngine()
            result = engine.inspect_drawing(dxf_path)

            if getattr(parsed_args, "register", False):
                sm_path = getattr(parsed_args, "manifest_path", None) or "source_manifest.json"
                sm = SourceManifest(sm_path)
                sm.register_file(dxf_path, description=f"Imported drawing {base_name}")
                sm.save()

            eval_manifest_p = getattr(parsed_args, "eval_manifest_path", None) or "evaluation_manifest.json"
            emm = EvaluationManifestManager(eval_manifest_p)
            emm.register_from_preflight(result)
            emm.save()

            data = result.to_dict()
            add_artifact_provenance_metadata(
                data,
                dxf_path,
                verifier.initial_sha256 or result.source_sha256,
                "generalization-preflight",
            )
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

            md_content = generate_preflight_markdown_report(result)
            with open(report_md_path, "w", encoding="utf-8") as f:
                f.write(md_content)

            verifier.verify_after()

            u = result.units
            ext = result.coordinate_extents
            ea = result.entity_accounting
            ori = result.dominant_geometric_orientations
            print("\n" + "=" * 60)
            print(" GENERALIZATION PREFLIGHT INSPECTION (Phase 1.5E1)")
            print("=" * 60)
            print(f"File:                      {result.source_filename}")
            print(f"Source SHA-256:            {result.source_sha256}")
            print(f"DXF Version:               {result.dxf_version}")
            print(f"Units Detected:            {u.get('detected_unit')} ($INSUNITS: {u.get('raw_insunits')}, Conf: {u.get('unit_confidence')})")
            print(f"Total Document Entities:   {ea['total_entities_in_document']} (MSP: {ea['model_space_count']}, PSP: {ea['paper_space_count']}, Blks: {ea['block_definition_count']})")
            print(f"Linear Primitives:         {ea['linear_primitive_count']}")
            print(f"Extents (mm):              {ext['width_mm']:,.1f} × {ext['height_mm']:,.1f} mm (Offset: {ext['origin_offset_distance_mm']:,.1f} mm)")
            print(f"Orthogonality Index:       {ori.orthogonality_index:.3f} (Plan Rotation: {ori.plan_rotation_deg:.1f}°)")
            clusters_str = ", ".join(f"{c['nominal_offset_mm']:.0f}mm ({c['cluster_discovery_support_count']}x)" for c in result.recurring_parallel_offset_clusters[:3]) or "None"
            print(f"Recurring Wall Offsets:    {clusters_str}")
            print(f"Drawing Regions Detected:  {len(result.probable_drawing_regions)}")
            print("-" * 60)
            print(f"Capability Classification: {result.capability_classification.value}")
            print(f"Safe-Stop Triggered:       {'YES' if result.safe_stop_triggered else 'NO'}")
            if result.safe_stop_triggered:
                print(f"Safe-Stop Reason:          {result.safe_stop_reason}")
            print(f"Detected Risks / Limits:   {len(result.detected_risks_and_limitations)}")
            for r in result.detected_risks_and_limitations[:3]:
                print(f" - [{r.severity}] {r.category}: {r.description[:55]}...")
            print("-" * 60)
            print("Source File Integrity:")
            print(f" - Path:                 {dxf_path}")
            if verifier.expected_sha256:
                print(f" - Expected SHA-256:     {verifier.expected_sha256}")
            print(f" - Pre-process SHA-256:  {verifier.initial_sha256} (VERIFIED)")
            print(f" - Post-process SHA-256: {verifier.final_sha256} (UNTOUCHED)")
            print("-" * 60)
            print(f"Diagnostic JSON:           {json_path}")
            print(f"Markdown Report:           {report_md_path}")
            print("=" * 60 + "\n")
            return 0

    elif parsed_args.command == "fingerprint":
        dxf_path = parsed_args.dxf_path
        if not os.path.exists(dxf_path):
            print(f"Error: File not found: {dxf_path}", file=sys.stderr)
            return 1

        from cad_automation.integrity import compute_file_sha256, SourceManifest

        hash_val = compute_file_sha256(dxf_path)
        file_size = os.path.getsize(dxf_path)

        manifest_path = getattr(parsed_args, "manifest_path", None) or "source_manifest.json"
        manifest = SourceManifest(manifest_path if os.path.exists(manifest_path) else None)

        if getattr(parsed_args, "register", False):
            entry = manifest.register_file(dxf_path, description=getattr(parsed_args, "description", None))
            manifest.save(manifest_path)
            print(f"Registered baseline fingerprint in {manifest_path}:")
            print(f"  File:        {dxf_path}")
            print(f"  SHA-256:     {entry.sha256}")
            print(f"  Size:        {entry.file_size_bytes} bytes")
            if entry.description:
                print(f"  Description: {entry.description}")
            return 0

        if getattr(parsed_args, "json_output", False):
            out_data = {
                "file_path": dxf_path,
                "sha256": hash_val,
                "file_size_bytes": file_size,
            }
            expected = manifest.get_expected_sha256(dxf_path)
            if expected:
                out_data["expected_sha256"] = expected
                out_data["matches_manifest"] = (hash_val == expected)
            print(json.dumps(out_data, indent=2))
            return 0

        print("\n" + "=" * 60)
        print(" SOURCE FILE FINGERPRINT")
        print("=" * 60)
        print(f"File:        {dxf_path}")
        print(f"SHA-256:     {hash_val}")
        print(f"File Size:   {file_size:,} bytes")
        expected = manifest.get_expected_sha256(dxf_path)
        if expected:
            match = "MATCH (Verified)" if hash_val == expected else "MISMATCH (FAILED)"
            print(f"Manifest:    {expected} [{match}]")
        print("=" * 60 + "\n")
        return 0

    elif parsed_args.command == "manifest":
        from cad_automation.integrity import SourceManifest, compute_file_sha256

        manifest_path = getattr(parsed_args, "manifest_path", None) or "source_manifest.json"
        manifest = SourceManifest(manifest_path if os.path.exists(manifest_path) else None)

        action = getattr(parsed_args, "manifest_action", None)
        if action == "register":
            dxf_path = parsed_args.dxf_path
            if not os.path.exists(dxf_path):
                print(f"Error: File not found: {dxf_path}", file=sys.stderr)
                return 1
            entry = manifest.register_file(dxf_path, description=getattr(parsed_args, "description", None))
            manifest.save(manifest_path)
            print(f"Registered {dxf_path} in manifest ({manifest_path}):\n  SHA-256: {entry.sha256}\n  Size:    {entry.file_size_bytes} bytes")
            return 0

        elif action == "verify":
            dxf_path = parsed_args.dxf_path
            if not os.path.exists(dxf_path):
                print(f"Error: File not found: {dxf_path}", file=sys.stderr)
                return 1
            expected = manifest.get_expected_sha256(dxf_path)
            if not expected:
                print(f"Error: File '{dxf_path}' not registered in manifest '{manifest_path}'", file=sys.stderr)
                return 1
            actual = compute_file_sha256(dxf_path)
            if actual == expected:
                print(f"OK: '{dxf_path}' matches manifest fingerprint:\n  SHA-256: {actual}")
                return 0
            else:
                print(f"FAIL: '{dxf_path}' fingerprint mismatch!\n  Expected: {expected}\n  Actual:   {actual}", file=sys.stderr)
                return 3

        elif action == "list":
            print(f"Manifest: {manifest_path} ({len(manifest.entries)} registered files)")
            for k, entry in sorted(manifest.entries.items()):
                print(f" - {k}: {entry.sha256} ({entry.file_size_bytes:,} bytes) - {entry.description or 'No description'}")
            return 0
        else:
            parser.print_help()
            return 0

    elif parsed_args.command == "audit-completion":
        from cad_automation.assembly.completion_audits import generate_all_completion_audits
        from cad_automation.integrity import compute_file_sha256

        dxf_path = getattr(parsed_args, "dxf_path", None)
        if not dxf_path or not os.path.exists(dxf_path):
            print(f"Error: DXF file not found at {dxf_path}", file=sys.stderr)
            return 1

        active_dxf_sha = compute_file_sha256(dxf_path)
        active_dxf_fn = os.path.basename(dxf_path)
        stem = Path(dxf_path).stem

        comp_json_path = parsed_args.completion_json_path or os.path.join(parsed_args.output_dir or "reports", f"{stem}_wall_network_completion.json")
        if not os.path.exists(comp_json_path):
            print(f"Error: completion artifact not found at {comp_json_path}", file=sys.stderr)
            return 1

        try:
            with open(comp_json_path, "r", encoding="utf-8") as f:
                comp_data = json.load(f)
        except Exception as e:
            print(f"Error reading completion artifact {comp_json_path}: {e}", file=sys.stderr)
            return 2

        # 1. Verify completion JSON source fingerprint against active DXF
        comp_sha = comp_data.get("source_sha256")
        if not comp_sha or comp_sha.strip().upper() != active_dxf_sha.strip().upper():
            print(
                f"Error: completion artifact source_sha256 '{comp_sha}' does not match "
                f"active DXF '{active_dxf_sha}'. Audit aborted.",
                file=sys.stderr,
            )
            return 2

        # 2. Verify completion artifact filename/source filename
        comp_fn = comp_data.get("filename") or comp_data.get("source_filename")
        if comp_fn and os.path.basename(comp_fn) != active_dxf_fn:
            print(
                f"Error: completion artifact filename '{comp_fn}' does not match "
                f"active DXF '{active_dxf_fn}'. Audit aborted.",
                file=sys.stderr,
            )
            return 2

        # 3. Verify calibration provenance against active DXF
        calib_sha = comp_data.get("calibration_provenance", {}).get("source_sha256")
        if not calib_sha or calib_sha.strip().upper() != active_dxf_sha.strip().upper():
            print(
                f"Error: completion calibration provenance source_sha256 '{calib_sha}' does not match "
                f"active DXF '{active_dxf_sha}'. Audit aborted.",
                file=sys.stderr,
            )
            return 2

        # 4. Verify its three dependency bindings and current artifact hashes
        deps = comp_data.get("dependency_artifacts", {})
        for dep_key in ("seed_wall_network", "opening_clusters", "opening_wall_associations"):
            if dep_key not in deps:
                print(f"Error: missing dependency artifact '{dep_key}' in completion JSON. Audit aborted.", file=sys.stderr)
                return 2
            dep_rec = deps[dep_key]
            dep_p = dep_rec.get("path")
            if not dep_p or not os.path.exists(dep_p):
                print(f"Error: dependency artifact '{dep_key}' path '{dep_p}' not found on disk. Audit aborted.", file=sys.stderr)
                return 2
            if dep_rec.get("source_sha256", "").strip().upper() != active_dxf_sha.strip().upper():
                print(f"Error: dependency '{dep_key}' source_sha256 mismatch against active DXF. Audit aborted.", file=sys.stderr)
                return 2
            actual_art_sha = compute_file_sha256(dep_p)
            if dep_rec.get("artifact_sha256", "").strip().upper() != actual_art_sha.strip().upper():
                print(f"Error: dependency '{dep_key}' artifact hash mismatch (stale artifact on disk). Audit aborted.", file=sys.stderr)
                return 2

        engine = ValidationEngine()
        parsed = engine.parser.parse_file(dxf_path)
        engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=parsed.unit_info.scale_to_mm)

        cal_prov = comp_data.get("calibration_provenance", {})
        if cal_prov:
            from cad_automation.generalization.calibration import DrawingCalibration
            parsed.calibration = DrawingCalibration.from_dict(cal_prov)

        audits = generate_all_completion_audits(
            completion_data=comp_data,
            parsed_dxf=parsed,
            completion_json_path=comp_json_path,
            output_dir=parsed_args.output_dir or "reports",
        )
        print("Generated completion audits:")
        for name, p in audits.items():
            print(f"  {name}: {p}")
        agg_path = audits.get("aggregate_synthesis_readiness_audit")
        if agg_path and os.path.exists(agg_path):
            with open(agg_path, "r", encoding="utf-8") as f:
                agg_data = json.load(f)
            from cad_automation.assembly.completion_audits import format_authoritative_readiness_label
            print(f"Aggregate Synthesis Readiness: {format_authoritative_readiness_label(agg_data)}")
        return 0

    elif parsed_args.command == "export-downstream-evidence":
        from cad_automation.reporting.downstream_evidence_report import (
            DownstreamEvidenceReportError,
            export_downstream_evidence_package,
        )

        inv_cmd = (
            f"cad_automation export-downstream-evidence "
            f"--contract-json {parsed_args.contract_json_path} "
            f"--output-dir {parsed_args.output_dir}"
        )
        if parsed_args.expected_contract_sha256:
            inv_cmd += f" --expected-contract-sha256 {parsed_args.expected_contract_sha256}"
        try:
            res = export_downstream_evidence_package(
                contract_json_path=parsed_args.contract_json_path,
                output_dir=parsed_args.output_dir,
                expected_contract_sha256=parsed_args.expected_contract_sha256,
                base_dir=parsed_args.base_dir,
                invocation_command=inv_cmd,
            )
        except DownstreamEvidenceReportError as exc:
            print(f"Error exporting downstream evidence package: {exc}", file=sys.stderr)
            return 2

        print("Exported downstream evidence package:")
        print(f"  package JSON: {res['downstream_evidence_package']} ({res['sha256']['downstream_evidence_package.json']})")
        print(f"  summary MD:   {res['summary_md']} ({res['sha256']['summary.md']})")
        print(f"  manifest:     {res['verification_manifest']} ({res['sha256']['verification_manifest.json']})")
        return 0

    elif parsed_args.command == "export-two-flank-shadow":
        from cad_automation.reporting.two_flank_aperture_shadow import (
            TwoFlankApertureShadowError,
            export_two_flank_aperture_shadow_report,
        )

        inv_cmd = (
            f"cad_automation export-two-flank-shadow "
            f"--dxf {parsed_args.dxf_path} "
            f"--expected-dxf-sha256 {parsed_args.expected_dxf_sha256} "
            f"--completion-json {parsed_args.completion_json_path} "
            f"--output-dir {parsed_args.output_dir}"
        )
        if parsed_args.shadow_comparison_json_path:
            inv_cmd += f" --shadow-comparison-json {parsed_args.shadow_comparison_json_path}"
        if parsed_args.expected_shadow_comparison_sha256:
            inv_cmd += f" --expected-shadow-comparison-sha256 {parsed_args.expected_shadow_comparison_sha256}"
        try:
            res = export_two_flank_aperture_shadow_report(
                dxf_path=parsed_args.dxf_path,
                completion_json_path=parsed_args.completion_json_path,
                output_dir=parsed_args.output_dir,
                expected_dxf_sha256=parsed_args.expected_dxf_sha256,
                shadow_comparison_json_path=parsed_args.shadow_comparison_json_path,
                expected_shadow_comparison_sha256=parsed_args.expected_shadow_comparison_sha256,
                expected_completion_sha256=parsed_args.expected_completion_sha256,
                base_dir=parsed_args.base_dir,
                invocation_command=inv_cmd,
            )
        except TwoFlankApertureShadowError as exc:
            print(f"Error exporting two-flank aperture shadow report: {exc}", file=sys.stderr)
            return 2

        s = res["summary"]
        print("Exported two-flank aperture shadow evidence:")
        print(
            f"  admitted={s['admitted_count']} "
            f"(unprotected={s['verified_unprotected_two_flank_windows_count']}, "
            f"legacy_gaps={s['legacy_protected_gap_corroborated_count']}, "
            f"excluded={s['excluded_or_review_count']})"
        )
        print(f"  report JSON:  {res['two_flank_aperture_shadow']} ({res['sha256']['two_flank_aperture_shadow.json']})")
        print(f"  summary MD:   {res['summary_md']} ({res['sha256']['summary.md']})")
        print(f"  manifest:     {res['verification_manifest']} ({res['sha256']['verification_manifest.json']})")
        return 0

    else:
        parser.print_help()
        return 0


def run_cli(args: list[str] | None = None) -> int:
    parser = create_parser()
    parsed_args = parser.parse_args(args)

    from cad_automation.integrity import (
        InitialFingerprintMismatchError,
        SourceFileModifiedError,
        SourceIntegrityError,
    )

    try:
        return _dispatch_cli(parsed_args, parser)
    except InitialFingerprintMismatchError as e:
        print(f"\n[SOURCE INTEGRITY FAILURE] Initial fingerprint mismatch:\n{e}\nFail-safe: Aborting execution without modifying any files or reports.\n", file=sys.stderr)
        return 3
    except SourceFileModifiedError as e:
        print(f"\n[SOURCE INTEGRITY FAILURE] Source file modified during processing:\n{e}\nFail-safe: Aborting execution. File mutation detected!\n", file=sys.stderr)
        return 3
    except SourceIntegrityError as e:
        print(f"\n[SOURCE INTEGRITY FAILURE] {e}\n", file=sys.stderr)
        return 3


def main():
    sys.exit(run_cli())


if __name__ == "__main__":
    main()
