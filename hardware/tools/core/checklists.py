"""Measures the card for the makers' checklists. Every number in hardware/core/CHECKLISTS.md comes from here.

    PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
    $PY hardware/tools/core/checklists.py [REFERENCE.kicad_pcb] > hardware/core/checklists_measured.txt

It only reads the board. REFERENCE is optional: Raspberry Pi's own "RP2350A minimal" board (the file
RPI-RP2350A-MINIMAL_R4-S1.kicad_pcb from their KiCad download). With it, the RP2350's regulator is measured on
both boards and the two are printed side by side.

Distances are straight lines between pad middles, in mm. "Card frame" means x from the connector end, y from the
long side by contact 75, as everywhere else in this project.
"""
import collections
import math
import os
import sys

import pcbnew

MM = 1e6
HERE = os.path.dirname(os.path.abspath(__file__))
CARD = os.path.join(HERE, "..", "..", "core", "core.kicad_pcb")


class Board:
    def __init__(self, path):
        self.b = pcbnew.LoadBoard(path)
        self.fps = {f.GetReference(): f for f in self.b.GetFootprints()}
        self.tracks = [t for t in self.b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
        self.vias = [t for t in self.b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]

    def pad(self, ref, num):
        return [p for p in self.fps[ref].Pads() if p.GetNumber() == str(num)][0]

    def xy(self, o):
        p = o.GetPosition()
        return (p.x / MM, p.y / MM)

    def dist(self, a, b):
        return math.hypot(self.xy(a)[0] - self.xy(b)[0], self.xy(a)[1] - self.xy(b)[1])

    def side(self, ref):
        return "under" if self.fps[ref].IsFlipped() else "top"

    def value(self, ref):
        return self.fps[ref].GetValue()

    def pads_on(self, net):
        return sorted(((r, p) for r, f in self.fps.items() for p in f.Pads() if p.GetNetname() == net),
                      key=lambda rp: (rp[0].rstrip("0123456789"), int("0" + rp[0][len(rp[0].rstrip("0123456789")):]), rp[1].GetNumber()))

    def caps(self, pad, value=None, k=2):
        """the nearest capacitors on this pad's net: 'C12 4.7uF top 2.17'"""
        got = sorted((self.dist(pad, p), r) for r, p in self.pads_on(pad.GetNetname())
                     if r.startswith("C") and (value is None or self.value(r) == value))
        return ", ".join("%s %s %s %.2f" % (r, self.value(r), self.side(r), d) for d, r in got[:k]) or "none"

    def net(self, name):
        """'13.97 mm (top 12.68, under 1.29), 1 via, widths 0.12-0.15'"""
        per = collections.Counter()
        ws = set()
        for t in self.tracks:
            if t.GetNetname() == name:
                per["top" if t.GetLayer() == pcbnew.F_Cu else "under" if t.GetLayer() == pcbnew.B_Cu else t.GetLayerName()] += t.GetLength() / MM
                ws.add(round(t.GetWidth() / MM, 2))
        nv = sum(1 for v in self.vias if v.GetNetname() == name)
        return "%.2f mm (%s), %d via%s, width %s" % (sum(per.values()), ", ".join("%s %.2f" % kv for kv in sorted(per.items())), nv,
                                                     "" if nv == 1 else "s", "-".join("%.2f" % w for w in (min(ws), max(ws))) if ws else "-")

    def length(self, name):
        return sum(t.GetLength() for t in self.tracks if t.GetNetname() == name) / MM

    def box(self, pads):
        xs, ys = [], []
        for p in pads:
            bb = p.GetBoundingBox()
            xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
            ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
        return min(xs), min(ys), max(xs), max(ys)

    def vias_in(self, box, net=None):
        return [v for v in self.vias if (net is None or v.GetNetname() == net)
                and box[0] <= self.xy(v)[0] <= box[2] and box[1] <= self.xy(v)[1] <= box[3]]

    def filled(self, layer, x, y):
        """nets of the zones whose filled copper covers the spot on that layer"""
        pt = pcbnew.VECTOR2I(int(x * MM), int(y * MM))
        return [z.GetNetname() for z in self.b.Zones()
                if not z.GetIsRuleArea() and z.IsOnLayer(layer) and z.HitTestFilledArea(layer, pt, 0)]

    def points(self, t, step=0.1):
        s, e = t.GetStart(), t.GetEnd()
        n = max(1, int(t.GetLength() / MM / step))
        for i in range(n + 1):
            yield (s.x + (e.x - s.x) * i / n) / MM, (s.y + (e.y - s.y) * i / n) / MM

    def beneath(self, nets):
        """for tracks of these nets on the underside: mm over each kind of copper on layer 3, and mm with no ground
        on layer 2. For tracks on the top face: mm with no ground on layer 2."""
        l3 = collections.Counter()
        nog = collections.Counter()
        for t in self.tracks:
            if t.GetNetname() not in nets:
                continue
            pts = list(self.points(t))
            each = t.GetLength() / MM / len(pts)
            face = "top" if t.GetLayer() == pcbnew.F_Cu else "under"
            for x, y in pts:
                if "GND" not in self.filled(pcbnew.In1_Cu, x, y):
                    nog[face] += each
                if face == "under":
                    l3["/".join(self.filled(pcbnew.In2_Cu, x, y)) or "no copper"] += each
        return ("layer 3 under the underside tracks: %s; no ground on layer 2: %s" % (
            ", ".join("%s %.1f mm" % kv for kv in l3.most_common()) or "-",
            ", ".join("%s face %.1f mm" % kv for kv in sorted(nog.items())) or "nowhere"))

    def along_edge(self, nets, margin=0.25):
        """for tracks of these nets on the underside: how many mm run closer than `margin` to an edge of the copper
        that lies beneath them on layer 3 (or over none at all). A line beside an edge has a poor return path."""
        mm = 0.0
        offs = [(margin * math.cos(k * math.pi / 4), margin * math.sin(k * math.pi / 4)) for k in range(8)]
        for t in self.tracks:
            if t.GetNetname() not in nets or t.GetLayer() != pcbnew.B_Cu:
                continue
            pts = list(self.points(t))
            each = t.GetLength() / MM / len(pts)
            for x, y in pts:
                here = self.filled(pcbnew.In2_Cu, x, y)
                if not here or any(self.filled(pcbnew.In2_Cu, x + dx, y + dy) != here for dx, dy in offs):
                    mm += each
        return mm

    def pair(self, a, b):
        """side-by-side run of two nets on the same face: length, usual gap between their edges"""
        A = [(x, y, t.GetLayer(), t.GetWidth() / MM) for t in self.tracks if t.GetNetname() == a for x, y in self.points(t, 0.05)]
        Bp = [(x, y, t.GetLayer(), t.GetWidth() / MM) for t in self.tracks if t.GetNetname() == b for x, y in self.points(t, 0.05)]
        gaps = collections.Counter()
        for x, y, l, w in A:
            ds = [(math.hypot(x - u, y - v), w2) for u, v, l2, w2 in Bp if l2 == l]
            if ds and min(ds)[0] < 0.6:
                dd, w2 = min(ds)
                gaps[round(dd - (w + w2) / 2, 2)] += 1
        n = sum(gaps.values())
        return "side by side for %.1f mm; gap between edges %.2f mm for %d%% of that" % (
            n * 0.05, gaps.most_common(1)[0][0], 100 * gaps.most_common(1)[0][1] / n) if n else "never side by side"


def regulator(b, nets, cx, cy):
    """the pads of the regulator's parts, from the chip's middle: {role: [(pad, net, x, y)]}"""
    out = {}
    def rel(p):
        return (round(b.xy(p)[0] - cx, 2), round(b.xy(p)[1] - cy, 2))
    for r, f in b.fps.items():
        ns = {p.GetNetname() for p in f.Pads()}
        role = None
        if r.startswith("L") and nets["lx"] in ns:
            role = "coil"
        elif r.startswith("R") and nets["avdd"] in ns:
            role = "filter resistor"
        elif r.startswith("C") and nets["avdd"] in ns:
            role = "filter capacitor"
        elif r.startswith("C") and nets["v11"] in ns and b.value(r).lower().startswith("4.7u") and rel(f)[1] < -3:
            role = "output capacitor"                    # the one above the chip, not pin 23's below it
        elif r.startswith("C") and nets["v33"] in ns and b.value(r).lower().startswith("4.7u") and \
                math.hypot(*rel(f)) < 7:
            role = "input capacitor"
        if role:
            out[role] = (r, b.side(r), sorted((p.GetNumber(), p.GetNetname(), rel(p)) for p in f.Pads()))
    return out


def rp(b, ref_path):
    print("=" * 30, "RP2350 (U1)")
    cx, cy = b.xy(b.fps["U1"])
    mine = regulator(b, dict(lx="RP_VREG_LX", avdd="RP_VREG_AVDD", v11="RP_1V1", v33="+3V3"), cx, cy)
    theirs = None
    if ref_path:
        r = Board(ref_path)
        rx, ry = r.xy(r.fps["U1"])
        theirs = regulator(r, dict(lx="/VREG_LX", avdd="/VREG_AVDD", v11="+1V1", v33="+3V3"), rx, ry)
    print("regulator parts, pad places from the chip's middle (x right, y down):")
    worst = 0
    for role, (ref, side, pads) in sorted(mine.items()):
        line = "  %-17s %-4s %-5s %s" % (role, ref, side, "  ".join("pad %s %s" % (n, xy) for n, _, xy in pads))
        if theirs:
            tref, tside, tpads = theirs[role]
            dmax = max(math.hypot(a[2][0] - c[2][0], a[2][1] - c[2][1]) for a, c in zip(pads, tpads))
            worst = max(worst, dmax)
            line += "   | Raspberry Pi's %s %s: %s; furthest pad apart %.2f mm" % (tref, tside, "  ".join(str(xy) for _, _, xy in tpads), dmax)
        print(line)
    if theirs:
        print("  largest difference between a pad on the card and the same pad on Raspberry Pi's board: %.2f mm" % worst)
        for role in ("output capacitor", "filter capacitor"):
            for bb, who, (ox, oy), reg in ((b, "card", (cx, cy), mine), (r, "theirs", (rx, ry), theirs)):
                g = [p for p in bb.fps[reg[role][0]].Pads() if p.GetNetname() == "GND"][0]
                near = sorted((round(bb.xy(v)[0] - ox, 2), round(bb.xy(v)[1] - oy, 2)) for v in bb.vias
                              if v.GetNetname() == "GND" and bb.dist(v, g) < 1.0)
                print("  ground vias within 1 mm of the %s's ground pad, %s: %s" % (role, who, near))
    coil = b.fps[mine["coil"][0]]
    lxpad = [p for p in coil.Pads() if p.GetNetname() == "RP_VREG_LX"][0]
    for label, p in (("the coil's switch pad", lxpad), ("the chip's switch pin 48", b.pad("U1", 48))):
        x, y = b.xy(p)
        print("  under %s: layer 2 %s, layer 3 %s" % (label, b.filled(pcbnew.In1_Cu, x, y) or "no copper", b.filled(pcbnew.In2_Cu, x, y) or "no copper"))
    print("  switch node:", b.net("RP_VREG_LX"))
    print("supply pins, nearest capacitors on the same net:")
    for n in (1, 6, 11, 20, 23, 30, 38, 39, 44, 45, 46, 49, 50, 53, 54):
        p = b.pad("U1", n)
        print("  pin %2d %-13s %s" % (n, p.GetNetname(), b.caps(p)))
    print("ground vias in the centre pad:", len(b.vias_in(b.box([b.pad("U1", 61)]), "GND")))
    print("flash (U2):")
    for n in ("RP_QSPI_SS", "RP_QSPI_SCLK", "RP_QSPI_SD0", "RP_QSPI_SD1", "RP_QSPI_SD2", "RP_QSPI_SD3"):
        print("  %-13s %s" % (n, b.net(n)))
    print("  the flash's supply pin 8, nearest capacitors:", b.caps(b.pad("U2", 8)))
    for r_, p in b.pads_on("RP_QSPI_SS"):
        if r_.startswith("R"):
            print("  %s %s (%s): %.2f mm from the flash's select pin, %.2f mm from the RP2350's" % (
                r_, b.value(r_), b.side(r_), b.dist(p, b.pad("U2", 1)), b.dist(p, b.pad("U1", 60))))
    print("crystal (Y1):")
    for p in b.fps["Y1"].Pads():
        if p.GetNetname() != "GND":
            print("  pad %s %-9s %.2f mm from pin 21, %.2f mm from pin 22; load capacitor: %s" % (
                p.GetNumber(), p.GetNetname(), b.dist(p, b.pad("U1", 21)), b.dist(p, b.pad("U1", 22)), b.caps(p, k=1)))
    for n in ("RP_XIN", "RP_XTAL_O", "RP_XOUT"):
        print("  %-9s %s" % (n, b.net(n)))
    for r_, p in b.pads_on("RP_XOUT"):
        if r_.startswith("R"):
            print("  series %s %s: %.2f mm from pin 22" % (r_, b.value(r_), b.dist(p, b.pad("U1", 22))))
    print("USB:")
    for n, pin in (("RP_USB_DP", 52), ("RP_USB_DM", 51)):
        for r_, p in b.pads_on(n):
            if r_.startswith("R"):
                print("  series %s %s (%s): %.2f mm from pin %d; chip to resistor: %s" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad("U1", pin)), pin, b.net(n)))
    for n in ("USB_DP", "USB_DM"):
        print("  %-6s %s" % (n, b.net(n)))
    print("  the pair:", b.pair("USB_DP", "USB_DM"))
    for n in ("USB_DP", "USB_DM"):
        print("  %s: %s" % (n, b.beneath((n,))))


