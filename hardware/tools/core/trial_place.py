"""Trial placement of the core card: do both processors and the audio parts fit?

Run with KiCad's own Python (it has pcbnew):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
        hardware/tools/core/trial_place.py

    CARD_LEN=60 ... trial_place.py      # try a shorter card
    SMALL_FLASH=1 ... trial_place.py    # both flash chips in the flat 6 x 5 mm WSON-8 package, not SOIC-8
    MEGA=/path/to/megacondenser ...     # where the megacondenser repository is

What it does. It takes the REAL footprints, already drawn and checked, from two boards that exist:

  - megacondenser v5 (ESP32-P4): the P4 and everything round it, the audio section, the 3.3 V converter;
  - megacondenser v6 (RP2350B):  the RP2350's support parts and the display's series resistors.

The RP2350B is swapped for KiCad's library QFN-60 (the RP2350A's package). The PSRAM, microphone, jacks,
buttons and headers are left out. A few parts the card needs and those boards lack are added as copies of a
part with the same footprint (the codec's own regulator, two more 100 uF at the amp, pull-ups, link resistors).

Then it packs them on a 22 mm wide card, both sides, each part as near its own chip as it can get, and writes:

  hardware/core/trial/core_trial_<len>.kicad_pcb    open it in KiCad
  hardware/core/trial/core_trial_<len>.json         what went where, what did not fit

It is a FIT TEST, not a layout. No nets, no tracks, no pin-by-pin thought. Courtyards do not overlap; that is
all it promises.
"""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MEGA = os.environ.get("MEGA", os.path.expanduser("~/megacondenser"))
KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
L = float(os.environ.get("CARD_LEN", "80"))
W = 22.0
OX, OY = 100.0, 100.0            # where the card's corner sits on the KiCad sheet
FINGERS = 5.0                    # nothing within this of the connector edge (not from the standard: a guess)
SCREW = 4.5                      # nothing within this of the far end (the hold-down screw)
GAP = 0.1                        # extra room round every courtyard
RING = 0.8                       # extra room round a chip on its own side, for its tracks to get out
EDGE = 0.5                       # nothing within this of the long edges
UNDER = {"A_U2": 1.5, "R_U1": 1.9, "P_U1": 3.3}   # half-width kept clear UNDER each chip, for its heat vias
BOTTOM_MAX = 1.5                 # tallest part allowed under the card (M.2's own limit)
G = 0.2                          # packing grid, mm

MM = pcbnew.FromMM
LR = getattr(pcbnew, "FLIP_DIRECTION_LEFT_RIGHT", True)

# Typical part heights in mm. From memory of the usual packages, NOT from each datasheet.
HEIGHTS = [("0402", 0.55), ("0603", 0.9), ("0805", 1.35), ("1206", 1.8), ("SOT-23", 1.3), ("MSOP", 1.1),
           ("QFN", 0.9), ("WSON", 0.8), ("ESP32", 0.9), ("SOIC", 2.16), ("Crystal", 0.8), ("L_1008", 1.2), ("L_", 1.0)]


def height(fpname):
    for key, h in HEIGHTS:
        if key in fpname:
            return h
    return 1.0


def fpname(fp):
    return str(fp.GetFPID().GetLibItemName())


def take(board, skip=()):
    """Footprints of a board as {ref: (footprint, sheet file)}."""
    out = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in skip:
            out[ref] = (fp, os.path.basename(fp.GetSheetfile()))
    return out


def clean(fp, ref):
    """A copy on the front, turned to 0, at the origin, with no nets."""
    new = pcbnew.FOOTPRINT(fp)
    if new.IsFlipped():
        new.Flip(new.GetPosition(), LR)
    new.SetOrientationDegrees(0)
    new.SetPosition(pcbnew.VECTOR2I(0, 0))
    new.SetReference(ref)
    for pad in new.Pads():
        pad.SetNetCode(0)
    return new


