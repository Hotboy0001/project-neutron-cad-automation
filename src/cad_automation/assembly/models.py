"""Architectural-Object Models with Primitive Provenance.

Provides the foundational data model for Phase 1.5, representing higher-level
architectural entities (walls, openings, etc.) assembled from raw CAD primitives
while strictly preserving two-way provenance and deterministic identifiers.
"""

from enum import Enum
import hashlib
from typing import Any, Optional, Sequence
from pydantic import BaseModel, Field, model_validator

from cad_automation.models.geometry import CADEntity


class ArchitecturalObjectType(str, Enum):
    """Architectural classification for assembled objects."""
    WALL = "WALL"
    DOOR = "DOOR"
    WINDOW = "WINDOW"
    COLUMN = "COLUMN"
    STAIR = "STAIR"
    UNKNOWN = "UNKNOWN"


class AssemblyMethod(str, Enum):
    """Method used to cluster or infer the architectural object."""
    BLOCK_INSTANCE = "BLOCK_INSTANCE"
    CONNECTED_COMPONENT = "CONNECTED_COMPONENT"
    GEOMETRIC_INFERENCE = "GEOMETRIC_INFERENCE"
    MANUAL = "MANUAL"
    UNASSEMBLED = "UNASSEMBLED"


class OpeningType(str, Enum):
    """Sub-type for architectural openings."""
    DOOR = "DOOR"
    WINDOW = "WINDOW"


def generate_deterministic_object_id(
    object_type: ArchitecturalObjectType,
    primitive_handles: Sequence[str],
    assembly_method: AssemblyMethod,
    prefix: str = "OBJ",
) -> str:
    """
    Generate a deterministic, reproducible object ID from stable architectural data.
    
    Formula: {prefix}-{TYPE}-{METHOD_CODE}-{HASH8}
    Example: OBJ-WALL-CONN-4A8F12C9
    """
    sorted_handles = sorted(str(h).strip().upper() for h in primitive_handles)
    hash_payload = f"{object_type.value}|{assembly_method.value}|{','.join(sorted_handles)}"
    digest = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()[:8].upper()

    method_codes = {
        AssemblyMethod.BLOCK_INSTANCE: "BLK",
        AssemblyMethod.CONNECTED_COMPONENT: "CONN",
        AssemblyMethod.GEOMETRIC_INFERENCE: "GEOM",
        AssemblyMethod.MANUAL: "MAN",
        AssemblyMethod.UNASSEMBLED: "UNAS",
    }
    method_code = method_codes.get(assembly_method, "ASM")
    return f"{prefix}-{object_type.value}-{method_code}-{digest}"


class PrimitiveProvenance(BaseModel):
    """
    Detailed provenance record linking an assembled object back to its raw CAD primitive.
    """
    handle: str = Field(..., description="Original DXF entity handle")
    entity_type: str = Field(..., description="DXF entity type (LINE, ARC, etc.)")
    source_layer: str = Field(..., description="Original DXF layer name")
    block_name: Optional[str] = Field(default=None, description="Block definition name if INSERT or within block")
    insertion_context: Optional[str] = Field(default=None, description="Owner handle or block record context")
    primitive_semantic_type: str = Field(..., description="Raw semantic classification from SemanticResolver")
    classification_confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence of primitive classification")

    @classmethod
    def from_cad_entity(cls, entity: CADEntity) -> "PrimitiveProvenance":
        """Factory method constructing provenance from an existing CADEntity."""
        return cls(
            handle=entity.handle,
            entity_type=entity.entity_type,
            source_layer=entity.original_layer,
            block_name=entity.block_name,
            insertion_context=entity.raw_attribs.get("owner_handle") or entity.raw_attribs.get("block_record"),
            primitive_semantic_type=entity.semantic_type.value,
            classification_confidence=entity.semantic_confidence,
        )


