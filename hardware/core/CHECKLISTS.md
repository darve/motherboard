# The makers' checklists, gone through against the card

Done 2026-11-30, on the board of commit a83c4bb. **This is not the person's review.** It is the homework for
it: every rule the two chip makers give, with what the card does and a number where one can be measured.

One finding was put right the same day: the capacitor at the RP2350's pin 23 (cause 1 below). The tables show
the card **after** that change.

## In short

| | Rules looked at | Met | Differs | Not checked | Not used here |
|---|---|---|---|---|---|
| RP2350 (Raspberry Pi) | 22 | 19 | 2 | 1 | 0 |
| ESP32-P4, the circuit (Espressif) | 33 | 26 | 4 | 0 | 3 |
| ESP32-P4, the layout (Espressif) | 22 | 11 | 9 | 1 | 1 |
| **Together** | **77** | **56** | **15** | **2** | **4** |

- I found nothing that should stop the card from starting up. That is my reading, from drawings only. Nothing
  has been built or measured.
- The RP2350's regulator, the part Raspberry Pi warn about most, matches their own board to within 0.11 mm.
- The first pass found 19 differences, from **8 causes**. They are listed next, the ones I would act on first.
- Cause 1 cost nothing to fix (a capacitor's value) and **is fixed** (2026-11-30, decided by David).
- Reading the parts' own datasheets the same day (see "The parts' fine print") settled four "not checked"
  points and raised one more: cause 9, a capacitor at the 1.1 V converter.
- **Espressif's own drawings were then fetched and looked at** (see "Espressif's drawings, compared"). They
  show cause 9 is no difference after all: the card has exactly Espressif's capacitors there. That leaves
  18 differences from 7 causes.
- **Ground copper and ground vias were then put round the P4's crystal** (2026-11-30, decided by David), as in
  Espressif's layout picture. That settles one more rule (L12).
- **A second 100 nF was put right at the RP2350's flash** (2026-11-30, decided by David). That settles R14.
  16 differences from 7 causes were left.
- **A 10k pull-up was put on the P4's open start-up pin, GPIO34** (2026-11-30; David: "Yes, carry on"). A
  scan found a place where the pictures had seemed full. That settles P24, and with it cause 2.
  **15 differences from 6 causes are left.**
- **Three more points were closed the same day** (David: "please continue until the board is finished").
  (1) Every part's height was looked up: nothing under the card is over 1.45 mm, against the 1.5 mm the
  study allows (see "Part heights"). Every part was also looked up in JLCPCB's parts store (see "At the shop"). (2) The amp's 5 V copper on layer 3 was cut back at one corner, so the
  RP2350's USB pair now runs over one piece of 3.3 V copper all the way, and no USB line lies over the audio
  supply (cause 5). The rule itself asks for ground there, so it still counts as a difference. (3) The
  40 MHz crystal's own datasheet was read.

## What differs, by cause

"Layer 2" is the ground layer. "Layer 3" is the supply layer under it. A track's **return path** is the copper
right next to it that carries its current back: for the top face that is layer 2, for the underside it is layer 3.

| # | What | The maker's rule | The card | What I would do |
|---|---|---|---|---|
| 1 | ~~**One capacitor's value** at the RP2350's pin 23 (C9)~~ **Fixed** | Raspberry Pi's datasheet: the 1.1 V pin furthest from the regulator gets 4.7 uF, "for best performance" | It was 100 nF, as on Raspberry Pi's own minimal board. **Now 4.7 uF**, 1.27 mm from the pin | **Done 2026-11-30, decided by David.** Same size of part on the same pads. The board was rebuilt and compared with the one before: no track, via or part moved |
| 2 | ~~**A start-up pin left open** on the P4: GPIO34 (pin 65)~~ **Fixed** | Espressif's datasheet: the pin has no pull resistor inside and must not be left floating. It chooses where the debug port appears | It was joined to nothing. **Since 2026-11-30 a 10k (R59) holds it high**, as megacondenser v5 did. The resistor lies on the top face, 0.6 mm above the pin row, between two of the link's lines. No via: one end drops straight onto pin 65 (1.3 mm of track), the other onto pin 62, the 3.3 V pin of that pin's own group. High means the debug port stays on the chip's own USB pins, and GPIO2 to 5 stay ordinary pins | **Done 2026-11-30.** A scan of a 0.01 mm grid found 154 places (x 47.29 to 47.47, y 4.80 to 4.90); the one taken keeps 0.18 mm from every other net. Four track pieces were added; no via, no part and no other track changed. Picture: `img/gpio34_pullup.png` |
| 3 | **The memory-card lines** (six lines, P4 to contacts 52 to 66). **Partly fixed**: see "The memory card's speed" | A series resistor place on every line and a capacitor place on the clock. Lines within 1.27 mm of the clock's length. Under 50.8 mm in all. Unbroken copper beneath, ground for choice. Ground beside the clock. No change of face | A resistor on the clock only. Command 0.55 mm longer than the clock, data lines 0.73 to 1.87 mm shorter: two of them just over the limit, which does not matter at the speed chosen. The card's part alone is 48.6 to 51.0 mm, and the face board adds its own. One via each, at the chip. Beneath them is layer 3, not ground. **Since 2026-11-30 all six run over one piece of 5 V copper for 28 to 34 mm, with a capacitor to ground where they leave it.** At each end they still pass over to 3.3 V copper, and at the chip to the 1.1 V area. Ground on layer 2 is whole under them | Done: the strip widened, the capacitor added. Left: resistor places for the other five lines on the card (a re-route of that corner). **Instead, since 2026-11-30 the face board is told to have a resistor place in each of those five lines beside the socket** (README, PINS.md). That is the right end for reading, when the memory card drives the lines; for writing, the firmware can turn down the P4's pin strength |
| 4 | **No ground copper on the two outer faces** (except round the P4's crystal, since 2026-11-30) | Espressif ask for ground copper beside supply tracks, the clock lines, USB and the card clock | Ground is on layer 2, plus two small patches under the chips and, now, one area on the top face round the P4's crystal and clock lines. Nothing beside the supply tracks, the USB pairs or the card clock | **Tried in a copy, 2026-11-30, and left out** (`trial_fill.py`). A ground fill over both faces covers 41 % of the top and 51 % of the underside, in 29 and 37 pieces (13 and 19 of them under 1 mm2). But the lines run in close lanes, and the fill does not fit between them: it lies on both sides of the card clock for 3.5 of its 46 mm (8 %), beside none of the audio clocks, and on one side of the RP2350's USB pair for a third of its length. So it would not meet the rule where the rule matters, and it would add 66 pieces of copper for the reviewer to check. megacondenser's boards have no such fill either |
| 5 | **What lies under the two USB pairs**. **Partly fixed** 2026-11-30 | Raspberry Pi: solid ground straight under the pair, all the way. Espressif: unbroken layer beneath, equal lengths, ground beside | RP2350's pair (underside, 27.4 and 28.4 mm): **since 2026-11-30 over 3.3 V copper all the way** (26.3 and 27.3 mm; the last 1.1 mm, at the contacts, is past the end of every copper layer). Before, for its last 6 mm one line ran over a gap between two copper areas and the other over the amp's 5 V area. The P4's pair (to test pads): 30.5 and 25.5 mm, so 5 mm unequal; over 3.3 V, then over the 1.1 V area for the last 1.6 mm | Done: the amp's 5 V area on layer 3 was cut back at its north-west corner (to y = 10.1, as far as x = 9.35). No track, via or part moved. Left: the copper under the pair is 3.3 V, not ground, and that cannot change without giving layer 3 up. Both are slow USB (12 Mbit/s), which forgives it. Picture: `img/usb_layer3.png` |
| 6 | **The P4 clock's neighbours**. **Mostly fixed** 2026-11-30 | Supply vias as far from the clock lines as possible; ground on both sides; ground vias along them | **Now:** ground copper on the top face round the crystal and both clock lines, and 11 ground vias within 1 mm of the lines (there were 2), 15 within 2 mm. Between the 0 ohm parts and the crystal the lines have ground on both sides for 6.7 of 9.6 mm and on one side for 2.4 mm. **Still:** a 3.3 V via 0.90 mm away and a 3.3 V track 0.18 mm away, and the spare line IO54 0.20 mm away. Those are the chip's own neighbouring pins: from the pins to the 0 ohm parts (3.8 mm) there is no room for ground between them | Done, as far as the pins allow. Picture: `img/crystal_ground.png` |
| 7 | **Parts that stand by the wrong chip** (RP2350's flash). **The capacitor is fixed** | The flash's 100 nF at the flash. The select line's two resistors "close to the flash" | **Since 2026-11-30 the flash has a second 100 nF (C85) 1.24 mm from its supply pad** (Raspberry Pi's: 2.54 mm). It needs no via: its supply end sits on the pad's own track and its ground end runs into the flash's ground paddle. The first one (C15) stays where it was, 5.57 mm away, beside the RP2350's pins. The resistors are 0.6 and 1.7 mm from the RP2350, 6 to 7 mm from the flash; the branch they hang on is 1.3 mm long, which is what the rule is for | Capacitor: done. Resistors: fine as they are |
| 8 | **Small ones** on the P4 | (a) Reset line as short as possible. (b) Places for 0 ohm resistors in the flash lines. (c) Supply tracks 0.25 to 0.64 mm wide | (a) 60 mm of track: it runs to its test pad at the far end. The 1 uF that guards it is 2.0 mm from the pin. (b) None; the lines are 5.9 to 11.1 mm. (c) Each supply pin has 0.6 to 1.2 mm of 0.2 mm track to its via (the pin itself is 0.2 mm wide), then a whole copper area. The 1.1 V area has a 0.45 mm neck at pin 91 (in the README) | Nothing |

| 9 | ~~**The 1.1 V converter's output capacitors**~~ **No difference after all** | Espressif: follow the converter maker's datasheet for coil and capacitors. Texas Instruments' table: for outputs under 1.2 V, a 2.2 uH coil with 2 x 22 uF is the proven combination | 2.2 uH with 22 uF + 10 uF. **Espressif's own drawing of this converter, seen 2026-11-30, has 22 uF, and their main drawing adds 10 uF on the same supply: exactly the card's parts.** TI's table is more cautious than Espressif's own proven circuit | Leave it. Nothing changed |

## The memory card's speed

**David, 2026-11-30: the card will be quite an important part, and high speeds should be possible if we can
make sure of it.**

**Decided by David the same day: about 20 MB/s is enough.** That is the card's fast 3.3 V mode ("high speed",
40 MHz). The circuit stays as it is, and the 1.8 V modes stay shut off.

What "speed" can mean here. The modes and clocks are from Espressif's "SDMMC Host Driver" page for the ESP32-P4
(ESP-IDF "latest", read 2026-11-30 through a page reader). The megabytes are my arithmetic: four lines, one bit
each per clock tick. Real cards deliver less.

| Mode | Voltage on the card's lines | Clock | Most it can carry | On this card |
|---|---|---|---|---|
| Default speed | 3.3 V | 20 MHz | 10 MB/s | Yes |
| High speed | 3.3 V | 40 MHz | 20 MB/s | Yes in the circuit. The layout is the open part |
| UHS-I "DDR50" | 1.8 V | 50 MHz, both edges | 50 MB/s | No |
| UHS-I "SDR50" | 1.8 V | 100 MHz | 50 MB/s | No |
| UHS-I "SDR104" | 1.8 V | 200 MHz | 100 MB/s | No |

For scale: one stereo stream of 24-bit sound at 48 kHz is 0.3 MB/s. At 20 MB/s the P4's whole 32 MB of sample
memory fills in about two seconds at best.

**Why the 1.8 V modes are shut off on this card.** The P4's card pins take their voltage from supply pin 85,
which is tied to 3.3 V. For 1.8 V it must be fed from the chip's own adjustable output (pin 74) instead.
Four more pins share pin 85: GPIO45 to 48. The circuit uses them for amp enable, headphone detect and two of the
codec's sound lines, which need 3.3 V. So the fast modes would need: those four lines moved to other pins and
routed again; pin 85 rewired; the card lines' pull-ups (on the face board) fed from the switched voltage, which
needs a contact or a place on the card; and a far stricter layout, since the clock is 2.5 to 5 times faster.

**What was wrong, and is fixed (2026-11-30).** Along the top edge the six lines run for 28 mm on the underside.
The 5 V strip on layer 3 above them was only 1.3 mm deep, so its edge lay right along data line 3, and the
clock ran 0.2 mm beside it. A line beside the edge of the copper it runs over has a poor return path, and the
clock is the line that matters most. The strip is now 2.6 mm deep there. No track, via or part moved.
Picture: `img/card_lines_layer3.png`.

| Line | Run closer than 0.25 mm to an edge of the copper beneath it: before | now |
|---|---|---|
| Clock | 31.1 mm | 5.8 mm |
| Data 3 | 31.1 mm | 5.7 mm |
| Data 0, 1, 2 | 6.1, 3.9, 3.9 mm | 7.1, 3.9, 3.9 mm |
| Command | 6.4 mm | 7.1 mm |

What is left of those runs is where each line crosses from one copper area to the next, at its two ends.

**A capacitor where the lines leave the strip (added 2026-11-30).** At x = 35 to 37 the six lines turn down
towards the P4 and pass from the 5 V copper to the 3.3 V copper. Their return current has to make the same
change, by way of ground. The 3.3 V side had a capacitor 2 mm away (C47). The 5 V strip had nothing nearer than
30 mm. C84, 100 nF from 5 V to ground, now stands there on the top face. Its two vias are in the only two
places near by that clear both faces (found by scanning the whole corner). One new part; no other part, track
or via moved.

**What is still open for the 3.3 V "high speed" mode**:

1. **The same change of copper near the connector.** The 5 V side has its capacitor there (C83, 1 to 2 mm
   away). The 3.3 V side has none nearer than about 17 mm. I looked for a place: the top face there is full of
   the screen's resistors and lines, and the underside of the card lines themselves. None found without moving
   the screen's parts. The two copper layers lie face to face over the whole card, which already does part of
   this job. Left as it is.
2. **Places for a series resistor in the four data lines and the command line**, by the P4. The lines' columns
   are 0.3 mm apart there, so five more resistors mean routing that corner again. Not done. The clock, the line
   that needs it most, has its resistor. For the others the firmware can soften the P4's edges (its pin drive
   strength is settable).