def p4(b):
    print("=" * 30, "ESP32-P4 (U3)")
    U = "U3"
    names = {9: "VDD_LP", 21: "VDD_IO_0", 26: "VDD_HP_0", 30: "VDD_FLASHIO", 51: "VDD_USBPHY", 54: "VDD_HP_1", 59: "VDD_PSRAM_0",
             62: "VDD_IO_4", 67: "VDD_PSRAM_1", 71: "VDDO_FLASH", 72: "VDDO_PSRAM", 73: "VDDO_3", 74: "VDDO_4", 75: "VDD_LDO",
             76: "VDD_HP_2", 77: "VDD_DCDCC", 85: "VDD_IO_5", 91: "VDD_HP_3", 96: "VDD_IO_6", 101: "VDD_ANA", 102: "VDD_BAT"}
    print("supply pins: nearest capacitors; the track on the pin and how far its first via is:")
    for n in sorted(names):
        p = b.pad(U, n)
        box = b.box([p])
        ws = sorted({round(t.GetWidth() / MM, 2) for t in b.tracks if t.GetNetname() == p.GetNetname() and any(
            box[0] - 0.01 <= e.x / MM <= box[2] + 0.01 and box[1] - 0.01 <= e.y / MM <= box[3] + 0.01 for e in (t.GetStart(), t.GetEnd()))})
        via = min(b.dist(p, v) for v in b.vias if v.GetNetname() == p.GetNetname())
        print("  pin %3d %-12s %-13s %-52s track %s mm, via at %.2f" % (n, names[n], p.GetNetname(), b.caps(p, k=2), ws, via))
    print("bigger capacitors Espressif asks for:")
    for n, val in ((9, "10uF"), (75, "10uF"), (77, "10uF"), (102, "10uF"), (51, "4.7uF"), (76, "10uF"), (76, "22uF")):
        print("  pin %3d %-10s nearest %-5s %s" % (n, names[n], val, b.caps(b.pad(U, n), val, k=1)))
    print("pins left open (not GPIO, or a start-up pin):", ", ".join(
        "%d %s" % (n, b.pad(U, n).GetNetname().split("-")[2]) for n in (34, 41, 48, 49, 50, 63, 64, 65)
        if b.pad(U, n).GetNetname().startswith("unconnected-")))
    print("ground vias in the centre pad (all nine squares):", len(b.vias_in(b.box([p for p in b.fps[U].Pads() if p.GetNumber() == "105"]), "GND")))
    print("1.1 V converter (U5, coil L2):")
    for r_ in ("U5", "L2"):
        print("  %s (%s): nearest P4 pin %.2f mm from its middle" % (r_, b.side(r_), min(b.dist(b.fps[r_], p) for p in b.fps[U].Pads())))
    for n in ("P4_FB_DCDC", "P4_EN_DCDC", "P4_DCDC_SW"):
        print("  %-11s %s" % (n, b.net(n)))
    for r_, p in b.pads_on("P4_FB_DCDC"):
        if r_ not in (U, "U5"):
            print("  on the feedback line: %s %s, %.2f mm from the converter's pin 5" % (r_, b.value(r_), b.dist(p, b.pad("U5", 5))))
    print("  the 1.1 V area on layer 3: %.1f mm2" % sum(z.GetFilledArea() / MM / MM for z in b.b.Zones() if z.GetNetname() == "P4_VDD_HP"))
    print("reset (CHIP_PU, pin 103):", b.net("CHIP_PU"))
    for r_, p in b.pads_on("CHIP_PU"):
        if r_ != U:
            print("  %s %s (%s): %.2f mm from the pin" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad(U, 103))))
    print("start-up pins:")
    for n, pin in (("P4_STRAP34", 65), ("P4_BOOT", 66), ("P4_STRAP36", 68)):
        print("  %-10s %s" % (n, b.net(n)))
        for r_, p in b.pads_on(n):
            if r_.startswith("R"):
                print("    %s %s (%s): %.2f mm from pin %d" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad(U, pin)), pin))
    print("flash (U4):")
    for n in ("P4_FLASH_CS", "P4_FLASH_CK", "P4_FLASH_D", "P4_FLASH_Q", "P4_FLASH_WP", "P4_FLASH_HOLD"):
        print("  %-13s %s" % (n, b.net(n)))
    print("  the flash's supply pin 8, nearest capacitors:", b.caps(b.pad("U4", 8)))
    for r_, p in b.pads_on("P4_FLASH_CS"):
        if r_.startswith("R"):
            print("  pull-up %s %s (%s): %.2f mm from the flash's select pin" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad("U4", 1))))
    print("crystal (Y2):")
    y = b.fps["Y2"]
    def edge_gap(p, q):
        a, c = b.box([p]), b.box([q])
        return math.hypot(max(0, max(a[0], c[0]) - min(a[2], c[2])), max(0, max(a[1], c[1]) - min(a[3], c[3])))
    print("  smallest gap, any crystal pad to clock pin 99 or 100, copper edge to copper edge: %.2f mm" % min(
        edge_gap(q, b.pad(U, k)) for q in y.Pads() for k in (99, 100)))
    clock = ("P4_XTAL_XI", "P4_XTAL_XO", "P4_XTAL_P", "P4_XTAL_N")
    for n in clock:
        print("  %-10s %s" % (n, b.net(n)))
    for n, pin in (("P4_XTAL_P", 100), ("P4_XTAL_N", 99)):
        for r_, p in b.pads_on(n):
            if r_.startswith("R"):
                print("  series %s %s: %.2f mm from pin %d" % (r_, b.value(r_), b.dist(p, b.pad(U, pin)), pin))
    for p in y.Pads():
        if p.GetNetname() != "GND":
            print("  pad %s load capacitor: %s" % (p.GetNumber(), b.caps(p, k=1)))
    box = b.box(list(y.Pads()))
    inside = collections.Counter()
    for t in b.tracks:
        if any(box[0] <= x <= box[2] and box[1] <= yy <= box[3] for x, yy in b.points(t, 0.05)):
            inside[(t.GetNetname(), "top" if t.GetLayer() == pcbnew.F_Cu else "under")] += 1
    print("  inside the crystal's outline: tracks %s; vias %d; parts underneath %s" % (
        sorted(inside), len(b.vias_in(box)),
        [r_ for r_, f in b.fps.items() if f.IsFlipped() and any(box[0] <= b.xy(p)[0] <= box[2] and box[1] <= b.xy(p)[1] <= box[3] for p in f.Pads())]))
    tot = hit = 0
    gx = box[0]
    while gx <= box[2]:
        gy = box[1]
        while gy <= box[3]:
            tot += 1
            hit += "GND" in b.filled(pcbnew.In1_Cu, gx, gy)
            gy += 0.1
        gx += 0.1
    print("  ground on layer 2 under the crystal's outline: %.0f%%" % (100.0 * hit / tot))
    cl = [(x, yy) for t in b.tracks if t.GetNetname() in clock for x, yy in b.points(t, 0.02)]
    def to_clock(x, yy):
        return min(math.hypot(x - u, yy - v) for u, v in cl)
    near = sorted((to_clock(*b.xy(v)), v.GetNetname()) for v in b.vias)
    print("  vias within 1.5 mm of a clock track's middle:", ", ".join("%s %.2f" % (n, d) for d, n in near if d <= 1.5))
    print("  ground vias within 1.0 mm of a clock track's middle: %d; within 2.0 mm: %d" % (
        sum(1 for d, n in near if n == "GND" and d <= 1.0), sum(1 for d, n in near if n == "GND" and d <= 2.0)))
    # ground copper on the top face beside the clock tracks: look 0.4 mm to each side of every point of them.
    # Points inside a part's own pad are left out: there can be no copper beside the line there.
    fpads = [b.box([p]) for f in b.fps.values() for p in f.Pads() if p.IsOnLayer(pcbnew.F_Cu)]
    for label, nets_ in (("from the 0 ohm parts to the crystal and its capacitors", ("P4_XTAL_XI", "P4_XTAL_XO")),
                         ("from the chip's pins to the 0 ohm parts", ("P4_XTAL_P", "P4_XTAL_N"))):
        side = [0.0, 0.0, 0.0]
        for t in b.tracks:
            if t.GetNetname() not in nets_:
                continue
            s_, e_ = t.GetStart(), t.GetEnd()
            ln = math.hypot(e_.x - s_.x, e_.y - s_.y)
            if ln == 0:
                continue
            nx, ny = -(e_.y - s_.y) / ln * 0.4, (e_.x - s_.x) / ln * 0.4
            pts = list(b.points(t, 0.05))
            each = t.GetLength() / MM / len(pts)
            for x, yy in pts:
                if any(r[0] <= x <= r[2] and r[1] <= yy <= r[3] for r in fpads):
                    continue
                side[sum("GND" in b.filled(pcbnew.F_Cu, x + sx * nx, yy + sx * ny) for sx in (1, -1))] += each
        print("  ground copper on the top face 0.4 mm beside the clock tracks, %s (%.1f mm outside pads): both sides %.1f mm, one side %.1f mm, neither %.1f mm" % (
            label, sum(side), side[2], side[1], side[0]))
    tr = {}
    for t in b.tracks:
        if t.GetLayer() == pcbnew.F_Cu and t.GetNetname() not in clock:
            for x, yy in b.points(t, 0.05):
                if abs(x - b.xy(y)[0]) < 9 and abs(yy - b.xy(y)[1]) < 9:
                    g = to_clock(x, yy) - t.GetWidth() / MM / 2 - 0.075
                    if g < 0.5:
                        tr[t.GetNetname()] = min(tr.get(t.GetNetname(), 9), g)
    print("  other top-face tracks closer than 0.5 mm to a clock track (edge to edge):", ", ".join("%s %.2f" % kv for kv in sorted(tr.items(), key=lambda kv: kv[1])))
    print("  coils and beads, distance from the crystal's middle:", ", ".join("%s %.1f" % (r_, b.dist(b.fps[r_], y)) for r_ in ("L1", "L2", "L3", "FB1", "FB2", "FB3")))
    print("the P4's own USB pair (to test pads):")
    for n, pin in (("P4_USB_DP", 53), ("P4_USB_DM", 52)):
        for r_, p in b.pads_on(n):
            if r_.startswith("R"):
                print("  series %s %s (%s): %.2f mm from pin %d" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad(U, pin)), pin))
    for n in ("P4_USB_DP_T", "P4_USB_DM_T"):
        print("  %-11s %s" % (n, b.net(n)))
    print("  the pair:", b.pair("P4_USB_DP_T", "P4_USB_DM_T"))
    print("  ", b.beneath(("P4_USB_DP_T", "P4_USB_DM_T")))
    print("card lines (chip to edge contact; the face board's part comes on top):")
    rpads = [p for r_, p in b.pads_on("P4_SD_CLK") + b.pads_on("SD_CLK") if r_.startswith("R")]
    body = b.dist(rpads[0], rpads[1])                      # the clock also travels through its resistor
    clk = b.length("P4_SD_CLK") + b.length("SD_CLK") + body
    print("  clock: %.2f mm, of which %.2f mm is across its resistor; P4_SD_CLK %s; SD_CLK %s" % (clk, body, b.net("P4_SD_CLK"), b.net("SD_CLK")))
    for n in ("SD_D0", "SD_D1", "SD_D2", "SD_D3", "SD_CMD"):
        print("  %-6s %s; against the clock %+.2f mm (%+.0f mil)" % (n, b.net(n), b.length(n) - clk, (b.length(n) - clk) / 0.0254))
        print("         ", b.beneath((n,)))
        print("          closer than 0.25 mm to an edge of the copper beneath it: %.1f mm" % b.along_edge((n,)))
    print("   clock:", b.beneath(("P4_SD_CLK", "SD_CLK")))
    print("          closer than 0.25 mm to an edge of the copper beneath it: %.1f mm" % b.along_edge(("P4_SD_CLK", "SD_CLK")))
    for r_, p in b.pads_on("P4_SD_CLK"):
        if r_.startswith("R"):
            print("  series %s %s (%s): %.2f mm from pin 84" % (r_, b.value(r_), b.side(r_), b.dist(p, b.pad(U, 84))))
    print("  clock beside command:", b.pair("SD_CLK", "SD_CMD"))
    print("  capacitors from 5 V to ground (the strip the card lines run over), card frame:", ", ".join(
        "%s %s %s at (%.1f, %.1f)" % (r_, b.value(r_), b.side(r_), b.xy(b.fps[r_])[0] - 100, b.xy(b.fps[r_])[1] - 100)
        for r_, p in b.pads_on("+5V") if r_.startswith("C")))