class ArchitecturalObject(BaseModel):
    """
    Base model for higher-level architectural constructs composed of one or more CAD primitives.
    """
    id: str = Field(..., description="Deterministic, reproducible object ID")
    object_type: ArchitecturalObjectType = Field(..., description="Architectural category")
    primitives: list[PrimitiveProvenance] = Field(default_factory=list, description="Contributing primitive references")
    source_layers: list[str] = Field(default_factory=list, description="Unique source layers of contributing primitives")
    source_dxf_types: list[str] = Field(default_factory=list, description="Unique DXF entity types")
    assembly_method: AssemblyMethod = Field(..., description="Assembly technique used to group primitives")
    classification_confidence: float = Field(..., ge=0.0, le=1.0, description="Overall object classification confidence")
    bounding_box: Optional[tuple[float, float, float, float]] = Field(default=None, description="BBox (minx, miny, maxx, maxy)")
    geometry_wkt: Optional[str] = Field(default=None, description="Optional WKT geometry representation")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Arbitrary domain metadata")
    diagnostics: list[str] = Field(default_factory=list, description="Assembly diagnostics explaining how object was grouped")

    @property
    def primitive_handles(self) -> list[str]:
        """Convenience property listing all contributing entity handles."""
        return [p.handle for p in self.primitives]

    @classmethod
    def create(
        cls,
        object_type: ArchitecturalObjectType,
        primitives: Sequence[PrimitiveProvenance],
        assembly_method: AssemblyMethod,
        classification_confidence: float = 1.0,
        bounding_box: Optional[tuple[float, float, float, float]] = None,
        geometry_wkt: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        diagnostics: Optional[list[str]] = None,
        **kwargs: Any,
    ) -> "ArchitecturalObject":
        """Factory generating deterministic ID and aggregated layer/type summaries."""
        handles = [p.handle for p in primitives]
        obj_id = generate_deterministic_object_id(object_type, handles, assembly_method)
        layers = sorted(list({p.source_layer for p in primitives}))
        types = sorted(list({p.entity_type for p in primitives}))

        return cls(
            id=obj_id,
            object_type=object_type,
            primitives=list(primitives),
            source_layers=layers,
            source_dxf_types=types,
            assembly_method=assembly_method,
            classification_confidence=classification_confidence,
            bounding_box=bounding_box,
            geometry_wkt=geometry_wkt,
            metadata=metadata or {},
            diagnostics=diagnostics or [],
            **kwargs,
        )


class WallAssembly(ArchitecturalObject):
    """
    Assembled wall construct representing a physical wall segment.
    """
    object_type: ArchitecturalObjectType = Field(default=ArchitecturalObjectType.WALL)
    wall_centerline_wkt: Optional[str] = Field(default=None, description="WKT of reconstructed wall centerline LineString")
    wall_faces_wkt: list[str] = Field(default_factory=list, description="WKT of reconstructed parallel wall faces")
    thickness_mm: Optional[float] = Field(default=None, description="Reconstructed wall thickness in mm")
    length_mm: Optional[float] = Field(default=None, description="Total reconstructed wall length in mm")
    is_exterior: Optional[bool] = Field(default=None, description="Whether wall is inferred as building envelope")


class ArchitecturalOpening(ArchitecturalObject):
    """
    Assembled door or window opening construct.
    """
    opening_type: OpeningType = Field(..., description="Opening classification: DOOR or WINDOW")
    host_wall_id: Optional[str] = Field(default=None, description="Deterministic ID of host WallAssembly (null unless confirmed)")
    provisional_host_wall_id: Optional[str] = Field(default=None, description="Provisional host wall ID from weak context")
    is_provisional_host: bool = Field(default=False, description="Whether host association is provisional")
    width_mm: Optional[float] = Field(default=None, description="Clear opening / aperture width in mm")
    frame_depth_mm: Optional[float] = Field(default=None, description="Estimated frame or reveal depth in mm")
    orientation_deg: Optional[float] = Field(default=None, description="Opening orientation angle in degrees (0-360)")
    opening_center: Optional[tuple[float, float]] = Field(default=None, description="Center coordinate (x, y) in mm")
    swing_wkt: Optional[str] = Field(default=None, description="WKT geometry of door swing arc(s) if present")
    hinge_points: list[tuple[float, float]] = Field(default_factory=list, description="Hinge coordinates (x, y) in mm")
    leaf_count: Optional[int] = Field(default=None, description="Number of door leaves (1=single, 2=double, etc.)")
    assembly_confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence of opening clustering assembly")
    confidence_band: str = Field(default="HIGH", description="Confidence tier: HIGH, MEDIUM, LOW, REVIEW")
    uncertainty_reasons: list[str] = Field(default_factory=list, description="List of reasons for uncertainty if any")
    frame_envelope_wkt: Optional[str] = Field(default=None, description="WKT geometry of frame/jamb envelope")
    aperture_segment_wkt: Optional[str] = Field(default=None, description="WKT LineString of clear opening / threshold segment")
    swing_envelope_wkt: Optional[str] = Field(default=None, description="WKT geometry of swing trajectory envelope")
    swing_radius_mm: Optional[float] = Field(default=None, description="Door leaf swing radius in mm")
    arc_group_count: int = Field(default=0, description="Number of distinct continuous leaf swing trajectories")
    raw_arc_count: int = Field(default=0, description="Number of raw arc entities")
    panel_count: int = Field(default=1, description="Number of window panels")
    has_explicit_outer_frame: bool = Field(default=False, description="Whether explicit perpendicular jamb/frame return lines exist")
    inter_panel_gap_mm: Optional[float] = Field(default=None, description="Gap in mm between adjacent window panels if grouped")
    double_leaf_evidence: Optional[str] = Field(default=None, description="Justification evidence for double-leaf interpretation")
    reasons_for_rejecting_double_leaf: list[str] = Field(default_factory=list, description="Reasons for rejecting double-leaf interpretation")
    geometry_invariant_failures: list[str] = Field(default_factory=list, description="List of geometric invariant failure descriptions")
    collision_audit_status: Optional[str] = Field(default=None, description="Collision audit outcome: NO_CONFLICT, REVIEW_REQUIRED, VALID_ADJACENT_DOORS, MERGED_COMPOUND_GEOMETRY")
    collision_details: list[dict[str, Any]] = Field(default_factory=list, description="Cross-assembly collision partner details")
    window_narrow_classification: Optional[str] = Field(default=None, description="Narrow window classification")


