"""Semantic Layer and Block Resolver for CAD entities.

Classifies raw CAD entities into architectural semantic types based on
layer names, block definitions, entity types, and configurable aliases.
"""

from enum import Enum
import re
from typing import Optional, Sequence
from pydantic import BaseModel, Field


class SemanticType(str, Enum):
    """Architectural semantic classification for CAD entities."""
    WALL = "WALL"
    DOOR = "DOOR"
    WINDOW = "WINDOW"
    COLUMN = "COLUMN"
    STAIR = "STAIR"
    DIMENSION = "DIMENSION"
    TEXT = "TEXT"
    UNKNOWN = "UNKNOWN"


class SemanticConfig(BaseModel):
    """Configurable alias patterns for semantic classification."""
    wall_aliases: list[str] = Field(
        default_factory=lambda: ["WALL", "WALLS", "A-WALL", "ARCH-WALL", "WALL_EXTERIOR", "WALL_INTERIOR", "M-WALL"]
    )
    door_aliases: list[str] = Field(
        default_factory=lambda: ["DOOR", "DOORS", "A-DOOR", "ARCH-DOOR", "DOOR_FRAME", "DOOR_SWING", "DR"]
    )
    window_aliases: list[str] = Field(
        default_factory=lambda: ["WINDOW", "WINDOWS", "A-WIND", "A-WINDOW", "ARCH-WINDOW", "GLAZING", "WIN"]
    )
    column_aliases: list[str] = Field(
        default_factory=lambda: ["COLUMN", "COLUMNS", "A-COL", "A-COLUMN", "STR-COL", "PILAR", "PILLAR"]
    )
    stair_aliases: list[str] = Field(
        default_factory=lambda: ["STAIR", "STAIRS", "A-STAIR", "A-FLOR-STRS", "ESCALIER"]
    )
    dimension_aliases: list[str] = Field(
        default_factory=lambda: ["DIM", "DIMS", "DIMENSION", "DIMENSIONS", "A-ANNO-DIMS", "COTATION"]
    )
    text_aliases: list[str] = Field(
        default_factory=lambda: ["TEXT", "TXT", "NOTE", "NOTES", "ANNOTATION", "A-ANNO-NOTE", "TEXTE"]
    )


class SemanticResolver:
    """
    Resolves raw CAD entity attributes (layer, block name, entity type)
    into standard architectural semantic types.
    """

    def __init__(self, config: Optional[SemanticConfig] = None):
        self.config = config or SemanticConfig()
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """Compile regex patterns for each semantic category for efficient matching."""
        def make_regex(aliases: Sequence[str]) -> re.Pattern:
            # Match if any alias appears as a word boundary, prefix, suffix, or delimited by [- _ / .]
            parts = [re.escape(a) for a in aliases]
            pattern = rf"(?:^|[\-_/.\s])(?:{'|'.join(parts)})(?:[\-_/.\s]|$)"
            return re.compile(pattern, re.IGNORECASE)

        self.patterns = {
            SemanticType.WALL: make_regex(self.config.wall_aliases),
            SemanticType.DOOR: make_regex(self.config.door_aliases),
            SemanticType.WINDOW: make_regex(self.config.window_aliases),
            SemanticType.COLUMN: make_regex(self.config.column_aliases),
            SemanticType.STAIR: make_regex(self.config.stair_aliases),
            SemanticType.DIMENSION: make_regex(self.config.dimension_aliases),
            SemanticType.TEXT: make_regex(self.config.text_aliases),
        }

    def resolve(
        self,
        layer: str,
        entity_type: str,
        block_name: Optional[str] = None,
    ) -> tuple[SemanticType, float]:
        """
        Resolve an entity into a SemanticType and a confidence score (0.0 to 1.0).
        
        Priority:
        1. Native CAD entity types (DIMENSION, TEXT, MTEXT) -> 1.0 confidence
        2. Block name matching (e.g. block name contains DOOR) -> 0.95 confidence
        3. Layer name matching -> 0.90 confidence
        4. Unknown -> 0.0 confidence
        """
        norm_type = entity_type.upper().strip()

        # 1. Check native CAD entity types
        if norm_type in ("DIMENSION", "LEADER", "MULTILEADER"):
            return SemanticType.DIMENSION, 1.0
        if norm_type in ("TEXT", "MTEXT"):
            return SemanticType.TEXT, 1.0

        # 2. Check block name (if entity is an INSERT or block reference)
        if block_name:
            for sem_type, pat in self.patterns.items():
                if pat.search(block_name):
                    return sem_type, 0.95

        # 3. Check layer name
        clean_layer = layer.strip()
        for sem_type, pat in self.patterns.items():
            if pat.search(clean_layer):
                return sem_type, 0.90

        # Fallback substring check on layer if regex delimited match didn't catch it
        clean_layer_upper = clean_layer.upper()
        for alias in self.config.wall_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.WALL, 0.75
        for alias in self.config.door_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.DOOR, 0.75
        for alias in self.config.window_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.WINDOW, 0.75
        for alias in self.config.column_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.COLUMN, 0.75
        for alias in self.config.stair_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.STAIR, 0.75
        for alias in self.config.dimension_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.DIMENSION, 0.75
        for alias in self.config.text_aliases:
            if alias.upper() in clean_layer_upper:
                return SemanticType.TEXT, 0.75

        return SemanticType.UNKNOWN, 0.0
