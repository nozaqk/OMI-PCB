# Phone motherboard scaffold (PKG_10MM_MOBILE)

Target chassis: Tecno Spark 10C shell. Physical scaffold only.

## Contents
- `phone_tecno_spark_10c.kicad_pcb`: outline, 4-layer stackup, GND/VDD planes, placeholder footprints.
- `phone_tecno_spark_10c.kicad_sch`: stub with subsystem notes. **No circuit is designed yet.**
- `lib/OMI_Packages.pretty/PKG_10MM_MOBILE.kicad_mod`: 10 x 10 mm package footprint, 0.8 mm pitch, 3-ring perimeter plus an exposed centre pad.

## Mechanical assumptions (all PLACEHOLDERS, verify with calipers)
| Item | Assumed | Verify |
|---|---|---|
| Board outline | 150 x 70 mm | Tecno Spark 10C internal board area and battery clearance |
| Board thickness | 1.6 mm | Shell internal clearance |
| Package | 10 x 10 mm, pitch 0.8 mm | Matches the routed die package export, not a real package |
| Package ball/pad pitch | 0.8 mm (placeholder) | Real package datasheet |
| Battery connector | 2P, board-edge left | Battery contact position in the shell |
| USB-C | 16P, bottom edge centre | Port opening position and tolerance |
| Display FPC | 40P, top edge centre | Display flex exit position |
| Mounting holes | M2 (2.2 mm), 4 corners at 5 mm inset | Standoff positions in the shell |
| Keepouts | battery and antenna zones | Antenna clearance per the shell's RF spec |

## Not included
- Circuit schematic, PMIC selection, power tree, MIPI routing, and ESD.
- Real connector footprints: the `OMI_Placeholder:*` footprints are generic pad rows.
- Pad-to-net assignments on the package; nets are not wired yet.

## Build
Open `phone_tecno_spark_10c.kicad_pro` in KiCad 8. The GND and VDD zones refill on first open. Confirm the placeholder dimensions before routing.
