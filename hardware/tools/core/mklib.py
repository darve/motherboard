"""Makes the card's own footprint library, hardware/core/lib/core.pretty, so the project stands on its own.

    python3 hardware/tools/core/mklib.py

  - M.2_2280-xx-E      KiCad's own M.2 key-E card edge (M.2_2230-xx-E, drawn from the M.2 standard) made 80 mm long.
                        KiCad ships key E only in the 30 mm length; the edge and its 67 contacts are untouched.
  - ESP32-P4           Espressif's footprint, as megacondenser carries it.
  - QFN-28 (ES8388)    megacondenser's copy.
  - the 3.3 uH coil    Raspberry Pi's footprint for the coil they specify.
  - C_0402_1005Metric_NoPrint   KiCad's 0402 capacitor without the two short lines printed beside its pads, for
                        the one capacitor whose printed outline would touch its neighbour's (see circuit.py).
"""
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MEGA = os.environ.get("MEGA", os.path.expanduser("~/megacondenser"))
KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
OUT = os.path.join(ROOT, "hardware", "core", "lib", "core.pretty")
LONGER = 50.0            # 30 mm -> 80 mm


def m2():
    s = open(os.path.join(KICAD_FP, "Connector_PCBEdge.pretty", "M.2_2230-xx-E.kicad_mod")).read()

    def far(m):
        x, y = float(m.group(2)), float(m.group(3))
        if y < -20:                       # only the far end moves
            y -= LONGER
        return "(%s %s %s)" % (m.group(1), ("%.4f" % x).rstrip("0").rstrip("."), ("%.4f" % y).rstrip("0").rstrip("."))

    s = re.sub(r"\((start|end|mid|center|xy) (-?[\d.]+) (-?[\d.]+)\)", far, s)
    s = s.replace("M.2_2230-xx-E", "M.2_2280-xx-E")
    assert s.count("-76") >= 4, "the far end did not move"
    open(os.path.join(OUT, "M.2_2280-xx-E.kicad_mod"), "w").write(s)


def noprint():
    s = open(os.path.join(KICAD_FP, "Capacitor_SMD.pretty", "C_0402_1005Metric.kicad_mod")).read()
    s, n = re.subn(r'\n\t\(fp_line\n(?:\t\t.*\n)*?\t\t\(layer "F\.SilkS"\)\n\t\)', "", s)
    assert n == 2, "expected two printed lines in KiCad's 0402 capacitor, found %d" % n
    s = s.replace('(footprint "C_0402_1005Metric"', '(footprint "C_0402_1005Metric_NoPrint"', 1)
    open(os.path.join(OUT, "C_0402_1005Metric_NoPrint.kicad_mod"), "w").write(s)


def main():
    os.makedirs(OUT, exist_ok=True)
    m2()
    noprint()
    for src in (os.path.join(MEGA, "hardware/lib/megacondenser.pretty/ESP32-P4.kicad_mod"),
                os.path.join(MEGA, "hardware/lib/megacondenser.pretty/QFN-28-1EP_4x4mm_P0.45mm_EP2.6x2.6mm.kicad_mod"),
                os.path.join(MEGA, "hardware/lib/rpi/RPI_COMPILED.pretty/abracon_aota-b201610s3r3-101-t.kicad_mod")):
        shutil.copy(src, OUT)
    print("\n".join(sorted(os.listdir(OUT))))


if __name__ == "__main__":
    main()
