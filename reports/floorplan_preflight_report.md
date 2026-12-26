# Generalization Preflight Report: `floorplan.dxf`

**File**: `floorplan.dxf`  
**SHA-256**: `C83E96FD94DFB42EDF14299F21172CF781B82852C20AF565718C081EBBEF7786`  
**DXF Version**: `AC1024`  
**File Size**: `20,345 bytes`  
**Capability Classification**: **`DIAGNOSTIC_ONLY`**  
**Safe-Stop Triggered**: **NO**  

---

## Executive Summary

Preflight inspection was performed on `floorplan.dxf` in diagnostic shadow mode prior to wall or opening reconstruction.

### Classification Rationale:
- Sparse linear geometry (11 linear primitives). Insufficient density for automated wall assembly.

---

## 1. Units, Scale & Coordinate Extents

| Attribute | Value | Assessment |
| :--- | :--- | :--- |
| **Detected Unit** | `millimetres` | Conversion Factor: `1.0x` to mm |
| **Unit Confidence** | **`HIGH`** | $INSUNITS: `4`, $MEASUREMENT: `1` |
| **Bounding Box** | `[0.0, 0.0]` to `[5,000.0, 4,000.0]` | mm |
| **Dimensions** | `5,000.0 mm × 4,000.0 mm` | Extents span |
| **Origin Offset** | `3,201.6 mm` | Local CAD origin |

---

## 2. Entity Accounting & Structure

- **Total Document Entities**: `11`
- **Model Space Entities**: `11`
- **Paper Space Entities**: `0` across `1` layouts
- **Block Definitions**: `0` blocks (0 sub-entities)
- **Linear CAD Primitives**: `11` (lines and polyline segments)
- **Accounting Balance**: `BALANCED`

### Entity Type Distribution:

| DXF Entity Type | Count | Percentage of Model Space |
| :--- | :---: | :---: |
| **`LINE`** | 11 | 100.0% |

---

## 3. Geometric Orientations & Recurring Wall Offsets

- **Dominant Orientation Angles**: `0.0°, 90.0°`
- **Principal Orthogonal Axes**: `0.0°, 90.0°`
- **Plan Rotation Offset**: `0.00°`
- **Orthogonality Index**: `1.000` (Predominantly Orthogonal)

### Discovered Recurring Parallel-Offset Clusters:

*No recurring parallel-offset clusters discovered between 50mm and 650mm.*

---

## 4. Probable Drawing Regions

| Region ID | Classification | Width × Height (mm) | Entity Count | Density |
| :--- | :--- | :---: | :---: | :---: |
| **`REGION-01`** | `PRIMARY_ARCHITECTURAL_PLAN` | 5,000 × 4,000 mm | 11 | 0.0000 |

---

## 5. Detected Risks & Limitations

| Severity | Category | Description |
| :---: | :--- | :--- |
| **`HIGH`** | `NO_RECURRING_WALL_THICKNESS` | No recurring parallel-offset clusters detected between 50mm and 600mm. Wall face pairing requires dynamic candidate discovery. |