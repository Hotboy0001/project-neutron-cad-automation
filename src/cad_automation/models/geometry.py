"""CAD Entity data models preserving raw CAD metadata alongside normalized geometry."""

from dataclasses import dataclass, field
from typing import Any, Optional
import shapely.geometry.base
from cad_automation.semantic_resolver import SemanticType


@dataclass
class CADEntity:
    """
    Encapsulates raw CAD entity information alongside derived normalized geometry.
    
    Preserves all original parameters so that validation never mutates or loses
    source CAD data required by future correction engines.
    """
    # 1. Raw CAD metadata (preserved strictly intact)
    handle: str
    original_layer: str
    entity_type: str
    original_coordinates: list[tuple[float, ...]]
    source_filename: str
    block_name: Optional[str] = None
    color: Optional[int] = None
    lineweight: Optional[int] = None
    raw_attribs: dict[str, Any] = field(default_factory=dict)

    # 2. Semantic classification
    semantic_type: SemanticType = SemanticType.UNKNOWN
    semantic_confidence: float = 0.0

    # 3. Derived normalized geometry (used strictly for validation & analysis)
    # Coordinates in normalized millimetres
    normalized_geometry: Optional[shapely.geometry.base.BaseGeometry] = None
    normalized_coordinates: list[tuple[float, float]] = field(default_factory=list)

    @property
    def is_valid_geometry(self) -> bool:
        """Check whether the entity has valid normalized geometry."""
        return self.normalized_geometry is not None and not self.normalized_geometry.is_empty

    @property
    def bounds(self) -> Optional[tuple[float, float, float, float]]:
        """Bounding box (minx, miny, maxx, maxy) in normalized millimeters."""
        if self.normalized_geometry is not None:
            return self.normalized_geometry.bounds
        return None
