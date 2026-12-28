# Laptop motherboard scaffold (PKG_35MM_LAPTOP)

Target chassis: HP 15.6" laptop shell, outer dimensions 359.8 x 236.0 mm, 15.6" display. Physical scaffold only.

## Contents
- `laptop_hp_15_6.kicad_pcb`: outline, 4-layer stackup, GND/VDD planes, placeholder footprints.
- `laptop_hp_15_6.kicad_sch`: stub with subsystem notes. **No circuit is designed yet.**
- `lib/OMI_Packages.pretty/PKG_35MM_LAPTOP.kicad_mod`: 35 x 35 mm package footprint, 1.0 mm pitch, 6-ring perimeter plus an exposed centre pad.

## Mechanical assumptions (all PLACEHOLDERS, verify with calipers)
| Item | Assumed | Verify |
|---|---|---|
| Chassis outer size | 359.8 x 236.0 mm (your figure) | Measure the shell |
| Display | 15.6 in (39.6 cm), 85 % screen-to-body ratio | Bezel width and display active area |
| Board outline | 280 x 180 mm, lower bay | Free area in the bay after battery, keyboard ribbon, touchpad, speakers, fan |
| Package | 35 x 35 mm, 1.0 mm pitch | Matches the routed die package export, not a real package |
| Heatsink/fan keepout | 80 x 80 mm centred on package | Heatsink and fan envelope, exhaust vent position |
| DC jack | 3P, left edge | Jack position in the chassis |
| USB-C power, USB-A x2 | rear edge | Port openings in the chassis |
| Audio jack | 5P, right edge | Jack position and speaker cutout |
| eDP FPC | 40P, top edge, locking | Display hinge flex path and cable length |
| Fan header | 4P | Fan connector position and cable routing |
| Mounting holes | M2.5-class, 4 corners at 5 mm inset (2.2 mm drill) | Standoff positions in the bay |

## Not included
- Circuit schematic, power tree, DDR or PCIe routing, eDP PHY integration, or ESD.
- Real connector footprints: the `OMI_Placeholder:*` footprints are generic pad rows.
- Pad-to-net assignments on the package; nets are not wired yet.
- Thermal analysis. Heatsink and fan placement are clearances only.

## Build
Open `laptop_hp_15_6.kicad_pro` in KiCad 8. The GND and VDD zones refill on first open. Confirm the placeholder dimensions before routing.
