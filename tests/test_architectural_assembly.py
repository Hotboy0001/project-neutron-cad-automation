"""Tests for Architectural-Object models, primitive provenance, and AssemblyContext."""

import json
import pytest

from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticType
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


def test_deterministic_object_ids():
    """Verify that object IDs are deterministic, order-independent, and reproducible."""
    handles_1 = ["3A", "4B", "5C"]
    handles_2 = ["5C", "3A", "4B"]  # Different order

    id_1 = generate_deterministic_object_id(
        ArchitecturalObjectType.WALL, handles_1, AssemblyMethod.CONNECTED_COMPONENT
    )
    id_2 = generate_deterministic_object_id(
        ArchitecturalObjectType.WALL, handles_2, AssemblyMethod.CONNECTED_COMPONENT
    )

    # Must be strictly identical regardless of input order
    assert id_1 == id_2
    assert id_1.startswith("OBJ-WALL-CONN-")
    assert len(id_1.split("-")[-1]) == 8

    # Changing assembly method or type changes the ID deterministically
    id_diff_method = generate_deterministic_object_id(
        ArchitecturalObjectType.WALL, handles_1, AssemblyMethod.BLOCK_INSTANCE
    )
    assert id_diff_method != id_1
    assert id_diff_method.startswith("OBJ-WALL-BLK-")

    id_diff_type = generate_deterministic_object_id(
        ArchitecturalObjectType.DOOR, handles_1, AssemblyMethod.CONNECTED_COMPONENT
    )
    assert id_diff_type != id_1
    assert id_diff_type.startswith("OBJ-DOOR-CONN-")


def test_complete_primitive_provenance():
    """Verify creation and field completeness of PrimitiveProvenance from CADEntity."""
    entity = CADEntity(
        handle="10F",
        original_layer="A-DOOR",
        entity_type="ARC",
        original_coordinates=[(100.0, 200.0)],
        source_filename="floorplan.dxf",
        block_name="DOOR_SWING_900",
        semantic_type=SemanticType.DOOR,
        semantic_confidence=0.95,
        raw_attribs={"owner_handle": "BLOCK_DEF_01"},
    )

    prov = PrimitiveProvenance.from_cad_entity(entity)

    assert prov.handle == "10F"
    assert prov.entity_type == "ARC"
    assert prov.source_layer == "A-DOOR"
    assert prov.block_name == "DOOR_SWING_900"
    assert prov.insertion_context == "BLOCK_DEF_01"
    assert prov.primitive_semantic_type == "DOOR"
    assert prov.classification_confidence == 0.95


def test_architectural_object_serialization_deserialization():
    """Verify JSON serialization and deserialization of base ArchitecturalObject."""
    p1 = PrimitiveProvenance(
        handle="1A",
        entity_type="LINE",
        source_layer="A-WALL",
        primitive_semantic_type="WALL",
        classification_confidence=0.9,
    )
    p2 = PrimitiveProvenance(
        handle="1B",
        entity_type="LINE",
        source_layer="A-WALL",
        primitive_semantic_type="WALL",
        classification_confidence=0.9,
    )

    obj = ArchitecturalObject.create(
        object_type=ArchitecturalObjectType.WALL,
        primitives=[p1, p2],
        assembly_method=AssemblyMethod.CONNECTED_COMPONENT,
        classification_confidence=0.95,
        bounding_box=(0.0, 0.0, 2000.0, 150.0),
        geometry_wkt="LINESTRING(0 0, 2000 0)",
        metadata={"project": "Phase 1.5B"},
        diagnostics=["Assembled from 2 collinear wall faces"],
    )

    assert obj.primitive_handles == ["1A", "1B"]
    assert obj.source_layers == ["A-WALL"]
    assert obj.source_dxf_types == ["LINE"]

    # Serialize to JSON and parse back
    json_str = obj.model_dump_json()
    loaded = ArchitecturalObject.model_validate_json(json_str)

    assert loaded.id == obj.id
    assert loaded.object_type == ArchitecturalObjectType.WALL
    assert len(loaded.primitives) == 2
    assert loaded.primitives[0].handle == "1A"
    assert loaded.bounding_box == (0.0, 0.0, 2000.0, 150.0)
    assert loaded.geometry_wkt == "LINESTRING(0 0, 2000 0)"
    assert loaded.diagnostics == ["Assembled from 2 collinear wall faces"]


