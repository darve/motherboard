# A second core card: RP2350 + STM32H7 + 64 MB

Written 2026-12-02. This is a study, not a design. No circuit is drawn and no board exists.

**ON HOLD. David, 2026-12-02, after reading it: "hold fire on the ST board."** The P4 goes on a breadboard
first, to be measured and played with. Nothing below is being worked on.

David, the same day: "design a similar board that is the RP2350 and STM board instead of the P4. Ideally it
would also have at least 64 MB of fast RAM... take our time to make something that is likely to work first
time and be powerful as hell."

**In short: it can be done, with parts that are on the shelf today.** An STM32H743 beside a 64 MB memory chip,
on the same card outline and the same 67 contacts, so it plugs into the same face board as the P4 card. It
needs six copper layers where the P4 card has four, and its parts cost about $58 a card where the P4 card's
cost about $15.50.

**One thing to know first: it matches the P4. It does not beat it.** One of its cores is about 1.75 times as
fast as one P4 core. The P4 has two. See "Against the P4 card".

The P4 card is saved as it stood: git tag `core-p4-2026-12-02`. This card gets folders of its own and touches
nothing of the P4 card's.

## What stays the same

| | |
|---|---|
| Outline and connector | M.2 key E, 22 x 80 mm, 0.8 mm thick |
| The 67 contacts | The same names in the same places ([PINS.md](../hardware/core/PINS.md)). A face board made for one card takes the other |
| RP2350A, its flash, crystal and core supply | Unchanged: everything seen and touched |
| Codec, speaker amp, their supplies | Unchanged (ES8388, NS4150B) |
| 3.3 V converter | Unchanged (2 A) |
| The link | The same five lines from the same five RP2350 pins: reset, loader select, serial out, serial in, READY |
| How it is made | By scripts. Not "done" until KiCad's rule check is clean and a person has reviewed it |

## What changes