def whole(b):
    print("=" * 30, "the whole card")
    per = collections.Counter(t.GetLayerName() for t in b.tracks)
    print("track pieces per layer:", dict(per), "(layers 2 and 3 carry none)" if set(per) <= {"F.Cu", "B.Cu"} else "TRACKS ON AN INNER LAYER")
    for z in sorted(b.b.Zones(), key=lambda z: (z.GetLayerSet().Seq()[0], z.GetNetname(), z.GetBoundingBox().GetLeft())):
        if not z.GetIsRuleArea():
            bb = z.GetBoundingBox()
            print("  copper area %-12s on %-6s %.1f mm2, x %.1f to %.1f, y %.1f to %.1f" % (
                z.GetNetname(), "/".join(b.b.GetLayerName(l) for l in z.GetLayerSet().Seq()), z.GetFilledArea() / MM / MM,
                bb.GetLeft() / MM - 100, bb.GetRight() / MM - 100, bb.GetTop() / MM - 100, bb.GetBottom() / MM - 100))


# The greatest height of every bought part, in mm, by its shop number. Looked up 2026-11-30.
#   "read":    from the maker's own sheet or page that day (the note says which figure)
#   "package": the usual figure for that package or the one in the part's name; the sheet was not read
HEIGHT = {
    "C80670": (1.45, "read", "TI's drawing DBV0005A for the LP5907: 1.45 at most"),
    "C141836": (1.45, "package", "TI's same DBV package as the LP5907"),
    "C15850": (1.45, "read", "Samsung's page for CL21A106KAYNNNE: 1.25 +-0.20"),
    "C45783": (1.40, "read", "Samsung's page for CL21A226MAQNNNE: 1.25 +-0.15"),
    "C15008": (1.80, "read", "Samsung's page for CL31A107MQHNNNE: 1.60 +-0.20"),
    "C19702": (0.90, "read", "Samsung's page for CL10A106KP8NNNC: 0.80 +-0.10"),
    "C19666": (0.90, "read", "Samsung's page for CL10A475KO8NNNC: 0.80 +-0.10"),
    "C23733": (0.65, "read", "Samsung's page for CL05A475MP5NRNC: 0.50 +-0.15"),
    "C52923": (0.60, "read", "Samsung's page for CL05A105KA5NQNC: 0.50 +-0.10"),
    "C1525": (0.55, "read", "Samsung's page for CL05B104KO5NNNC: 0.50 +-0.05"),
    "C15195": (0.55, "package", "Samsung CL05B103KB5NNNC: the 5 in its name is 0.5 mm"),
    "C1548": (0.55, "package", "0402"), "C1555": (0.55, "package", "0402"), "C1576": (0.55, "package", "0402"),
    "C189961": (1.10, "read", "Nsiway's NS4150B sheet V1.1, MSOP-8: A = 1.10 at most"),
    "C21286": (1.10, "read", "FH's sheet for CBW201209: 0.9 +-0.2"),
    "C85833": (0.95, "read", "Murata's sheet for BLM18..SN1: 0.8 +-0.15"),
    "C279858": (1.20, "package", "Sunlord WPN252012H: the 12 in its name is 1.2 mm"),
    "C42411119": (1.00, "package", "Abracon AOTA-B201610S: the 10 in its name is 1.0 mm"),
    "C20625731": (1.00, "package", "3.2 x 2.5 mm crystal"),
    "C9010": (0.80, "read", "YXC's sheet for the YSX321SL family: 0.7 +-0.1"),
    "C190862": (0.80, "package", "Winbond's flat 6 x 5 mm package"),
    "C365736": (1.00, "package", "QFN"), "C42411118": (1.00, "package", "QFN"), "C54540373": (1.00, "package", "QFN"),
    "C460551": (1.30, "package", "SOT-23"),
}
RESISTOR_0402 = (0.40, "package", "0402 resistor: 0.35 +-0.05 is usual")
LIMIT = {"under": 1.5, "top": 4.2}       # the study: 1.5 mm kept under the card, 4.2 mm of room above it


