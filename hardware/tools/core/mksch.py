"""Draws the card's circuit as KiCad 10 schematic sheets, straight from circuit.py.

    python3 hardware/tools/core/mksch.py              writes hardware/core/core.kicad_sch and its four sheets
    python3 hardware/tools/core/mksch.py --check F    compares a netlist KiCad exported from them (file F) with circuit.py
    python3 hardware/tools/core/mksch.py --harvest    once, on a machine with megacondenser and KiCad: refreshes
                                                      sch_symbols.txt and pin_names.json (both are kept in the repo)

circuit.py stays the one place where a net or a pin is decided. Nothing here adds or changes a connection: this
file only draws what circuit.py says, so the drawing cannot drift from the board.

The style is megacondenser's (its writer is hardware/tools/v4/schgen.py, from which the Sheet class below is
adapted): no wires. Every connection is by name. Two pins that carry the same label are joined; supplies and
ground are the usual power symbols. Each chip is a box with its maker's pin names. Each small part is one line
of a list: the net on its pin 1, the part, the net on its pin 2.

Pin names: Raspberry Pi's for the RP2350A (KiCad's own library), Espressif's for the ESP32-P4 and the makers'
for the rest (megacondenser's library, hardware/lib/megacondenser.kicad_sym).
"""
import json
import math
import os
import re
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit  # noqa: E402

OUT = os.path.abspath(os.path.join(HERE, "..", "..", "core"))
PROJECT = "core"
SYMBOLS = os.path.join(HERE, "sch_symbols.txt")
NAMES = os.path.join(HERE, "pin_names.json")
GRID = 1.27
POWER = ("GND", "+3V3", "+5V", "+5VA", "+3V3A")           # nets drawn with a power symbol
# which sheet a part is on, by its group in circuit.py
SHEETS = [("rp", "RP2350A: the interface chip, its flash and crystal, and the link to the P4", ("RP", "LINK")),
          ("p4", "ESP32-P4: the sound chip, its flash, crystal, reset and 1.1 V converter", ("P4", "P4PWR")),
          ("audio", "The codec and the speaker amp", ("AUD", "AMP")),
          ("power", "The 3.3 V converter, the connector and the test pads", ("PWR", "EDGE", "TP"))]
# part value -> whose pin names (a key of pin_names.json)
KIND = {"RP2350A": "RP2350A", "ESP32-P4NRW32X": "ESP32-P4X", "ES8388": "ES8388", "NS4150B": "NS4150B", "TLV62569DBVR": "TLV62569DBV",
        "W25Q128JVPIQ": "W25Q128JVS", "APX803-29SAG": "RESET_OD", "12MHz": "Crystal_3225", "40MHz": "Crystal_3225",
        "LP5907MFX-3.3": "LP5907"}
TWO = {"R": "Device:R", "C": "Device:C", "L": "core:L", "FB": "Device:FerriteBead_Small", "TP": "Connector:TestPoint"}


def uid(kind, key):
    """The same id every run, so KiCad sees the same part when the drawing is made again."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "boib-core/sch/%s/%s" % (kind, key)))


def sheet_of(group):
    return [name for name, _, groups in SHEETS if group in groups][0]


def link(ref, group):
    """Where a part is in the drawing: what the board's footprint points at, so KiCad can compare the two."""
    return "/%s/%s" % (uid("sheet", sheet_of(group)), uid("sym", ref))


def snap(v):
    return round(round(v / GRID) * GRID, 2)


_names = None


def pin_name(ref, p, num):
    """The maker's name for a chip's pin; for the connector, the contact's name on the card."""
    global _names
    if _names is None:
        _names = json.load(open(NAMES))
    if ref == "J1":
        if int(num) in circuit.EDGE_FACE_GROUND:
            return "GND_FACE"                                   # ground on the face board only: joined to nothing here
        v = circuit.EDGE[int(num)]
        return {"RP_RUN": "RESET", "+3V3": "3V3_OUT", "+5V": "5V_IN", "+5VA": "5V_AUDIO"}.get(v, v)
    return _names.get(KIND.get(p["value"], ""), {}).get(num, num)


