"""Tests for Wall Candidate Discovery and Visual Diagnostics (Phase 1.5C1)."""

import os
import pytest
import ezdxf

from cad_automation.engine import ValidationEngine
from cad_automation.assembly.wall_candidate import (
    WallCandidateDiscovery,
    ThicknessCluster,
    RecurringOffsetCluster,
    WallCandidateVisualizer,
)


def create_wall_pair_dxf(thickness: float = 225.0, length: float = 3000.0, layer: str = "A520"):
    """Create a synthetic DXF with a double-line wall of specified thickness."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name=layer)

    # Face 1 and Face 2
    msp.add_line((0, 0), (length, 0), dxfattribs={"layer": layer})
    msp.add_line((0, thickness), (length, thickness), dxfattribs={"layer": layer})
    return doc


def test_valid_double_line_wall():
    """Verify discovery of a standard 225mm double-line wall."""
    doc = create_wall_pair_dxf(thickness=225.0, length=3000.0)

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="double_wall.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    best_cand = result.candidates[0]
    assert best_cand.thickness_mm == pytest.approx(225.0, abs=1.0)
    assert best_cand.length_mm == pytest.approx(3000.0, abs=1.0)
    assert best_cand.confidence_band in ("HIGH", "MEDIUM")
    assert best_cand.id.startswith("CAND-WALL-")


def test_multiple_legitimate_wall_thicknesses():
    """Verify detection of multiple thickness clusters (e.g. 150mm interior and 225mm exterior)."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # 3 pairs of 225mm walls
    for i in range(3):
        y = i * 2000.0
        msp.add_line((0, y), (4000, y), dxfattribs={"layer": "A520"})
        msp.add_line((0, y + 225), (4000, y + 225), dxfattribs={"layer": "A520"})

    # 3 pairs of 150mm walls
    for i in range(3):
        x = 5000.0 + i * 2000.0
        msp.add_line((x, 0), (x, 3000), dxfattribs={"layer": "A520"})
        msp.add_line((x + 150, 0), (x + 150, 3000), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="multi_thickness.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    nominal_thicknesses = [tc.nominal_thickness_mm for tc in result.detected_thickness_clusters]
    assert any(abs(t - 225.0) <= 15.0 for t in nominal_thicknesses)
    assert any(abs(t - 150.0) <= 15.0 for t in nominal_thicknesses)


def test_l_junction_and_t_junction_evidence():
    """Verify junction detection (L-corner and T-junction) increases continuity confidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Wall 1: Horizontal from (0, 0) to (3000, 0)
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})

    # Wall 2: Vertical forming an L-junction corner at (3000, 0)
    msp.add_line((3000, 0), (3000, 3000), dxfattribs={"layer": "A520"})
    msp.add_line((2775, 225), (2775, 3000), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="junctions.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 2
    for c in result.candidates[:2]:
        assert c.has_junction_evidence is True
        assert c.evidence["continuity"] >= 0.70


def test_wall_faces_interrupted_by_opening():
    """Verify that a door opening near wall candidates adds opening interruption evidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    # Wall pair
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})

    # Door inside wall opening
    msp.add_line((1000, 112.5), (1900, 112.5), dxfattribs={"layer": "DOORS"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="interrupted.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    cand = result.candidates[0]
    assert cand.has_opening_interruption is True


def test_dimension_line_and_text_rejection():
    """Verify that DIMENSION and TEXT entities are excluded from wall candidates."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()

    # Dimension lines
    msp.add_aligned_dim(p1=(0, 0), p2=(2000, 0), distance=225, dxfattribs={"layer": "0"})
    msp.add_text("2000", dxfattribs={"layer": "0", "insert": (1000, 100)})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="dims.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    # Should not produce any wall candidates
    assert result.total_candidates == 0


def test_drawing_border_rejection():
    """Verify that outer drawing sheet border lines are penalized/rejected."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="DOORS")

    # Core building entity establishing building region
    msp.add_line((5000, 5000), (6000, 5000), dxfattribs={"layer": "DOORS"})

    # Distant outer sheet border (25 meters away)
    msp.add_line((0, -20000), (30000, -20000), dxfattribs={"layer": "0"})
    msp.add_line((0, -20225), (30000, -20225), dxfattribs={"layer": "0"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="border.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    # Any candidate from border lines should be rejected or marked LOW confidence
    for c in result.candidates:
        assert c.confidence_band == "LOW"
        assert any("outside" in r.lower() for r in c.rejection_reasons)


def test_isolated_decorative_line_rejection():
    """Verify that short isolated lines on furniture/fixture layers are penalized."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="I-FURN")

    # Parallel lines of a desk on furniture layer
    msp.add_line((1000, 1000), (2000, 1000), dxfattribs={"layer": "I-FURN"})
    msp.add_line((1000, 1225), (2000, 1225), dxfattribs={"layer": "I-FURN"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="furniture.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    # Candidates should be categorized as LOW due to semantic exclusion
    for c in result.candidates:
        assert c.confidence_band == "LOW"
        assert any("excluded layer" in r.lower() for r in c.rejection_reasons)


def test_deterministic_candidate_ids_and_provenance():
    """Verify that candidate IDs are reproducible and provenance is preserved."""
    doc = create_wall_pair_dxf(thickness=225.0, length=2000.0)

    engine = ValidationEngine()
    parsed_1 = engine.parser.parse_document(doc, filename="test1.dxf")
    engine.normalizer.normalize_entities(parsed_1.entities, scale_to_mm=1.0)
    detector = WallCandidateDiscovery()
    result_1 = detector.discover(parsed_1)

    parsed_2 = engine.parser.parse_document(doc, filename="test2.dxf")
    engine.normalizer.normalize_entities(parsed_2.entities, scale_to_mm=1.0)
    result_2 = detector.discover(parsed_2)

    assert len(result_1.candidates) == len(result_2.candidates)
    c1 = result_1.candidates[0]
    c2 = result_2.candidates[0]

    assert c1.id == c2.id
    assert c1.primitive_handles == c2.primitive_handles
    assert c1.source_layers == ["A520"]
    assert c1.source_dxf_types == ["LINE"]


def test_viewport_scaling_and_aspect_ratio_preservation(tmp_path):
    """Verify that distant origin entities do not shrink the building plan to a tiny dot in SVG."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Georeferenced building region around (5,000,000, 5,000,000)
    base_x, base_y = 5_000_000.0, 5_000_000.0
    msp.add_line((base_x, base_y), (base_x + 6000, base_y), dxfattribs={"layer": "A520"})
    msp.add_line((base_x, base_y + 225), (base_x + 6000, base_y + 225), dxfattribs={"layer": "A520"})
    msp.add_line((base_x, base_y), (base_x, base_y + 4000), dxfattribs={"layer": "A520"})
    msp.add_line((base_x + 225, base_y), (base_x + 225, base_y + 4000), dxfattribs={"layer": "A520"})

    # Distant origin point entity (5000 km away)
    msp.add_line((0, 0), (100, 0), dxfattribs={"layer": "0"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="georef.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    # Inferred building region must encompass the building core and exclude distant (0, 0)
    bx_min, by_min, bx_max, by_max = result.building_region_bounds
    assert bx_min >= base_x - 5000
    assert bx_max <= base_x + 15000
    assert by_min >= base_y - 5000
    assert by_max <= base_y + 15000

    # Render SVG overlays
    svg_path = tmp_path / "georef_wall_candidates.svg"
    paths = WallCandidateVisualizer.render_svg_overlays(parsed, result, str(svg_path))
    svg_content = (tmp_path / "georef_wall_candidates.svg").read_text()

    # The building boundary rect in the SVG must occupy > 70% of the viewBox width
    import re
    m_rect = re.search(r'<rect x="([0-9.]+)" y="([0-9.]+)" width="([0-9.]+)" height="([0-9.]+)"[^>]*stroke="#38bdf8"', svg_content)
    assert m_rect is not None
    rw = float(m_rect.group(3))
    rh = float(m_rect.group(4))
    # Viewbox width is 1600; with 8% margin on each side, building core rect width should be ~85% of 1600 (~1360px)
    assert rw > 1100.0, f"Building rect width {rw} is too small; viewport was not cropped to building core!"
    assert rh > 700.0, f"Building rect height {rh} is too small!"


def test_pairing_ambiguity_penalizes_confidence():
    """Verify that multiple candidates competing for the same face receive reduced confidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Three parallel lines: B is shared between (A, B) and (B, C)
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})      # Line A
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})  # Line B
    msp.add_line((0, 450), (3000, 450), dxfattribs={"layer": "A520"})  # Line C

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="ambiguity.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    # We should have candidates involving the shared middle line
    ambiguous_cands = [c for c in result.candidates if not c.is_unambiguous]
    assert len(ambiguous_cands) >= 2

    for c in ambiguous_cands:
        assert c.confidence_reduced_by_competition is True
        assert c.pairing_uniqueness_score < 1.0
        assert len(c.competing_candidate_ids) > 0

    assert result.summary_diagnostics["ambiguous_candidate_count"] >= 2


def test_interruption_evidence_locality():
    """Verify opening proximity evidence only fires when opening is along the wall corridor."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")
    doc.layers.new(name="DOORS")

    # Uninterrupted wall at (0, 0)
    msp.add_line((0, 0), (4000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (4000, 225), dxfattribs={"layer": "A520"})

    # Distant door 20 meters away
    msp.add_line((20000, 20000), (21000, 20000), dxfattribs={"layer": "DOORS"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="opening_locality.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    uninterrupted_cand = result.candidates[0]
    assert uninterrupted_cand.near_opening_primitives is False
    assert uninterrupted_cand.has_opening_interruption is False

    # Now add a door right along the centerline corridor of a second wall
    msp.add_line((0, 5000), (4000, 5000), dxfattribs={"layer": "A520"})
    msp.add_line((0, 5225), (4000, 5225), dxfattribs={"layer": "A520"})
    msp.add_line((1500, 5112.5), (2400, 5112.5), dxfattribs={"layer": "DOORS"})

    parsed2 = engine.parser.parse_document(doc, filename="opening_locality2.dxf")
    engine.normalizer.normalize_entities(parsed2.entities, scale_to_mm=1.0)
    result2 = detector.discover(parsed2)

    interrupted_cand = next(c for c in result2.candidates if c.face1_coords[0][1] >= 4900)
    assert interrupted_cand.near_opening_primitives is True
    assert interrupted_cand.has_opening_interruption is True


def test_recurring_offset_clusters_and_interpretations():
    """Verify neutral offset cluster reporting and architectural interpretations."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # 3 pairs of 225mm (primary wall)
    for i in range(3):
        y = i * 2000.0
        msp.add_line((0, y), (4000, y), dxfattribs={"layer": "A520"})
        msp.add_line((0, y + 225), (4000, y + 225), dxfattribs={"layer": "A520"})

    # 3 pairs of 50mm (frame/mullion/detail)
    for i in range(3):
        x = 5000.0 + i * 2000.0
        msp.add_line((x, 0), (x, 3000), dxfattribs={"layer": "A520"})
        msp.add_line((x + 50, 0), (x + 50, 3000), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="interpretations.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert len(result.recurring_offset_clusters) >= 2
    c_225 = next((c for c in result.recurring_offset_clusters if abs(c.nominal_offset_mm - 225) <= 15), None)
    c_50 = next((c for c in result.recurring_offset_clusters if abs(c.nominal_offset_mm - 50) <= 15), None)

    assert c_225 is not None
    assert "primary" in c_225.architectural_interpretation.lower() or "masonry" in c_225.architectural_interpretation.lower()

    assert c_50 is not None
    assert "frame" in c_50.architectural_interpretation.lower() or "mullion" in c_50.architectural_interpretation.lower() or "casing" in c_50.architectural_interpretation.lower()

    # Verify summary diagnostics structure
    sd = result.summary_diagnostics
    assert "high_candidate_unique_primitive_count" in sd
    assert "unambiguous_candidate_count" in sd
    assert "ambiguous_candidate_count" in sd
    assert "candidate_counts_by_offset_cluster_and_band" in sd
    assert "candidate_counts_by_source_layer_combination" in sd


def test_multi_overlay_svg_generation(tmp_path):
    """Verify that render_svg_overlays generates all 5 distinct diagnostic SVG views."""
    doc = create_wall_pair_dxf(thickness=225.0, length=3000.0)

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="multiview.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    base_svg = str(tmp_path / "plan_wall_candidates.svg")
    paths = WallCandidateVisualizer.render_svg_overlays(parsed, result, base_svg)

    expected_keys = ["overview", "high_only", "high_medium", "rejected_only", "labeled_detail"]
    for key in expected_keys:
        assert key in paths
        file_path = paths[key]
        assert os.path.exists(file_path), f"File {file_path} was not created!"
        content = open(file_path, "r", encoding="utf-8").read()
        assert "<svg" in content and "</svg>" in content
        assert "INFERRED BUILDING CORE BOUNDARY" in content

    # Labeled SVG should contain the candidate ID or short label
    labeled_content = open(paths["labeled_detail"], "r", encoding="utf-8").read()
    best_cand = result.candidates[0]
    short_id = best_cand.id.split("-")[-1]
    assert short_id in labeled_content


def test_short_parallel_jamb_lines_separated_farther_than_length():
    """Verify that short parallel lines separated farther than their length are flagged as transverse details."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Short lines of 225mm length separated by 300mm (transverse jamb profile)
    msp.add_line((0, 0), (225, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 300), (225, 300), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="jamb.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    cand = result.candidates[0]
    assert cand.span_ratio == pytest.approx(0.75, abs=0.05)
    assert cand.is_transverse_or_end_cap is True
    assert cand.confidence_band in ("MEDIUM", "LOW")
    assert cand.confidence_band != "HIGH"
    assert any("transverse" in r.lower() or "jamb" in r.lower() for r in cand.rejection_reasons)


def test_wall_end_cap_pairs():
    """Verify that end-cap line pairs where length equals thickness are not assigned HIGH wall confidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Length = 225mm, Thickness = 225mm -> span ratio = 1.0
    msp.add_line((0, 0), (225, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (225, 225), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="endcap.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    cand = result.candidates[0]
    assert cand.span_ratio == pytest.approx(1.0, abs=0.05)
    assert cand.is_transverse_or_end_cap is True
    assert cand.confidence_band != "HIGH"


def test_valid_long_wall_faces():
    """Verify that long wall faces with high span ratio receive HIGH confidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # 3500mm long walls with 225mm separation -> span ratio ~15.5
    msp.add_line((0, 0), (3500, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (3500, 225), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="longwall.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    cand = result.candidates[0]
    assert cand.span_ratio >= 2.0
    assert cand.length_mm >= 500.0
    assert cand.is_unambiguous is True
    assert cand.is_transverse_or_end_cap is False
    assert cand.confidence_band == "HIGH"


def test_span_ratio_confidence_gating():
    """Verify that span ratio < 2.0 gates candidates from receiving HIGH confidence."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Length = 350mm, Separation = 225mm -> span ratio = 1.55 < 2.0
    msp.add_line((0, 0), (350, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (350, 225), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="short_span.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery(min_high_span_ratio=2.0)
    result = detector.discover(parsed)

    assert result.total_candidates >= 1
    cand = result.candidates[0]
    assert cand.span_ratio < 2.0
    assert cand.confidence_band != "HIGH"


def test_ambiguous_candidates_excluded_from_high():
    """Verify that candidates with competing partners are strictly excluded from HIGH."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Three parallel lines: B is shared between (A, B) and (B, C)
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})
    msp.add_line((0, 450), (3000, 450), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="ambiguity_gating.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery(require_unambiguous_for_high=True)
    result = detector.discover(parsed)

    # All ambiguous candidates must be excluded from HIGH
    assert result.counts_by_confidence_band.get("HIGH", 0) == 0
    # They should be in HIGH_AMBIGUOUS or MEDIUM
    ambiguous_or_medium = (
        result.counts_by_confidence_band.get("HIGH_AMBIGUOUS", 0)
        + result.counts_by_confidence_band.get("MEDIUM", 0)
    )
    assert ambiguous_or_medium >= 2


def test_decisive_best_partner_selection():
    """Verify best-partner competition analysis and decisive partner identification."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    # Line A
    msp.add_line((0, 0), (3000, 0), dxfattribs={"layer": "A520"})
    # Line B: Good partner (separation 225mm, full 3000mm length)
    msp.add_line((0, 225), (3000, 225), dxfattribs={"layer": "A520"})
    # Line C: Weak partner (separation 450mm, short 600mm overlap)
    msp.add_line((0, 450), (600, 450), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="best_partner.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery(decisive_margin_threshold=0.10)
    result = detector.discover(parsed)

    comp = result.primitive_competition_analysis
    assert len(comp) >= 3

    # Primitive A should have a decisive best partner pointing to Line B
    handle_a = parsed.entities[0].handle
    assert handle_a in comp
    info_a = comp[handle_a]
    assert info_a["candidate_count"] >= 2
    assert info_a["confidence_margin"] > 0.05
    assert len(info_a["reasons"]) > 0


def test_near_opening_primitives_has_no_positive_confidence_effect():
    """Verify that opening proximity evidence is diagnostic only and does not inflate confidence."""
    doc1 = create_wall_pair_dxf(thickness=225.0, length=3000.0)
    doc2 = create_wall_pair_dxf(thickness=225.0, length=3000.0)
    msp2 = doc2.modelspace()
    doc2.layers.new(name="DOORS")
    # Door directly along centerline
    msp2.add_line((1000, 112.5), (1900, 112.5), dxfattribs={"layer": "DOORS"})

    engine = ValidationEngine()
    parsed1 = engine.parser.parse_document(doc1, filename="without_opening.dxf")
    engine.normalizer.normalize_entities(parsed1.entities, scale_to_mm=1.0)
    detector = WallCandidateDiscovery()
    res1 = detector.discover(parsed1)

    parsed2 = engine.parser.parse_document(doc2, filename="with_opening.dxf")
    engine.normalizer.normalize_entities(parsed2.entities, scale_to_mm=1.0)
    res2 = detector.discover(parsed2)

    cand1 = res1.candidates[0]
    cand2 = res2.candidates[0]

    assert cand1.near_opening_primitives is False
    assert cand2.near_opening_primitives is True
    # Confidence must not be higher merely because opening primitives exist
    assert cand2.confidence <= cand1.confidence


def test_consistent_cluster_accounting():
    """Verify that discovery observations and assigned candidate counts are separately tracked."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    msp = doc.modelspace()
    doc.layers.new(name="A520")

    for i in range(3):
        y = i * 2000.0
        msp.add_line((0, y), (4000, y), dxfattribs={"layer": "A520"})
        msp.add_line((0, y + 225), (4000, y + 225), dxfattribs={"layer": "A520"})

    engine = ValidationEngine()
    parsed = engine.parser.parse_document(doc, filename="accounting.dxf")
    engine.normalizer.normalize_entities(parsed.entities, scale_to_mm=1.0)

    detector = WallCandidateDiscovery()
    result = detector.discover(parsed)

    for tc in result.recurring_offset_clusters:
        assert tc.cluster_discovery_support_count > 0
        assert tc.assigned_candidate_count >= 0
        assert isinstance(tc.candidate_counts_by_band, dict)
        assert sum(tc.candidate_counts_by_band.values()) == tc.assigned_candidate_count
        assert tc.frequency == tc.cluster_discovery_support_count
