# Core module study: a plug-in "motherboard" for the Boib

Written 2026-11-28. A design study, not a board. Nothing is ordered. No existing board is changed.

How to read it: the first two pages are for David. The rest is for whoever builds it.

Every number says where it came from. **"Looked up"** means read from the maker's page or datasheet on
2026-11-28. **"Estimate"** and **"not checked"** mean exactly that.

---

## The short version

**1. Which connector? An M.2 socket.**
The core is a thin card. It slides into a socket on the back of the face board and one screw holds it. No
soldering to fit it, none to take it out. The socket costs about $0.50 and JLCPCB fits it.

**2. Which processors? Both, on one card (David, 2026-11-28).**
The RP2350 runs everything you see and touch: screen, keys, encoder, LEDs, USB. The ESP32-P4 is the sound
engine. It takes commands from the RP2350 and owns the codec, the amp and the card. The link between them
stays inside the card.

The card is meant as a motherboard for any device that needs a good interface and good sound, not only the
Boib. So the connector carries **jobs** (a screen bus, a key bus, audio in and out, a card, USB), not every pin
of both chips.

**3. Go ahead? Yes, but in this order.**
First build v4b and listen to it. The core copies v4b's audio circuit, and v4b's noise fix has not been heard
yet. Prove the P4 sound engine on a bench board. Then build one core card and a small test board. Only then
design a face board round it.

**What it costs you:**

| Cost | Detail |
|---|---|
| A second firmware | The P4's sound firmware does not exist yet. `firmware/p4bench` is only a speed test. This is the biggest job in the whole plan |
| Keys through an expander | The keys are read through a small chip on the face board (an "I2C expander": a chip that reads 16 switches and reports them over two wires). An M.2 socket has 67 contacts and direct keys would need about 75 |
| Money | About $44 a card at 5 (estimate), against $15.50 for a Stamp XL plus its memory chip. Two chips, parts on both sides, and JLCPCB's dearer Standard assembly |
| Risk | Two processor circuits that have never been built here, on one small card. The P4 chip was out of stock on 2026-11-28 |

**What you get:**

| Gain | Detail |
|---|---|
| Easy to attach | Slide in, one screw. Move one core between face boards in a minute |
| A quiet audio section, done once | Codec, its own regulator and the amp sit together on the core over one unbroken ground layer. The pin list keeps the analogue contacts away from the noisy ones (see "Noise") |
| Simple face boards | No processor and no codec to route. Keys, screen, jacks and a socket |
| Sound power | The P4 is far faster than the RP2350, which was near its limit at full sound quality |
| A reusable motherboard | Any device with a screen, some keys and audio can be a new face board on the same card |

---

## Questions for David

In the order they block the work. One decision each. My recommendation is in bold.

