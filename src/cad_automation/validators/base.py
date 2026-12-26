"""Base validator class and validation context."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Sequence

from cad_automation.models.geometry import CADEntity
from cad_automation.models.issue import ValidationIssue
from cad_automation.parser.dxf_parser import ParsedDXF
from cad_automation.config import ValidationConfig
from cad_automation.semantic_resolver import SemanticType


@dataclass
class ValidationContext:
    """Holds parsed entities, drawing metadata, and configuration for validators."""
    parsed_dxf: ParsedDXF
    config: ValidationConfig
    
    # Cached subsets
    _walls: list[CADEntity] = field(default_factory=list)
    _doors: list[CADEntity] = field(default_factory=list)
    _windows: list[CADEntity] = field(default_factory=list)
    _openings: list[CADEntity] = field(default_factory=list)

    def __post_init__(self):
        for e in self.parsed_dxf.entities:
            if e.semantic_type == SemanticType.WALL:
                self._walls.append(e)
            elif e.semantic_type == SemanticType.DOOR:
                self._doors.append(e)
                self._openings.append(e)
            elif e.semantic_type == SemanticType.WINDOW:
                self._windows.append(e)
                self._openings.append(e)

    @property
    def all_entities(self) -> Sequence[CADEntity]:
        return self.parsed_dxf.entities

    @property
    def wall_entities(self) -> list[CADEntity]:
        return self._walls

    @property
    def door_entities(self) -> list[CADEntity]:
        return self._doors

    @property
    def window_entities(self) -> list[CADEntity]:
        return self._windows

    @property
    def opening_entities(self) -> list[CADEntity]:
        return self._openings


class BaseValidator(ABC):
    """Abstract base class for all CAD validation rules."""

    @abstractmethod
    def validate(self, context: ValidationContext) -> list[ValidationIssue]:
        """Execute validation checks and return detected issues."""
        pass
