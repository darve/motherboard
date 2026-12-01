# Factory files for the core card: DRAFT

**Do not order from these yet.** The card has not had a person's review. Made by
`hardware/tools/core/mkfab.py`; make them again after any change to the board. Nothing here was uploaded
or ordered.

| File | What it is |
|---|---|
| `core_gerbers.zip` | The board's layers and drill files (14 files; the same files are in `gerbers/`) |
| `core_bom_jlc.csv` | The parts list: 162 parts of 38 kinds, each with its shop number |
| `core_cpl_jlc.csv` | Where each part goes: 65 on top, 97 under the card |

Not in the lists: the 15 test pads and the connector. They are copper only.

## Before an order

1. A person's review of the card (`../CHECKLISTS.md` is the homework for it).
2. `python3 hardware/tools/core/check_stock.py`: is every part in stock?
3. **Look at JLCPCB's placement preview, part by part.** Which way round a part is drawn there cannot be
   checked from here. Two kinds are known right from megacondenser v6 (the codec and the amp). These are
   not checked:

   | Part | Package | Which |
   |---|---|---|
   | RP2350A | QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm | U1 |
   | 3.3uH | abracon_aota-b201610s3r3-101-t | L1 |
   | W25Q128JVPIQ | WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm | U2 U4 |
   | 12MHz | Crystal_SMD_3225-4Pin_3.2x2.5mm | Y1 |
   | ESP32-P4NRW32X | ESP32-P4 | U3 |
   | TLV62569DBVR | SOT-23-5 | U5 U6 |
   | 40MHz | Crystal_SMD_3225-4Pin_3.2x2.5mm | Y2 |
   | APX803-29SAG | SOT-23 | U7 |
   | LP5907MFX-3.3 | SOT-23-5 | U10 |

   Capacitors, resistors, beads and the two 2.2 uH coils look the same either way round and need no check.
   The RP2350's coil (L1) does not: Raspberry Pi say its marked end must be at the chip's switching pin.
4. The board itself, when ordering: 4 layers, 0.8 mm thick, the build the main README names; gold on the
   edge contacts, with the edge bevelled (see the main README's note on bevels).