def unconnected(ref, p, num):
    """The name KiCad gives the net of a pin that joins nothing. The board's pad carries the same name, so that
    KiCad's comparison of board and drawing finds them equal."""
    name = pin_name(ref, p, num)
    return "unconnected-(%s-%s-Pad%s)" % (ref, name, num) if name != num else "unconnected-(%s-Pad%s)" % (ref, num)


# ---------------------------------------------------------------- symbols
def blocks():
    """lib_id -> the symbol's text, as it stands inside a sheet's (lib_symbols ...)."""
    out = {}
    for blk in open(SYMBOLS).read().split("\n;;\n"):
        m = re.match(r'\t\t\(symbol "([^"]*)"', blk)
        if m:
            out[m.group(1)] = blk.rstrip("\n")
    return out


def lib_pins(text):
    """{number: (x, y, angle)} of a symbol's pins, in the library's own coordinates (y up)."""
    pins = {}
    for m in re.finditer(r'\(pin\s+\w+\s+\w+\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)\s*\(length\s+([-\d.]+)\)[\s\S]*?\(name\s+"[^"]*"[\s\S]*?\(number\s+"([^"]*)"', text):
        x, y, ang, ln, num = m.groups()
        pins.setdefault(num, (float(x), float(y), float(ang)))
    return pins


def _prop(name, value, x, y, hide=False, just="left"):
    return ('\t\t\t(property "%s" "%s"\n\t\t\t\t(at %s %s 0)\n\t\t\t\t(show_name no)\n\t\t\t\t(do_not_autoplace no)%s\n\t\t\t\t(effects\n'
            '\t\t\t\t\t(font\n\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t)\n\t\t\t\t\t(justify %s)\n\t\t\t\t)\n\t\t\t)'
            % (name, value, x, y, "\n\t\t\t\t(hide yes)" if hide else "", just))


def box(lib_id, left, right, prefix="U"):
    """A chip as a box: `left` and `right` are lists of (number, name), top to bottom. Returns (text, size)."""
    rows = max(len(left), len(right))
    chars = max([len(n) for _, n in left] + [1]) + max([len(n) for _, n in right] + [1])
    w = max(12.7, math.ceil((chars * 1.05 + 5) / 5.08) * 5.08)
    h = (rows + 1) * 2.54
    name = lib_id.split(":")[1]
    top = (rows - 1) * 1.27
    out = ['\t\t(symbol "%s"\n\t\t\t(pin_names\n\t\t\t\t(offset 1.016)\n\t\t\t)\n\t\t\t(exclude_from_sim no)\n\t\t\t(in_bom yes)\n\t\t\t(on_board yes)\n'
           '\t\t\t(in_pos_files yes)\n\t\t\t(duplicate_pin_numbers_are_jumpers no)' % lib_id,
           _prop("Reference", prefix, -w / 2, round(h / 2 + 3.81, 2)), _prop("Value", name, -w / 2, round(h / 2 + 1.27, 2)),
           _prop("Footprint", "", 0, 0, True), _prop("Datasheet", "", 0, 0, True), _prop("Description", "", 0, 0, True),
           '\t\t\t(symbol "%s_0_1"\n\t\t\t\t(rectangle\n\t\t\t\t\t(start %s %s)\n\t\t\t\t\t(end %s %s)\n\t\t\t\t\t(stroke\n\t\t\t\t\t\t(width 0.254)\n'
           '\t\t\t\t\t\t(type default)\n\t\t\t\t\t)\n\t\t\t\t\t(fill\n\t\t\t\t\t\t(type background)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)'
           % (name, -w / 2, round(h / 2, 2), w / 2, round(-h / 2, 2)), '\t\t\t(symbol "%s_1_1"' % name]
    for side, x, ang in ((left, -w / 2 - 2.54, 0), (right, w / 2 + 2.54, 180)):
        for i, (num, pname) in enumerate(side):
            out.append('\t\t\t\t(pin passive line\n\t\t\t\t\t(at %s %s %d)\n\t\t\t\t\t(length 2.54)\n\t\t\t\t\t(name "%s"\n\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n'
                       '\t\t\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t\t(number "%s"\n\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n'
                       '\t\t\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)' % (round(x, 2), round(top - i * 2.54, 2), ang, pname, num))
    out.append('\t\t\t)\n\t\t\t(embedded_fonts no)\n\t\t)')
    return "\n".join(out), (w, h)


