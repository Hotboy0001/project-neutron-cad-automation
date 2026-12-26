"""Tests for geometry normalization and coordinate snapping."""

import pytest
from cad_automation.config import TolerancesConfig
from cad_automation.normalization.normalizer import GeometryNormalizer
from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticType


def test_normalizer_scaling_and_preservation():
    tol = TolerancesConfig(snap_tolerance_mm=0.5)
    normalizer = GeometryNormalizer(tol)

    entity = CADEntity(
        handle="1A",
        original_layer="A-WALL",
        entity_type="LINE",
        original_coordinates=[(1.0, 2.0), (3.0, 4.0)],  # in meters
        source_filename="test.dxf",
        semantic_type=SemanticType.WALL,
    )

    # Scale 1000x (meters -> millimeters)
    normalizer.normalize_entity(entity, scale_to_mm=1000.0)

    # Check raw coordinates are untouched
    assert entity.original_coordinates == [(1.0, 2.0), (3.0, 4.0)]

    # Check normalized coordinates are in mm
    assert entity.normalized_coordinates == [(1000.0, 2000.0), (3000.0, 4000.0)]
    assert entity.normalized_geometry is not None
    assert entity.normalized_geometry.geom_type == "LineString"
    assert entity.normalized_geometry.length > 0


def test_normalizer_snapping():
    tol = TolerancesConfig(snap_tolerance_mm=0.5)
    normalizer = GeometryNormalizer(tol)

    # Point with micro jitter
    pt = normalizer.snap_coordinate(100.12, 200.41)
    # 100.12 / 0.5 = 200.24 -> round 200 -> 100.0
    # 200.41 / 0.5 = 400.82 -> round 401 -> 200.5
    assert pt == (100.0, 200.5)
