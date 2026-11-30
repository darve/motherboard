"""Asks JLCPCB's parts store about every bought part in circuit.py: is it listed, and how many are in stock today?
Reads only. Orders nothing. Sends nothing but the shop numbers.

    python3 hardware/tools/core/check_stock.py

Run it before any order. Stock moves from day to day; a part "not listed" needs a new number in circuit.py.
"""
import collections
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circuit

URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def ask(code):
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 10}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        found = json.load(r)["data"]["componentPageInfo"]["list"] or []
    return next((o for o in found if o.get("componentCode") == code), None)


def main():
    parts = circuit.build().parts
    refs = collections.defaultdict(list)
    for ref, p in parts.items():
        if p["lcsc"]:
            refs[p["lcsc"]].append(ref)
    rows = []
    for code in sorted(refs):
        try:
            o = ask(code)
        except Exception as e:                                   # no network, or the store changed its answer
            rows.append((-2, code, "NO ANSWER (%s)" % type(e).__name__, ""))
            continue
        if o is None:
            rows.append((-1, code, "NOT LISTED", ""))
        else:
            rows.append((o.get("stockCount") or 0, code, o.get("componentModelEn") or "", o.get("componentBrandEn") or ""))
        time.sleep(0.4)
    print("JLCPCB's parts store, %s: %d kinds of bought part on the card" % (time.strftime("%Y-%m-%d"), len(rows)))
    for stock, code, model, brand in sorted(rows):
        need = len(refs[code])
        flag = "" if stock >= 50 * need else "   <-- LOOK"
        print("  %-10s %-26s %-30s on the card x%-3d in stock %s%s" % (code, model[:26], brand[:30], need, stock if stock >= 0 else "-", flag))
    bad = [r for r in rows if r[0] < 50 * len(refs[r[1]])]
    print("to look at: %d (not listed, no answer, or fewer than 50 cards' worth)" % len(bad))
    return 1 if any(r[0] < 0 for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