def _transform(px, py, ang, rot):
    """A library pin (y up) -> its place on the sheet (y down) relative to the symbol, and the way it points out."""
    vx, vy = px, -py
    a = (ang + 180) % 360
    c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    return vx * c + vy * s, -vx * s + vy * c, (a + rot) % 360


# ---------------------------------------------------------------- a sheet
class Sheet:
    def __init__(self, name, title, lib):
        self.name, self.title, self.lib = name, title, lib
        self.items, self.used, self.n = [], set(), 0
        self.uuid = uid("sheet", name)

    def _id(self):
        self.n += 1
        return uid("item", "%s/%d" % (self.name, self.n))

    def place(self, lib_id, x, y, ref, value, footprint="", lcsc="", rot=0, size=None, bom=True):
        """Put a symbol on the sheet. Returns {pin number: (X, Y, outward angle)}."""
        self.used.add(lib_id)
        x, y = snap(x), snap(y)
        pins = {}
        for num, (px, py, ang) in lib_pins(self.lib[lib_id]).items():
            dx, dy, a = _transform(px, py, ang, rot)
            pins[num] = (round(x + dx, 2), round(y + dy, 2), a)
        power = ref.startswith("#")
        gnd = lib_id.endswith("GND")
        props = [("Reference", ref), ("Value", value), ("Footprint", footprint), ("Datasheet", ""), ("Description", "")]
        if lcsc:
            props.append(("LCSC", lcsc))
        lines = ['\t(symbol\n\t\t(lib_id "%s")\n\t\t(at %s %s %d)\n\t\t(unit 1)\n\t\t(body_style 1)\n\t\t(exclude_from_sim no)\n\t\t(in_bom %s)\n'
                 '\t\t(on_board yes)\n\t\t(in_pos_files yes)\n\t\t(dnp no)\n\t\t(uuid "%s")'
                 % (lib_id, x, y, rot, "no" if power or not bom else "yes", self._id() if power else uid("sym", ref))]
        xs, ys = sorted({p[0] for p in pins.values()}), sorted({p[1] for p in pins.values()})
        for k, v in props:
            shown = k == "Value" if power else k in ("Reference", "Value")
            if power:
                dx, dy = 0, (3.81 if gnd else -3.81) * (1 if rot == 0 else -1) if rot in (0, 180) else 0
                if rot in (90, 270):
                    dx = 5.08 if (rot == 90) == gnd else -5.08
                just = "center" if rot in (0, 180) else ("left" if dx > 0 else "right")
            elif size:                      # a box: name above its top left corner
                dx, dy, just = -size[0] / 2, -size[1] / 2 - (3.81 if k == "Reference" else 1.27), "left"
            elif len(ys) == 1:              # pins in a row: name and value side by side above the part
                dx, dy, just = (-1.27, -3.175, "right") if k == "Reference" else (1.27, -3.175, "left")
            else:
                dx, dy, just = 2.54, (-1.27 if k == "Reference" else 1.27), "left"
            # a field's angle is counted from its symbol's: on a symbol turned a quarter turn, 90 makes the text level
            # (and on one turned 90, KiCad then reads "left" and "right" the other way round)
            if rot == 90:
                just = {"left": "right", "right": "left"}.get(just, just)
            lines.append('\t\t(property "%s" "%s"\n\t\t\t(at %s %s %d)%s\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)%s\n\t\t\t)\n\t\t)'
                         % (k, v.replace('"', '\\"'), snap(x + dx), snap(y + dy), 90 if rot in (90, 270) else 0, "" if shown else "\n\t\t\t(hide yes)",
                            "" if just == "center" else "\n\t\t\t\t(justify %s)" % just))
        for num in pins:
            lines.append('\t\t(pin "%s"\n\t\t\t(uuid "%s")\n\t\t)' % (num, self._id()))
        lines.append('\t\t(instances\n\t\t\t(project "%s"\n\t\t\t\t(path "/{ROOT}/%s"\n\t\t\t\t\t(reference "%s")\n\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)'
                     % (PROJECT, self.uuid, ref))
        self.items.append("\n".join(lines))
        return pins

    def label(self, x, y, name, angle):
        just = "left" if angle in (0, 90) else "right"
        self.items.append('\t(global_label "%s"\n\t\t(shape passive)\n\t\t(at %s %s %d)\n\t\t(fields_autoplaced yes)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n'
                          '\t\t\t)\n\t\t\t(justify %s)\n\t\t)\n\t\t(uuid "%s")\n\t\t(property "Intersheetrefs" "${INTERSHEET_REFS}"\n\t\t\t(at %s %s 0)\n\t\t\t(hide yes)\n'
                          '\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left)\n\t\t\t)\n\t\t)\n\t)'
                          % (name, snap(x), snap(y), angle, just, self._id(), snap(x), snap(y)))

    def power(self, x, y, net, outward):
        gnd = net == "GND"
        lib_id = "power:GND" if gnd else "power:" + net if "power:" + net in self.lib else "power:+5V"
        self.place(lib_id, x, y, ref="#PWR%s%03d" % (self.name[:2].upper(), self.n), value=net, rot=((outward + 90) if gnd else (outward - 90)) % 360)

    def flag(self, x, y, outward):
        """The flag that tells KiCad's check a supply is fed: back to back with a power symbol that points `outward`."""
        self.place("power:PWR_FLAG", x, y, ref="#FLG%s%03d" % (self.name[:2].upper(), self.n), value="PWR_FLAG", rot=(outward + 90) % 360)

    def nc(self, x, y):
        self.items.append('\t(no_connect\n\t\t(at %s %s)\n\t\t(uuid "%s")\n\t)' % (snap(x), snap(y), self._id()))

    def text(self, x, y, s, size=1.27):
        self.items.append('\t(text "%s"\n\t\t(exclude_from_sim no)\n\t\t(at %s %s 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size %s %s)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n'
                          '\t\t(uuid "%s")\n\t)' % (s.replace('"', '\\"'), snap(x), snap(y), size, size, self._id()))

    def pin(self, at, net):
        """What stands on a pin's end: a power symbol, a label, or a 'not connected' cross."""
        x, y, a = at
        if net is None:
            self.nc(x, y)
        elif net in POWER:
            self.power(x, y, net, int(a))
        else:
            self.label(x, y, net, int(a) % 360)

    def render(self, root):
        libs = "\n".join(self.lib[k] for k in sorted(self.used))
        return ('(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n\t(uuid "%s")\n\t(paper "A3")\n\t(title_block\n'
                '\t\t(title "%s")\n\t\t(company "Boib core card")\n\t\t(comment 1 "Drawn by hardware/tools/core/mksch.py from circuit.py. Do not edit by hand.")\n\t)\n'
                '\t(lib_symbols\n%s\n\t)\n%s\n\t(embedded_fonts no)\n)\n' % (self.uuid, self.title.split(":")[0].replace('"', '\\"'), libs, "\n".join(self.items).replace("{ROOT}", root)))


