"""Supply and ground joins for the core card.

Every pad on a net that has a plane (ground, 3.3 V, the two 5 V supplies, the codec's 3.3 V, the P4's 1.1 V) needs
copper to that plane. For a small part that is a short stub and one via beside the pad. This module finds, for each
pad that nothing joins yet, the nearest place where such a via:

  - stands over its own plane on layer 3, well inside it (ground is the whole of layer 2, so anywhere will do);
  - clears every other net's pads, tracks and vias on both faces by the board's rule;
  - is off every pad, its own included (a via in a pad draws the solder away);
  - is not under a crystal or a coil;

and where the stub from the pad to it (one or two straight pieces, at 45 degrees or square) clears everything too.
Of the places that pass, it takes the shortest, leaning away from the middle of the part and away from the chip pin
the part serves, so the stub does not lie across the way to that pin.

A chip's ground pin goes straight inward to the chip's own centre pad where it can: no via.

Used by mkboard.py (Card.plane_joins). Nothing here knows about the card's layout: it reads the copper that is on the
board when it is called, so it must run after everything else has been drawn.
"""
import math

import numpy as np
import pcbnew

VIA_R = 0.225         # the via's copper, radius
CLR = 0.1             # copper to copper between nets: the board's rule
SLACK = 0.02          # ... and a little more, so rounding never makes an error
MASK = 0.1            # via to a pad of its own net
SAME = 0.6            # via to via, same net, centre to centre
STEP = 0.05           # vias stand on a 0.05 mm grid
BIG = 0.75            # a pad at least this wide both ways gets a 0.4 mm stub (and, on a capacitor, a second via)
EDGE = 0.5            # via centre to the card's edge


def inside(poly, X, Y):
    """Which of the points (arrays X, Y) lie inside the polygon (a list of corners)."""
    hit = np.zeros(X.shape, bool)
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % len(poly)]
        if y0 != y1:
            hit ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return hit


def d_rect(X, Y, r):
    return np.hypot(np.maximum(np.maximum(r[0] - X, X - r[2]), 0.0), np.maximum(np.maximum(r[1] - Y, Y - r[3]), 0.0))


def d_seg(X, Y, s):
    vx, vy = s[2] - s[0], s[3] - s[1]
    l2 = vx * vx + vy * vy
    t = np.clip(((X - s[0]) * vx + (Y - s[1]) * vy) / l2, 0.0, 1.0) if l2 > 1e-12 else 0.0
    return np.hypot(X - (s[0] + t * vx), Y - (s[1] + t * vy))


def along(pts, step=0.03):
    """Points every `step` along a path."""
    xs, ys = [], []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / step) + 2)
        xs.append(np.linspace(x0, x1, n))
        ys.append(np.linspace(y0, y1, n))
    return np.concatenate(xs), np.concatenate(ys)


