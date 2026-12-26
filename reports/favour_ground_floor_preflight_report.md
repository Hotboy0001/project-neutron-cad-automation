# Generalization Preflight Report: `favour_ground_floor.dxf`

**File**: `favour_ground_floor.dxf`  
**SHA-256**: `7F50533552A8D90A2A2C20265A395664ED44A7D34FB939B17FF8E03C713F2CBD`  
**DXF Version**: `AC1032`  
**File Size**: `1,661,572 bytes`  
**Capability Classification**: **`SUPPORTED_WITH_LIMITATIONS`**  
**Safe-Stop Triggered**: **NO**  
**Can Proceed to Synthesis**: **YES**  

---

## Executive Summary

Preflight inspection was performed on `favour_ground_floor.dxf` in diagnostic shadow mode prior to wall or opening reconstruction.

### Classification Rationale:
- Drawing has large coordinate offset (>100m from origin); coordinates should be normalized.
- Contains minor unsupported entity types (ELLIPSE).

---

## 1. Units, Scale & Coordinate Extents

| Attribute | Value | Assessment |
| :--- | :--- | :--- |
| **Detected Unit** | `millimetres` | Conversion Factor: `1.0x` to mm |
| **Unit Confidence** | **`HIGH`** | $INSUNITS: `4`, $MEASUREMENT: `1` |
| **Overall Graphical Extents** | `[5,088,905.3, -7,449,840.0]` to `[5,333,842.7, -7,373,910.0]` | mm |
| **Overall Dimensions** | `244,937.4 mm × 75,930.1 mm` | Graphical bounds span |
| **Overall Center** | `[5,211,374.0, -7,411,875.0]` | Midpoint of graphical extents |
| **Architectural Geometry Extents** | `[5,294,431.6, -7,419,620.0]` to `[5,333,842.7, -7,373,910.0]` | 39,411.1 × 45,710.0 mm |
| **Door / Window Extents** | `[5,303,567.7, -7,404,349.6]` to `[5,318,219.4, -7,387,795.2]` | 14,651.7 × 16,554.4 mm |
| **Annotation Extents** | `[5,302,254.1, -7,407,630.5]` to `[5,320,145.9, -7,386,575.6]` | 17,891.9 × 21,054.9 mm |
| **Primary Region Centroid** | `[5,310,751.0, -7,396,594.6]` | Architectural plan center |
| **Primary Origin Offset** | `9,105,695.4 mm` | Large coordinate offset (>100m) |
| **Coordinate Normalization** | `REQUIRED` | Translation: `dx=5,310,751.0, dy=-7,396,594.6` |
| **Translation Formula** | `world_coordinate = local_coordinate + normalization_offset` | Local frame centered at `[0, 0]` |

### Extreme Coordinate Sources (Model Space):

| Boundary | Value (mm) | Defining Entity Type | Sample Handles |
| :--- | :---: | :---: | :--- |
| **Minimum X (Left)** | `5,088,905.3` | `INSERT` | `717` |
| **Maximum X (Right)** | `5,333,842.7` | `ARC` | `492` |
| **Minimum Y (Bottom)** | `-7,449,840.0` | `INSERT` | `717` |
| **Maximum Y (Top)** | `-7,373,910.0` | `ARC` | `D51` |

---

## 2. Entity Accounting & Scoped Support

- **Total Document Entities**: `3816`
- **Model Space Entities**: `3280`
- **Paper Space Entities**: `0` across `1` layouts
- **Block Definitions**: `53` blocks (536 sub-entities)
- **Linear CAD Primitives**: `1519` (lines and polyline segments)
- **Accounting Balance**: `BALANCED`

### Scoped Entity Support Breakdown:

| Evaluation Scope | Total Entities | Supported | Unsupported | Support % | Notes / Unsupported Types |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Model Space Inference** | 3,280 | 3,258 | 22 | **`99.3%`** | ELLIPSE (12), ATTDEF (10) |
| **Paper Space Layouts** | 0 | 0 | 0 | **`100.0%`** | 100% supported |
| **Block Definition Details** | 536 | 428 | 108 | **`79.8%`** | ATTDEF (6), SOLID (102) |
| **Eligible Architectural Primitives** | 3,187 | 3,187 | 0 | **`100.0%`** | 100% supported |
| **Annotation & Control Elements** | 80 | 70 | 10 | **`87.5%`** | ATTDEF (10) |

### Entity Type Distribution (Model Space):

