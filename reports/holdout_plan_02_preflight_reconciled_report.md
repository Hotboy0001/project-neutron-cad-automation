# Generalization Preflight Report: `holdout_plan_02.dxf`

**File**: `holdout_plan_02.dxf`  
**SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**DXF Version**: `AC1032`  
**File Size**: `962,982 bytes`  
**Capability Classification**: **`SUPPORTED_WITH_LIMITATIONS`**  
**Safe-Stop Triggered**: **NO**  
**Can Proceed to Synthesis**: **YES**  

---

## Executive Summary

Preflight inspection was performed on `holdout_plan_02.dxf` in diagnostic shadow mode prior to wall or opening reconstruction.

### Classification Rationale:
- Drawing has large coordinate offset (>100m from origin); coordinates should be normalized.

---

## 1. Units, Scale & Coordinate Extents

| Attribute | Value | Assessment |
| :--- | :--- | :--- |
| **Detected Unit** | `millimetres` | Conversion Factor: `1.0x` to mm |
| **Unit Confidence** | **`HIGH`** | $INSUNITS: `4`, $MEASUREMENT: `1` |
| **Overall Graphical Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -379,124.4]` | mm |
| **Overall Dimensions** | `16,000.0 mm × 15,826.0 mm` | Graphical bounds span |
| **Overall Center** | `[20,529,715.1, -387,037.4]` | Midpoint of graphical extents |
| **Architectural Geometry Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -380,687.4]` | 16,000.0 × 14,263.1 mm |
| **Door / Window Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -380,687.4]` | 16,000.0 × 14,263.1 mm |
| **Annotation Extents** | `[20,521,715.1, -394,462.4]` to `[20,537,715.1, -379,124.4]` | 16,000.0 × 15,337.9 mm |
| **Primary Region Centroid** | `[20,529,715.1, -387,687.4]` | Architectural plan center |
| **Primary Origin Offset** | `20,533,375.4 mm` | Large coordinate offset (>100m) |
| **Coordinate Normalization** | `REQUIRED` | Translation: `dx=20,529,715.1, dy=-387,687.4` |
| **Translation Formula** | `world_coordinate = local_coordinate + normalization_offset` | Local frame centered at `[0, 0]` |

### Extreme Coordinate Sources (Model Space):

| Boundary | Value (mm) | Defining Entity Type | Sample Handles |
| :--- | :---: | :---: | :--- |
| **Minimum X (Left)** | `20,521,715.1` | `LINE` | `96`, `97`, `98`, `99`, `9A` |
| **Maximum X (Right)** | `20,537,715.1` | `LINE` | `79`, `7A`, `7B`, `7C`, `7D` |
| **Minimum Y (Bottom)** | `-394,950.5` | `ARC` | `1D7` |
| **Maximum Y (Top)** | `-379,124.4` | `DIMENSION` | `412` |

---

## 2. Entity Accounting & Scoped Support

- **Total Document Entities**: `900`
- **Model Space Entities**: `774`
- **Paper Space Entities**: `0` across `1` layouts
- **Block Definitions**: `14` blocks (126 sub-entities)
- **Linear CAD Primitives**: `716` (lines and polyline segments)
- **Accounting Balance**: `BALANCED`

### Scoped Entity Support Breakdown:

| Evaluation Scope | Total Entities | Supported | Unsupported | Support % | Notes / Unsupported Types |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Model Space Inference** | 774 | 774 | 0 | **`100.0%`** | 100% supported |
| **Paper Space Layouts** | 0 | 0 | 0 | **`100.0%`** | 100% supported |
| **Block Definition Details** | 126 | 98 | 28 | **`77.8%`** | SOLID (28) |
| **Eligible Architectural Primitives** | 738 | 738 | 0 | **`100.0%`** | 100% supported |
| **Annotation & Control Elements** | 36 | 36 | 0 | **`100.0%`** | 100% supported |

### Entity Type Distribution (Model Space):

| DXF Entity Type | Count | Percentage of Model Space |
| :--- | :---: | :---: |
| **`LINE`** | 716 | 92.5% |
| **`TEXT`** | 22 | 2.8% |
| **`ARC`** | 22 | 2.8% |
| **`DIMENSION`** | 14 | 1.8% |

---

## 3. Geometric Orientations & Recurring Wall Offsets

- **Dominant Orientation Angles**: `90.0°, 0.0°`
- **Principal Orthogonal Axes**: `90.0°, 0.0°`
- **Plan Rotation Offset**: `0.00°`
- **Orthogonality Index**: `1.000` (Predominantly Orthogonal)

### Discovered Recurring Parallel-Offset Clusters:

| Nominal Offset | Support Count | Span Range | Interpretation |
| :---: | :---: | :---: | :--- |
| **225.1 mm** | 425 pairs | 225.0 – 239.5 mm | Candidate Wall Offset (~225mm) |
| **51.8 mm** | 21 pairs | 50.0 – 64.5 mm | Candidate Wall Offset (~52mm) |
| **119.2 mm** | 10 pairs | 112.5 – 127.4 mm | Candidate Wall Offset (~119mm) |
| **70.0 mm** | 5 pairs | 70.0 – 70.0 mm | Candidate Wall Offset (~70mm) |
| **351.0 mm** | 5 pairs | 345.0 – 360.0 mm | Candidate Wall Offset (~351mm) |

---

## 4. Probable Drawing Regions & Balanced Spatial Accounting

| Region ID | Classification | Width × Height (mm) | Unique Entities | Linear Primitives | Density | % Model Space | % Linework |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`REGION-01`** | `PRIMARY_ARCHITECTURAL_PLAN` | 16,000 × 14,000 mm | 738 | 716 | 0.0000 | 95.3% | 100.0% |

### Balanced 4-Bucket Model-Space Entity Reconciliation:

| Reconciliation Bucket | Entity Count | % of Model Space | Status |
| :--- | :---: | :---: | :--- |
| **1. Assigned to Drawing Regions** | 738 | 95.3% | Active architectural plan geometry |
| **2. Annotation & Control Geometry** | 36 | 4.7% | Dimensions, text, and leaders |
| **3. Excluded Non-Architectural Geometry** | 0 | 0.0% | Sheet borders / title blocks / excluded layers |
| **4. Unresolved Outliers** | 0 | 0.0% | Geometry unassigned to any region |
| **Total Reconciled** | **774** | **100.0%** | **`BALANCED (Discrepancy: 0)`** |

---

## 5. Detected Risks & Outlier Controls

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`MEDIUM`** | `LARGE_COORDINATE_OFFSET` | Primary architectural plan region centroid is offset by 20,533,375.4 mm from CAD origin (0,0). Coordinate normalization recommended. |
| **`LOW`** | `REMOTE_CONTROL_POINTS_PRESENT` | Detected 14 remote control points (DIMENSION_BLOCK_INSERTION_BASE_POINT). Model-space graphical extents protected from inflation. |

### Outlier Control Point Provenance:

| Handle | Type | Layer | Role | Coordinates (mm) | Distance from Plan Centroid |
| :---: | :---: | :---: | :--- | :---: | :---: |
| `14C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `15D` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `16C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `17B` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3A8` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3B5` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3C2` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3CF` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3DE` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3EB` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `3F8` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `405` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `412` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |
| `423` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,164,874.0 mm` |