class Joiner:
    def __init__(self, card, ox, oy, nets, islands, bzones=(), leave=(), nogo=(), keep_clear=()):
        self.k, self.ox, self.oy = card, ox, oy
        self.nets = tuple(nets)
        self.islands = islands                     # layer 3: (net, corners, priority); the rest of it is 3.3 V
        self.code = {"+3V3": 0}
        for i, (net, _, _) in enumerate(islands):
            self.code.setdefault(net, i + 1)
        self.bzones = list(bzones)                 # ground areas on the underside: (x0, y0, x1, y1)
        self.leave = set(leave)                    # refs, or (ref, pad): joined by hand or by a later piece
        self.nogo = list(nogo)                     # boxes no via may stand in (through both faces)
        self.keep_clear = list(keep_clear)         # (face, box): no stub and no via here
        self.scan()

    # ---- what is on the board
    def scan(self):
        mm = pcbnew.ToMM
        self.pads, self.segs, self.vias = [], {"F": [], "B": []}, []
        for ref, fp in self.k.fp.items():
            for pad in fp.Pads():
                sides = [s for s, layer in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)) if pad.IsOnLayer(layer)]
                if not sides:
                    continue
                b, p = pad.GetBoundingBox(), pad.GetPosition()
                self.pads.append({"ref": ref, "num": pad.GetNumber(), "net": pad.GetNetname(), "sides": sides,
                                  "r": (mm(b.GetLeft()) - self.ox, mm(b.GetTop()) - self.oy, mm(b.GetRight()) - self.ox, mm(b.GetBottom()) - self.oy),
                                  "c": (mm(p.x) - self.ox, mm(p.y) - self.oy)})
        for t in self.k.board.GetTracks():
            net = t.GetNetname()
            if t.Type() == pcbnew.PCB_VIA_T:
                p = t.GetPosition()
                self.vias.append((mm(p.x) - self.ox, mm(p.y) - self.oy, mm(t.GetWidth(pcbnew.F_Cu)) / 2, net))
            else:
                side = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B"}.get(t.GetLayer())
                if side:
                    s, e = t.GetStart(), t.GetEnd()
                    self.segs[side].append((mm(s.x) - self.ox, mm(s.y) - self.oy, mm(e.x) - self.ox, mm(e.y) - self.oy, mm(t.GetWidth()) / 2, net))
        self.bodies = [self.k.box(ref) for ref in self.k.where if ref != "J1"]

    # ---- which pads already reach their plane
    def owner(self, X, Y):
        out, pr = np.zeros(X.shape, int), np.zeros(X.shape)
        for net, poly, prio in self.islands:
            m = inside(poly, X, Y) & (prio > pr)
            out[m], pr[m] = self.code[net], prio
        return out

    def over_plane(self, net, X, Y, margin=0.55):
        """Is the plane of `net` under each point, and still under it `margin` away in every direction?"""
        if net == "GND":
            return np.ones(X.shape, bool)
        ok = self.owner(X, Y) == self.code[net]
        if margin:
            for a in range(8):
                ok &= self.owner(X + margin * math.cos(a * math.pi / 4), Y + margin * math.sin(a * math.pi / 4)) == self.code[net]
        return ok

    def clusters(self):
        """Pads on plane nets, grouped by the copper that joins them. Returns the groups that do not reach a plane."""
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            parent[find(a)] = find(b)
        one = np.array([0.0])
        for i, (x, y, r, net) in enumerate(self.vias):
            if net not in self.nets:
                continue
            if self.over_plane(net, one + x, one + y, margin=0)[0]:
                union(("via", i), ("plane", net))
            for j, q in enumerate(self.pads):
                if q["net"] == net and q["r"][0] <= x <= q["r"][2] and q["r"][1] <= y <= q["r"][3]:
                    union(("via", i), ("pad", j))
            for k, z in enumerate(self.bzones):
                if net == "GND" and z[0] <= x <= z[2] and z[1] <= y <= z[3]:
                    union(("via", i), ("bzone", k))
            for side in "FB":                                 # a via standing on a track, anywhere along it
                for n, t in enumerate(self.segs[side]):
                    if t[5] == net and float(d_seg(one + x, one + y, t)[0]) <= t[4] + 1e-3:
                        union(("via", i), ("seg", side, n))
        for j, q in enumerate(self.pads):
            if q["net"] == "GND" and "B" in q["sides"]:
                for k, z in enumerate(self.bzones):
                    if q["r"][0] < z[2] and q["r"][2] > z[0] and q["r"][1] < z[3] and q["r"][3] > z[1]:
                        union(("pad", j), ("bzone", k))
        for side in "FB":
            for n, s in enumerate(self.segs[side]):
                net = s[5]
                if net not in self.nets:
                    continue
                for ex, ey in ((s[0], s[1]), (s[2], s[3])):
                    for k, z in enumerate(self.bzones):               # a ground track ending in a ground area underneath
                        if side == "B" and net == "GND" and z[0] <= ex <= z[2] and z[1] <= ey <= z[3]:
                            union(("seg", side, n), ("bzone", k))
                    for j, q in enumerate(self.pads):
                        if q["net"] == net and side in q["sides"] and q["r"][0] - 0.01 <= ex <= q["r"][2] + 0.01 and q["r"][1] - 0.01 <= ey <= q["r"][3] + 0.01:
                            union(("seg", side, n), ("pad", j))
                    for i, v in enumerate(self.vias):
                        if v[3] == net and math.hypot(v[0] - ex, v[1] - ey) <= v[2]:
                            union(("seg", side, n), ("via", i))
                    for m, o in enumerate(self.segs[side]):
                        if m != n and o[5] == net and float(d_seg(one + ex, one + ey, o)[0]) <= o[4] + 1e-3:
                            union(("seg", side, n), ("seg", side, m))
        groups = {}
        self.reached = set()                                  # pads that reach their plane
        for j, q in enumerate(self.pads):
            if q["net"] not in self.nets:
                continue
            if find(("pad", j)) == find(("plane", q["net"])):
                self.reached.add(j)
            else:
                groups.setdefault(find(("pad", j)), []).append(j)
        return list(groups.values())

    # ---- finding a place
    def on_card(self, X, Y):
        ok = (X >= 2.95) & (X <= 80.0 - EDGE) & (Y >= EDGE) & (Y <= 22.0 - EDGE)
        ok &= ~((X < 4.0 + EDGE) & ((Y < 1.075 + EDGE) | (Y > 20.925 - EDGE)))      # the tongue is narrower
        ok &= ~((X < 4.1 + EDGE) & (Y > 13.025 - EDGE) & (Y < 14.225 + EDGE))       # the key slot
        ok &= np.hypot(X - 80.0, Y - 11.0) >= 1.75 + 0.85                           # the screw's half hole and its land
        return ok

    def near(self, r, px, py, reach):
        return r[0] < px + reach and r[2] > px - reach and r[1] < py + reach and r[3] > py - reach

    def via_places(self, P, net, reach):
        px, py = P["c"]
        r = P["r"]
        nx, ny = int(((r[2] - r[0]) / 2 + reach) / STEP) + 1, int(((r[3] - r[1]) / 2 + reach) / STEP) + 1
        gx = np.round((px + STEP * np.arange(-nx, nx + 1)) / STEP) * STEP
        gy = np.round((py + STEP * np.arange(-ny, ny + 1)) / STEP) * STEP
        X, Y = np.meshgrid(gx, gy)
        X, Y = X.ravel(), Y.ravel()
        ok = (d_rect(X, Y, r) <= reach) & self.on_card(X, Y) & self.over_plane(net, X, Y)
        for b in self.nogo:
            ok &= ~((X > b[0]) & (X < b[2]) & (Y > b[1]) & (Y < b[3]))
        for _, b in self.keep_clear:
            ok &= d_rect(X, Y, b) >= VIA_R
        own = [q["r"] for q in self.pads if q["ref"] == P["ref"]]
        if len(own) == 2:                                     # not under the part's own body, between its two pads
            ok &= ~((X > min(o[0] for o in own)) & (X < max(o[2] for o in own)) & (Y > min(o[1] for o in own)) & (Y < max(o[3] for o in own)))
        far = reach + 2.0
        for q in self.pads:
            if self.near(q["r"], px, py, far):
                ok &= d_rect(X, Y, q["r"]) >= VIA_R + (MASK if q["net"] == net else CLR + SLACK)
        for side in "FB":
            for s in self.segs[side]:
                if s[5] != net and self.near((min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3])), px, py, far):
                    ok &= d_seg(X, Y, s) >= VIA_R + s[4] + CLR + SLACK
        for v in self.vias:
            if abs(v[0] - px) < far and abs(v[1] - py) < far:
                ok &= np.hypot(X - v[0], Y - v[1]) >= (SAME if v[3] == net else VIA_R + v[2] + CLR + SLACK)
        return X[ok], Y[ok]

    def stub_ok(self, P, net, pts, w):
        side = P["sides"][0]
        X, Y = along(pts)
        px, py = P["c"]
        for f, b in self.keep_clear:
            if f == side and bool((d_rect(X, Y, b) < w / 2).any()):
                return False
        for q in self.pads:
            if q is not P and q["net"] != net and side in q["sides"] and self.near(q["r"], px, py, 4.0):
                if bool((d_rect(X, Y, q["r"]) < w / 2 + CLR + SLACK).any()):
                    return False
        for s in self.segs[side]:
            if s[5] != net and self.near((min(s[0], s[2]), min(s[1], s[3]), max(s[0], s[2]), max(s[1], s[3])), px, py, 4.0):
                if bool((d_seg(X, Y, s) < w / 2 + s[4] + CLR + SLACK).any()):
                    return False
        for v in self.vias:
            if v[3] != net and abs(v[0] - px) < 4.0 and abs(v[1] - py) < 4.0:
                if bool((np.hypot(X - v[0], Y - v[1]) < w / 2 + v[2] + CLR + SLACK).any()):
                    return False
        return True

    @staticmethod
    def paths(px, py, vx, vy):
        """From the pad's middle to the via in at most two pieces, each square or at 45 degrees: both ways round."""
        dx, dy = vx - px, vy - py
        m = min(abs(dx), abs(dy))
        if m < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6:
            return [[(px, py), (vx, vy)]]
        sx, sy = math.copysign(m, dx), math.copysign(m, dy)
        return [[(px, py), (vx - sx, vy - sy), (vx, vy)], [(px, py), (px + sx, py + sy), (vx, vy)]]

    def width(self, P):
        small = min(P["r"][2] - P["r"][0], P["r"][3] - P["r"][1])
        return 0.4 if small >= BIG else 0.25 if small >= 0.25 else max(0.15, round(small, 2))

    def best(self, P, net, reach):
        """The cheapest via place for pad P within `reach`, with its stub: (cost, x, y, points, width) or None."""
        X, Y = self.via_places(P, net, reach)
        if not len(X):
            return None
        px, py = P["c"]
        w = self.width(P)
        dx, dy = X - px, Y - py
        dist = np.hypot(dx, dy) + 1e-9
        cost = np.maximum(abs(dx), abs(dy)) + 0.4142 * np.minimum(abs(dx), abs(dy))
        cx, cy = self.k.centre(P["ref"])
        o = math.hypot(px - cx, py - cy)
        if o > 0.05:                                          # lean away from the middle of the part
            cost += 0.3 * (1 - (dx * (px - cx) + dy * (py - cy)) / (dist * o))
        served = self.k.c.parts[P["ref"]]["near"]
        if served and served[0] in self.k.where:               # ... and away from the pin the part serves
            sx, sy = self.k.pad(served[0], served[1])
            s = math.hypot(sx - px, sy - py)
            if 0.05 < s < 4.0:
                cost += 0.3 * np.maximum(0.0, (dx * (sx - px) + dy * (sy - py)) / (dist * s))
        under = np.zeros(X.shape, bool)                        # open ground before a place under some other part
        for b in self.bodies:
            if self.near(b, px, py, reach):
                under |= (X > b[0]) & (X < b[2]) & (Y > b[1]) & (Y < b[3])
        cost += 0.2 * under
        for i in np.argsort(cost)[:500]:
            for pts in self.paths(px, py, float(X[i]), float(Y[i])):
                if self.stub_ok(P, net, pts, w):
                    return float(cost[i]), float(X[i]), float(Y[i]), pts, w
        return None

    def draw(self, P, net, x, y, pts, w, via=True):
        side = P["sides"][0]
        self.k.track(pcbnew.F_Cu if side == "F" else pcbnew.B_Cu, pts, net, w)
        for a, b in zip(pts, pts[1:]):
            self.segs[side].append((a[0], a[1], b[0], b[1], w / 2, net))
        if via:
            self.k.via(x, y, net)
            self.vias.append((x, y, VIA_R, net))

    def to_centre_pad(self, P):
        """A chip's pin straight across to that chip's own big pad of the same net (its centre pad), if they
        face each other. Returns True if drawn."""
        side, (px, py), w = P["sides"][0], P["c"], min(0.25, self.width(P))
        for q in self.pads:
            r = q["r"]
            if q is P or q["ref"] != P["ref"] or q["net"] != P["net"] or side not in q["sides"] or (r[2] - r[0]) * (r[3] - r[1]) < 1.5:
                continue
            if r[0] + w / 2 <= px <= r[2] - w / 2:
                end = (px, r[1] + 0.15) if py < r[1] else (px, r[3] - 0.15)
            elif r[1] + w / 2 <= py <= r[3] - w / 2:
                end = (r[0] + 0.15, py) if px < r[0] else (r[2] - 0.15, py)
            else:
                continue
            if math.hypot(end[0] - px, end[1] - py) < 2.0 and self.stub_ok(P, P["net"], [(px, py), end], w):
                self.draw(P, P["net"], 0, 0, [(px, py), end], w, via=False)
                return True
        return False

    def left_out(self, j):
        q = self.pads[j]
        return q["ref"] in self.leave or (q["ref"], q["num"]) in self.leave

    def link(self, group, reach, reached_only):
        """The shortest clear track from a pad of `group` to copper of the same net outside it: a pad, or a via.
        `reached_only`: only to copper that already reaches the plane. Returns (gap, pad, points, width, other pad) or None."""
        best = None
        net = self.pads[group[0]]["net"]
        for j in group:
            if self.left_out(j):
                continue
            P = self.pads[j]
            side, (px, py) = P["sides"][0], P["c"]
            ends = []
            for i, q in enumerate(self.pads):
                if q["net"] == net and i not in group and side in q["sides"] and not self.left_out(i) \
                        and (i in self.reached or not reached_only) and self.near(q["r"], px, py, reach + 1.0):
                    ends.append((q["c"], q["r"], min(self.width(P), self.width(q), 0.25), i))
            for v in self.vias:
                if v[3] == net and abs(v[0] - px) < reach + 1.0 and abs(v[1] - py) < reach + 1.0:
                    ends.append(((v[0], v[1]), (v[0] - v[2], v[1] - v[2], v[0] + v[2], v[1] + v[2]), min(self.width(P), 0.25), None))
            for (ex, ey), er, w, i in ends:
                for pts in self.paths(px, py, ex, ey):
                    X, Y = along(pts)
                    out = (d_rect(X, Y, P["r"]) > 0) & (d_rect(X, Y, er) > 0)
                    gap = 0.03 * float(out.sum())                   # the length that is outside both ends
                    if gap <= reach and (best is None or gap < best[0]) and self.stub_ok(P, net, pts, w):
                        best = (gap, P, pts, w, i)
        return best

    def run(self, reaches=(0.6, 1.0), hop=0.6):
        """Draws the joins. Returns (drawn, left, inward, links): drawn = [(net, ref, pad, x, y)] one per via,
        left = [(net, [ref.pad, ...], why)], inward = ground pins joined to their chip's centre pad,
        links = pads joined by a track to a neighbour of the same net.

        A pad gets its own via if one fits within `reaches` of it. If none does, it is joined to a neighbour of the
        same net that is no more than `hop` away. Whatever is left after that is reported, not forced: a long stub
        to a far-off via is worse than a place made for it by hand."""
        drawn, inward, links = [], 0, 0
        for group in self.clusters():                      # ground pins that can go straight to their chip's centre pad
            for j in group:
                P = self.pads[j]
                if len(group) == 1 and P["net"] == "GND" and not self.left_out(j) and self.to_centre_pad(P):
                    inward += 1

        def via_for(group):
            net = self.pads[group[0]]["net"]
            for reach in reaches:
                found = [(self.best(self.pads[j], net, reach), j) for j in group if not self.left_out(j)]
                found = [(f, j) for f, j in found if f]
                if found:
                    return min(found, key=lambda fj: fj[0][0])
            return None

        for _ in range(4):
            groups = self.clusters()
            groups.sort(key=lambda g: (not any(self.pads[j]["ref"][0] == "U" for j in g), min(self.pads[j]["c"][0] for j in g)))
            waiting = []
            for group in groups:
                if all(self.left_out(j) for j in group):
                    continue
                got = via_for(group)
                if got:
                    (cost, x, y, pts, w), j = got
                    P = self.pads[j]
                    self.draw(P, P["net"], x, y, pts, w)
                    drawn.append((P["net"], P["ref"], P["num"], x, y))
                    if w >= 0.4 and P["ref"][0] == "C":         # a big capacitor: a second via if there is room close by
                        more = self.best(P, P["net"], reaches[0])
                        if more:
                            self.draw(P, P["net"], more[1], more[2], more[3], more[4])
                            drawn.append((P["net"], P["ref"], P["num"], more[1], more[2]))
                    self.reached.update(group)
                    continue
                lk = self.link(group, hop, True)
                if lk:
                    self.draw(lk[1], lk[1]["net"], 0, 0, lk[2], lk[3], via=False)
                    self.reached.update(group)
                    links += 1
                else:
                    waiting.append(group)
            merged = False
            for group in waiting:                               # no via and no joined neighbour: join a neighbour
                lk = self.link(group, hop, False)               # that is waiting too, and look again as one group
                if lk:
                    self.draw(lk[1], lk[1]["net"], 0, 0, lk[2], lk[3], via=False)
                    links += 1
                    merged = True
            if not merged:
                break
        # A big capacitor's pad wants two vias of its own close by, however else it is joined: a pad that a
        # hand-drawn track already joins to its plane somewhere else would otherwise get none, and the whole
        # supply would pass through that one track.
        for j, P in enumerate(self.pads):
            if P["net"] in self.nets and P["ref"][0] == "C" and self.width(P) >= 0.4 and not self.left_out(j) and len(P["sides"]) == 1:
                one = np.array([0.0])
                near = sum(1 for v in self.vias if v[3] == P["net"] and float(d_rect(one + v[0], one + v[1], P["r"])[0]) <= 1.0)
                while near < 2:
                    more = self.best(P, P["net"], reaches[0])
                    if not more:
                        break
                    self.draw(P, P["net"], more[1], more[2], more[3], more[4])
                    drawn.append((P["net"], P["ref"], P["num"], more[1], more[2]))
                    near += 1
        left = []
        for group in self.clusters():
            net = self.pads[group[0]]["net"]
            names = ["%s.%s" % (self.pads[j]["ref"], self.pads[j]["num"]) for j in group]
            why = "left on purpose" if all(self.left_out(j) for j in group) else "no room for a via over its plane within %.1f mm" % reaches[-1]
            left.append((net, names, why))
        return drawn, left, inward, links
