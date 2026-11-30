"""Builds the core card's board: outline, every part in its place, every pad on its net. No copper yet.

Run with KiCad's own Python:

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 hardware/tools/core/mkboard.py

Writes hardware/core/core.kicad_pcb and a picture of it, hardware/core/img/placement.png (parts on both faces and
the lines still to be routed).

The frame. x runs along the card from the connector edge (x = 0) to the screw end (x = 80). y runs across it
from the long side by contact 75 (y = 0) to the long side by contact 1 (y = 22). Looking at the top face with
the connector on the left, y = 0 is the top of the picture. Contact n is at y = 20.5 - n / 4.

How parts get their place:
  1. PLACE: the chips and every part whose position matters, by hand.
  2. ring(): the capacitors of a chip, each under the pin it serves, on the other face.
  3. beside(): what is left, as near the pin it belongs to as there is room.
"""
import json
import math
import os
import shutil
import sys

import pcbnew
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import circuit  # noqa: E402
import mksch  # noqa: E402
import joins  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "hardware", "core")
CORE_FP = os.path.join(OUT, "lib", "core.pretty")
KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
OX, OY = 100.0, 100.0
L, W = 80.0, 22.0
MM, TOMM = pcbnew.FromMM, pcbnew.ToMM
LR = getattr(pcbnew, "FLIP_DIRECTION_LEFT_RIGHT", True)

# While this file exists, core.kicad_pcb is being routed by a person and this script must not write it.
# The script then writes its own board, pictures and placement list into script_board/ instead.
LOCK = os.path.join(OUT, "HAND_ROUTING.md")
KEPT = os.path.join(HERE, "kept_places.json")   # where the search put each small part; see signatures() and build()
KEEP_F = 4.6          # no parts nearer the connector edge than this on top (the standard says 4.0)
KEEP_B = 5.3          # ... and underneath (the standard says 5.2)
EDGE = 0.4            # parts keep this far from the long edges
GAP = 0.05            # room between courtyards

# ------------------------------------------------------------------ 1. placed by hand: ref -> (x, y, turn, face)
PLACE = {
    "J1": (4.0, 11.0, 270, "F"),
    # RP2350A: its screen pins (left side) face the connector, its link pins (right side) face the P4.
    # It stands well clear of the codec: its crystal is the nearest oscillator to the audio corner.
    "U1": (26.0, 10.3, 0, "F"),
    "U2": (21.1, 3.2, 0, "F"),          # its flash, by the QSPI pins
    # its crystal: left of the two crystal pins, so that the six quiet pins to their right have the room below
    # them. Turned half round: the crystal's XIN pad is then the one nearest the XIN pin
    "Y1": (23.0, 16.9, 180, "F"),
    # the RP2350's core coil: where Raspberry Pi's own board has it, 7.2 mm above the chip's middle and 2.0 mm
    # right of it, lying across, its marked end (pad 1, the 1.1 V end) on the left. Which way round it lies matters
    "L1": (28.0, 3.1, 0, "F"),
    # ESP32-P4, turned so the card and audio pins (39-54) face the connector and the link pins face up
    "U3": (46.5, 11.0, 90, "F"),
    "U4": (56.8, 14.4, 0, "F"),         # its flash, by the flash pins
    # the P4's crystal: a quarter turn, so that its output pad (top left) and input pad (bottom right) face the
    # sides their tracks arrive on and nothing crosses; and far enough down and left that its nearest pad
    # corner is 4.57 mm from the clock pins (Espressif: at least 4.5 mm)
    "Y2": (36.05, 18.4, 90, "F"),
    # the P4's 1.1 V converter, at the chip's converter pins (77-79): the corner of the P4 furthest from the codec
    "U5": (39.6, 2.3, 180, "F"),        # as far up the card as it goes (the link runs past just below it); switch pin towards its coil
    "L2": (43.75, 2.3, 0, "F"),
    # 3.3 V converter: the far end, 50 mm from the codec
    # turned a quarter turn: switch pin and ground towards the coil, input and feedback towards the 5 V capacitor
    "U6": (67.0, 7.88, 90, "F"),
    "L3": (67.0, 12.0, 0, "F"),
    # ---- the audio corner
    # codec by the analogue contacts, turned half round: analogue supply and reference pins face the connector,
    # headphone pins face up the card towards their capacitors, line-in pins face the card's edge, digital pins face the P4
    "U8": (14.3, 17.4, 180, "F"),
    "U9": (12.1, 12.4, 0, "B"),          # speaker amp: under the card, between the codec and the speaker contacts
    "U10": (11.3, 16.2, 0, "B"),         # the codec's own regulator: under the card, under the pins it feeds (and 0.3 mm up: room below it for its two capacitors)
}
# small parts placed by hand, named by the two nets they join: (prefix, net, net, nth) -> (x, y, turn, face).
# turn None = whichever way brings pad 1 nearest the first net's other pads.
BY_NET = [
    # screen: one series resistor straight behind each contact, in two columns
    *[(("R", "RP_D%d" % i, "LCD_D%d" % i, 0), (7.75 if i % 2 == 0 else 5.75, 3.75 + 0.5 * i, (30, 3.75 + 0.5 * i), "F")) for i in range(8)],
    (("R", "RP_WR", "LCD_WR", 0), (5.75, 8.25, (30, 8.25), "F")),
    # USB: the two 27 ohm resistors side by side above the chip's USB pins, chip end down
    # USB: the two 27 ohm resistors underneath, just north of the chip. (They first stood on top above the USB
    # pins; the regulator's 1.1 V vias and the flash's lines need that room.) D-'s lies below D+'s, and D+'s
    # track passes between D-'s two pads on its way up
    (("R", "RP_USB_DP", "USB_DP", 0), (24.4, 4.05, (30, 4.05), "B")),
    (("R", "RP_USB_DM", "USB_DM", 0), (24.94, 5.1, (30, 5.1), "B")),
    # the P4's crystal: the two 0R links by the chip's clock pins; the output's 22 pF above the crystal and the
    # input's below it, each with its ground end against one of the crystal's ground pads
    (("R", "P4_XTAL_XO", "P4_XTAL_N", 0), (38.625, 14.225, (38.625, 30), "F")),
    (("R", "P4_XTAL_XI", "P4_XTAL_P", 0), (39.625, 14.5, (39.625, 30), "F")),
    (("C", "P4_XTAL_XO", "GND", 0), (36.05, 15.7, (0, 15.7), "F")),
    (("C", "P4_XTAL_XI", "GND", 0), (36.05, 21.1, (80, 21.1), "F")),
    # the P4's own USB: its two 33 ohm resistors underneath at the chip's corner. D+'s stays where the search
    # put it; D-'s is beside it, east of D+'s, where a via from pin 52 can reach it
    (("R", "P4_USB_DP", "P4_USB_DP_T", 0), (52.475, 5.33, (52.475, 30), "B")),
    (("R", "P4_USB_DM", "P4_USB_DM_T", 0), (54.35, 5.75, (0, 5.75), "B")),
    # the P4's 0R to pin 54: 1.1 V end up the card, where a via reaches the 1.1 V layer; pin 54's end by its capacitor
    (("R", "P4_VDD_HP", "P4_VDD_HP1", 0), (51.525, 4.72, (51.525, 0), "B")),
    # the flash's chip-select pull-up and its 100 nF: underneath, in a row under the chip's top pins
    (("R", "+3V3", "RP_QSPI_SS", 0), (23.25, 6.5, (30, 6.5), "B")),
    (("C", "+3V3", "GND", ("U2", 8)), (25.3, 6.5, (30, 6.5), "B")),
    # the flash's second 100 nF: top face, just clear of the flash's outline, beside its supply pad (pad 1 up)
    (("C", "+3V3", "GND", ("U2", 9)), (25.02, 1.58, (25.02, 0), "F")),
    # the RP2350's regulator: input capacitor, output capacitor, coil, in a column above the regulator pins, and
    # the filter resistor and capacitor in a second column beside it. Places taken from Raspberry Pi's reference
    # board (RP2350A minimal design, R4), measured from the chip's middle; ours differ by at most 0.08 mm, where
    # KiCad's part outlines are a little bigger than theirs
    (("C", "+3V3", "GND", "4.7uF#0"), (28.0, 5.67, (0, 5.67), "F")),
    (("C", "RP_1V1", "GND", ("U1", 50)), (28.0, 4.70, (0, 4.70), "F")),      # by its pin: pin 23 has a 4.7 uF too
    (("C", "RP_VREG_AVDD", "GND", 0), (30.2, 5.22, (30.2, 0), "F")),
    (("R", "+3V3", "RP_VREG_AVDD", 0), (30.2, 3.32, (30.2, 0), "F")),
    # the card clock's series resistor: underneath, in the clock's own column on its way up to the lane
    (("R", "P4_SD_CLK", "SD_CLK", 0), (35.55, 5.5, (35.55, 20), "B")),
    # the 100 nF between 5 V and ground where the card lines leave the 5 V strip: top face, above their columns
    (("C", "+5V", "GND", "100nF#0"), (35.9, 3.3, 0, "F")),
    (("R", "P4_LRCK", "I2S_LRCK", 0), (39.9, 10.675, (60, 10.675), "F")),
    (("R", "P4_DSDIN", "I2S_DSDIN", 0), (38.0, 11.175, (60, 11.175), "F")),
    (("R", "P4_SCLK", "I2S_SCLK", 0), (39.9, 11.675, (60, 11.675), "F")),
    (("R", "P4_MCLK", "I2S_MCLK", 0), (38.0, 12.175, (60, 12.175), "F")),
    # the link's series resistors: underneath, east of the RP2350, each in its own row a millimetre apart
    (("R", "P4_BOOT_RP", "P4_BOOT", 0), (32.5, 11.5, (0, 11.5), "B")),
    (("R", "P4_U0TXD", "LINK_RX_RP", 0), (32.5, 12.5, (60, 12.5), "B")),
    (("R", "LINK_TX_RP", "P4_U0RXD", 0), (32.5, 13.5, (0, 13.5), "B")),
    (("R", "P4_EN_RP", "CHIP_PU", 0), (32.5, 14.5, (0, 14.5), "B")),
    (("R", "P4_READY", "GND", 0), (31.9, 9.5, (60, 9.5), "B")),
    # the RP2350's crystal parts, top face: the 1k straight under the XOUT pin, XIN's capacitor under that (beside
    # the crystal's XIN pad), the other capacitor at the crystal's far pad
    (("R", "RP_XTAL_O", "RP_XOUT", 0), (25.8, 15.475, (25.8, 30), "F")),
    (("C", "RP_XIN", "GND", 0), (25.75, 17.455, (25.75, 0), "F")),
    (("C", "RP_XTAL_O", "GND", 0), (20.3, 16.9, (20.3, 30), "F")),
    # the RP2350's pull-ups: underneath, upright in a row just below the chip. RESET's and key interrupt's stand
    # beside the vias their lines come down through, signal end down. The I2C pair's stand below the two vias
    # inside the chip's pad row, signal end up
    (("R", "+3V3", "KEY_INT", 0), (28.95, 15.25, (28.95, 0), "B")),
    (("R", "+3V3", "RP_RUN", 0), (27.9, 15.25, (27.9, 0), "B")),
    (("R", "+3V3", "I2C_SDA", 0), (23.3, 15.25, (23.3, 30), "B")),
    (("R", "+3V3", "I2C_SCL", 0), (24.35, 15.25, (24.35, 30), "B")),
    # the P4's two boot resistors: underneath, upright just above the chip, each over the via its pin drops through
    (("R", "+3V3", "P4_BOOT", 0), (46.6, 5.2, (46.6, 0), "B")),
    (("R", "+3V3", "P4_STRAP36", 0), (45.3, 5.2, (45.3, 0), "B")),
    # the third start-up pin's resistor (GPIO34): TOP face, lying flat just above the pin row, between the link's
    # lines to pins 66 and 60. A scan of a 0.01 mm grid found 154 places, x 47.29..47.47, y 4.80..4.90; this one
    # keeps 0.18 mm from every other net. Its outline ends 0.03 mm short of the chip's: do not move it south
    (("R", "+3V3", "P4_STRAP34", 0), (47.36, 4.88, (60, 4.88), "F")),
    # the codec's I2C pull-ups: underneath at the P4 end of the pair, where a via reaches each line. (Under the
    # codec, where megacondenser had them, the top face is the codec and the underside is the quiet lines' lanes.)
    (("R", "+3V3", "AUD_SCL", 0), (35.6, 12.4, (0, 12.4), "B")),
    (("R", "+3V3", "AUD_SDA", 0), (35.6, 13.45, (0, 13.45), "B")),
    # where 5 V comes in
    (("C", "+5V", "GND", "J1"), (6.6, 1.55, 0, "F")),
    # ---- audio, top face. Turn given as a point = the way pad 1 should face.
    # the amp's two big capacitors, directly over the amp
    (("C", "+5VA", "GND", "100uF#0"), (7.1, 10.7, 0, "F")),
    (("C", "+5VA", "GND", "100uF#1"), (12.3, 10.7, 0, "F")),
    # headphones: codec -> 22R -> 100 uF -> contact. Right is the outer path, left the inner
    (("R", "HP_R", "HP_R_C", 0), (10.9, 13.3, (20, 13.3), "F")),
    (("R", "HP_L", "HP_L_C", 0), (10.9, 14.3, (20, 14.3), "F")),
    (("C", "HP_R_C", "HP_OUT_R", 0), (7.2, 13.0, (20, 13.0), "F")),
    (("C", "HP_L_C", "HP_OUT_L", 0), (7.2, 15.3, (20, 15.3), "F")),
    # the codec's analogue supply and references: each capacitor on the top face, beside its pin
    (("C", "+3V3A", "GND", "100nF#0"), (10.75, 16.1, (20, 16.1), "F")),      # HPVDD
    (("C", "+3V3A", "GND", "100nF#1"), (10.75, 17.07, (20, 17.07), "F")),    # AVDD
    (("C", "ADCVREF", "GND", "100nF#0"), (10.75, 18.04, (20, 18.04), "F")),
    (("C", "VMID", "GND", "10uF#0"), (10.15, 19.25, (20, 19.25), "F")),
    (("C", "+3V3A", "GND", "10uF#0"), (8.25, 17.2, (20, 17.2), "F")),
    (("C", "ADCVREF", "GND", "10uF#0"), (7.1, 18.7, (20, 18.7), "F")),
    (("C", "VREF", "GND", "100nF#0"), (14.75, 13.85, (14.75, 20), "F")),
    (("C", "VREF", "GND", "10uF#0"), (16.1, 13.25, (16.1, 20), "F")),
    # line in: contact -> bleed resistor -> 1 uF -> codec, along the card's edge
    (("R", "LINE_IN_R", "GND", 0), (5.6, 17.45, (0, 17.45), "F")),
    (("R", "LINE_IN_L", "GND", 0), (5.6, 21.1, (20, 21.1), "F")),   # ground end towards the connector: the ground contacts' track ends in it
    (("C", "LINE_IN_R", "LINE_R_C", 0), (7.6, 20.05, (0, 20.05), "F")),
    (("C", "LINE_IN_L", "LINE_L_C", 0), (7.6, 21.1, (0, 21.1), "F")),
    (("R", "I2S_ASDOUT_C", "I2S_ASDOUT", 0), (18.0, 14.6, (0, 14.6), "F")),
    # ---- audio, underneath
    (("FB", "SPK_LP", "SPK_P", 0), (7.1, 11.5, (20, 11.5), "B")),
    (("FB", "SPK_LN", "SPK_N", 0), (7.1, 13.3, (20, 13.3), "B")),
    (("C", "+5VA", "GND", "10uF#0"), (11.0, 9.55, 0, "B")),
    (("C", "+5VA", "GND", "100nF#0"), (13.8, 9.9, 0, "B")),
    # headphone bleed resistors and the detect filter: under the card, below the parts they belong to
    (("R", "HP_OUT_R", "GND", 0), (6.3, 14.8, (0, 14.8), "B")),
    (("R", "HP_OUT_L", "GND", 0), (6.3, 15.8, (0, 15.8), "B")),
    (("R", "HP_DETECT", "HP_DET", 0), (6.3, 16.9, (0, 16.9), "B")),
    (("C", "HP_DET", "GND", 0), (6.8, 18.2, (0, 18.2), "B")),
    # the P4's 1.1 V converter: its feedback divider underneath, below the chip. Feedback ends upward, beside the
    # via the feedback pin drops through; the lower resistor lies across below them
    (("R", "P4_VDD_HP", "P4_FB_DCDC", 0), (38.4, 4.46, (38.4, 30), "B")),
    (("C", "P4_VDD_HP", "P4_FB_DCDC", 0), (39.5, 4.46, (39.5, 30), "B")),
    (("R", "P4_FB_DCDC", "GND", 0), (38.75, 6.0, (0, 6.0), "B")),
    # the 3.3 V converter. Top face: the 5 V capacitor above the chip, 5 V end over the input pin. Underneath: the
    # feedback divider beside the via the feedback pin drops through; the enable pull-up beside the enable via
    (("C", "+5V", "GND", "U6"), (67.0, 4.75, (80, 4.75), "F")),
    (("R", "BUCK_FB", "GND", 0), (65.35, 5.6, (65.35, 30), "B")),
    (("R", "BUCK_FB", "+3V3", 0), (64.24, 7.1, (80, 7.1), "B")),
    (("C", "BUCK_FB", "+3V3", 0), (64.24, 8.15, (80, 8.15), "B")),
    (("R", "+5V", "BUCK_EN", 0), (67.11, 8.7, (80, 8.7), "B")),
    # the amp's input parts, under the card: each resistor against the end of its pin, each 100 nF where the
    # codec's line reaches it. The inverting line's capacitor and resistor stand below the amp's last pin; the
    # other line passes between that resistor's two pads to its own capacitor beyond
    (("R", "AMP_CP", "AMP_INP", 0), (16.31, 12.7, (30, 12.7), "B")),
    (("R", "AMP_CN", "AMP_INN", 0), (15.86, 14.38, (15.86, 30), "B")),
    (("C", "SPK_IN_P", "AMP_CP", 0), (16.9, 14.38, (16.9, 30), "B")),
    (("C", "SPK_IN_N", "AMP_CN", 0), (14.37, 14.9, (0, 14.9), "B")),
    # the codec regulator's input and output capacitors: under the card, straight below the pins they serve
    (("C", "+5VA_F", "GND", 0), (10.25, 18.45, (20, 18.45), "B")),
    (("C", "+3V3A", "GND", "1uF#0"), (12.55, 18.45, (0, 18.45), "B")),
]

# The ESP32-P4's capacitors, under the card: (pad, value) -> (side of the chip, row, distance along that side).
# Rows: "i" = under the chip, just inside its pads, supply end at the pad; "o" = just outside the chip;
# "p" = a second row further out. Distances are from the chip's middle, in mm, along the card's x (N, S sides)
# or y (W, E sides). Laid out so that no two share room at the corners.
P4_CAPS = {
    (85, "100nF"): ("W", "i", -1.6), (91, "100nF"): ("W", "i", -0.175), (96, "100nF"): ("W", "i", 1.575),
    (101, "100nF"): ("W", "i", 2.85), (102, "100nF"): ("W", "i", 3.85), (102, "10uF"): ("S", "o", -3.6),
    (62, "100nF"): ("N", "i", 1.25), (67, "100nF"): ("N", "i", -0.5),
    (59, "100nF"): ("N", "o", 2.3), (59, "1uF"): ("N", "o", 1.3), (54, "100nF"): ("N", "o", 4.0),
    (71, "1uF"): ("N", "i", -1.9), (73, "1uF"): ("N", "i", -2.9),
    (72, "1uF"): ("N", "o", -2.4), (76, "100nF"): ("N", "o", -3.4), (75, "100nF"): ("N", "o", -4.4), (77, "100nF"): ("N", "o", -5.4),
    (74, "1uF"): ("N", "p", -2.9), (75, "10uF"): ("N", "p", -4.4), (77, "10uF"): ("N", "p", -6.0),
    (30, "100nF"): ("E", "i", 3.325), (30, "1uF"): ("E", "i", 2.3),
    (51, "100nF"): ("E", "i", -3.9), (51, "10nF"): ("E", "i", -2.9), (51, "4.7uF"): ("E", "o", -4.0),
    (9, "100nF"): ("S", "i", -1.575), (9, "10uF"): ("S", "o", -1.6), (21, "100nF"): ("S", "o", 2.625), (26, "100nF"): ("S", "o", 4.2),
}
P4_ROW = {"i": -3.15, "o": 6.65, "p": 8.6}          # distance of the capacitor's middle from the chip's middle

# The RP2350A's capacitors, the same way: all under the chip, inside its pad rows. pad -> (side, distance along it).
# Slots chosen so that none share room at the corners. 44 + 45 share one, and 53 + 54 share one, as Raspberry Pi do.
RP_CAPS = {1: ("W", -2.8), 6: ("W", -0.8), 11: ("W", 0.2), 20: ("S", -1.2), 23: ("S", 0.0), 30: ("S", 2.8),
           38: ("E", 0.0), 39: ("E", -1.05), 45: ("E", -2.6), 54: ("N", -0.2)}
RP_ROW = 1.7                                           # capacitor's middle, from the chip's middle

# ---- supply pins drawn by the script: pin -> a via just inside the pad row -> the capacitor underneath.
# Pins listed together share one via between them (same net, neighbours).
P4_VIA_IN = [(85,), (96,), (101, 102), (62,), (67,), (71,), (73,), (75, 77), (30,), (51,), (9,)]
RP_VIA_IN = [(1,), (6,), (11,), (20,), (23,), (30,), (38,), (44, 45), (53, 54)]
P4_VIA_R, RP_VIA_R = 4.15, 2.72                        # where those vias stand, from the chip's middle
VIA_SHIFT = {("U1", 1): 0.2, ("U1", 30): -0.2}         # corner pins: the via steps this far along the row, off the corner

# parts that must point a given pad at a given place: ref -> (pad, (ref, pad) it should face)
FACE = {"L2": ("1", ("U5", "3")), "L3": ("1", ("U6", "3")),
        "U9": ("8", ("J1", "67")), "U10": ("5", ("U8", "17")), "U2": ("5", ("U1", "57")), "U4": ("1", ("U3", "27")),
        }
# how deep under a chip's pad row its capacitors stand (centre of capacitor, inward from the pad), and how far out
RING = {"U1": (0.95, 1.25), "U3": (1.15, 1.35), "U8": (None, 1.25)}

