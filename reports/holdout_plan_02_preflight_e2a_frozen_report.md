# Generalization Preflight Report: `holdout_plan_02.dxf`

**File**: `holdout_plan_02.dxf`  
**SHA-256**: `C604C32983ECCCC64E32A80484BDB986C8E6E803113E206AA7897721BF254486`  
**DXF Version**: `AC1032`  
**File Size**: `962,982 bytes`  
**Capability Classification**: **`SUPPORTED_WITH_LIMITATIONS`**  
**Safe-Stop Triggered**: **NO**  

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
| **Bounding Box** | `[15,018,208.0, -394,950.5]` to `[20,537,715.1, 6,934,757.9]` | mm |
| **Dimensions** | `5,519,507.1 mm × 7,329,708.3 mm` | Extents span |
| **Origin Offset** | `18,076,177.4 mm` | Large coordinate offset (>100m) |

---

## 2. Entity Accounting & Structure

- **Total Document Entities**: `900`
- **Model Space Entities**: `774`
- **Paper Space Entities**: `0` across `1` layouts
- **Block Definitions**: `14` blocks (126 sub-entities)
- **Linear CAD Primitives**: `716` (lines and polyline segments)
- **Accounting Balance**: `BALANCED`

### Entity Type Distribution:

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

## 4. Probable Drawing Regions

| Region ID | Classification | Width × Height (mm) | Entity Count | Density |
| :--- | :--- | :---: | :---: | :---: |
| **`REGION-01`** | `PRIMARY_ARCHITECTURAL_PLAN` | 16,000 × 14,000 mm | 774 | 0.0000 |

---

## 5. Detected Risks & Limitations

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`MEDIUM`** | `LARGE_COORDINATE_OFFSET` | Model geometry is offset by 18,076,177.4 mm from CAD origin (0,0). Possible geospatial or surveyor coordinates. |