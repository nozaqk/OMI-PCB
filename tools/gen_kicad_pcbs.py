#!/usr/bin/env python3
"""Generate KiCad 8 projects for the two OMI motherboards.

Outputs (relative to the repo root):
  pcb/phone_tecno_spark_10c/   mobile motherboard for PKG_10MM_MOBILE
  pcb/laptop_hp_15_6/          laptop motherboard for PKG_35MM_LAPTOP

Each project gets:
  .kicad_sch   one sheet, generic symbols, nets connected by local labels
               placed exactly on pin endpoints (no hand-drawn wires)
  .kicad_pcb   4-layer board, footprints with pad->net assignments taken from
               the SAME netlist as the schematic, GND and rail planes
  .kicad_pro   project file
  lib/         package footprint libraries (outline + pad grid, no nets)
  README.md    netlist summary, power tree, provisional-part notes

Single source of truth: every board is described once in the BOARDS data
below. The schematic and the PCB are both generated from it, so net names
and pad assignments cannot drift apart.

Everything here is PROVISIONAL:
  - package pad maps are sequential placeholders (rows A..n, grouped by net)
  - PMIC / buck / PD / OR-ing parts are generic labelled blocks, not selected
    parts; each needs a datasheet check before ordering
  - connector pinouts are placeholders
  - no signal routing; nets appear as ratsnest until routed in KiCad
  - not run through KiCad ERC/DRC (KiCad is not installed in the generator)

Stdlib only.
"""
import json
import math
import os
import uuid

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

PIN_X = 7.62          # pin connection point, distance from symbol origin (mm)
PIN_LEN = 2.54
SCH_PITCH = 2.54      # schematic pin pitch (mm)
BODY_HW = 5.08        # symbol body half-width (mm)
FONT = "(effects (font (size 1.27 1.27)))"


# ----------------------------------------------------------------- helpers
def uid():
    return str(uuid.uuid4())


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def f(v):
    if isinstance(v, float):
        s = f"{v:.4f}".rstrip("0").rstrip(".")
        return "0" if s in ("", "-0") else s
    return str(v)


