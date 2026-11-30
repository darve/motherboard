"""A TRIAL, not part of the build: ground copper over both outer faces of a COPY of the card, and how much of it
ends up beside the lines the chip makers want ground beside. It never writes the real board.

    PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
    $PY hardware/tools/core/trial_fill.py hardware/core/core.kicad_pcb /some/scratch/folder/trial.kicad_pcb

Run on 2026-11-30 (results in hardware/core/CHECKLISTS.md, cause 4): the fill covers 41 % and 51 % of the two
faces, in 29 and 37 pieces, and lies on both sides of the card clock for 8 % of its length. Left out of the card."""
import pcbnew, os, sys, math, collections
src, out = sys.argv[1], sys.argv[2]
assert os.path.abspath(out) != os.path.abspath(src) and "hardware/core/core.kicad_pcb" not in os.path.abspath(out), "give a scratch path"
b = pcbnew.LoadBoard(src)
MM = lambda v: int(round(v * 1e6)); mm = lambda v: v / 1e6 - 100
gnd = b.FindNet("GND")
new = []
for z in b.Zones():                         # the areas the card already has come first, so the result is the same every run
    z.SetAssignedPriority(z.GetAssignedPriority() + 1)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(gnd); z.SetAssignedPriority(0)
    o = z.Outline(); o.NewOutline()
    for x, y in ((2.6, -0.5), (80.5, -0.5), (80.5, 22.5), (2.6, 22.5)):
        o.Append(MM(100 + x), MM(100 + y))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_NONE)          # pads keep the joins they have; the fill joins by tracks and vias
    z.SetLocalClearance(MM(0.2)); z.SetMinThickness(MM(0.2))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z); new.append(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
pcbnew.SaveBoard(out, b)
card = 80.0 * 22.0
for z in new:
    lay = z.GetLayer(); ps = z.GetFilledPolysList(lay)
    areas = sorted((abs(ps.Outline(i).Area()) / 1e12 for i in range(ps.OutlineCount())), reverse=True)
    print("%s: %.0f mm2 of fill (%.0f%% of the card) in %d pieces; pieces under 1 mm2: %d; the five largest: %s" % (
        b.GetLayerName(lay), z.GetFilledArea() / 1e12, 100 * z.GetFilledArea() / 1e12 / card, len(areas),
        sum(1 for a in areas if a < 1), ", ".join("%.0f" % a for a in areas[:5])))

def beside(nets, layer, zone, reach=0.4, step=0.1):
    """how much of these nets' tracks on this layer has fill within `reach` of its edge, on both sides / one / neither"""
    both = one = none = 0.0
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != layer or t.GetNetname() not in nets: continue
        s, e = t.GetStart(), t.GetEnd(); L = math.hypot(e.x - s.x, e.y - s.y)
        if L == 0: continue
        nx, ny = -(e.y - s.y) / L, (e.x - s.x) / L
        n = max(1, int(L / 1e6 / step)); w = t.GetWidth() / 2
        for i in range(n):
            f = (i + 0.5) / n; px = s.x + (e.x - s.x) * f; py = s.y + (e.y - s.y) * f
            hit = 0
            for sgn in (1, -1):
                ok = False
                for d in (0.25, 0.3, 0.35, 0.4):
                    q = pcbnew.VECTOR2I(int(px + sgn * nx * (w + d * 1e6)), int(py + sgn * ny * (w + d * 1e6)))
                    if zone.HitTestFilledArea(layer, q, 0): ok = True; break
                hit += ok
            seg = L / 1e6 / n
            if hit == 2: both += seg
            elif hit == 1: one += seg
            else: none += seg
    return both, one, none
groups = [("the card clock (SD_CLK)", ("SD_CLK", "P4_SD_CLK")), ("the card's other five lines", ("SD_CMD", "SD_D0", "SD_D1", "SD_D2", "SD_D3")),
          ("the RP2350's USB pair", ("USB_DP", "USB_DM", "RP_USB_DP", "RP_USB_DM")), ("the P4's USB pair", ("P4_USB_DP", "P4_USB_DM", "P4_USB_DP_T", "P4_USB_DM_T")),
          ("the audio clocks", ("P4_MCLK", "I2S_MCLK", "P4_SCLK", "I2S_SCLK")), ("the RP2350's crystal lines", ("RP_XIN", "RP_XOUT", "RP_XTAL_O"))]
for name, nets in groups:
    for z in new:
        lay = z.GetLayer(); bo, on, no = beside(nets, lay, z)
        tot = bo + on + no
        if tot > 0.5:
            print("  %-28s on %s: %5.1f mm; ground fill within 0.4 mm on both sides %4.1f mm (%2.0f%%), one side %4.1f mm, neither %4.1f mm" % (
                name, b.GetLayerName(lay), tot, bo, 100 * bo / tot, on, no))
sys.stdout.flush(); os._exit(0)