3. **Lengths.** An earlier figure here left out the 1.0 mm the clock travels through its own resistor. With it
   the clock is 50.46 mm. Command is 0.55 mm longer: inside Espressif's 1.27 mm. Data 0 and 1 are 1.87 and
   1.47 mm shorter: outside it. At 40 MHz this does not matter: 1.9 mm is about 12 millionths of a millionth of
   a second, against a clock tick of 25,000. The rule is written for the 1.8 V modes.
4. **The face board's part**: short, the six lines the same length, over ground, pull-ups at the socket, and a
   3.3 V-to-ground capacitor right at the connector.
5. **None of this can be proven on paper.** The proof is a built card, a fast memory card and a scope on the
   clock.

## What was read

| Document | Version | How |
|---|---|---|
| Raspberry Pi, "Hardware design with RP2350" | Release 3, built 20 Aug 2026 | Text copy saved 2026-11-28 |
| Raspberry Pi, "RP2350 Datasheet", sections 6.1 and 6.3.8 | Release 9, built 19 Nov 2026 | Text copy saved 2026-11-28 |
| Raspberry Pi's "RP2350A minimal" KiCad board | R4-S1 | **Measured**, with the same script as the card |
| Espressif, "ESP Hardware Design Guidelines", ESP32-P4: "Schematic Checklist" and "PCB Layout Design" | "latest" on 2026-11-28 | Text copies saved 2026-11-28. On 2026-11-30 the addresses I tried gave "not found", so they were **not read again** |
| Espressif, "ESP32-P4 Series Datasheet" | v0.7, 2026-07-14, still marked preliminary | Text copy saved 2026-11-28 |
| Raspberry Pi's parts list for their minimal board | R4-S1, made 2026-07-08 | The file that comes with their KiCad board |
| Texas Instruments, TLV62569 datasheet | SLVSDG1C, revised Oct 2017 | Fetched 2026-11-30 from ti.com, all 30 pages as text |
| Winbond, W25Q128JV datasheet | Revision M, 24 Dec 2024 | Fetched 2026-11-30 (a distributor's copy), as text |
| Samsung, characteristic sheet for CL05A475MP5NRNC | One page of graphs, "typical data" | Fetched 2026-11-30 (a distributor's copy); values read off the graphs by eye |
| LCSC's and JLCPCB's pages for six part numbers | As on 2026-11-30 | Through a web search and a page reader, not seen directly |
| Espressif, ESP-IDF "SDMMC Host Driver" page for the ESP32-P4 | "latest" on 2026-11-30 | Through a page reader, not seen directly |
| Espressif, six drawings from the two "ESP Hardware Design Guidelines" pages above | "latest" on 2026-11-30 | Fetched and **looked at as pictures** |

## How it was checked

- The circuit: against `circuit.py`, which KiCad has confirmed equal to the board and to the drawing.
- The layout: by `../tools/core/checklists.py`. It reads the board and prints every number used here. Its print-out
  is `checklists_measured.txt`. Run it again after any change to the board:

      PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
      $PY hardware/tools/core/checklists.py [Raspberry Pi's board file] > hardware/core/checklists_measured.txt

- Distances are straight lines between pad middles, in mm, unless a row says otherwise.
- **Met** = the card does what the rule says. **Differs** = it does not, or not fully; the row says how.
  **Not checked** = I could not settle it. **Not used** = the rule is about a feature the card leaves out.

## RP2350, rule by rule

"Theirs" is Raspberry Pi's minimal board, measured the same way.

| # | Rule | The card | Verdict |
|---|---|---|---|
| R1 | Regulator parts: 4.7 uF in, 4.7 uF out, 33 ohm and 4.7 uF filter, their own coil (AOTA-B201610S3R3-101-T) | The same values, the same coil | Met |
| R2 | Follow their layout as closely as possible | Every pad of the five parts is within 0.11 mm of the same pad on theirs. The switch track has the shape of their copper strip | Met |
| R3 | The coil the right way round | Their footprint, the same turn, marked pad to 1.1 V as theirs | Met on the board. At assembly the dot must be looked at (below) |
| R4 | Input capacitor, coil and output capacitor on the chip's own face | All on top | Met |
| R5 | Power ground joins main ground at one point, through two vias side by side | Two vias, at the same two places as theirs | Met |
| R6 | The filter capacitor has a ground via of its own | One via, at the same place as theirs | Met |
| R7 | Feedback taken from the output capacitor, not run under the coil | Runs up beside the capacitors and joins the output copper below the coil | Met |
| R8 | On a 4-layer board, no copper on layer 2 under the switch node | Cut out under the switch track and the coil's switch pad. The cut-out starts 0.35 mm from the chip's pin. Layer 3 is not cut | Met |
| R9 | 4.7 uF at the 1.1 V pin furthest from the regulator (pin 23) | 4.7 uF (C9), 1.27 mm from the pin, underneath. It was 100 nF until 2026-11-30 | Met (was cause 1) |
| R10 | 100 nF close to every other 3.3 V and 1.1 V pin | 0.4 to 1.6 mm, underneath (theirs: 2.2 to 4.1 mm) | Met |
| R11 | 100 nF at the ADC supply pin and at the USB supply pin | Each shares one with its neighbour pin, as on theirs: 1.29 mm and 0.41 mm | Met |
| R12 | Flash: W25Q128JV, lines direct and short | 2.3 to 14.0 mm, top face, no vias except one on the select line (theirs: 8.7 to 21.5 mm) | Met |
| R13 | Select line: a pull-up, and 1k to the BOOT button, close to the flash | Both fitted. They stand by the RP2350 | Values met. Place **differs** (cause 7) |
| R14 | 100 nF at the flash | C85, 1.24 mm from the flash's supply pad, on the top face (theirs: 2.54 mm). Added 2026-11-30; before that the nearest was 5.57 mm away | Met (was cause 7) |
| R15 | Crystal ABM8-272-T3, two 15 pF, 1k in series | The same | Met |
| R16 | Crystal lines as short as possible | Crystal 2.6 mm from its pin (theirs: 9.8). Lines 3.4 mm, and 9.0 + 1.3 mm through the resistor. No vias | Met |
| R17 | 27 ohm in each USB line, close to the chip | 2.2 and 3.2 mm away, underneath, one via each (theirs: 4.5 and 4.7 mm) | Met |
| R18 | The USB pair made for 90 ohm | 0.15 mm wide, 0.20 mm apart, 0.1 mm above layer 3. A textbook formula gives about 93 ohm | Not checked (below) |
| R19 | Solid ground straight under the pair, all the way | Layer 3 is under it: 3.3 V copper, unbroken since 2026-11-30. It is not ground | **Differs** (cause 5) |
| R20 | Plenty of ground pins in the connector | 17 of the 67 contacts are ground | Met |
| R21 | Debug, reset and boot can be reached | On contacts 16 to 22. No buttons on the card: they are the face board's | Met |
| R22 | The chip's middle pad to ground | 5 vias to layer 2 | Met |

## ESP32-P4, the circuit, rule by rule

A **strapping pin** is one the chip reads once, as it starts, to decide how to start.

| # | Rule | The card | Verdict |
|---|---|---|---|
| P1 | Use the circuit for chip revision 3: pin 54 is a supply pin; two 499k and 22 pF at the converter | Pin 54 fed through 0 ohm with its own 100 nF. Both resistors and the capacitor fitted | Met |
| P2 | 3.3 V supply good for 380 mA and more | The card's converter is a 2 A part. The whole card's current was not added up again today | Met |
| P3 | 10 uF where each supply comes in | 5 V: 10 uF at the contacts and 10 uF at the converter. 3.3 V: 2 x 22 uF at the converter | Met |
| P4 | 100 nF at pins 9, 21, 62, 85, 96 | 1.25 to 1.42 mm | Met |
| P5 | USB supply pin 51: 10 nF, 100 nF and 4.7 uF | All three, within 1.7 mm | Met |
| P6 | Flash-pin supply (pin 30) fed from the chip's own output (pin 71), with 100 nF and 1 uF | Yes: 1.25 and 1.61 mm | Met |
| P7 | Memory supply pins 59 and 67 fed from pin 72, with 100 nF and 1 uF | Pin 59 has both. Pin 67 has 100 nF more. Espressif's drawing joins the two pins and gives them one 100 nF and one 1 uF between them | Met |
| P8 | Pin 101: 100 nF. Pin 102: 100 nF and 10 uF, never left open | 1.33 mm; 1.26 and 2.76 mm; on 3.3 V | Met |
| P9 | 1.1 V: 10 uF at the source, 100 nF at each of the four pins | 22 uF and 10 uF at the converter; 100 nF at 1.25 to 1.32 mm | Met |
| P10 | Pins 75 and 77: 10 uF and 100 nF each | 100 nF at 1.7 and 1.4 mm. The 10 uF are 3.6 and 3.5 mm away. Espressif's drawing has 100 nF each and one 10 uF for the two | Met. "Close" is 3.5 mm here |
| P11 | 1 uF on each of the chip's four regulator outputs (pins 71 to 74) | 1.25 to 1.30 mm; pin 74's is 3.25 mm away. Pins 73 and 74 feed nothing here | Met |
| P12 | With a 3.3 V flash the chip's supply must stay above the flash's lowest voltage plus the drop in the chip's switch | 3.3 V against 2.7 V + 25 mA x 3 ohm = 2.78 V | Met. Checked in Winbond's sheet: at most 25 mA; 2.7 V up to 104 MHz. At 133 MHz the flash wants 3.0 V, which makes 3.08 V: still met |
| P13 | The 1.1 V converter is one of six named parts; its enable and feedback go to the chip; its input is the chip's own 3.3 V | TLV62569DBVR, on the list. Both wired. Same 3.3 V | Met. The shop's part is exactly TLV62569DBVR, and TI's datasheet has no output-drain function |
| P14 | Reset pin never open; 10k and 1 uF to delay it; a reset chip if the supply is slow | 10k and 1 uF (10 ms; 0.05 ms is asked). A reset chip with a 2.93 V threshold as well | Met |
| P15 | Reset counts as low below a quarter of the supply (0.83 V) | The RP2350 pulls it down through 1k against the 10k: 0.30 V | Met |
| P16 | Reset line as short as possible | 60 mm | **Differs** (cause 8) |
| P17 | Flash wired pin for pin as their table | All six lines agree | Met |
| P18 | Pull-up on the flash's select line; 100 nF at the flash | 0.51 mm and 0.48 mm from the flash | Met |
| P19 | Places for 0 ohm resistors in the flash lines | None. Espressif's own drawing has none either | **Differs** from their text (cause 8) |
| P20 | 40 MHz crystal, within 10 ppm, load capacitors to suit | 40 MHz, 10 ppm, 15 pF asked; 2 x 22 pF gives 11 pF plus the board's few pF. Espressif say to trim after testing | Met, on the shop's page (below) |
| P21 | Serial port 0 on GPIO37 and 38 | Yes: the link to the RP2350, and two test pads | Met |
| P22 | GPIO35 (boot): a pull-up, and no big capacitor | 10k, 0.50 mm from the pin. No capacitor | Met |
| P23 | GPIO36: high, for loading firmware | 10k pull-up, 0.53 mm from the pin | Met |
| P24 | GPIO34: must not float | 10k pull-up (R59) to 3.3 V, 1.26 mm from the pin, top face, no via | Met (since 2026-11-30) |
| P25 | Memory card on its fixed pins (GPIO39 to 44) | Yes | Met |
| P26 | A pull-up on every card line | Not on the card: on the face board, by the socket | **Differs** in place. The README already tells the face board |
| P27 | A series resistor place on every card line; a capacitor place on the clock | 33 ohm on the clock only | **Differs** (cause 3) |
| P28 | Card pins' supply switchable to 1.8 V for fast cards | Fixed at 3.3 V: four audio and control lines share that supply pin. Chosen when the circuit was written; **confirmed by David on 2026-11-30**, when he said about 20 MB/s is enough | Not used |
| P29 | USB on GPIO24 and 25, with 22 or 33 ohm close to the chip | 33 ohm, 1.6 and 2.6 mm away. Their drawing also has two capacitor places to ground, left empty; the card has no such places | Met |
| P30 | Protection diodes at the USB socket | The P4's USB ends on two test pads: no socket | Not used |
| P31 | Camera, display and fast-USB pins may stay open if unused | All open | Met |
| P32 | Rules for ADC, touch, Ethernet, extra SPI, the 32 kHz crystal | None of these is on the card | Not used |
| P33 | Coil and capacitors of the 1.1 V converter as its maker's datasheet says | Coil 2.2 uH, input 4.7 uF, output 22 uF + 10 uF: exactly Espressif's own drawing for this converter. TI's general table would have 2 x 22 uF under 1.2 V | Met (was cause 9) |

The P4's pin numbers themselves were compared too: every supply pin, the flash pins, the crystal pins and all 24
GPIOs the card uses agree with Espressif's tables.

## ESP32-P4, the layout, rule by rule

| # | Rule | The card | Verdict |
|---|---|---|---|
| L1 | Four layers: parts, ground, supply, parts | Yes | Met |
| L2 | No tracks on the ground layer | None on layer 2, none on layer 3 | Met |
| L3 | Supplies on an inner layer, up to the pins through vias | Yes. Each supply pin's via is 0.6 to 1.2 mm from it | Met |
| L4 | Supply tracks 0.25 mm wide or more; 0.5 mm for 1.1 V and pins 75, 77; 0.64 mm for 3.3 V | Whole copper areas, except the last 0.6 to 1.2 mm to each pin (0.2 mm) and the neck at pin 91 | **Differs** (cause 8) |
| L5 | Ground copper beside the supply tracks | None on the outer faces | **Differs** (cause 4) |
| L6 | The 1.1 V converter close to the chip, its loops short | 4.6 mm from the nearest pin, coil 3.8 mm. Feedback line 10.1 mm with two vias; its three parts within 2.8 mm of the converter | Met |
| L7 | Crystal at least 4.5 mm from the clock pins | 4.56 mm, copper edge to copper edge. The script refuses to build with less | Met |
| L8 | No vias in the clock lines | None | Met |
| L9 | Series parts at the chip's end | 2.0 and 3.0 mm from the pins. In Espressif's layout picture they are about 2 mm away (my estimate, scaled from the pin spacing) | Met |
| L10 | Load capacitors one each side of the crystal | Yes, 1.64 mm from its pads | Met |
| L11 | Whole ground under crystal and chip; nothing routed under the crystal | Ground on layer 2 under all of the crystal's outline. No track, via or part under it on the underside | Met |
| L12 | Ground copper both sides of the clock lines, ground vias along them | Since 2026-11-30: ground copper round the crystal and both lines (both sides for 6.7 of the 9.6 mm between the 0 ohm parts and the crystal, one side for 2.4 mm), and 11 ground vias within 1 mm of the lines. None on the 3.8 mm from the chip's pins to the 0 ohm parts: the neighbouring pins' lines leave no room | Met (was causes 4, 6) |
| L13 | Supply vias as far from the clock lines as possible | Nearest: 0.90 mm. It is the via of the supply pin next to the clock pin | **Differs** (cause 6) |
| L14 | No coils near the crystal | Nearest coil 17 mm | Met |
| L15 | USB pair: 90 ohm, side by side, equal length | Side by side for 22 mm at 0.15 / 0.20 mm. 5 mm unequal | **Differs** (cause 5) |
| L16 | USB pair: few vias, unbroken layer beneath, ground beside | Two vias a line. The layer beneath changes once. No ground beside | **Differs** (causes 4, 5) |
| L17 | Card lines within 1.27 mm of the clock's length | Command +0.55 mm. Data -0.73, -1.08, -1.47 and -1.87 mm (the clock's 1.0 mm through its resistor counted) | **Differs** for two lines (cause 3). No matter at 40 MHz |
| L18 | Card lines 50 ohm | 0.15 mm wide, 0.1 mm above layer 3. A textbook formula gives about 50 ohm | Not checked (below) |
| L19 | Card lines under 50.8 mm in all | 48.6 to 51.0 mm on the card alone | **Differs** (cause 3) |
| L20 | Card lines: no change of face; unbroken copper beneath | One via each, at the chip. One piece of 5 V copper beneath for 28 to 34 mm (since 2026-11-30); it changes at each end | **Differs** (cause 3) |
| L21 | Ground beside the card clock | None. Command and data line 3 run 0.25 mm either side of it for 35 mm | **Differs** (causes 3, 4) |
| L22 | Rules for touch pads and the camera and display lines | Not on the card | Not used |

## Espressif's drawings, compared (2026-11-30)

The first pass had Espressif's pages as text only. Their drawings were fetched on 2026-11-30 (decided by
David) from `docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32p4/_images/` and looked
at as pictures: the reference circuit for chip revision 3, the converter's circuit, the supply diagram, the
crystal's circuit, the crystal's layout, and the USB lines' circuit. They are Espressif's; they are not copied
into this repo.

**Result: the card's P4 circuit is Espressif's reference circuit, part for part.** Where it differs, the card
has a part more, or leaves out an option it does not use.

| In Espressif's drawing | On the card | |
|---|---|---|
| Converter: 4.7 uF in, 2.2 uH, 22 uF out, two 499k, 22 pF. Enable and feedback from the chip | The same | Same |
| 1.1 V supply: 100 nF at each of its four pins, 10 uF drawn at pin 26, pin 54 through 0 ohm | The same parts. The 10 uF stands at the converter, 14.5 mm from pin 26. Their text asks for it "at the main power source", which is where it is | Same parts; one in another place |
| 3.3 V pins 9, 21, 62, 85, 96 and 101: 100 nF each, and 10 uF more at pin 9 | The same | Same |
| Pin 102 (the battery supply): 10 uF and 100 nF, fed from 3.3 V through a 0 ohm link, with an empty place for a second link to a battery | 10 uF and 100 nF, joined straight to 3.3 V | Same; the card has no battery option |
| Pins 75 and 77: 100 nF each, one 10 uF for the two | 100 nF and 10 uF at each | The card has one 10 uF more |
| Pins 71 to 74 (the chip's four regulator outputs): 1 uF each | The same | Same |
| Pin 30 (flash-pin supply): 1 uF and 100 nF, from pin 71 | The same | Same |
| Pins 59 and 67 (memory supply): joined, one 100 nF and one 1 uF for the two | That pair at pin 59, and 100 nF more at pin 67 | The card has one 100 nF more |
| Pin 51 (USB supply): 10 nF, 100 nF and 4.7 uF, through a 0 ohm link | The same three, joined straight to 3.3 V | Same; no link |
| Flash: 10k pull-up on its select line, 100 nF, nothing in series with its lines | The same | Same |
| Crystal: pin 100 through 0 ohm to crystal pin 1, pin 99 through 0 ohm to crystal pin 3, a capacitor from each to ground (value left open), "40 MHz, 10 ppm" | The same, with 22 pF each | Same |
| USB lines: 22 or 33 ohm each at the chip, and two capacitor places to ground left empty | 33 ohm each. No capacitor places | No capacitor places |
| Camera and display supply (pin 41) with three capacitors; two 4.02k resistors; resistors in those lines | None of it: the card uses neither | Left out on purpose |
| The supply diagram: the chip's own regulators feed the flash; the outside converter feeds the 1.1 V pins, switched on and trimmed by the chip | Wired that way | Same |
| Crystal layout: series parts about 2 mm from the pins and the crystal about 4.7 mm away (my estimates, scaled from the pin spacing); about twenty ground vias round the crystal and the clock tracks; ground copper around them on the top layer | 2.0 and 3.0 mm; 4.56 mm. **Since 2026-11-30:** ground copper round them on the top face, and 15 ground vias within 2 mm of the clock lines (11 of them new) | Alike. The card has fewer vias: each stands at least 1.2 mm from the next, so that the 3.3 V layer beneath keeps copper between them |

## The parts' fine print (looked up 2026-11-30)

The first pass left these as "not checked". An earlier note called them five parts; they are four, and two
more were looked at on the way.

| Part | What the makers ask | What the sheets say | Verdict |
|---|---|---|---|
| **4.7 uF, 0402**: C9, C11, C12, C13 at the RP2350 (shop no. C23733) | In: at least 4.7 uF, under 50 milliohm. Out: 4.7 uF within 20 %, under 250 milliohm and 6 nH | Samsung CL05A475MP5NRNC: 4.7 uF, 20 %, 10 V, X5R. Off Samsung's graphs (typical): about 20 milliohm at 100 kHz and 3 milliohm at 1 MHz; resonance near 3.5 MHz, which works out at about 0.4 nH | Met |
| The same part, under voltage | (Raspberry Pi give no figure) | Off Samsung's graph: at 1.1 V it keeps about 85 % of its value; **at 3.3 V about 40 %**. So the input capacitor C11 works as about 1.9 uF. Raspberry Pi's own part is the same kind (0402, X5R, 6.3 V). The card also has 10 uF (C14) 2.2 mm away, which theirs has not | For the reviewer to know |
| **40 MHz crystal** Y2 (C9010) | Within 10 ppm | YXC X322540MPB4SI. The shop's page: 10 ppm at room temperature, 20 ppm more from -40 to 85 C, 15 pF, 40 ohm. **YXC's own sheet for the family (YSX321SL), read 2026-11-30:** 40 ohm at most from 32 to 64 MHz; 10 or 20 ppm and 10 or 20 pF "or specify", so this part's 10 ppm and 15 pF are in its order code and on the shop's page only; pads 1 and 3 are the crystal and 2 and 4 are ground, as the card has them; 0.7 mm tall | Met. The pad order is checked against the maker now |
| **Converter** U5 and U6 (C141836) | One of Espressif's six proven parts, exactly, and it must not drain its output when switched off | The shop's part is Texas Instruments TLV62569DBVR. TI's datasheet lists two kinds only, plain and "P" (with a power-good pin). It describes no output drain: in all 30 pages the word "discharge" comes up only for static electricity | Met |
| The same, as the 3.3 V converter U6 | (not in the two makers' checklists) | TI: made for 10 to 47 uF at its output; proven with up to 2 x 22 uF. The card has 2 x 22 uF at the converter, and about 76 uF more spread over the card as the chips' own capacitors (less under voltage) | For the reviewer |
| **Flash** U2 and U4 (C190862) | P4's supply above the flash's lowest voltage plus 3 ohm times its current | Winbond W25Q128JV: 2.7 to 3.6 V up to 104 MHz; 3.0 to 3.6 V at 133 MHz; 25 mA at most | Met: 2.78 V needed (3.08 V at 133 MHz), 3.3 V there |
| **12 MHz crystal** Y1 (C20625731) | ABM8-272-T3 | The shop's part is Abracon ABM8-272-T3: 10 pF, 50 ohm, 30 ppm | Met |
| **RP2350's coil** L1 (C42411119) | AOTA-B201610S3R3-101-T; under 250 milliohm; at least 1.5 A | The shop's part is that one: 3.3 uH, 115 milliohm, 2.4 A (shop's figures; one distributor says 140 milliohm at most) | Met |

## Part heights (looked up 2026-11-30)

The study allows parts up to 1.5 mm under the card and 4.2 mm on top. Heights had been typical figures from
memory. Now each kind of part has a figure, and `checklists_measured.txt` lists them all ("part heights").

| Where | Tallest parts | Height at most | Read from | Limit |
|---|---|---|---|---|
| Under the card | The two 10 uF, size 0805 (C56, C76) | 1.45 mm (1.25 +-0.20) | Samsung's page for CL21A106KAYNNNE | 1.5 mm |
| Under the card | The codec's regulator (U10, SOT-23-5) | 1.45 mm | Texas Instruments' drawing in the LP5907 datasheet | 1.5 mm |
| Under the card | The amp (U9, MSOP-8) | 1.10 mm | Nsiway's NS4150B datasheet | 1.5 mm |
| Under the card | Two ferrite beads, size 0805 (FB1, FB2) | 1.10 mm (0.9 +-0.2) | FH's datasheet | 1.5 mm |
| Under the card | Everything else: 0603 and 0402 parts | 0.95 mm or less | Samsung's and Murata's pages for the capacitors and the bead; the resistors by their package | 1.5 mm |
| On top | The four 100 uF, size 1206 | 1.80 mm (1.60 +-0.20) | Samsung's page for CL31A107MQHNNNE | 4.2 mm |
| On top | Everything else | 1.45 mm or less | Part read, part by package (the list says which) | 4.2 mm |

- **Nothing is over its limit.** Under the card the margin is 0.05 mm, before the solder under the part (a few
  hundredths of a millimetre). The 1.5 mm is the card's own rule. By the study the true gap down to the face
  board is 2.48 mm, so the tallest part still has about 1 mm of air, as long as the face board stays bare there.
- Read from the maker that day: 11 of the 24 kinds under the card, and all of the tall ones. The other 13 kinds
  are 0402 resistors and three small capacitors, taken by their package size (0.4 to 0.55 mm).

## At the shop (looked 2026-11-30, nothing ordered)

Every bought part was looked up in **JLCPCB's parts store**, the one the assembly draws from
(`check_stock.py` asks again whenever it is run). It changes nothing on the board. It matters before an order.

| | |
|---|---|
| Kinds of bought part on the card | 37 |
| Listed at JLCPCB | All 37 |
| In stock (2026-12-01) | 36 |
| **Not in stock** | **The P4 itself** (ESP32-P4NRW32X, number C54540373): 0 |
| Lowest stock otherwise | The reset supervisor (APX803): 620. Its maker marks it "not for new designs" |

- **The 2.2 uH coil (L2, L3; number C279858) is fine.** The other shop, LCSC, answers "part not found" for that
  number, which looked like a problem. JLCPCB lists it with 48,154 in stock: Sunlord WPN252012H2R2MTY01, 2.1 A,
  2.7 A before it saturates, 85 milliohm. An earlier version of this file said a new number was needed. That
  was wrong.
- At LCSC three parts showed 0 that day (the P4, the RP2350's coil, the codec's regulator). At JLCPCB only the
  P4 does.
- Stock is that day's figure and moves.
- **The 0 ohm resistor (R26, R30, R31) had no shop number**, here or on megacondenser v5. It has one since
  2026-12-01: C17168, UniRoyal 0402WGF0000TCE, the same maker and kind as the card's other resistors, one of
  JLCPCB's standard parts. Making the parts list is what showed the gap.

## Not checked

- **Espressif's other pictures.** Six were fetched and looked at (see "Espressif's drawings, compared"). Not
  fetched: the two timing diagrams, the 1.8 V card supply circuit, and the pictures for parts the card does not
  use (camera and display lines, touch pads, the older chip revisions, the 32 kHz crystal).
- **Whether the text of Espressif's two pages changed after 2026-11-28.** The drawings are as of 2026-11-30.
- ~~The 40 MHz crystal's own datasheet.~~ Read 2026-11-30 (the shop's files open when asked for the right way).
  It is a sheet for the whole family: it confirms the resistance, the pad order and the height. This part's
  own 10 ppm and 15 pF are still the shop's page only.
- **Raspberry Pi's own 4.7 uF part** (Murata GRM155R60J475ME47D): its curves were not read, only the card's part's.
- **Track impedance.** Only by a textbook formula, for 0.1 mm between the outer layer and the next: about 93 ohm
  for the pairs, about 50 ohm for a single line. JLCPCB's own calculator was not used. The figure holds only if
  the board is ordered on the JLC04081H-3313 build the README names.
- **Which way round the assembly machine puts the RP2350's coil.** The board has it right. JLCPCB's placement
  preview must be looked at before an order, with the dot at the 1.1 V end.
- **The audio parts.** They are not in these two makers' checklists.
- **Anything electrical.** No card exists yet.

## Rules the checklists leave to the firmware

| Chip | The firmware must | Why |
|---|---|---|
| P4 | ~~Switch on GPIO34's pull-up as soon as it runs, and never burn `EFUSE_JTAG_SEL_ENABLE`~~ | No longer needed: since 2026-11-30 the board holds GPIO34 high with 10k (R59) |
| P4 | Give its unused pins a pull-up or pull-down | Espressif: open inputs waste current |
| P4 | Set the memory-card pins' drive strength no higher than a clean signal needs | Only the clock has a series resistor on the card; the other five lines have their resistor places on the face board, at the socket |
| P4 | Leave the flash voltage setting at 3.3 V (as delivered) | The flash is a 3.3 V part |
| P4 | Run the memory card at its ordinary speed first; try the fast mode only once that is proven | Cause 3 |
| RP2350 | Hold the P4's reset low for at least 1 ms | Espressif's reset timing |
| RP2350 | To load the P4: hold its BOOT line low until at least 3 ms after letting reset go | Espressif's strapping-pin timing |