def test_specialized_wall_assembly_and_geometry():
    """Verify WallAssembly specialization and optional geometry fields."""
    p1 = PrimitiveProvenance(
        handle="W1",
        entity_type="LINE",
        source_layer="A-WALL",
        primitive_semantic_type="WALL",
        classification_confidence=1.0,
    )
    p2 = PrimitiveProvenance(
        handle="W2",
        entity_type="LINE",
        source_layer="A-WALL",
        primitive_semantic_type="WALL",
        classification_confidence=1.0,
    )

    wall = WallAssembly.create(
        object_type=ArchitecturalObjectType.WALL,
        primitives=[p1, p2],
        assembly_method=AssemblyMethod.GEOMETRIC_INFERENCE,
        wall_centerline_wkt="LINESTRING(0 75, 4000 75)",
        wall_faces_wkt=["LINESTRING(0 0, 4000 0)", "LINESTRING(0 150, 4000 150)"],
        thickness_mm=150.0,
        length_mm=4000.0,
        is_exterior=True,
    )

    assert isinstance(wall, WallAssembly)
    assert wall.object_type == ArchitecturalObjectType.WALL
    assert wall.thickness_mm == 150.0
    assert wall.length_mm == 4000.0
    assert wall.is_exterior is True
    assert wall.wall_centerline_wkt == "LINESTRING(0 75, 4000 75)"
    assert len(wall.wall_faces_wkt) == 2

    # Roundtrip serialization
    json_str = wall.model_dump_json()
    loaded = WallAssembly.model_validate_json(json_str)
    assert loaded.thickness_mm == 150.0
    assert loaded.is_exterior is True


def test_specialized_architectural_opening():
    """Verify ArchitecturalOpening specialization for door and window."""
    door_prov = [
        PrimitiveProvenance(
            handle=f"D{i}",
            entity_type="LINE" if i < 3 else "ARC",
            source_layer="DOORS",
            primitive_semantic_type="DOOR",
            classification_confidence=0.95,
        )
        for i in range(4)
    ]

    door = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.DOOR,
        primitives=door_prov,
        assembly_method=AssemblyMethod.BLOCK_INSTANCE,
        opening_type=OpeningType.DOOR,
        host_wall_id="OBJ-WALL-GEOM-12345678",
        width_mm=900.0,
        orientation_deg=90.0,
        opening_center=(2500.0, 1000.0),
    )

    assert isinstance(door, ArchitecturalOpening)
    assert door.opening_type == OpeningType.DOOR
    assert door.host_wall_id == "OBJ-WALL-GEOM-12345678"
    assert door.width_mm == 900.0
    assert door.orientation_deg == 90.0
    assert door.opening_center == (2500.0, 1000.0)

    # Window instance
    window_prov = [
        PrimitiveProvenance(
            handle="WIN1",
            entity_type="LINE",
            source_layer="WINDOWS",
            primitive_semantic_type="WINDOW",
            classification_confidence=0.9,
        )
    ]
    window = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.WINDOW,
        primitives=window_prov,
        assembly_method=AssemblyMethod.CONNECTED_COMPONENT,
        opening_type=OpeningType.WINDOW,
        width_mm=1200.0,
    )
    assert window.opening_type == OpeningType.WINDOW
    assert window.host_wall_id is None