def row_name(r):
    return chr(65 + r) if r < 26 else chr(64 + r // 26) + chr(65 + r % 26)


class Netlist:
    """Net name -> KiCad net id. GND is always net 1; 'no net' is net 0."""

    def __init__(self):
        self.ids = {"GND": 1}

    def add(self, name):
        if name is not None and name not in self.ids:
            self.ids[name] = len(self.ids) + 1
        return name

    def id(self, name):
        return 0 if name is None else self.ids[self.add(name)]

    def all_nets(self):
        return sorted(self.ids.items(), key=lambda kv: kv[1])


# ----------------------------------------------------------- package grid
def pkg_grid(side, pitch, ring):
    """Square pad grid with a `ring`-deep perimeter. Returns [(name, x, y)]."""
    n = int(math.floor(side / pitch))
    if n % 2 == 0:
        n -= 1
    half = (n - 1) / 2.0
    pads = []
    for r in range(n):
        for c in range(n):
            if r < ring or r >= n - ring or c < ring or c >= n - ring:
                pads.append((f"{row_name(r)}{c + 1}",
                             round((c - half) * pitch, 4),
                             round((r - half) * pitch, 4)))
    return pads


def assign_pads(pads, plan):
    """plan: [(net, count)]. Fills ring pads in row-major order (top edge first)."""
    out, it = {}, iter(pads)
    for net, count in plan:
        for _ in range(count):
            p = next(it, None)
            if p is None:
                raise ValueError("pad plan exceeds available ring pads")
            out[p[0]] = net
    return out


def package_lib_file(lib_name, side, pitch, ring, pads, note):
    """Library footprint: outline + pad grid, no net assignment."""
    h = side / 2.0
    lines = [f'(footprint {q(lib_name)} (version 20240108) (generator "omi_gen")',
             '  (layer "F.Cu")',
             f"  (descr {q(note)})",
             f'  (fp_text reference "U1" (at 0 {f(-h - 1.0)}) (layer "F.SilkS") {FONT})',
             f'  (fp_text value {q(lib_name)} (at 0 {f(h + 1.0)}) (layer "F.Fab") {FONT})',
             f'  (fp_rect (start {f(-h)} {f(-h)}) (end {f(h)} {f(h)}) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
             f'  (fp_rect (start {f(-h)} {f(-h)}) (end {f(h)} {f(h)}) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))']
    pad = round(pitch * 0.5, 3)
    for name, x, y in pads:
        lines.append(f'  (pad {q(name)} smd rect (at {f(x)} {f(y)}) (size {f(pad)} {f(pad)}) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append('  (pad "EP" smd rect (at 0 0) (size 4 4) (layers "F.Cu" "F.Mask" "F.Paste"))')
    lines.append(")")
    return "\n".join(lines) + "\n"


# -------------------------------------------------------- PCB footprints
def pad_line(num, x, y, w, h, nl, net, layers='"F.Cu" "F.Mask" "F.Paste"', shape="rect"):
    return (f'    (pad {q(num)} smd {shape} (at {f(x)} {f(y)}) (size {f(w)} {f(h)}) '
            f'(layers {layers}) (net {nl.id(net)} {q(net or "")}))\n')


def connector_fp(nl, ref, label, x, y, nets, pitch, rot, width):
    n = len(nets)
    body = [f'  (footprint "OMI_Placeholder:CONN_{label}" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)} {f(rot)})\n',
            f'    (property "Reference" {q(ref)} (at 0 -2.2 0) (layer "F.SilkS") {FONT})\n',
            f'    (property "Value" {q(label)} (at 0 2.4 0) (layer "F.Fab") (hide yes) {FONT})\n',
            f'    (fp_rect (start {f(-width / 2)} -1.8) (end {f(width / 2)} 1.8) (stroke (width 0.1) (type solid)) (fill none) (layer "F.SilkS"))\n']
    for i, net in enumerate(nets):
        px = (i - (n - 1) / 2.0) * pitch
        body.append(pad_line(str(i + 1), round(px, 3), 0, pitch * 0.55, 1.6, nl, net))
    body.append("  )\n")
    return "".join(body)


def ic_fp(nl, ref, label, x, y, nets):
    """Generic IC block: first half of pins on the left column, rest on the right."""
    n = len(nets)
    k = math.ceil(n / 2)
    rows_h = max(k, n - k) * 1.0
    body = [f'  (footprint "OMI_Placeholder:IC_{label}" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)})\n',
            f'    (property "Reference" {q(ref)} (at 0 {f(-rows_h / 2 - 1.5)} 0) (layer "F.SilkS") {FONT})\n',
            f'    (property "Value" {q(label)} (at 0 {f(rows_h / 2 + 1.5)} 0) (layer "F.Fab") (hide yes) {FONT})\n',
            f'    (fp_rect (start -3 {f(-rows_h / 2 - 0.5)}) (end 3 {f(rows_h / 2 + 0.5)}) (stroke (width 0.1) (type solid)) (fill none) (layer "F.SilkS"))\n']
    for i, net in enumerate(nets):
        if i < k:
            px, py = -3.0 - 0.3, (i - (k - 1) / 2.0) * 1.0
        else:
            j = i - k
            px, py = 3.0 + 0.3, (j - (n - k - 1) / 2.0) * 1.0
        body.append(pad_line(str(i + 1), round(px, 3), round(py, 3), 0.6, 0.9, nl, net))
    body.append("  )\n")
    return "".join(body)


def cap_fp(nl, ref, x, y, nets):
    body = [f'  (footprint "Capacitor_SMD:C_0402_1005Metric" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)})\n',
            f'    (property "Reference" {q(ref)} (at 0 -1.2 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))\n']
    body.append(pad_line("1", -0.48, 0, 0.56, 0.62, nl, nets[0], shape="roundrect"))
    body.append(pad_line("2", 0.48, 0, 0.56, 0.62, nl, nets[1], shape="roundrect"))
    body.append("  )\n")
    return "".join(body)


def mounting_hole(ref, x, y):
    return (f'  (footprint "MountingHole:MountingHole_2.2mm_M2" (layer "F.Cu") (uuid "{uid()}") (at {f(x)} {f(y)})\n'
            f'    (property "Reference" {q(ref)} (at 0 -2.5 0) (layer "F.SilkS") (hide yes) {FONT})\n'
            '    (pad "" np_thru_hole circle (at 0 0) (size 2.2 2.2) (drill 2.2) (layers "*.Cu" "*.Mask")))\n')


def keepout(label, x0, y0, x1, y1):
    return (f'  (gr_rect (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) (stroke (width 0.1) (type dash)) (fill none) (layer "F.Fab") (uuid "{uid()}"))\n'
            f'  (gr_text {q("KEEPOUT: " + label)} (at {f((x0 + x1) / 2)} {f((y0 + y1) / 2)} 0) (layer "F.Fab") (uuid "{uid()}")\n'
            f'    {FONT})\n')


def package_fp(nl, pkg, cx, cy, assign):
    lines = [f'  (footprint "OMI_Packages:{pkg["lib"]}" (layer "F.Cu") (uuid "{uid()}") (at {f(cx)} {f(cy)})\n',
             f'    (property "Reference" "U1" (at 0 {f(-pkg["side"] / 2 - 1.5)} 0) (layer "F.SilkS") {FONT})\n',
             f'    (property "Value" {q(pkg["lib"])} (at 0 {f(pkg["side"] / 2 + 1.5)} 0) (layer "F.Fab") {FONT})\n']
    pad = round(pkg["pitch"] * 0.5, 3)
    for name, x, y in pkg["pads"]:
        lines.append(pad_line(name, x, y, pad, pad, nl, assign.get(name)))
    lines.append(pad_line("EP", 0, 0, 4, 4, nl, "GND"))
    lines.append("  )\n")
    return "".join(lines)


def plane_zone(nid, name, layer, w, h, inset=1.0):
    pts = [(inset, inset), (w - inset, inset), (w - inset, h - inset), (inset, h - inset)]
    pts_s = " ".join(f"(xy {f(x)} {f(y)})" for x, y in pts)
    return (f'  (zone (net {nid}) (net_name {q(name)}) (layer "{layer}") (uuid "{uid()}") (hatch edge 0.5)\n'
            '    (connect_pads (clearance 0.2))\n'
            '    (min_thickness 0.2) (filled_areas_thickness no)\n'
            '    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
            f'    (polygon (pts {pts_s})))\n')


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


def pcb_file(title, W, H, nl, body, zones):
    nets = "".join(f"  (net {i} {q(n)})\n" for n, i in nl.all_nets())
    outline = (f'  (gr_rect (start 0 0) (end {f(W)} {f(H)}) (stroke (width 0.1) (type default)) (fill none) '
               f'(layer "Edge.Cuts") (uuid "{uid()}"))\n')
    return ('(kicad_pcb (version 20240108) (generator "omi_gen") (generator_version "8.0")\n'
            '  (general (thickness 1.6) (legacy_teardrops no))\n'
            '  (paper "A3")\n'
            f'  (title_block (title {q(title)}) (rev "0.2") (comment 1 "PROVISIONAL: pad maps, parts and dimensions need verification"))\n'
            + LAYERS +
            "  (setup\n" + STACKUP + "    (pad_to_mask_clearance 0)\n  )\n"
            + nets + outline + body + "".join(zones) + ")\n")


# -------------------------------------------------------- schematic
class Comp:
    """A placed component. kind: conn | cap | ic | pkg.

    pins: list of net names (None = unconnected) for conn/cap/ic, numbered
          1..n in order. For pkg: list of (pad_name, net) for assigned pads.
    """

    def __init__(self, ref, kind, value, pins, x, y, rot=0.0, pcb_pitch=None, pcb_width=None):
        self.ref, self.kind, self.value, self.pins = ref, kind, value, pins
        self.x, self.y, self.rot = x, y, rot
        self.pcb_pitch, self.pcb_width = pcb_pitch, pcb_width

    def pin_list(self):
        if self.kind == "pkg":
            return list(self.pins)
        return [(str(i + 1), n) for i, n in enumerate(self.pins)]

    def sides(self):
        pl = self.pin_list()
        if self.kind in ("ic", "pkg"):
            k = math.ceil(len(pl) / 2)
            return pl[:k], pl[k:]
        return pl, []

    def hh(self):
        L, R = self.sides()
        return max(len(L), len(R), 1) * SCH_PITCH / 2 + 1.27

    def ref_prefix(self):
        return {"conn": "J", "cap": "C", "ic": "U", "pkg": "U"}[self.kind]


def lib_symbol(c):
    L, R = c.sides()
    hh = c.hh()
    out = [f'  (symbol "OMI:{c.ref}" (pin_names (offset 1.016) hide) (exclude_from_sim no) (in_bom yes) (on_board yes)',
           f'    (property "Reference" {q(c.ref_prefix())} (at 0 0 0) {FONT})',
           f'    (property "Value" {q(c.value)} (at 0 0 0) {FONT})',
           f'    (symbol "{c.ref}_0_1" (rectangle (start {f(-BODY_HW)} {f(hh)}) (end {f(BODY_HW)} {f(-hh)}) (stroke (width 0.254) (type default)) (fill (type background))))',
           f'    (symbol "{c.ref}_1_1"']
    for side, sign, angle in ((L, -1, 0), (R, 1, 180)):
        k = len(side)
        for i, (num, _) in enumerate(side):
            py = ((k - 1) / 2.0 - i) * SCH_PITCH
            out.append(f'      (pin passive line (at {f(sign * PIN_X)} {f(py)} {angle}) (length {f(PIN_LEN)}) '
                       f'(name "~" {FONT}) (number {q(num)} {FONT}))')
    out.append("    )")
    out.append("  )")
    return "\n".join(out) + "\n"


def placed_symbol(c, X, Y):
    L, R = c.sides()
    hh = c.hh()
    lines = [f'  (symbol (lib_id "OMI:{c.ref}") (at {f(X)} {f(Y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {q(uid())})',
             f'    (property "Reference" {q(c.ref)} (at {f(X)} {f(Y - hh - 2.54)} 0) {FONT})',
             f'    (property "Value" {q(c.value)} (at {f(X)} {f(Y + hh + 2.54)} 0) {FONT})']
    for num, _ in c.pin_list():
        lines.append(f'    (pin {q(num)} (uuid {q(uid())}))')
    lines.append("  )")
    for side, sign in ((L, -1), (R, 1)):
        k = len(side)
        for i, (num, net) in enumerate(side):
            py = ((k - 1) / 2.0 - i) * SCH_PITCH
            x, y = X + sign * PIN_X, Y - py
            if net is None:
                lines.append(f'  (no_connect (at {f(x)} {f(y)}) (uuid {q(uid())}))')
            else:
                just = "right" if sign < 0 else "left"
                lines.append(f'  (label {q(net)} (at {f(x)} {f(y)} 0) (fields_autoplaced yes) '
                             f'(effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {q(uid())}))')
    return "\n".join(lines) + "\n"


def schematic(title, paper_w, paper_h, paper, comps, notes):
    """Lay components out in shelves on the sheet, then emit symbols and labels."""
    lib = "".join(lib_symbol(c) for c in comps)
    body = []
    x, y, rowh = 40.0, 50.0, 0.0
    for c in comps:
        slot_w = 60.0
        if x + slot_w > paper_w - 20:
            x, y = 40.0, y + rowh + 15.0
            rowh = 0.0
        X = x + 15.0
        Y = y + c.hh()
        body.append(placed_symbol(c, round(X, 2), round(Y, 2)))
        x += slot_w
        rowh = max(rowh, 2 * c.hh())
    note_lines = []
    for i, n in enumerate(notes):
        note_lines.append(f'  (text {q(n)} (exclude_from_sim no) (at 40 {f(25 + i * 2.54)} 0) (effects (font (size 1.8 1.8)) (justify left)) (uuid {q(uid())}))\n')
    return ('(kicad_sch (version 20231120) (generator "omi_gen") (generator_version "8.0")\n'
            f'  (uuid {q(uid())})\n'
            f'  (paper {q(paper)})\n'
            f'  (title_block (title {q(title)}) (rev "0.2") (comment 1 "PROVISIONAL: generic blocks, verify parts before ordering"))\n'
            '  (lib_symbols\n' + lib + '  )\n'
            + "".join(note_lines) + "".join(body)
            + '  (sheet_instances (path "/" (page "1")))\n)\n')


def project_json(name):
    return json.dumps({
        "meta": {"filename": f"{name}.kicad_pro", "version": 1},
        "board": {"design_settings": {}, "layer_presets": [], "viewports": []},
        "boards": [],
        "net_settings": {"classes": [{"name": "Default", "clearance": 0.2, "track_width": 0.2,
                                      "via_diameter": 0.6, "via_drill": 0.3}], "meta": {"version": 3}},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [], "text_variables": {},
    }, indent=2) + "\n"


# ------------------------------------------------------------ board data
def build_phone():
    W, H = 150.0, 70.0
    cx, cy = 75.0, 35.0
    pkg = dict(lib="PKG_10MM_MOBILE", side=10.0, pitch=0.8, ring=3,
               pads=pkg_grid(10.0, 0.8, 3))
    power = [("GND", 24), ("V1V8", 12), ("V3V3", 12)]
    signals = ["DSI_CLK_P", "DSI_CLK_N", "DSI_D0_P", "DSI_D0_N", "DSI_D1_P", "DSI_D1_N",
               "DSI_D2_P", "DSI_D2_N", "DSI_D3_P", "DSI_D3_N", "DISP_RST_N", "DISP_PWM",
               "DISP_EN", "USB_DP", "USB_DN", "CC1", "CC2", "SPK_P", "SPK_N", "I2S_BCLK",
               "I2S_LRCK", "I2S_DOUT", "UART_TX", "UART_RX", "SPI_SCLK", "SPI_MOSI",
               "SPI_MISO", "SPI_CS_N", "I2C_SDA", "I2C_SCL", "SYS_RST_N", "CLK_REF_IN",
               "SWCLK", "SWDIO"]
    plan = power + [(s, 1) for s in signals]
    assign = assign_pads(pkg["pads"], plan)
    pkg_pins = [(n, assign[n]) for n, _, _ in pkg["pads"] if n in assign]
    dsp = ["GND", "V3V3", "V3V3", "DISP_RST_N", "DISP_PWM", "DISP_EN", "GND",
           "DSI_CLK_P", "DSI_CLK_N", "GND", "DSI_D0_P", "DSI_D0_N", "GND",
           "DSI_D1_P", "DSI_D1_N", "GND", "DSI_D2_P", "DSI_D2_N", "GND",
           "DSI_D3_P", "DSI_D3_N"] + [None] * 19
    usbc = ["VBUS", "VBUS", "CC1", "CC2", "USB_DP", "USB_DN", "SBU1", "SBU2",
            "GND", "GND", "GND", "GND", "VBUS", "VBUS", "GND", "GND"]
    comps = [
        Comp("J1", "conn", "BATTERY_2P", ["BAT_P", "GND"], 6, cy, 90, 2.0, 6.0),
        Comp("J2", "conn", "USB_C_16P", usbc, cx, H - 4, 0, 0.5, 9.0),
        Comp("J3", "conn", "DISPLAY_FPC_40P", dsp, cx, 4, 0, 0.5, 40.0),
        Comp("J4", "conn", "AUDIO_SPK_2P", ["SPK_P", "SPK_N"], W - 6, cy, 90, 2.0, 6.0),
        Comp("J5", "conn", "DEBUG_HDR_10P",
             ["UART_TX", "UART_RX", "SPI_SCLK", "SPI_MOSI", "SPI_MISO", "SPI_CS_N",
              "SWCLK", "SWDIO", "SYS_RST_N", "CLK_REF_IN"], 120, H - 4, 0, 2.0, 20.0),
        Comp("J6", "conn", "AUDIO_I2S_4P", ["I2S_BCLK", "I2S_LRCK", "I2S_DOUT", "GND"],
             140, 60, 0, 2.0, 8.0),
        Comp("U1", "pkg", "PKG_10MM_MOBILE", pkg_pins, cx, cy),
        Comp("U2", "ic", "PMIC_CHG_PATH_PROVISIONAL",
             ["VBUS", "BAT_P", "GND", None, "I2C_SDA", "I2C_SCL", "VSYS", "GND", None],
             35, cy),
        Comp("U3", "ic", "BUCK_1V8_PROVISIONAL", ["VSYS", "V1V8", "GND", "VSYS", None, "V1V8"],
             35, 52),
        Comp("U4", "ic", "BUCK_3V3_PROVISIONAL", ["VSYS", "V3V3", "GND", "VSYS", None, "V3V3"],
             35, 18),
    ]
    caps = [("C1", "V1V8"), ("C2", "V1V8"), ("C3", "V1V8"),
            ("C4", "V3V3"), ("C5", "V3V3"), ("C6", "V3V3")]
    for i, (ref, rail) in enumerate(caps):
        x = cx - 7 if i < 3 else cx + 7
        y = cy + (i % 3 - 1) * 6
        comps.append(Comp(ref, "cap", "DECOUPLE_100N", [rail, "GND"], x, y))
    return dict(
        name="phone_tecno_spark_10c", title="Phone motherboard (PKG_10MM_MOBILE)",
        W=W, H=H, cx=cx, cy=cy, pkg=pkg, assign=assign, comps=comps,
        paper="A1", paper_w=841, paper_h=594, plane2="V1V8",
        rails=["VBAT", "VBUS", "VSYS", "V3V3", "V1V8"],
        notes=[
            "PROVISIONAL phone motherboard: power tree, PMIC and pad maps are placeholders",
            "Battery J1 -> PMIC U2 (charge + power path) -> VSYS -> buck U3 (1V8 core/IO) and U4 (3V3 peripherals)",
            "USB-C J2 VBUS -> PMIC VBUS input; CC1/CC2/USB_DP/USB_DN are on the connector and the package",
            "Package U1 pads are assigned sequentially on the 10x10 mm ring; only assigned pads are drawn",
            "Local labels on pin ends connect nets; unconnected pins are marked no-connect",
            "Parts marked PROVISIONAL need datasheet verification before ordering",
        ],
        pcb_notes={
            "phone": True,
        },
        mounting=[(5, 5), (150 - 5, 5), (5, 70 - 5), (150 - 5, 70 - 5)],
        keepouts=[("battery/antenna", 0, 22, 14, 48)],
        bulk=[],
    )


def build_laptop():
    W, H = 280.0, 180.0
    cx, cy = 200.0, 110.0
    pkg = dict(lib="PKG_35MM_LAPTOP", side=35.0, pitch=1.0, ring=6,
               pads=pkg_grid(35.0, 1.0, 6))
    power = [("GND", 80), ("V1V8", 40), ("V3V3", 40)]
    signals = ["EDP_ML0_P", "EDP_ML0_N", "EDP_ML1_P", "EDP_ML1_N", "EDP_ML2_P", "EDP_ML2_N",
               "EDP_ML3_P", "EDP_ML3_N", "EDP_AUX_P", "EDP_AUX_N", "EDP_HPD", "EDP_BL_EN",
               "EDP_BL_PWM", "USB_A1_DP", "USB_A1_DM", "USB_A2_DP", "USB_A2_DM",
               "USB_C_DP", "USB_C_DN", "AUDIO_HP_L", "AUDIO_HP_R", "AUDIO_MIC", "I2S_BCLK",
               "I2S_LRCK", "I2S_DOUT", "FAN_PWM", "FAN_TACH", "UART_TX", "UART_RX", "SWCLK",
               "SWDIO", "SYS_RST_N", "CLK_REF_IN", "I2C_SDA", "I2C_SCL"]
    plan = power + [(s, 1) for s in signals]
    assign = assign_pads(pkg["pads"], plan)
    pkg_pins = [(n, assign[n]) for n, _, _ in pkg["pads"] if n in assign]
    edp = ["EDP_ML0_P", "EDP_ML0_N", "EDP_ML1_P", "EDP_ML1_N", "EDP_ML2_P", "EDP_ML2_N",
           "EDP_ML3_P", "EDP_ML3_N", "EDP_AUX_P", "EDP_AUX_N", "EDP_HPD", "EDP_BL_EN",
           "EDP_BL_PWM", "V3V3", "V3V3", "GND", "GND"] + [None] * 23
    usbc = ["VBUS"] * 4 + ["CC1", "CC2", "USB_C_DP", "USB_C_DN", "USB_C_DP", "USB_C_DN",
                           "SBU1", "SBU2"] + ["GND"] * 12
    comps = [
        Comp("J1", "conn", "DC_JACK_3P", ["VIN_DC", "GND", None], 6, 40, 90, 2.5, 10.0),
        Comp("J2", "conn", "USB_C_PWR_24P", usbc, 60, H - 4, 0, 0.5, 9.0),
        Comp("J3", "conn", "USB_A_X2_8P", ["V5V", "USB_A1_DM", "USB_A1_DP", "GND",
                                           "V5V", "USB_A2_DM", "USB_A2_DP", "GND"],
             110, H - 4, 0, 1.0, 14.0),
        Comp("J4", "conn", "AUDIO_JACK_5P", ["AUDIO_HP_L", "AUDIO_HP_R", "GND", "AUDIO_MIC", "GND"],
             W - 6, 30, 90, 1.5, 10.0),
        Comp("J5", "conn", "EDP_FPC_40P_LOCK", edp, 140, 4, 0, 0.5, 40.0),
        Comp("J6", "conn", "FAN_4P", ["V5V", "FAN_TACH", "FAN_PWM", "GND"], 230, 150, 0, 2.54, 12.0),
        Comp("J7", "conn", "DEBUG_HDR_6P", ["UART_TX", "UART_RX", "GND", "SYS_RST_N", "SWCLK", "SWDIO"],
             170, H - 4, 0, 2.54, 16.0),
        Comp("U1", "pkg", "PKG_35MM_LAPTOP", pkg_pins, cx, cy),
        Comp("U2", "ic", "PD_SINK_CTRL_PROVISIONAL", ["VBUS", "CC1", "CC2", "GND", "V_PD", None],
             75, 30),
        Comp("U3", "ic", "POWER_OR_PROVISIONAL", ["VIN_DC", "V_PD", "GND", "V_IN"], 75, 50),
        Comp("U4", "ic", "BUCK_5V_PROVISIONAL", ["V_IN", "V5V", "GND", "V_IN"], 100, 30),
        Comp("U5", "ic", "BUCK_3V3_PROVISIONAL", ["V5V", "V3V3", "GND", "V5V"], 100, 50),
        Comp("U6", "ic", "BUCK_1V8_PROVISIONAL", ["V5V", "V1V8", "GND", "V5V"], 100, 70),
        Comp("CB1", "cap", "BULK_100U_PROVISIONAL", ["V_IN", "GND"], 125, 30),
        Comp("CB2", "cap", "BULK_100U_PROVISIONAL", ["V5V", "GND"], 125, 40),
    ]
    for k in range(12):
        ang = k * 30
        rail = ["V1V8"] * 4 + ["V3V3"] * 4 + ["V5V"] * 4
        x = cx + 22.0 * math.cos(math.radians(ang))
        y = cy + 22.0 * math.sin(math.radians(ang))
        comps.append(Comp(f"C{k + 1}", "cap", "DECOUPLE_100N", [rail[k], "GND"], round(x, 2), round(y, 2)))
    return dict(
        name="laptop_hp_15_6", title="Laptop motherboard (PKG_35MM_LAPTOP)",
        W=W, H=H, cx=cx, cy=cy, pkg=pkg, assign=assign, comps=comps,
        paper="A0", paper_w=1189, paper_h=841, plane2="V3V3",
        rails=["VIN_DC", "V_PD", "V_IN", "V5V", "V3V3", "V1V8"],
        notes=[
            "PROVISIONAL laptop motherboard: power tree, connectors and pad maps are placeholders",
            "DC jack J1 and USB-C PD (U2) -> ideal-diode OR (U3) -> V_IN -> buck U4 (5V) -> U5 (3V3) and U6 (1V8)",
            "eDP J5 (locked on perimeter), USB-A x2 J3, USB-C power/data J2, audio J4, fan J6, debug J7",
            "Package U1 pads are assigned sequentially on the 35x35 mm ring; only assigned pads are drawn",
            "Local labels on pin ends connect nets; unconnected pins are marked no-connect",
            "Parts marked PROVISIONAL need datasheet verification before ordering",
        ],
        pcb_notes={"laptop": True},
        mounting=[(5, 5), (280 - 5, 5), (5, 180 - 5), (280 - 5, 180 - 5)],
        keepouts=[("heatsink + fan clearance", cx - 40, cy - 40, cx + 40, cy + 40),
                  ("battery/keyboard ribbon", 0, 60, 50, 150)],
        bulk=[],
    )


# -------------------------------------------------------- generation
def gen_project(spec):
    name = spec["name"]
    d = os.path.join(ROOT, "pcb", name)
    pkg = spec["pkg"]

    # package footprint library (outline + grid, no nets)
    lib_path = os.path.join(d, "lib", "OMI_Packages.pretty", f"{pkg['lib']}.kicad_mod")
    write(lib_path, package_lib_file(pkg["lib"], pkg["side"], pkg["pitch"], pkg["ring"], pkg["pads"],
                                     f"{pkg['side']} x {pkg['side']} mm package, {pkg['pitch']} mm pitch, "
                                     f"{pkg['ring']}-ring perimeter, PROVISIONAL pad map"))

    # every net that appears anywhere goes into one netlist
    nl = Netlist()
    for c in spec["comps"]:
        if c.kind == "pkg":
            for _, n in c.pins:
                nl.add(n)
        else:
            for n in c.pins:
                nl.add(n)
    for n in spec["assign"].values():
        nl.add(n)
    nl.add("GND")
    nl.add(spec["plane2"])

    # PCB body
    parts = []
    for c in spec["comps"]:
        if c.kind == "conn":
            parts.append(connector_fp(nl, c.ref, c.value, c.x, c.y, c.pins, c.pcb_pitch, c.rot, c.pcb_width))
        elif c.kind == "ic":
            parts.append(ic_fp(nl, c.ref, c.value, c.x, c.y, c.pins))
        elif c.kind == "cap":
            parts.append(cap_fp(nl, c.ref, c.x, c.y, c.pins))
        elif c.kind == "pkg":
            parts.append(package_fp(nl, pkg, spec["cx"], spec["cy"], spec["assign"]))
    for i, (x, y) in enumerate(spec["mounting"]):
        parts.append(mounting_hole(f"H{i + 1}", x, y))
    for label, x0, y0, x1, y1 in spec["keepouts"]:
        parts.append(keepout(label, x0, y0, x1, y1))
    zones = [plane_zone(nl.id("GND"), "GND", "In1.Cu", spec["W"], spec["H"]),
             plane_zone(nl.id(spec["plane2"]), spec["plane2"], "In2.Cu", spec["W"], spec["H"])]
    write(os.path.join(d, f"{name}.kicad_pcb"),
          pcb_file(spec["title"], spec["W"], spec["H"], nl, "".join(parts), zones))

    # schematic from the same Comp objects and netlist
    write(os.path.join(d, f"{name}.kicad_sch"),
          schematic(spec["title"], spec["paper_w"], spec["paper_h"], spec["paper"],
                    spec["comps"], spec["notes"]))
    write(os.path.join(d, f"{name}.kicad_pro"), project_json(name))
    write(os.path.join(d, "README.md"), readme(spec, nl))
    return d


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


def readme(spec, nl):
    name = spec["name"]
    rows = "\n".join(
        f"| {c.ref} | {c.kind} | {c.value} | "
        + (", ".join(sorted({n for _, n in c.pins if n})) if c.kind == "pkg"
           else ", ".join(n if n else "NC" for n in c.pins))
        + " |"
        for c in spec["comps"])
    rails = ", ".join(spec["rails"])
    pad_counts = {}
    for n in spec["assign"].values():
        pad_counts[n] = pad_counts.get(n, 0) + 1
    pad_rows = "\n".join(f"| {n} | {c} |" for n, c in sorted(pad_counts.items(), key=lambda kv: -kv[1]))
    nets = ", ".join(n for n, _ in nl.all_nets())
    total_pads = len(spec["pkg"]["pads"])
    assigned = len(spec["assign"])
    return f"""# {spec['title']}

Generated by `tools/gen_kicad_pcbs.py`. Do not hand-edit the `.kicad_sch` or `.kicad_pcb`; change the generator and re-run it.

**PROVISIONAL.** Pad maps, generic power blocks and connector pinouts are placeholders. Nothing here is a verified design. Verify before ordering.

## Power rails
Nets: {rails}. Plane 1 (In1.Cu) = GND. Plane 2 (In2.Cu) = {spec['plane2']} (the other rails are not yet split out).

## Netlist summary
- {len(nl.ids)} nets (including GND as id 1).
- Package {spec['pkg']['lib']}: {assigned} of {total_pads} ring pads assigned; the rest are no-connect.

### Package pad assignment (counts per net)
| Net | Pads |
|---|---|
{pad_rows}

### Components
| Ref | Kind | Value | Nets / pins |
|---|---|---|---|
{rows}

All nets: {nets}

## Mechanical assumptions (PLACEHOLDERS, verify with calipers)
- Board outline {spec['W']:g} x {spec['H']:g} mm, package centre ({spec['cx']:g}, {spec['cy']:g}) mm.
- Mounting holes: M2 (2.2 mm drill) at the four corners, 5 mm inset.
- Keepouts: {'; '.join(k[0] for k in spec['keepouts'])}.
- Connector positions and sizes are placeholders.

## Not done yet
- Signal routing (nets show as ratsnest until routed).
- Real pinouts for the package, connectors and power parts.
- Feedback, compensation and inductor/FET networks for the buck and charger blocks.
- ERC and DRC: run in KiCad 8 on open.

## Build
Open `{name}.kicad_pro` in KiCad 8. Run Inspect > Electrical Rules Checker and Design Rules Checker. Zones refill on first open.
"""


def main():
    phone = build_phone()
    laptop = build_laptop()
    print("wrote", gen_project(phone))
    print("wrote", gen_project(laptop))
    write(os.path.join(ROOT, "README.md"), TOP_README)


TOP_README = """# OMI PCBs

KiCad 8 projects for the OMI SoC packages, generated by `tools/gen_kicad_pcbs.py`.

- `pcb/phone_tecno_spark_10c/`: mobile motherboard for PKG_10MM_MOBILE
- `pcb/laptop_hp_15_6/`: laptop motherboard for PKG_35MM_LAPTOP

Regenerate with `python3 tools/gen_kicad_pcbs.py` (stdlib only). The schematic and PCB come from one netlist.

Everything is PROVISIONAL: pad maps, power-block parts, connector pinouts and board dimensions. Signals are not routed. Run ERC and DRC in KiCad 8 before ordering. Verify each project's README before ordering boards.
"""

if __name__ == "__main__":
    main()