def heights(b):
    sys.path.insert(0, HERE)
    import circuit
    parts = circuit.build().parts
    print("=" * 30, "part heights")
    for face in ("under", "top"):
        rows = collections.defaultdict(list)
        for ref, p in parts.items():
            if ref in b.fps and b.side(ref) == face and not ref.startswith(("TP", "J")):
                rows[(p["lcsc"], p["value"], p["fp"].split(":")[-1])].append(ref)
        table = []
        for (lcsc, value, fp), refs in rows.items():
            h = RESISTOR_0402 if ref_is_resistor(refs, fp) else HEIGHT.get(lcsc)
            table.append((h[0] if h else 99, h[1] if h else "NO FIGURE", value, fp, lcsc or "-", refs, h[2] if h else ""))
        table.sort(key=lambda t: (-t[0], t[2]))
        print("%s: %d bought parts, %d kinds. The study's limit: %.1f mm" % (
            {"under": "under the card", "top": "on top of the card"}[face], sum(len(t[5]) for t in table), len(table), LIMIT[face]))
        for h, how, value, fp, lcsc, refs, note in table:
            print("  %.2f mm  %-8s %-14s %-22s %-10s x%-2d %s%s   [%s]" % (
                h, how, value, fp[:22], lcsc, len(refs), " ".join(refs[:5]), " ..." if len(refs) > 5 else "", note))
        tall = table[0]
        print("  tallest %s: %.2f mm (%s). %s" % (face, tall[0], " ".join(tall[5]), "Inside the limit by %.2f mm" % (LIMIT[face] - tall[0])
                                                 if tall[0] <= LIMIT[face] else "OVER THE LIMIT"))
        print("  figures read from the maker that day: %d kinds; taken from the package: %d kinds" % (
            sum(1 for t in table if t[1] == "read"), sum(1 for t in table if t[1] == "package")))


def ref_is_resistor(refs, fp):
    return refs[0][0] == "R" and fp.startswith("R_0402")


if __name__ == "__main__":
    card = Board(CARD)
    print("Measured on hardware/core/core.kicad_pcb by hardware/tools/core/checklists.py. Read with CHECKLISTS.md.")
    print("Raspberry Pi's reference board measured beside it:", "yes" if len(sys.argv) > 1 else "no (not given)")
    rp(card, sys.argv[1] if len(sys.argv) > 1 else None)
    p4(card)
    whole(card)
    heights(card)
    sys.stdout.flush()
    os._exit(0)
