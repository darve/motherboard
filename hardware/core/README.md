# Core card (the "motherboard"): M.2 key E, 22 x 80 mm

RP2350A (screen, keys, encoder, LEDs, USB) and ESP32-P4 (sound, codec, amp, card) on one plug-in card.
The decisions behind it are in `docs/core-module-study.md`. This file is about the board itself.

**State, 2026-11-29: circuit written and checked against its sources. Every part placed, the audio corner by
hand. Ground and power planes in. The two processors' supply pins are drawn to their capacitors, and the screen bus is
drawn, with everything that runs in the lane under the top edge (USB, the spare serial pair, the card's six
lines), the audio bus from the P4 to the codec, the link between the two chips, the quiet lines to contacts 6
to 22, LED data and the backlight, the RP2350's crystal, and the pull-ups at both chips. Every digital line to the
connector is now drawn.
The audio corner is drawn too: headphones, line in, the references, and the speaker amp with its
outputs. Both flash chips are drawn (2026-11-30): six lines each, and each one's supply. So are the P4's
last supply pins (2026-11-30): its memory supply and two 1.1 V pins. So is the P4's crystal (2026-11-30), and the P4's own USB pair to its two test pads (2026-11-30), and five more of the P4's test pads
(2026-11-30). The P4's serial pair's two pads (TX, RX) had no way through in the rows at the far end. They now
stand between the two chips, joined (decided by David, 2026-11-30).**

**Where it stands, 2026-11-30: every line on the card is drawn, and KiCad's check lists nothing unconnected
and no errors. Four ground contacts (7, 11, 15, 19) are ground on the face board only and join nothing on
the card, by decision. Three test pads were taken out along the way and two were moved,
all decided by David: see "Known open points". The labels are printed and KiCad's check has no warnings left.
The circuit drawing is made (2026-11-30): `core_circuit.pdf`. KiCad finds the drawing and the board equal,
part by part and pad by pad. The two chip makers' checklists have been gone through against the card
(2026-11-30): `CHECKLISTS.md`. Nothing found that should stop it starting up; 15 places differ from the makers'
advice, for the reviewer. Put right the same day: the capacitor at the RP2350's pin 23 (4.7 uF), the copper
under the memory-card lines and under the USB pair, ground round the P4's crystal, a capacitor at the RP2350's
flash, and a pull-up on the P4's open start-up pin. Every part's height is checked against the room under and
over the card. A ground fill on the outer faces was tried in a copy and left out. **The script's work on the
board is finished, and draft factory files are made (`fab/`, 2026-12-01). Still to do: a person's review.
Before any order: the parts' stock again (the P4 chip had none at JLCPCB that day) and JLCPCB's placement
preview. Nothing is ordered.**

**Supply and ground, 2026-11-29.** The board had 180 supply and ground joins to make. Two went with the two
supply test pads taken out on 2026-11-30, which leaves 178. David handed them back to
the script the same day. Four more went on 2026-11-30, when four ground contacts were declared ground on the
face board only, which leaves 174. All 174 are drawn: a short stub and a via to its plane for each small part, 19 of the
connector's 23 supply and ground contacts, the audio corner, all three converters, both flash supplies and the
P4's own supplies laid out by hand. None is left.

**The lock is off.** The board was locked for routing by hand earlier the same day. David lifted the lock for
these joins, with KiCad closed and nothing saved by hand, so `core.kicad_pcb` is the script's board again and
has these joins in it. An autorouter trial he had on screen was not saved (see "No autorouter" below).
**Before anyone routes by hand in KiCad again, the lock has to go back on first** (see `HAND_ROUTING.md` in
the table below), or the next run of the script overwrites that work.

Not ordered. No person has reviewed it.

![top](img/render_top.png)
![underside](img/render_under.png)

`img/placement.png` shows both faces with part outlines and the lines still to be routed, as the script left
the board. It is not updated by hand routing.

## What exists

| File | What it is |
|---|---|
| `../tools/core/circuit.py` | **The circuit**: 178 parts, 144 nets, as plain data. The one place a net or a pin is decided |
| `../tools/core/check_sources.py` | Compares that circuit, pin by pin, with megacondenser v4b (audio), v5 (ESP32-P4) and v6 (RP2350). Prints every difference; each one must have a written reason. Today: 30 meant, 0 unexplained |
| `../tools/core/mklib.py` | Makes `lib/core.pretty`: KiCad's own M.2 key-E edge stretched to 80 mm, copies of three footprints megacondenser uses, and KiCad's 0402 capacitor without its printed lines |
| `../tools/core/mkboard.py` | Builds the board (outline, parts, nets, planes, and the tracks listed under Stage 1) and the pictures in `img/`. While `HAND_ROUTING.md` exists it leaves `core.kicad_pcb` alone and writes its board into `script_board/` instead |
| `../tools/core/joins.py` | Finds a place for each supply or ground via: over its own plane, clear of everything on both faces, off every pad, not under a crystal or a coil. Used by `mkboard.py` |
| `HAND_ROUTING.md` | **The lock. Not there at the moment.** While a file of this name exists in this folder, `core.kicad_pcb` is being routed by hand: the script will not write it, and writes its own board into `script_board/` instead. The last one is in git (`git show 3b7c2e1:hardware/core/HAND_ROUTING.md`). Only David puts it on or takes it off |
| `joins.json` | Written by `mkboard.py`: where each supply or ground via went, and the pads it left unjoined, with the reason |
| `../tools/core/pinlist.py` | Writes `PINS.md`, the contact list, from the circuit |
| `../tools/core/mksch.py` | **Draws the circuit** as KiCad sheets, straight from `circuit.py`: it adds no connection of its own. With `--check FILE` it compares a netlist KiCad exported from the drawing with `circuit.py`, pin by pin. The writer is adapted from megacondenser's (`hardware/tools/v4/schgen.py`). `pin_names.json` and `sch_symbols.txt` beside it hold the chips' pin names and the few stock symbols the sheets use |
| `core.kicad_sch`, `core_rp.kicad_sch`, `core_p4.kicad_sch`, `core_audio.kicad_sch`, `core_power.kicad_sch` | **The circuit drawing**: a cover sheet and four sheets. Made by `mksch.py`. Do not edit by hand: change `circuit.py` and run the script |
| `core_circuit.pdf` | The same drawing as a PDF, five A3 pages, for reading without KiCad |
| `fab/` | **Draft factory files** (2026-12-01): Gerbers and drill files, zipped; the parts list and the placement list in JLCPCB's form. Its own README says what must be checked before an order. **Not reviewed; nothing ordered or uploaded** |
| `../tools/core/mkfab.py` | Makes `fab/` again from the board and `circuit.py`. Stops if KiCad's check lists anything |
| `../tools/core/check_stock.py` | Asks JLCPCB's parts store about every bought part: listed or not, and today's stock. Reads only |
| `../tools/core/trial_fill.py` | A trial, not part of the build: fills both outer faces of a COPY with ground and measures what the fill reaches. Its result is why the card has no such fill (`CHECKLISTS.md`, cause 4) |
| `CHECKLISTS.md` | **The makers' checklists, gone through against the card** (2026-11-30): every rule from Raspberry Pi and Espressif, each with what the card does and a measured number. 77 rules now: 56 met, 15 differ (6 causes), 2 not checked, 4 not used. The parts' own datasheets were read for it, and Espressif's drawings looked at: the card's P4 circuit is their reference circuit part for part. Homework for the person's review, not the review |
| `../tools/core/checklists.py`, `checklists_measured.txt` | The script that measures the board for `CHECKLISTS.md` (it only reads), and its print-out. Given Raspberry Pi's own minimal board as well, it measures the RP2350's regulator on both |
| `lib/core.kicad_sym`, `sym-lib-table`, `fp-lib-table` | The card's own symbols (written by `mksch.py`), and the two tables that tell KiCad where the card's symbols and footprints are, so the project opens with no library setup |
| `../tools/core/kept_places.json` | Where the placement search put each small part that has no place written in `mkboard.py`. The tracks are drawn round those places, so the script reads this file and puts each part back where it was. Without it, taking one part away lets its neighbours shuffle along. To have a part searched for again, delete its line |
| `PINS.md` | The 67 contacts. **This replaces the first list in the study**: the order changed to suit the layout |
| `core.kicad_pro` | Design rules: JLCPCB's 4-layer limits (0.09 mm track and gap, 0.45 / 0.2 mm vias) |
| `trial/` | The earlier fit test. Superseded |

    python3 hardware/tools/core/circuit.py           # the circuit's own checks
    python3 hardware/tools/core/check_sources.py     # against megacondenser (needs its netlists: see the file's head)
    python3 hardware/tools/core/mklib.py
    KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
    $KPY hardware/tools/core/mkboard.py
    python3 hardware/tools/core/pinlist.py > hardware/core/PINS.md
    python3 hardware/tools/core/mksch.py

