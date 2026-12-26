# Modular Architectural CAD Automation Engine

## Phase 1: 2D DXF Validation Engine

Phase 1 provides a modular, non-destructive 2D DXF architectural validation framework in Python. It validates raw CAD geometry, analyzes duplicates, collinear overlaps, wall micro-gaps, dangling endpoints, and door/window placements, and produces structured JSON validation reports.

---

### Core Principles

1. **Non-Destructive Validation**: Source DXFs are never modified. Raw CAD handles, layers, entity types, and original coordinates are preserved alongside normalized geometry.
2. **Drawing Unit Normalization**: DXF `$INSUNITS` is automatically inspected and scaled to millimetres internally. If units cannot be determined, an explicit warning issue is emitted.
3. **Semantic Layer & Block Resolution**: CAD entities are categorized into semantic types (`WALL`, `DOOR`, `WINDOW`, etc.) using layer names, block names, and configurable aliases.
4. **Architectural Duplicate Discrimination**: Distinguishes exact duplicates, near-duplicates, and partial collinear overlaps, while preserving legitimate parallel wall faces (e.g. 150mm cavity or solid walls).
5. **No Closed-Room Requirement**: Walls are validated as 2D linear entities (lines/polylines) without prematurely forcing closed room polygons.

---

### Installation & Setup

```bash
# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate

# Install dependencies and package
pip install -r requirements.txt
pip install -e .
```

---

### CLI Usage

Validate any 2D DXF file:

```bash
python -m cad_automation validate input/floorplan.dxf
```

Options:
- `--output` / `-o <path>`: Specify custom report destination (defaults to `reports/<basename>_validation.json`).
- `--html`: Also generate a lightweight HTML summary report.

---

### Running Tests

```bash
pytest -v
```
