#!/usr/bin/env python3
"""Generate two KiCad 8 PCB scaffolds for the OMI SoC packages.

Outputs (relative to the repo root):
  pcb/phone_tecno_spark_10c/   mobile motherboard for PKG_10MM_MOBILE
  pcb/laptop_hp_15_6/          laptop motherboard for PKG_35MM_LAPTOP

Each project contains a .kicad_pro, .kicad_pcb (4-layer stackup, outline,
GND/PWR planes, placeholder footprints), a .kicad_sch stub, package footprint
libraries (lib/*.pretty), and a README listing mechanical assumptions.

This is a physical scaffold, not a circuit design. Board outlines, connector
positions and keepouts are PLACEHOLDERS to be verified with calipers.
Stdlib only.
"""
import json
import math
import os
import uuid

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

# ---------------------------------------------------------------- helpers
def uid():
    return str(uuid.uuid4())


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def f(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# ---------------------------------------------------------- package footprints
def package_footprint(lib_name, side_mm, pitch_mm, ring, mount_note):
    """Square ball/pad grid with a perimeter ring of `ring` rows.

    Pad names follow BGA convention: letters for rows, numbers for columns.
    """
    n = int(math.floor(side_mm / pitch_mm))
    if n % 2 == 0:
        n -= 1  # odd count keeps a centre pad
    half = (n - 1) / 2.0
    pad = round(pitch_mm * 0.5, 3)

    def row_name(r):
        return chr(65 + r) if r < 26 else chr(64 + r // 26) + chr(65 + r % 26)

    lines = []
    lines.append(f'(footprint {q(lib_name)} (version 20240108) (generator "omi_gen")')
    lines.append('  (layer "F.Cu")')
    lines.append(f'  (descr {q(mount_note)})')
    lines.append(f'  (fp_text reference "U1" (at 0 {f(-side_mm/2 - 1.0)}) (layer "F.SilkS")')
    lines.append('    (effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'  (fp_text value {q(lib_name)} (at 0 {f(side_mm/2 + 1.0)}) (layer "F.Fab")')
    lines.append('    (effects (font (size 1 1) (thickness 0.15))))')
    # body outline (package boundary)
    h = side_mm / 2.0
    lines.append(f'  (fp_rect (start {f(-h)} {f(-h)}) (end {f(h)} {f(h)}) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))')
    lines.append(f'  (fp_rect (start {f(-h)} {f(-h)}) (end {f(h)} {f(h)}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))')
    count = 0
    for r in range(n):
        for c in range(n):
            in_ring = r < ring or r >= n - ring or c < ring or c >= n - ring
            if not in_ring:
                continue
            x = (c - half) * pitch_mm
            y = (r - half) * pitch_mm
            name = f"{row_name(r)}{c + 1}"
            lines.append(f'  (pad {q(name)} smd rect (at {f(round(x,4))} {f(round(y,4))}) (size {f(pad)} {f(pad)}) (layers "F.Cu" "F.Mask" "F.Paste"))')
            count += 1
    # exposed centre pad for power/thermal tie-in
    lines.append('  (pad "EP" smd rect (at 0 0) (size 4 4) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(')')
    return "\n".join(lines) + "\n", count + 1


def mounting_hole(ref, x, y):
    return (
        f'  (footprint "MountingHole:MountingHole_2.2mm_M2" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)})\n'
        f'    (property "Reference" {q(ref)} (at 0 -2.5 0) (layer "F.SilkS") (hide yes) (effects (font (size 1 1) (thickness 0.15))))\n'
        '    (pad "" np_thru_hole circle (at 0 0) (size 2.2 2.2) (drill 2.2) (layers "*.Cu" "*.Mask")))\n'
    )


def two_pad_cap(ref, x, y):
    return (
        f'  (footprint "Capacitor_SMD:C_0402_1005Metric" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)})\n'
        f'    (property "Reference" {q(ref)} (at 0 -1.2 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))\n'
        '    (pad "1" smd roundrect (at -0.48 0) (size 0.56 0.62) (layers "F.Cu" "F.Mask" "F.Paste"))\n'
        '    (pad "2" smd roundrect (at 0.48 0) (size 0.56 0.62) (layers "F.Cu" "F.Mask" "F.Paste")))\n'
    )


def connector(ref, label, x, y, pins, pitch, rot=0.0, width=8.0):
    """Generic placeholder connector: one row of `pins` SMD pads, labelled."""
    pads = []
    for i in range(pins):
        px = (i - (pins - 1) / 2.0) * pitch
        pads.append(
            f'    (pad "{i+1}" smd rect (at {f(round(px,3))} 0) (size {f(pitch*0.55)} 1.6) (layers "F.Cu" "F.Mask" "F.Paste"))'
        )
    return (
        f'  (footprint "OMI_Placeholder:CONN_{label}" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)} {f(rot)})\n'
        f'    (property "Reference" {q(ref)} (at 0 -2.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
        f'    (property "Value" {q(label)} (at 0 2.4 0) (layer "F.Fab") (hide yes) (effects (font (size 1 1) (thickness 0.15))))\n'
        + "\n".join(pads) + "\n"
        f'    (fp_rect (start {f(-width/2)} -1.8) (end {f(width/2)} 1.8) (stroke (width 0.1) (type solid)) (fill none) (layer "F.SilkS")))\n'
    )


def keepout(label, x0, y0, x1, y1):
    return (
        f'  (gr_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width 0.1) (type dash)) (fill none) (layer "F.Fab") (uuid "{uid()}"))\n'
        f'  (gr_text {q("KEEPOUT: " + label)} (at {f((x0+x1)/2)} {f((y0+y1)/2)} 0) (layer "F.Fab") (uuid "{uid()}")\n'
        '    (effects (font (size 1.2 1.2) (thickness 0.2))))\n'
    )


def plane_zone(net_id, net_name, layer, w, h, inset=1.0):
    pts = [(inset, inset), (w - inset, inset), (w - inset, h - inset), (inset, h - inset)]
    pts_s = " ".join(f"(xy {f(x)} {f(y)})" for x, y in pts)
    return (
        f'  (zone (net {net_id}) (net_name {q(net_name)}) (layer "{layer}") (uuid "{uid()}") (hatch edge 0.5)\n'
        '    (connect_pads (clearance 0.2))\n'
        '    (min_thickness 0.2) (filled_areas_thickness no)\n'
        '    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
        f'    (polygon (pts {pts_s})))\n'
    )


# ------------------------------------------------------------- board file
STACKUP = """    (stackup
      (layer "F.SilkS" (type "Top Silk Screen"))
      (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
      (layer "F.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 1" (type "prepreg") (thickness 0.2) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "In1.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 2" (type "core") (thickness 1.0) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "In2.Cu" (type "copper") (thickness 0.035))
      (layer "dielectric 3" (type "prepreg") (thickness 0.2) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
      (layer "B.Cu" (type "copper") (thickness 0.035))
      (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
      (layer "B.SilkS" (type "Bottom Silk Screen"))
      (copper_finish "None")
      (dielectric_constraints no))
"""

LAYERS = """  (layers
    (0 "F.Cu" signal)
    (1 "In1.Cu" signal)
    (2 "In2.Cu" signal)
    (31 "B.Cu" signal)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (44 "Edge.Cuts" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
"""


def board_file(title, w, h, parts, zones):
    nets = '  (net 0 "")\n  (net 1 "GND")\n  (net 2 "VDD")\n'
    outline = (
        f'  (gr_rect (start 0 0) (end {f(w)} {f(h)}) (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts") (uuid "{uid()}"))\n'
    )
    body = "".join(parts)
    return (
        '(kicad_pcb (version 20240108) (generator "omi_gen") (generator_version "1.0")\n'
        f'  (general (thickness 1.6) (legacy_teardrops no))\n'
        '  (paper "A4")\n'
        f'  (title_block (title {q(title)}) (rev "0.1") (comment 1 "PLACEHOLDER dimensions - verify with calipers"))\n'
        + LAYERS +
        '  (setup\n' + STACKUP + '    (pad_to_mask_clearance 0)\n  )\n'
        + nets + outline + body + "".join(zones) +
        ')\n'
    )


def schematic_stub(title, notes):
    text_items = []
    y = 30
    for n in notes:
        text_items.append(
            f'  (text {q(n)} (exclude_from_sim no) (at 30 {y} 0)\n'
            '    (effects (font (size 2 2)) (justify left)) (uuid ' + f'"{uid()}"' + '))\n'
        )
        y += 8
    return (
        '(kicad_sch (version 20231120) (generator "omi_gen") (generator_version "1.0")\n'
        f'  (uuid "{uid()}")\n'
        '  (paper "A3")\n'
        f'  (title_block (title {q(title)}) (rev "0.1") (comment 1 "Schematic NOT designed yet - placeholder notes only"))\n'
        '  (lib_symbols)\n'
        + "".join(text_items) +
        '  (sheet_instances (path "/" (page "1")))\n'
        ')\n'
    )


def project_json(name):
    return json.dumps({
        "meta": {"filename": f"{name}.kicad_pro", "version": 1},
        "board": {"design_settings": {}, "layer_presets": [], "viewports": []},
        "boards": [],
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.2,
                                      "track_width": 0.2, "via_diameter": 0.6,
                                      "via_drill": 0.3}],
                         "meta": {"version": 3}},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [],
        "text_variables": {},
    }, indent=2) + "\n"


# --------------------------------------------------------------- projects
def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


def phone():
    name = "phone_tecno_spark_10c"
    d = os.path.join(ROOT, "pcb", name)
    W, H = 150.0, 70.0           # PLACEHOLDER board outline (verify)
    cx, cy = 75.0, 35.0          # package centre
    fp_text, n_pads = package_footprint(
        "PKG_10MM_MOBILE", 10.0, 0.8, ring=3,
        mount_note="10 x 10 mm mobile package placeholder, 0.8 mm pitch, 3-ring perimeter")
    write(os.path.join(d, "lib", "OMI_Packages.pretty", "PKG_10MM_MOBILE.kicad_mod"), fp_text)

    parts = []
    parts.append(
        f'  (footprint "OMI_Packages:PKG_10MM_MOBILE" (layer "F.Cu") (uuid "{uid()}") (at {f(cx)} {f(cy)})\n'
        '    (property "Reference" "U1" (at 0 -7 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
        '    (property "Value" "PKG_10MM_MOBILE" (at 0 7 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n')
    # inline pads copied from the .kicad_mod body (pad lines only)
    for line in fp_text.splitlines():
        if line.strip().startswith("(pad "):
            parts.append("  " + line.strip() + "\n")
    parts.append("  )\n")
    # power decoupling near the package
    for i, (x, y) in enumerate([(cx - 7, cy - 6), (cx - 7, cy), (cx - 7, cy + 6),
                                (cx + 7, cy - 6), (cx + 7, cy), (cx + 7, cy + 6)]):
        parts.append(two_pad_cap(f"C{i+1}", x, y))
    parts.append(connector("J1", "BATTERY_2P", 6, cy, 2, 2.0, rot=90))
    parts.append(connector("J2", "USB_C_16P", cx, H - 4, 16, 0.5, width=9.0))
    parts.append(connector("J3", "DISPLAY_FPC_40P", cx, 4, 40, 0.5, width=40.0))
    parts.append(connector("J4", "AUDIO_SPK_2P", W - 6, cy, 2, 2.0, rot=90))
    for i, (x, y) in enumerate([(5, 5), (W - 5, 5), (5, H - 5), (W - 5, H - 5)]):
        parts.append(mounting_hole(f"H{i+1}", x, y))
    parts.append(keepout("battery/antenna", 0, 22, 14, 48))
    zones = [plane_zone(1, "GND", "In1.Cu", W, H), plane_zone(2, "VDD", "In2.Cu", W, H)]
    write(os.path.join(d, f"{name}.kicad_pcb"),
          board_file("Phone motherboard (PKG_10MM_MOBILE)", W, H, parts, zones))
    write(os.path.join(d, f"{name}.kicad_pro"), project_json(name))
    write(os.path.join(d, f"{name}.kicad_sch"), schematic_stub(
        "Phone motherboard", [
            "Battery connector J1 (2P placeholder)",
            "USB-C charge/data J2 (16P placeholder, verify pinout)",
            "PMIC and power-rail decoupling (C1-C6 placeholders)",
            "Display MIPI FPC J3 (40P placeholder)",
            "Audio/speaker pads J4",
            "Mounting holes H1-H4 and keepouts (battery, antenna)",
        ]))
    write(os.path.join(d, "README.md"), README_PHONE)
    return d


def laptop():
    name = "laptop_hp_15_6"
    d = os.path.join(ROOT, "pcb", name)
    W, H = 280.0, 180.0          # PLACEHOLDER lower-bay board outline (verify)
    cx, cy = 200.0, 110.0        # package near exhaust zone (right side)
    fp_text, n_pads = package_footprint(
        "PKG_35MM_LAPTOP", 35.0, 1.0, ring=6,
        mount_note="35 x 35 mm laptop package placeholder, 1.0 mm pitch, 6-ring perimeter")
    write(os.path.join(d, "lib", "OMI_Packages.pretty", "PKG_35MM_LAPTOP.kicad_mod"), fp_text)

    parts = []
    parts.append(
        f'  (footprint "OMI_Packages:PKG_35MM_LAPTOP" (layer "F.Cu") (uuid "{uid()}") (at {f(cx)} {f(cy)})\n'
        '    (property "Reference" "U1" (at 0 -20 0) (layer "F.SilkS") (effects (font (size 1.5 1.5) (thickness 0.2))))\n'
        '    (property "Value" "PKG_35MM_LAPTOP" (at 0 20 0) (layer "F.Fab") (effects (font (size 1.5 1.5) (thickness 0.2))))\n')
    for line in fp_text.splitlines():
        if line.strip().startswith("(pad "):
            parts.append("  " + line.strip() + "\n")
    parts.append("  )\n")
    # decoupling ring around package
    k = 0
    for ang in range(0, 360, 30):
        r = 22.0
        x = cx + r * math.cos(math.radians(ang))
        y = cy + r * math.sin(math.radians(ang))
        k += 1
        parts.append(two_pad_cap(f"C{k}", round(x, 2), round(y, 2)))
    parts.append(connector("J1", "DC_JACK_3P", 6, 40, 3, 2.5, rot=90, width=10))
    parts.append(connector("J2", "USB_C_PWR_24P", 60, H - 4, 24, 0.5, width=9.0))
    parts.append(connector("J3", "USB_A_X2", 110, H - 4, 8, 1.0, width=14.0))
    parts.append(connector("J4", "AUDIO_JACK_5P", W - 6, 30, 5, 1.5, rot=90, width=10))
    parts.append(connector("J5", "EDP_FPC_40P_LOCK", 140, 4, 40, 0.5, width=40.0))
    parts.append(connector("J6", "FAN_4P", 230, 150, 4, 2.54, width=12.0))
    for i, (x, y) in enumerate([(5, 5), (W - 5, 5), (5, H - 5), (W - 5, H - 5)]):
        parts.append(mounting_hole(f"H{i+1}", x, y))
    # exhaust / heatsink clearance over the package
    parts.append(keepout("heatsink + fan clearance", cx - 40, cy - 40, cx + 40, cy + 40))
    parts.append(keepout("battery/keyboard ribbon", 0, 60, 50, 150))
    zones = [plane_zone(1, "GND", "In1.Cu", W, H), plane_zone(2, "VDD", "In2.Cu", W, H)]
    write(os.path.join(d, f"{name}.kicad_pcb"),
          board_file("Laptop motherboard (PKG_35MM_LAPTOP)", W, H, parts, zones))
    write(os.path.join(d, f"{name}.kicad_pro"), project_json(name))
    write(os.path.join(d, f"{name}.kicad_sch"), schematic_stub(
        "Laptop motherboard", [
            "DC power input J1 (placeholder)",
            "USB-C power and USB-A x2 J2, J3 (placeholders)",
            "Audio jack J4, eDP display FPC J5 (locked on perimeter)",
            "Cooling fan header J6 (4P placeholder)",
            "Decoupling ring C1-C12 around PKG_35MM_LAPTOP",
            "Mounting holes H1-H4; heatsink/fan keepout over package",
        ]))
    write(os.path.join(d, "README.md"), README_LAPTOP)
    return d


README_PHONE = """# Phone motherboard scaffold (PKG_10MM_MOBILE)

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
"""

README_LAPTOP = """# Laptop motherboard scaffold (PKG_35MM_LAPTOP)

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
"""

TOP_README = """# OMI PCBs

KiCad 8 physical scaffolds for the OMI SoC packages, generated by `tools/gen_kicad_pcbs.py`.

- `pcb/phone_tecno_spark_10c/`: mobile motherboard for PKG_10MM_MOBILE
- `pcb/laptop_hp_15_6/`: laptop motherboard for PKG_35MM_LAPTOP

Regenerate with `python3 tools/gen_kicad_pcbs.py` (stdlib only).

All board outlines, connector positions and keepouts are placeholders. Circuit schematics are not designed yet. Verify the mechanical assumptions in each project README before ordering boards.
"""


def main():
    write(os.path.join(ROOT, "README.md"), TOP_README)
    print("wrote", phone())
    print("wrote", laptop())


if __name__ == "__main__":
    main()