# ---------------------------------------------------------------- the drawing
LW = 30.48           # room for a net name beside a pin


def chip(sh, lib, ref, p, names, x, y):
    """Draw one chip with its top left at (x, y). Returns the room it took (w, h)."""
    nums = sorted(p["pins"], key=int)
    if ref == "J1":                                             # the connector: top face on the left, underside on the right
        left = [n for n in nums if int(n) % 2]
        right = [n for n in nums if not int(n) % 2]
    else:
        left, right = nums[:(len(nums) + 1) // 2], nums[(len(nums) + 1) // 2:]
    nm = {n: pin_name(ref, p, n) for n in nums}
    lib_id = "core:" + re.sub(r"[^A-Za-z0-9_.-]", "_", p["value"])
    if lib_id not in lib:
        lib[lib_id], size = box(lib_id, [(n, nm[n]) for n in left], [(n, nm[n]) for n in right], ref.rstrip("0123456789"))
        lib[lib_id + "#size"] = size
    w, h = lib[lib_id + "#size"]
    cx, cy = snap(x + LW + 2.54 + w / 2), snap(y + 6.35 + h / 2)
    pins = sh.place(lib_id, cx, cy, ref, p["value"], p["fp"], p["lcsc"], size=(w, h), bom=ref != "J1")     # the card's own edge is not a bought part
    for n in nums:
        sh.pin(pins[n], p["pins"][n])
    if ref == "J1":
        sh.text(x, y + h + 11.43, "GND_FACE (contacts %s): ground on the face board only. The card joins them to nothing; the face board must ground them."
                % ", ".join(str(n) for n in sorted(circuit.EDGE_FACE_GROUND)))
        sh.text(x, y + h + 13.97, "Odd contacts (left) are on the card's top face, even ones (right) underneath.")
        return w + 5.08 + 2 * LW, h + 8.89 + 7.62
    return w + 5.08 + 2 * LW, h + 8.89


def line(sh, ref, p, x, y):
    """One small part as one line of the list: [net on pin 1] part [net on pin 2]."""
    lib_id = TWO[ref.rstrip("0123456789")]
    lp = lib_pins(sh.lib[lib_id])
    rot = [r for r in (90, 0, 180, 270) if _transform(*lp["1"], r)[2] == 180][0]      # turned so that pin 1 points left
    dx, dy, _ = _transform(*lp["1"], rot)
    pins = sh.place(lib_id, x - dx, y - dy, ref, p["value"], p["fp"], p["lcsc"], rot=rot, bom=not ref.startswith("TP"))   # nor is a test pad
    for n in sorted(pins):                                      # a test pad has one pin
        sh.pin(pins[n], p["pins"][n])


def build():
    c = circuit.build()
    lib = blocks()
    names = json.load(open(NAMES))
    sheets = []
    for name, title, groups in SHEETS:
        sh = Sheet(name, title, lib)
        parts = [(r, p) for r, p in c.parts.items() if p["group"] in groups]
        chips = [(r, p) for r, p in parts if len([n for n in p["pins"]]) > 2 or r == "J1"]
        small = [(r, p) for r, p in parts if (r, p) not in chips]
        sh.text(15.24, 19.05, title, 2.54)
        sh.text(15.24, 22.86, "No wires: two pins with the same name are joined. Each small part is one line: the net on its pin 1, the part, the net on its pin 2.")
        # chips: biggest first, in columns from the left
        x, y, colw = 15.24, 25.4, 0
        for r, p in sorted(chips, key=lambda rp: -len(rp[1]["pins"])):
            rows = (len(p["pins"]) + 1) // 2 if r != "J1" else 34
            need = (rows + 1) * 2.54 + 8.89
            if y + need > 285 and y > 21:
                x, y, colw = x + colw + 5.08, 25.4, 0
            w, h = chip(sh, lib, r, p, names, x, y)
            y, colw = y + h + 5.08, max(colw, w)
        x = x + colw + 10.16
        # small parts: a list, ordered by the net on pin 1 and then by name, in columns
        def key(rp):
            r, p = rp
            return (r.startswith("TP"), str(p["pins"]["1"]), r.rstrip("0123456789"), int(re.sub(r"\D", "", r)))
        y = 31.75
        for r, p in sorted(small, key=key):
            if y > 266:
                x, y = x + 2 * LW + 7.62 + 5.08, 31.75
            line(sh, r, p, x + LW, y)
            y += 7.62
        sheets.append(sh)
    # Every supply gets one flag: it tells KiCad's check that the net is fed (through the connector, or by a converter
    # whose pins are drawn as plain pins). KiCad wants the flag on a sheet where that supply has a real pin: the
    # power sheet if it has one, else the first sheet that has.
    spot = {}
    for net in POWER:
        users = [sh for sh, (_, _, groups) in zip(sheets, SHEETS)
                 if any(net in p["pins"].values() for p in c.parts.values() if p["group"] in groups)]
        sh = sheets[-1] if sheets[-1] in users else users[0]
        i = spot[sh.name] = spot.get(sh.name, -1) + 1
        if i == 0:
            sh.text(15.24, 262.89, "Fed from outside this drawing, or by a converter on the card:")
        out = 270 if net == "GND" else 90
        sh.power(snap(25.4 + i * 15.24), 273.05, net, out)
        sh.flag(snap(25.4 + i * 15.24), 273.05, out)
    return c, sheets


def write_library(lib):
    """The card's own symbols as a KiCad library, and the tables that tell KiCad where the card's libraries are."""
    out = ['(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "10.0")']
    for k in sorted(k for k in lib if k.startswith("core:") and "#" not in k):
        blk = lib[k].replace('(symbol "%s"' % k, '(symbol "%s"' % k.split(":")[1], 1)
        out.append("\n".join(ln[1:] if ln.startswith("\t") else ln for ln in blk.split("\n")))
    out.append(")\n")
    os.makedirs(os.path.join(OUT, "lib"), exist_ok=True)
    open(os.path.join(OUT, "lib", "core.kicad_sym"), "w").write("\n".join(out))
    open(os.path.join(OUT, "sym-lib-table"), "w").write(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "core") (type "KiCad") (uri "${KIPRJMOD}/lib/core.kicad_sym") (options "") (descr "The core card\'s own symbols, written by mksch.py"))\n)\n')
    # the card's four own footprints live in one folder; circuit.py names them by the library each came from
    open(os.path.join(OUT, "fp-lib-table"), "w").write("(fp_lib_table\n\t(version 7)\n" + "".join(
        '\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/lib/core.pretty") (options "") (descr "The core card\'s own footprints"))\n' % n
        for n in ("core", "megacondenser", "rpi")) + ")\n")


