"""DRAFT factory files for the core card, in hardware/core/fab/. It orders nothing and uploads nothing.

    python3 hardware/tools/core/mkfab.py

What it writes:
    gerbers/                 one file per layer, and the drill files (KiCad's own export)
    core_gerbers.zip         the same, zipped, as JLCPCB takes them
    core_bom_jlc.csv         the parts list in JLCPCB's form (from circuit.py)
    core_cpl_jlc.csv         where each part goes and which way round, in JLCPCB's form
    README.md                what these are, and what must be checked before an order

It first runs KiCad's check and stops if the check lists anything.

Which way round. JLCPCB reads a part's angle as seen from above the part. For a part under the card that is
180 minus KiCad's angle (megacondenser's jlcfab.py explains it; boards made that way work). On top of that,
JLCPCB's model of a part is not always drawn the way KiCad's footprint is, so some parts need a fixed angle
added: CORRECTIONS. Only two are known for this card, both seen right in JLCPCB's preview on megacondenser
v6. EVERY OTHER PART WITH A "RIGHT WAY ROUND" IS NOT CHECKED: that needs JLCPCB's preview, at order time.
"""
import collections
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit

CORE = os.path.normpath(os.path.join(HERE, "..", "..", "core"))
BOARD = os.path.join(CORE, "core.kicad_pcb")
FAB = os.path.join(CORE, "fab")
K = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"

# shop number -> (angle to add, where it is known from)
CORRECTIONS = {
    "C365736": (270, "ES8388, QFN-28: seen right in JLCPCB's preview on megacondenser v6"),
    "C189961": (270, "NS4150B, MSOP-8: seen right in JLCPCB's preview on megacondenser v6"),
}
# parts that look the same turned half round: nothing to check
SYMMETRIC = ("C_0402", "C_0603", "C_0805", "C_1206", "R_0402", "L_0603", "L_0805", "L_1008")


def run(*a):
    r = subprocess.run([K] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if r.returncode:
        sys.exit("kicad-cli %s failed:\n%s" % (" ".join(a[:3]), r.stdout[-800:]))
    return r.stdout


def main():
    tmp = tempfile.mkdtemp()
    # 1. the check must be clean
    run("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", os.path.join(tmp, "drc.json"), BOARD)
    d = json.load(open(os.path.join(tmp, "drc.json")))
    counts = [len(d.get(k, [])) for k in ("violations", "unconnected_items", "schematic_parity")]
    if any(counts):
        sys.exit("KiCad's check lists something (errors/warnings %d, unconnected %d, board against drawing %d): no files made" % tuple(counts))
    # 2. Gerbers and drill files
    if os.path.isdir(FAB):
        shutil.rmtree(FAB)
    g = os.path.join(FAB, "gerbers")
    os.makedirs(g)
    run("pcb", "export", "gerbers", "--check-zones", "--layers", LAYERS, "-o", g + "/", BOARD)
    run("pcb", "export", "drill", "--excellon-separate-th", "--generate-map", "--map-format", "pdf", "-o", g + "/", BOARD)
    names = sorted(n for n in os.listdir(g) if not n.endswith(".pdf"))
    with zipfile.ZipFile(os.path.join(FAB, "core_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.write(os.path.join(g, n), n)
    # 3. the parts list
    parts = circuit.build().parts
    bought = {r: p for r, p in parts.items() if not r.startswith(("TP", "J"))}
    missing = sorted(r for r, p in bought.items() if not p["lcsc"])
    if missing:
        sys.exit("no shop number for: " + " ".join(missing))
    groups = collections.OrderedDict()
    for r, p in bought.items():
        groups.setdefault((p["value"], p["fp"].split(":")[-1], p["lcsc"]), []).append(r)
    with open(os.path.join(FAB, "core_bom_jlc.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, fp, lcsc), refs in groups.items():
            w.writerow([value, ",".join(refs), fp, lcsc])
    # 4. the placement list
    pos = os.path.join(tmp, "pos.csv")
    run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", pos, BOARD)
    rows = {p["Ref"]: p for p in csv.DictReader(open(pos))}
    lost = sorted(set(bought) - set(rows))
    if lost:
        sys.exit("no position for: " + " ".join(lost))
    unchecked = collections.OrderedDict()
    sides = collections.Counter()
    with open(os.path.join(FAB, "core_cpl_jlc.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in bought:
            p = rows[r]
            under = p["Side"] == "bottom"
            rot = (180 - float(p["Rot"])) if under else float(p["Rot"])
            c = CORRECTIONS.get(bought[r]["lcsc"])
            if c:
                rot += c[0]
            elif not bought[r]["fp"].split(":")[-1].startswith(SYMMETRIC):
                unchecked.setdefault((bought[r]["value"], bought[r]["fp"].split(":")[-1]), []).append(r)
            sides["under" if under else "top"] += 1
            w.writerow([r, "%.3fmm" % float(p["PosX"]), "%.3fmm" % float(p["PosY"]), "Bottom" if under else "Top", "%.0f" % (rot % 360)])
    # 5. the note that goes with them
    with open(os.path.join(FAB, "README.md"), "w") as f:
        f.write("# Factory files for the core card: DRAFT\n\n"
                "**Do not order from these yet.** The card has not had a person's review. Made by\n"
                "`hardware/tools/core/mkfab.py`; make them again after any change to the board. Nothing here was uploaded\n"
                "or ordered.\n\n"
                "| File | What it is |\n|---|---|\n"
                "| `core_gerbers.zip` | The board's layers and drill files (%d files; the same files are in `gerbers/`) |\n"
                "| `core_bom_jlc.csv` | The parts list: %d parts of %d kinds, each with its shop number |\n"
                "| `core_cpl_jlc.csv` | Where each part goes: %d on top, %d under the card |\n\n"
                "Not in the lists: the %d test pads and the connector. They are copper only.\n\n"
                "## Before an order\n\n"
                "1. A person's review of the card (`../CHECKLISTS.md` is the homework for it).\n"
                "2. `python3 hardware/tools/core/check_stock.py`: is every part in stock?\n"
                "3. **Look at JLCPCB's placement preview, part by part.** Which way round a part is drawn there cannot be\n"
                "   checked from here. Two kinds are known right from megacondenser v6 (the codec and the amp). These are\n"
                "   not checked:\n\n"
                % (len(names), len(bought), len(groups), sides["top"], sides["under"], sum(1 for r in parts if r.startswith("TP"))))
        f.write("   | Part | Package | Which |\n   |---|---|---|\n")
        for (value, fp), refs in unchecked.items():
            f.write("   | %s | %s | %s |\n" % (value, fp, " ".join(refs)))
        f.write("\n   Capacitors, resistors, beads and the two 2.2 uH coils look the same either way round and need no check.\n"
                "   The RP2350's coil (L1) does not: Raspberry Pi say its marked end must be at the chip's switching pin.\n"
                "4. The board itself, when ordering: 4 layers, 0.8 mm thick, the build the main README names; gold on the\n"
                "   edge contacts, with the edge bevelled (see the main README's note on bevels).\n")
    print("factory files (DRAFT) in hardware/core/fab: %d gerber and drill files; %d parts of %d kinds; %d on top, %d under" % (
        len(names), len(bought), len(groups), sides["top"], sides["under"]))
    print("which way round, not checked (needs JLCPCB's preview): " + "; ".join("%s x%d" % (v, len(r)) for (v, _), r in unchecked.items()))
    shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