| Out | In |
|---|---|
| ESP32-P4 (104 pads round the edge, 10 x 10 mm) | STM32H743 (265 balls underneath, 14 x 14 mm) |
| 32 MB of memory inside the P4 | A 64 MB memory chip beside the STM32 (90 balls, 8 x 13 mm) |
| The P4's 1.1 V converter and coil | Nothing. The STM32 makes its own core supply inside; it wants two small capacitors |
| 40 MHz crystal | 16 MHz crystal (the frequency the Daisy Seed uses) |
| 4 copper layers | 6 copper layers |
| Loader select: pull LOW for the loader | Loader select: pull HIGH for the loader (the STM32's BOOT0 pin) |

A **ball grid** is a chip with its contacts as rows of solder balls underneath, not legs round the edge. It
cannot be soldered or inspected by hand. JLCPCB assembles them.

## The sound chip

**Choice: STM32H743XIH6. The same pads also take an STM32H750XBH6.**

JLCPCB's parts store, read 2026-12-02 (`hardware/tools/core/check_stock.py` asks the same store):

| Part | Package | Flash inside | In stock | Price | View |
|---|---|---|---|---|---|
| **STM32H743XIH6** | 265 balls, 14 x 14 mm, 0.8 mm apart | 2 MB | 782 | $19.14 | **First choice** |
| **STM32H750XBH6** | The same package, the same balls | 128 kB | 1,936 | $12.58 | Fits the same pads. Needs a loader of our own in front (see below) |
| STM32H750IBK6 | 201 balls, 10 x 10 mm, 0.65 mm apart | 128 kB | 560 | $9.19 | The Daisy Seed's own chip. Balls too close for the vias this project uses |
| STM32H743IIK6 | 201 balls, 10 x 10 mm | 2 MB | 0 | | |
| STM32H743ZIT6, STM32H723ZGT6 | 144 legs, 22 mm across the legs | | 182, 150 | | As wide as the card. Does not fit |
| STM32H750VBT6, STM32H743VIH6 | 100 legs or balls | | 6,575, 1,158 | | Too few pins: the memory port is not all there (my reading, not checked in the datasheet) |
| STM32H7R and STM32H7S (600 MHz) | several | 64 kB | 13 or fewer of each | | Fastest ST chip of this kind, but not on the shelf |
| STM32H723, H725, H730, H735 (550 MHz) | ball grids | | 18 or fewer of each | | Not on the shelf |

Why the 2 MB part first: megacondenser's own Daisy Pod build says its program is "too big for the 128 KB
internal flash" (`firmware/synth/pod/Makefile`). With 2 MB inside, the RP2350 writes the program straight in
through the loader ST builds into the chip. With 128 kB, a second loader of our own has to sit in the chip and
fetch the program from a flash chip. That is more to go wrong on a first board. The card keeps a place for
that flash chip either way, so the cheaper part stays open.

Why 0.8 mm between balls: a via of the size the P4 card already uses (0.45 mm across, 0.2 mm hole) fits
between four balls with 0.14 mm to spare each side (my arithmetic, with ST's 0.4 mm pads). JLCPCB's limit is
0.09 mm. At 0.65 mm it does not fit without smaller vias or vias inside the pads.

Read from ST's datasheets (DS12110 Rev 11 and DS12556 Rev 8, January 2026):

| | |
|---|---|
| Core | One Arm Cortex-M7, up to 480 MHz, with a floating-point unit that does double precision |
| Memory inside | 1 MB of RAM. 192 kB of it is the fastest kind, for the hot parts of the sound engine |
| Current at 480 MHz | 148 mA typical with nothing switched on, 226 mA with everything on. Worst case, hot: 550 mA. The card's converter gives 2 A |
| Memory port clock | 100 MHz at most |
| Package height | 1.2 mm at most. It goes on the top face, where 4.2 mm is allowed |

## The memory

**Choice: one 64 MB chip, 32 lines wide: IS42S32160F (ISSI), 90 balls, 8 x 13 mm, 0.8 mm apart.**

This is SDRAM: plain, fast memory that the chip reads like its own. It is the kind the Daisy Seed has, and the
Daisy library's own notes say it runs at 100 MHz, "fastest possible on the MCU".

| Part | Size | In stock | Price | View |
|---|---|---|---|---|
| **IS42S32160F-6BLI** | 64 MB, 32 wide, 90 balls | 260 | $28.56 | **The only 64 MB kind on the shelf** |
| IS42S32160F-6BL, -7BL (same chip, other grades) | 64 MB | 0 | about $14 | Same pads. Worth a look before any order |
| AS4C16M32MSA-6BIN (what the Daisy library names) | 64 MB | 0 | $9.01 | Its datasheet says 1.8 V. Not for this card |
| W9825G6KH-6 | 32 MB, 16 wide, 54 legs | 6,558 | $5.36 | Two would make 64 MB for $10.72. Each is 22 x 12 mm: one on each face, and 22 mm of the card's length gone |
| W989D6DBGX6I | 64 MB | 10,792 | $13.45 | A 1.8 V part. The STM32's pins here are 3.3 V |

The memory is half the card's cost at today's price. The 90-ball pattern is a standard one that several makers
use, so the card is not tied to this one part.

More than 64 MB: not with one chip of this kind. 64 MB is the largest on JLCPCB's list.

## Against the P4 card

| | P4 card | This card |
|---|---|---|
| Sound chip | ESP32-P4NRW32X | STM32H743XIH6 |
| Cores for sound | 2 | 1 |
| Speed of one core | about 1,380 | 2,424 |
| Speed of the whole chip | about 2,770 | 2,424 |
| Memory for sound | 32 MB | 64 MB + 1 MB inside |
| Chip in stock | 0. David's figure: about 13 weeks | 782 (and 1,936 of the other) |
| Parts for one card | about $15.50 | about $58 (about $51 with the STM32H750) |
| Copper layers | 4 | 6 |
| Your engines | Not yet moved to it. A speed test only (`firmware/p4bench`) | Already build for this chip family (`firmware/synth/pod`, the Daisy Pod) |
| The design | Finished by the scripts. A person's review is next | Not started |

Speed is the makers' own figures on CoreMark, a general speed test where higher is faster. It is not a sound
test. ST: 2,424 at 480 MHz. Espressif's datasheet (pre-release v0.7): 6.92 for each MHz, both cores together,
up to 400 MHz; the two P4 figures above are my arithmetic from that.

What it means for sound: megacondenser's speed test runs the engines on one core. On one core this chip is the
faster. The P4 only draws level if the engines are split across its two cores, and that is firmware work
nobody has done.

**How the engines load either chip is not measured.**

## How the RP2350 loads it

The same idea as the P4 card: the RP2350 holds the reset and the loader-select lines, and sends the program
down the link's serial pair.

From ST's note on the loader built into the chip (AN2606 Rev 71, November 2026, table 145):

| | |
|---|---|
| To start the loader | Hold BOOT0 high and pulse reset. (The P4 wants its pin low: the firmware must know which card it is on) |
| Where it listens for serial | USART1 on PA9 and PA10, or on PB14 and PB15. USART2 on PA2 and PA3. USART3 on PB10 and PB11 |
| The link should use | USART2 or USART3. The note says the PB14 and PB15 pair needs two extra start bytes, and an ST notice records a fault on the PA9 pair in one loader version |
| It also has | USB (PA11, PA12), for the bench: the same job the P4's own USB pads do |
| Rescue | The loader is in the chip's ROM. Bad firmware cannot remove it |

**A caution for the pin choice.** While the loader waits, it also listens on other pins: four SPI ports, three
I2C ports and one CAN port. Some of those pins are memory lines and memory-card lines on this card (PE11 to
PE14, PI0 to PI3, PF0, PF1, PC9 to PC12, PH13, PH14). They must sit still while the loader waits. The Daisy
Seed has its memory on the same pins and its loader is used every day, which is a good sign, not a proof.

Speed of loading through ST's loader: not looked up. If it is slow, a small fast loader of our own goes in
front, and ST's stays as the rescue.

## What makes "works first time" likely

| Rule | Why |
|---|---|
| Copy what already runs | The Daisy Seed is this chip family with 64 MB of this kind of memory. Give the memory, the crystal and the clocks the pins and values the Daisy library uses (`libDaisy`: `sdram.cpp`, `system.cpp`), and its tested code runs here |
| Follow ST's hardware note line by line | AN4938 Rev 7: every supply pin, capacitor, the reset and BOOT0 parts. Then a checklist against it, as was done for the P4 and the RP2350 |
| Balls 0.8 mm apart, and the vias the P4 card already uses | No new factory limits to meet |
| Six layers, two of them ground | 57 memory lines must leave from under the chip. Four layers would force them through the ground layer |
| The memory right beside the chip | Short lines, so their lengths need little matching at 100 MHz (to be worked out, not checked) |
| Rehearse the loading on boards you own | A Pico 2 driving a Daisy Seed's reset, BOOT and serial pins. Proves the RP2350's side before a card depends on it |
| Measure the engines first | See the next section |
| Nothing counts as done on my word | KiCad's check clean, the makers' checklists gone through, a person's review |

## Other ways to the same goal

David asked for these.

| # | Way | View |
|---|---|---|
| 1 | **Measure before building.** Your Daisy Pod is this chip (480 MHz, 64 MB). `firmware/synth/pod` builds for it today | **Do this first.** It costs nothing, and it says whether one core is enough before weeks of board work |
| 2 | **Keep both cards.** Same socket, same contacts. The P4 card waits for its chip; this one can be built now | This is the plan as it stands. The face board does not care |
| 3 | **A faster chip than either.** NXP's i.MX RT1172 (476 in stock, $12.92), 289 balls, 14 x 14 mm. 800 MHz by its part name | More speed on paper. But another maker, no flash inside, more supplies, and none of your code has run on it. Not checked beyond the shop's list |
| 4 | **Two 32 MB chips** in place of one 64 MB | $18 cheaper and deep stock. Costs 22 mm of card and two memory areas in place of one. I would not |
| 5 | **The STM32H750** in place of the H743 | $6.50 cheaper, more in stock. Same pads, so it can be decided at order time. Needs our own loader |
| 6 | **A ready-made Daisy Seed on the face board**, no sound chip on the card | No ball grid to design at all. But megacondenser's plan had this and dropped it for the P4, and it gives up the one-card idea |

## What it costs to make

| | |
|---|---|
| Parts | About $58 a card. P4 card's $15.50, less the P4 ($5.41) and its converter, plus $19.14 and $28.56. The 16 MHz crystal is not looked up |
| Board | Six layers at 0.8 mm: JLCPCB lists that thickness for six layers. Price not looked up |
| Assembly | Two ball-grid chips. JLCPCB's price for that not looked up |

## Order of work

| # | Do | Needs |
|---|---|---|
| 1 | Measure the engines on the Daisy Pod | David and his Pod |
| 2 | The circuit as data: every pin of the chip and the memory, read from ST's datasheet and hardware note | Nothing |
| 3 | Check the circuit against ST's note and the Daisy's pin choices | Step 2 |
| 4 | A trial placement: does it all fit on 22 x 80 mm | Step 2 |
| 5 | The six-layer board: lines out from under the chip, the memory bus, the rest | Step 4 |
| 6 | KiCad's check, the makers' checklists, the drawing, draft factory files | Step 5 |
| 7 | A person's review | Step 6 |

Steps 2 to 6 are script work, as on the P4 card. Step 5 is the big one.

## Choices that are David's

| # | Choice | Suggestion |
|---|---|---|
| 1 | Go ahead with this chip and this memory, knowing it matches the P4 and does not beat it, at about $58 a card | **DECIDED by David, 2026-12-02: not now.** On hold while the P4 is tried on a breadboard. (The suggestion had been: yes, if the wait for the P4 is the trouble; measure on the Pod first) |
| 2 | STM32H743 or STM32H750 on the first cards | H743. The pads take either, so this can wait until an order |
| 3 | Where it lives | Decided by David, 2026-12-02: "a separate repo, or a branch, whatever works." It goes in this repository: `hardware/core-h7/` and `hardware/tools/core_h7/` |

## What is checked and what is not

Checked on 2026-12-02:

- Stock and prices: JLCPCB's parts store, asked by part name.
- The loader's pins and how it is started: ST's AN2606 Rev 71, table 145.
- Speed, memory, current, memory-port clock, package size and pad size: ST's datasheets DS12110 Rev 11 and
  DS12556 Rev 8.
- The supply pins and their capacitors exist in ST's AN4938 Rev 7. Read in part only.
- The Daisy library's memory and clock settings: megacondenser's copy of `libDaisy` (read only).
- The P4's speed figure: Espressif's datasheet, pre-release v0.7.
- KiCad on this Mac has the symbols and footprints for both STM32 parts and for the 90-ball memory.
- Six layers at 0.8 mm, with vias inside pads at no charge: JLCPCB's six-layer page, by web search.

Not checked:

- **Anything on hardware.** No card, and the engines' load is not measured on either chip.
- That the card fits. No placement has been tried. The chip is 14 mm wide on a 22 mm card.
- The memory chip's datasheet: its supply (3.3 V by ISSI's naming), its balls, its height.
- Which of the STM32's pins each job takes. The memory's pins are fixed; the rest is to be chosen.
- That the 100-pin parts lack the memory port.
- JLCPCB's six-layer build at 0.8 mm: which layer spacing, and what track width gives the USB pair 90 ohm.
- JLCPCB's rules and prices for assembling ball grids.
- How fast ST's loader takes a program.
- A 16 MHz crystal with a shop number.
- Which of the Daisy Seed's own pins carry its reset, BOOT and the loader's serial pair, for the rehearsal.
- Whether the Daisy runs its 1.8 V memory part from 3.3 V. It does not matter here: this card uses a 3.3 V part.

## Sources

- [ST AN2606, the built-in loader](https://www.st.com/resource/en/application_note/an2606-stm32-microcontroller-system-memory-boot-mode-stmicroelectronics.pdf)
- [ST AN4938, hardware for the STM32H74x and H75x](https://www.st.com/resource/en/application_note/an4938-getting-started-with-stm32h74xig-and-stm32h75xig-mcu-hardware-development-stmicroelectronics.pdf)
- [ST datasheet, STM32H743](https://www.st.com/resource/en/datasheet/stm32h743xi.pdf) and [STM32H750](https://www.st.com/resource/en/datasheet/stm32h750xb.pdf)
- [JLCPCB, six-layer boards](https://jlcpcb.com/6-layer-pcb)
- [ISSI 512 Mb SDRAM, DigiKey's listing](https://azcus.digikey.com/en/products/detail/issi-integrated-silicon-solution-inc/IS42S32160F-7BLI/5319834)