def write(sheets):
    root = uid("sheet", "root")
    out = ['(kicad_sch\n\t(version 20260306)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n\t(uuid "%s")\n\t(paper "A4")\n\t(title_block\n'
           '\t\t(title "Boib core card")\n\t\t(company "Boib core card")\n\t\t(comment 1 "Drawn by hardware/tools/core/mksch.py from circuit.py. Do not edit by hand.")\n\t)\n\t(lib_symbols)' % root]
    for i, sh in enumerate(sheets):
        x, y, w, h = 25.4 + (i % 2) * 127, 40.64 + (i // 2) * 50.8, 114.3, 30.48
        fname = "%s_%s.kicad_sch" % (PROJECT, sh.name)
        open(os.path.join(OUT, fname), "w").write(sh.render(root))
        out.append('\t(sheet\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n\t\t(fields_autoplaced yes)\n'
                   '\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill\n\t\t\t(color 0 0 0 0)\n\t\t)\n\t\t(uuid "%s")\n'
                   '\t\t(property "Sheetname" "%s"\n\t\t\t(at %s %s 0)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n'
                   '\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n\t\t(property "Sheetfile" "%s"\n\t\t\t(at %s %s 0)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n\t\t\t(effects\n'
                   '\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)\n\t\t(instances\n\t\t\t(project "%s"\n\t\t\t\t(path "/%s"\n'
                   '\t\t\t\t\t(page "%d")\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)'
                   % (x, y, w, h, sh.uuid, sh.name, x, round(y - 0.7, 3), fname, x, round(y + h + 0.6, 3), PROJECT, root, i + 2))
        out.append('\t(text "%s"\n\t\t(exclude_from_sim no)\n\t\t(at %s %s 0)\n\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)\n\t\t(uuid "%s")\n\t)'
                   % (sh.title.replace('"', '\\"'), x + 2.54, y + 7.62, uid("item", "root/%d" % i)))
    out.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
    open(os.path.join(OUT, PROJECT + ".kicad_sch"), "w").write("\n".join(out))


def check(path):
    """Compare a netlist KiCad exported from the drawing with circuit.py, pin by pin. Returns the differences."""
    c = circuit.build()
    s = open(path).read()
    seen = {}
    for m in re.finditer(r'\(net\s+\(code\s+"?\d+"?\)\s+\(name\s+"([^"]*)"\)([\s\S]*?)(?=\n\s*\(net\s+\(code|\Z)', s):
        net = m.group(1)
        for ref, pin in re.findall(r'\(node\s+\(ref\s+"([^"]*)"\)\s+\(pin\s+"([^"]*)"\)', m.group(2)):
            seen[(ref, pin)] = net
    bad = []
    for ref, p in c.parts.items():
        for pin, net in p["pins"].items():
            if ref.startswith("TP") and pin == "2":
                continue                                        # a test pad has one pad
            got = seen.pop((ref, pin), None)
            if net is None:
                if got is not None and not got.startswith("unconnected-"):
                    bad.append("%s.%s should join nothing; the drawing has %s" % (ref, pin, got))
            elif got is None or got.lstrip("/") != net:
                bad.append("%s.%s should be %s; the drawing has %s" % (ref, pin, net, got))
    bad += ["%s.%s is in the drawing (%s) but not in circuit.py" % (r, pn, n) for (r, pn), n in seen.items() if not r.startswith("#")]
    return bad, len(c.parts)


def harvest():
    """Copy the few stock symbols the sheets use, and every chip's pin names, into the two files beside this one."""
    mc = "/Users/dave/megacondenser/hardware"
    stock = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"

    def cut(s, a):                                             # the s-expression that starts at s[a]
        depth, i, instr = 0, a, False
        while True:
            ch = s[i]
            if instr:
                if ch == "\\":
                    i += 1
                elif ch == '"':
                    instr = False
            elif ch == '"':
                instr = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return s[a:i + 1]
            i += 1
    got = {}
    for f, ids in (("v5/p4.kicad_sch", ("Device:R", "Device:C", "megadcondenser:L", "power:GND", "power:+3V3", "power:PWR_FLAG")),
                   ("v5/audio.kicad_sch", ("Device:FerriteBead_Small", "power:+5V"))):
        s = open(os.path.join(mc, f)).read()
        for i in ids:
            a = s.index('\t\t(symbol "%s"' % i)
            got[i] = "\t\t" + cut(s, a + 2)
    got["core:L"] = got.pop("megadcondenser:L").replace('(symbol "megadcondenser:L"', '(symbol "core:L"', 1)
    s = open(os.path.join(stock, "Connector.kicad_sym")).read()
    a = s.index('\t(symbol "TestPoint"')
    blk = cut(s, a + 1).replace('(symbol "TestPoint"', '(symbol "Connector:TestPoint"', 1)
    got["Connector:TestPoint"] = "\n".join("\t" + ln for ln in ("\t" + blk).split("\n"))
    open(SYMBOLS, "w").write("\n;;\n".join(got[k] for k in sorted(got)) + "\n")
    names = {}
    s = open(os.path.join(mc, "lib", "megacondenser.kicad_sym")).read()
    for sym in sorted(set(KIND.values()) - {"RP2350A"}):
        blk = cut(s, s.index('  (symbol "%s"' % sym) + 2)
        names[sym] = {n: nm for nm, n in re.findall(r'\(name "([^"]*)"[\s\S]*?\(number "([^"]*)"', blk)}
    names["W25Q128JVS"]["9"] = "EP"                            # the WSON package's centre pad
    s = open(os.path.join(stock, "MCU_RaspberryPi.kicad_sym")).read()
    blk = cut(s, s.index('\t(symbol "RP2350A"') + 1)
    names["RP2350A"] = {n: nm for nm, n in re.findall(r'\(name "([^"]*)"[\s\S]*?\(number "([^"]*)"', blk)}
    json.dump(names, open(NAMES, "w"), indent=0, sort_keys=True)
    print("symbols:", ", ".join(sorted(got)))
    print("pin names:", ", ".join("%s (%d)" % (k, len(v)) for k, v in sorted(names.items())))


if __name__ == "__main__":
    if "--harvest" in sys.argv:
        harvest()
    elif "--check" in sys.argv:
        bad, n = check(sys.argv[sys.argv.index("--check") + 1])
        print("drawing against circuit.py: %d parts, %s" % (n, "every pin agrees" if not bad else "%d differences" % len(bad)))
        for b in bad[:40]:
            print("  ", b)
        sys.exit(1 if bad else 0)
    else:
        c, sheets = build()
        write(sheets)
        write_library(sheets[0].lib)
        print("circuit drawing: %d sheets, %d parts: %s" % (len(sheets), len(c.parts), ", ".join("%s_%s.kicad_sch" % (PROJECT, s.name) for s in sheets)))