The checks, run from `hardware/core/` (K is `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`):

    $K pcb drc --severity-all --schematic-parity core.kicad_pcb          the board, and the board against the drawing
    $K sch erc --severity-all core.kicad_sch                             the drawing
    $K sch export netlist --format kicadsexpr -o /tmp/core.net core.kicad_sch
    python3 ../tools/core/mksch.py --check /tmp/core.net                 the drawing against circuit.py

KiCad's check on the board (2026-11-30, with the supply and ground joins, the audio corner, the three converters, both flash chips, the P4's supply pins, its crystal, its USB pair, all of its test pads, two supply test pads, the last loose grounds and one of the RP2350's two spare pins): no part
overlaps another, no clearance errors, no shorts. It lists no unconnected items (260 before the joins) and, since the labels were laid out on
2026-11-30, no warnings of any kind (405 label warnings before). No track is on either inner layer.

The circuit drawing (2026-11-30), three checks, all with nothing to report: KiCad's netlist of the drawing agrees
with `circuit.py` on every pin of all 178 parts; KiCad's own check of the drawing lists nothing; and KiCad's
comparison of board and drawing lists nothing (same parts, same footprints, same net on every pad).

Five of KiCad's board checks are switched off in `core.kicad_pro`, and were before any of this work: missing
courtyard, track end not centred on its via, tuning-profile geometry, footprint filters, footprint type. I
believe that is how KiCad sets them by default; that was not checked.

## Audio first: what the placement does about noise

Distances are centre to centre, measured from the board file.

| Rule | How the placement meets it |
|---|---|
| Keep switching supplies away from the codec | 3.3 V converter and its coil: 53 mm. The P4's 1.1 V converter and coil: 29 and 33 mm. The RP2350's own core coil: 19 mm |
| Keep oscillators away | RP2350's crystal: 10 mm. P4's crystal: 21 mm |
| Analogue pins face the analogue contacts | The codec is turned half round: supply and reference pins face the connector, line-in pins face the card's edge, headphone pins face their capacitors, digital pins face the P4 |
| Each reference and analogue supply capacitor beside its pin, on the same face | All on the top face. The five 100 nF and the VMID capacitor: 1.1 to 1.7 mm from their pins. The three 10 uF behind them: 2.0, 3.3 and 4.5 mm |
| The codec's own regulator at the pins it feeds | Directly under them, on the other face. A bead and capacitor in front of it |
| Analogue signals on one face, no layer changes | Line in: contact, bleed resistor, 1 uF, codec, all on the top face along the card's edge. Headphones: codec, 22 ohm, 100 uF, contact, all on the top face |
| Nothing noisy on the layer below the analogue parts | Under the codec's analogue half, layer 3 is ground, not 3.3 V, apart from the codec's own quiet 3.3 V. Layer 2 is ground everywhere |
| The class-D amp near its contacts, its supply loop small | Amp 5.5 mm from the codec but on the other face, with two ground layers between. Its two 100 uF capacitors are directly over it. Its 5 V comes in through contacts of its own, 2 mm away |
| No amp current in the logic supply | Separate contacts (5V_AUDIO). On the card the two 5 V rails never meet |
| Quiet lines only under the analogue contacts | Under contacts 1 to 23 run BOOT, RESET, debug, encoder, key interrupt, battery sense. Their tracks have a lane of their own under the card, round the codec, not under its reference capacitors |
| Clocks to the codec come from the far side | I2S and its 12 MHz clock arrive at the codec's digital side, from the P4, with series resistors at the P4 |

What placement cannot settle, and routing must: the paths the analogue tracks take, where each ground via
goes, and keeping the I2S clock away from the reference capacitors on its way in.

## The planes (already in the board)

| Layer | What |
|---|---|
| 1, top | Parts and tracks. One ground area, round the P4's crystal and its clock lines (26 mm2), with 11 ground vias through it |
| 2 | Ground, whole. **No tracks here, ever** |
| 3 | 3.3 V, with islands: logic 5 V along the top edge to the converter (2.6 mm deep from x = 9 to 35.7, so that all six memory-card lines run over it: see `CHECKLISTS.md`); audio 5 V under the amp (its north-west corner cut back, so that the USB pair runs over 3.3 V and not over it); ground under the codec's analogue half; the codec's quiet 3.3 V; the P4's 1.1 V as a band round three sides of the chip, reaching in under its left-hand pins to pin 91 |
| 4, underside | Parts and tracks |

The chips' centre pads already have their ground vias. Order the board on JLCPCB's JLC04081H-3313 stackup: it puts
tracks 0.1 mm from their ground, which is what keeps them quiet.

## Routing it

An experiment on 2026-11-28: the Freerouting autorouter was given the placed board with nothing drawn. Its
fan-out stage got 75% of the pads out; after three routing passes 140 of 196 connections were still open, with
about 100 rule violations. So an autorouter alone does not do this card. The first millimetres out of the
fine-pitch chips (P4: 0.35 mm, RP2350: 0.4 mm, the edge: 0.5 mm) have to be drawn deliberately first.

### Stage 1, done by the script (`mkboard.py`, in the board now)