def court(fp):
    """The room a footprint needs where it stands: (x0, y0, x1, y1) in mm.

    Its courtyard and its pads together: one footprint in the library (the SOT-23-5) has a courtyard narrower
    than its own pads.
    """
    half = pcbnew.FromMM(0.025)          # a courtyard line is 0.05 mm wide: measure to its middle
    boxes = []
    for i in fp.GraphicalItems():
        if i.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            b = i.GetBoundingBox()
            boxes.append((b.GetLeft() + half, b.GetTop() + half, b.GetRight() - half, b.GetBottom() - half))
    for pad in fp.Pads():
        b = pad.GetBoundingBox()
        boxes.append((b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
    return (pcbnew.ToMM(min(b[0] for b in boxes)), pcbnew.ToMM(min(b[1] for b in boxes)),
            pcbnew.ToMM(max(b[2] for b in boxes)), pcbnew.ToMM(max(b[3] for b in boxes)))


# ---------------------------------------------------------------- the parts

v5 = take(pcbnew.LoadBoard(os.path.join(MEGA, "hardware/v5/megacondenser_v5.kicad_pcb")))
v6 = take(pcbnew.LoadBoard(os.path.join(MEGA, "hardware/v6/megacondenser_v6.kicad_pcb")))

parts = []        # dicts: ref, fp, group, value, name, h


def add(src, ref, group, newref=None):
    fp, _ = src[ref]
    name = fpname(fp)
    parts.append(dict(ref=newref or ref, fp=clean(fp, newref or ref), group=group, value=fp.GetValue(),
                      name=name, h=height(name)))


P4_SKIP = {"SW17", "SW18", "SW19", "J13", "R12", "R13", "R14", "R15"}     # buttons, header, USB option links
AUD_SKIP = {"J8", "J9", "J10", "MK1", "R54", "FB3"}                       # jacks, speaker socket, mic, old bead
AMP = {"U16", "FB1", "FB2"}
PWR = {"U6", "L2", "C52", "C53", "C49", "R46", "R47", "C50", "C46"}       # the 3.3 V converter
for ref, (fp, sheet) in sorted(v5.items()):
    if sheet == "p4.kicad_sch" and ref not in P4_SKIP:
        add(v5, ref, "P4", "P_" + ref)
    elif sheet == "audio.kicad_sch" and ref not in AUD_SKIP:
        add(v5, ref, "AMP" if ref in AMP else "AUD", "A_" + ref)
    elif sheet == "power.kicad_sch" and ref in PWR:
        add(v5, ref, "PWR", "V_" + ref)
# what v4b added and v5 does not have
add(v5, "U6", "AUD", "A_U17")            # LP5907, the codec's own regulator: same SOT-23-5 package
add(v5, "C55", "AUD", "A_C172")
add(v5, "C55", "AUD", "A_C173")
add(v5, "C58", "AMP", "A_C174")          # 2 x 100 uF more at the amp
add(v5, "C64", "AMP", "A_C175")

RP_SKIP = {"SW17", "SW19", "J13", "U5"}                                   # buttons, header, PSRAM
for ref, (fp, sheet) in sorted(v6.items()):
    if sheet == "rp2350.kicad_sch" and ref not in RP_SKIP:
        add(v6, ref, "RP", "R_" + ref)
    elif sheet.startswith("RPI-RP2350B-MINIMAL"):
        if "RP2350" in fp.GetValue() or "QFN" in fpname(fp):
            continue                                                       # the B chip: replaced below
        add(v6, ref, "RP", "R_" + ref)
    elif sheet == "display.kicad_sch" and fp.GetValue() == "22R":
        add(v6, ref, "RP", "R_" + ref)                                     # the display's series resistors
some_r = next(r for r, (fp, s) in v6.items() if "R_0402" in fpname(fp))
for i in range(5):                                                         # I2C pull-ups 2, link resistors 3
    add(v6, some_r, "RP", "R_RX%d" % (i + 1))
qfn60 = pcbnew.FootprintLoad(os.path.join(KICAD_FP, "Package_DFN_QFN.pretty"), "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm")
qfn60.SetValue("RP2350A")
parts.append(dict(ref="R_U1", fp=clean(qfn60, "R_U1"), group="RP", value="RP2350A", name=fpname(qfn60), h=0.9))

if os.environ.get("SMALL_FLASH"):
    for p in parts:
        if p["value"].startswith("W25Q128"):
            wson = pcbnew.FootprintLoad(os.path.join(KICAD_FP, "Package_SON.pretty"), "WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm")
            wson.SetValue("W25Q128JVPIQ")
            p.update(fp=clean(wson, p["ref"]), value="W25Q128JVPIQ", name=fpname(wson), h=0.8)

# ---------------------------------------------------------------- where things may go

pwr_x1 = L - SCREW
pwr_x0 = pwr_x1 - (15.0 if L >= 80 else 9.5)
ZONES = {                         # group: (x0, x1, y0, y1). The analogue contacts are at the high-y corner.
    "AUD": (FINGERS, 28.0, 12.5, W),
    "RP": (FINGERS, 30.0, 0.0, 13.5),
    "AMP": (FINGERS, 30.0, 0.0, 12.0),
    "P4": (29.0, pwr_x0 + 1.0, 0.0, W),
    "PWR": (pwr_x0, pwr_x1, 0.0, W),
}
ANCHOR = {                        # the big chips stand where they are told
    "A_U2": (10.5, 17.6),                                  # codec, in the analogue corner
    "R_U1": (14.5, 7.0),                                   # RP2350A
    "P_U1": ((29.0 + pwr_x0 + 1.0) / 2, W / 2),            # ESP32-P4
}
NEAR = {"AUD": ANCHOR["A_U2"], "RP": ANCHOR["R_U1"], "P4": ANCHOR["P_U1"], "AMP": (9.0, 3.0),
        "PWR": ((pwr_x0 + pwr_x1) / 2, W / 2)}
TOP_SMALL = ("22pF", "15pF", "27R", "22R")                 # crystal capacitors, USB and display resistors


def side_of(p):
    small = "0402" in p["name"]
    if p["group"] == "AMP":
        return "F" if "1206" in p["name"] else "B"
    if small and p["value"] not in TOP_SMALL:
        return "B"
    if "0603" in p["name"] and p["group"] in ("P4", "RP"):
        return "B"
    return "F"


# ---------------------------------------------------------------- packing

NX, NY = int(round(L / G)), int(round(W / G))
occ = {"F": [bytearray(NY) for _ in range(NX)], "B": [bytearray(NY) for _ in range(NX)]}


def cells(x0, y0, x1, y1):
    return (max(0, int(math.floor(x0 / G + 1e-6))), max(0, int(math.floor(y0 / G + 1e-6))),
            min(NX, int(math.ceil(x1 / G - 1e-6))), min(NY, int(math.ceil(y1 / G - 1e-6))))


def free(side, x0, y0, x1, y1):
    if x0 < FINGERS or x1 > L - SCREW or y0 < EDGE or y1 > W - EDGE:
        return False
    i0, j0, i1, j1 = cells(x0, y0, x1, y1)
    grid = occ[side]
    return not any(any(grid[i][j0:j1]) for i in range(i0, i1))


def mark(side, x0, y0, x1, y1):
    i0, j0, i1, j1 = cells(x0, y0, x1, y1)
    for i in range(i0, i1):
        occ[side][i][j0:j1] = b"\x01" * (j1 - j0)


def size(fp, rot):
    fp.SetOrientationDegrees(rot)
    x0, y0, x1, y1 = court(fp)
    return x1 - x0, y1 - y0


def put(p, side, cx, cy, rot):
    """Stand the footprint so that its courtyard's middle is at (cx, cy) on the card."""
    fp = p["fp"]
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    if side == "B":
        fp.Flip(pcbnew.VECTOR2I(0, 0), LR)
    x0, y0, x1, y1 = court(fp)
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + cx - (x0 + x1) / 2), MM(OY + cy - (y0 + y1) / 2)))
    p.update(side=side, x=round(cx, 2), y=round(cy, 2), rot=rot)


