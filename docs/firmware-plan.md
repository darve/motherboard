# Firmware for the core card: a plan

Written 2026-12-01. This is a plan, not a record. No firmware for the card exists yet, and no card exists to
try it on.

**In short: treat the two firmwares as one release, and let the RP2350 load the P4.** One USB socket then
updates the whole box. The card already has every line this needs. No hardware change is asked for.

## The two chips

| | RP2350A (U1) | ESP32-P4NRW32X (U3) |
|---|---|---|
| Job | Everything seen and touched | Sound |
| Toolkit | Pico SDK (megacondenser pins version 2.1.1) | ESP-IDF, Espressif's toolkit (`p4bench` names v5.5.x) |
| Its flash chip | 16 MB (U2) | 16 MB (U4) |
| What a build makes | One `.uf2` file | `.bin` files |
| Loader | In the chip itself | In the chip itself |

A **loader** is a small program that takes in new firmware. Both chips have one fixed inside at the factory. It
is not kept in the flash, so loading bad firmware cannot wipe it out.

## The rules

| # | Rule | Why |
|---|---|---|
| 1 | **One home, in this repository** (decided by David, 2026-12-02). One `firmware/` folder: a folder for each chip, and `common/` for what they share. One `make` builds both and runs the tests | Megacondenser's `firmware/` folder is laid out this way already (`ui/`, `p4bench/`, `common/`) |
| 2 | **One version number for the pair.** Keep the HELLO check in `common/link/link_protocol.h`: each chip says its version at start-up and refuses a partner that does not match. Show a mismatch on the screen | Two chips loaded at different times will get out of step one day. This turns a strange fault into a plain message |
| 3 | **Pinned tools.** The Pico SDK is pinned already. Pin ESP-IDF to one version too | So a build next year gives the same firmware as a build today |
| 4 | **Build the P4's firmware for chip revision 3.** The card's chip is the "X" part. Use the settings in `p4bench/sdkconfig.defaults.rev3` | ESP-IDF builds for chips before revision 3 and from revision 3 do not run on each other (`p4bench`'s own notes) |
| 5 | **Keep the P4's log text off the link.** Send it to the P4's own USB (the P4 D+ and P4 D− test pads), as `p4bench` does | The link is the P4's serial port 0, which is where ESP-IDF prints its log unless told otherwise. Log text would land in the middle of the link's messages |
| 6 | **The RP2350 takes no notice of the link until READY goes high** | The P4's loader may print a few lines on that same port each time it starts (not checked for the P4). READY (P4 GPIO30 to RP2350 GPIO24) reads low until the P4's firmware drives it |
| 7 | **The RP2350's two control pins rest as inputs.** GPIO19 (the P4's reset) and GPIO23 (the P4's BOOT) are driven low only to act, then let go | The card's own resistors hold both lines high. Letting go also leaves the test pads free for a bench adapter |
| 8 | **Never burn a P4 eFuse that switches its loader off** (secure boot, "disable download mode") | An **eFuse** is a setting in the chip that can be made once and never undone. With the loader off, the chip could not be rescued |

More rules for the firmware, about pins and the memory card, are in
[CHECKLISTS.md](../hardware/core/CHECKLISTS.md), under "Rules the checklists leave to the firmware".

## How each chip gets loaded on this card

Read from `hardware/tools/core/circuit.py`.

| Chip | When | How | Lines used |
|---|---|---|---|
| RP2350 | Always | USB. Hold BOOT while plugging in, and it appears as a drive. Drop the `.uf2` on it | USB on contacts 44 and 46. BOOT on contact 22 (a button on the face board). RESET on contact 16 |
| RP2350 | With a debugger | The debug pair | Contacts 18 and 20 |
| P4 | On the bench | Its own USB, with Espressif's normal tools (`idf.py flash`) | Test pads P4 D− (TP12) and P4 D+ (TP13) |
| P4 | On the bench, second way | A USB-serial adapter | Test pads P4 EN (TP8), P4 BOOT (TP9), P4 TX (TP10), P4 RX (TP11) |
| P4 | In the finished box | Through the RP2350 | See below |

### Through the RP2350

| RP2350 | | P4 |
|---|---|---|
| GPIO19 | through 1k | Reset (the chip's CHIP_PU pin) |
| GPIO23 | through 1k | BOOT (GPIO35) |
| GPIO20, sending | through 33 ohm | GPIO38, serial port 0, receiving |
| GPIO21, receiving | through 33 ohm | GPIO37, serial port 0, sending |
| GPIO24 | | READY (GPIO30) |

Serial port 0 is the port the P4's loader listens on. So the link that carries messages in normal use also
carries new firmware.

The steps, with Espressif's timing as CHECKLISTS.md records it:

1. Pull BOOT low.
2. Pull reset low for at least 1 ms, then let it go.
3. Keep BOOT low for at least 3 ms more, then let it go. The P4 is now in its loader.
4. Send the firmware over the link, and have the P4 check what it stored.
5. Reset the P4 once more, this time with BOOT left high. It starts the new firmware.
6. Wait for READY, then do the HELLO check.

## Two steps of work

**Step A: pass-through. Do this first.** The RP2350 shows a second serial port on USB and passes the bytes to
the P4. Espressif's normal tool on the computer then loads the P4 as if it were plugged in directly. It is
little code, and it is enough for all of development.

**Step B: bundled. Do this for a release.** The P4's firmware is kept in the RP2350's flash. At start-up the
RP2350 asks the P4 its version, and reloads it when it is wrong. One file then updates the whole box, and the
two chips cannot get out of step.

Espressif publishes a library for step B, [esp-serial-flasher](https://github.com/espressif/esp-serial-flasher).
Its own readme, read on 2026-12-01:

| Point | What the readme says |
|---|---|
| Runs on | "Raspberry Pi Pico (RP2040) and Raspberry Pi Pico 2 (RP2350)", with an example in `examples/pi_pico_example` |
| Loads | ESP32-P4 over a serial port: supported |
| Checks what it wrote | Yes (an MD5 check) |
| Can raise the speed after connecting | Yes, on a serial port |
| Latest release | v2.1.0, of 2026-11-11. Licence: Apache 2.0 |

A draft of where things sit in the RP2350's 16 MB flash, for step B:

| From | Room | Holds |
|---|---|---|
| 0 | 4 MB | The RP2350's own firmware |
| 4 MB | 4 MB | The P4's firmware, with its length, version and a checksum in front |
| 8 MB | 8 MB | The media pack, where megacondenser's firmware keeps it today |

How long a load takes, by arithmetic only: at the link's 1,000,000 baud about 100 kB go across each second, so
2 MB takes about 20 seconds. At 115,200 baud the same takes about 3 minutes. The size of the P4's firmware is
not known, because it is not written.

One other way was weighed and left: the P4 updating itself from a file on the memory card. It does nothing
when the P4's own firmware is the broken part. The RP2350's way always works.

## When something goes wrong

| If | Then |
|---|---|
| The P4's firmware is bad | The RP2350 puts it back in its loader and loads it again. Or use the test pads |
| The RP2350's firmware is bad | Hold BOOT on the face board while plugging in USB, and drop a good `.uf2` on the drive |
| Both are bad | The RP2350 first, then the P4 |
| The power goes while the P4 is being loaded | Start again. The loader is in the chip, not in the flash |

This holds as long as rule 8 is kept.

## Order of work

| # | Needs | Do |
|---|---|---|
| 1 | Nothing | ~~Settle where the firmware lives~~ (decided: this repository). Bring the code over from megacondenser (below). Lay out the folders. Give the pair one version number |
| 2 | A P4 development board with the revision 3 chip, and a Pico 2 | Wire three things from the Pico to the board: reset, BOOT and serial port 0. Get step A working. This proves the loading path before any card depends on it |
| 3 | The same two boards | Step B with Espressif's library |
| 4 | The card | The same code with the card's pin numbers. The RP2350 side needs a board file for the card (RP2350A, 16 MB flash) |

This fits step 3 of the study's own order of work ([core-module-study.md](core-module-study.md)).

## Choices that are David's

| # | Choice | Suggestion |
|---|---|---|
| 1 | Where the card's firmware lives: megacondenser's `firmware/` folder, or this repository | **DECIDED by David, 2026-12-02: this repository.** (The suggestion had been megacondenser's) |
| 2 | One release file, or one for each chip | One for each chip while developing. One for a release |
| 3 | Try the loading path on development boards before a card is ordered | Yes: it is order-of-work step 2, and it costs no card |
| 4 | How the code already written comes over: copied once, or linked (megacondenser as a git submodule) | **DECIDED by David, 2026-12-02: copied once**, from megacondenser's commit `ab77c75`. The card's firmware will part ways with megacondenser's boards anyway |
| 5 | **This repository is public on GitHub. Megacondenser is private.** Pushing the copied code here would make it public | **Open.** Found on 2026-12-02, after the choices above were made. The copy is not pushed until David says so. The other ways: make this repository private, or keep the firmware in a private repository after all |

### What choice 1 means

The code written so far is in megacondenser's `firmware/` folder. Nothing of it is in this repository on GitHub
yet (choice 5). Read there on 2026-12-02 (branch `v4b-unrouted`, last commit `ab77c75` of 2026-11-23):

| Folder there | Size | For the card? (my reading) |
|---|---|---|
| `ui/` | 46 files, 253 kB | Yes: the RP2350's firmware |
| `app/` | 34 files, 613 kB | Yes: the screens. `ui/` builds it |
| `seq/` | 4 files, 34 kB | Yes: the sequencer. `ui/` builds it |
| `synth/` | 43 files, 636 kB | Yes: the sound engines, to be moved to the P4 |
| `common/` | 14 files, 64 kB | Yes: the link's messages and their tests |
| `p4bench/` | 10 files, 37 kB | Yes: the start of the P4's side |
| `tools/`, `scripts/` | 3 files, 19 kB | Likely: the media pack tool and the set-up script |
| `lib/fatfs/`, `lib/tjpgd/` | 12 files, 1.7 MB | Yes: the memory card's file system and the picture decoder. `ui/` and the tests build them. (This row was missing at first) |
| `audio/`, `seedsynth/` | 4 files, 21 kB | No: these are for the Daisy Seed |

Three things to know before the code comes over:

- **Nothing of David's in megacondenser's `firmware/` folder is uncommitted.** Git showed two folders there as
  changed on 2026-12-02: its two libraries, `lib/pico-sdk` and `lib/libDaisy`. Looked at again the same day,
  only the files' permissions differ, and not one line of text. So a copy from commit `ab77c75` leaves nothing
  out. (This note first said "two files had changes that were not committed". That was read wrongly.)
- **The Pico SDK is a git submodule there** (version 2.1.1). This repository needs its own.
- **The study's section 4 names files by their megacondenser paths** (`firmware/ui/src/`). Those lines stay as
  they are until the code is here.

## What is checked and what is not

Checked on 2026-12-01:

- The card's lines, pin numbers, resistors, test pads and contacts: read from `circuit.py`.
- The two timing figures: from CHECKLISTS.md, where they were looked up in Espressif's papers earlier.
- The library's readme and folder list: read on GitHub.
- Megacondenser's firmware as it stood on branch `v4b-unrouted`: the folders, the HELLO check, the pinned Pico
  SDK, and `p4bench`'s settings files. Read only.

Not checked:

- **Anything on hardware.** No card exists, and none of this has been tried on development boards.
- That the library builds with the pinned Pico SDK, and that its Pico example works on an RP2350A.
- What the P4's loader prints on serial port 0 when it starts, and at what speed (rule 6).
- How the computer's tool asks for a reset through the pass-through in step A. Espressif's tool does it with
  two control signals of the serial port; the RP2350 would have to see those over USB and do the steps itself.
- How the two firmwares are joined into one `.uf2` for step B.
- The size of the P4's firmware, and so whether 4 MB is the right room for it.
