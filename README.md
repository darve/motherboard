# Motherboard: a plug-in core card for the Boib

One M.2 card (key E, 22 x 80 mm) carrying both processors and the audio: an RP2350A for everything seen and
touched, an ESP32-P4 for sound, an ES8388 codec and a speaker amp. It plugs into a "face board" that holds the
keys, screen, jacks and sockets.

| Read | For |
|---|---|
| [docs/core-module-study.md](docs/core-module-study.md) | Why it is built this way: the decisions, the contact list in words, costs, risks |
| [hardware/core/README.md](hardware/core/README.md) | The board itself: its state, the plan of the card, what is drawn and what is still to route |
| [hardware/core/PINS.md](hardware/core/PINS.md) | The 67 contacts |
| [docs/firmware-plan.md](docs/firmware-plan.md) | A plan for the two chips' firmware: one release, and the RP2350 loads the P4 |
| [docs/core-h7-study.md](docs/core-h7-study.md) | A study for a second card: RP2350 + STM32H7 + 64 MB. On hold (David, 2026-12-02). Not designed |

**State: a design in progress. Nothing has been ordered or built, and no person has reviewed it.**

The board is made by scripts in `hardware/tools/core/` so that it can be made again; `hardware/core/README.md`
says how to run them. They read (and never write) the megacondenser repository, expected at `~/megacondenser`.
