# Generalization Preflight Report: `holdout_plan_03.dxf`

**File**: `holdout_plan_03.dxf`  
**SHA-256**: `9956A3BAF1EEACCAA6AF1ABF440117F59836CC4A81323687BA4C557D5B0C11F2`  
**DXF Version**: `AC1032`  
**File Size**: `924,242 bytes`  
**Capability Classification**: **`SUPPORTED_WITH_LIMITATIONS`**  
**Safe-Stop Triggered**: **NO**  
**Can Proceed to Synthesis**: **YES**  

---

## Executive Summary

Preflight inspection was performed on `holdout_plan_03.dxf` in diagnostic shadow mode prior to wall or opening reconstruction.

### Classification Rationale:
- Drawing has large coordinate offset (>100m from origin); coordinate normalization is recommended, coordinate reference system unknown.

---

## 1. Units, Scale & Coordinate Extents

| Attribute | Value | Assessment |
| :--- | :--- | :--- |
| **Detected Unit** | `millimetres` | Conversion Factor: `1.0x` to mm |
| **Unit Confidence** | **`HIGH`** | $INSUNITS: `4`, $MEASUREMENT: `1` |
| **Coordinate Reference System** | `Large projected or survey-coordinate offset; coordinate reference system unknown.` | Explicit CRS Evidence: `None` |
| **Architectural Linework Extents** | `[20,542,779.5, -395,291.9]` to `[20,549,717.0, -379,016.9]` | 6,937.5 × 16,275.0 mm (LINE and polyline segments only) |
| **Opening Geometry Extents** | `[20,542,050.1, -396,021.3]` to `[20,549,717.0, -379,016.9]` | 7,666.9 × 17,004.4 mm (Door/window lines and arcs) |
| **Eligible Architectural Geometry Extents** | `[20,542,050.1, -396,021.3]` to `[20,549,717.0, -379,016.9]` | 7,666.9 × 17,004.4 mm (All wall and opening primitives) |
| **Overall Graphical Extents** | `[20,542,050.1, -396,021.3]` to `[20,549,717.0, -379,016.9]` | 7,666.9 × 17,004.4 mm (All model-space graphical geometry) |
| **Annotation Extents** | `[20,542,144.6, -395,291.9]` to `[20,549,666.5, -379,016.9]` | 7,521.9 × 16,275.0 mm (Text, dimensions, control points) |
| **Primary Region Centroid** | `[20,546,248.3, -387,154.4]` | Architectural plan center |
| **Primary Origin Offset** | `20,549,895.5 mm` | Large coordinate offset (>100m) |
| **Normalization Strategy** | **`NOT_APPLIED_NUMERICALLY_SAFE`** | Recommended Translation: `dx=20,546,248.3, dy=-387,154.4` |
| **Applied During Synthesis** | **`NO`** | IEEE-754 precision margin factor: `2,684,354.56x` |
| **Numerical Precision Safety** | `SAFE` | IEEE 754 64-bit floating point arithmetic provides 3.725e-09 mm resolution at 20,549,717.0 mm magnitude, providing a safety margin factor of >2,684,355x over the engine's 0.01 mm minimum geometric tolerance. |

### Extreme Coordinate Sources (Model Space):

| Boundary | Value (mm) | Defining Entity Type | Sample Handles |
| :--- | :---: | :---: | :--- |
| **Minimum X (Left)** | `20,542,050.1` | `ARC` | `299` |
| **Maximum X (Right)** | `20,549,717.0` | `LINE` | `77`, `98`, `99`, `9A`, `9B` |
| **Minimum Y (Bottom)** | `-396,021.3` | `ARC` | `1A9` |
| **Maximum Y (Top)** | `-379,016.9` | `LINE` | `75`, `76`, `77`, `82`, `98` |

---

## 2. Entity Accounting & Scoped Support

- **Total Document Entities**: `624`
- **Model Space Entities**: `443`
- **Paper Space Entities**: `0` across `1` layouts
- **Block Definitions**: `21` blocks (181 sub-entities)
- **Linear CAD Primitives**: `396` (lines and polyline segments)
- **Accounting Balance**: `BALANCED`

### Scoped Entity Support Breakdown:

| Evaluation Scope | Total Entities | Supported | Unsupported | Support % | Notes / Unsupported Types |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Model Space Entities** | 443 | 443 | 0 | **`100.0%`** | 100% supported |
| **Eligible Architectural Primitives** | 411 | 411 | 0 | **`100.0%`** | 100% supported |
| **Annotation & Control Elements** | 32 | 32 | 0 | **`100.0%`** | 100% supported |
| **Paper Space Layouts** | 0 | 0 | 0 | **`100.0%`** | 100% supported |
| **Block Definition Details** | 181 | 141 | 40 | **`77.9%`** | SOLID (40) |

### Entity Type Distribution (Model Space):