| What | Where |
|---|---|
| 20 supply pins, each with a short track inward on top to a via just inside the pad row, and underneath a track from that via to the supply end of its capacitor | P4: pins 9, 30, 51, 62, 67, 85, 96, 101 + 102 (one via between them). RP2350: pins 1, 6, 11, 20, 23, 30, 38, 44 + 45, 53 + 54 |
| A ground area on the underside under each processor | Joins the chip's ground vias to the ground ends of the capacitors standing under it |
| Ground vias in the centre pads | Both processors, the codec, both flash chips |
| **The screen bus and the face board's I2C pair: 14 lines, contact to chip** | Top face only, no vias. Out of each contact, through its series resistor (two columns, on the contacts' own spacing), east in lanes above the amp's capacitors, then all fourteen step down together at 45 degrees, 0.4 mm apart, into the RP2350's pins, which are in the same order. Nothing crosses |
| **USB pair and the spare serial pair: RP2350 to contacts 44 to 50** | USB: each pin goes by a short slanting track on top to a via just above the chip; its 27 ohm resistor is underneath at that via; then side by side in the lane under the top edge. D+ passes between the two pads of D-'s resistor to reach the upper lane. (The resistors were on top until the flash was drawn. There they stood in the way of the flash pins.) Serial: a via beside the chip, up the card underneath, into the same lane. At the connector each lane turns down to its contact in its own column, lowest lane first, so nothing crosses. |
| **The card's six lines: P4 to contacts 52 to 66** | Top face: out of the P4's pins (0.35 mm apart), fanned to 0.45 mm, each to its own via in a slanting row; a via needs that much room to let its neighbour's track past. Underside: west in the same rows, up the card in six columns, along the lane above the USB and serial tracks, and down to the contacts in the same nested steps. The clock goes through its 33 ohm resistor on the way up, with wider spacing either side of it |
| **The audio bus: nine lines, P4 to the audio corner** | Top face. Out of the P4's pins; the four clocked I2S lines through their 33 ohm resistors (two staggered columns beside the P4, on rows opened to half a millimetre); west in rows; south in nine columns between the two crystals; west along the card's lower edge, under the RP2350's crystal. I2S and the codec's I2C end at the codec's digital pins, in the same order, so nothing crosses and nothing passes the codec's analogue side. Amp enable and headphone detect run on west, under the RP2350's crystal, to two vias; their last stretch is on the underside (next row but one) |
| **The P4's top-left corner: supply pins 71 to 77** | Seven pins side by side, 0.35 mm apart. 71 and 73 go inward to a via each; 75 and 77 (both 3.3 V) share one via inward; 72, 74 and 76 go outward to a via each. Underneath, each via runs straight to its capacitor: one row under the chip, two rows just outside it. The converter's feedback and enable pins (78, 79) each go out to a via, so that the corridor above them stays free for the link |
| **The link: five lines, RP2350 to P4** | A via beside each RP2350 pin. Underneath: through its resistor, then four columns north, nested so nothing crosses. Up through four vias, then four lanes east along the top face, between the P4's converter and the card lines' fan, to the P4's top-side pins. The fifth, the P4's reset, runs underneath along the card to the P4's lower-left pin; its pull-up, capacitor and supervisor are joined there. About 20 mm each. The RP2350's link pins were put in a new order for this (table below), so the lines leave in the order they arrive |
| **The RP2350's crystal** | Top face, no vias. The crystal and its three small parts were moved for this: XIN now drops 1.5 mm straight into the crystal's near pad. XOUT goes into its 1k resistor right under the pin, then down the crystal's right-hand side and along under it to the far pad. Each load capacitor stands against its crystal pad. This left the room below the six pins to the crystal's right free |
| **The quiet lines: nine, RP2350 to contacts 6 to 22** | SWCLK, SWDIO, RESET, encoder A and B and key interrupt leave the RP2350's lower side: on the top face they open from 0.4 to 0.45 mm apart and each drops through its own via in a slanting row. Battery sense and the spare pin leave its right-hand side and come down a corridor between the chip and the link's vias. BOOT comes down the card from its 1k resistor by the flash pins. Underneath, all nine slant south-west into lanes along the card's lower edge, pass under the codec (two ground layers lie between) and turn up to the contacts in nine columns. The card's edge steps in by 1.1 mm at the connector, so each lane leaves the edge on a slant before it gets there |
| **Amp enable and headphone detect, last stretch** | Underneath. Headphone detect takes the lane nearest the codec to its filter capacitor and resistor. Amp enable goes up the card, west under the amp's input parts, then up the east side of them and in between the two pads of the amp's bypass capacitor to its pull-down, and on to the amp's pin. (Until the amp was drawn it went up between the amp and those parts. That shut the amp's bypass and input pins off from them.) Both come down west of BOOT, so BOOT does not have to cross them |
| **LED data and backlight: RP2350 to contacts 40 and 42** | They start on the top face, because BOOT runs down the card underneath: down from their pins, west beside the I2C pair, and up the screen bus's 45-degree step on its outer side. East of the amp each drops through a via, slants away from the amp's small parts, goes up the card underneath and runs west 0.8 mm north of the amp's supply capacitor. There they turn down to the contacts as the two innermost columns of the nest that USB, serial and the card's lines already use |
| **The RP2350's five pull-ups** (I2C pair, screen chip-select, RESET, key interrupt) | Underneath, four of them upright in a row just below the chip. The I2C pins are in the middle of the screen bus, where no via fits, so each has a second short track inward to a via inside the chip's pad row, and from there straight down to its resistor. Chip-select has a via just below its pin. RESET's and key interrupt's stand beside the vias their lines already come down through. No via to the 3.3 V layer fits here (the top face is full), so the five are fed from the two supply vias the chip already has on this side; they draw a fraction of a milliamp |
| **The P4's five pull-ups** (two boot resistors, headphone detect, the codec's I2C pair) | Underneath. BOOT, the second boot strap and headphone detect each get a second short track inward, to a via inside the P4's pad row, and from there straight to their resistor. The boot resistors now stand upright just above the chip. The codec's I2C pull-ups moved from under the codec to the P4 end of the pair: the outer of the two lines steps 0.3 mm further out for a few millimetres, a via sits on each, and the resistors stand beside those vias. 3.3 V comes from supply vias the P4 already has (pins 62 and 96) and, for the I2C pair, from one new via to the 3.3 V layer |
| **Supply and ground joins: 99 vias, 22 short links, 6 inward** (`joins.py`) | For every pad on ground, 3.3 V, either 5 V, or the P4's 1.1 V that nothing joined yet: a stub of at most a millimetre and one via down to its plane. The via must stand over its own plane on layer 3 (a 5 V via on a 5 V island), clear every other net on both faces, stay off every pad, and not be under a crystal or a coil. It leans away from the part's middle and from the pin the part serves. A big capacitor gets two vias. Where no via fits within a millimetre, the pad is joined to a neighbour on the same supply no more than 0.6 mm away. A chip's ground pin goes straight inward to the chip's own centre pad. Whatever is still left is listed, not forced |
| **The connector's supply and ground contacts: 15 of 23** (4 more are in the codec's corner) | Contacts 68 to 75 (ground, 5 V, ground, 3.3 V) and 36 to 39 (audio 5 V, ground). Each pair of contacts, one on each face, steps onto one row just behind the connector and ends in a via: ground vias in one column, supply vias in the next, so that each via keeps an open side on the inner layers. 5 V runs on along the top face into its capacitor, and audio 5 V into the amp's first 100 uF. The 5 V island's edge moved up 0.15 mm so the 3.3 V vias stand clear of it. Contacts 54 and 58, the two grounds either side of the card's clock: a via each, 1.5 and 2.7 mm behind the connector. On top, four screen lines (D4 to D7) step 0.17 mm aside to let those two vias through. Contact 4 (ground, underneath, added 2026-11-30): it has no room for a via of its own, because the spare line's track passes its end. One short track joins it to contact 2, the ground contact beside it, across the 0.15 mm between the two pads at their inner ends, where the socket's springs do not reach |
| **The codec's corner: headphones, line in, the references, the codec's own 3.3 V, its grounds** (`audio_corner()`) | Laid out by hand, coordinates written out. **Headphones**: contact, 100 uF, 22 ohm, codec, all on top; each output drops through one via to its bleed resistor underneath. **Line in**: contact, bleed resistor and 1 uF, codec, along the card's lower edge. **References**: VREF and VMID straight from pin to capacitor; ADCVREF has its 100 nF at the pin and reaches its 10 uF by a 5 mm track under and round the VMID capacitor. **The codec's 3.3 V**: one via, in the only place that takes one, joins the regulator's output underneath to the two pins and three capacitors on top. **Ground**: two vias between the capacitors serve everything on the codec's left side. The regulator moved 0.3 mm up the card and its two 1 uF capacitors now stand right below its pins (they had been put 5 mm away); the left line's bleed resistor turned round. The 3.3 V island grew 0.45 mm so its via stands inside it. Four of the nine ground contacts between the audio contacts are joined (1, 2, 3 through one via, 23 through its own) |
| **The speaker amp** (`speaker_amp()`) | Laid out by hand. **The codec's two outputs** are shut in on top by the headphone tracks, so each drops through a via just north of the regulator and runs east underneath, below the amp. The amp's four input parts were put by hand: each 100k against the end of its pin, each 100 nF where its line arrives. One line passes between the two pads of the other line's resistor; that is how they change places without a via. **Supply and ground**: one via each under the amp's body beside the pin. **Outputs**: amp, bead, contact, as a close pair underneath; the two contacts on the top face join through one via each. The left headphone line moved 0.2 mm to let the two vias stand below it. The two VREF capacitors now share one ground via |
| **The 3.3 V converter** (`converter_3v3()`) | Laid out by hand, in a line down the card: 5 V capacitor, chip, coil, two 22 uF output capacitors. The chip was turned a quarter turn so that its switch pin is 0.6 mm from the coil (it faced away, 4.5 mm round). Input capacitor straight into the input pin. Ground from the chip's ground pin under its body to the capacitor's ground end, with a via under the body. Coil to both output capacitors in 0.8 mm copper. Underneath: the feedback divider beside the feedback pin's via, on the far side of the chip from the coil; the output is sensed at the output capacitor by a track of its own; the enable pull-up beside the enable pin's via. Every big capacitor pad has two vias of its own (`joins.py` now sees to that: KiCad's check does not notice a supply that passes through one via) |
| **The P4's 1.1 V converter** (`converter_p4()`) | Chip, coil and 22 uF in a line under the card's top edge; the switch pin is 0.65 mm from the coil. Input and ground each drop through a via beside the pin to the 10 uF capacitors underneath. Feedback and enable each drop through a via in the 0.67 mm between the pin and the link's first lane. Underneath, the feedback divider was put by hand at the feedback via. Feedback and enable then run down side by side between two capacitors to the P4's own two pins, enable on the left where its pin is, so they do not cross. The output is sensed on the 1.1 V island beside the divider |
| **The RP2350's own regulator** (`rp_regulator()`) | **Copied from Raspberry Pi's reference board** (RP2350A minimal design, R4, whose KiCad file gives every position; the datasheet, 6.3.8, says to follow it as closely as possible). Five parts were moved to where theirs stand, measured from the chip's middle: the input capacitor straight above the input and power-ground pins; the output capacitor above that; the coil above that, lying across, **its marked end on the left**; the filter resistor and capacitor in a column beside them. The switch track runs up between the two capacitors' pads into the coil. Power ground goes pin, input capacitor, output capacitor, then to the ground layer through two vias side by side and nowhere else. Feedback is taken from the output copper beside the output capacitor. The filter capacitor has a ground via of its own. Layer 2 is cut away under the switch track and the coil's switch pad, as the datasheet asks of a 4-layer board. The 1.1 V leaves through two vias, runs underneath to a via inside the chip's pad rows, and feeds a ring on the top face round the centre pad, which the chip's three 1.1 V pins tap: the same route as theirs. Three ground vias the ring displaced became short tracks underneath |
| **The RP2350's flash** (`rp_flash()`) | Laid out by hand. The flash stands up and to the left of the chip's six flash pins. **Data 0, clock, data 3** go straight up from the pins to the flash's right-hand pads: 2 to 6 mm. **Data 2, data 1, chip select** go to its left-hand pads: left under the flash, round its lower left corner inside the screen bus's slant, up its left side: 10 to 12 mm, and 0.12 mm wide, because three ordinary tracks do not fit between the bus and the flash's ground pad. Chip select drops through one via to its pull-up and to the BOOT resistor underneath. **Supply**: one via to the 3.3 V layer just below the lanes, then 3.3 mm of track on top to the supply pad. The 100 nF is underneath, beside the chip's pins: see "Known open points" |
| **The P4's crystal** (`p4_crystal()`) | Laid out by hand to Espressif's rules for this chip (hardware design guidelines, PCB layout, "Crystal"; read 2026-11-30 from the copy saved earlier): at least 4.5 mm between crystal and clock pins; no vias on the clock lines; the series parts by the chip; the two capacitors on the two sides of the crystal, their ground ends near the crystal's ground pads; nothing routed under the crystal. **The crystal was turned a quarter turn and moved** 0.45 mm left and 1.4 mm down. Turned, its output pad is top left and its input pad bottom right, which is the side each line arrives on, so nothing crosses and nothing runs under it. **Chip to the 0R links**: pin 100 (in) straight to its link, 2 mm; pin 99 (out) steps up over that link's pad to its own, 3.3 mm. **Out**: from its link down-left, along above the crystal to its 22 pF, down into the top left pad: 5 mm. **In**: from its link down the crystal's right-hand side to the bottom right pad, 6.4 mm; its 22 pF hangs below that pad. Each 22 pF's ground end runs straight into one of the crystal's ground pads. Two ground vias: beside the top right pad and beside the lower capacitor. Nothing is on the underside beneath the crystal |
| **Ground round the P4's crystal** (`crystal_ground()`) | One ground area on the top face, from the bundle of lines west of the crystal to the P4's pin row. KiCad cuts it back 0.2 mm from every other line and pad, and pieces that join nothing are left out; pads join it through spokes. 11 ground vias through it, chosen by a scan after every other via is placed: clear of all copper on both faces, off every pad, not under the crystal, at least 0.5 mm from a clock line and 1.2 mm from the next ground via. No track, part or other via moved |
| **The P4's own USB pair, chip to test pads** (`p4_usb()`) | Full speed only (12 Mbit/s): the port the P4 takes firmware through before the link works. **At the chip**: each pin goes by a short track on top to a via just outside the chip's corner, and underneath into its 33 ohm resistor. D-'s resistor was moved beside D+'s: where the search had put it, no via from its pin could reach it. **The pair**, underneath, 0.15 mm wide and 0.2 mm apart: east past the flash, down the card between the flash and the 3.3 V converter, east again just above the test pads. Each line turns down under the supply test pad above its own and comes up through a via between the two rows of pads. D- is the inner line at both bends, so it reaches its pad first and nothing crosses. About 28 mm (D-) and 33 mm (D+). It runs 1 mm clear of the edge of the 5 V area on layer 3. **Also**: the 4.7 uF of the USB supply pin (51) is joined underneath to that pin's via, 2 mm away |
| **Five of the P4's test pads: BOOT, READY, IO54, IO0, EN** (`p4_test_pads()`) | All slow lines, 26 to 43 mm each. **BOOT**: underneath, from its pull-up's via inside the chip's pad row: down between two capacitors, east under the chip in the 0.58 mm between its top row of ground vias and the flash's supply track, past the flash, down the card beside the USB pair, up through a via above its pad. **READY**: its lane is the top one of the link's four, so it alone can run on east on the top face: past the chip, down between the flash and the test pads, along the card's lower edge to its pad. No via. **IO54** (pin 98): signals shut it in on the left, so it goes inward to a via inside the pad row, then underneath, out past the chip's lower left corner and along the lower edge, up through a via above its pad. **IO0** (pin 104): straight down the top face, between the pads of the supervisor, along the lower edge to its pad. No via. **EN** (the P4's reset): from the supervisor's output pad along the lower edge, below IO0, round the end of the pad rows to its pad. No via. Three tracks now run side by side along the lower edge on top (READY, IO0, EN), 0.2 mm apart, and one underneath (IO54). **TX and RX** (the P4's serial pair): their pads stand apart from the rest, in the open space between the two chips, right under the link's lanes (see "Known open points" for why). TX: 2 mm straight down from the via where its line comes up to the top face. RX: 1.75 mm straight down from its lane, the lowest of the four. Their two places in the lower row at the far end are left empty |
| **What is printed on the card** (`labels()`) | **Printed, 28 labels**: a name beside every test pad (5V, 3V3, 1V1, GND, EN; BOOT, D-, D+, RDY, IO54, IO0; TX, RX; GP25), "P4" beside the two groups of pads that are the P4's, the names of the chips and crystals (U1 to U8, U10, Y1, Y2), and the card's name, BOIB CORE R1. Letters are 1.0 mm high with 0.15 mm lines, which is JLCPCB's stated minimum (read on their capabilities page, 2026-11-30); the card's name is 1.2 mm. Each label is put by a search, only where it lies on no pad or pad ring, under no part, on no other label, and inside the card. **Not printed: the parts' own names** (R12, C40 and so on). At 1 mm high they do not fit: 175 parts stand on 17 square centimetres. Each name is on the fabrication layer instead, at its part's centre, and the pictures `img/placement_left.png` and `img/placement_right.png` show every part by name, both faces. JLCPCB places parts from a position file and does not need the names on the card |
| **The RP2350's spare pin GPIO25, to its test pad (TP16)** (`rp_spare_pad()`) | Top face, no via, 12.5 mm. Out of pin 37 between the vias of the pins above and below it, up past the corner where amp-enable's track turns, east just above that track, then straight up the card between the RP2350's 10 uF and the P4's serial pads, into the pad from below. The other spare pin, GPIO22, has no pad and is left unused: see "Known open points" |
| **Three loose grounds** (`loose_grounds()`) | Three ground joins the via finder could not make, because lines run underneath every place it is allowed to use. **The RP2350's crystal**: its two ground pads (top left, bottom right) are joined by one track straight through the middle of the crystal, with one ground via at the centre. Each load capacitor's ground end already ran into its ground pad, so both capacitors now reach ground, about 3 mm away. Nothing runs under the centre on either face. **The 5 V capacitor at the connector**: the card lines' lanes run under its ground pad, so it has two vias in the 0.8 mm between the card's top edge and the first lane |
| **Two supply test pads: 5 V and the P4's 1.1 V** (`supply_test_pads()`) | Each is fed from its own area on layer 3, nearby. **5 V**: one via down to the 5 V area beside the 3.3 V converter, then 9 mm on the top face to the pad. **The P4's 1.1 V**: from the via of pin 26's capacitor, which stands on the 1.1 V area, underneath: below the flash's chip-select via and BOOT's via, along under the lower row of pads, up through a via beside its pad. 17 mm, no current: it is there to be measured. (That capacitor's via is now put by hand, at the place the via finder used to choose) |
| **The P4's last supply pins** (`p4_supplies()`) | Laid out by hand. **Memory supply** (the P4 makes it at pin 72 and takes it in at 59 and 67): pin 59 goes up to a via just above the pin row, and underneath to its two capacitors. Pin 67 gets a second track, up to a via between the two boot resistors. Underneath, two tracks leave pin 72's capacitor: one between the two pads of the first boot resistor to pin 67's via, one above both boot resistors to pin 59's capacitors. **Pin 54** (1.1 V through a 0R): up to a via, underneath to its 100 nF and the 0R. The 0R was turned round so that its 1.1 V end has room for a via down to the 1.1 V area. **Pin 91** (1.1 V): signals leave on both sides of it, so its via is inside the chip's pad row, beside its 100 nF, and **the 1.1 V area on layer 3 was reshaped to reach it**: its left side is 0.75 mm wider (under the chip's left-hand pins), wider again at the top, and has a tab in to that via. The left side had been cut off from the rest by the card lines' row of vias; the wider top takes it round the end of that row. Both of KiCad's "isolated copper" notes are gone: this one, and a 2 mm2 pocket of 3.3 V copper shut in by ground vias, which the 1.1 V area now takes in |
| **The P4's flash** (`p4_flash()`) | Laid out by hand, top face. The flash stands to the right of the P4. **Chip select, data out, write-protect** go to its bottom pads: chip select straight in, the other two through the 0.62 mm slot between the flash's ground pad and its pad row (0.12 mm wide there). **Hold, clock, data in** go to its top pads: up the left of the flash, along above it, down into each pad. No other order keeps them from crossing. 4 to 11 mm. **Supply**: the P4 makes the flash's supply itself. One 0.3 mm track underneath joins pin 71 (top edge) to pin 30 (by the flash pins), between the rows of ground vias under the chip. From pin 30's via it runs on underneath: up to the flash's 100 nF and through one via to the supply pad, down to chip select's pull-up. The 100 nF's ground end has a via in the slot above the flash's ground pad |

