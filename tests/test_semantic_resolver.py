"""Tests for semantic layer and block resolver."""

import pytest
from cad_automation.semantic_resolver import SemanticResolver, SemanticType, SemanticConfig


def test_resolve_by_layer_name():
    resolver = SemanticResolver()

    assert resolver.resolve("A-WALL", "LINE")[0] == SemanticType.WALL
    assert resolver.resolve("WALLS", "LWPOLYLINE")[0] == SemanticType.WALL
    assert resolver.resolve("ARCH-WALL-EXTR", "LINE")[0] == SemanticType.WALL

    assert resolver.resolve("A-DOOR", "INSERT")[0] == SemanticType.DOOR
    assert resolver.resolve("DOORS", "LINE")[0] == SemanticType.DOOR

    assert resolver.resolve("A-WIND", "LINE")[0] == SemanticType.WINDOW
    assert resolver.resolve("WINDOWS_GLAZING", "POLYLINE")[0] == SemanticType.WINDOW

    assert resolver.resolve("A-COL", "LINE")[0] == SemanticType.COLUMN
    assert resolver.resolve("A-STAIR", "LINE")[0] == SemanticType.STAIR


def test_resolve_by_entity_type():
    resolver = SemanticResolver()
    # Native CAD entities
    assert resolver.resolve("0", "DIMENSION")[0] == SemanticType.DIMENSION
    assert resolver.resolve("0", "TEXT")[0] == SemanticType.TEXT
    assert resolver.resolve("0", "MTEXT")[0] == SemanticType.TEXT


def test_resolve_by_block_name():
    resolver = SemanticResolver()
    sem_type, conf = resolver.resolve(layer="0", entity_type="INSERT", block_name="DOOR_SWING_36")
    assert sem_type == SemanticType.DOOR
    assert conf >= 0.90


def test_resolve_unknown():
    resolver = SemanticResolver()
    sem_type, conf = resolver.resolve(layer="LAYER_123_MISC", entity_type="LINE")
    assert sem_type == SemanticType.UNKNOWN
    assert conf == 0.0


def test_custom_aliases():
    config = SemanticConfig(wall_aliases=["MUR", "PAROI"])
    resolver = SemanticResolver(config)
    assert resolver.resolve("MUR_PORTEUR", "LINE")[0] == SemanticType.WALL
    # Default aliases replaced
    assert resolver.resolve("A-WALL", "LINE")[0] == SemanticType.UNKNOWN