class UnassignedPrimitiveDiagnostic(BaseModel):
    """Detailed spatial and architectural diagnostic for an unassigned opening primitive."""
    handle: str = Field(..., description="Entity handle")
    entity_type: str = Field(..., description="DXF entity type")
    source_layer: str = Field(..., description="Source layer name")
    length_mm: Optional[float] = Field(default=None, description="Segment length in mm")
    coordinates: list[tuple[float, float]] = Field(default_factory=list, description="Geometry coordinates")
    nearest_assembly_id: Optional[str] = Field(default=None, description="ID of nearest opening assembly")
    distance_to_nearest_assembly_mm: Optional[float] = Field(default=None, description="Distance to nearest assembly in mm")
    orientation_deg: Optional[float] = Field(default=None, description="Orientation angle in degrees")
    orientation_diff_deg: Optional[float] = Field(default=None, description="Angle difference to nearest assembly threshold axis")
    best_membership_score: Optional[float] = Field(default=None, description="Best candidate membership score")
    rejection_reason: str = Field(..., description="Explicit reason why primitive was rejected from assembly")
    classification_category: str = Field(..., description="Categorization: WALL_REVEAL_TICK, FRAME_DETAIL, ANNOTATION, UNRESOLVED_COMPONENT")



class DuplicatePrimitiveMembershipError(ValueError):
    """Raised when a single CAD primitive is claimed by multiple conflicting architectural objects."""
    def __init__(self, handle: str, existing_obj_id: str, conflicting_obj_id: str):
        super().__init__(
            f"Primitive handle '{handle}' is already a member of object '{existing_obj_id}'; "
            f"cannot add to conflicting object '{conflicting_obj_id}'."
        )
        self.handle = handle
        self.existing_obj_id = existing_obj_id
        self.conflicting_obj_id = conflicting_obj_id


class AssemblyContext:
    """
    Container maintaining assembled architectural objects and bidirectional primitive lookups.
    """

    def __init__(self):
        self._objects: dict[str, ArchitecturalObject] = {}
        self._primitive_to_object: dict[str, str] = {}
        self._membership_conflicts: list[dict[str, str]] = []

    @property
    def object_count(self) -> int:
        return len(self._objects)

    @property
    def all_objects(self) -> list[ArchitecturalObject]:
        return list(self._objects.values())

    @property
    def walls(self) -> list[WallAssembly]:
        return [obj for obj in self._objects.values() if isinstance(obj, WallAssembly)]

    @property
    def openings(self) -> list[ArchitecturalOpening]:
        return [obj for obj in self._objects.values() if isinstance(obj, ArchitecturalOpening)]

    @property
    def conflicts(self) -> list[dict[str, str]]:
        return list(self._membership_conflicts)

    def add_object(self, obj: ArchitecturalObject, reject_duplicates: bool = True) -> None:
        """
        Register an architectural object and build reverse primitive lookups.
        
        If reject_duplicates is True, raises DuplicatePrimitiveMembershipError upon collision.
        Otherwise, records the collision in diagnostics and conflicts.
        """
        for p in obj.primitives:
            existing_obj_id = self._primitive_to_object.get(p.handle)
            if existing_obj_id is not None and existing_obj_id != obj.id:
                if reject_duplicates:
                    raise DuplicatePrimitiveMembershipError(p.handle, existing_obj_id, obj.id)
                else:
                    self._membership_conflicts.append({
                        "handle": p.handle,
                        "existing_object_id": existing_obj_id,
                        "conflicting_object_id": obj.id,
                    })

        self._objects[obj.id] = obj
        for p in obj.primitives:
            self._primitive_to_object[p.handle] = obj.id

    def get_object_by_id(self, object_id: str) -> Optional[ArchitecturalObject]:
        """Retrieve an object by its deterministic ID."""
        return self._objects.get(object_id)

    def get_object_for_primitive(self, handle: str) -> Optional[ArchitecturalObject]:
        """Reverse lookup: find the architectural object that contains the given primitive handle."""
        obj_id = self._primitive_to_object.get(handle)
        if obj_id:
            return self._objects.get(obj_id)
        return None

    def contains_primitive(self, handle: str) -> bool:
        """Check whether a primitive handle is registered to any architectural object."""
        return handle in self._primitive_to_object