Battery sense and the spare pin swapped places on the RP2350 (GPIO27 is battery sense now, GPIO26 the spare), so
that their two tracks do not cross. The contacts did not change.

The P4's crystal moved 1 mm to clear the bus's way south. This file then said it was "4.5 mm from its pins, as
Espressif ask". **That was wrong**: from the pins' copper to the crystal's nearest pad it was 3.4 mm. It was
moved again and turned when its lines were drawn (2026-11-30) and is now 4.56 mm away, measured that way; the
script checks the figure every time it runs.

The RP2350's regulator is drawn: see the table above.

First left out on purpose, because each needed a person's judgement. All three have since been drawn by the
script, each with David's go-ahead:

- ~~The P4's 1.1 V pins (26, 54, 91)~~ and the joins to the 1.1 V area on layer 3. Drawn 2026-11-30. Pin 91 is
  fed by the 1.1 V area itself, reshaped to reach it, not by a track from pin 76's via as first planned: a
  track had no way out past the 3.3 V via beside pin 76.
- ~~The contacts.~~ 19 of the 23 supply and ground contacts drawn (18 on 2026-11-29, contact 4 on 2026-11-30). The other four are ground contacts
  between the audio contacts: see the table below.
- ~~The codec's tracks.~~ Drawn 2026-11-29 (`audio_corner()`, `speaker_amp()`).

