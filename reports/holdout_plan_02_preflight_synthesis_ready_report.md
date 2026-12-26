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
- Drawing has large coordinate offset (>100m from origin); coordinate normalization is recommended, coordinate reference system unknown.

---

## 1. Units, Scale & Coordinate Extents

| Attribute | Value | Assessment |
| :--- | :--- | :--- |
| **Detected Unit** | `millimetres` | Conversion Factor: `1.0x` to mm |
| **Unit Confidence** | **`HIGH`** | $INSUNITS: `4`, $MEASUREMENT: `1` |
| **Coordinate Reference System** | `Large projected or survey-coordinate offset; coordinate reference system unknown.` | Explicit CRS Evidence: `None` |
| **Architectural Linework Extents** | `[20,521,715.1, -394,687.4]` to `[20,537,715.1, -380,687.4]` | 16,000.0 × 14,000.0 mm (LINE and polyline segments only) |
| **Opening Geometry Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -380,687.4]` | 16,000.0 × 14,263.1 mm (Door/window lines and arcs) |
| **Eligible Architectural Geometry Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -380,687.4]` | 16,000.0 × 14,263.1 mm (All wall and opening primitives) |
| **Overall Graphical Extents** | `[20,521,715.1, -394,950.5]` to `[20,537,715.1, -379,124.4]` | 16,000.0 × 15,826.0 mm (All model-space graphical geometry) |
| **Annotation Extents** | `[20,521,715.1, -394,462.4]` to `[20,537,715.1, -379,124.4]` | 16,000.0 × 15,337.9 mm (Text, dimensions, control points) |
| **Primary Region Centroid** | `[20,529,715.1, -387,687.4]` | Architectural plan center |
| **Primary Origin Offset** | `20,533,375.4 mm` | Large coordinate offset (>100m) |
| **Normalization Strategy** | **`NOT_APPLIED_NUMERICALLY_SAFE`** | Recommended Translation: `dx=20,529,715.1, dy=-387,687.4` |
| **Applied During Synthesis** | **`NO`** | IEEE-754 precision margin factor: `2,684,354.56x` |
| **Numerical Precision Safety** | `SAFE` | IEEE 754 64-bit floating point arithmetic provides 3.725e-09 mm resolution at 20,537,715.1 mm magnitude, providing a safety margin factor of >2,684,355x over the engine's 0.01 mm minimum geometric tolerance. |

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
| **Model Space Entities** | 774 | 774 | 0 | **`100.0%`** | 100% supported |
| **Eligible Architectural Primitives** | 738 | 738 | 0 | **`100.0%`** | 100% supported |
| **Annotation & Control Elements** | 36 | 36 | 0 | **`100.0%`** | 100% supported |
| **Paper Space Layouts** | 0 | 0 | 0 | **`100.0%`** | 100% supported |
| **Block Definition Details** | 126 | 98 | 28 | **`77.8%`** | SOLID (28) |

### Entity Type Distribution (Model Space):

| DXF Entity Type | Count | Percentage of Model Space |
| :--- | :---: | :---: |
| **`LINE`** | 716 | 92.5% |
| **`TEXT`** | 22 | 2.8% |
| **`ARC`** | 22 | 2.8% |
| **`DIMENSION`** | 14 | 1.8% |

### Source Layer Inventory (Model Space):

| Layer Name | Entity Count (MSP) | Color | Frozen | Locked |
| :--- | :---: | :---: | :---: | :---: |
| **`0`** | 317 | 7 | NO | NO |
| **`DOORS`** | 265 | 5 | NO | NO |
| **`WINDOWS`** | 170 | 174 | NO | NO |
| **`reinforcement`** | 22 | 1 | NO | NO |
| **`Defpoints`** | 0 | 7 | NO | NO |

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

| Reconciliation Bucket | Entity Count | % of Model Space | Entity Types Included | Source Layers | Status |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **1. Assigned to Drawing Regions** | 738 | 95.3% | `LINE`: 716, `ARC`: 22 | `0`: 303, `DOORS`: 265, `WINDOWS`: 170 | Active architectural plan geometry |
| **2. Annotation & Control Geometry** | 36 | 4.7% | `DIMENSION`: 14, `TEXT`: 22 | `0`: 14, `reinforcement`: 22 | Dimensions, text, and leaders |
| **3. Excluded Non-Architectural Geometry** | 0 | 0.0% | None | None | Sheet borders / title blocks |
| **4. Unresolved Outliers** | 0 | 0.0% | None | None | Unassigned geometry |
| **Total Reconciled** | **774** | **100.0%** | Reconciled across 4 buckets | Fully balanced across layers | **`BALANCED (Discrepancy: 0)`** |

---

## 5. Detected Risks & Outlier Controls

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`MEDIUM`** | `LARGE_COORDINATE_OFFSET` | Primary architectural plan region centroid is offset by 20,533,375.4 mm from CAD origin. Large projected or survey-coordinate offset; coordinate reference system unknown. Coordinate normalization is recommended if numerical issues arise. |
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