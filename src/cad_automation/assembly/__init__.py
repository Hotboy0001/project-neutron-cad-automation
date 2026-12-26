"""Architectural object assembly package with primitive provenance."""

from cad_automation.assembly.models import (
    ArchitecturalObjectType,
    AssemblyMethod,
    OpeningType,
    PrimitiveProvenance,
    ArchitecturalObject,
    WallAssembly,
    ArchitecturalOpening,
    AssemblyContext,
    DuplicatePrimitiveMembershipError,
    generate_deterministic_object_id,
)
from cad_automation.assembly.wall_candidate import (
    ThicknessCluster,
    WallCandidate,
    WallCandidateDiagnosticResult,
    WallCandidateDiscovery,
    WallCandidateVisualizer,
)
from cad_automation.assembly.wall_network import (
    WallNodeType,
    WallTopologyNode,
    ProvisionalOpeningGap,
    AcceptedExtensionRecord,
    DemotedCandidateRecord,
    WallNetworkResult,
    WallNetworkReconstructor,
    WallNetworkVisualizer,
    format_thickness_key,
)
from cad_automation.assembly.opening_clustering import (
    OpeningDiagnosticMetrics,
    OpeningDiagnosticResult,
    OpeningClusterer,
    OpeningVisualizer,
)

__all__ = [
    "ArchitecturalObjectType",
    "AssemblyMethod",
    "OpeningType",
    "PrimitiveProvenance",
    "ArchitecturalObject",
    "WallAssembly",
    "ArchitecturalOpening",
    "AssemblyContext",
    "DuplicatePrimitiveMembershipError",
    "generate_deterministic_object_id",
    "ThicknessCluster",
    "WallCandidate",
    "WallCandidateDiagnosticResult",
    "WallCandidateDiscovery",
    "WallCandidateVisualizer",
    "WallNodeType",
    "WallTopologyNode",
    "ProvisionalOpeningGap",
    "AcceptedExtensionRecord",
    "DemotedCandidateRecord",
    "WallNetworkResult",
    "WallNetworkReconstructor",
    "WallNetworkVisualizer",
    "format_thickness_key",
    "OpeningDiagnosticMetrics",
    "OpeningDiagnosticResult",
    "OpeningClusterer",
    "OpeningVisualizer",
]
