"""Compares the core card's circuit with the boards it was copied from, pin by pin.

    python3 hardware/tools/core/check_sources.py

It needs the netlists of the three source boards. If they are not there it makes them itself with KiCad, into
hardware/core/.cache/nl (nothing in megacondenser is changed):

    kicad-cli sch export netlist --format kicadsexpr -o <v>.net ~/megacondenser/hardware/<v>/megacondenser_<v>.kicad_sch

For every pin of every chip it asks: what hangs on this pin's net (which values of resistor, capacitor, coil,
and which pins of other chips)? and prints each pin where the card's answer differs from the source board's.
Differences that are meant are listed in EXPECTED with the reason; anything else is a fault to look at.
"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circuit                      # noqa: E402
from nl import Netlist, parse, kids, kid   # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
NL = os.environ.get("NL", os.path.join(ROOT, "hardware", "core", ".cache", "nl"))
MEGA = os.environ.get("MEGA", os.path.expanduser("~/megacondenser"))
KICAD_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"


def netlists():
    """The three source netlists, exported from megacondenser's schematics if they are not here yet."""
    import subprocess
    os.makedirs(NL, exist_ok=True)
    for v in ("v4b", "v5", "v6"):
        out = os.path.join(NL, v + ".net")
        if not os.path.exists(out):
            sch = os.path.join(MEGA, "hardware", v, "megacondenser_%s.kicad_sch" % v)
            subprocess.run([KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, sch],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
KICAD_SYM = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/MCU_RaspberryPi.kicad_sym"
PASSIVE = re.compile(r"^(C|R|L|FB|Y)\d+$")
CHIPS = re.compile(r"^U\d+$")


def base(name):
    """Pin name without its pad number: 'IOVDD_15_15' -> 'IOVDD', 'GPIO4_1' -> 'GPIO4', '~{CS}_1' -> 'CS'."""
    name = re.sub(r"(_\d+)+$", "", name)
    name = name.replace("~{", "").replace("}", "")
    name = re.sub(r"^VDD_HP_\d$", "VDD_HP", re.sub(r"^VDD_PSRAM_\d$", "VDD_PSRAM", name))
    return name.split("/")[0]


def chip(value):
    """A chip's name, short. The RP2350A and RP2350B count as the same chip here."""
    return "RP2350" if value.startswith("RP2350") else value.split("-")[0][:8]


def norm(value):
    return {"10uF/0805": "10uF"}.get(value, value).split(" ")[0]


class Mine:
    """The card's circuit, with the same questions answerable as a Netlist."""

    def __init__(self, c):
        self.c = c
        self.nets = c.nets()

    def sig(self, ref, pad, pinname_of):
        net = self.c.parts[ref]["pins"].get(str(pad))
        if net is None:
            return ("open",)
        out = []
        for r, p in self.nets[net]:
            if r == ref:
                continue
            part = self.c.parts[r]
            if PASSIVE.match(r):
                out.append(norm(part["value"]))
            elif CHIPS.match(r):
                out.append("%s.%s" % (chip(part["value"]), pinname_of(r, p)))
        return tuple(sorted(out)) if net not in ("GND", "+3V3", "+5V", "+5VA") else ("rail",)


def src_sig(nl, ref, pad):
    net = nl.pin_net.get((ref, str(pad)))
    if net is None or net.startswith("unconnected"):
        return ("open",)
    if net in ("GND", "+3V3", "+5V"):
        return ("rail",)
    out = []
    for r, p, fn in nl.nets[net]:
        if r == ref:
            continue
        if PASSIVE.match(r):
            out.append(norm(nl.parts[r]["value"]))
        elif CHIPS.match(r):
            out.append("%s.%s" % (chip(nl.parts[r]["value"]), base(fn)))
    return tuple(sorted(out))


def rp_symbol_pins(name):
    t = parse(open(KICAD_SYM).read())
    for s in kids(t, "symbol"):
        if s[1] == name:
            return {kid(p, "number")[1]: kid(p, "name")[1] for u in kids(s, "symbol") for p in kids(u, "pin")}
    raise SystemExit("no symbol " + name)


# (my ref, pin name) -> why the answer differs from the source board on purpose
# rails whose count of capacitors differs from the source on purpose
EXPECTED_RAILS = {
    "RP_1V1": "one of v6's three 100 nF is 4.7 uF here (pin 23), as Raspberry Pi's datasheet asks",
}
EXPECTED = {
    ("U8", "LIN2"): "no microphone: input left open",
    ("U8", "CDATA"): "pull-up now to +3V3 (the P4's rail), v4b had it on +3V3A only because of where it stood",
    ("U8", "CCLK"): "as CDATA",
    ("U10", "IN"): "NEW bead FB3 between the amp's 5 V and the regulator",
    ("U10", "EN"): "as IN",
    ("U9", "VCC"): "the amp's 5 V is its own rail (+5VA) with its own contacts",
    ("U1", "~{QSPI_SS}"): "no PSRAM on this card",
    ("U1", "QSPI_SD0"): "no PSRAM", ("U1", "QSPI_SD1"): "no PSRAM", ("U1", "QSPI_SD2"): "no PSRAM",
    ("U1", "QSPI_SD3"): "no PSRAM", ("U1", "QSPI_SCLK"): "no PSRAM",
    ("U1", "RUN"): "v6 tied RUN to the P4-era CHIP_PU net with a button; here it is the RESET contact",
    ("U1", "DVDD"): "pin 23's capacitor is 4.7 uF, not 100 nF: Raspberry Pi's datasheet (6.1.3, 6.3.8.1). Decided 2026-11-30",
    ("U1", "VREG_FB"): "as DVDD (the same 1.1 V net)",
    ("U1", "SWCLK"): "to the edge (contacts 18, 20), not a header", ("U1", "SWDIO"): "as SWCLK",
    ("U2", "DO"): "no PSRAM sharing the flash's lines", ("U2", "WP"): "no PSRAM", ("U2", "DI"): "no PSRAM",
    ("U2", "CLK"): "no PSRAM", ("U2", "HOLD"): "no PSRAM",
    ("U7", "RESET"): "NEW: 1k from the RP2350 on the P4's reset line",
    ("U8", "HPVDD"): "v4b's three pull-ups (I2C x2, headphone detect) stood on +3V3A; here they are on +3V3",
    ("U8", "AVDD"): "as HPVDD", ("U10", "OUT"): "as the codec's HPVDD",
    ("U9", "CTRL"): "the P4 switches the amp now, not the RP2350",
    ("U8", "LOUT1"): "the 22 ohm now comes before the 100 uF, not after it (same parts in series)",
    ("U8", "ROUT1"): "as LOUT1",
    ("U3", "GPIO35"): "NEW: 1k from the RP2350 as well as the 10k pull-up",
    ("U3", "CHIP_PU"): "NEW: 1k from the RP2350; no button on the card",
    ("U3", "GPIO37"): "NEW: the link (33R to the RP2350), not a header",
    ("U3", "GPIO38"): "as GPIO37",
    ("U3", "GPIO24"): "to a test pad through 33R; v5 took it to the USB socket", ("U3", "GPIO25"): "as GPIO24",
    ("U3", "USB_DM"): "high-speed USB not used: v5's unfitted option links left off", ("U3", "USB_DP"): "as USB_DM",
    ("U3", "GPIO26"): "v5's unfitted USB option link left off", ("U3", "GPIO27"): "as GPIO26",
}


def main():
    netlists()
    c = circuit.build()
    me = Mine(c)
    v4b, v5, v6 = (Netlist(os.path.join(NL, v + ".net")) for v in ("v4b", "v5", "v6"))
    rpa, rpb = rp_symbol_pins("RP2350A"), rp_symbol_pins("RP2350B")

    def find(nl, value):
        return next(r for r, p in nl.parts.items() if p["value"].startswith(value))

    pairs = [  # my ref, source netlist, source ref, how to pair pins
        ("U1", v6, find(v6, "RP2350B"), "name"),
        ("U2", v6, find(v6, "W25Q128"), "pad"),
        ("U3", v5, find(v5, "ESP32-P4"), "pad"),
        ("U4", v5, find(v5, "W25Q128"), "pad"),
        ("U5", v5, "U5", "pad"), ("U6", v5, "U6", "pad"), ("U7", v5, "U7", "pad"),
        ("U8", v4b, find(v4b, "ES8388"), "pad"), ("U9", v4b, find(v4b, "NS4150B"), "pad"),
        ("U10", v4b, find(v4b, "LP5907"), "pad"),
    ]
    src_of = {m: (nl, s) for m, nl, s, _ in pairs}

    def my_pinname(ref, pad):
        if ref == "U1":
            return base(rpa[str(pad)])
        if ref in src_of:
            nl, s = src_of[ref]
            return base(nl.pin_name.get((s, str(pad)), "pad%s" % pad))
        return "pad%s" % pad

    # RP2350A's pads against KiCad's symbol: is every GPIO on the pad the circuit thinks it is?
    faults = []
    u1 = c.parts["U1"]["pins"]
    for pad, name in rpa.items():
        if name.startswith("GPIO"):
            g = int(re.match(r"GPIO(\d+)", name).group(1))
            want = {0: "RP_D0", 8: "LCD_TE", 12: "I2C_SDA", 20: "LINK_TX_RP", 27: "ADC_IN", 29: "UART_RX"}.get(g)
            if want and u1[pad] != want:
                faults.append("RP2350A pad %s is %s; the circuit has %s there, not %s" % (pad, name, u1[pad], want))
    if set(u1) != set(rpa):
        faults.append("RP2350A pads differ from the symbol: %s" % sorted(set(u1) ^ set(rpa)))

    rows, meant = [], []
    for mine, nl, sref, how in pairs:
        srcpins = {p: base(fn) for p, fn, _ in nl.pins(sref)}
        byname = collections.defaultdict(list)
        for p, n in srcpins.items():
            byname[n].append(p)
        for pad in sorted(c.parts[mine]["pins"], key=lambda x: int(x)):
            name = my_pinname(mine, pad)
            if mine == "U1":
                name_full = rpa[pad]
                if name.startswith("GPIO"):
                    continue                                  # the GPIO map is new: nothing to compare
                spads = [p for p, n in rpb.items() if base(n) == base(name_full)]
            else:
                spads = [pad] if pad in srcpins else []
                if mine in ("U3",) and name.startswith("GPIO") and name not in ("GPIO35", "GPIO36", "GPIO37", "GPIO38", "GPIO24", "GPIO25", "GPIO26", "GPIO27"):
                    continue                                  # as above: the P4's free pins are assigned afresh
            if not spads:
                if not (mine in ("U2", "U4") and pad == "9"):   # the WSON's centre pad has no twin on the SOIC
                    faults.append("%s pad %s (%s): no such pin on the source part" % (mine, pad, name))
                continue
            a = me.sig(mine, pad, my_pinname)
            bs = {src_sig(nl, sref, p) for p in spads}
            if a in bs:
                continue
            key = (mine, rpa[pad] if mine == "U1" else name)
            key2 = (mine, name)
            why = EXPECTED.get(key) or EXPECTED.get(key2)
            line = "%-4s %-13s card: %-46s source: %s" % (mine, name, " ".join(a), " | ".join(" ".join(b) for b in sorted(bs)))
            (meant if why else rows).append(line + ("   <- " + why if why else ""))

    # how many of each capacitor on the chips' own rails
    def caps(nets_of, parts, net):
        return collections.Counter(norm(parts[r]["value"]) for r, *_ in nets_of[net] if r.startswith("C"))
    mine_nets = me.nets
    mp = {r: p for r, p in c.parts.items()}
    rails = [("RP_1V1", v6, "/RP2350/P1V1"), ("P4_VDD_HP", v5, "/P4/VDD_HP"), ("P4_VDDO_FLASH", v5, "/P4/VDDO_FLASH"),
             ("P4_VDDO_PSRAM", v5, "/P4/VDDO_PSRAM"), ("+3V3A", v4b, "+3V3A"), ("VREF", v4b, "/Audio/VREF"),
             ("ADCVREF", v4b, "/Audio/ADCVREF"), ("VMID", v4b, "/Audio/VMID")]
    for mnet, nl, snet in rails:
        a = collections.Counter(norm(mp[r]["value"]) for r, _ in mine_nets[mnet] if r.startswith("C"))
        b = collections.Counter(norm(nl.parts[r]["value"]) for r, _, _ in nl.nets[snet] if r.startswith("C"))
        if a != b:
            line = "rail %-14s card: %s   source: %s" % (mnet, dict(a), dict(b))
            why = EXPECTED_RAILS.get(mnet)
            (meant if why else rows).append(line + ("   <- " + why if why else ""))

    print("Pins compared against megacondenser v4b / v5 / v6.")
    print("\nDifferences that are meant (%d):" % len(meant))
    for m in meant:
        print("  " + m)
    print("\nDifferences NOT explained (%d):" % (len(rows) + len(faults)))
    for r in rows + faults:
        print("  " + r)
    return 1 if rows or faults else 0


if __name__ == "__main__":
    sys.exit(main())