# ------------------------------------------------------------------ planes. Layer 2 (In1) is ground, whole.
# Layer 3 (In2) is 3.3 V, with these islands cut into it: (net, corners, priority). Card frame, mm.
P4X, P4Y = 46.5, 11.0
ISLANDS = [
    # logic 5 V: in at contacts 72 / 73, along the top edge to the 3.3 V converter at the far end
    # The 5 V strip is 2.6 mm deep (to y = 3.1) from x = 9 to x = 35.7, not 1.3 mm: the six memory-card lines run
    # along there on the underside at y = 0.9 to 2.6, and this layer is their return path. With the strip's edge at
    # y = 1.8, data line 3 ran ON the edge and the clock 0.2 mm beside it for 26 mm (found 2026-11-30, when David
    # said the card's speed matters). Now all six run over one piece of copper, the nearest edge 0.4 mm from the
    # command line. No via stands in the added band (looked: none), so no join changes layer. x = 35.7 is between
    # the clock's and data line 3's columns, where the lines turn down towards the P4.
    # The tab at x = 33.9 to 34.9 (down to y = 3.45) holds the 5 V via of the capacitor that stands there
    # (card_lines_cap): the one place beside the card lines where a via clears both faces.
    ("+5V", [(2.6, -0.5), (72.5, -0.5), (72.5, 10.0), (62.0, 10.0), (62.0, 1.8), (35.7, 1.8), (35.7, 3.1), (34.9, 3.1),
             (34.9, 3.45), (33.9, 3.45), (33.9, 3.1), (9.0, 3.1), (9.0, 2.75), (2.6, 2.75)], 2),
    # audio 5 V: in at contacts 36 / 37, under the amp and its capacitors, and nowhere else.
    # Its north-west corner is cut back to y = 10.1 as far as x = 9.35 (2026-11-30). The RP2350's USB pair runs
    # there on the underside, at y = 9.0 and 9.5, for its last 6 mm to contacts 46 and 44. With this area's edge
    # at y = 9.2, one USB line ran over the gap between two copper areas and the other over the amp's supply.
    # Now both run over 3.3 V copper, as they do for the 21 mm before, and no USB line lies over the audio
    # supply. No +5VA via stands in the corner cut away (the nearest are at y = 10.55 and 10.95). The backlight
    # line (y = 10.0) now runs along the gap instead, and LED data (y = 10.5) still over this area: both are slow.
    ("+5VA", [(2.6, 10.1), (9.35, 10.1), (9.35, 9.2), (15.6, 9.2), (15.6, 14.45), (2.6, 14.45)], 2),
    # under the codec's analogue half the third layer is ground too, not 3.3 V ...
    ("GND", [(2.6, 14.7), (15.3, 14.7), (15.3, 22.5), (2.6, 22.5)], 2),
    # ... except the codec's own quiet 3.3 V, under the pins and capacitors it feeds
    ("+3V3A", [(6.3, 14.95), (13.3, 14.95), (13.3, 18.1), (6.3, 18.1)], 3),
    # the P4's 1.1 V: a band round three sides of the chip, open to the south so 3.3 V still reaches the middle.
    # The card lines' slanting row of vias cuts the left side in two at y 6 to 8. So the left side is 0.75 mm
    # wider than it was, under the chip's left pins, and wider again at the top (to x 42.45): that takes it
    # round the east end of that row. A tab at y 10.3 to 11.35 reaches in to pin 91's via.
    # Its top step ran to x 47 and left 2 mm2 of 3.3 V copper beyond it shut in by ground vias, joined to nothing.
    # The step now runs to x 48.9 and takes that pocket in.
    ("P4_VDD_HP", [(39.4, 3.4), (42.0, 3.4), (42.0, 1.9), (48.9, 1.9), (48.9, 3.4), (54.0, 3.4), (54.0, 17.6), (50.0, 17.6),
                   (50.0, 16.4), (51.9, 16.4), (51.9, 5.6), (42.45, 5.6), (42.45, 6.35), (41.85, 6.35), (41.85, 10.3),
                   (42.85, 10.3), (42.85, 11.35), (41.85, 11.35), (41.85, 11.8), (39.4, 11.8)], 2),
]
# ground vias in the chips' centre pads: chip -> offsets from its middle
EP_VIAS = {
    "U3": [(a, b) for a in (-1.95, 0, 1.95) for b in (-1.95, 0, 1.95)],     # one inside each of the pad's nine squares
    "U1": [(0, 0), (-0.55, -0.55), (0.55, -0.55), (-0.55, 0.55), (0.55, 0.55)],
    "U8": [(0, 0), (-0.65, 0), (0.65, 0), (0, -0.65), (0, 0.65)],
    "U4": [(0, 0)],
}

# ---- the connector's supply and ground contacts. A pair of contacts (one on each face, a quarter of a millimetre
# apart) shares a row just behind the connector: (net, contacts, row y, via x's, which capacitor it runs on to).
# Ground vias stand at x = 3.0 and supply vias at 3.9 and beyond, so that every via keeps an open side on the
# inner layers: four vias in a tight diamond would cut the one in the middle off from its plane.
CONTACT_ROWS = [
    ("GND", (75, 74), 1.825, (3.0,), None),
    ("+5V", (73, 72), 2.325, (3.9,), "J1"),                 # ... and on along the top face into the 5 V capacitor
    ("GND", (71, 70), 2.825, (3.0,), None),
    ("+3V3", (69, 68), 3.325, (3.9, 4.5), None),
    ("GND", (39, 38), 10.95, (3.0,), None),
    ("+5VA", (37, 36), 11.45, (3.9,), "100uF#0"),           # ... and on into the amp's first 100 uF
]
# Two ground contacts lie among the card's lines, either side of its clock. Underneath, each has a clear run to
# a via. On top, the screen bus runs past at half-millimetre steps and a via does not fit between two of its
# lines, so the two lines either side of each via step 0.17 mm away from it: contact -> (via x, step).
CONTACT_GND = {58: (3.0, 6.0), 54: (4.2, 7.0)}              # contact -> its via
# A ground contact joined to the ground contact next to it on the same face: one short track across the 0.15 mm
# between the two pads, at their inner ends, where the socket's springs do not reach. Contact 4 has no room for
# a via of its own (the spare line's track passes its end); contact 2 beside it already has one.
CONTACT_BRIDGE = {4: 2}
CARD_NAME = "BOIB CORE R1"                                  # printed on the top face
BUS_STEPS = {59: (3.0, -0.17), 57: (3.0, 0.17), 55: (4.2, -0.17), 53: (4.2, 0.17)}

# ---- supply and ground joins (joins.py): a stub and a via to the plane for every pad on these nets
JOIN_NETS = ("GND", "+3V3", "+5V", "+5VA", "+3V3A", "P4_VDD_HP")
# not joined by the script: the contacts (their own piece), and the pins of the three converters and the amp, whose
# current loops want wide copper on the surface to their capacitors first
JOIN_LEAVE = {"J1", "U5", "U6", "U9", "L1", "L2", "L3"}
JOIN_NOT_UNDER = ("Y1", "Y2", "L1", "L2", "L3")       # no via under a crystal or a coil
JOIN_NOT_HERE = []                                    # more boxes no via may stand in
JOIN_KEEP_CLEAR = []                                  # (face, (x0, y0, x1, y1)): room kept for tracks still to come

LIBS = {"core": CORE_FP, "megacondenser": CORE_FP, "rpi": CORE_FP}
PLANES = ("GND", "+3V3", "+5V", "+5VA", "+3V3A", "P4_VDD_HP", "RP_1V1")
COLOUR = {"RP": (40, 120, 200), "LINK": (150, 60, 200), "P4": (200, 90, 30), "P4PWR": (200, 40, 40), "AUD": (20, 150, 110),
          "AMP": (20, 110, 60), "PWR": (200, 40, 40), "EDGE": (110, 110, 110), "TP": (130, 130, 130)}


def load(fpid):
    lib, name = fpid.split(":")
    return pcbnew.FootprintLoad(LIBS.get(lib) or os.path.join(KICAD_FP, lib + ".pretty"), name)


