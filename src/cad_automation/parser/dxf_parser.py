"""DXF Parsing module using ezdxf.

Extracts CAD entities (LINE, LWPOLYLINE, POLYLINE, ARC, CIRCLE, INSERT, etc.)
preserving raw DXF handles, layers, types, coordinates, and metadata.
"""

from dataclasses import dataclass, field
import os
from typing import Any, Optional
import ezdxf
from ezdxf.document import Drawing

from cad_automation.models.geometry import CADEntity
from cad_automation.semantic_resolver import SemanticResolver, SemanticType
from cad_automation.units import UnitInfo, resolve_drawing_units, DrawingUnit


@dataclass
class ParsedDXF:
    """Result of DXF parsing, containing raw CAD entities and metadata."""
    filename: str
    dxf_version: str
    unit_info: UnitInfo
    entities: list[CADEntity] = field(default_factory=list)
    layers: list[str] = field(default_factory=list)
    raw_doc: Optional[Drawing] = None  # Preserved strictly in-memory without modification


class DXFParser:
    """Parses DXF files into clean, raw CADEntity models without modifying source files."""

    def __init__(self, semantic_resolver: Optional[SemanticResolver] = None, default_unit: DrawingUnit = DrawingUnit.MILLIMETERS):
        self.semantic_resolver = semantic_resolver or SemanticResolver()
        self.default_unit = default_unit

    def parse_file(self, file_path: str) -> ParsedDXF:
        """
        Open and parse a DXF file.
        
        Preserves original CAD metadata for every entity.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DXF file not found: {file_path}")

        doc = ezdxf.readfile(file_path)
        return self.parse_document(doc, filename=os.path.basename(file_path))

    def parse_document(self, doc: Drawing, filename: str = "memory.dxf") -> ParsedDXF:
        """Parse an in-memory ezdxf Drawing object."""
        dxf_version = doc.dxfversion

        # Extract $INSUNITS
        insunits_raw: Optional[int] = None
        try:
            insunits_raw = doc.header.get("$INSUNITS", None)
        except Exception:
            pass

        unit_info = resolve_drawing_units(insunits_raw, default_unit=self.default_unit)

        msp = doc.modelspace()
        entities: list[CADEntity] = []
        layers: set[str] = set()

        for entity in msp:
            handle = getattr(entity.dxf, "handle", "UNKNOWN")
            layer = getattr(entity.dxf, "layer", "0")
            dxftype = entity.dxftype()
            layers.add(layer)

            coords: list[tuple[float, ...]] = []
            block_name: Optional[str] = None
            attribs: dict[str, Any] = {}

            if dxftype == "LINE":
                start = entity.dxf.start
                end = entity.dxf.end
                coords = [(start.x, start.y), (end.x, end.y)]

            elif dxftype == "LWPOLYLINE":
                coords = [(p[0], p[1]) for p in entity.get_points(format="xy")]
                attribs["is_closed"] = entity.is_closed

            elif dxftype == "POLYLINE":
                coords = [(v.dxf.location.x, v.dxf.location.y) for v in entity.vertices]
                attribs["is_closed"] = entity.is_closed

            elif dxftype == "ARC":
                center = entity.dxf.center
                coords = [(center.x, center.y)]
                attribs["radius"] = entity.dxf.radius
                attribs["start_angle"] = entity.dxf.start_angle
                attribs["end_angle"] = entity.dxf.end_angle

            elif dxftype == "CIRCLE":
                center = entity.dxf.center
                coords = [(center.x, center.y)]
                attribs["radius"] = entity.dxf.radius

            elif dxftype == "INSERT":
                insert_pt = entity.dxf.insert
                coords = [(insert_pt.x, insert_pt.y)]
                block_name = getattr(entity.dxf, "name", None)
                attribs["rotation"] = getattr(entity.dxf, "rotation", 0.0)
                attribs["xscale"] = getattr(entity.dxf, "xscale", 1.0)
                attribs["yscale"] = getattr(entity.dxf, "yscale", 1.0)

            elif dxftype in ("TEXT", "MTEXT"):
                insert_pt = entity.dxf.insert
                coords = [(insert_pt.x, insert_pt.y)]
                attribs["text"] = getattr(entity.dxf, "text", "")

            elif dxftype == "POINT":
                loc = entity.dxf.location
                coords = [(loc.x, loc.y)]

            else:
                # Other DXF entities
                if hasattr(entity.dxf, "insert"):
                    pt = entity.dxf.insert
                    coords = [(pt.x, pt.y)]
                elif hasattr(entity.dxf, "start") and hasattr(entity.dxf, "end"):
                    s, e = entity.dxf.start, entity.dxf.end
                    coords = [(s.x, s.y), (e.x, e.y)]

            # Semantic resolution
            sem_type, sem_conf = self.semantic_resolver.resolve(
                layer=layer,
                entity_type=dxftype,
                block_name=block_name,
            )

            color = getattr(entity.dxf, "color", None)
            lineweight = getattr(entity.dxf, "lineweight", None)

            cad_entity = CADEntity(
                handle=handle,
                original_layer=layer,
                entity_type=dxftype,
                original_coordinates=coords,
                source_filename=filename,
                block_name=block_name,
                color=color,
                lineweight=lineweight,
                raw_attribs=attribs,
                semantic_type=sem_type,
                semantic_confidence=sem_conf,
            )
            entities.append(cad_entity)

        return ParsedDXF(
            filename=filename,
            dxf_version=dxf_version,
            unit_info=unit_info,
            entities=entities,
            layers=sorted(list(layers)),
            raw_doc=doc,
        )