| # | Question | Recommendation |
|---|---|---|
| 1 | Connector: M.2 socket, soldered castellated pads, or a mezzanine pair? | **DECIDED by David, 2026-11-28: M.2 socket.** Castellated pads were weighed and dropped: about $38 more per order, and a soldered core cannot move between face boards |
| 2 | Processor plan? | **DECIDED by David, 2026-11-28: one card with both chips.** RP2350 for the interface, ESP32-P4 for sound |
| 2a | Which RP2350? With the keys on an expander it needs 27 pins | **DECIDED by David, 2026-11-28: RP2350A** (30 pins, 7 x 7 mm, not 10 x 10). It needs no PSRAM: samples live in the P4's 32 MB |
| 3 | May the keys go through an expander chip on the face board? This is the one firmware change | **DECIDED by David, 2026-11-28: yes, the expander.** A key grid and "direct keys with no spares" were weighed and dropped: both leave 12 ground contacts, not 17 |
| 4 | microSD: on the face or on the core? | **DECIDED by David, 2026-11-28: on the face**, at the case wall where it is now. It belongs to the P4, on six contacts, in its fast 4-bit mode. **David, 2026-11-30: the card is quite an important part; high speeds should be possible. DECIDED by David the same day: about 20 MB/s is enough** (the fast 3.3 V mode, 40 MHz; the 1.8 V modes stay shut off). What was done for it, and what each speed would cost: `hardware/core/CHECKLISTS.md`, "The memory card's speed" |
| 5 | USB socket: on the face or on the core? | **DECIDED by David, 2026-11-28: on the face.** The socket has to be at the case wall. The data pair crossing the connector is fine at the RP2350's speed |
| 6 | Microphone? | **DECIDED by David, 2026-11-28: dropped.** No contacts kept for it. Line in is the only input. Its two contacts became one more ground and one spare pin |
| 7 | Battery? | **DECIDED by David, 2026-11-28: not on the core.** A future face board makes 5 V from a battery itself. One contact is kept so the core can measure battery level |
| 8 | Must the first face board fit the existing case and LED board? | **DECIDED by David, 2026-11-28: "same case within reason, same vibe at least".** Keep the look: outline, key layout, screen, LED grid, knob. The case may change where the card needs it (tray depth, posts under the board, the LED board's header pins). Any such change is named, not made silently |
| 9 | First face board with 2 layers or 4? | **DECIDED by David, 2026-11-28: 4 layers for the first one** (about $22 more per order of 5). It gives the audio tracks unbroken ground. Try 2 layers once the 4-layer one has been heard |
| 10 | The name | Yours to pick. This document says "core" and "face" |

---

## 1. The partition

```
            FACE BOARD (any device)                                  CORE CARD (plugs in)
 ┌─────────────────────────────────────────┐          ┌──────────────────────────────────────────────┐
 │ USB-C ── fuse ── switch ──┬── 5 V ──────┼───5V────►│ 3.3 V converter ─┬─► both chips               │
 │                           └─ LED supply │          │                  └─► 3V3_OUT back to the face │
 │                                         │          │                                              │
 │  INTERFACE SIDE                         │          │  RP2350 (interface)                          │
 │   Screen ◄──────────────────────────────┼──────────┤   + flash + crystal                          │
 │   LEDs ◄── level shifter ◄──────────────┼──────────┤                                              │
 │   Encoder ──────────────────────────────┼─────────►│                                              │
 │   Keys ─► expander ── I2C ──────────────┼─────────►│        │ link: serial pair, READY,           │
 │   USB data ─────────────────────────────┼──────────┤        │ and the RP2350 can reset and        │
 │   RESET, BOOT, debug ───────────────────┼──────────┤        ▼ load the P4                         │
 │                                         │          │                                              │
 │  SOUND SIDE                             │          │  ESP32-P4 (sound engine)                     │
 │   microSD slot ─────────────────────────┼──────────┤   + flash + crystal + its 1.1 V supply       │
 │   Headphone jack ◄──────────────────────┼──────────┤   │ I2S + I2C (never leave the card)         │
 │   Line-in jack ─────────────────────────┼─────────►│   codec ES8388 + quiet regulator             │
 │   Speaker ◄─────────────────────────────┼──────────┤   speaker amp                                │
 └─────────────────────────────────────────┘          └──────────────────────────────────────────────┘
```

Who owns what, as the hardware plan's section 17 set out on 2026-11-14:

| Chip | Owns |
|---|---|
| RP2350 | Screen, keys (through the expander), encoder, LED data, USB, the face board's I2C bus, a spare serial pair |
| ESP32-P4 | Codec (I2S and its own I2C), amp enable, headphone detect, the microSD card, all sound and sample memory |
| The link (inside the card) | A serial pair on the P4's UART0, which is also how the P4 takes new firmware. A READY line from the P4. The RP2350 holds the P4's reset and boot pins, so it can restart it and load it |

The RP2350 contacts are plain pins. The Boib uses thirteen of them as a parallel screen bus. Another device
could use the same thirteen for an SPI screen and ten more buttons. Only the firmware changes.

Every part of v4b:

| Part of v4b | Goes on | Why |
|---|---|---|
| RP2350, its flash, 12 MHz crystal, core supply coil | Core | No PSRAM needed now |
| **New:** ESP32-P4 (32 MB memory inside), 16 MB flash, 40 MHz crystal, its 1.1 V converter, reset supervisor | Core | The circuit is `hardware/v5`'s, which passed its checks but was never built |
| 3.3 V supply | Core | One converter for both chips. The core also feeds the face (3V3_OUT) |
| ES8388 codec and all its capacitors | Core | Keeps the fast audio clocks (I2S) off the connector |
| Quiet regulator for the codec (LP5907) | Core | Must sit beside the codec |
| Headphone coupling capacitors (2 x 100 uF), headphone-detect pull-up and filter | Core | The audio circuit is then complete and testable on the core alone |
| Speaker amp NS4150B, its 2 x 100 uF, its two beads | Core | You asked for it there. See risk 2 for the other choice |
| Display series resistors (10) | Core | They belong at the driving end of the lines |
| I2C pull-ups | Core | One pair, at the source |
| Screen connector, backlight transistor | Face | |
| 14 keys, encoder | Face | |
| **New:** I2C expander for the keys | Face | See section 3 |
| LED board headers, level shifter, LED supply bead and 4 x 100 uF | Face | LED current never touches the core |
| Headphone and line-in jacks | Face | |
| Speaker connector | Face | |
| microSD slot | Face (question 4) | The case already has its slot at the wall |
| USB-C socket, its protection, fuse, power switch and transistor | Face (question 5) | Must be at the case wall |
| RESET and BOOT buttons | Face | The case has pinholes for them. The core also has pads for both |
| Microphone | Nowhere | Dropped (question 6) |

---

## 2. The connector

Terms, once:

- **Castellated**: half-holes along a module's edge, so it can be soldered flat onto another board. The Stamp XL
  is fitted this way.
- **M.2 card edge**: the card's own edge has gold contacts and pushes into a socket. Laptops hold SSDs this way.
  SparkFun's MicroMod boards use the same socket with their own pin list. We would use our own pin list too.
- **Mezzanine pair**: two small connectors, one on each board, that press together face to face. The Raspberry Pi
  Compute Module 4 uses these.

| | M.2 socket (key E) | Castellated edge | Mezzanine (Hirose DF40, as the CM4) |
|---|---|---|---|
| Contacts | **67** (75 positions, 8 lost to the key) | About 100 on a 45 x 25 mm module at 1.27 mm pitch (calculated) | 100 per connector |
| Current per contact | 0.5 A | No published rating found | 0.3 A |
| Rated plug-ins | 60 | Soldered: none | 30 |
| Height above the face board | Card top at 3.3 mm with the 4.2 mm socket. 4.2 mm left for parts in the 7.5 mm | Lowest: module thickness plus its parts | 1.5 or 3.0 mm gap, plus the card and its parts |
| Parts allowed under the card | The gap is 2.48 mm, shared by both boards. Our card has parts up to 1.5 mm on its underside, so the face board stays bare there. (A card with a bare underside allows 1.9 mm on the face board) | None | None at 1.5 mm; 1.5 mm at 3.0 mm |
| Connector cost | $0.53 (LOTES APCI0108-P001A, LCSC C841659, 1,368 in stock) or $1.58 (TE 2199230-4, C2977809, 2,210 in stock) | $0 | $1.03 + $1.71. The module-side part had **5 in stock**; the 3 mm part was out of stock |
| JLCPCB board surcharge | **$0** for gold fingers and bevel | **About $38 per order** | $0 |
| Board thickness forced | 0.8 mm (same price as 1.6 mm) | Any from 0.6 mm | Any |
| JLCPCB assembly | Standard only (gold fingers) | Standard only | Standard (0.4 mm pitch; JLC's rule for connectors not found) |
| Fit at home | Slide in, press down, one M2.5 screw | Solder about 60 to 100 pads with an iron | Press together, add 2 to 4 screws |
| Remove at home | Undo the screw | Hot air on every pad at once. Realistically: no | Prise apart carefully. Only 30 times |
| Test the core alone | Plug it into a test board | Needs a spring-pin jig | Plug it into a test board |
| Keys can stay on their own pins | **No** (67 is not enough) | Yes | Yes |
| What holds it | The socket and one screw | Solder | Screws and standoffs; the connector alone is weak |

All figures looked up on 2026-11-28 except those marked. Sources are at the end.

**Recommendation: M.2.** Reasons, in order:

1. You asked for something easily attached. Only M.2 is truly tool-in-hand easy, both ways.
2. A core that unplugs is what makes "face boards change often" cheap: one proven core moves from board to board.
   A soldered module is spent on the first board it goes on.
3. It is the cheapest at JLCPCB. Castellations add about $38 to every order.
4. The key slot splits the edge into a short part (23 contacts) and a long part (44). That gap is useful: the
   analogue audio gets the short part to itself.

What M.2 costs: 67 contacts. That forces the keys through an expander (section 3). If you would rather keep
every key on its own pin and change no firmware at all, the answer is castellated pads, and you give up easy
removal.

**Things that turned out different from the brief:**

| The brief said | What was found |
|---|---|
| An M.2 card must have a bevelled edge | The standard asks for 20 degrees. JLCPCB offers 30 or 45 only. SparkFun orders 45 and reports it works |
| | JLCPCB will only bevel a board or panel of **50 x 50 mm or more**. A 22 mm wide card must be ordered as a panel of three |
| | JLCPCB's Standard assembly needs 70 x 70 mm or more, with edge rails. Same answer: a panel |
| 0.8 mm thick | Confirmed by SparkFun and secondary sources. The standard itself is behind a paywall: **not read** |
| 67 contacts at 0.5 mm pitch | Confirmed (TE's M.2 guide) |
| 7.5 mm under the board, tallest part 5.2 mm | Confirmed in `hardware/case/README.md` |

Not confirmed anywhere: how accurately JLCPCB cuts the key slot, and whether 0.5 mm pitch gold fingers are
within their rules. **Order three bare cards and try them in a socket before paying for assembly.**

---

## 3. The pin list

### Why 67 is not enough for direct keys

| Group | Contacts |
|---|---|
| Screen | 13 |
| Keys, encoder | 17 |
| LED data | 1 |
| Card (6 lines for both chips, plus detect) | 7 |
| USB | 2 |
| Analogue audio (speaker lines doubled for current) | 10 |
| RESET, BOOT, two debug | 4 |
| I2C, UART | 4 |
| Power (5 V x 3, 3.3 V x 2) | 5 |
| Grounds, at the least | 12 |
| **Total** | **75** |

Three ways to lose eight or more:

| Choice | Saves | Cost to the firmware | Verdict |
|---|---|---|---|
| **Keys, encoder push and card detect through an I2C expander on the face** (as v5s planned) | 15 | A small new driver in `controls.c`. Reading takes about 0.1 ms: far below anything a finger can feel (calculated, not measured) | **Chosen.** Bonus: the key count is no longer part of the connector |
| Keys as a 4 x 4 grid with diodes | 7 | Almost none: `controls.c` still has the grid code from v3 | Not enough on its own. Leaves too few grounds |
| Screen on SPI instead of 8 parallel lines | 7 | New display driver. Speed: 8080 sends a frame in 7.7 ms (hardware plan, section 5). SPI at the ST7789's top clock of about 62 MHz would take about 15 ms, and slower in practice, so tear-free drawing gets harder (calculated from memory of the datasheet, **not checked**). Whether this panel's ribbon even offers SPI: **not checked** | No. The screen works. Leave it alone |

### The list

**Revised 2026-11-28 during layout.** The first list here was a proposal made before any part was placed. Once
the chips had places, the order was changed so that every group of contacts sits beside the part it serves.
The principles are the same. What changed:

| Change | Why |
|---|---|
| The speaker contacts moved next to the key, beside the analogue part | The amp now sits beside the codec, so the quiet pair between them is 4 mm, and the switching outputs go straight out |
| **New: two contacts for "audio 5 V" (5V_AUDIO)** | The amp and the codec's regulator get their own feed. The face board joins it to 5 V at the USB socket. Logic 5 V drops from three contacts to two |
| The screen lines are in the RP2350's own pin order, all on the top face | They run from chip to contact without crossing |
| The card (SD) lines are in the P4's pin order | The same |
| Battery sense and the spare pin stay; the microphone's two are gone | As decided |

The list itself is `hardware/core/PINS.md`, written by a script from the circuit so the two cannot drift apart.
In short:

| Contacts | What |
|---|---|
| 1 to 23, top face | Line in L and R, headphones L and R, headphone detect, each between grounds |
| 1 to 23, underneath | Quiet lines: BOOT, RESET, debug pair, encoder, key interrupt, battery sense, spare |
| 32 to 39 | Speaker (two contacts each side), audio 5 V (two), ground (two) |
| 40 to 67, top face | Screen: D0 to D7, TE, WR, DC, CS. I2C for the face board |
| 40 to 67, underneath | LED data, backlight, USB pair, spare serial pair, the card's six lines with ground each side of its clock |
| 68 to 75 | 3.3 V out (two), logic 5 V in (two), ground (four) |

Count: 44 signals, 6 power, 17 ground.

Things to know about this list:

- **It carries jobs, not chips.** 44 signal contacts. The two chips have about 85 pins between them. What a
  face board cannot reach: the audio clocks, the codec's control bus, the link, the P4's spare pins.
- **There is one free contact** (pin 2). Beyond that, growth goes on the I2C bus (more expanders, more encoders' buttons) or the
  spare serial pair. That is the price of M.2.
- **The face board's I2C bus is the RP2350's own.** The codec's bus is the P4's and stays on the card. So no
  key traffic runs beside the codec, and the two chips never share a bus.
- **Inside the card, RP2350**: the link on GPIO19 (P4 reset), 20 (serial out), 21 (serial in), 23 (P4 boot),
  24 (READY). GPIO22 and 25 are spare and get test pads. (Changed during layout, 2026-11-30, decided by David: GPIO25 has its pad; GPIO22 has none and is left unused, because no line can leave its pin without drawing the link again.) (Order changed during layout, 2026-11-29, so the
  five lines leave the RP2350 in the order they reach the P4 and never cross.)
- **Inside the card, P4**: I2S on GPIO47 to 51, codec I2C on 52 and 53, amp enable on 45, link on 37 and 38,
  boot on 35. (Changed during layout: these pins face the codec. Any P4 pin can carry I2S: checked.) Its own USB pair (GPIO24, 25) goes to test pads, for loading and debugging it directly.
- **All RP2350 pins used are below 30**, so they fit the RP2350A: 23 to the connector, 5 for the link, 2 spare.
- **Two serial ports are needed, and they fit.** The link uses UART1 on GPIO20 and 21. The spare pair for
  MIDI uses UART0 on GPIO28 and 29. I2C0 on GPIO12 and 13 and the analogue inputs on GPIO26 and 27 are valid on
  the RP2350A. Source: the Pico SDK's pin table, looked up 2026-11-28. The datasheet itself was **not read**.
- **Currents are estimates**, not measurements. 3.3 V load: P4 at least 380 mA (Espressif's figure), RP2350 about
  50 mA, face up to 300 mA. That is about 0.6 A at 5 V. Add the amp at 0.6 A peak: **about 0.6 A** on the two logic 5 V
  contacts (1 A together) and **0.6 A peak** on the two audio 5 V contacts.
- **The pin choices are a paper exercise.** No schematic exists for this card.

---

## 4. Firmware impact

There is no "unchanged firmware" outcome with two chips. This is the honest list.

**RP2350 side** (`firmware/ui/src/`)

| Area | Change |
|---|---|
| Screen, LEDs, encoder turn, USB | Two pin numbers: the screen's TE moves from GPIO12 to 8, the backlight from 13 to 15 (changed during layout, so the screen lines run straight). The rest as v4 |
| Keys, encoder push | New: read from the expander over I2C when KEY_INT goes low (`controls.c`) |
| Sound | Removed from this chip. The app runs in its "remote sound" mode (`APP_SOUND_REMOTE`), which exists and was used with the Daisy Pod |
| Link | `link.c` exists, written for the Daisy Seed: framed messages over a serial pair, with a ready line. It needs pointing at the P4 and its message set extending (levels, waveform pictures and file lists coming back) |
| Card, codec, PSRAM, I2S | Dropped from this build (`sd_spi.c`, `es8388.c`, `psram.c`, `i2s_*.c`) |
| Loading the P4 | New: the RP2350 restarts the P4 into its loader and passes a firmware file through. Until that works, load the P4 through its own USB pads. The plan for this is in [firmware-plan.md](firmware-plan.md) (2026-12-01) |

**P4 side** (does not exist)

| Area | Work |
|---|---|
| Sound engines | Port from the RP2350 build to ESP-IDF. `firmware/p4bench` ran them only as a speed test |
| Codec | ES8388 driver. Espressif publish one; v5 chose the P4 pins their examples use |
| Card and samples | The P4's 4-bit card interface and its 32 MB memory, replacing SPI and the 8 MB PSRAM |
| Sequencer timing | Moves to the P4, as section 17 of the hardware plan decided |
| Link | The other end of `link.c` |

I have not sized the P4 work. It is the largest item in this plan and should be proved on a bench before a card
is ordered (section 9).

---

## 5. Noise: what the design does about it

You asked for best practice on audio noise. This is the list the core and the pin list are built on.

| Practice | How it is met |
|---|---|
| Keep fast clocks away from analogue signals | I2S, the codec clock and the codec's control bus never leave the core |
| Keep the two processors' noise away from the codec | On the card: codec at the connector's analogue corner, the P4's 1.1 V converter and the 3.3 V converter at the far end. Both are switching supplies and are the new noise sources this card adds |
| One unbroken ground layer, not a split one | Both boards. Quiet and noisy parts are kept apart by where they are placed, not by cutting the ground. v4 already works this way |
| Give the codec its own clean supply | v4b's LP5907 regulator comes across unchanged, right beside the codec |
| A ground contact beside every sensitive signal | Both line-in and both headphone contacts each have ground either side. (Since layout, 2026-11-30, decided by David: four of those ground contacts, 7, 11, 15 and 19, are ground on the face board only. No via fits behind them on the card, so the card joins them to nothing; the face board must ground them. They screen as before) |
| Put only quiet lines opposite analogue ones | Across the 0.8 mm card from the analogue contacts sit BOOT, RESET, the battery sense, the knob and the debug lines. None of them moves while audio plays, except when the knob turns |
| Keep the noisiest contacts furthest away | The speaker's switching outputs and 5 V are at pin 67 to 75. The nearest input, line in, is at pin 7. That is about 15 mm and the key slot between them |
| Heavy currents take their own path | LED current goes USB socket to LEDs on the face and never crosses the connector. The amp's 5 V has its own three contacts with grounds beside them |
| Short analogue tracks on the face | The socket's analogue end points at the jacks. v4b's line-in runs 30 mm beside the screen's data lines; this layout must not |
| Codec at the connector end of the card | Its analogue pins a few millimetres from pins 1 to 23. The 3.3 V converter and its coil at the far end, by the screw |
| Slow edges on the screen bus | Series resistors on the core; 4 mA drive and slow slew in firmware, as the hardware plan already asks |

**What is not known.** Whether v4b's quiet supply cured the noise David heard. v4b's own README says so: "nothing
was measured". The core must not freeze its audio section until a v4b has been listened to.

---

## 6. The risks

| # | Risk | What I would do |
|---|---|---|
| 1 | Analogue audio next to the screen bus and LED data in one connector | The pin layout above. On the face: analogue tracks on the side of the board away from the screen lines, over ground. Measure the noise floor on the test board with the screen running before the face board is designed |
| 2 | The speaker amp's switching output through the contacts | Two contacts per side (0.6 A peak on 1.0 A of contacts). Beads on the core at the amp, as v4b. On the face, run the two tracks side by side to the speaker connector (v4b's README notes they are 3 to 6 mm apart and should be a pair). **The other choice**: move the amp to the face. Then only a quiet signal pair crosses. I kept it on the core because you listed it there and the circuit is proven as one block. If the test board shows speaker noise in the line input, move it |
| 3 | LED current | It does not cross the core at all. USB socket, fuse, switch, LED supply and LEDs are all on the face. Firmware caps the LEDs at 150 mA today (`leds.c`); all 108 at full white would be far more |
| 4 | The USB pair across the connector | Full speed only (12 Mbit/s: Raspberry Pi's hardware design guide, section 5.1). 27 ohm resistors on the core by the chip. Keep the pair together, same length, over ground, on both boards. Raspberry Pi ask for 90 ohm; on the 4-layer face that is practical. v6's pair was 99 mm with 7 vias and judged acceptable: this will be shorter and tidier. PCs carry faster USB through this same socket type (from memory, **not looked up**) |
| 5 | Supply and heat under the processors | The core has no key holes or LED headers to dodge, so the 3.3 V layer under the chip can be whole: v6's weak point. Follow Raspberry Pi's reference layout for the core supply exactly, with the coil they specify (v6 has the part numbers). The RP2350 runs cool (**not measured**). The P4 draws much more: at least 380 mA at 3.3 V by Espressif's figure, so over a watt on a 22 mm card. **Not checked.** It may need copper area or a pad to the case |
| 6 | Two processor circuits, neither ever built here, on one first card | v6 (RP2350) and v5 (P4) both stopped before a board was made. Before ordering: a review by a person of each, against Raspberry Pi's and Espressif's checklists. Lay the card out so each half can be tested alone: the RP2350 half must start and show a picture with the P4 held in reset |
| 6a | The P4 is a fine-pitch chip (0.35 mm) with 32 capacitors round it | Follow v5's placement rules: its converter and coil beside it, the 40 MHz crystal 5 mm away with no vias on its tracks. It will take both sides of the card |
| 6b | Total current | About 1.2 A peak at 5 V (estimate). A plain USB port gives 0.5 A, and the hardware plan asked for the device to work at that. With the P4 it will not, with the speaker loud. Needs a USB-C port or charger that gives 1.5 A; the face board can read what the port offers |
| 7 | JLCPCB cannot cut the card edge well enough | Order three bare cards first (about $25) and try them in a $0.50 socket |
| 8 | Parts out of stock | The ESP32-P4NRW32X was **out of stock** at LCSC and JLCPCB on 2026-11-28: pre-order, at least 2. No card can be built until it arrives. (The PSRAM that was also out of stock is no longer needed) |
| 9 | Fitting and testing | Nobody solders the core to anything. JLCPCB assembles it; you plug it into the test board. Test pads on the core for the supplies and for the P4 (reset, boot, its serial port and its USB). (Changed during layout, 2026-11-30, both decided by David: of the supplies, 5 V, 3.3 V and the P4's 1.1 V have pads; the codec's 3.3 V and the RP2350's 1.1 V do not, because those supplies are at the other end of the card from the pads. The P4's two serial pads stand between the two chips, not with the rest. The core's README says why and where to measure instead.) None for the RP2350's RESET, BOOT or debug pair: those are on contacts 16 to 22 (decided by David, 2026-11-29, during layout). Bring-up firmware: the RP2350 side can use today's app in remote-sound mode. The P4 side needs a small test program (codec tone, card read): Espressif's examples are the start |
| 10 | The socket wears | 60 plug-ins rated. Plenty for development. Not a part to hot-swap daily |
| 11 | The hold-down screw | SparkFun use a solder-on M2.5 standoff, Würth 9774025151R. LCSC does not stock it and had no 2.5 mm tall M2.5 equivalent. Buy it elsewhere and solder by hand, or let a post in the printed tray hold the card's end. To settle with the case |
| 12 | RP2350 version | Neither LCSC nor JLCPCB says whether they ship the A2 or A4 version. v4's firmware rules already avoid the A2 fault (no internal pull-downs), so either works |

---

## 7. Size and cost

**Outline: 22 x 80 mm**, 0.8 mm thick, 4 layers. This is the M.2 "2280" size, the one most SSDs use. Parts on
both sides.

**Trial placement, done 2026-11-28** (`hardware/core/README.md`, script `hardware/tools/core/trial_place.py`).
The real footprints from the v5 and v6 boards, 167 parts, packed by a script:

| Card | Result |
|---|---|
| 22 x 80 mm | **Everything fits.** Top side 39% covered, underside 17%. KiCad's check: no part overlaps another |
| 22 x 60 mm | One part left over (the P4's flash chip), and the top side is 49% covered. Too tight |

What that proves: the parts fit, with the tall ones on top and nothing over 1.5 mm underneath. What it does not
prove: that the tracks fit. The P4 has 104 pins to bring out on a 22 mm card. The room left over is a good
sign, no more.

**Where it sits.** On the back, under the LED grid, where the Stamp XL is now (x 59 to 109, y 48 to 77). Socket
at the left end with its analogue end uppermost, towards the jacks. The card runs to the right. The LED board's
header pins (x 55.6 and 112.1) are 56.5 mm apart, so an 80 mm card passes over both rows: they must be trimmed
well below the card, and the card's underside there kept clear. The back is 120 mm wide, so 80 mm fits
between the screen connector and the encoder only if the socket starts near x 30. **To settle in layout.**

**Height.** Socket 4.2 mm. Card underside 2.5 mm above the face board, top at 3.3 mm. Parts up to 4.2 mm on top
still clear the 7.5 mm. The jacks at 5.2 mm stay the tallest thing.

**Cost for 5, estimates built from looked-up prices.** No assembly quote was obtained (JLCPCB wants the files
first).

| | Core card x 5 | Notes |
|---|---|---|
| Boards: panel of 3 or more, 4-layer, 0.8 mm, ENIG, bevel | about $30 | A 40 x 28 mm 4-layer ENIG board is $24.80. Panel price not quoted |
| Assembly set-up, Standard, two sides | $51.12 + $16.42 stencils | |
| Loading fee, about 30 part types (a guess until there is a parts list) | about $46 | $1.53 each |
| Parts, about $15.50 a card | about $78 | P4 $5.41 (list price, none in stock), two flash chips $3.74, codec $0.94, RP2350A $1.24, crystals about $0.80 (40 MHz one **not looked up**), amp and regulators $0.45, small parts about $3 (estimate) |
| **Total** | **about $220, or $44 a card** | |

| Per device, at 5 | v4b today | Core + face |
|---|---|---|
| Processor part | Stamp XL $11.50 + PSRAM about $4 fitted by hand = $15.50 | Core, about $44 (about $15.50 of it parts) |
| Main board, bare | 4-layer: $31.10 for 5 | 4-layer the same, or 2-layer: $8.80 for 5 |
| Extra parts on the face | | Socket $0.53, expander (**price and LCSC number not looked up**), standoff |

So: **it costs more at five boards, not less.** It gets cheaper per device only when one core serves several face
boards, or at higher numbers where the set-up fees spread out.

### Economic or Standard assembly

JLCPCB has two assembly services. Economic is the cheap one. Rules looked up 2026-11-28.

| Rule | Economic | Standard |
|---|---|---|
| Set-up + stencil | $8.18 + $1.53 | $25.56 + $8.21 (one side) |
| Loading fee per part type | $3.07, extended parts only. Basic parts free | $1.53, every type |
| Sides | One | Both |
| Smallest pin spacing | 0.4 mm (BGA 0.5 mm) | 0.35 mm |
| Board size | 10 x 10 mm up | 70 x 70 mm up, with edge rails |
| Gold fingers or castellated holes | **Refused** | Allowed |

**The codec is not the problem.** The ES8388 is a QFN (a square chip with pads round its edge, 0.45 mm apart),
not a BGA (pads in a grid underneath). The RP2350A is a QFN at 0.4 mm and JLCPCB lists it for "Economic and Standard".

**The P4 is a problem.** Its pads are 0.35 mm apart, under Economic's 0.4 mm limit. JLCPCB marks it "Standard
only".

**The connector is a problem too.** Economic refuses gold-finger boards and castellated boards. So an M.2 core
and a castellated core both need Standard. Only a mezzanine connector would let the core use Economic, and it
needs parts on both sides, which Economic also refuses.

What that costs, for one order of 5 cores (estimate, about 30 part types of which about 12 are extended):

| | Economic (if it were allowed) | Standard |
|---|---|---|
| Set-up, stencil, loading | not possible: the P4's 0.35 mm pins need Standard anyway | about $114 with parts on two sides |

So with a P4 on the card, **Standard assembly is forced by the chip as well as by the connector.** Economic was
never open to this card. It is paid per order, not per card.

How to keep the whole thing affordable:

1. **The face board stays on Economic.** It has most of the parts (v4b has 97). Keep them all on the back, and
   use no castellations on it. The M.2 socket is an ordinary part.
2. **Two sides cannot be avoided on the core** (see "Outline"). That is $34 more set-up than one side.
3. **Use basic parts for the small stuff on the face**, where they are free to load. On the core it makes no
   difference: Standard charges for every type.
4. **Order cores rarely.** That is the point of the core: it does not change. Face boards change, and they are
   the cheap ones.

**JLCPCB traps found on the way:**

- Choosing 0.8 mm resets the finish to lead-free HASL. Pick ENIG again.
- The 2-layer quote inherits "plugged vias" and adds $16.62. Set it back to tented.
- Economic assembly refuses gold-finger and castellated boards. The core is always Standard.
- The face board can stay on Economic assembly (one side, no gold fingers), as long as all its parts are on the back.

**Parts, stock on 2026-11-28:**

| Part | LCSC | LCSC stock | JLCPCB stock | Price at 10 |
|---|---|---|---|---|
| RP2350A (QFN-60, 7 x 7 mm) | C42411118 | 5,635 | 5,637 | $1.24 |
| ES8388 | C365736 | 33,470 | 34,253 | $0.94 |
| NS4150B | C189961 | 133,690 | 134,050 | $0.15 |
| LP5907MFX-3.3 | C80670 | 45 | 4,307 | $0.16 |
| W25Q128JVSIQ | C97521 | 1 | 61,066 | $1.87 |
| TLV62569DBVR | C141836 | 437,945 | 437,928 | $0.07 |
| ABM8-272-T3 crystal | C20625731 | 5,910 | 5,909 | $0.40 |
| M.2 socket, LOTES APCI0108-P001A | C841659 | 1,368 | not checked | $0.53 at 1 |
| M.2 socket, TE 2199230-4 | C2977809 | 2,210 | not checked | $1.58 at 1 |
| ESP32-P4NRW32X | C54540373 | **0** | **0, pre-order** | about $5.40 list |

The older P4 chip (ESP32-P4NRW32) is being withdrawn by Espressif (their notice PCN202600801). The M5 Stamp-P4
on David's bench still carries it. The card must use the X part. Firmware for the two is built differently.

---

## 8. Compared with doing nothing

v4b already has a module: the Stamp XL carries the processor, flash, regulator and USB.

| | v4b as it is | Stamp XL + a small codec-and-amp daughter board | Two-chip core on M.2 |
|---|---|---|---|
| Sound power | The RP2350, near its limit at full quality | The same | The P4: far more |
| Processor and codec routing on the main board | Codec still there | Avoided | Avoided |
| Solder by hand | 60 pads + the PSRAM | 60 pads + PSRAM + a second module | Nothing |
| Remove and reuse | No | No | Yes |
| Firmware | Works today | Works today | RP2350 side mostly exists. P4 side to be written |
| New risk | None | Small | Two unbuilt processor circuits and a new firmware |

Honestly:

- **The daughter-board step is not worth doing.** It adds a soldered joint and no sound power.
- **v4b is the device that works, and it stays that way for a good while.** The two-chip card does not replace
  it soon: the P4 chip has to arrive and its firmware has to be written.
- **The two-chip card is worth it for what v4b cannot give:** much more sound power, an interface that never
  stutters because sound is on another chip, a card that unplugs, and a motherboard other devices can use.
- **The cheaper half-step** would be a card with only the RP2350 and the codec. It would run today's firmware
  and prove the connector, the audio layout and JLCPCB's card edge for about $31 a card. You have said you want
  both chips on one card; I name it only because it would retire half the risks before the P4 arrives. Your call.

---

## 9. Next steps, if yes

| Step | What | Proves |
|---|---|---|
| 1 | Build v4b as planned. Listen to it | The audio circuit the core will copy |
| 2 | Pre-order ESP32-P4NRW32X chips (your order, not mine). Check the wait | That the card can be built at all |
| 3 | On a P4 development board with the new chip version: the sound engines, the ES8388, the card. Then the link to a Pico running the interface | The P4 firmware and the link, before any card depends on them |
| 4 | On a breadboard: an expander chip and a few buttons on a Pico's I2C. Write the key driver | The key reading |
| 5 | ~~A trial placement of both chips on 22 x 80 mm~~ **Done 2026-11-28: the parts fit.** Since then: the circuit is written and checked against megacondenser's, and every part has a first place on the real card (`hardware/core/README.md`) | Still to prove: that the tracks fit |
| 6 | Order three bare 0.8 mm cards with only the edge contacts, and one socket | That JLCPCB's edge fits the socket |
| 7 | The core card, generated by scripts as `hardware/tools/v6/` does. KiCad's check clean, then a person's review of each chip's circuit | |
| 8 | With it, a **test board**: about 80 x 100 mm, socket, USB-C, screen connector, both jacks, speaker connector, card slot, expander with four buttons, encoder, every contact on a labelled pad | The core on its own. Noise floor with the screen and both chips running |
| 9 | Only then: the face board, in the existing outline for the existing case and LED board | |

New work goes in `hardware/core/` and `hardware/tools/core/`. Nothing in `hardware/v4*`, `v5*` or `v6*` changes.

---

## What was checked and what was not

**Read in the repository** (branch `v4b-unrouted`, which contains everything on `pico-central` plus later
work): hardware plan sections 12 and 15 to 17; the v4, v4b, v5, v5s and v6 READMEs; the case README's stack
table; `firmware/ui/src/pins_v4.h`, `controls.c`, `leds.c`.

**Looked up on 2026-11-28**: M.2 contact count, pitch, current, plug-in rating, socket heights; MicroMod's
socket, screw and fab notes; DF40 and CM4 figures; JLCPCB's rules and prices for castellations, gold fingers,
bevels, thickness and assembly; LCSC and JLCPCB stock and prices; Raspberry Pi's USB guidance; the ESP32-P4's
pin facts and its revision notice.

**Not checked, and it matters:**

- The M.2 standard itself (paywalled). Thickness and bevel come from SparkFun and secondary sources.
- JLCPCB's accuracy on the key slot and 0.5 mm gold fingers. Step 3 exists for this.
- Whether the tracks fit on the card. The parts do (trial placement); routing was not tried.
- Part heights in the trial placement. Typical figures from memory, not each datasheet.
- How much work the P4 firmware is.
- The RP2350A's pin functions against the datasheet. They were taken from the Pico SDK's table.
- Total current and the P4's heat. Both are sums from datasheets.
- An assembly quote. The cost table is built from the fee list.
- The expander's part number, price and stock.
- Which face of the card the odd pins are on, and so the exact contact order.
- The P4's pins in the list on a real schematic for this card (they come from v5's).
- Whether v4b's quiet supply works. Nobody has heard it yet.
- Screen-on-SPI speeds. From memory of the ST7789 datasheet.
- The card against the case model. Heights were added up by hand.

**Who has looked at this:** one agent wrote it; two research agents fetched the numbers. No person has reviewed
it. No schematic exists.

## Sources

- TE Connectivity M.2 (NGFF) guide and the 2199230-4 drawing: <https://www.farnell.com/datasheets/4130330.pdf>
- SparkFun, Designing with MicroMod: <https://learn.sparkfun.com/tutorials/designing-with-micromod/all>
- Raspberry Pi CM4 datasheet: <https://datasheets.raspberrypi.com/cm4/cm4-datasheet.pdf>
- Hirose DF40 catalogue: <https://cdn-shop.adafruit.com/product-files/2227/ed_DF40_20140305-337786.pdf>
- JLCPCB capabilities: <https://jlcpcb.com/capabilities/pcb-capabilities>, <https://jlcpcb.com/capabilities/pcb-assembly-capabilities>
- JLCPCB gold fingers: <https://jlcpcb.com/help/article/jlcpcb-gold-fingers>; assembly fees: <https://jlcpcb.com/help/article/pcb-assembly-price>
- Hardware design with RP2350: <https://pip-assets.raspberrypi.com/categories/1214-rp2350/documents/RP-008280-DS-2-hardware-design-with-rp2350.pdf>
- ESP32-P4 datasheet: <https://documentation.espressif.com/esp32-p4_datasheet_en.html>
- Solder Party RP2350 Stamp XL: <https://www.solder.party/docs/rp2350-stamp-xl/>, price at <https://lectronz.com/products/rp2350-stamp-xl>
- LCSC part pages: `https://www.lcsc.com/product-detail/<number>.html`
