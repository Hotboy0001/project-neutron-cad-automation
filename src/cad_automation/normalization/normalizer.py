"""Geometry normalization and Shapely representation generation."""

import math
from typing import Sequence
import shapely.geometry as sg
from shapely.geometry.base import BaseGeometry

from cad_automation.models.geometry import CADEntity
from cad_automation.config import TolerancesConfig


class GeometryNormalizer:
    """
    Converts raw entity coordinates to normalized millimetres and constructs
    corresponding Shapely geometries for geometric analysis.
    
    Original entity metadata and raw coordinates are strictly preserved.
    """

    def __init__(self, tolerances: TolerancesConfig):
        self.tolerances = tolerances

    def snap_coordinate(self, x: float, y: float) -> tuple[float, float]:
        """Snap coordinate to tolerance grid to eliminate floating point jitter."""
        tol = self.tolerances.snap_tolerance_mm
        if tol <= 0:
            return round(x, 4), round(y, 4)
        snapped_x = round(x / tol) * tol
        snapped_y = round(y / tol) * tol
        return round(snapped_x, 4), round(snapped_y, 4)

    def normalize_entities(self, entities: Sequence[CADEntity], scale_to_mm: float) -> list[CADEntity]:
        """
        Normalize coordinates of all entities to millimetres and attach Shapely geometries.
        """
        for entity in entities:
            self.normalize_entity(entity, scale_to_mm)
        return list(entities)

    def normalize_entity(self, entity: CADEntity, scale_to_mm: float) -> None:
        """
        Normalize a single CADEntity, updating normalized_coordinates and normalized_geometry.
        """
        raw_coords = entity.original_coordinates
        if not raw_coords:
            entity.normalized_geometry = None
            entity.normalized_coordinates = []
            return

        # 1. Scale coordinates to millimetres
        scaled_coords: list[tuple[float, float]] = [
            (pt[0] * scale_to_mm, pt[1] * scale_to_mm) for pt in raw_coords
        ]

        # 2. Snap coordinates within tolerance
        snapped_coords: list[tuple[float, float]] = [
            self.snap_coordinate(pt[0], pt[1]) for pt in scaled_coords
        ]
        entity.normalized_coordinates = snapped_coords

        # 3. Build Shapely geometry according to entity type
        entity.normalized_geometry = self._build_shapely_geometry(entity, scale_to_mm)

    def _build_shapely_geometry(self, entity: CADEntity, scale_to_mm: float) -> BaseGeometry:
        dxftype = entity.entity_type
        coords = entity.normalized_coordinates

        if dxftype == "LINE":
            if len(coords) >= 2:
                # If both endpoints snapped to exact same point (zero length)
                if coords[0] == coords[1]:
                    return sg.Point(coords[0])
                return sg.LineString([coords[0], coords[1]])
            return sg.Point(coords[0]) if coords else sg.GeometryCollection()

        elif dxftype in ("LWPOLYLINE", "POLYLINE"):
            if len(coords) < 2:
                return sg.Point(coords[0]) if coords else sg.GeometryCollection()

            # Remove consecutive duplicate points caused by snapping
            dedup_coords = [coords[0]]
            for pt in coords[1:]:
                if pt != dedup_coords[-1]:
                    dedup_coords.append(pt)

            if len(dedup_coords) == 1:
                return sg.Point(dedup_coords[0])

            is_closed = entity.raw_attribs.get("is_closed", False)
            if is_closed and len(dedup_coords) >= 3:
                # Close the loop if not explicitly closed in points
                if dedup_coords[0] != dedup_coords[-1]:
                    dedup_coords.append(dedup_coords[0])
                return sg.LineString(dedup_coords)
            return sg.LineString(dedup_coords)

        elif dxftype == "ARC":
            center = coords[0]
            radius = entity.raw_attribs.get("radius", 0.0) * scale_to_mm
            start_ang = math.radians(entity.raw_attribs.get("start_angle", 0.0))
            end_ang = math.radians(entity.raw_attribs.get("end_angle", 360.0))
            if end_ang < start_ang:
                end_ang += 2 * math.pi

            steps = 16
            arc_pts = []
            for i in range(steps + 1):
                ang = start_ang + (end_ang - start_ang) * (i / steps)
                arc_pts.append(self.snap_coordinate(
                    center[0] + radius * math.cos(ang),
                    center[1] + radius * math.sin(ang),
                ))
            return sg.LineString(arc_pts)

        elif dxftype == "CIRCLE":
            center = coords[0]
            radius = entity.raw_attribs.get("radius", 0.0) * scale_to_mm
            # Approximate circle boundary
            steps = 32
            pts = []
            for i in range(steps):
                ang = 2 * math.pi * (i / steps)
                pts.append(self.snap_coordinate(
                    center[0] + radius * math.cos(ang),
                    center[1] + radius * math.sin(ang),
                ))
            pts.append(pts[0])
            return sg.LineString(pts)

        elif dxftype in ("INSERT", "POINT", "TEXT", "MTEXT"):
            return sg.Point(coords[0])

        # Default fallback
        if len(coords) == 1:
            return sg.Point(coords[0])
        elif len(coords) >= 2:
            return sg.LineString(coords)
        return sg.GeometryCollection()