def test_assembly_context_traceability_and_reverse_lookup():
    """Verify bidirectional traceability in AssemblyContext."""
    ctx = AssemblyContext()

    p_w1 = PrimitiveProvenance(handle="W1", entity_type="LINE", source_layer="WALL", primitive_semantic_type="WALL", classification_confidence=1.0)
    p_w2 = PrimitiveProvenance(handle="W2", entity_type="LINE", source_layer="WALL", primitive_semantic_type="WALL", classification_confidence=1.0)
    wall = WallAssembly.create(
        object_type=ArchitecturalObjectType.WALL,
        primitives=[p_w1, p_w2],
        assembly_method=AssemblyMethod.CONNECTED_COMPONENT,
    )

    p_d1 = PrimitiveProvenance(handle="D1", entity_type="ARC", source_layer="DOOR", primitive_semantic_type="DOOR", classification_confidence=1.0)
    door = ArchitecturalOpening.create(
        object_type=ArchitecturalObjectType.DOOR,
        primitives=[p_d1],
        assembly_method=AssemblyMethod.BLOCK_INSTANCE,
        opening_type=OpeningType.DOOR,
    )

    ctx.add_object(wall)
    ctx.add_object(door)

    assert ctx.object_count == 2
    assert len(ctx.walls) == 1
    assert len(ctx.openings) == 1

    # Reverse lookup from primitive handle to containing object
    obj_for_w1 = ctx.get_object_for_primitive("W1")
    assert obj_for_w1 is not None
    assert obj_for_w1.id == wall.id

    obj_for_d1 = ctx.get_object_for_primitive("D1")
    assert obj_for_d1 is not None
    assert obj_for_d1.id == door.id

    # Non-existent handle
    assert ctx.get_object_for_primitive("UNKNOWN_HANDLE") is None
    assert ctx.contains_primitive("W2") is True
    assert ctx.contains_primitive("NONEXISTENT") is False


def test_duplicate_primitive_membership_detection():
    """Verify detection and rejection of duplicate primitive membership across objects."""
    ctx = AssemblyContext()

    shared_prov = PrimitiveProvenance(
        handle="SHARED_1",
        entity_type="LINE",
        source_layer="A-WALL",
        primitive_semantic_type="WALL",
        classification_confidence=1.0,
    )

    obj_a = ArchitecturalObject.create(
        object_type=ArchitecturalObjectType.WALL,
        primitives=[shared_prov],
        assembly_method=AssemblyMethod.CONNECTED_COMPONENT,
    )
    ctx.add_object(obj_a)

    obj_b = ArchitecturalObject.create(
        object_type=ArchitecturalObjectType.DOOR,
        primitives=[shared_prov],  # Tries to claim SHARED_1 again
        assembly_method=AssemblyMethod.BLOCK_INSTANCE,
    )

    # Strict mode should raise DuplicatePrimitiveMembershipError
    with pytest.raises(DuplicatePrimitiveMembershipError) as exc_info:
        ctx.add_object(obj_b, reject_duplicates=True)
    assert exc_info.value.handle == "SHARED_1"
    assert exc_info.value.existing_obj_id == obj_a.id
    assert exc_info.value.conflicting_obj_id == obj_b.id

    # Non-strict mode records conflict in context
    ctx_tolerant = AssemblyContext()
    ctx_tolerant.add_object(obj_a)
    ctx_tolerant.add_object(obj_b, reject_duplicates=False)
    assert len(ctx_tolerant.conflicts) == 1
    assert ctx_tolerant.conflicts[0]["handle"] == "SHARED_1"


def test_empty_assembly_context_compatibility():
    """Verify graceful behavior when querying an empty AssemblyContext."""
    ctx = AssemblyContext()

    assert ctx.object_count == 0
    assert ctx.all_objects == []
    assert ctx.walls == []
    assert ctx.openings == []
    assert ctx.conflicts == []
    assert ctx.get_object_by_id("ANY_ID") is None
    assert ctx.get_object_for_primitive("ANY_HANDLE") is None
    assert ctx.contains_primitive("ANY_HANDLE") is False