class Card:
    def __init__(self):
        self.c = circuit.build()
        self.board = pcbnew.BOARD()
        self.board.SetCopperLayerCount(4)
        self.board.GetDesignSettings().SetBoardThickness(MM(0.8))
        self.fp, self.net, self.where = {}, {}, {}
        self.taken = {"F": [], "B": []}          # (x0, y0, x1, y1, ref)
        for name in sorted(self.c.nets()):
            ni = pcbnew.NETINFO_ITEM(self.board, name)
            self.board.Add(ni)
            self.net[name] = ni
        for ref, p in self.c.parts.items():
            fp = load(p["fp"])
            fp.SetReference(ref)
            fp.SetValue(p["value"])
            # the link to the circuit drawing (mksch.py), so that KiCad can compare board and drawing part by part:
            # which library footprint this is, and which symbol on which sheet it belongs to
            fp.SetFPIDAsString(p["fp"])
            fp.SetPath(pcbnew.KIID_PATH(mksch.link(ref, p["group"])))
            fp.SetSheetname("/%s/" % mksch.sheet_of(p["group"]))
            fp.SetSheetfile("core_%s.kicad_sch" % mksch.sheet_of(p["group"]))
            if p["lcsc"]:
                fp.SetField("LCSC", p["lcsc"])
                fp.GetField("LCSC").SetVisible(False)            # for the order files, not for the silkscreen
            for field in ("Datasheet", "Description"):           # one library footprint (the RP2350's coil) carries its maker's
                fp.SetField(field, "")                           # file path and description here; the drawing has neither
            for pad in fp.Pads():
                net = p["pins"].get(pad.GetNumber())
                if net:
                    pad.SetNet(self.net[net])
                elif pad.GetNumber() in p["pins"]:               # a pin that joins nothing: the name KiCad gives it in the drawing
                    name = mksch.unconnected(ref, p, pad.GetNumber())
                    if name not in self.net:
                        self.net[name] = pcbnew.NETINFO_ITEM(self.board, name)
                        self.board.Add(self.net[name])
                    pad.SetNet(self.net[name])
            self.fp[ref] = fp
            self.board.Add(fp)                 # before any flip: KiCad crashes flipping a part that is on no board
        # room nothing may stand in
        self.taken["F"].append((-1, -1, KEEP_F, W + 1, "edge"))
        self.taken["B"].append((-1, -1, KEEP_B, W + 1, "edge"))
        for side in "FB":
            self.taken[side] += [(L - 3.6, 11 - 3.6, L + 1, 11 + 3.6, "screw"), (-1, -1, L + 1, EDGE, "side"),
                                 (-1, W - EDGE, L + 1, W + 1, "side")]

    # ---- geometry
    def pad(self, ref, num):
        for pad in self.fp[ref].Pads():
            if pad.GetNumber() == str(num):
                p = pad.GetPosition()
                return TOMM(p.x) - OX, TOMM(p.y) - OY
        raise KeyError((ref, num))

    def pads(self, ref):
        return [(pad.GetNumber(), TOMM(pad.GetPosition().x) - OX, TOMM(pad.GetPosition().y) - OY, pad) for pad in self.fp[ref].Pads()]

    def box(self, ref):
        fp = self.fp[ref]
        boxes = []
        for i in fp.GraphicalItems():
            if i.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                b = i.GetBoundingBox()
                boxes.append((b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
        for pad in fp.Pads():
            b = pad.GetBoundingBox()
            boxes.append((b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()))
        return (TOMM(min(b[0] for b in boxes)) - OX, TOMM(min(b[1] for b in boxes)) - OY,
                TOMM(max(b[2] for b in boxes)) - OX, TOMM(max(b[3] for b in boxes)) - OY)

    def centre(self, ref):
        p = self.fp[ref].GetPosition()
        return TOMM(p.x) - OX, TOMM(p.y) - OY

    def find(self, prefix, a, b, which=0):
        """The two-pin part joining nets a and b. `which`: the nth such part, 'VALUE#n', the ref it stands near, or
        (ref, pin) for the one that stands near that pin."""
        hits = [r for r, p in self.c.parts.items()
                if r.rstrip("0123456789") == prefix and set(p["pins"].values()) == {a, b}]
        if isinstance(which, tuple):
            hits = [r for r in hits if self.c.parts[r]["near"] == which]
            assert len(hits) == 1, (prefix, a, b, which, hits)
            return hits[0]
        if isinstance(which, str) and "#" in which:
            value, n = which.split("#")
            hits = [r for r in hits if self.c.parts[r]["value"] == value]
            return hits[int(n)]
        if isinstance(which, str):
            hits = [r for r in hits if self.c.parts[r]["near"] and self.c.parts[r]["near"][0] == which]
            return hits[0]
        return hits[which]

    # ---- placing
    def _set(self, ref, x, y, rot, side):
        fp = self.fp[ref]
        pos = pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))
        if (side == "B") != fp.IsFlipped():
            fp.Flip(fp.GetPosition(), LR)
        fp.SetPosition(pos)
        fp.SetOrientationDegrees(rot)

    def free(self, ref, side, ignore=(), gap=GAP):
        x0, y0, x1, y1 = self.box(ref)
        if ref == "J1":
            return True
        for a0, b0, a1, b1, who in self.taken[side]:
            if who in ignore:
                continue
            if x0 < a1 - gap and x1 > a0 + gap and y0 < b1 - gap and y1 > b0 + gap:
                return False
        return x1 <= L and y0 >= 0 and y1 <= W

    def blockers(self, ref, side):
        x0, y0, x1, y1 = self.box(ref)
        return [who for a0, b0, a1, b1, who in self.taken[side]
                if x0 < a1 - GAP and x1 > a0 + GAP and y0 < b1 - GAP and y1 > b0 + GAP]

    def put(self, ref, x, y, rot=0, side="F", check=True):
        self._set(ref, x, y, rot, side)
        if check and not self.free(ref, side):
            print("NOTE: %s does not fit at (%.2f, %.2f) on %s (in the way: %s): moved to the nearest free place"
                  % (ref, x, y, side, ", ".join(self.blockers(ref, side))))
            return self.beside(ref, (x, y), side)
        if ref != "J1":
            x0, y0, x1, y1 = self.box(ref)
            g = 0.25 if ref == "L1" else 0.0      # the coil's own courtyard is a little larger than its outline says
            self.taken[side].append((x0 - g, y0 - g, x1 + g, y1 + g, ref))
        self.where[ref] = (round(x, 3), round(y, 3), rot, side)

    def turn_to(self, ref, x, y, side, pad, target):
        """The turn (0/90/180/270) that brings `pad` of ref nearest to the point target."""
        best = None
        for rot in (0, 90, 180, 270):
            self._set(ref, x, y, rot, side)
            px, py = self.pad(ref, pad)
            d = (px - target[0]) ** 2 + (py - target[1]) ** 2
            if best is None or d < best[0] - 1e-9:
                best = (d, rot)
        return best[1]

    def beside(self, ref, target, side, reach=12.0, want=None):
        """The free place nearest `target` for ref, on `side`; tries both ways round. `want` = (pad, point): of
        equally near places, the turn that brings that pad nearest the point.

        The part's outline is measured once per turn; after that the search is plain arithmetic, nearest places
        first, so it stops at the first ring of places that has room."""
        step = 0.1
        shapes = {}
        for rot in ((0, 90, 180, 270) if want else (0, 90)):
            self._set(ref, 0.0, 0.0, rot, side)
            x0, y0, x1, y1 = self.box(ref)
            px, py = self.pad(ref, want[0]) if want else (0.0, 0.0)
            shapes[rot] = (x0, y0, x1, y1, px, py)
        taken = self.taken[side]
        n = int(reach / step)
        offsets = sorted(((i * i + j * j, i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)))
        best = None
        for d2, i, j in offsets:
            d = d2 * step * step
            if best is not None and d > best[0] + 0.3:
                break
            x, y = target[0] + i * step, target[1] + j * step
            for rot, (x0, y0, x1, y1, px, py) in shapes.items():
                a0, b0, a1, b1 = x + x0, y + y0, x + x1, y + y1
                if a1 > L or b0 < 0 or b1 > W:
                    continue
                if any(a0 < t[2] - GAP and a1 > t[0] + GAP and b0 < t[3] - GAP and b1 > t[1] + GAP for t in taken):
                    continue
                score = d + (0.05 * math.hypot(x + px - want[1][0], y + py - want[1][1]) if want else 0.0)
                if best is None or score < best[0]:
                    best = (score, x, y, rot)
        if best is None:
            raise SystemExit("no room for %s near (%.1f, %.1f) on %s" % (ref, target[0], target[1], side))
        self.put(ref, best[1], best[2], best[3], side, check=False)

    def ring(self, chip):
        """Capacitors of `chip`, each on the other face under (or just outside) the pin it serves, lying along
        the line from the chip's middle to the pin, supply end at the pin."""
        d_in, d_out = RING[chip]
        cx, cy = self.centre(chip)
        todo = [(ref, p) for ref, p in self.c.parts.items()
                if p["near"] and p["near"][0] == chip and ref not in self.where and ref[0] == "C" and p["side"] != "F"
                and p["pins"].get("2") == "GND"]
        todo.sort(key=lambda rp: (("0402" not in rp[1]["fp"]), rp[0][0], int(rp[0][1:])))
        seen = set()
        for ref, p in todo:
            px, py = self.pad(chip, p["near"][1])
            dx, dy = px - cx, py - cy
            nx, ny = (math.copysign(1, dx), 0) if abs(dx) > abs(dy) else (0, math.copysign(1, dy))
            tx, ty = -ny, nx
            first = p["near"] not in seen and "0402" in p["fp"] and d_in is not None
            seen.add(p["near"])
            done = False
            for row, depth in (((True, d_in),) if first else ()) + ((False, d_out), (False, d_out + 1.25), (False, d_out + 2.5)):
                for k in sorted([i * 0.05 for i in range(-50, 51)], key=abs):
                    sgn = -1 if row else 1
                    x, y = px + sgn * nx * depth + tx * k, py + sgn * ny * depth + ty * k
                    rot = self.turn_to(ref, x, y, "B", "1", (px, py) if row else (px - nx, py - ny))
                    self._set(ref, x, y, rot, "B")
                    if self.free(ref, "B"):
                        self.put(ref, x, y, rot, "B")
                        done = True
                        break
                if done:
                    break
            if not done:
                self.beside(ref, (px + nx * 2.0, py + ny * 2.0), "B")

    # ---- copper that does not depend on routing: the planes, and the ground vias under the chips
    def zone(self, net, layer, pts, prio=0, spokes=False, drop_islands=False):
        """A copper area. spokes: join pads through four narrow spokes, not all round (kinder to soldering).
        drop_islands: leave out any piece of the area that joins nothing."""
        z = pcbnew.ZONE(self.board)
        z.SetLayer(layer)
        z.SetNet(self.net[net])
        z.SetAssignedPriority(prio)
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(MM(OX + x), MM(OY + y))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if spokes else pcbnew.ZONE_CONNECTION_FULL)
        if spokes:
            z.SetThermalReliefGap(MM(0.15))
            z.SetThermalReliefSpokeWidth(MM(0.25))
        z.SetLocalClearance(MM(0.2))
        z.SetMinThickness(MM(0.15))
        # the planes: nothing is routed when they are made, so keep every island
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS if drop_islands else pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        self.board.Add(z)

    def via(self, x, y, net, size=0.45, drill=0.2):
        v = pcbnew.PCB_VIA(self.board)
        v.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
        v.SetDrill(MM(drill))
        v.SetWidth(MM(size))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(self.net[net])
        self.board.Add(v)

    def track(self, layer, pts, net, width=0.2):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if abs(x0 - x1) < 1e-6 and abs(y0 - y1) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.board)
            t.SetStart(pcbnew.VECTOR2I(MM(OX + x0), MM(OY + y0)))
            t.SetEnd(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
            t.SetWidth(MM(width))
            t.SetLayer(layer)
            t.SetNet(self.net[net])
            self.board.Add(t)

    def supply_pins(self, chip, groups, via_r, caps_of):
        """For each group of pins: a short track inward on top to one via just inside the pad row, and
        underneath a track from that via to the supply end of each capacitor that serves those pins."""
        cx, cy = self.centre(chip)
        n = 0
        for group in groups:
            pts = [self.pad(chip, p) for p in group]
            px, py = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            dx, dy = px - cx, py - cy
            shift = VIA_SHIFT.get((chip, group[0]), 0.0)
            if abs(dx) > abs(dy):
                vx, vy = cx + math.copysign(via_r, dx), py + shift
            else:
                vx, vy = px + shift, cy + math.copysign(via_r, dy)
            net = self.c.parts[chip]["pins"][str(group[0])]
            for (qx, qy) in pts:
                # straight in from the pad to just past its inner end, then across to the via
                if abs(dx) > abs(dy):
                    mid = (cx + math.copysign(via_r + 0.3, dx), qy)
                else:
                    mid = (qx, cy + math.copysign(via_r + 0.3, dy))
                self.track(pcbnew.F_Cu, [(qx, qy), mid, (vx, vy)], net, 0.2)
            self.via(vx, vy, net)
            for ref in caps_of(group):
                self.track(pcbnew.B_Cu, [(vx, vy), self.pad(ref, "1")], net, 0.25)
                n += 1
        return n

    def power(self):
        c = self.c

        def caps(chip, values=None, inner=None):
            def of(group):
                out = []
                for ref, p in c.parts.items():
                    if ref[0] == "C" and p["near"] and p["near"][0] == chip and int(p["near"][1]) in group and ref in self.where:
                        if inner is not None and not inner(ref, p):
                            continue
                        out.append(ref)
                return out
            return of
        # the P4: only the capacitors that stand under the chip (row "i")
        n1 = self.supply_pins("U3", P4_VIA_IN, P4_VIA_R,
                              caps("U3", inner=lambda ref, p: P4_CAPS.get((int(p["near"][1]), p["value"]), ("", ""))[1] == "i"))
        # the RP2350
        n2 = self.supply_pins("U1", RP_VIA_IN, RP_VIA_R,
                              caps("U1", inner=lambda ref, p: int(p["near"][1]) in RP_CAPS))
        # ground under each chip, on the underside: joins the chip's ground vias to its capacitors' ground ends
        self.bzones = []
        for chip, half in (("U3", 3.05), ("U1", 1.62)):
            cx, cy = self.centre(chip)
            self.zone("GND", pcbnew.B_Cu, [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half), (cx - half, cy + half)], 1)
            self.bzones.append((cx - half, cy - half, cx + half, cy + half))
        return n1, n2

    def contacts(self):
        """The power contacts: each pair (one on each face, same net, side by side) to two vias behind the edge."""
        pairs = [(72, 73, 2.375), (70, 71, 2.875), (68, 69, 3.325), (74, 75, 1.875), (36, 37, 11.375), (38, 39, 10.925),
                 (34, 35, 11.875), (32, 33, 12.375), (1, 2, 20.125), (3, 4, 19.675)]
        for i, (a, b, y) in enumerate(sorted(pairs, key=lambda p: p[2])):
            net = circuit.EDGE[a]
            assert net == circuit.EDGE[b], (a, b)
            xs = (2.9, 3.9) if i % 2 == 0 else (3.4, 4.4)
            for n in (a, b):
                px, py = self.pad("J1", n)
                layer = pcbnew.F_Cu if n % 2 else pcbnew.B_Cu
                self.track(layer, [(px, py), (2.55 if n % 2 == 0 else 2.2, py), (xs[0], y), (xs[1], y)], net, 0.2)
            for x in xs:
                self.via(x, y, net)

    def screen_bus(self):
        """The screen's twelve lines and the face board's I2C pair, top face, contact to chip, as one bundle.

        Out of each contact, through its series resistor where it has one, east in lanes, then all fourteen
        step down together at 45 degrees (0.4 mm apart) to the RP2350's pins, which are in the same order."""
        w = 0.15
        # net at the contact, net at the chip, contact, lane y, where its 45-degree step starts, RP2350 pad
        rows = [("LCD_D%d" % i, "RP_D%d" % i, 67 - 2 * i, 3.75 + 0.5 * i, 14.9 + 0.1 * i, (2, 3, 4, 5, 7, 8, 9, 10)[i]) for i in range(8)]
        rows += [("LCD_TE", "LCD_TE", 51, 7.75, 15.7, 12), ("LCD_WR", "RP_WR", 49, 8.25, 15.8, 13),
                 ("LCD_DC", "LCD_DC", 47, 8.75, 15.9, 14), ("LCD_CS", "LCD_CS", 45, 9.0, 15.75, 15),
                 ("I2C_SDA", "I2C_SDA", 43, 9.25, 15.6, 16), ("I2C_SCL", "I2C_SCL", 41, 9.5, 15.45, 17)]
        for k, (net_c, net_u, contact, lane, xs, upad) in enumerate(rows):
            cx, cy = self.pad("J1", contact)
            ux, uy = self.pad("U1", upad)
            start = [(cx, cy)]
            if net_c != net_u:                                   # through its resistor
                r = self.find("R", net_u, net_c)
                out = [(cx, cy)]
                if contact in BUS_STEPS:                         # round a ground via that comes up between two lines
                    vx, d = BUS_STEPS[contact]
                    out += [(vx - 0.45 - abs(d), cy), (vx - 0.45, cy + d), (vx + 0.45, cy + d), (vx + 0.45 + abs(d), cy)]
                self.track(pcbnew.F_Cu, out + [self.pad(r, "2")], net_c, w)
                start = [self.pad(r, "1")]
            elif abs(cy - lane) > 1e-6:                          # step up into its lane just behind the contact
                start += [(2.4, cy), (2.4 + (cy - lane), lane)]
            if upad in (16, 17):                                 # the two that enter the chip's lower side
                end_y = 14.45 if upad == 16 else 14.7
                tail = [(xs + (end_y - lane), end_y), (ux, end_y), (ux, uy)]
            else:
                tail = [(xs + (uy - lane), uy), (ux, uy)]
            self.track(pcbnew.F_Cu, start + [(xs, lane)] + tail, net_u, w)
        return len(rows)

    def lane(self, net, start, lane_y, turn_x, contact, c=0.3, w=0.15):
        """One track in the lane under the top edge, on the underside: from `start` (a list of points ending
        in the lane, heading west), along y = lane_y to x = turn_x, down to its contact's row, and into the contact."""
        px, py = self.pad("J1", contact)
        self.track(pcbnew.B_Cu, start + [(turn_x + c, lane_y), (turn_x, lane_y + c), (turn_x, py - c), (turn_x - c, py), (px, py)], net, w)

    def north_lanes(self):
        """USB and the spare serial pair: RP2350 to contacts 44-50, in the lane under the card's top edge.
        Lanes from the top edge down: the card's six lines (not drawn yet), serial out, serial in, USB D+, USB D-.
        Each lane turns down to its contact in its own column, the lowest lane first, so nothing crosses."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        # USB: chip -> 27 ohm -> via -> lane
        dp, dm = self.find("R", "RP_USB_DP", "USB_DP"), self.find("R", "RP_USB_DM", "USB_DM")
        # Each USB pin: up, across at 45 degrees to a via of its own, clear of the regulator's feedback track
        # on the right and of the flash's lines on the left. Underneath: via, 27 ohm, lane. D+'s track goes
        # under D-'s resistor, between its two pads, so D+ ends up on the upper lane without a crossing
        (ax, ay), (bx, by) = self.pad("U1", 52), self.pad("U1", 51)
        self.track(F, [(ax, ay), (ax, 6.45), (25.75, 5.8), (25.65, 5.8)], "RP_USB_DP", 0.15)
        self.track(F, [(bx, by), (bx, 6.4), (26.1, 5.7), (26.1, 5.3)], "RP_USB_DM", 0.15)
        self.via(25.65, 5.8, "RP_USB_DP")
        self.via(26.1, 5.3, "RP_USB_DM")
        (p1x, p1y), (p2x, p2y) = self.pad(dp, "1"), self.pad(dp, "2")
        (m1x, m1y), (m2x, m2y) = self.pad(dm, "1"), self.pad(dm, "2")
        gap = (m1x + m2x) / 2
        self.track(B, [(25.65, 5.8), (25.6, 5.85), (gap + 0.06, 5.85), (gap, 5.79), (gap, p1y)], "RP_USB_DP", 0.15)
        self.track(B, [(26.1, 5.3), (26.1 - (5.3 - m1y), m1y), (m1x, m1y)], "RP_USB_DM", 0.15)
        self.lane("USB_DP", [(p2x, p2y), (p2x - (p2y - 3.75), 3.75)], 3.75, 7.75, 46)
        self.lane("USB_DM", [(m2x, m2y), (m2x - 0.5, m2y), (m2x - 0.5 - (m2y - 4.1), 4.1)], 4.1, 8.1, 44)
        # serial: chip -> via beside the chip -> up the card's width underneath -> lane
        for upad, net, vx, lane_y, turn_x, contact in ((42, "UART_TX", 31.1, 2.95, 7.1, 50), (43, "UART_RX", 30.4, 3.25, 7.4, 48)):
            ux, uy = self.pad("U1", upad)
            self.track(F, [(ux, uy), (vx, uy)], net, 0.15)
            self.via(vx, uy, net)
            self.lane(net, [(vx, uy), (vx, lane_y + 0.3), (vx - 0.3, lane_y)], lane_y, turn_x, contact)
        return 4

    def card_lines(self):
        """The card's six lines, P4 to contacts 52-66.

        Top face: out of the P4's pins (0.35 mm apart), fanned to 0.45 mm, each to its own via in a slanting row
        (a via needs that much room to let its neighbour's track by). Underside: west in the same rows, up the
        card in six columns, into the lane under the top edge, and down to the contacts as the other lane tracks do.
        The clock passes through its 33 ohm resistor on the way up."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        # net at the chip, P4 pad, row after the fan, via x, column x, lane y, column at the connector, contact
        rows = [("SD_D0", 80, 6.975, 40.55, 36.95, 0.9, 5.0, 66), ("SD_D1", 81, 7.425, 40.10, 36.65, 1.2, 5.3, 64),
                ("SD_D2", 82, 7.875, 39.65, 36.35, 1.5, 5.6, 62), ("SD_D3", 83, 8.300, 39.20, 36.05, 1.8, 5.9, 60),
                ("P4_SD_CLK", 84, 8.775, 38.75, 35.55, 2.2, 6.35, 56), ("SD_CMD", 86, 9.225, 38.30, 35.05, 2.6, 6.8, 52)]
        c = 0.3
        r = self.find("R", "P4_SD_CLK", "SD_CLK")
        for k, (net, upad, row, vx, col, lane_y, turn_x, contact) in enumerate(rows):
            ux, uy = self.pad("U3", upad)
            xs = 39.6 if net == "SD_CMD" else 40.95 + 0.05 * k  # lower tracks begin their step sooner: keeps them 0.4 apart
            self.track(F, [(ux, uy), (xs, uy), (xs - (row - uy), row), (vx, row)], net, 0.15)
            self.via(vx, row, net)
            rise = [(vx, row), (col + c, row), (col, row - c)]
            if net == "P4_SD_CLK":
                self.track(B, rise + [self.pad(r, "1")], net, 0.15)
                self.lane("SD_CLK", [self.pad(r, "2"), (col, lane_y + c), (col - c, lane_y)], lane_y, turn_x, contact)
            else:
                self.lane(net, rise + [(col, lane_y + c), (col - c, lane_y)], lane_y, turn_x, contact)
        return len(rows)

    def audio_bus(self):
        """The nine lines from the P4 to the audio corner, top face.

        Out of the P4's pins; the four clocked ones through their 33 ohm resistors (two staggered columns, like
        the screen's); west in rows; south in nine columns between the two crystals; west along the card's lower
        edge. I2S and the codec's I2C end at the codec's pins, in the same order, so nothing crosses. Amp enable
        and headphone detect run on west past the RP2350's crystal and end at vias: their last stretch is on the
        underside (quiet_lines), and those vias have to be west of where BOOT comes down the card."""
        F = pcbnew.F_Cu
        c, w = 0.3, 0.15
        # net at the P4, its pad, row after the fan, where its step starts, net after its resistor, column, lane
        rows = [("AMP_EN", 87, 9.675, 39.65, None, 31.6, 18.85), ("HP_DET", 88, 9.925, 39.7, None, 31.9, 19.3),
                ("I2S_ASDOUT", 89, 10.175, 39.75, None, 32.2, 19.75), ("P4_LRCK", 90, 10.675, 41.0, "I2S_LRCK", 32.5, 20.05),
                ("P4_DSDIN", 92, 11.175, None, "I2S_DSDIN", 32.8, 20.35), ("P4_SCLK", 93, 11.675, 41.1, "I2S_SCLK", 33.1, 20.65),
                ("P4_MCLK", 94, 12.175, 41.15, "I2S_MCLK", 33.4, 20.95), ("AUD_SCL", 95, 12.675, 41.2, None, 33.7, 21.25),
                ("AUD_SDA", 97, 12.925, None, None, 34.0, 21.55)]
        asd = self.find("R", "I2S_ASDOUT_C", "I2S_ASDOUT")
        ends = {  # where each lane goes once it is running west along the lower edge
            "AMP_EN": ("via", 20.1, 18.25), "HP_DET": ("via", 20.1, 18.95),
            "I2S_ASDOUT": ("up", 19.6, None), "I2S_LRCK": ("up", 19.3, 7), "I2S_DSDIN": ("up", 19.0, 6),
            "I2S_SCLK": ("up", 18.7, 5), "I2S_MCLK": ("up", 18.4, 1), "AUD_SCL": ("in", 28), "AUD_SDA": ("in", 27)}
        for net, upad, row, xs, net2, col, lane in rows:
            ux, uy = self.pad("U3", upad)
            pts = [(ux, uy)]
            if xs is not None:
                pts += [(xs, uy), (xs - (row - uy), row)]
            if net == "AUD_SDA":                                 # steps a little further out west of the resistors:
                pts += [(37.9, row), (37.9 - (13.25 - row), 13.25)]   # room for a via on each of the two I2C lines
                row = 13.25
            if net2:
                r = self.find("R", net, net2)
                self.track(F, pts + [self.pad(r, "1")], net, w)
                pts, net = [self.pad(r, "2")], net2
            pts += [(col + c, row), (col, row + c), (col, lane - c), (col - c, lane)]
            end = ends[net]
            if end[0] == "via":                                  # on west under the crystal, then up a little to its via
                pts += [(end[1] + (lane - end[2]), lane), (end[1], end[2])]
                self.via(end[1], end[2], net)
            elif end[0] == "up" and end[2] is None:              # data from the codec: up past its corner to its resistor
                ax, ay = self.pad(asd, "2")
                pts += [(end[1] + c, lane), (end[1], lane - c), (end[1], ay + c), (end[1] - c, ay), (ax, ay)]
            elif end[0] == "up":                                 # into the codec's right-hand pins
                px, py = self.pad("U8", end[2])
                pts += [(end[1] + c, lane), (end[1], lane - c), (end[1], py + c), (end[1] - c, py), (px, py)]
            else:                                                # into the codec's lower pins, from below
                px, py = self.pad("U8", end[1])
                pts += [(px + c, lane), (px, lane - c), (px, py)]
            self.track(F, pts, net, w)
        return len(rows)

    def p4_corner(self):
        """The P4's top-left corner: supply pins 72, 74, 76 (their neighbours 71, 73 and 75 + 77 go inward with the
        other supply pins), and the 1.1 V converter's feedback and enable pins.

        72, 74 and 76 each go outward to a via just clear of the pad row; their capacitors stand underneath, just
        outside the chip. 75 + 77 share a via inside the chip; underneath, a track takes it round the corner to their
        two capacitors. Feedback and enable each get a via at the corner: both run on underneath to the converter,
        so that the link has the top face to itself here."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu

        def cap(pad, value):
            return next(r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U3", pad) and p["value"] == value)
        for pad, value in ((72, "1uF"), (74, "1uF"), (76, "100nF")):
            px, py = self.pad("U3", pad)
            net = self.c.parts["U3"]["pins"][str(pad)]
            self.track(F, [(px, py), (px, 5.5)], net, 0.2)
            self.via(px, 5.5, net)
            cx, cy = self.pad(cap(pad, value), "1")
            if pad == 74:                                       # its capacitor is in the second row: up between two of the first
                self.track(B, [(px, 5.5), (cx, 5.2), (cx, cy)], net, 0.15)
            else:
                self.track(B, [(px, 5.5), (cx, cy)], net, 0.25)
        a, b = self.pad(cap(75, "100nF"), "1"), self.pad(cap(77, "100nF"), "1")
        vx, vy = (self.pad("U3", 75)[0] + self.pad("U3", 77)[0]) / 2, self.centre("U3")[1] - P4_VIA_R
        self.track(B, [(vx, vy), (42.0, vy), (42.0, 5.25), a, b], "+3V3", 0.2)
        fx, fy = self.pad("U3", 78)
        self.track(F, [(fx, fy), (fx, 5.75), (fx - 0.2, 5.55), (41.55, 5.55)], "P4_FB_DCDC", 0.15)
        self.via(41.55, 5.55, "P4_FB_DCDC")
        ex, ey = self.pad("U3", 79)
        self.track(F, [(ex, ey), (41.15, ey), (40.875, 6.35)], "P4_EN_DCDC", 0.15)
        self.via(40.875, 6.35, "P4_EN_DCDC")

    def link(self):
        """The link between the two processors: serial each way, READY, and the RP2350's hold on the P4's boot and
        reset pins.

        Out of each RP2350 pin to a via beside the chip. Underneath: east through its series resistor, then (four of
        them) up the card in four columns to a slanting row of vias west of the card lines' columns. Top face again:
        east in a lane between the P4's converter and the card lines' fan, over the P4's corner, and down into its
        top-side pins, which are in the same order. The fifth, reset, runs underneath along the card to the P4's lower
        left."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        c, w = 0.3, 0.15
        via_a = {"P4_EN_RP": (31, 30.5), "LINK_TX_RP": (32, 31.1), "LINK_RX_RP": (33, 30.5), "P4_BOOT_RP": (35, 31.1), "P4_READY": (36, 30.5)}
        y = {}
        for net, (upad, vx) in via_a.items():
            ux, uy = self.pad("U1", upad)
            y[net] = uy
            self.track(F, [(ux, uy), (vx, uy)], net, w)
            self.via(vx, uy, net)
        rb, rr = self.find("R", "P4_BOOT_RP", "P4_BOOT"), self.find("R", "P4_U0TXD", "LINK_RX_RP")
        rt, re = self.find("R", "LINK_TX_RP", "P4_U0RXD"), self.find("R", "P4_EN_RP", "CHIP_PU")
        # underneath, RP2350 side. Each line: (points, net)
        self.track(B, [(30.5, y["P4_READY"]), (31.6, y["P4_READY"]), (32.2, 10.5), (33.2 - c, 10.5), (33.2, 10.5 - c), (33.2, 3.95)], "P4_READY", w)
        px, py = self.pad(self.find("R", "P4_READY", "GND"), "1")          # its pull-down, tapped off the row
        self.track(B, [(px, 10.5), (px, py)], "P4_READY", w)
        self.track(B, [(31.1, y["P4_BOOT_RP"]), self.pad(rb, "1")], "P4_BOOT_RP", w)
        self.track(B, [self.pad(rb, "2"), (33.6 - c, 11.5), (33.6, 11.5 - c), (33.6, 4.4)], "P4_BOOT", w)
        self.track(B, [(30.5, y["LINK_RX_RP"]), (31.6, y["LINK_RX_RP"]), (31.8, 12.5), self.pad(rr, "2")], "LINK_RX_RP", w)
        self.track(B, [self.pad(rr, "1"), (34.0 - c, 12.5), (34.0, 12.5 - c), (34.0, 4.85)], "P4_U0TXD", w)
        self.track(B, [(31.1, y["LINK_TX_RP"]), (31.22, y["LINK_TX_RP"]), self.pad(rt, "1")], "LINK_TX_RP", w)
        self.track(B, [self.pad(rt, "2"), (34.4 - c, 13.5), (34.4, 13.5 - c), (34.4, 5.3)], "P4_U0RXD", w)
        self.track(B, [(30.5, y["P4_EN_RP"]), (30.5, 14.2), (30.8, 14.5), self.pad(re, "1")], "P4_EN_RP", w)
        ex, ey = self.pad("U3", 103)
        self.track(B, [self.pad(re, "2"), (40.4, 14.5), (40.7, 14.8), (40.7, ey)], "CHIP_PU", w)
        self.via(40.7, ey, "CHIP_PU")
        self.track(F, [(40.7, ey), (ex, ey)], "CHIP_PU", w)
        # the reset line's own parts stand round that via: pull-up and capacitor underneath, supervisor on top
        def end(ref):
            return self.pad(ref, next(n for n, net in self.c.parts[ref]["pins"].items() if net == "CHIP_PU"))
        for ref in (self.find("R", "+3V3", "CHIP_PU"), self.find("C", "CHIP_PU", "GND")):
            px, py = end(ref)
            self.track(B, [(px, ey), (px, py)], "CHIP_PU", w)
        px, py = end("U7")                                   # round the west end of the supervisor's ground pad
        self.track(F, [(40.7, ey), (40.7, 16.2), (39.65, 17.25), (39.65, py - 0.3), (39.95, py), (px, py)], "CHIP_PU", w)
        # top face, to the P4: net, via, lane, P4 pad
        for net, (vx, vy), lane, upad in (("P4_READY", (33.2, 3.95), 4.3, 60), ("P4_BOOT", (33.6, 4.4), 4.55, 66),
                                           ("P4_U0TXD", (34.0, 4.85), 4.8, 69), ("P4_U0RXD", (34.4, 5.3), 5.05, 70)):
            self.via(vx, vy, net)
            ux, uy = self.pad("U3", upad)
            self.track(F, [(vx, vy), (35.0, vy), (35.0 + abs(lane - vy), lane), (ux - 0.2, lane), (ux, lane + 0.2), (ux, uy)], net, w)
        return 5

    def rp_crystal(self):
        """The RP2350's crystal: top face, no vias.

        XIN goes straight down into the crystal's near pad, 1.5 mm. XOUT goes into its 1k resistor right under
        the pin; from there the line runs down the crystal's right-hand side and along under it to the far pad.
        Each load capacitor stands against its crystal pad, with its ground end on the crystal's own ground pad."""
        F, w = pcbnew.F_Cu, 0.15
        (nx, ny), (fx, fy) = self.pad("Y1", "1"), self.pad("Y1", "3")       # near pad (XIN) and far pad
        r = self.find("R", "RP_XTAL_O", "RP_XOUT")
        cin, cout = self.find("C", "RP_XIN", "GND"), self.find("C", "RP_XTAL_O", "GND")
        ux, uy = self.pad("U1", 21)
        self.track(F, [(ux, uy), (ux, 14.45), (ux - 0.5, 14.95), (ux - 0.5, ny - 0.3)], "RP_XIN", w)
        cx, cy = self.pad(cin, "1")
        self.track(F, [(cx, cy), (nx + 1.05, cy), (nx + 0.6, cy - 0.45)], "RP_XIN", w)
        ux, uy = self.pad("U1", 22)
        rx, ry = self.pad(r, "2")
        self.track(F, [(ux, uy), (ux, ry - 0.465), (rx, ry - 0.265), (rx, ry)], "RP_XOUT", w)
        rx, ry = self.pad(r, "1")
        self.track(F, [(rx, ry), (rx + 0.185, ry), (rx + 0.5, ry + 0.315), (rx + 0.5, 18.3), (rx + 0.25, 18.55),
                       (fx + 0.2, 18.55), (fx, 18.35), (fx, fy)], "RP_XTAL_O", w)
        cx, cy = self.pad(cout, "1")
        self.track(F, [(cx, cy), (fx - 0.4, cy)], "RP_XTAL_O", w)
        grounds = [self.pad("Y1", "2"), self.pad("Y1", "4")]
        for cap in (cin, cout):                                              # ground end -> the crystal's nearest ground pad
            cx, cy = self.pad(cap, "2")
            gx, gy = min(grounds, key=lambda g: abs(g[0] - cx) + abs(g[1] - cy))
            self.track(F, [(cx, cy), (gx + (0.5 if cx > gx else -0.4), cy)], "GND", w)

    def quiet_lines(self):
        """The slow lines to contacts 6-22, and the last stretch of amp enable and headphone detect: underside.

        Six leave the RP2350's lower side: on the top face they open from 0.4 to 0.45 mm apart and each drops
        through its own via in a slanting row (as the card's lines do at the P4). Two more leave its right-hand
        side and come down a corridor between the chip and the link's vias. BOOT comes down the card from its
        resistor by the flash pins. Underneath they all slant south-west into nine lanes along the card's lower
        edge, pass under the codec (two ground layers between), and turn up to the contacts in nine columns:
        the lowest lane takes the column nearest the contacts, so nothing crosses.
        Amp enable and headphone detect come down further west than BOOT, so BOOT never has to cross them."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        c, w = 0.3, 0.15

        def lane(j):                    # lane j, counted from the codec's side: 0 = BOOT ... 8 = SPARE, by the card's edge
            return 19.38 + 0.28 * j

        def to_contact(net, pts, j, contact):
            """West along lane j, up to the contact's row in column j, and in. The card is narrower at the
            connector (its lower edge steps in by 1.1 mm), so each lane leaves the edge on a slant before it gets
            there: the outer the lane, the longer the slant."""
            px, py = self.pad("J1", contact)
            col, d = 5.01 - 0.27 * j, 0.72 + 0.16 * j
            self.track(B, pts + [(col + d, lane(j)), (col, lane(j) - d), (col, py + c), (col - c, py), (px, py)], net, w)
        # 1. the six on the chip's lower side: SWCLK nearest the crystal, key interrupt nearest the corner
        south = [("SWCLK", 24, 20), ("SWDIO", 25, 18), ("RP_RUN", 26, 16), ("ENC_A", 27, 14), ("ENC_B", 28, 12), ("KEY_INT", 29, 10)]
        via = {}
        for i, (net, upad, contact) in enumerate(south):
            ux, uy = self.pad("U1", upad)
            fx, vy = 26.75 + 0.45 * i, 15.45 + 0.45 * i
            self.track(F, [(ux, uy), (ux, 14.3), (fx, 14.3 + fx - ux), (fx, vy)], net, w)
            self.via(fx, vy, net)
            via[net] = (fx, vy)
            to_contact(net, [(fx, vy), (fx - (lane(i + 1) - vy), lane(i + 1))], i + 1, contact)
        # their two pull-ups stand just north of the via row
        for net in ("RP_RUN", "KEY_INT"):
            rx, ry = self.pad(self.find("R", "+3V3", net), "2")
            vx, vy = via[net]
            assert abs(rx - vx) < 0.3, "%s: its pull-up has moved away from its via" % net
            self.track(B, [(vx, vy), (vx, ry)], net, w)
        # 2. the two on the chip's right-hand side: a via each, then down a corridor beside the chip
        for net, upad, vy, col, turn, j, contact in (("ADC_IN", 41, 9.15, 29.65, 18.6, 7, 8), ("SPARE", 40, 9.75, 29.95, 18.75, 8, 6)):
            ux, uy = self.pad("U1", upad)
            d = abs(vy - uy)
            self.track(F, [(ux, uy), (30.25 - d, uy), (30.25, vy), (30.4, vy)], net, w)
            self.via(30.4, vy, net)
            to_contact(net, [(30.4, vy), (col + 0.25, vy), (col, vy + 0.25), (col, turn), (col - (lane(j) - turn), lane(j))], j, contact)
        # 3. BOOT: from its 1k by the flash pins, down the card west of the RP2350
        bx, by = self.pad(self.find("R", "BOOT", "RP_QSPI_SS"), "1")
        to_contact("BOOT", [(bx, by), (bx, by + 0.4), (20.65, by + 0.4 + bx - 20.65), (20.65, lane(0) - c), (20.65 - c, lane(0))], 0, 22)
        # 4. headphone detect: the lane nearest the codec, to its filter capacitor and on to its resistor
        hx, hy = self.pad(self.find("C", "HP_DET", "GND"), "1")
        rx, ry = self.pad(self.find("R", "HP_DETECT", "HP_DET"), "2")
        self.track(B, [(20.1, 18.95), (19.95, 19.1), (hx + c, 19.1), (hx, 19.1 - c), (hx, hy),
                       (hx + 0.275, hy - 0.3), (rx - 0.06, ry + 0.55), (rx - 0.06, ry)], "HP_DET", w)
        # 5. amp enable: up the card, west through the gap between the amp's input capacitors, then up between
        # the amp and its small parts into its pin, with a stub to its pull-down. (It used to go round the north
        # of those parts; LED data and the backlight need that side now, and amp enable never changes while
        # sound is playing, so it is the right one to pass close to the amp's inputs.)
        (ex, ey), (px, py) = self.pad("U9", "1"), self.pad(self.find("R", "AMP_EN", "GND"), "1")
        y = ey - 0.025
        # west under the amp's input parts, then up the east side of them and in between the two pads of the
        # bypass capacitor to the pull-down. (It used to go up between the amp and those parts, which shut the
        # amp's bypass and input pins off from them.)
        self.track(B, [(20.1, 18.25), (20.1, 14.0 + c), (20.1 - c, 14.0), (17.45 + c, 14.0), (17.45, 14.0 - c), (17.45, 11.175 + c),
                       (17.45 - c, 11.175), (px, 11.175)], "AMP_EN", w)
        self.track(B, [(px, y), (ex, y)], "AMP_EN", w)
        return len(south) + 3

    def rp_pullups(self):
        """The RP2350's five pull-ups: their signal ends, and their 3.3 V ends. Underneath.

        I2C pair: the two pins are in the middle of the screen bus on the top face, where no via fits. So each
        gets a second short track inward, to a via inside the chip's pad row, and from there straight down to
        its resistor. Screen chip-select: a via just below its pin, then to its resistor.
        3.3 V: no via to the 3.3 V layer fits here either (the top face is full of tracks), so the resistors
        are fed from the two supply vias the chip already has on this side: one feeds the I2C pair's and
        chip-select's, the other RESET's and key interrupt's. They carry a fraction of a milliamp."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        w = 0.15

        def r(net, pad):
            return self.pad(self.find("R", "+3V3", net), pad)
        for net, upad, (vx, vy) in (("I2C_SDA", 16, (23.3, 12.2)), ("I2C_SCL", 17, (23.75, 12.8))):
            ux, uy = self.pad("U1", upad)
            self.track(F, [(ux, uy), (ux, vy + 0.15 + abs(vx - ux)), (vx, vy + 0.15), (vx, vy)], net, w)
            self.via(vx, vy, net)
            rx, ry = r(net, "2")
            self.track(B, [(vx, vy), (rx, vy + abs(rx - vx)), (rx, ry)], net, w)
        # screen chip-select
        ux, uy = self.pad("U1", 15)
        lx, ly = r("LCD_CS", "2")
        self.track(F, [(22.25, uy), (22.25, uy + 0.5)], "LCD_CS", w)
        self.via(22.25, uy + 0.5, "LCD_CS")
        self.track(B, [(22.25, uy + 0.5), (22.25, ly + 0.3), (21.95, ly), (lx, ly)], "LCD_CS", w)
        # 3.3 V, west: pin 20's via -> down between the resistors -> along their lower ends -> round to chip-select's
        vy = self.centre("U1")[1] + RP_VIA_R
        vx = self.pad("U1", 20)[0]
        (ax, ay), (bx, by), (cx, cy) = r("I2C_SCL", "1"), r("I2C_SDA", "1"), r("LCD_CS", "1")
        self.track(B, [(vx, vy), (vx + 0.1, vy + 0.1), (vx + 0.1, ay - 0.25), (vx - 0.15, ay), (ax, ay), (bx, by),
                       (cx + 0.3, by), (cx, by - 0.3), (cx, cy)], "+3V3", 0.2)
        # 3.3 V, east: pin 30's via -> RESET's and key interrupt's upper ends
        vx = self.pad("U1", 30)[0] + VIA_SHIFT[("U1", 30)]
        for net in ("KEY_INT", "RP_RUN"):
            px, py = r(net, "1")
            self.track(B, [(vx, vy), (vx, 13.9), (px, 13.9 + abs(px - vx)), (px, py)], "+3V3", 0.2)
        return 5

    def p4_pullups(self):
        """The pull-ups at the P4: its two boot resistors, headphone detect's, and the codec's I2C pair. Underneath.

        All five lines leave the P4 in bundles 0.25 mm apart, where no via fits. So:
        - BOOT, the second boot strap and headphone detect each get a second short track inward, to a via inside
          the chip's pad row (as the supply pins have), and from there straight to their resistor.
        - The codec's I2C pair run side by side; the outer one steps 0.3 mm further out for a few millimetres,
          and a via sits on each. Their pull-ups stand right there, not under the codec.
        3.3 V comes from supply vias the chip already has (pins 62 and 96), and for the I2C pair from one new
        via to the 3.3 V layer, in the one free spot just south of the audio bus."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        w = 0.15
        cx, cy = self.centre("U3")

        def r(net, pad):
            return self.pad(self.find("R", "+3V3", net), pad)
        # 1. the two boot resistors
        ny = cy - P4_VIA_R                                    # the via row just inside the chip's top pads
        for net, upad, vx in (("P4_BOOT", 66, 46.6), ("P4_STRAP36", 68, 45.3)):
            ux, uy = self.pad("U3", upad)
            self.track(F, [(ux, uy), (ux, ny - abs(vx - ux)), (vx, ny)], net, w)
            self.via(vx, ny, net)
            self.track(B, [(vx, ny), r(net, "2")], net, w)
        sx = self.pad("U3", 62)[0]                            # 3.3 V: from pin 62's via, up beside them, along their top ends
        (ax, ay), (bx, by) = r("P4_BOOT", "1"), r("P4_STRAP36", "1")
        self.track(B, [(sx, ny), (47.21, ny - (sx - 47.21)), (47.21, ay + 0.3), (46.91, ay), (ax, ay), (bx, by)], "+3V3", 0.2)
        # 1b. the third start-up pin, GPIO34 (pin 65). Its 10k lies on the top face, 0.6 mm above the pin row. No via:
        # one end drops straight onto pin 65, the other straight onto pin 62, which is 3.3 V (VDD_IO_4).
        for pad, x, y in (("1", 47.87, 4.88), ("2", 46.85, 4.88)):
            px, py = r("P4_STRAP34", pad)
            assert abs(px - x) < 0.02 and abs(py - y) < 0.02, "GPIO34's pull-up pad %s is at (%.2f, %.2f), not (%.2f, %.2f)" % (pad, px, py, x, y)
        (gx, gy), (sx, sy) = self.pad("U3", 65), self.pad("U3", 62)
        assert abs(gx - 46.675) < 0.01 and abs(sx - 47.725) < 0.01 and abs(gy - 6.125) < 0.01, "the P4's pins 65 and 62 have moved"
        self.track(F, [(46.85, 4.88), (gx, 4.88 + (46.85 - gx)), (gx, gy)], "P4_STRAP34", w)
        self.track(F, [(47.87, 4.88), (sx, 4.88 + (47.87 - sx)), (sx, sy)], "+3V3", 0.2)
        # 2. headphone detect
        ux, uy = self.pad("U3", 88)
        hx, hy = r("HP_DET", "2")
        vy = uy + 0.325
        assert abs(hy - vy) < 0.25, "headphone detect's pull-up has moved away from its via"
        self.track(F, [(ux, uy), (42.075, uy), (42.4, vy)], "HP_DET", w)
        self.via(42.4, vy, "HP_DET")
        self.track(B, [(42.4, vy), (hx, vy)], "HP_DET", w)
        # 3.3 V for it, and for the reset line's pull-up below it: from pin 96's via
        vx, vy = cx - P4_VIA_R, self.pad("U3", 96)[1]
        (px, py), (qx, qy) = r("HP_DET", "1"), r("CHIP_PU", "1")
        self.track(B, [(vx, vy), (px + 0.3, vy), (px, vy - 0.3), (px, py)], "+3V3", 0.2)
        self.track(B, [(px + 0.3, vy), (qx + 0.3, vy), (qx, vy + 0.3), (qx, qy)], "+3V3", 0.2)
        # 3. the codec's I2C pair: a via on each line, a few tenths of a millimetre from its resistor
        for net, row, vx in (("AUD_SCL", 12.675, 36.8), ("AUD_SDA", 13.25, 37.0)):
            self.via(vx, row, net)
            rx, ry = r(net, "2")
            self.track(B, [(vx, row), (vx - abs(ry - row), ry), (rx, ry)], net, w)
        (ax, ay), (bx, by) = r("AUD_SCL", "1"), r("AUD_SDA", "1")
        self.track(B, [(ax, ay), (bx, by), (bx, by + 0.2), (bx + 0.4, by + 0.6), (35.6, by + 0.6)], "+3V3", 0.2)
        self.via(35.6, by + 0.6, "+3V3")
        return 5

    def led_lines(self):
        """LED data and the backlight: RP2350 to contacts 40 and 42.

        They cannot go underneath at the chip (BOOT runs down the card there), so they start on the top face:
        down from their pins, west beside the I2C pair, and up the same 45-degree step as the screen bus, on
        its outer side. East of the amp each drops through a via (the outer one first, so the other can pass
        it), slants away from the amp's small parts, goes up the card underneath, and runs west well north of
        the amp and its supply capacitor. There they join the tracks that turn down to the contacts, as the
        two innermost columns of that nest."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        c, w = 0.3, 0.15
        # net, RP2350 pad, lane on top, its 45-degree line (x - y), via, column going up the card, lane underneath,
        # column at the connector, contact
        rows = [("LED_DATA", 18, 14.96, 5.55, (17.9, 12.6), 18.7, 8.0, 8.85, 40),
                ("LCD_BL", 19, 15.22, 5.15, (18.2, 13.3), 19.2, 7.7, 8.5, 42)]
        for net, upad, lane, k, (vx, vy), up, under, col, contact in rows:
            ux, uy = self.pad("U1", upad)
            px, py = self.pad("J1", contact)
            self.track(F, [(ux, uy), (ux, lane - 0.25), (ux - 0.25, lane), (k + lane, lane), (k + vy, vy), (vx, vy)], net, w)
            self.via(vx, vy, net)
            self.track(B, [(vx, vy), (up, vy - (up - vx)), (up, under + c), (up - c, under), (col + c, under), (col, under + c),
                           (col, py - c), (col - c, py), (px, py)], net, w)
        return len(rows)

    def planes(self):
        whole = [(2.6, -0.5), (L + 0.5, -0.5), (L + 0.5, W + 0.5), (2.6, W + 0.5)]
        self.zone("GND", pcbnew.In1_Cu, whole)
        self.zone("+3V3", pcbnew.In2_Cu, whole)
        for net, pts, prio in ISLANDS:
            self.zone(net, pcbnew.In2_Cu, pts, prio)
        zones = pcbnew.ZONES()
        for z in self.board.Zones():
            if not z.GetIsRuleArea():                     # an area where copper is kept out is not something to fill
                zones.append(z)
        pcbnew.ZONE_FILLER(self.board).Fill(zones)

    def centre_vias(self):
        """Ground vias in the chips' centre pads."""
        for chip, offs in EP_VIAS.items():
            cx, cy = self.centre(chip)
            for dx, dy in offs:
                self.via(cx + dx, cy + dy, "GND")

    def audio_corner(self):
        """The codec's side of the audio corner: headphones, line in, the references, the codec's own 3.3 V and
        its regulator, and the grounds of all of them. Coordinates are written out: this corner was laid out by
        hand, track by track, and every one is checked by KiCad afterwards.

        What decides it: under the card the quiet lines run half a millimetre apart from the connector to x = 5,
        and the regulator and its parts stand under the codec's left side, so very few places take a via. Each
        is used once: see the names below."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        J = lambda n: self.pad("J1", n)

        def at(ref, pad, x, y):                                 # the layout below assumes these places
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.03 and abs(py - y) < 0.03, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        r45, r46 = self.find("R", "LINE_IN_L", "GND"), self.find("R", "LINE_IN_R", "GND")
        r47, r48 = self.find("R", "HP_L", "HP_L_C"), self.find("R", "HP_R", "HP_R_C")
        r49, r50, r51 = self.find("R", "HP_OUT_L", "GND"), self.find("R", "HP_OUT_R", "GND"), self.find("R", "HP_DETECT", "HP_DET")
        c57, c58 = self.find("C", "+3V3A", "GND", "100nF#0"), self.find("C", "+3V3A", "GND", "100nF#1")
        c59, c62, c63 = self.find("C", "+3V3A", "GND", "10uF#0"), self.find("C", "ADCVREF", "GND", "100nF#0"), self.find("C", "ADCVREF", "GND", "10uF#0")
        c60, c61, c64 = self.find("C", "VREF", "GND", "100nF#0"), self.find("C", "VREF", "GND", "10uF#0"), self.find("C", "VMID", "GND", "10uF#0")
        c65, c66 = self.find("C", "LINE_IN_L", "LINE_L_C"), self.find("C", "LINE_IN_R", "LINE_R_C")
        c67, c68, c69 = self.find("C", "HP_L_C", "HP_OUT_L"), self.find("C", "HP_R_C", "HP_OUT_R"), self.find("C", "HP_DET", "GND")
        c70, c71 = self.find("C", "+5VA_F", "GND"), self.find("C", "+3V3A", "GND", "1uF#0")
        r42, fb3 = self.find("R", "I2S_ASDOUT_C", "I2S_ASDOUT"), self.find("FB", "+5VA", "+5VA_F")
        for ref, pad, x, y in ((r45, "1", 6.11, 21.1), (r45, "2", 5.09, 21.1), (r46, "1", 5.09, 17.45), (r46, "2", 6.11, 17.45),
                               (r47, "1", 11.41, 14.3), (r48, "1", 11.41, 13.3), (r49, "1", 5.79, 15.8), (r50, "1", 5.79, 14.8),
                               (r51, "1", 5.79, 16.9), (c57, "1", 11.23, 16.1), (c58, "1", 11.23, 17.07), (c59, "1", 9.03, 17.2),
                               (c62, "1", 11.23, 18.04), (c63, "1", 7.88, 18.7), (c64, "1", 10.92, 19.25), (c60, "1", 14.75, 14.33),
                               (c61, "1", 16.1, 14.03), (c65, "1", 7.12, 21.1), (c66, "1", 7.12, 20.05), (c67, "1", 8.67, 15.3),
                               (c68, "1", 8.67, 13.0), (c69, "2", 7.58, 18.2), (c70, "1", 10.73, 18.45), (c71, "1", 12.07, 18.45),
                               (r42, "1", 17.49, 14.6), (fb3, "1", 8.46, 16.74), ("U10", "5", 12.44, 17.15), ("U10", "3", 10.16, 15.25), ("U8", "12", 13.85, 15.45)):
            at(ref, pad, x, y)

        # ---- headphones. Contact -> 100 uF -> 22 ohm -> codec, all on top. Each output also drops through one
        # via to its bleed resistor underneath. The left one's via stands in the corner of the 100 uF's pad:
        # the quiet lines leave no other place for it.
        T(F, [J(21), (4.3, 15.25), (4.8, 14.75), (4.8, 13.75), (5.15, 13.4), (5.72, 13.4)], "HP_OUT_R", 0.3)
        V(4.8, 14.0, "HP_OUT_R")
        T(B, [(4.8, 14.0), (5.6, 14.8), (5.79, 14.8)], "HP_OUT_R", 0.2)
        T(F, [J(17), (4.75, 16.25), (5.3, 15.7), (5.72, 15.7)], "HP_OUT_L", 0.3)
        V(5.45, 15.8, "HP_OUT_L")
        T(B, [(5.45, 15.8), (5.79, 15.8)], "HP_OUT_L", 0.2)
        T(F, [(8.67, 13.3), (10.39, 13.3)], "HP_R_C", 0.3)
        T(F, [(8.67, 14.5), (10.39, 14.5)], "HP_L_C", 0.2)
        T(F, [(11.41, 13.3), (12.55, 13.3), (14.3, 15.05), (14.3, 15.45)], "HP_R", 0.2)
        T(F, [(11.41, 14.1), (12.9, 14.1), (13.85, 15.05), (13.85, 15.45)], "HP_L", 0.2)    # high in its pad: two vias stand just below
        # headphone detect: on top to a via just east of the quiet lines' columns, then its resistor underneath
        T(F, [J(13), (3.3, 17.25), (3.88, 16.67), (5.45, 16.67)], "HP_DETECT", 0.15)
        V(5.45, 16.67, "HP_DETECT")
        T(B, [(5.45, 16.67), (5.68, 16.9), (5.79, 16.9)], "HP_DETECT", 0.15)

        # ---- line in. Contact -> bleed resistor and 1 uF -> codec, along the card's lower edge. The right
        # channel goes round the west and south sides of the 10 uF reference capacitor to reach its 1 uF.
        T(F, [J(9), (5.3, 18.25), (5.55, 18.5), (5.55, 19.2), (5.8, 19.45), (6.85, 19.45), (7.12, 19.72), (7.12, 20.05)], "LINE_IN_R", 0.15)
        T(F, [(4.64, 18.25), (5.09, 17.8), (5.09, 17.45)], "LINE_IN_R", 0.15)
        T(F, [J(5), (4.2, 19.25), (5.95, 21.0), (6.11, 21.0)], "LINE_IN_L", 0.15)
        T(F, [(6.11, 21.1), (7.12, 21.1)], "LINE_IN_L", 0.15)
        T(F, [(8.08, 20.05), (8.48, 20.45), (12.75, 20.45), (13.4, 19.8), (13.4, 19.35)], "LINE_R_C", 0.15)
        T(F, [(8.08, 21.1), (8.28, 20.9), (13.3, 20.9), (13.85, 20.35), (13.85, 19.35)], "LINE_L_C", 0.15)

        # ---- the references. VREF and VMID: straight from the pin to the capacitor. ADCVREF: its 100 nF is at
        # the pin; its 10 uF is reached under the VMID capacitor's body and round it, 5 mm, because the two
        # ground vias this corner has stand on the short way.
        T(F, [(14.75, 14.33), (14.75, 15.45)], "VREF", 0.2)
        T(F, [(16.1, 14.25), (14.75, 14.25)], "VREF", 0.25)
        T(F, [(12.35, 18.3), (11.95, 18.3), (11.38, 18.87), (10.92, 18.87)], "VMID", 0.15)
        T(F, [(12.35, 17.85), (11.23, 17.85)], "ADCVREF", 0.2)
        T(F, [(11.23, 18.04), (11.23, 18.2), (10.865, 18.565), (10.15, 18.565), (10.15, 19.85), (10.05, 19.95), (8.725, 19.95),
              (8.625, 19.85), (8.625, 19.0), (8.525, 18.9), (7.88, 18.9)], "ADCVREF", 0.15)
        T(F, [(15.65, 15.45), (15.65, 14.95), (15.85, 14.75), (17.49, 14.75)], "I2S_ASDOUT_C", 0.15)

        # ---- the codec's own 3.3 V. One via, V3, in the only place that takes it (underneath it comes out
        # between the regulator's two rows of pins). On top: the two 100 nF, the two pins, and the 10 uF, whose
        # track goes round the north of the 100 nF. Underneath: down between the regulator's pins to its output.
        V(11.3, 15.4, "+3V3A")
        T(F, [(11.23, 17.07), (11.23, 15.47), (11.3, 15.4)], "+3V3A", 0.25)
        T(F, [(12.35, 16.5), (12.35, 16.95), (11.35, 16.95), (11.23, 17.07)], "+3V3A", 0.2)
        T(F, [(9.03, 17.2), (9.47, 16.76), (9.72, 16.51), (9.72, 15.75), (9.92, 15.55), (11.15, 15.55), (11.3, 15.4)], "+3V3A", 0.2)
        T(B, [(11.3, 15.4), (11.5, 15.6), (11.5, 16.87), (11.78, 17.15), (12.44, 17.15)], "+3V3A", 0.2)
        T(B, [(12.07, 17.15), (12.07, 18.45)], "+3V3A", 0.25)
        # the regulator's input: audio 5 V comes down through one via to the bead; from the bead to the enable
        # pin, and between the two rows of pins to the input pin and its capacitor
        V(7.75, 14.25, "+5VA")
        T(B, [(7.75, 14.25), (7.75, 16.3), (8.0, 16.55), (8.46, 16.55)], "+5VA", 0.15)
        T(B, [(8.46, 15.16), (9.3, 15.16), (9.39, 15.25), (10.16, 15.25)], "+5VA_F", 0.2)
        T(B, [(10.16, 15.25), (10.5, 15.25), (11.03, 15.78), (11.03, 16.95), (10.83, 17.15), (10.16, 17.15)], "+5VA_F", 0.15)
        T(B, [(10.65, 17.15), (10.65, 18.45), (10.73, 18.45)], "+5VA_F", 0.25)

        # ---- ground. Two vias serve the codec's left side: H1 and H2, the two places between the capacitors
        # where one fits. H1: the 3.3 V 10 uF, the right line's bleed resistor, the ADC reference's 10 uF (top),
        # the detect filter's capacitor (underneath). H2: the column of three 100 nF and the VMID capacitor
        # (top), the regulator and its input capacitor (underneath).
        V(8.7, 18.05, "GND")
        V(9.2, 18.45, "GND")
        T(F, [(7.47, 17.2), (7.47, 17.67), (7.745, 17.945), (8.595, 17.945), (8.7, 18.05)], "GND", 0.2)
        T(F, [(6.11, 17.45), (7.47, 17.45)], "GND", 0.25)
        T(F, [(6.33, 18.7), (6.33, 17.67), (6.11, 17.45)], "GND", 0.25)
        T(F, [(10.27, 16.1), (10.27, 18.04), (9.9, 18.04), (9.49, 18.45), (9.2, 18.45)], "GND", 0.25)
        T(F, [(9.38, 19.25), (9.38, 18.63), (9.2, 18.45)], "GND", 0.25)
        T(B, [(7.58, 18.2), (8.55, 18.2), (8.7, 18.05)], "GND", 0.25)
        T(B, [(10.16, 16.2), (9.4, 16.2), (9.2, 16.4), (9.2, 18.45)], "GND", 0.2)
        T(B, [(9.77, 18.45), (9.2, 18.45)], "GND", 0.25)
        ex, ey = self.centre("U8")
        T(B, [(13.03, 18.45), (13.9, 18.45), (ex, ey + 0.65)], "GND", 0.25)     # the output capacitor, to a via in the codec's centre pad
        for r in (r49, r50):                                                    # the two headphone bleed resistors
            x, y = self.pad(r, "2")
            T(B, [(x, y), (7.3, y)], "GND", 0.25)
            V(7.3, y, "GND")
        # ---- the ground contacts that can be joined. 23: a via of its own, north of the quiet lines. 1, 2 and
        # 3: one via between them, then on along the top face into the left line's bleed resistor.
        T(F, [J(23), (4.0, 14.75), (4.25, 14.5)], "GND", 0.2)
        V(4.25, 14.5, "GND")
        V(2.95, 20.35, "GND")
        T(F, [J(1), (2.6, 20.25), (2.7, 20.35), (3.85, 20.35), (4.5, 21.0), (5.09, 21.0)], "GND", 0.25)
        T(F, [J(3), (2.1, 19.75), (2.6, 20.25)], "GND", 0.25)
        T(B, [J(2), (2.6, 20.0), (2.95, 20.35)], "GND", 0.25)
        return 4          # ground contacts joined here: 1, 2, 3, 23 (and none of 4, 7, 11, 15, 19: see the README)

    def speaker_amp(self):
        """The speaker amp: the codec's two outputs to its inputs, its supply and ground, and its outputs
        through the beads to the speaker contacts. Laid out by hand like the codec's corner."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        J = lambda n: self.pad("J1", n)
        r53, r54 = self.find("R", "AMP_CP", "AMP_INP"), self.find("R", "AMP_CN", "AMP_INN")
        c72, c73, c74 = self.find("C", "SPK_IN_P", "AMP_CP"), self.find("C", "SPK_IN_N", "AMP_CN"), self.find("C", "AMP_BYP", "GND")
        c76 = self.find("C", "+5VA", "GND", "10uF#0")
        fb1, fb2 = self.find("FB", "SPK_LP", "SPK_P"), self.find("FB", "SPK_LN", "SPK_N")
        for ref, pad, x, y in ((r53, "2", 15.8, 12.7), (r53, "1", 16.82, 12.7), (r54, "2", 15.86, 13.87), (r54, "1", 15.86, 14.89),
                               (c72, "1", 16.9, 14.86), (c72, "2", 16.9, 13.9), (c73, "1", 13.89, 14.9), (c73, "2", 14.85, 14.9),
                               (c74, "1", 16.81, 11.66), (c76, "1", 10.05, 9.55), (fb1, "1", 8.16, 11.5), (fb2, "2", 6.04, 13.3),
                               ("U9", "3", 14.21, 12.72), ("U9", "6", 9.99, 12.72), ("U8", "14", 12.95, 15.45), ("U8", "15", 12.35, 16.05)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)

        # ---- the codec's two outputs. On top they are shut in by the headphone tracks, so each drops through
        # a via just north of the regulator underneath. Underneath they run east below the amp: the inverting
        # one straight into its 100 nF, the other between the two pads of the inverting line's resistor and on
        # to its own 100 nF. Then 100 nF -> 100k -> pin, each resistor against the end of its pin.
        T(F, [(12.95, 15.45), (12.95, 14.83), (12.72, 14.6)], "SPK_IN_N", 0.15)
        T(F, [(12.35, 16.05), (11.91, 16.05), (11.73, 15.87), (11.73, 14.99), (12.12, 14.6)], "SPK_IN_P", 0.15)
        V(12.72, 14.6, "SPK_IN_N")
        V(12.12, 14.6, "SPK_IN_P")
        T(B, [(12.72, 14.6), (13.3, 14.6), (13.6, 14.9), (13.89, 14.9)], "SPK_IN_N", 0.15)
        T(B, [(12.12, 14.6), (12.12, 14.35), (12.37, 14.1), (13.2, 14.1), (13.48, 14.38), (16.42, 14.38), (16.9, 14.86)], "SPK_IN_P", 0.15)
        T(B, [(14.85, 14.9), (15.86, 14.9)], "AMP_CN", 0.2)
        T(B, [(15.86, 13.87), (15.52, 13.87), (15.03, 13.38), (14.21, 13.38)], "AMP_INN", 0.15)
        T(B, [(16.9, 13.9), (16.9, 12.78), (16.82, 12.7)], "AMP_CP", 0.2)
        T(B, [(15.8, 12.72), (14.21, 12.72)], "AMP_INP", 0.15)
        T(B, [(14.21, 12.08), (15.03, 12.08), (15.21, 11.9), (16.81, 11.9)], "AMP_BYP", 0.15)

        # ---- the two VREF capacitors' ground ends (top face): the amp's input lines underneath took the places
        # their vias had, so they share one, in the only place left between those lines and the amp's last pin
        V(14.1, 13.95, "GND")
        T(F, [(14.75, 13.37), (14.68, 13.37), (14.1, 13.95)], "GND", 0.25)
        T(F, [(16.1, 12.47), (15.65, 12.47), (14.75, 13.37)], "GND", 0.25)

        # ---- supply and ground: one via each, under the amp's body beside the pin, up to the planes and to the
        # 100 uF above. The 10 uF above the amp gets its 5 V via too.
        V(11.25, 12.08, "GND")
        T(B, [(9.99, 12.08), (11.25, 12.08)], "GND", 0.3)
        V(11.55, 12.6, "+5VA")
        T(B, [(9.99, 12.72), (11.43, 12.72), (11.55, 12.6)], "+5VA", 0.3)
        V(9.7, 10.55, "+5VA")
        T(B, [(10.05, 9.55), (9.7, 9.9), (9.7, 10.55)], "+5VA", 0.3)

        # ---- the outputs: amp -> bead -> contacts, as a close pair underneath. The contacts on the top face
        # join theirs through one via each, just behind the connector.
        T(B, [(9.99, 11.42), (8.16, 11.42)], "SPK_LP", 0.4)
        T(B, [(9.99, 13.38), (8.16, 13.38)], "SPK_LN", 0.4)
        T(B, [J(34), (6.04, 12.0)], "SPK_P", 0.3)
        T(B, [J(32), (5.0, 12.5), (5.4, 12.9), (6.04, 12.9)], "SPK_N", 0.3)
        V(3.0, 12.0, "SPK_P")
        V(3.6, 12.5, "SPK_N")
        T(F, [J(35), (2.1, 11.75), (2.35, 12.0), (3.0, 12.0)], "SPK_P", 0.2)     # 0.2 mm: the contacts are half a millimetre apart
        T(F, [J(33), (2.1, 12.25), (2.35, 12.5), (3.6, 12.5)], "SPK_N", 0.2)

    def converter_3v3(self):
        """The 3.3 V converter (TLV62569, SOT-23-5: 1 enable, 2 ground, 3 switch, 4 input, 5 feedback).

        Top face, in a line down the card: 5 V capacitor, chip, coil, output capacitors. The chip is turned so
        that its switch pin is 0.6 mm from the coil. Input: capacitor straight down into the input pin. Ground:
        from the ground pin under the chip's body, out between the input and feedback pins, to the capacitor's
        ground end, with one via under the body. Output: coil to both 22 uF capacitors in wide copper.
        Underneath: the feedback divider beside the feedback pin's via; the output voltage is sensed at the
        output capacitor, by its own track; the enable pull-up beside the enable pin's via."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        cin = self.find("C", "+5V", "GND", "U6")
        r58, r57, c82, r56 = self.find("R", "BUCK_FB", "GND"), self.find("R", "BUCK_FB", "+3V3"), self.find("C", "BUCK_FB", "+3V3"), self.find("R", "+5V", "BUCK_EN")
        for ref, pad, x, y in (("U6", "1", 66.05, 9.02), ("U6", "2", 67.0, 9.02), ("U6", "3", 67.95, 9.02), ("U6", "4", 67.95, 6.74),
                               ("U6", "5", 66.05, 6.74), (cin, "1", 67.95, 4.75), (cin, "2", 66.05, 4.75), ("L3", "1", 67.0, 10.93),
                               ("L3", "2", 67.0, 13.08), (r58, "1", 65.35, 6.11), (r57, "1", 64.75, 7.1), (c82, "1", 64.72, 8.15),
                               (r56, "1", 67.62, 8.7), (r56, "2", 66.6, 8.7)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        c81 = [r for r, p in self.c.parts.items() if r[0] == "C" and set(p["pins"].values()) == {"+3V3", "GND"} and p["near"] == ("L3", 2)]
        # input, switch, output
        T(F, [(67.95, 4.75), (67.95, 6.74)], "+5V", 0.5)
        T(F, [(67.95, 9.02), (67.95, 10.93)], "BUCK_SW", 0.5)
        for ref in c81:
            x, y = self.pad(ref, "1")
            if x < 65.5:                                                   # the one beside the coil
                T(F, [(67.0, 13.15), (x, 13.15)], "+3V3", 0.8)
            else:                                                          # the one below it
                T(F, [(66.05, 13.2), (66.05, y)], "+3V3", 0.8)
        # ground: under the body, out between pins 4 and 5, to the input capacitor; one via under the body
        T(F, [(67.0, 9.02), (67.0, 6.1), (66.4, 5.5), (66.05, 5.15), (66.05, 4.75)], "GND", 0.4)
        V(67.0, 7.9, "GND")
        # 5 V to the plane right at the input pin, and to the enable pull-up underneath
        T(F, [(67.95, 6.74), (68.34, 6.74), (68.6, 7.0)], "+5V", 0.3)
        V(68.6, 7.0, "+5V")
        T(B, [(67.62, 8.7), (68.6, 7.72), (68.6, 7.0)], "+5V", 0.2)
        T(F, [(66.05, 9.02), (66.05, 8.0)], "BUCK_EN", 0.15)
        V(66.05, 8.0, "BUCK_EN")
        T(B, [(66.05, 8.0), (66.6, 8.55), (66.6, 8.7)], "BUCK_EN", 0.15)
        # feedback: pin, via, divider. Kept short and on the far side of the chip from the coil
        T(F, [(66.05, 6.74), (65.69, 7.1), (65.35, 7.1)], "BUCK_FB", 0.15)
        V(65.35, 7.1, "BUCK_FB")
        T(B, [(65.35, 7.1), (65.35, 6.11)], "BUCK_FB", 0.15)
        T(B, [(65.35, 7.1), (64.75, 7.1)], "BUCK_FB", 0.15)
        T(B, [(65.35, 7.1), (64.72, 7.73), (64.72, 8.15)], "BUCK_FB", 0.15)
        # the divider's top end senses the output at the output capacitor, not on the way
        sx, sy = self.pad(r57, "2")
        cx, cy = self.pad(c82, "2")
        T(B, [(sx, sy), (63.5, sy + (sx - 63.5)), (63.5, 13.2)], "+3V3", 0.15)
        T(B, [(cx, cy), (63.5, cy + (cx - 63.5))], "+3V3", 0.15)
        V(63.5, 13.2, "+3V3")
        T(F, [(63.5, 13.2), (64.6, 13.2)], "+3V3", 0.3)

    def converter_p4(self):
        """The P4's 1.1 V converter (TLV62569 again: 1 enable, 2 ground, 3 switch, 4 input, 5 feedback).

        Top face: chip, coil, 22 uF, in a line under the card's top edge; the switch pin is 0.65 mm from the
        coil. Input and ground each drop through a via beside the pin to the 10 uF capacitors underneath.
        Feedback and enable both have to get under the link's four lanes, which pass just below the chip on
        top: each drops through a via in the 0.67 mm between its pin and the first lane. Underneath, the
        feedback divider stands at the feedback via. Feedback and enable then go on to the P4's own two pins,
        side by side between two capacitors, enable on the left where its pin is, so they do not cross.
        The output is sensed on the 1.1 V island beside the divider."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        r27, r28, c50 = self.find("R", "P4_VDD_HP", "P4_FB_DCDC"), self.find("R", "P4_FB_DCDC", "GND"), self.find("C", "P4_VDD_HP", "P4_FB_DCDC")
        cin, c29 = self.find("C", "+3V3", "GND", "U5"), None
        for ref, pad, x, y in (("U5", "1", 40.74, 3.25), ("U5", "2", 40.74, 2.3), ("U5", "3", 40.74, 1.35), ("U5", "4", 38.46, 1.35),
                               ("U5", "5", 38.46, 3.25), ("L2", "1", 42.68, 2.3), ("L2", "2", 44.82, 2.3), (cin, "1", 38.46, 2.72),
                               (r27, "2", 38.4, 3.95), (r27, "1", 38.4, 4.97), (c50, "2", 39.5, 3.98), (c50, "1", 39.5, 4.94),
                               (r28, "1", 38.24, 6.0)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        cout = [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("L2", 2) and self.where[r][3] == "F"][0]
        ox, oy = self.pad(cout, "1")
        # switch and output
        T(F, [(40.74, 1.35), (42.68, 1.35)], "P4_DCDC_SW", 0.3)
        T(F, [(44.82, 2.3), (ox, 2.3)], "P4_VDD_HP", 0.8)
        # input: pin, via, the capacitor underneath
        T(F, [(38.46, 1.35), (37.8, 1.35), (37.45, 1.7), (37.45, 2.4)], "+3V3", 0.3)
        V(37.45, 2.4, "+3V3")
        T(B, [(37.45, 2.4), (37.77, 2.72), (38.46, 2.72)], "+3V3", 0.4)
        # ground: pin, via under the chip's body, the capacitors' ground ends underneath
        T(F, [(40.74, 2.3), (40.15, 2.3), (39.6, 1.75)], "GND", 0.3)
        V(39.6, 1.75, "GND")
        T(B, [(39.6, 1.75), (40.23, 1.12), (40.5, 1.12)], "GND", 0.4)
        # feedback: pin, via, divider; then on to the P4's feedback pin
        T(F, [(38.46, 3.25), (38.95, 3.74), (38.95, 3.89)], "P4_FB_DCDC", 0.15)
        V(38.95, 3.89, "P4_FB_DCDC")
        T(B, [(38.4, 3.89), (39.5, 3.89)], "P4_FB_DCDC", 0.15)
        T(B, [(38.4, 3.95), (37.85, 3.95), (37.85, 5.61), (38.24, 6.0)], "P4_FB_DCDC", 0.15)
        T(B, [(39.5, 3.89), (39.5, 3.6), (39.75, 3.35), (40.38, 3.35), (40.6, 3.57), (40.6, 5.2), (40.95, 5.55), (41.55, 5.55)], "P4_FB_DCDC", 0.15)
        # enable: pin, via, down beside feedback to the P4's enable pin
        T(F, [(40.74, 3.25), (40.46, 3.25), (40.16, 3.55), (40.16, 3.89)], "P4_EN_DCDC", 0.15)
        V(40.16, 3.89, "P4_EN_DCDC")
        T(B, [(40.16, 3.89), (40.16, 5.36), (40.88, 6.08), (40.88, 6.35)], "P4_EN_DCDC", 0.15)
        # the divider's top end, and the 22 pF across it, sense the output on the 1.1 V island right here
        T(B, [(38.4, 4.95), (39.5, 4.95)], "P4_VDD_HP", 0.2)
        T(B, [(39.5, 4.94), (39.5, 5.2), (40.2, 5.9), (40.2, 6.2)], "P4_VDD_HP", 0.2)
        V(40.2, 6.2, "P4_VDD_HP")
        # three joins the via finder cannot make, because each via has to touch a pad of its own net:
        # the divider's ground end; the ground ends of the three capacitors in the row above the P4, through one
        # via between two of them; and the second 10 uF's supply end, along to the first one's
        gx, gy = self.pad(r28, "2")
        T(B, [(gx, gy), (gx, 6.52)], "GND", 0.25)
        V(gx, 6.52, "GND")
        T(B, [(41.1, 3.87), (43.1, 3.87)], "GND", 0.25)
        V(42.6, 3.82, "GND")
        T(B, [(40.5, 2.67), (42.1, 2.67)], "+3V3", 0.4)

    def no_fill(self, layer, pts, name):
        """An area on one layer where the planes are not filled in."""
        z = pcbnew.ZONE(self.board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        for off in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
            off(False)
        z.SetLayer(layer)
        z.SetZoneName(name)
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(MM(OX + x), MM(OY + y))
        self.board.Add(z)

    def rp_regulator(self):
        """The RP2350's own regulator, copied from Raspberry Pi's reference board (RP2350A minimal design, R4;
        the datasheet, 6.3.8, says to follow it as closely as possible and gives the rules quoted below).

        Top face, all of it, as on theirs:
          input capacitor straight above the input and power-ground pins, 0.45 mm from them;
          the switch pin's track up between the two pads of the input capacitor and of the output capacitor
          above it, then across to the coil's right-hand pad;
          the coil's marked, left-hand pad down into the output capacitor;
          power ground: pin, input capacitor, output capacitor, and from there to the ground plane through two
          vias side by side and nowhere else ("only connect to main GND at one point");
          feedback from the pin up the left of the capacitors to the output copper ("fed from the output");
          the analogue supply through its 33 ohm and 4.7 uF, with a ground via of its own ("don't share").
        Layer 2 has no copper under the switch track and the coil's switch pad ("cut away any copper immediately
        underneath"), which their two-layer board does not need.

        The 1.1 V then goes where theirs goes: two vias, a wide track underneath to a via inside the chip's pad
        rows, and a ring on the top face round the centre pad, which the chip's three 1.1 V pins tap."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        cin, cout = self.find("C", "+3V3", "GND", "4.7uF#0"), self.find("C", "RP_1V1", "GND", ("U1", 50))
        cf, rf = self.find("C", "RP_VREG_AVDD", "GND"), self.find("R", "+3V3", "RP_VREG_AVDD")
        c10 = [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U1", 39) and "RP_1V1" in p["pins"].values()][0]
        for ref, pad, x, y in ((cin, "1", 27.52, 5.67), (cin, "2", 28.48, 5.67), (cout, "1", 27.52, 4.7), (cout, "2", 28.48, 4.7),
                               ("L1", "1", 27.3, 3.1), ("L1", "2", 28.7, 3.1), (cf, "1", 30.2, 4.74), (cf, "2", 30.2, 5.7),
                               (rf, "1", 30.2, 2.81), (rf, "2", 30.2, 3.83), ("U1", "46", 28.8, 6.85), ("U1", "50", 27.2, 6.85),
                               ("U1", "39", 29.45, 9.9), ("U1", "6", 22.55, 9.5), ("U1", "23", 26.0, 13.75), (c10, "1", 28.18, 9.25)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # input: pin 49 to the capacitor; its 3.3 V comes along inside the pad row from the via pins 44 and 45 share
        T(F, [(27.6, 6.85), (27.6, 5.67), (27.52, 5.67)], "+3V3", 0.2)
        T(F, [(27.6, 6.85), (27.6, 7.5), (27.7, 7.6), (28.62, 7.6), (28.72, 7.7)], "+3V3", 0.2)
        # the switch node: narrow between the capacitors' pads, then across into the coil
        T(F, [(28.0, 6.85), (28.0, 4.2)], "RP_VREG_LX", 0.18)
        T(F, [(28.0, 4.2), (28.6, 3.6)], "RP_VREG_LX", 0.3)
        self.no_fill(pcbnew.In1_Cu, [(27.8, 6.5), (27.8, 4.0), (28.25, 3.55), (28.25, 2.15), (29.15, 2.15), (29.15, 4.05),
                                     (28.7, 4.5), (28.2, 4.5), (28.2, 6.5)], "under the RP2350 regulator's switch node")
        # power ground: pin 47, both capacitors, two vias
        T(F, [(28.4, 6.85), (28.4, 5.67), (28.48, 5.67)], "GND", 0.2)
        T(F, [(28.48, 5.67), (28.48, 4.7)], "GND", 0.4)
        for y in (5.4, 4.8):
            T(F, [(28.48, y), (29.1, y)], "GND", 0.4)
            V(29.1, y, "GND")
        # output: coil to output capacitor, and the two vias that carry 1.1 V away
        T(F, [(27.45, 3.1), (27.45, 4.7)], "RP_1V1", 0.4)
        T(F, [(26.67, 4.7), (27.52, 4.7)], "RP_1V1", 0.3)
        T(F, [(26.67, 5.1), (26.67, 4.5)], "RP_1V1", 0.4)
        V(26.67, 4.5, "RP_1V1")
        V(26.67, 5.1, "RP_1V1")
        # feedback, from the output copper beside the output capacitor
        T(F, [(27.2, 6.85), (27.2, 6.3), (26.925, 6.025), (26.925, 4.7)], "RP_1V1", 0.15)
        # the analogue supply: 3.3 V -> 33 ohm -> 4.7 uF -> pin 46; the capacitor's own ground via
        T(F, [(28.8, 6.85), (28.8, 6.7), (29.64, 5.86), (29.64, 5.3), (30.2, 4.74), (30.2, 3.83)], "RP_VREG_AVDD", 0.15)
        T(F, [(30.2, 5.7), (30.2, 6.1), (29.85, 6.45)], "GND", 0.4)
        V(29.85, 6.45, "GND")
        # 1.1 V to the chip: underneath to a via inside the pad rows, a ring round the centre pad, the three pins
        T(B, [(26.67, 4.5), (26.67, 5.3), (26.6, 5.37), (26.6, 8.25)], "RP_1V1", 0.3)
        V(26.6, 8.25, "RP_1V1")
        T(F, [(26.6, 8.25), (26.6, 8.2)], "RP_1V1", 0.3)
        T(F, [(23.9, 8.2), (28.1, 8.2), (28.1, 12.4), (24.2, 12.4), (23.9, 12.1), (23.9, 8.2)], "RP_1V1", 0.3)
        T(F, [(23.28, 9.5), (23.9, 9.5)], "RP_1V1", 0.2)                      # pin 6's via
        T(F, [(26.0, 13.02), (26.0, 12.4)], "RP_1V1", 0.2)                    # pin 23's via
        T(F, [(29.45, 9.9), (29.05, 9.9), (28.95, 9.8), (28.1, 9.8)], "RP_1V1", 0.15)     # pin 39
        V(28.1, 8.65, "RP_1V1")                                               # ... and its capacitor underneath
        T(B, [(28.1, 8.65), (28.1, 9.17), (28.18, 9.25)], "RP_1V1", 0.25)
        # The ring took the places of three ground vias underneath. Those three capacitors' ground ends go to
        # the ground area under the chip by a track instead: pin 1's and pins 44/45's straight in, the flash's
        # by way of pin 1's (drawn with the flash)
        T(B, [(24.78, 7.5), (24.78, 8.9)], "GND", 0.25)
        T(B, [(27.22, 7.7), (27.22, 9.25)], "GND", 0.25)

    def rp_flash(self):
        """The RP2350's flash: six lines, its supply, its chip-select pull-up and the BOOT resistor.

        The flash stands up and to the left of the chip's flash pins, which are the left six of its top row.
        The three lines for the flash's right-hand pads (data 0, clock, data 3) go straight up from the chip's
        pins, each as far as its pad. The three for its left-hand pads (data 2, data 1, chip select) go left
        under the flash, round its lower left corner inside the screen bus's diagonal, and up its left side.
        They are 0.12 mm wide there: three ordinary tracks do not fit between the bus and the flash's ground pad.
        Chip select drops through one via to its pull-up and to the BOOT resistor underneath.
        Supply: one via to the 3.3 V layer below the lanes, then 3.3 mm up the top face to the supply pad. The
        first 100 nF is underneath by that via's neighbour, not at the pad: lanes run under the flash, so nothing
        nearer the pad can take a via. A second 100 nF stands at the pad itself, on the top face, and needs no
        via (see below)."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        r2, r3 = self.find("R", "+3V3", "RP_QSPI_SS"), self.find("R", "BOOT", "RP_QSPI_SS")
        c15 = self.find("C", "+3V3", "GND", ("U2", 8))
        c85 = self.find("C", "+3V3", "GND", ("U2", 9))          # the second 100 nF, at the flash
        c1 = [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U1", 1)][0]
        for ref, pad, x, y in (("U2", "1", 18.4, 1.3), ("U2", "2", 18.4, 2.56), ("U2", "3", 18.4, 3.83), ("U2", "5", 23.8, 5.11),
                               ("U2", "6", 23.8, 3.83), ("U2", "7", 23.8, 2.56), ("U2", "8", 23.8, 1.3), ("U1", "60", 23.2, 6.85),
                               ("U1", "55", 25.2, 6.85), (r2, "2", 22.74, 6.5), (r2, "1", 23.76, 6.5), (c15, "1", 25.78, 6.5),
                               (c15, "2", 24.82, 6.5), (r3, "2", 21.6, 6.34), (c1, "1", 23.82, 7.5), (c1, "2", 24.78, 7.5),
                               (c85, "1", 25.02, 1.10), (c85, "2", 25.02, 2.06)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # the flash's right-hand pads: straight up from the chip
        T(F, [(24.4, 6.85), (24.4, 5.11), (23.8, 5.11)], "RP_QSPI_SD0", 0.15)
        T(F, [(24.8, 6.85), (24.8, 3.83), (23.8, 3.83)], "RP_QSPI_SCLK", 0.15)
        T(F, [(25.2, 6.85), (25.2, 2.56), (23.8, 2.56)], "RP_QSPI_SD3", 0.15)
        # its left-hand pads: left under the flash, round the corner, up
        T(F, [(24.0, 6.85), (24.0, 5.9), (23.85, 5.75), (17.93, 5.75), (17.7, 5.52), (17.7, 3.83), (18.4, 3.83)], "RP_QSPI_SD2", 0.12)
        T(F, [(23.6, 6.85), (23.6, 6.15), (23.45, 6.0), (17.85, 6.0), (17.45, 5.6), (17.45, 2.56), (18.4, 2.56)], "RP_QSPI_SD1", 0.12)
        T(F, [(23.2, 6.85), (23.2, 6.4), (23.05, 6.25), (17.77, 6.25), (17.2, 5.68), (17.2, 1.3), (18.4, 1.3)], "RP_QSPI_SS", 0.12)
        # chip select: one via, to the pull-up and the BOOT resistor
        T(F, [(22.2, 6.25), (22.2, 6.6)], "RP_QSPI_SS", 0.15)
        V(22.2, 6.6, "RP_QSPI_SS")
        T(B, [(22.2, 6.6), (21.94, 6.34), (21.6, 6.34)], "RP_QSPI_SS", 0.15)
        T(B, [(22.2, 6.6), (22.3, 6.5), (22.74, 6.5)], "RP_QSPI_SS", 0.15)
        T(B, [(23.78, 6.5), (23.78, 7.5)], "+3V3", 0.2)                        # the pull-up's supply end, to pin 1's capacitor
        # supply
        V(25.8, 4.3, "+3V3")
        T(F, [(25.8, 4.3), (25.8, 1.6), (25.5, 1.3), (25.02, 1.3), (23.8, 1.3)], "+3V3", 0.2)
        # The second 100 nF, at the flash (added 2026-11-30). It stands on that supply track, 0.5 mm clear of the
        # flash's outline, and needs no via: its supply end sits on the track 0.9 mm from the flash's supply pad,
        # and its ground end runs back under the flash's edge, between pads 8 and 7, into the ground paddle.
        box = self.box("U2")
        assert box[2] <= 24.5, "the flash's outline now reaches x = %.2f" % box[2]
        assert self.c.parts[c85]["pins"]["1"] == "+3V3"
        T(F, [(25.02, 1.3), (25.02, 1.10)], "+3V3", 0.2)
        T(F, [(22.6, 1.92), (24.6, 1.92), (24.74, 2.06), (25.02, 2.06)], "GND", 0.25)
        T(B, [(25.8, 6.5), (25.8, 7.58)], "+3V3", 0.25)                        # the 100 nF: to the via of pins 53 and 54,
        T(B, [(24.8, 6.5), (24.8, 7.5)], "GND", 0.25)                          # and to pin 1's capacitor's ground end

    def p4_flash(self):
        """The P4's flash: six lines on the top face, and its supply underneath.

        The flash stands to the right of the P4, pads 1 to 4 along its bottom edge and 5 to 8 along its top.
        Chip select, data out and write-protect go to the bottom pads: chip select straight in, the other two
        through the 0.62 mm slot between the flash's ground pad and its pad row (0.12 mm wide there: two
        ordinary tracks do not fit). Hold, clock and data in go to the top pads: up the left of the flash and
        along above it, each dropping into its pad. That order is the only one in which none crosses another.
        Supply: the P4 makes the flash's supply itself, at pin 71 on its top edge, and takes it back in at
        pin 30 by the flash pins. One 0.3 mm track underneath joins the two, between the rows of ground vias
        under the chip. From pin 30's via it runs on underneath to the flash: up to its 100 nF and through one
        via to the supply pad, down to chip select's pull-up."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        c51 = self.find("C", "P4_VDDO_FLASH", "GND", "U4")
        r29 = self.find("R", "P4_VDDO_FLASH", "P4_FLASH_CS")
        near = lambda pin, value: [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U3", pin)
                                   and p["value"] == value and "P4_VDDO_FLASH" in p["pins"].values()][0]
        c38, c39 = near(71, "1uF"), near(30, "1uF")
        c44 = [r for r, p in self.c.parts.items() if r[0] == "C" and "P4_VDDO_PSRAM" in p["pins"].values()
               and abs(self.pad(r, "1")[0] - 46.0) < 0.3 and abs(self.pad(r, "1")[1] - 7.37) < 0.3][0]   # the one beside the track
        for ref, pad, x, y in (("U3", "27", 51.375, 15.375), ("U3", "28", 51.375, 15.025), ("U3", "29", 51.375, 14.675),
                               ("U3", "30", 51.375, 14.325), ("U3", "31", 51.375, 13.975), ("U3", "32", 51.375, 13.625),
                               ("U3", "33", 51.375, 13.275), ("U4", "1", 54.9, 17.1), ("U4", "2", 56.16, 17.1),
                               ("U4", "3", 57.44, 17.1), ("U4", "5", 58.71, 11.7), ("U4", "6", 57.44, 11.7),
                               ("U4", "7", 56.16, 11.7), ("U4", "8", 54.9, 11.7), (c51, "1", 54.415, 11.7),
                               (c51, "2", 55.385, 11.7), (r29, "1", 54.385, 17.1), (r29, "2", 55.405, 17.1),
                               (c38, "1", 44.6, 7.37), (c39, "1", 50.13, 13.3), (c44, "1", 46.0, 7.37)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # the top pads: up the left of the flash, along above it, down into each pad
        T(F, [(51.375, 13.275), (52.1, 13.275), (52.3, 13.075), (52.3, 10.65), (52.5, 10.45), (58.51, 10.45), (58.71, 10.65), (58.71, 11.7)], "P4_FLASH_D", 0.15)
        T(F, [(51.375, 13.625), (52.4, 13.625), (52.6, 13.425), (52.6, 10.95), (52.8, 10.75), (57.24, 10.75), (57.44, 10.95), (57.44, 11.7)], "P4_FLASH_CK", 0.15)
        T(F, [(51.375, 13.975), (52.7, 13.975), (52.9, 13.775), (52.9, 11.25), (53.1, 11.05), (55.96, 11.05), (56.16, 11.25), (56.16, 11.7)], "P4_FLASH_HOLD", 0.15)
        # the bottom pads: two through the slot under the ground pad, chip select straight in
        T(F, [(51.375, 14.675), (52.685, 14.675), (54.3, 16.29), (57.3, 16.29), (57.44, 16.43), (57.44, 17.1)], "P4_FLASH_WP", 0.12)
        T(F, [(51.375, 15.025), (52.635, 15.025), (54.14, 16.53), (56.02, 16.53), (56.16, 16.67), (56.16, 17.1)], "P4_FLASH_Q", 0.12)
        T(F, [(51.375, 15.375), (52.535, 15.375), (54.26, 17.1), (54.9, 17.1), (54.9, 17.55), (55.2, 17.85), (55.53, 17.85)], "P4_FLASH_CS", 0.15)
        V(55.53, 17.85, "P4_FLASH_CS")                                         # chip select, down to its pull-up
        T(B, [(55.53, 17.85), (55.4, 17.72), (55.4, 17.1)], "P4_FLASH_CS", 0.15)
        # supply: pin 71 (where the P4 makes it) to pin 30 (where it takes it in), under the chip
        T(B, [(44.6, 7.37), (45.07, 7.37), (45.3, 7.6), (45.3, 9.6), (45.7, 10.0), (49.73, 10.0), (50.13, 10.4), (50.13, 13.3)], "P4_VDDO_FLASH", 0.3)
        # and on to the flash: its 100 nF and supply pad above, the pull-up below
        T(B, [(50.65, 14.325), (54.4, 14.325)], "P4_VDDO_FLASH", 0.3)
        T(B, [(53.8, 11.7), (54.4, 11.7), (54.4, 14.325), (54.4, 17.1)], "P4_VDDO_FLASH", 0.3)
        V(53.8, 11.7, "P4_VDDO_FLASH")
        T(F, [(53.8, 11.7), (54.9, 11.7)], "P4_VDDO_FLASH", 0.25)
        # the 100 nF's ground end: one via in the slot above the flash's ground pad, and on into that pad
        T(B, [(55.39, 11.7), (55.39, 12.25), (55.53, 12.39)], "GND", 0.25)
        V(55.53, 12.39, "GND")
        T(F, [(55.53, 12.39), (55.53, 13.1)], "GND", 0.25)

    def p4_supplies(self):
        """The P4's last supply pins: its memory supply (pins 59, 67, 72) and two 1.1 V pins (54 and 91).

        Memory supply. The P4 makes it at pin 72 (1 uF beside it, already drawn) and takes it in at 59 and 67.
        Pin 59: up to a via just above the pin row, and underneath to its two capacitors. Pin 67: a second
        track, up to a via between the two boot resistors. Underneath, two tracks leave pin 72's capacitor:
        one between the pads of the first boot resistor to pin 67's via, one above both boot resistors to
        pin 59's capacitors (0.15 mm: it has 0.39 mm between the resistors' pads and two vias).
        Pin 54 (1.1 V through a 0R): up to a via, underneath to its 100 nF and the 0R. The 0R was turned so
        that its 1.1 V end has room for a via down to the 1.1 V layer.
        Pin 91 (1.1 V): signals leave on both sides of it, so no via fits outside the chip. Its via is inside
        the pad row, by its 100 nF, and the 1.1 V area on layer 3 now reaches in to it (see ISLANDS)."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        M = "P4_VDDO_PSRAM"
        cap = lambda pin, value, net: [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U3", pin)
                                       and p["value"] == value and net in p["pins"].values()][0]
        c41, c42, c43 = cap(72, "1uF", M), cap(59, "1uF", M), cap(59, "100nF", M)
        c37, c36 = cap(54, "100nF", "P4_VDD_HP1"), cap(91, "100nF", "P4_VDD_HP")
        r26 = self.find("R", "P4_VDD_HP", "P4_VDD_HP1")
        r33, r34 = self.find("R", "+3V3", "P4_BOOT"), self.find("R", "+3V3", "P4_STRAP36")
        for ref, pad, x, y in (("U3", "59", 48.775, 6.125), ("U3", "67", 45.975, 6.125), ("U3", "72", 44.225, 6.125),
                               ("U3", "54", 50.525, 6.125), ("U3", "91", 41.625, 10.825), (c41, "1", 44.1, 4.83), (c41, "2", 44.1, 3.87),
                               (c42, "1", 47.8, 4.83), (c43, "1", 48.8, 4.83), (c37, "1", 50.5, 4.83), (c36, "1", 42.87, 10.83),
                               (r26, "1", 51.525, 4.215), (r26, "2", 51.525, 5.235), (r34, "1", 45.3, 4.69),
                               (r34, "2", 45.3, 5.71), (r33, "1", 46.6, 4.69), (r33, "2", 46.6, 5.71)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # memory supply, pin 59: a via above the pin row, then its two capacitors
        T(F, [(48.775, 6.125), (48.775, 5.65), (48.98, 5.4)], M, 0.2)
        V(48.98, 5.4, M)
        T(B, [(48.98, 5.4), (48.8, 4.83), (47.8, 4.83)], M, 0.25)
        # pin 67: a via between the two boot resistors
        T(F, [(45.975, 6.125), (45.975, 5.5), (45.88, 5.2)], M, 0.2)
        V(45.88, 5.2, M)
        # from pin 72's capacitor: to pin 67's via, and to pin 59's capacitors
        T(B, [(44.225, 5.5), (44.525, 5.2), (45.88, 5.2)], M, 0.2)
        T(B, [(44.1, 4.83), (44.71, 4.22), (47.2, 4.22), (47.58, 4.6), (47.8, 4.83)], M, 0.15)
        # that track passes 0.12 mm below the ground via of pin 72's capacitor, nearer than the via finder allows
        # itself, so the via is put here by hand, where the finder had it
        T(B, [(44.1, 3.87), (44.68, 3.87), (44.75, 3.8)], "GND", 0.25)
        V(44.75, 3.8, "GND")
        # pin 54: via, its 100 nF, the 0R; and the 0R's other end down to the 1.1 V layer
        T(F, [(50.525, 6.125), (50.525, 5.7), (50.45, 5.45)], "P4_VDD_HP1", 0.2)
        V(50.45, 5.45, "P4_VDD_HP1")
        T(B, [(50.45, 5.45), (50.5, 4.83)], "P4_VDD_HP1", 0.25)
        T(B, [(50.45, 5.45), (51.31, 5.45), (51.525, 5.235)], "P4_VDD_HP1", 0.25)
        T(B, [(51.525, 4.215), (52.085, 4.215), (52.25, 4.05)], "P4_VDD_HP", 0.25)
        V(52.25, 4.05, "P4_VDD_HP")
        # pin 91: inward to a via over the 1.1 V tab, and underneath to its 100 nF
        T(F, [(41.625, 10.825), (42.3, 10.825)], "P4_VDD_HP", 0.2)
        V(42.3, 10.825, "P4_VDD_HP")
        T(B, [(42.3, 10.825), (42.87, 10.825)], "P4_VDD_HP", 0.25)

    def p4_crystal(self):
        """The P4's 40 MHz crystal. Top face, no vias on the two clock lines.

        Espressif's rules (ESP32-P4 hardware design guidelines, PCB layout, "Crystal"): the crystal at least
        4.5 mm from the clock pins; no vias on the clock lines; the series parts by the chip; the two capacitors
        on the two sides of the crystal with their ground ends near the crystal's ground pads; nothing routed
        under the crystal.
        Pin 100 (in) runs straight to its 0R. Pin 99 (out) steps up over that 0R's pad to reach its own.
        Out: from its 0R down-left and along above the crystal to its 22 pF, and from there down into the
        crystal's top left pad. In: from its 0R down the crystal's right-hand side to the bottom right pad;
        its 22 pF hangs below that pad. Each 22 pF's ground end runs straight into a ground pad of the
        crystal. Two ground vias: beside the top right pad, and beside the lower capacitor."""
        F = pcbnew.F_Cu
        T, V = self.track, self.via
        r31, r30 = self.find("R", "P4_XTAL_XO", "P4_XTAL_N"), self.find("R", "P4_XTAL_XI", "P4_XTAL_P")
        c53, c52 = self.find("C", "P4_XTAL_XO", "GND"), self.find("C", "P4_XTAL_XI", "GND")
        for ref, pad, x, y in (("U3", "99", 41.625, 13.625), ("U3", "100", 41.625, 13.975), (r31, "2", 38.625, 13.715),
                               (r31, "1", 38.625, 14.735), (r30, "2", 39.625, 13.99), (r30, "1", 39.625, 15.01),
                               ("Y2", "3", 35.2, 17.3), ("Y2", "2", 36.9, 17.3), ("Y2", "1", 36.9, 19.5), ("Y2", "4", 35.2, 19.5),
                               (c53, "1", 35.57, 15.7), (c53, "2", 36.53, 15.7), (c52, "1", 36.53, 21.1), (c52, "2", 35.57, 21.1)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # Espressif's gap, measured here from the copper of the two clock pins to the nearest of the crystal's pads
        def rect(ref, num):
            r = [q for q in self.fp[ref].Pads() if q.GetNumber() == num][0].GetBoundingBox()
            return [pcbnew.ToMM(v) for v in (r.GetLeft(), r.GetTop(), r.GetRight(), r.GetBottom())]
        def apart(a, b):
            dx, dy = max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0)
            return (dx * dx + dy * dy) ** 0.5
        gap = min(apart(rect("U3", n), rect("Y2", m)) for n in ("99", "100") for m in "1234")
        assert gap >= 4.5, "the crystal is %.2f mm from the clock pins; Espressif ask for 4.5" % gap
        print("P4 crystal: drawn; %.2f mm from the clock pins" % gap)
        # chip to the two 0R links
        T(F, [(41.625, 13.975), (39.625, 13.975)], "P4_XTAL_P", 0.15)
        T(F, [(41.625, 13.625), (40.45, 13.625), (40.2, 13.375), (39.1, 13.375), (38.76, 13.715), (38.625, 13.715)], "P4_XTAL_N", 0.15)
        # out: along above the crystal to its 22 pF, then down into the top left pad
        T(F, [(38.625, 14.735), (38.26, 15.1), (35.87, 15.1), (35.57, 15.4), (35.57, 15.7)], "P4_XTAL_XO", 0.15)
        T(F, [(35.57, 15.7), (35.57, 16.9)], "P4_XTAL_XO", 0.2)
        # in: down the right-hand side to the bottom right pad; its 22 pF below
        T(F, [(39.625, 15.01), (39.625, 15.3), (38.55, 16.375), (38.55, 19.1), (38.15, 19.5), (36.9, 19.5)], "P4_XTAL_XI", 0.15)
        T(F, [(36.53, 19.9), (36.53, 21.1)], "P4_XTAL_XI", 0.2)
        # ground: each capacitor into a ground pad of the crystal, and two vias
        T(F, [(36.53, 15.7), (36.53, 16.9)], "GND", 0.25)
        T(F, [(36.9, 17.3), (37.9, 17.3)], "GND", 0.3)
        V(37.9, 17.3, "GND")
        T(F, [(35.57, 19.9), (35.57, 21.1), (34.85, 21.1)], "GND", 0.25)
        V(34.85, 21.1, "GND")

    def p4_usb(self):
        """The P4's own USB pair, chip to its two test pads at the far end (D- TP12, D+ TP13). Full speed
        (12 Mbit/s) only: this is the port the P4 takes firmware through before the link works.

        At the chip: each pin by a short track on top to a via just outside the chip's corner, and underneath
        into its 33 ohm resistor. Then the two run side by side underneath (0.15 mm wide, 0.2 mm apart): east
        past the flash, down the card between the flash and the 3.3 V converter, and east again just above the
        test pads. Each turns down under the supply test pad above its own, and comes up through a via between
        the two rows of pads. D- is the inner line at both bends, so it reaches its pad first and nothing crosses.
        Kept 1 mm west of the edge of the 5 V area on layer 3, so from the flash on the pair has 3.3 V copper
        above it. At the chip it starts under the 1.1 V area and crosses that area's edge by the resistors.
        Also here: the 4.7 uF of the USB supply pin (51), joined underneath to that pin's via."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        r36, r37 = self.find("R", "P4_USB_DP", "P4_USB_DP_T"), self.find("R", "P4_USB_DM", "P4_USB_DM_T")
        r26 = self.find("R", "P4_VDD_HP", "P4_VDD_HP1")
        c33 = [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U3", 51) and p["value"] == "4.7uF"][0]
        tp = {p["value"]: r for r, p in self.c.parts.items() if p["group"] == "TP"}
        for ref, pad, x, y in (("U3", "52", 51.375, 6.625), ("U3", "53", 50.875, 6.125), (r36, "1", 52.475, 5.84),
                               (r36, "2", 52.475, 4.82), (r37, "1", 53.87, 5.75), (r37, "2", 54.83, 5.75),
                               (r26, "2", 51.525, 5.235), (c33, "1", 52.625, 7.0), (tp["P4 D-"], "1", 66.94, 19.5),
                               (tp["P4 D+"], "1", 69.02, 19.5), (tp["1V1 P4"], "1", 66.94, 17.4)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # chip to its resistors: a via each, just outside the chip's corner
        T(F, [(50.875, 6.125), (50.875, 5.75), (51.075, 5.55), (51.2, 5.55), (51.6, 5.95)], "P4_USB_DP", 0.15)
        V(51.6, 5.95, "P4_USB_DP")
        T(B, [(51.6, 5.95), (51.71, 5.84), (52.475, 5.84)], "P4_USB_DP", 0.15)
        T(F, [(51.375, 6.625), (52.375, 6.625), (53.25, 5.75)], "P4_USB_DM", 0.15)
        V(53.25, 5.75, "P4_USB_DM")
        T(B, [(53.25, 5.75), (53.87, 5.75)], "P4_USB_DM", 0.15)
        # the pair underneath: east, down the card, east again, and down to a via above each pad
        T(B, [(52.475, 4.82), (55.6, 4.82), (56.18, 5.4), (60.75, 5.4), (60.95, 5.6), (60.95, 16.1), (61.15, 16.3),
              (68.82, 16.3), (69.02, 16.5), (69.02, 18.45)], "P4_USB_DP_T", 0.15)
        T(B, [(54.83, 5.75), (60.4, 5.75), (60.6, 5.95), (60.6, 16.45), (60.8, 16.65), (66.74, 16.65), (66.94, 16.85),
              (66.94, 18.45)], "P4_USB_DM_T", 0.15)
        V(69.02, 18.45, "P4_USB_DP_T")
        V(66.94, 18.45, "P4_USB_DM_T")
        T(F, [(69.02, 18.45), (69.02, 19.5)], "P4_USB_DP_T", 0.2)
        T(F, [(66.94, 18.45), (66.94, 19.5)], "P4_USB_DM_T", 0.2)
        # the USB supply pin's 4.7 uF: underneath, from pin 51's via
        T(B, [(50.65, 6.97), (52.625, 6.97)], "+3V3", 0.4)

    def p4_test_pads(self):
        """Seven of the P4's test pads. Five at the far end: BOOT, READY, IO54, IO0 and EN (the P4's reset); all
        slow lines, each 26 to 43 mm long. And the serial pair, TX and RX, whose pads stand between the two
        chips (see build()): TX straight down from the via where its line comes up to the top face, RX
        straight down from its lane, which is the lowest of the link's four.

        BOOT: from its pull-up's via inside the chip's pad row, underneath: down between two capacitors, east
          under the chip in the 0.58 mm between its top row of ground vias and the flash's supply track, on
          past the flash, down the card beside the USB pair, and up through a via above its pad.
        READY: its lane is the top one of the link's four, so it alone can run on east on the top face: past
          the chip, down between the flash and the test pads, along the card's lower edge to its pad.
        IO54 (pin 98): signals shut it in on the left, so it goes inward to a via inside the pad row, then
          underneath: out past the chip's lower left corner and along the lower edge, up through a via above
          its pad.
        IO0 (pin 104, the chip's last pin on that side): straight down the top face, between the pads of the
          supervisor, and along the lower edge to its pad.
        EN: from the supervisor's output pad, along the lower edge below IO0, round the end of the pad rows."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        tp = {p["value"]: r for r, p in self.c.parts.items() if p["group"] == "TP"}
        u7 = [r for r, p in self.c.parts.items() if p["value"].startswith("APX803")][0]
        def near(net, x, y):                                    # is there a pad of this net at this place?
            for r, p in self.c.parts.items():
                for num, n in p["pins"].items():
                    if n == net:
                        px, py = self.pad(r, str(num))
                        if abs(px - x) < 0.05 and abs(py - y) < 0.05:
                            return True
            return False
        for ref, pad, x, y in (("U3", "66", 46.325, 6.125), ("U3", "60", 48.425, 6.125), ("U3", "98", 41.625, 13.275),
                               ("U3", "104", 41.625, 15.375), ("U3", "103", 41.625, 15.025), (u7, "1", 40.69, 18.175),
                               (u7, "2", 40.69, 20.08), (u7, "3", 42.56, 19.125), (tp["P4 BOOT"], "1", 60.7, 19.5),
                               (tp["READY"], "1", 71.1, 19.5), (tp["P4 IO54"], "1", 73.18, 19.5), (tp["P4 IO0"], "1", 75.26, 19.5),
                               (tp["P4 EN"], "1", 75.26, 17.4), (tp["5V"], "1", 60.7, 17.4)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        for net, x, y in (("P4_VDDO_PSRAM", 46.0, 7.37), ("+3V3", 47.75, 7.37), ("CHIP_PU", 40.75, 16.83), ("CHIP_PU", 40.74, 13.62),
                          ("+3V3", 42.87, 13.85), ("+3V3", 42.9, 17.125)):
            assert near(net, x, y), "no %s pad at (%.2f, %.2f) any more" % (net, x, y)
        # the serial pair: pads between the chips. The TX line's via and the RX lane come from link()
        pts = lambda t: [(pcbnew.ToMM(q.x) - OX, pcbnew.ToMM(q.y) - OY) for q in ((t.GetPosition(),) if t.Type() == pcbnew.PCB_VIA_T else (t.GetStart(), t.GetEnd()))]
        tx_via = any(t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "P4_U0TXD" and abs(pts(t)[0][0] - 34.0) < 0.02
                     and abs(pts(t)[0][1] - 4.85) < 0.02 for t in self.board.GetTracks())
        rx_lane = any(t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == "P4_U0RXD" and t.GetLayer() == F
                      and abs(pts(t)[0][1] - 5.05) < 0.02 and abs(pts(t)[1][1] - 5.05) < 0.02
                      and min(pts(t)[0][0], pts(t)[1][0]) < 35.7 and max(pts(t)[0][0], pts(t)[1][0]) > 35.9 for t in self.board.GetTracks())
        assert tx_via and rx_lane, "the serial pair's via or lane has moved (via %s, lane %s)" % (tx_via, rx_lane)
        for label, x, y in (("P4 TX", 33.7, 6.8), ("P4 RX", 35.78, 6.8)):
            px, py = self.pad(tp[label], "1")
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (label, px, py, x, y)
        T(F, [(34.0, 4.85), (33.7, 5.15), (33.7, 6.8)], "P4_U0TXD", 0.15)
        T(F, [(35.78, 5.05), (35.78, 6.8)], "P4_U0RXD", 0.15)
        # BOOT
        T(B, [(46.6, 6.85), (46.6, 7.8), (47.0, 8.2), (47.0, 9.36), (47.2, 9.56), (59.6, 9.56), (59.8, 9.76), (59.8, 18.25),
              (60.0, 18.45), (60.7, 18.45)], "P4_BOOT", 0.15)
        V(60.7, 18.45, "P4_BOOT")
        T(F, [(60.7, 18.45), (60.7, 19.5)], "P4_BOOT", 0.2)
        # READY
        T(F, [(48.425, 4.65), (59.4, 4.65), (59.6, 4.85), (59.6, 20.5), (59.8, 20.7), (70.9, 20.7), (71.1, 20.5), (71.1, 19.5)], "P4_READY", 0.15)
        # IO54
        T(F, [(41.625, 13.275), (42.3, 13.275)], "P4_GPIO54", 0.15)
        V(42.3, 13.275, "P4_GPIO54")
        T(B, [(42.3, 13.275), (41.65, 13.275), (41.45, 13.475), (41.45, 20.4), (41.65, 20.6), (72.98, 20.6), (73.18, 20.4),
              (73.18, 18.45)], "P4_GPIO54", 0.15)
        V(73.18, 18.45, "P4_GPIO54")
        T(F, [(73.18, 18.45), (73.18, 19.5)], "P4_GPIO54", 0.2)
        # IO0
        T(F, [(41.625, 15.375), (41.625, 20.85), (41.825, 21.05), (75.06, 21.05), (75.26, 20.85), (75.26, 19.5)], "P4_GPIO0", 0.15)
        # EN
        T(F, [(40.69, 20.08), (40.69, 21.2), (40.89, 21.4), (76.1, 21.4), (76.3, 21.2), (76.3, 17.6), (76.1, 17.4), (75.26, 17.4)], "CHIP_PU", 0.15)

    def supply_test_pads(self):
        """Two supply test pads at the far end: 5 V and the P4's 1.1 V. Each is fed from its own area on
        layer 3, nearby. (There were two more, the codec's 3.3 V and the RP2350's 1.1 V. Their supplies live at
        the other end of the card, and the pads were taken out: see circuit.py.)

        5 V: one via down to the 5 V area by the 3.3 V converter, then 9 mm on the top face to the pad.
        The P4's 1.1 V: from the via of pin 26's capacitor, which stands on the 1.1 V area's foot, underneath:
        below the flash's chip-select via and BOOT's via, along under the lower row of pads, and up through
        a via beside the pad. 17 mm. It carries no current: it is there to be measured."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        T, V = self.track, self.via
        tp = {p["value"]: r for r, p in self.c.parts.items() if p["group"] == "TP"}
        r29 = self.find("R", "P4_VDDO_FLASH", "P4_FLASH_CS")
        for ref, pad, x, y in ((tp["5V"], "1", 60.7, 17.4), (tp["1V1 P4"], "1", 66.94, 17.4), (tp["P4 BOOT"], "1", 60.7, 19.5),
                               (r29, "1", 54.385, 17.1)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        c34 = [r for r, p in self.c.parts.items() if r[0] == "C" and p["near"] == ("U3", 26) and "P4_VDD_HP" in p["pins"].values()][0]
        px, py = self.pad(c34, "1")
        assert abs(px - 50.7) < 0.04 and abs(py - 17.17) < 0.04, "%s.1 is at (%.2f, %.2f), not (50.70, 17.17)" % (c34, px, py)
        # 5 V
        V(62.7, 9.3, "+5V")
        T(F, [(62.7, 9.3), (60.7, 11.3), (60.7, 17.4)], "+5V", 0.3)
        # the P4's 1.1 V. Pin 26's capacitor gets its via to the 1.1 V area here, by hand (the via finder, which
        # runs last, used to put it at this same place), and the test pad's track starts from that via
        T(B, [(50.7, 17.17), (51.78, 17.17), (52.0, 16.95)], "P4_VDD_HP", 0.25)
        V(52.0, 16.95, "P4_VDD_HP")
        T(B, [(52.0, 16.95), (53.6, 18.55), (59.1, 18.55), (59.5, 18.95), (65.5, 18.95), (65.9, 18.55), (65.9, 17.4)], "P4_VDD_HP", 0.25)
        V(65.9, 17.4, "P4_VDD_HP")
        T(F, [(65.9, 17.4), (66.94, 17.4)], "P4_VDD_HP", 0.25)

    def loose_grounds(self):
        """Three ground joins the via finder could not make, because lines run underneath every place it may use.

        The RP2350's crystal: its two ground pads (top left, bottom right) are joined by one track straight
        through the middle of the crystal, with one ground via at the centre. Each load capacitor's ground end
        already runs into its ground pad. Raspberry Pi's reference board has a via beside each ground pad
        instead; here BOOT and amp-enable run underneath beside one pad and the debug lines beside the other.
        Under the centre nothing runs, on either face. (JOIN_NOT_UNDER keeps the via finder's vias out from
        under crystals; this one is put there on purpose.)
        The 5 V capacitor at the connector: the card lines' lanes run under its ground pad. Two vias in the
        0.8 mm between the card's top edge and the first lane, 0.25 mm from the edge."""
        F = pcbnew.F_Cu
        T, V = self.track, self.via
        c83 = self.find("C", "+5V", "GND", "J1")
        for ref, pad, x, y in (("Y1", "1", 24.1, 16.05), ("Y1", "2", 21.9, 16.05), ("Y1", "3", 21.9, 17.75), ("Y1", "4", 24.1, 17.75),
                               (c83, "2", 7.55, 1.55)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        # the crystal: pad to pad through the centre, one via there
        T(F, [(22.35, 16.25), (23.0, 16.9), (23.65, 17.55)], "GND", 0.25)
        V(23.0, 16.9, "GND")
        # the 5 V capacitor: two vias between the top edge and the first lane
        for x in (7.25, 7.85):
            T(F, [(x, 1.2), (x, 0.47)], "GND", 0.3)
            V(x, 0.47, "GND")

    def rp_spare_pad(self):
        """One of the RP2350's two spare pins to its test pad: GPIO25 (pin 37) to TP16. Top face, no via.

        Out of the pin between the vias of the pins above and below it, up past the corner where amp-enable's
        track turns, east just above that track, then straight up the card between the RP2350's 10 uF and the
        P4's serial pads, and into the pad from below. 12.5 mm.
        GPIO22 (pin 34) is not drawn. On the top face it is shut in by the link's vias and amp-enable's
        track; underneath, a link track or one of two long lines lies under every place a via could stand."""
        F = pcbnew.F_Cu
        T = self.track
        tp = {p["value"]: r for r, p in self.c.parts.items() if p["group"] == "TP"}
        for ref, pad, x, y in (("U1", "37", 29.45, 10.7), ("U1", "36", 29.45, 11.1), ("U1", "38", 29.45, 10.3),
                               (tp["GP25"], "1", 33.7, 1.5), (tp["P4 TX"], "1", 33.7, 6.8)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        vias = {(t.GetNetname(), round(pcbnew.ToMM(t.GetPosition().x) - OX, 2), round(pcbnew.ToMM(t.GetPosition().y) - OY, 2))
                for t in self.board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T}
        for v in (("P4_READY", 30.5, 11.1), ("SPARE", 30.4, 9.75), ("UART_TX", 31.1, 8.7), ("P4_READY", 33.2, 3.95)):
            assert v in vias, "the via of %s at (%.2f, %.2f) has moved" % v
        T(F, [(29.45, 10.7), (29.95, 10.7), (30.03, 10.62), (31.0, 10.62), (31.2, 10.42), (31.2, 9.55), (31.4, 9.35), (32.55, 9.35),
              (32.75, 9.15), (32.75, 2.45), (33.7, 1.5)], "RP_GPIO25", 0.15)

    def card_lines_cap(self):
        """The 100 nF between 5 V and ground at the P4 end of the 5 V strip. Top face.

        The six memory-card lines run along the top edge on the underside, over the 5 V strip on layer 3. At
        x = 35 to 37 they turn down towards the P4 and pass over to the 3.3 V copper. Their return current has to
        make the same change, through ground. The 3.3 V side has the 1.1 V converter's input capacitor 2 mm away;
        the 5 V strip had nothing nearer than 30 mm. This capacitor stands above the lines' columns, where the
        top face is empty. Its vias are in the only two places near by that clear both faces (found with a scan
        of the whole corner): 5 V to the west, in the tab of the strip made for it; ground to the east, between
        data line 0's column and the converter."""
        F = pcbnew.F_Cu
        T, V = self.track, self.via
        c = self.find("C", "+5V", "GND", "100nF#0")
        r = self.find("R", "P4_SD_CLK", "SD_CLK")
        for ref, pad, x, y in ((c, "1", 35.42, 3.3), (c, "2", 36.38, 3.3), (r, "2", 35.55, 4.99), ("U3", "84", 41.625, 8.375)):
            px, py = self.pad(ref, pad)
            assert abs(px - x) < 0.04 and abs(py - y) < 0.04, "%s.%s is at (%.2f, %.2f), not (%.2f, %.2f)" % (ref, pad, px, py, x, y)
        assert self.c.parts[c]["pins"]["1"] == "+5V"
        T(F, [(34.4, 3.2), (34.9, 3.3), (35.42, 3.3)], "+5V", 0.25)
        V(34.4, 3.2, "+5V")
        T(F, [(36.38, 3.3), (37.4, 3.35)], "GND", 0.25)
        V(37.4, 3.35, "GND")

    def crystal_ground(self):
        """Ground copper on the top face round the P4's crystal and its two clock lines, and ground vias through
        it. Espressif's layout rules ask for both ("the two sides of the clock trace should be surrounded by
        ground copper", "ground vias stitching around the clock trace"), and their layout picture shows about
        twenty vias there. Added 2026-11-30, decided by David. The P4 makes its sound clock from this crystal.

        The copper is one area from the bundle of lines west of the crystal to the P4's pin row. KiCad cuts it
        back 0.2 mm from every other line and pad, and pieces that join nothing are left out. Pads join it
        through spokes.
        The vias are chosen by a scan, after every other via on the card is in place: each stands clear of all
        other copper on both faces, off every pad, not under the crystal, at least 0.5 mm from a clock line's
        middle and 1.2 mm from the next ground via (so the 3.3 V layer keeps 0.35 mm of copper between the
        holes it has to leave round them). Nearest the clock lines first, then round the crystal, then wherever
        the rest of the area has room.
        Returns how many vias it placed."""
        X0, Y0, X1, Y1 = 34.3, 12.95, 41.0, 21.8
        self.zone("GND", pcbnew.F_Cu, [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], spokes=True, drop_islands=True)
        CLOCK = ("P4_XTAL_XI", "P4_XTAL_XO", "P4_XTAL_P", "P4_XTAL_N")
        R = 0.225
        mm = pcbnew.ToMM
        segs, clock, vias, pads = [], [], [], []
        for t in self.board.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T:
                vias.append((mm(t.GetPosition().x) - OX, mm(t.GetPosition().y) - OY, t.GetNetname()))
                continue
            s = (mm(t.GetStart().x) - OX, mm(t.GetStart().y) - OY, mm(t.GetEnd().x) - OX, mm(t.GetEnd().y) - OY, mm(t.GetWidth()) / 2)
            if t.GetNetname() in CLOCK:
                clock.append(s)
            if t.GetNetname() != "GND":
                segs.append(s)
        for fp in self.board.GetFootprints():
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                pads.append((mm(bb.GetLeft()) - OX, mm(bb.GetTop()) - OY, mm(bb.GetRight()) - OX, mm(bb.GetBottom()) - OY))
        near = lambda r: r[2] > X0 - 1 and r[0] < X1 + 1 and r[3] > Y0 - 1 and r[1] < Y1 + 1
        segs = [s for s in segs if near((min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3])))]
        pads = [r for r in pads if near(r)]
        assert len(clock) >= 10, "the P4's clock lines are not drawn yet"
        xs = [v for q in self.fp["Y2"].Pads() for v in (mm(q.GetBoundingBox().GetLeft()) - OX, mm(q.GetBoundingBox().GetRight()) - OX)]
        ys = [v for q in self.fp["Y2"].Pads() for v in (mm(q.GetBoundingBox().GetTop()) - OY, mm(q.GetBoundingBox().GetBottom()) - OY)]
        body = (min(xs), min(ys), max(xs), max(ys))                 # the crystal: nothing goes under it

        def to_seg(x, y, s):
            ax, ay, bx, by = s[:4]
            dx, dy = bx - ax, by - ay
            ll = dx * dx + dy * dy
            t = 0 if ll == 0 else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / ll))
            return math.hypot(x - ax - t * dx, y - ay - t * dy)

        def to_rect(x, y, r):
            return math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3]))

        def clear(x, y):
            if not (X0 + 0.45 <= x <= X1 - 0.45 and Y0 + 0.45 <= y <= min(Y1, W - 0.5) - 0.3):
                return False
            if to_rect(x, y, body) < 0.3:
                return False
            if any(to_seg(x, y, s) - s[4] < R + 0.2 for s in segs):          # other lines, both faces
                return False
            if any(to_rect(x, y, r) < R + 0.15 for r in pads):               # off every pad, both faces
                return False
            return all(math.hypot(x - vx, y - vy) >= (1.2 if n == "GND" else 0.75) for vx, vy, n in vias)

        cands = []
        y = Y0
        while y <= Y1:
            x = X0
            while x <= X1:
                if clear(x, y):
                    dc = min(to_seg(x, y, s) for s in clock)
                    db = to_rect(x, y, body)
                    if 0.5 <= dc <= 1.4:
                        cands.append((0, round(dc, 2), round(x, 2), round(y, 2)))
                    elif db <= 1.0:
                        cands.append((1, round(db, 2), round(x, 2), round(y, 2)))
                    elif dc >= 0.5:
                        cands.append((2, round(dc, 2), round(x, 2), round(y, 2)))    # the rest of the area
                x += 0.05
            y += 0.05
        placed = []
        for _, _, x, y in sorted(cands):
            if clear(x, y):                                         # the vias placed so far count now
                self.via(x, y, "GND")
                vias.append((x, y, "GND"))
                placed.append((x, y))
        self.crystal_vias = placed
        return len(placed)

    def contact_joins(self):
        """The connector's supply and ground contacts that can be reached from behind it (CONTACT_ROWS,
        CONTACT_GND). Returns how many contacts were joined."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        n = 0
        for net, contacts, y, xs, on in CONTACT_ROWS:
            for c in contacts:
                assert circuit.EDGE[c] == net, (c, net)
                px, py = self.pad("J1", c)
                end = (2.0 if c % 2 else 2.5) + 0.1               # just past the inner end of the contact
                step = abs(y - py)
                self.track(F if c % 2 else B, [(px, py), (end, py), (end + step, y), (max(xs), y)], net, 0.25)
                n += 1
            for x in xs:
                self.via(x, y, net)
            if on:                                                # the supply runs on into its big capacitor
                ref = self.find("C", net, "GND", on)
                x0, y0, x1, y1 = self.box(ref)
                cx, cy = self.pad(ref, "1")
                ty = min(max(y, cy - 0.45), cy + 0.45)            # a height that is inside the capacitor's pad
                self.track(F, [(max(xs), y), (cx - 0.9 - abs(ty - y), y), (cx - 0.9, ty), (cx, ty)], net, 0.3)
        for c, (vx, vy) in CONTACT_GND.items():
            assert circuit.EDGE[c] == "GND" and c % 2 == 0, c
            px, py = self.pad("J1", c)
            self.track(B, [(px, py), (vx, vy)], "GND", 0.25)
            self.via(vx, vy, "GND")
            n += 1
        for c, d in CONTACT_BRIDGE.items():
            assert circuit.EDGE[c] == "GND" and circuit.EDGE[d] == "GND" and c % 2 == d % 2 and abs(c - d) == 2, (c, d)
            (px, py), (qx, qy) = self.pad("J1", c), self.pad("J1", d)
            x = 2.35 if c % 2 == 0 else 1.85                      # 0.15 mm inside the pads' inner ends
            self.track(B if c % 2 == 0 else F, [(x, py), (x, qy)], "GND", 0.25)
            n += 1
        return n

    def plane_joins(self):
        """Every supply or ground pad that nothing joins yet: a short stub and a via down to its plane (joins.py).
        Must run after all other copper is drawn, and before the planes are filled."""
        nogo = []
        for ref in JOIN_NOT_UNDER:
            x0, y0, x1, y1 = self.box(ref)
            nogo.append((x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1))
        nogo += JOIN_NOT_HERE
        j = joins.Joiner(self, OX, OY, JOIN_NETS, ISLANDS, bzones=self.bzones, leave=JOIN_LEAVE, nogo=nogo, keep_clear=JOIN_KEEP_CLEAR)
        return j.run()

    # ---- output
    def labels(self):
        """What is printed on the card (the silkscreen), and what is not.

        Not printed: the parts' own names (R12, C40 ...). At a size that can be read they are a millimetre high,
        and this card has 177 parts in 17 square centimetres: the names would lie on pads and on each other.
        Each name goes to the fabrication layer instead, small, at its part's centre, where a drawing shows it
        but the card does not. The pictures img/placement_left.png and _right.png show every part by name.
        Printed: a name beside every test pad; the names of the chips and crystals, where a clear place is
        found beside the part; and the card's own name.
        Letters are 1.0 mm high with 0.15 mm lines (the card's name 1.2 mm and 0.18 mm).
        A label is only put where it lies on no pad, under no part, on no other label, and inside the card.
        Tracks and vias do not matter: they are under the solder mask, and the print goes on top of it."""
        F, B = pcbnew.F_Cu, pcbnew.B_Cu
        for ref, fp in self.fp.items():
            r = fp.Reference()
            r.SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)
            r.SetTextSize(pcbnew.VECTOR2I(MM(0.4), MM(0.4)))
            r.SetTextThickness(MM(0.06))
            r.SetPosition(fp.GetPosition())
        # what a label must keep off, per face: bare copper (pads), and the outlines of parts
        pads, yards = {"F": [], "B": []}, {"F": [], "B": []}
        for ref, fp in self.fp.items():
            side = "B" if fp.IsFlipped() else "F"
            for q in fp.Pads():
                bb = q.GetBoundingBox()
                box = (TOMM(bb.GetLeft()) - OX - 0.15, TOMM(bb.GetTop()) - OY - 0.15, TOMM(bb.GetRight()) - OX + 0.15, TOMM(bb.GetBottom()) - OY + 0.15)
                for sd, layer in (("F", F), ("B", B)):
                    if q.IsOnLayer(layer):
                        pads[sd].append(box)
            if self.c.parts[ref]["group"] == "TP":                    # a test pad: its pad and the ring printed round it
                for g in fp.GraphicalItems():
                    if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                        bb = g.GetBoundingBox()
                        pads[side].append((TOMM(bb.GetLeft()) - OX - 0.06, TOMM(bb.GetTop()) - OY - 0.06,
                                           TOMM(bb.GetRight()) - OX + 0.06, TOMM(bb.GetBottom()) - OY + 0.06))
            elif self.c.parts[ref]["group"] != "EDGE":                # the connector: its pads are enough
                yards[side].append(self.box(ref))
        placed = {"F": [], "B": []}

        def inside(x0, y0, x1, y1):
            if x0 < 0.6 or x1 > L - 0.6 or y0 < 0.6 or y1 > W - 0.6:
                return False
            if x0 < 4.4 and (y0 < 1.6 or y1 > 20.4 or (y1 > 12.5 and y0 < 14.75)):       # the tongue and its key slot
                return False
            return not (x1 > L - 4.0 and y1 > 7.0 and y0 < 15.0)                         # the screw

        def hit(a, boxes, m=0.0):
            return any(a[0] < q[2] + m and a[2] > q[0] - m and a[1] < q[3] + m and a[3] > q[1] - m for q in boxes)

        def label(text, side, spots, h=1.0, w=0.55, thick=0.15):
            """Print `text` at the first of `spots` (centres) that is clear. Returns the spot, or None."""
            for x, y in spots:
                t = pcbnew.PCB_TEXT(self.board)
                t.SetText(text)
                t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
                t.SetTextSize(pcbnew.VECTOR2I(MM(w), MM(h)))
                t.SetTextThickness(MM(thick))
                t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
                t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
                t.SetMirrored(side == "B")
                t.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
                gw = TOMM(t.GetBoundingBox().GetWidth()) - 0.3            # the letters themselves: KiCad's box has a margin
                box = (x - gw / 2, y - h / 2, x + gw / 2, y + h / 2)
                if inside(*box) and not hit(box, pads[side]) and not hit(box, yards[side]) and not hit(box, placed[side], 0.1):
                    self.board.Add(t)
                    placed[side].append(box)
                    return x, y
                why.append("%s at (%.2f, %.2f): %s" % (text, x, y, "outside the card" if not inside(*box) else "on a pad or its ring (x %.2f to %.2f, y %.2f to %.2f)" % [(q[0], q[2], q[1], q[3]) for q in pads[side] if hit(box, [q])][0] if hit(box, pads[side])
                                                       else "under a part" if hit(box, yards[side]) else "on another label"))
            return None

        def width(text, h=1.0, w=0.55, thick=0.15):                       # as label() measures it: same size, same line
            t = pcbnew.PCB_TEXT(self.board)
            t.SetText(text)
            t.SetTextSize(pcbnew.VECTOR2I(MM(w), MM(h)))
            t.SetTextThickness(MM(thick))
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
            t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
            return TOMM(t.GetBoundingBox().GetWidth()) - 0.3

        done, missed, why = [], [], []
        # 1. test pads. Upper row at the far end: name above. Lower row: name below. Elsewhere: wherever is clear
        tp = {}
        for r, p in self.c.parts.items():
            if p["group"] == "TP":
                tp.setdefault(p["value"], []).append(r)
        names = {"5V": "5V", "3V3": "3V3", "1V1 P4": "1V1", "P4 EN": "EN", "P4 BOOT": "BOOT", "P4 D-": "D-", "P4 D+": "D+",
                 "READY": "RDY", "P4 IO54": "IO54", "P4 IO0": "IO0", "P4 TX": "TX", "P4 RX": "RX", "GP25": "GP25"}
        RING = 0.76                                                       # the ring printed round a test pad: its outer radius
        d = RING + 0.14 + 0.5                                             # pad centre to label centre, above or below
        for value, text in names.items():
            x, y = self.pad(tp[value][0], "1")
            g = RING + 0.16 + width(text) / 2                             # the same, to the left or right
            up, down, right, left = (x, y - d), (x, y + d), (x + g, y), (x - g, y)
            order = {17.4: [up, right, left, down], 19.5: [down, left, right, up]}.get(round(y, 1), [down, up, right, left])
            (done if label(text, "F", order) else missed).append(text)
        gx = sorted(self.pad(r, "1")[0] for r in tp["GND"])               # the two ground pads stand side by side: one name between them
        gy = self.pad(tp["GND"][0], "1")[1]
        (done if label("GND", "F", [((gx[0] + gx[1]) / 2, gy - d), ((gx[0] + gx[1]) / 2, gy + d)]) else missed).append("GND")
        # whose pads they are: "P4" beside the lower row at the far end, and beside the serial pair
        x, y = self.pad(tp["P4 BOOT"][0], "1")
        g = RING + 0.16 + width("P4") / 2
        (done if label("P4", "F", [(x - g, y), (x - g, y - 1.05), (x - g, y + 0.6)]) else missed).append("P4 (far end)")
        x, y = self.pad(tp["P4 TX"][0], "1")
        x2 = self.pad(tp["P4 RX"][0], "1")[0]
        (done if label("P4", "F", [(x2 + g, y), (x - g, y), ((x + x2) / 2, y - d)]) else missed).append("P4 (serial)")
        # 2. chips and crystals: the part's own name, beside it
        for ref in ("U1", "U3", "U2", "U4", "U8", "U5", "U6", "U7", "U9", "U10", "Y1", "Y2"):
            side = "B" if self.fp[ref].IsFlipped() else "F"
            x0, y0, x1, y1 = self.box(ref)
            gw = width(ref, w=0.7)
            a, bq = gw / 2 + 0.15, 0.5 + 0.15
            spots = [(x0 + a, y0 - bq), (x1 - a, y0 - bq), (x0 + a, y1 + bq), (x1 - a, y1 + bq), (x0 - a, y0 + bq), (x0 - a, y1 - bq),
                     (x1 + a, y0 + bq), (x1 + a, y1 - bq), ((x0 + x1) / 2, y0 - bq), ((x0 + x1) / 2, y1 + bq), (x0 - a, (y0 + y1) / 2), (x1 + a, (y0 + y1) / 2)]
            if ref == "U3":                                           # the P4: not top left, where the converter's own name stands
                spots = spots[1:] + spots[:1]
            (done if label(ref, side, spots, w=0.7) else missed).append(ref)
        # Two parts whose printed outlines touch: reported, not changed. A footprint on the board must stay equal to
        # its library copy, or KiCad's library check flags it; the cure is a footprint without the outline, chosen
        # in circuit.py (C0402_NOPRINT).
        shapes = []
        for ref, fp in self.fp.items():
            for g in fp.GraphicalItems():
                if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and g.GetClass() == "PCB_SHAPE":
                    bb = g.GetBoundingBox()
                    shapes.append((ref, g.GetLayer(), (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())))
        removed = sorted({"%s and %s" % tuple(sorted((ra, rb))) for i, (ra, la, a) in enumerate(shapes) for rb, lb, q in shapes[i + 1:]
                          if ra != rb and la == lb and a[0] < q[2] and a[2] > q[0] and a[1] < q[3] and a[3] > q[1]})
        # 3. the card's name
        (done if label(CARD_NAME, "F", [(x, y) for y in (7.6, 8.2, 7.0, 8.8, 6.4) for x in (56.4, 57.2, 55.6, 58.0)], h=1.2, w=1.0, thick=0.18) else missed).append(CARD_NAME)
        self.label_notes = why
        return done, missed, removed

    def save(self, path):
        for ref in self.c.parts:
            if ref not in self.where:
                raise SystemExit(ref + " was never placed")
        if os.path.exists(LOCK) and os.path.abspath(path) == os.path.abspath(os.path.join(OUT, "core.kicad_pcb")):
            raise SystemExit("LOCKED: core.kicad_pcb is being routed by hand (see HAND_ROUTING.md). Not written.")
        # every track and via the script draws is locked in KiCad: the interactive router goes round a locked
        # track and does not push it aside, and it cannot be dragged or deleted by accident
        for t in self.board.GetTracks():
            t.SetLocked(True)
        pcbnew.SaveBoard(path, self.board)

    def rats(self):
        """Lines still to be routed: for every net that is not a plane, a shortest tree over its pads."""
        out = []
        for net, nodes in self.c.nets().items():
            if net in PLANES:
                continue
            pts = [(self.pad(r, p), r) for r, p in nodes]
            done, rest = [pts[0]], pts[1:]
            while rest:
                d, a, b = min(((a[0][0] - b[0][0]) ** 2 + (a[0][1] - b[0][1]) ** 2, a, b) for a in done for b in rest)
                out.append((net, a[0], b[0], math.sqrt(d), a[1], b[1]))
                done.append(b)
                rest.remove(b)
        return out

    def picture(self, path, scale=26, wx0=0.0, wx1=L, names=False):
        m = 20
        im = Image.new("RGB", (int((wx1 - wx0) * scale) + 2 * m, int(W * scale) * 2 + 4 * m), (252, 252, 250))
        d = ImageDraw.Draw(im, "RGBA")
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 11)
        except Exception:
            font = ImageFont.load_default()
        rats = self.rats()
        for k, side in enumerate("FB"):
            oy = m + k * (int(W * scale) + 2 * m)

            def P(x, y):
                return m + (x - wx0) * scale, oy + y * scale
            d.rectangle([P(4, 0), P(L, W)], outline=(60, 60, 60), fill=(238, 240, 234))
            d.rectangle([P(0, 1.075), P(4, 20.925)], outline=(60, 60, 60), fill=(238, 240, 234))
            d.rectangle([P(0, 13.175), P(3.5, 14.375)], fill=(252, 252, 250))
            d.ellipse([P(L - 1.75, 11 - 1.75), P(L + 1.75, 11 + 1.75)], fill=(252, 252, 250), outline=(60, 60, 60))
            for ref, (x, y, rot, s) in self.where.items():
                col = COLOUR[self.c.parts[ref]["group"]]
                if s == side and ref != "J1":
                    x0, y0, x1, y1 = self.box(ref)
                    d.rectangle([P(x0, y0), P(x1, y1)], outline=col + (255,), fill=col + (40,))
                for num, px, py, pad in self.pads(ref):
                    on = pad.IsOnLayer(pcbnew.F_Cu if side == "F" else pcbnew.B_Cu)
                    if not on:
                        continue
                    b = pad.GetBoundingBox()
                    d.rectangle([P(TOMM(b.GetLeft()) - OX, TOMM(b.GetTop()) - OY), P(TOMM(b.GetRight()) - OX, TOMM(b.GetBottom()) - OY)],
                                fill=col + (200,))
            for net, a, b, dist, ra, rb in rats:
                sa, sb = self.where[ra][3], self.where[rb][3]
                if ra == "J1" or rb == "J1":
                    pass
                both = (sa == side or ra == "J1") and (sb == side or rb == "J1")
                d.line([P(*a), P(*b)], fill=(0, 0, 0, 150) if both else (0, 0, 0, 40), width=1)
            for ref, (x, y, rot, s) in self.where.items():
                if s == side and ref != "J1" and (names or ref[0] in "ULYJ"):
                    d.text(P(x - 0.45 if names else x - 0.9, y - 0.25), ref, fill=(0, 0, 0), font=font)
            d.text((m, oy - 16), "top face" if side == "F" else "underside, seen through the card from above", fill=(0, 0, 0), font=font)
        im.save(path)


def signatures(c):
    """ref -> a name for the part that survives renumbering: what it is, its value, the nets it joins, and which
    of several alike it is (in the circuit's order)."""
    seen, out = {}, {}
    for ref, p in c.parts.items():
        key = "%s %s: %s" % (ref.rstrip("0123456789"), p["value"], " ".join(sorted(set(str(n) for n in p["pins"].values()))))
        seen[key] = seen.get(key, 0) + 1
        out[ref] = "%s #%d" % (key, seen[key])
    return out


def build():
    k = Card()
    c = k.c
    # Small parts with no place given above are put by a search: the nearest free place to the pin they serve.
    # Tracks are drawn round where they landed, so once a part has a place it keeps it (kept_places.json);
    # otherwise taking one part away lets its neighbours shuffle along. To let a part be searched for again,
    # delete its line from that file.
    sigs = signatures(c)
    kept = json.load(open(KEPT)) if os.path.exists(KEPT) else {}
    for ref, (x, y, rot, side) in PLACE.items():
        if ref in FACE:
            pad, (r2, p2) = FACE[ref]
            if r2 in k.where:
                rot = k.turn_to(ref, x, y, side, pad, k.pad(r2, p2))
        k.put(ref, x, y, rot, side, check=ref != "J1")
    for sel, (x, y, rot, side) in BY_NET:
        ref = k.find(*sel)
        if isinstance(rot, tuple):
            rot = k.turn_to(ref, x, y, side, "1", rot)
        k.put(ref, x, y, rot, side)
    # room round the chips on their own face, for their tracks to get out
    for chip, grow in (("U1", 0.7), ("U3", 0.8), ("U8", 0.5)):
        x0, y0, x1, y1 = k.box(chip)
        k.taken["F"].append((x0 - grow, y0 - grow, x1 + grow, y1 + grow, chip + "-escape"))
    k.taken["F"] += [(29.95, 7.9, 31.55, 9.1, "serial-vias"),
                     (37.9, 6.6, 41.25, 9.6, "card-fan"),                      # the card lines' fan and vias, west of the P4
                     (31.3, 9.4, 41.25, 13.3, "audio-bus"),                    # the audio bus: out of the P4 and west,
                     (31.3, 13.3, 34.3, 21.8, "audio-bus"),                    # south between the two crystals,
                     (15.0, 18.6, 31.3, 21.8, "audio-bus"),                    # and west along the lower edge to the codec
                     (29.95, 10.8, 31.4, 13.4, "link-vias"),                   # the link's vias beside the RP2350,
                     (32.8, 3.6, 48.8, 5.45, "link"),                          # its way along the top face to the P4,
                     (40.4, 5.2, 42.0, 6.7, "converter-vias"),                 # and the P4 converter's two control vias
                     (26.35, 14.44, 29.3, 18.1, "quiet-fan"),                  # six quiet lines leaving the RP2350 southwards
                     (29.95, 9.1, 31.4, 10.8, "quiet-vias"),                   # and two leaving it eastwards
                     (25.9, 15.9, 26.6, 18.75, "crystal"), (21.6, 18.4, 26.6, 18.75, "crystal"),   # the crystal's own tracks
                     (19.8, 17.9, 20.45, 19.3, "audio-vias"),                  # amp enable and headphone detect go under here
                     (17.5, 12.2, 20.7, 15.35, "led-lines"), (20.3, 14.8, 24.6, 15.4, "led-lines"),   # LED data and backlight
                     (34.2, 13.3, 37.7, 13.55, "audio-bus"), (35.3, 13.75, 35.9, 14.3, "audio-bus")]  # the codec I2C line's step, and a 3.3 V via
    k.taken["B"] += [(19.8, 17.9, 20.45, 19.3, "audio-vias"),
                     (19.4, 15.3, 30.3, W, "quiet-lines"),                     # the quiet lines: down from the RP2350 to their lanes,
                     (29.4, 9.0, 30.25, 15.3, "quiet-lines"),                  # the two from its right-hand side,
                     (19.8, 7.9, 21.0, 15.3, "quiet-lines"),                   # BOOT and amp enable, side by side down the card
                     (8.3, 7.4, 19.5, 8.35, "led-lines"),                      # LED data and backlight: west, north of the amp,
                     (17.5, 8.35, 19.5, 13.65, "led-lines"),                   # after coming up the card from their vias
                     (39.4, 11.7, 42.2, 13.05, "p4-pullups"),                  # 3.3 V to two pull-ups west of the P4
                     (33.0, 3.7, 34.7, 13.5, "link"),                          # the link's way up the card, underneath
                     (33.5, 14.1, 41.1, 15.4, "link"),                         # the P4's reset line
                     (40.5, 5.45, 41.9, 6.7, "converter-vias"),
                     (34.7, 0.4, 37.3, 9.7, "card-rise"),                      # ... and their way up to the lane, underneath
                     (37.3, 6.6, 41.1, 9.7, "card-rise")]
    # the lanes under the card's top strip, kept free for the tracks to the low-numbered contacts
    k.taken["B"] += [(KEEP_B, 0.0, 36.0, 4.6, "lanes"),            # from the P4 and RP2350 to contacts 44-66
                     (KEEP_B, 4.6, 9.0, 10.5, "lanes"),            # ... turning in to the contacts
                     (KEEP_B, 19.0, 21.0, W, "lanes")]             # the quiet lines to contacts 2-22
    # the P4's capacitors, each in its slot
    cx, cy = k.centre("U3")
    for ref, p in c.parts.items():
        key = (int(p["near"][1]), p["value"]) if p["near"] and p["near"][0] == "U3" and ref[0] == "C" else None
        if key in P4_CAPS and ref not in k.where:
            side, row, t = P4_CAPS[key]
            r = abs(P4_ROW[row]) + ({"o": 0.25, "p": 0.5}.get(row, 0) if "0603" in p["fp"] else 0)
            nx, ny = {"W": (-1, 0), "E": (1, 0), "N": (0, -1), "S": (0, 1)}[side]
            x, y = (cx + nx * r, cy + t) if nx else (cx + t, cy + ny * r)
            rot = k.turn_to(ref, x, y, "B", "1", k.pad("U3", p["near"][1]))
            k.put(ref, x, y, rot, "B")
    # nothing under the card where a chip's ground vias come through
    for chip in ("U8", "U4"):
        cx_, cy_ = k.centre(chip)
        for dx, dy in EP_VIAS[chip]:
            k.taken["B"].append((cx_ + dx - 0.4, cy_ + dy - 0.4, cx_ + dx + 0.4, cy_ + dy + 0.4, chip + "-via"))
    rx, ry = k.centre("U1")
    for ref, p in c.parts.items():
        pad = int(p["near"][1]) if p["near"] and p["near"][0] == "U1" and ref[0] == "C" else None   # any value: pin 23's is 4.7 uF
        if pad in RP_CAPS and ref not in k.where:
            side, t = RP_CAPS[pad]
            nx, ny = {"W": (-1, 0), "E": (1, 0), "N": (0, -1), "S": (0, 1)}[side]
            x, y = (rx + nx * RP_ROW, ry + t) if nx else (rx + t, ry + ny * RP_ROW)
            rot = k.turn_to(ref, x, y, "B", "1", k.pad("U1", pad))
            k.put(ref, x, y, rot, "B")
    for chip, half in (("U3", 5.35), ("U1", 3.95)):
        cx_, cy_ = k.centre(chip)
        k.taken["B"].append((cx_ - half, cy_ - half, cx_ + half, cy_ + half, chip + "-underside"))
    for chip in ("U1", "U3", "U8"):
        k.ring(chip)
    # everything else: nearest free place to the pin it serves. Big parts first.
    rest = [r for r in c.parts if r not in k.where]

    def size(r):
        x0, y0, x1, y1 = k.box(r)
        return (x1 - x0) * (y1 - y0)
    for ref in sorted(rest, key=lambda r: (c.parts[r]["group"] == "TP", -size(r))):
        p = c.parts[ref]
        if p["group"] == "TP":
            continue
        tr, tp_ = p["near"] if p["near"] else ("J1", "75")
        if tr not in k.where:
            raise SystemExit("%s wants to be near %s, not placed yet" % (ref, tr))
        target = k.pad(tr, tp_)
        small = "0402" in p["fp"] or "0603" in p["fp"]
        side = p["side"] or ("B" if small else "F")
        want = None
        if ref in FACE:
            pad, (r2, p2) = FACE[ref]
            want = (pad, k.pad(r2, p2))
        if sigs[ref] in kept:
            x, y, rot, kside = kept[sigs[ref]]
            k._set(ref, x, y, rot, kside)
            if k.free(ref, kside, gap=GAP + 0.01):     # a hair of slack: the search measures outlines its own way
                k.put(ref, x, y, rot, kside, check=False)
                continue
            print("NOTE: %s (%s) cannot keep its place at (%.2f, %.2f): in the way: %s. Searching again"
                  % (ref, sigs[ref], x, y, ", ".join(k.blockers(ref, kside))))
        k.beside(ref, target, side, want=want)
        kept[sigs[ref]] = list(k.where[ref])
    json.dump(kept, open(KEPT, "w"), indent=0, sort_keys=True)
    # test pads: the RP2350's beside it, the P4's and the supplies in two rows at the far end
    tps = {c.parts[r]["value"]: r for r in c.parts if c.parts[r]["group"] == "TP"}
    near_rp = ["GP25"]
    # GP25 keeps the place it has always had. (GP22 stood to its left, at x 31.7, until it was taken out.)
    k.put(tps["GP25"], 33.7, 1.5, 0, "F")
    # The P4's serial pair stands apart, in the open space between the two chips, right under the link's lanes:
    # no line could reach these two pads in the rows at the far end. (Decided by David, 2026-11-30.) Their two
    # places in the lower row stay empty, so that every other pad keeps its place.
    between = {"P4 TX": (33.7, 6.8), "P4 RX": (35.78, 6.8)}
    rest = [r for r in c.parts if c.parts[r]["group"] == "TP" and c.parts[r]["value"] not in near_rp]
    for ref in rest:
        n = int(ref[2:])
        i = n - 1 if n < 15 else n - 3      # a pad's place in the rows goes by its number (TP15 and TP16 are the
                                            # RP2350's, above): a pad that is taken out leaves a gap, and no other moves
        if c.parts[ref]["value"] in between:
            k.put(ref, between[c.parts[ref]["value"]][0], between[c.parts[ref]["value"]][1], 0, "F")
        else:
            k.put(ref, 60.7 + 2.08 * (i % 8), 17.4 + 2.1 * (i // 8), 0, "F")
    return k


if __name__ == "__main__":
    k = build()
    locked = os.path.exists(LOCK)
    out, name = (os.path.join(OUT, "script_board"), "core_script") if locked else (OUT, "core")
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    drawn = k.power()
    bus = k.screen_bus()
    lanes = k.north_lanes() + k.card_lines()
    audio = k.audio_bus()
    k.p4_corner()
    linked = k.link()
    k.rp_crystal()
    quiet = k.quiet_lines()
    leds = k.led_lines()
    pulls = k.rp_pullups()
    pulls4 = k.p4_pullups()
    k.centre_vias()
    k.audio_corner()
    k.speaker_amp()
    k.converter_3v3()
    k.converter_p4()
    k.rp_regulator()
    k.rp_flash()
    k.p4_flash()
    k.p4_supplies()
    k.p4_crystal()
    k.p4_usb()
    k.p4_test_pads()
    k.supply_test_pads()
    k.loose_grounds()
    k.rp_spare_pad()
    k.card_lines_cap()
    joined, not_joined, inward, links = k.plane_joins()
    contacts = k.contact_joins()
    xtal_vias = k.crystal_ground()
    not_joined = [n for n in not_joined if not (n[1][0].startswith("J1.") and int(n[1][0][3:]) in
                                                [c for r in CONTACT_ROWS for c in r[1]] + list(CONTACT_GND) + list(CONTACT_BRIDGE) + [1, 2, 3, 23])]
    k.planes()
    printed, not_printed, outlines_removed = k.labels()
    k.save(os.path.join(out, name + ".kicad_pcb"))
    if locked:
        shutil.copyfile(os.path.join(OUT, "core.kicad_pro"), os.path.join(out, name + ".kicad_pro"))   # the same design rules
        print("LOCKED: core.kicad_pcb is being routed by hand and was not touched.")
        print("        The script's board is in script_board/%s.kicad_pcb" % name)
    print("supply pins drawn to their capacitors: %d on the P4, %d on the RP2350" % drawn)
    print("screen bus: %d lines drawn, contact to chip" % bus)
    print("lane under the top edge: %d lines drawn (USB pair, serial pair, the card's six)" % lanes)
    print("audio bus: %d lines drawn, P4 to the audio corner" % audio)
    print("link between the chips: %d lines drawn; the P4's corner supply pins drawn" % linked)
    print("quiet lines to contacts 6-22: %d drawn; amp enable and headphone detect finished; RP2350 crystal drawn" % quiet)
    print("LED data and backlight: %d lines drawn, RP2350 to contacts 40 and 42" % leds)
    print("RP2350 pull-ups: %d joined to their lines and to 3.3 V" % pulls)
    print("P4 pull-ups: %d joined to their lines and to 3.3 V" % pulls4)
    print("supply and ground joins: %d vias with their stubs; %d pads joined to a neighbour on the same supply; "
          "%d ground pins straight to their chip's centre pad" % (len(joined), links, inward))
    for net in JOIN_NETS:
        print("   %-10s %3d" % (net, sum(1 for j in joined if j[0] == net)))
    print("printed on the card: %d labels (%s)" % (len(printed), ", ".join(printed)))
    if not_printed:
        print("   no clear place found for: %s" % ", ".join(not_printed))
        for n in not_printed:                                     # why: one line each, not one per place tried
            tried = [w.split(": ", 1)[1].split(" (")[0] for w in k.label_notes if w.startswith(n.split(" (")[0] + " at")]
            print("      %s: %d places tried; %s" % (n, len(tried), ", ".join("%d %s" % (tried.count(t), t) for t in sorted(set(tried)))))
    if outlines_removed:
        print("NOTE: printed outlines touch: %s" % ", ".join(outlines_removed))
    print("not joined: %d groups of pads" % len(not_joined))
    for net, names, why in not_joined:
        if names[0].split(".")[0] != "J1":
            print("   %-10s %-40s %s" % (net, " ".join(names)[:40], why))
    print("   and %d contacts of the connector, left on purpose" % sum(1 for n in not_joined if n[1][0].split(".")[0] == "J1"))
    print("connector: %d supply and ground contacts joined to their planes, and 4 more in the audio corner (1, 2, 3, 23)" % contacts)
    print("P4 crystal: ground copper on the top face round it and its clock lines, %d ground vias through it: %s" % (
        xtal_vias, " ".join("(%.2f,%.2f)" % v for v in k.crystal_vias)))
    json.dump({"vias": [[n, r, p, round(x, 3), round(y, 3)] for n, r, p, x, y in joined], "not_joined": not_joined},
              open(os.path.join(out, "joins.json"), "w"), indent=0)
    k.picture(os.path.join(out, "img", "placement.png"))
    k.picture(os.path.join(out, "img", "placement_left.png"), scale=44, wx0=0, wx1=34, names=True)
    k.picture(os.path.join(out, "img", "placement_right.png"), scale=44, wx0=30, wx1=64, names=True)
    rats = k.rats()
    json.dump({"where": k.where, "to_route_mm": round(sum(r[3] for r in rats), 1)}, open(os.path.join(out, "placement.json"), "w"), indent=0)
    print("parts placed:", len(k.where), " top:", sum(v[3] == "F" for v in k.where.values()), " under:", sum(v[3] == "B" for v in k.where.values()))
    print("lines still to route: %d, %.0f mm in all; longest:" % (len(rats), sum(r[3] for r in rats)))
    for r in sorted(rats, key=lambda r: -r[3])[:12]:
        print("   %-14s %5.1f mm  %s - %s" % (r[0], r[3], r[4], r[5]))
    sys.stdout.flush()
    os._exit(0)          # KiCad's Python can sit for minutes on the way out once zones have been filled: leave at once
