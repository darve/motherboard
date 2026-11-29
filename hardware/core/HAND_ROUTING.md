# This board is being routed by hand

**While this file exists, `core.kicad_pcb` belongs to a person. The script will not write it.**

Locked on 2026-11-29, at David's word, when the script's share of the routing was done.

## What the lock does

- `hardware/tools/core/mkboard.py` looks for this file every time it runs.
- If it is here, the script leaves `core.kicad_pcb` alone. It writes its own board to
  `script_board/core_script.kicad_pcb`, with its pictures and placement list beside it. That folder is not kept
  in git: it can be made again at any time.
- The script also refuses outright if anything asks it to save over `core.kicad_pcb`.

## Rules

1. **Only David removes this file.** Removing it lets the script overwrite `core.kicad_pcb`, and every track
   drawn by hand since the lock would be lost.
2. From now on `core.kicad_pcb` is the board. `img/placement*.png` and `placement.json` in this folder show the
   board as it was at the lock; they are not updated any more.
3. If the scripted design has to change after this (a part moves, a net changes), the change has to be made
   by hand in `core.kicad_pcb` as well. Copying tracks from one board file to another in KiCad: **not tried**.
4. Commit `core.kicad_pcb` often while routing. Git is the undo.

## In KiCad

- Every track and via the script drew is **locked**. The interactive router goes round a locked track and does
  not push it. To change one on purpose: select it, right-click, Locking, Unlock.
- The parts are not locked. Moving a part that has scripted tracks on it leaves those tracks behind.