### Supply and ground: what is left (nothing)

All 174 supply and ground joins are drawn. Four ground contacts between the audio contacts (7, 11, 15, 19) are
not among them: they are ground on the face board only and join nothing on the card (see "Known open points").

The exact list is printed by `mkboard.py` every time it runs.

### Stage 2, by hand in KiCad (interactive router, "shove" on)

Not started. Before the first track:

0. **Put the lock on** (ask for it, or restore `HAND_ROUTING.md` from git as in the table above). Without it
   the script's next run overwrites whatever was drawn by hand.
1. In KiCad, open the project `hardware/core/core.kicad_pro`, then open the board from inside the project. Opened
   that way the board gets its design rules (JLCPCB's limits). Opened on its own it does not.
2. Every track and via the script drew is **locked**. The router goes round a locked track and does not push
   it. That is on purpose: several of the bundles have no room to spare. To change one deliberately, select it,
   right-click, Locking, Unlock.
3. After each piece: run the check (Inspect, Design Rules Checker), save, and commit. Git is the undo.

(Checked on 2026-11-29 against the KiCad 10 manual that ships inside the app: the router walks round locked
tracks; the check is Inspect, Design Rules Checker; L locks or unlocks what is selected. A locked item can only
be selected while "Locked items" is ticked in the selection filter, bottom right. The wording of the right-click
menu was **not checked**.)

Settings that make this card easier to route by hand (keys are from the same manual):

| What | How |
|---|---|
| A fine grid | Grid list in the top toolbar: 0.05 mm. N and Shift+N step through the grids. A 0.5 mm grid is coarser than the chips' pins (0.35 mm apart) |
| Narrow tracks on supplies and ground | These nets start at 0.4 mm tracks and 0.5 mm vias, which do not fit beside the chips. File, Board Setup, Pre-defined Sizes: add tracks 0.15, 0.2, 0.25 and 0.3 mm and a via 0.45 / 0.2 mm. While drawing a track, W and Shift+W step through the widths |
| One layer at a time | Appearance panel, under the layer list: show inactive layers as "Dim" or "Hide" |
| One net at a time | The ` key lights up the net under the pointer |
| While drawing a track | X starts. V drops a via and changes side. V then a double-click drops a via and stops there. / flips the corner. Backspace takes back the last piece. Esc stops and keeps the pieces already clicked into place |
| The planes | B refills them. They do not refill on their own, so what is on screen can be out of date |

A supply or ground pad does not need a track to anywhere. It needs a short stub and one via: the via reaches its
plane straight below. Mind which plane is below (table above): a 5 V via has to land on a 5 V island.

**No autorouter on this card before stage 3.** One was run from inside KiCad on 2026-11-29 on the board as the
script left it (never saved; a Freerouting file was left in the folder). It used the two inner layers as
ordinary track layers: about 250 mm of track on the ground layer and 220 mm on the 3.3 V layer. Refilled, the
ground sheet was in 9 pieces where it had been one. Ground pads were joined by 190 mm of track on the two faces
instead of a via straight down. KiCad's check passes on that board, because the check does not know the inner
layers are meant to stay whole. For stage 3 the autorouter has to be kept off layers 2 and 3. How: **not tried
yet**.

What to route, in this order:

1. ~~Analogue, top face: line in, headphones, the references.~~ Drawn by the script on 2026-11-29 (see Stage 1).
2. ~~Speaker and amp.~~ Drawn by the script on 2026-11-29 (see Stage 1).
3. The supply pins and contacts still left (the table "Supply and ground: what is left").
4. ~~The P4's crystal.~~ Drawn by the script on 2026-11-30 (see Stage 1). All three converters are
   drawn. The RP2350 crystal's ground is joined (2026-11-30).

### Stage 3, autorouter then tidy

Lock everything from stages 1 and 2 first. Then the buses and slow lines:

- ~~the two flash chips' buses~~. Drawn by the script on 2026-11-30 (see Stage 1);
- **the test pads**. The P4's and the supplies' are at the far end of the card, past the P4's flash and the
  3.3 V converter, which are both drawn now. Drawn (2026-11-30): the two USB pads (D-, D+), BOOT, READY, IO54, IO0, EN, and TX and RX at their
  new place between the chips, and two supplies' (5 V, the P4's 1.1 V). Two supply pads were taken out
  (the codec's 3.3 V, the RP2350's 1.1 V: see "Known open points"). Every test pad at the far end and between
  the chips is now joined. The two for the
  RP2350's spare pins stand above the chip. GPIO25's (TP16) is drawn (2026-11-30). GPIO22's (TP15) was taken out
  the same day: no line can leave that pin (see "Known open points"). **Every test pad on the card is now joined.**

There are no test pads for RESET, BOOT or the debug pair. Those four lines are on contacts 16 to 22, and pads
for them would have stood on the far side of the RP2350 from where the lines leave it. **Decided by David,
2026-11-29.** So the RP2350 can only be reset, loaded or debugged through the connector.

Then KiCad's check until clean.

Widths: signals 0.15 mm, supplies 0.4 mm, USB as a pair 0.15 mm wide and 0.2 mm apart (90 ohm on this stackup).

## The plan of the card

x runs from the connector edge (0) to the screw (80). y runs across, from the edge by contact 75 (0) to the edge
by contact 1 (22). Top face = the face away from the face board (4.2 mm of room). Underside parts stay under 1.5 mm.

```
 y=0  +5V, 3V3 contacts                                                      test pads
      ┌──────────┬──────────┬───────────────┬─────────────────────────┬────────────────┐
      │ screen   │ RP flash │               │ P4 1.1 V converter      │                │
 C    │ resistors│          │               ├──────────────┐          │  3.3 V         │
 O    │ (one per │ RP2350A  │   link        │              │ P4 flash │  converter     │ screw
 N    │ contact) │          │ ───────────►  │  ESP32-P4    │          │                │
 N    ├──────────┤ crystal  │               │              │          │                │
      │ speaker  │          │   audio bus   │  crystal     │          │                │
 key  │ amp below│◄─────────┴───────────────┤              │          │                │
      │ codec    │                          └──────────────┘          │                │
 y=22 └──────────┴────────────────────────────────────────────────────┴────────────────┘
      analogue contacts
```

The test pads at the far end are in two rows along the lower edge (x 60 to 76), with four empty places: two in
the upper row (pads taken out) and two in the lower row (pads moved). Those two, the P4's serial pair (TX, RX),
stand between the two chips, at the top of the "link" box. The RP2350's one (GPIO25) is above it.

Why each thing is where it is:

| Choice | Reason |
|---|---|
| Codec in the corner by contacts 1 to 23, turned half round | Its analogue pins face the analogue contacts; its digital pins face the P4 |
| Speaker amp under the card, by the key | Right beside the codec, so the quiet pair between them is 4 mm long, and right at the speaker contacts, so the switching outputs are short |
| **Its own 5 V contacts (5V_AUDIO, 36 and 37)** | The amp and the codec's regulator take their 5 V through contacts of their own. No amp current flows through the logic's 5 V on the card. The face board joins the two at the USB socket |
| Logic 5 V and 3.3 V at the far end of the edge (68 to 75) | As far from the analogue contacts as the edge allows: 13 mm |
| RP2350A with its screen pins towards the connector | The twelve screen lines run straight to their contacts, in the chip's own pin order, no crossings |
| One series resistor straight behind each screen contact | They fall on the contacts' own 0.5 mm spacing, in two columns |
| ESP32-P4 turned a quarter | The card pins and ten free pins (GPIO39 to 54) face the connector and the codec; the link pins (UART0, BOOT) face the RP2350; the converter pins sit at the corner furthest from the codec |
| The P4's audio on GPIO45 to 54 | Any P4 pin can carry I2S (checked in Espressif's datasheet and ESP-IDF). These are on the side that faces the codec. Espressif's examples use other pins: a line each in the firmware |
| 3.3 V converter at the screw end | 60 mm from the codec |
| Capacitors under the chips, on the other face | Each under the pin it serves; leaves the top face free for the tracks out of the chip |
| A strip under the top edge kept empty underneath (x 5 to 33) | Lanes for the tracks from the P4 and the RP2350 to the low-numbered contacts |

## What changed from megacondenser's circuits (all in `check_sources.py`, with reasons)

- RP2350A in place of the RP2350B. No PSRAM. New pin map (below).
- The ESP32-P4 does sound only. New pin map (below). Its own USB goes to test pads.
- **New and never built:** the link (serial pair through 33 ohm; the RP2350 can pull the P4's reset and boot pins
  low through 1k; a READY line), the M.2 edge, the test pads, a bead in front of the codec's regulator.
- Flash chips in the flat 6 x 5 mm package (W25Q128JVPIQ, 0.8 mm tall), not the SOIC (2.16 mm).
- No microphone: the codec's second input pair is open.
- Two capacitors megacondenser's boards do not have, both added 2026-11-30: C84 (100 nF, 5 V to ground, for
  the memory-card lines) and C85 (a second 100 nF for the RP2350's flash, at the flash).
- The three 0 ohm resistors have a shop number now (C17168, since 2026-12-01); megacondenser v5 left it open.
- R59, 10k from the P4's GPIO34 to 3.3 V (added 2026-11-30). megacondenser v5 had the same pull-up on that pin,
  where it also carried the screen's select line. Here the pin carries nothing else.
- The capacitor at the RP2350's 1.1 V pin 23 (C9) is 4.7 uF, where megacondenser v6 and Raspberry Pi's minimal
  board have 100 nF. Raspberry Pi's datasheet asks for it (6.1.3, 6.3.8.1). Decided by David, 2026-11-30.

| RP2350A | | ESP32-P4 | |
|---|---|---|---|
| GPIO0 to 7 | Screen D0 to D7 (as v4) | GPIO39 to 44 | Card: D0, D1, D2, D3, CLK, CMD (fixed pins) |
| 8 | Screen TE (v4: 12) | 45 | Amp enable |
| 9, 10, 11 | Screen WR, DC, CS (as v4) | 46 | Headphone detect |
| 12, 13 | I2C to the face board (new) | 47, 48, 49, 50, 51 | I2S: data in, LRCK, data out, BCLK, MCLK |
| 14 | LED data (as v4) | 52, 53 | Codec I2C: SCL, SDA |
| 15 | Backlight (v4: 13) | 30 | READY, to the RP2350 |
| 16, 17 | Encoder A, B (as v4) | 35, 36 | Boot straps |
| 18 | Key interrupt (new) | 37, 38 | UART0: the link, and the P4's loader |
| 19 | Link: P4 reset | 24, 25 | Its own USB, to test pads |
| 20, 21 | Link: serial out, serial in (UART1) | 0, 54 | Spare, on test pads |
| 22 | Spare, not used: no line can leave its pin | | |
| 25 | Spare, on a test pad (TP16) | | |
| 23, 24 | Link: P4 boot, READY | | |
| 26, 27 | Spare, battery sense (both analogue) | | |
| 28, 29 | Spare serial pair (UART0) | | |

## What the face board must provide

The card leaves these to the board it plugs into:

| What | Why |
|---|---|
| 47k pull-ups on the card socket's command line and four data lines, beside the socket | There is no room for them at the P4's pins. This is where megacondenser v5 had them |
| A resistor place in series in each of those same five lines, beside the socket. Fit 0 ohm to start | Espressif ask for a place in every card line. The card has one in the clock only (33 ohm); there is no room for the others at the P4. At the socket they sit at the right end for reading the card |
| Ground on contacts 7, 11, 15 and 19 (as on every ground contact) | The card does not join these four to anything: they are ground on the face board only. They lie between the audio contacts and screen them from each other |
| 5V_AUDIO joined to 5 V at the USB socket, not at the card | So amp current returns to the source without passing the logic's supply. A bead or small resistor in that feed is welcome |
| Bulk capacitance on both 5 V feeds | The card has 10 uF on logic 5 V and 2 x 100 uF + 10 uF on audio 5 V |
| The key expander (I2C address 0x20, interrupt to KEY_INT) | Keys, encoder push and card detect are read through it. Pull-ups for I2C and KEY_INT are on the card |
| Level shifter and 10k pull-down on LED_DATA; a series resistor in LCD_TE at the screen | As megacondenser's boards have them |
| USB socket with its protection, fuse and power switch; RESET and BOOT buttons to ground; the screen's reset tied to RESET | |
| RC filters on the encoder's two lines | As megacondenser's boards have them |
| Nothing on its top surface in the area under the card | The card's own underside parts use most of the 2.5 mm gap |

## Still to do, in order

1. ~~Routing.~~ Finished 2026-11-30, by the script: see Stage 1.
2. ~~Small parts round the P4 and the RP2350 that a script placed deserve a second look once tracks go in.~~
   Looked at in the checklist pass (2026-11-30): `checklists_measured.txt` gives each one's distance from its
   pin. The link's five resistors stand 2.5 to 3.4 mm from the RP2350's pins.
3. ~~The schematic.~~ Drawn 2026-11-30 by `mksch.py`, in megacondenser's style; KiCad compares board and
   drawing and finds them equal.
4. ~~Silkscreen.~~ Laid out 2026-11-30: names on the test pads, the chips and the card. Part names and
   contact numbers are not printed (see Stage 1 and "Known open points").
5. A person's review, against Raspberry Pi's and Espressif's checklists. The homework is done: `CHECKLISTS.md`
   has every rule, what the card does, and the 15 places where it differs. Six of the first pass's findings were
   put right on 2026-11-30; the rest are left on purpose, each with its reason.
6. ~~Factory files.~~ A draft was made on 2026-12-01 (`fab/`, by `mkfab.py`). Before any order: the review; the
   parts' stock again (`check_stock.py`: the P4 chip had none at JLCPCB that day); and JLCPCB's placement
   preview, part by part, for which way round each chip, crystal and regulator sits (`fab/README.md` lists
   them). Nothing is ordered.

## Known open points

- **The memory card's speed.** David, 2026-11-30: the card is an important part and high speeds should be possible.
  **Decided by David the same day: about 20 MB/s is enough.** That is the card's fast 3.3 V mode ("high speed",
  40 MHz). The faster 1.8 V modes stay shut off: four audio and control lines share the P4's card supply pin.
  Two things were done for it that day. (1) The 5 V strip on layer 3 had its edge right along data line 3, with
  the clock 0.2 mm beside it, for 28 mm. It is now deep enough that all six lines run over one piece of copper
  (`img/card_lines_layer3.png`). (2) C84, 100 nF from 5 V to ground, was added on the top face where the lines
  leave that strip towards the P4: the strip had no capacitor nearer than 30 mm. The five lines other than the
  clock have no resistor place on the card; the face board is asked to have them at the socket (see "What the
  face board must provide"). Nothing is proven until a card is built. All of it, with the
  table of speeds, is in `CHECKLISTS.md` under "The memory card's speed".
- **Found by going through the makers' checklists** (`CHECKLISTS.md`, 2026-11-30), for the reviewer. (1) The
  RP2350's pin 23 had 100 nF where Raspberry Pi's datasheet asks for 4.7 uF. **Changed to 4.7 uF on 2026-11-30,
  decided by David** (C9; the same pads, and no track, via or part moved). (2) The P4's GPIO34 (pin 65) was joined to nothing.
  Espressif say this start-up pin must not float. **Since 2026-11-30 a 10k (R59) holds it high**, as megacondenser
  v5 did: top face, just above the pin, no via (David: "Yes, carry on"). (3) The memory-card
  lines run on the underside over layer 3, not over ground: the four data lines 31 to 34 mm over the 5 V strip,
  clock and command mostly over 3.3 V, each crossing two to four gaps between copper areas. Only the clock has a
  series resistor. The card's part alone is 48.6 to 51.0 mm; Espressif would like under 50.8 mm in all. (4) The
  RP2350's USB pair runs over 3.3 V, not over ground. For its last 6 mm one line had nothing on layer 3 and
  the other ran over the amp's 5 V area. **Put right 2026-11-30:** that area was cut back at one corner, and
  both lines now run over 3.3 V copper all the way (`img/usb_layer3.png`). (5) The P4's reset line is 60 mm long, because it runs to its test pad. (6) The 1.1 V converter has 22 uF + 10 uF at
  its output, where Texas Instruments' table proves 2 x 22 uF for outputs under 1.2 V. **Settled 2026-11-30:**
  Espressif's own drawing for this converter has exactly the card's 22 uF and 10 uF, so nothing changes.
- **The circuit drawing**, for the reviewer. (1) It has no wires: every connection is by name, each chip is a
  box with its maker's pin names, and each small part is one line of a list. It is laid out by a script, in
  the order of the nets, not by function as a person would draw it. (2) On the board, the 58 pads of pins that
  join nothing now carry the names KiCad gives such pins in a drawing ("unconnected-(U3-GPIO1-Pad1)" and so
  on), so that the comparison finds board and drawing equal. They join nothing, as before. (3) One capacitor
  (C70) uses a footprint without printed lines, from the card's own library, because its outline would touch
  the regulator's. (4) Test pads and the connector are marked as not bought parts.
- **Labels**, for the reviewer. (1) The parts' own names are not printed on the card; find a part in the
  placement pictures. (2) The amp (U9, underneath) has no name beside it: every place round it is on a pad.
  (3) There are no contact numbers at the connector: no room beside the contacts. Contact n is 20.5 - n/4 mm
  from the long edge by contact 75, odd numbers on top. (4) The ring printed round each test pad comes from
  KiCad's own footprint: its line is 0.12 mm and it stands 0.14 mm from the pad, both just under JLCPCB's
  stated 0.15 mm. (5) One capacitor (C70) has no printed outline: see the point above.
  (6) The name on the card, BOIB CORE R1, is the script's wording (`CARD_NAME` in `mkboard.py`): one line to
  change.
- **Four ground contacts are ground on the face board only: 7, 11, 15 and 19. On the card they join nothing.**
  Decided by David, 2026-11-30; written into the circuit (`EDGE_FACE_GROUND` in `circuit.py`) and the pin list.
  They are on the top face, each between two audio contacts. The audio tracks either side shut each one in,
  so it could only reach the card's ground through a via of its own; and underneath, the nine quiet lines run
  past 0.35 mm apart. A script tried every via place behind each of the four on a 0.01 mm grid, on both
  faces: not one clears its neighbours. Through the connector the four are still at the face board's ground,
  so they still screen the audio contacts from each other; what they lack is a second join to ground on the
  card's side. The audio's return current has contacts 1, 2, 3, 4, 23, 38 and 39. **The face board must
  ground all four.** The other way, not taken: draw the nine quiet lines again at the connector and move four
  small parts under the card, to make room for four vias. **For the reviewer.**
- One via stands in the corner of a capacitor's pad (the left headphone output's 100 uF, C67): the only place
  from which that output reaches its bleed resistor underneath. Solder can be drawn down such a via; on a pad
  this size the risk is small. **For the reviewer.**
- The two VREF capacitors share one ground via, 2.3 mm from the larger one. The amp's input lines underneath
  took the places where each had its own.
- **Where the RP2350's regulator differs from Raspberry Pi's board**, for the reviewer. (1) KiCad's ordinary 0402
  footprint has wider pads than theirs, so the switch track between the capacitors' pads is 0.18 mm wide, not
  0.3 mm, and the capacitors stand up to 0.08 mm from their places. (2) Vias are 0.45 / 0.2 mm, theirs 0.6 / 0.25.
  (3) The 1.1 V ring inside the pad rows is a 0.3 mm track; theirs is a filled area. (4) The two 1.1 V vias are
  0.17 mm to the right of theirs. (5) The datasheet also recommends a second 4.7 uF at pin 23, where their reference board has
  100 nF. The card had 100 nF too; since 2026-11-30 it has the 4.7 uF. An earlier version of this file said "no copper under the coil":
  that was wrong. Their rule is no copper on layer 2 under the switch node, and no spare copper on top under
  the coil.
- **The RP2350 flash's first 100 nF (C15) is not at the flash.** It is underneath beside the chip's flash pins:
  3.3 mm of track, a via, the 3.3 V layer and a second via from the flash's supply pad, about 6 mm. Lanes run
  under the whole flash, so no via fits nearer. **Put right 2026-11-30, decided by David: a second 100 nF
  (C85) on the top face, 1.24 mm from the flash's supply pad.** It needs no via: its supply end sits on the
  pad's own track, and its ground end runs back under the flash's edge, between pads 8 and 7, into the flash's
  ground paddle. For the reviewer: that paddle reaches the ground layer through one via, at the flash's far
  side (pad 4); no other via fits.
- The RP2350's six flash lines are not the same length: three are 2 to 6 mm, three are 10 to 12 mm and 0.12 mm
  wide. Raspberry Pi say "short"; no figure was checked.
- The P4's flash supply crosses the ground area under the P4 (11 mm, underneath). It cuts that area between its
  top and middle rows of ground vias; each part keeps vias of its own. Of pins 30 and 71, Espressif's own
  pin names (in megacondenser's symbol, now on the drawing) say 71 is the supply's output (VDDO_FLASH) and 30
  its way back in (VDD_FLASH_IO), as assumed when the track was drawn.
- **The RP2350 crystal's ground differs from Raspberry Pi's board**, for the reviewer. Theirs has a ground via
  beside each of the crystal's two ground pads, and ground copper on the top face round it. Ours has one
  ground via under the crystal's centre and a track through it joining the two pads: beside one pad BOOT and
  amp-enable run underneath, beside the other the debug lines do. Each load capacitor's ground end is about
  3 mm from that via. The script's own rule "no via under a crystal" is broken here on purpose, for a
  ground via only.
- The 5 V capacitor at the connector has its two ground vias 0.25 mm from the card's top edge. The ground
  layer stops 0.5 mm from the edge, so each via meets it with its lower half only. Other ground vias along
  that edge are the same.
- **The P4's crystal, against Espressif's rules**, for the reviewer. (1) The gap to the clock pins is 4.56 mm;
  they ask for at least 4.5, so the margin is 0.06 mm. (2) They ask for ground copper on both sides of the
  clock lines and ground vias along them. **Added 2026-11-30, decided by David** (`crystal_ground()`): a
  ground area on the top face round the crystal and both lines, and 11 ground vias through it, placed by a scan
  (15 ground vias within 2 mm of the lines now; there were 4). From the chip's pins to the 0R links the lines
  still have no ground beside them: the neighbouring pins' lines leave no room. Picture: `img/crystal_ground.png`. (3) The crystal's output pad is
  0.5 mm from the codec's I2C data line, which runs past it for 1.4 mm. (4) The P4's reset line runs 1 mm
  from the clock input for 2 mm, and crosses under both 0R links on the underside, with the ground layer
  between. (5) The input line is the longer of the two (2 + 6.4 mm against 3.3 + 5 mm). Turning the crystal
  the other way would shorten it, but then, by my sketch, the output runs 0.45 mm from that I2C line.
- **The RP2350's spare pin GPIO22 (pin 34) is left unused, and its test pad (was TP15) was taken out.** Decided
  by David, 2026-11-30. No line can leave that pin. On the top face it is shut in: the link's vias stand above
  and below its track, and amp-enable's track runs past 2 mm out. A via inside that pocket has no place
  underneath: a link track, or one of two long lines to the connector, lies under every spot. A script tried
  every spot there on a 0.01 mm grid, on both faces: the best leaves 0.05 mm to its neighbours, and the rule
  is 0.1. Freeing the pin would mean drawing the link's five lines again. The other spare pin, GPIO25, has
  its pad (TP16). The number TP15 is not used again.
- **Two supply test pads were taken out: the codec's 3.3 V (was TP3) and the RP2350's 1.1 V (was TP5).** Decided
  by David, 2026-11-30. Both stood in the row at the far end, and each one's supply lives at the other end of
  the card: 52 mm and 41 mm away. A track that long would hang an aerial on a supply that has to be quiet (the
  codec's) or on the output of a switching regulator that Raspberry Pi say to keep compact (the RP2350's). The
  audio corner has no room for a pad; by the RP2350's regulator no clean place was found (not every spot was
  tried). **Measure them here instead**, on pads nearly as large as a test pad: the codec's 3.3 V on its
  10 uF capacitor (C59, top face, 0.9 x 0.95 mm), the RP2350's 1.1 V on the marked end of its coil (L1, top
  face, 0.7 x 1.7 mm). The numbers TP3 and TP5 are not used again, and their two places in the upper row are
  empty, so every other pad kept its name and its place.
- **The P4's serial test pads, TX and RX (TP10, TP11), stand between the two chips, not in the rows at the
  far end.** Decided by David, 2026-11-30. In the rows no line could reach them: their two lines are the
  middle two of the link's four lanes. At the chip a line can only leave the lanes by going on east (only
  the top lane can: READY did) or by a via beside its pin, and beside these two pins every place a via
  could stand is taken. Further back along the card the two lines are shut in on top by the audio I2C pair
  and underneath by the P4's reset line. So a serial adapter takes TX and RX between the chips and ground
  from a ground pad at the far end, about 39 mm away, or from the connector. Two places in the lower row at the
  far end are empty.
- IO0's track passes between the supervisor's pads with 0.12 mm each side (the rule is 0.1). BOOT's track
  cuts the ground area under the P4 once more, beside the flash's supply; each part of it keeps ground vias.
  EN, the P4's reset, is now 42 mm longer, along the card's lower edge; it has 1 uF at the chip.
- The P4's USB pair: D+ is 4.4 mm longer than D-, and the pair starts under the 1.1 V area on layer 3 and
  crosses that area's edge at the resistors. Neither matters at full speed (12 Mbit/s). It would at high
  speed, which this port does not do. The USB supply pin's 4.7 uF reaches the 3.3 V layer through one via.
- **Pin 91's 1.1 V comes through a neck in the 1.1 V area about 0.45 mm wide and 0.8 mm long**, between the
  converter's feedback via and the corner of the 3.3 V area, then a strip 0.5 mm wide under the chip's
  left-hand pins. My estimate is a few milliohm; not measured. Its 100 nF is 0.6 mm from the via. Pins 26 and
  76 have wide paths. **For the reviewer.**
- The memory supply's track from pin 72's capacitor to pin 59's capacitors is 0.15 mm wide and 4 mm long:
  nothing wider passes between the boot resistors and the two vias above them. Pin 54's 0R has one via to
  the 1.1 V area.
- The codec's ADC reference reaches its 10 uF capacitor by a 5 mm track (its 100 nF is at the pin). Short would
  be better; the short way is where the corner's two ground vias stand.
- The P4's card lines are 48.6 to 51.0 mm on the card (measured), plus the face board's. Espressif ask for
  50.8 mm in all. See "The memory card's speed" above: the fast 3.3 V mode is the target.
- The supervisor (APX803) is marked "not for new designs" by its maker. In stock today.
- The 40 MHz crystal's load capacitors (22 pF) follow megacondenser v5; Espressif give no figure.
- **Part heights: checked 2026-11-30.** Nothing under the card is over 1.45 mm (two 10 uF capacitors and the
  codec's regulator), against the 1.5 mm limit; on top the tallest is 1.8 mm, against 4.2 mm. The tall parts'
  figures are from their makers' sheets. The table is in `CHECKLISTS.md`, "Part heights".
- **Parts at JLCPCB, looked up 2026-11-30 and 2026-12-01** (`check_stock.py`; nothing ordered). All 37 kinds of
  bought part are listed. One had no stock that day: the P4 itself (ESP32-P4NRW32X). The reset supervisor had 620. See
  `CHECKLISTS.md`, "At the shop". **For David, before an order.**
- JLCPCB can only bevel the edge on a panel of 50 x 50 mm or more, at 30 or 45 degrees (the standard says 20).