| DXF Entity Type | Count | Percentage of Model Space |
| :--- | :---: | :---: |
| **`LINE`** | 391 | 88.3% |
| **`DIMENSION`** | 20 | 4.5% |
| **`ARC`** | 18 | 4.1% |
| **`TEXT`** | 12 | 2.7% |
| **`LWPOLYLINE`** | 2 | 0.5% |

### Source Layer Inventory (Model Space):

| Layer Name | Entity Count (MSP) | Color | Frozen | Locked |
| :--- | :---: | :---: | :---: | :---: |
| **`0`** | 198 | 7 | NO | NO |
| **`DOORS`** | 183 | 5 | NO | NO |
| **`WINDOWS`** | 48 | 174 | NO | NO |
| **`reinforcement`** | 11 | 1 | NO | NO |
| **`A520`** | 2 | 6 | NO | NO |
| **`text`** | 1 | 7 | NO | NO |
| **`Defpoints`** | 0 | 7 | NO | NO |

---

## 3. Geometric Orientations & Recurring Wall Offsets

- **Dominant Orientation Angles**: `90.0°, 0.0°, 27.0°, 153.0°`
- **Principal Orthogonal Axes**: `90.0°, 0.0°`
- **Plan Rotation Offset**: `0.00°`
- **Orthogonality Index**: `0.988` (Predominantly Orthogonal)

### Discovered Recurring Parallel-Offset Clusters:

| Nominal Offset | Support Count | Span Range | Interpretation |
| :---: | :---: | :---: | :--- |
| **112.5 mm** | 283 pairs | 100.5 – 124.5 mm | Candidate Wall Offset (~113mm) |
| **56.0 mm** | 196 pairs | 50.0 – 69.2 mm | Candidate Wall Offset (~56mm) |
| **198.3 mm** | 7 pairs | 188.3 – 200.0 mm | Candidate Wall Offset (~198mm) |
| **234.2 mm** | 6 pairs | 231.9 – 238.3 mm | Candidate Wall Offset (~234mm) |
| **574.0 mm** | 4 pairs | 569.5 – 575.8 mm | Candidate Wall Offset (~574mm) |

---

## 4. Probable Drawing Regions & Balanced Spatial Accounting

| Region ID | Classification | Width × Height (mm) | Unique Entities | Linear Primitives | Density | % Model Space | % Linework |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`REGION-01`** | `PRIMARY_ARCHITECTURAL_PLAN` | 6,938 × 16,275 mm | 411 | 396 | 0.0000 | 92.8% | 100.0% |

### Balanced 4-Bucket Model-Space Entity Reconciliation:

| Reconciliation Bucket | Entity Count | % of Model Space | Entity Types Included | Source Layers | Status |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **1. Assigned to Drawing Regions** | 411 | 92.8% | `LINE`: 391, `ARC`: 18, `LWPOLYLINE`: 2 | `0`: 178, `WINDOWS`: 48, `DOORS`: 183, `A520`: 2 | Active architectural plan geometry |
| **2. Annotation & Control Geometry** | 32 | 7.2% | `DIMENSION`: 20, `TEXT`: 12 | `0`: 20, `reinforcement`: 11, `text`: 1 | Dimensions, text, and leaders |
| **3. Excluded Non-Architectural Geometry** | 0 | 0.0% | None | None | Sheet borders / title blocks |
| **4. Unresolved Outliers** | 0 | 0.0% | None | None | Unassigned geometry |
| **Total Reconciled** | **443** | **100.0%** | Reconciled across 4 buckets | Fully balanced across layers | **`BALANCED (Discrepancy: 0)`** |

---

## 5. Detected Risks & Outlier Controls

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`MEDIUM`** | `LARGE_COORDINATE_OFFSET` | Primary architectural plan region centroid is offset by 20,549,895.5 mm from CAD origin. Large projected or survey-coordinate offset; coordinate reference system unknown. Coordinate normalization is recommended if numerical issues arise. |
| **`LOW`** | `REMOTE_CONTROL_POINTS_PRESENT` | Detected 20 remote control points (DIMENSION_BLOCK_INSERTION_BASE_POINT). Model-space graphical extents protected from inflation. |

### Outlier Control Point Provenance:

| Handle | Type | Layer | Role | Coordinates (mm) | Distance from Plan Centroid |
| :---: | :---: | :---: | :--- | :---: | :---: |
| `AD` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `E2` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `EF` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `101` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `10E` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `11B` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `128` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `135` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `142` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `214` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `27C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `29F` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `2B3` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `2C0` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `2CD` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `2E5` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `2F2` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `302` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `30F` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |
| `31C` | `DIMENSION` | `0` | `DIMENSION_BLOCK_INSERTION_BASE_POINT` | `[15,018,208.0, 6,934,757.9]` | `9,174,400.8 mm` |