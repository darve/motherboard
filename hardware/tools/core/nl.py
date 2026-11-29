"""Reads a KiCad netlist (kicad-cli sch export netlist --format kicadsexpr). No dependencies."""
import re

_TOK = re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+)')


def parse(text):
    stack, cur = [], []
    for m in _TOK.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append(cur)
            cur = []
        elif t == ')':
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(t[1:-1].replace('\\"', '"'))
        else:
            cur.append(t)
    return cur[0]


def kids(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def kid(node, name, default=None):
    k = kids(node, name)
    return k[0] if k else default


class Netlist:
    """parts[ref] = dict(value, footprint, sheet, fields); nets[name] = [(ref, pin, pinfunction)];
    pin_net[(ref, pin)] = net name."""

    def __init__(self, path):
        t = parse(open(path).read())
        self.parts, self.nets, self.pin_net, self.pin_name = {}, {}, {}, {}
        for c in kids(kid(t, 'components'), 'comp'):
            ref = kid(c, 'ref')[1]
            fields = {f[1][1]: (f[2] if len(f) > 2 else '') for f in kids(kid(c, 'fields', []), 'field')}
            sheet = kid(c, 'sheetpath')
            sname = ''
            if sheet:
                names = kid(sheet, 'names')
                sname = names[1] if names else ''
            self.parts[ref] = dict(value=kid(c, 'value')[1], footprint=(kid(c, 'footprint') or ['', ''])[1],
                                   sheet=sname, fields=fields)
        for n in kids(kid(t, 'nets'), 'net'):
            name = kid(n, 'name')[1]
            nodes = []
            for node in kids(n, 'node'):
                ref, pin = kid(node, 'ref')[1], kid(node, 'pin')[1]
                fn = kid(node, 'pinfunction')
                fn = fn[1] if fn else ''
                nodes.append((ref, pin, fn))
                self.pin_net[(ref, pin)] = name
                self.pin_name[(ref, pin)] = fn
            self.nets[name] = nodes

    def pins(self, ref):
        return sorted(((p, self.pin_name[(r, p)], n) for (r, p), n in self.pin_net.items() if r == ref),
                      key=lambda x: (len(x[0]), x[0]))

    def on_sheet(self, sheet):
        return sorted(r for r, p in self.parts.items() if p['sheet'].strip('/') == sheet.strip('/'))