placed, failed = [], []
for p in parts:
    p["side_want"] = side_of(p)
    p["w0"], p["h0"] = size(p["fp"], 0)

# 1. the three chips
for p in parts:
    if p["ref"] in ANCHOR:
        cx, cy = ANCHOR[p["ref"]]
        w, h = p["w0"], p["h0"]
        put(p, "F", cx, cy, 0)
        mark("F", cx - w / 2 - RING, cy - h / 2 - RING, cx + w / 2 + RING, cy + h / 2 + RING)
        u = UNDER[p["ref"]]
        mark("B", cx - u, cy - u, cx + u, cy + u)
        placed.append(p)

# 2. the rest, big parts first, each as near its own chip as there is room
ORDER = {"AMP": 0, "AUD": 1, "RP": 2, "P4": 3, "PWR": 4}
rest = sorted((p for p in parts if p["ref"] not in ANCHOR),
              key=lambda p: (-(p["w0"] * p["h0"] > 8), ORDER[p["group"]], -p["w0"] * p["h0"]))
for p in rest:
    side = p["side_want"]
    if side == "B" and p["h"] > BOTTOM_MAX:
        side = "F"
    zx0, zx1, zy0, zy1 = ZONES[p["group"]]
    nx, ny = NEAR[p["group"]]
    best = None
    for rot in (0, 90):
        w, h = (p["w0"], p["h0"]) if rot == 0 else (p["h0"], p["w0"])
        w, h = w + 2 * GAP, h + 2 * GAP
        x = zx0 + w / 2
        while x <= zx1 - w / 2 + 1e-6:
            y = zy0 + h / 2
            while y <= zy1 - h / 2 + 1e-6:
                d = (x - nx) ** 2 + (y - ny) ** 2
                if (best is None or d < best[0]) and free(side, x - w / 2, y - h / 2, x + w / 2, y + h / 2):
                    best = (d, x, y, rot, w, h)
                y += G
            x += G
    if best is None:
        p["side"] = side
        failed.append(p)
        continue
    _, x, y, rot, w, h = best
    put(p, side, x, y, rot)
    mark(side, x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    placed.append(p)

# ---------------------------------------------------------------- the board file

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
board.GetDesignSettings().SetBoardThickness(MM(0.8))
edge = pcbnew.PCB_SHAPE(board)
edge.SetShape(pcbnew.SHAPE_T_RECT)
edge.SetStart(pcbnew.VECTOR2I(MM(OX), MM(OY)))
edge.SetEnd(pcbnew.VECTOR2I(MM(OX + L), MM(OY + W)))
edge.SetLayer(pcbnew.Edge_Cuts)
edge.SetWidth(MM(0.1))
board.Add(edge)
for x0, x1, note in ((0, FINGERS, "CONNECTOR EDGE: KEEP CLEAR"), (L - SCREW, L, "SCREW")):
    for layer in (pcbnew.Dwgs_User,):
        r = pcbnew.PCB_SHAPE(board)
        r.SetShape(pcbnew.SHAPE_T_RECT)
        r.SetStart(pcbnew.VECTOR2I(MM(OX + x0), MM(OY)))
        r.SetEnd(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + W)))
        r.SetLayer(layer)
        r.SetWidth(MM(0.1))
        board.Add(r)