| DXF Entity Type | Count | Percentage of Model Space |
| :--- | :---: | :---: |
| **`ARC`** | 1,656 | 50.5% |
| **`LINE`** | 1,509 | 46.0% |
| **`DIMENSION`** | 51 | 1.6% |
| **`CIRCLE`** | 20 | 0.6% |
| **`TEXT`** | 19 | 0.6% |
| **`ELLIPSE`** | 12 | 0.4% |
| **`ATTDEF`** | 10 | 0.3% |
| **`LWPOLYLINE`** | 2 | 0.1% |
| **`INSERT`** | 1 | 0.0% |

---

## 3. Geometric Orientations & Recurring Wall Offsets

- **Dominant Orientation Angles**: `90.0°, 0.0°, 55.0°, 167.0°`
- **Principal Orthogonal Axes**: `90.0°, 0.0°`
- **Plan Rotation Offset**: `0.00°`
- **Orthogonality Index**: `0.990` (Predominantly Orthogonal)

### Discovered Recurring Parallel-Offset Clusters:

| Nominal Offset | Support Count | Span Range | Interpretation |
| :---: | :---: | :---: | :--- |
| **225.1 mm** | 262 pairs | 225.0 – 233.8 mm | Candidate Wall Offset (~225mm) |
| **124.3 mm** | 33 pairs | 112.5 – 130.2 mm | Candidate Wall Offset (~124mm) |
| **152.1 mm** | 29 pairs | 145.0 – 162.1 mm | Candidate Wall Offset (~152mm) |
| **447.8 mm** | 21 pairs | 437.4 – 454.3 mm | Candidate Wall Offset (~448mm) |
| **600.1 mm** | 19 pairs | 586.1 – 614.9 mm | Candidate Wall Offset (~600mm) |

---

## 4. Probable Drawing Regions & Balanced Spatial Accounting

| Region ID | Classification | Width × Height (mm) | Unique Entities | Linear Primitives | Density | % Model Space | % Linework |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`REGION-01`** | `PRIMARY_ARCHITECTURAL_PLAN` | 20,004 × 23,818 mm | 3181 | 1519 | 0.0000 | 97.0% | 100.0% |

### Balanced 4-Bucket Model-Space Entity Reconciliation:

| Reconciliation Bucket | Entity Count | % of Model Space | Status |
| :--- | :---: | :---: | :--- |
| **1. Assigned to Drawing Regions** | 3,181 | 97.0% | Active architectural plan geometry |
| **2. Annotation & Control Geometry** | 80 | 2.4% | Dimensions, text, and leaders |
| **3. Excluded Non-Architectural Geometry** | 0 | 0.0% | Sheet borders / title blocks / excluded layers |
| **4. Unresolved Outliers** | 19 | 0.6% | Geometry unassigned to any region |
| **Total Reconciled** | **3,280** | **100.0%** | **`BALANCED (Discrepancy: 0)`** |

---

## 5. Detected Risks & Outlier Controls

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`MEDIUM`** | `LARGE_COORDINATE_OFFSET` | Primary architectural plan region centroid is offset by 9,105,695.4 mm from CAD origin (0,0). Coordinate normalization recommended. |
| **`LOW`** | `UNSUPPORTED_ENTITIES_PRESENT` | Found 12 unsupported entities in model space (ELLIPSE). |
| **`LOW`** | `REMOTE_CONTROL_POINTS_PRESENT` | Detected 51 remote control points (DIMENSION_BLOCK_INSERTION_BASE_POINT). Model-space graphical extents protected from inflation. |

### Outlier Control Point Provenance:

| Handle | Type | Layer | Role | Coordinates (mm) | Distance from Plan Centroid |
| :---: | :---: | :---: | :--- | :---: | :---: |
| `882` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `896` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8A3` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8B0` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8BD` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8CA` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8D7` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8E4` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8F1` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `8FE` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `90B` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `918` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `925` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `932` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `93F` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `94C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `959` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `966` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `973` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `980` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `98D` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `99A` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9A7` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9B4` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9C1` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9CE` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9DB` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9E8` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `9F5` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A02` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A25` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A32` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A3F` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A4C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A59` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A66` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A73` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A80` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A8D` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `A9A` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `AA7` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `AB4` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `AC1` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `ACE` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `ADB` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `AE8` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `CE5` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `E66` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `FE3` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `FF6` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |
| `1003` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[0.0, 0.0]` | `9,105,695.4 mm` |