for p in placed:
    board.Add(p["fp"])

out_dir = os.path.join(ROOT, "hardware", "core", "trial")
os.makedirs(out_dir, exist_ok=True)
stem = os.path.join(out_dir, "core_trial_%d%s" % (L, "_smallflash" if os.environ.get("SMALL_FLASH") else ""))
pcbnew.SaveBoard(stem + ".kicad_pcb", board)

# ---------------------------------------------------------------- the report

usable = (L - FINGERS - SCREW) * (W - 2 * EDGE)


def area(ps):
    return sum(p["w0"] * p["h0"] for p in ps)


report = {
    "card_mm": [L, W],
    "usable_mm2_per_side": round(usable, 1),
    "parts": len(parts),
    "placed": len(placed),
    "not_placed": [dict(ref=p["ref"], value=p["value"], group=p["group"], side=p["side"]) for p in failed],
    "top": {"parts": sum(p["side"] == "F" for p in placed),
            "courtyard_mm2": round(area([p for p in placed if p["side"] == "F"]), 1)},
    "bottom": {"parts": sum(p["side"] == "B" for p in placed),
               "courtyard_mm2": round(area([p for p in placed if p["side"] == "B"]), 1),
               "tallest_mm": max([p["h"] for p in placed if p["side"] == "B"] or [0])},
    "tallest_top_mm": max(p["h"] for p in placed if p["side"] == "F"),
    "by_group": {g: sum(p["group"] == g for p in parts) for g in ORDER},
    "placement": [dict(ref=p["ref"], value=p["value"], group=p["group"], side=p["side"], x=p["x"], y=p["y"],
                       rot=p["rot"]) for p in placed],
}
report["top"]["fill_percent"] = round(100 * report["top"]["courtyard_mm2"] / usable)
report["bottom"]["fill_percent"] = round(100 * report["bottom"]["courtyard_mm2"] / usable)
json.dump(report, open(stem + ".json", "w"), indent=1)
print(json.dumps({k: v for k, v in report.items() if k != "placement"}, indent=1))
sys.exit(1 if failed else 0)
