"""Prints the card's contact list as a Markdown table, straight from circuit.py (so the two cannot drift apart).

    python3 hardware/tools/core/pinlist.py > hardware/core/PINS.md
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import circuit  # noqa: E402

RP_NAME = {v: "GPIO%d" % k for k, v in {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 8, 6: 9, 7: 10, 8: 12, 9: 13, 10: 14, 11: 15, 12: 16,
                                        13: 17, 14: 18, 15: 19, 16: 27, 17: 28, 18: 29, 19: 31, 20: 32, 21: 33, 22: 34, 23: 35,
                                        24: 36, 25: 37, 26: 40, 27: 41, 28: 42, 29: 43}.items()}
RP_NAME.update({24: "SWCLK", 25: "SWDIO", 26: "RUN", 51: "USB D-", 52: "USB D+", 60: "BOOTSEL (QSPI_SS)"})
P4_NAME = {v: "GPIO%d" % k for k, v in {0: 104, 24: 52, 25: 53, 30: 60, 35: 66, 36: 68, 37: 69, 38: 70, 39: 80, 40: 81, 41: 82,
                                        42: 83, 43: 84, 44: 86, 45: 87, 46: 88, 47: 89, 48: 90, 49: 92, 50: 93, 51: 94, 52: 95,
                                        53: 97, 54: 98}.items()}
CODEC = {11: "ROUT1", 12: "LOUT1", 23: "RIN1", 24: "LIN1"}
# net -> (direction seen from the card, level and peak current, note)
ABOUT = {
    "LINE_IN_L": ("in", "1 V rms", "Ground on both sides"), "LINE_IN_R": ("in", "1 V rms", "Ground on both sides"),
    "HP_OUT_L": ("out", "1 V rms, 90 mA into 16 ohm", "After the 100 uF capacitor and 22 ohm on the card"),
    "HP_OUT_R": ("out", "1 V rms, 90 mA", ""), "HP_DETECT": ("in", "3.3 V", "The jack's tip switch. Filter and pull-up on the card"),
    "SPARE": ("both", "0 to 3.3 V", "The one free pin. Can read an analogue level"),
    "ADC_IN": ("in", "0 to 3.3 V", "Battery level, later"), "KEY_INT": ("in", "3.3 V", "The key expander pulls it low. 10k pull-up on the card"),
    "ENC_A": ("in", "3.3 V", ""), "ENC_B": ("in", "3.3 V", ""), "RP_RUN": ("in", "3.3 V", "RESET: a button to ground. Also the screen's reset"),
    "SWDIO": ("both", "3.3 V", "Debug. Bench use"), "SWCLK": ("in", "3.3 V", "Debug. Bench use"),
    "BOOT": ("in", "3.3 V", "A button to ground: the RP2350's USB loader"),
    "SPK_P": ("out", "5 V switching, 0.6 A peak over two contacts", "After the bead on the card"),
    "SPK_N": ("out", "as SPK_P", ""), "+5VA": ("power in", "4.5 to 5.25 V, 0.6 A peak over two contacts",
                                              "5 V for the amp and the codec's regulator only. On the face board: join it to 5 V at the USB socket, not at the card"),
    "I2C_SCL": ("out", "3.3 V", "The face board's own bus (key expander at 0x20). 4.7k pull-ups on the card"),
    "I2C_SDA": ("both", "3.3 V", ""), "LCD_CS": ("out", "3.3 V", "10k pull-up on the card"), "LCD_DC": ("out", "3.3 V", ""),
    "LCD_WR": ("out", "3.3 V", "22 ohm in series on the card"), "LCD_TE": ("in", "3.3 V", ""),
    "LED_DATA": ("out", "3.3 V", "Level shifter and 10k pull-down on the face board"), "LCD_BL": ("out", "3.3 V", "Backlight brightness"),
    "USB_DM": ("both", "USB", "27 ohm on the card"), "USB_DP": ("both", "USB", ""),
    "UART_RX": ("in", "3.3 V", "Spare serial pair (MIDI one day)"), "UART_TX": ("out", "3.3 V", ""),
    "SD_CMD": ("both", "3.3 V", "47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket"), "SD_CLK": ("out", "3.3 V", "33 ohm on the card. Ground on both sides"),
    "+3V3": ("power out", "3.3 V, 0.3 A over two contacts", "For the screen, the card socket, the expander"),
    "+5V": ("power in", "4.5 to 5.25 V, 1 A over two contacts", "5 V for the logic"),
}
for i in range(8):
    ABOUT["LCD_D%d" % i] = ("out", "3.3 V", "22 ohm in series on the card")
for i in range(4):
    ABOUT["SD_D%d" % i] = ("both", "3.3 V", "47k pull-up and a series resistor place (0 ohm) on the FACE board, at the socket")


def owner(c, net):
    """(chip, its pin) a contact belongs to, looking through one series part."""
    nets = c.nets()
    seen, todo = {net}, [net]
    while todo:
        n = todo.pop()
        for ref, pad in nets[n]:
            if ref == "U1" and int(pad) in RP_NAME:
                return "RP2350", RP_NAME[int(pad)]
            if ref == "U3" and int(pad) in P4_NAME:
                return "P4", P4_NAME[int(pad)]
            if ref == "U8" and int(pad) in CODEC:
                return "P4", "codec " + CODEC[int(pad)]
            if ref == "U9":
                return "P4", "amp"
        if len(seen) > 6:
            break
        for ref, pad in nets[n]:
            p = c.parts[ref]
            if re.match(r"^(R|C|FB)\d+$", ref) and not (ref[0] == "C" and "GND" in p["pins"].values()):
                for other in p["pins"].values():
                    if other and other not in seen and other != "GND" and not other.startswith("+"):
                        seen.add(other)
                        todo.append(other)
    return "", ""


def rows(c, pins):
    out = ["| Contact | Face | Name | Dir | Level, peak current | Chip | Its pin | Notes |", "|---|---|---|---|---|---|---|---|"]
    for n in pins:
        net = circuit.EDGE[n]
        face = "top" if n % 2 else "under"
        if net == "GND":
            note = "**Ground on the face board only.** Not joined on the card: the face board must ground it" if n in circuit.EDGE_FACE_GROUND else ""
            out.append("| %d | %s | GND | | | | |%s|" % (n, face, " %s " % note if note else " "))
            continue
        d, level, note = ABOUT.get(net, ("", "", ""))
        chip, pin = ("", "") if net.startswith("+") else owner(c, net)
        name = {"RP_RUN": "RESET", "+3V3": "3V3_OUT", "+5V": "5V_IN", "+5VA": "5V_AUDIO"}.get(net, net)
        out.append("| %d | %s | %s | %s | %s | %s | %s | %s |" % (n, face, name, d, level, chip, pin, note))
    return "\n".join(out)


def main():
    c = circuit.build()
    e = circuit.EDGE
    sig = sum(1 for v in e.values() if v != "GND" and not v.startswith("+"))
    print("# Core card: the 67 contacts\n")
    print("Made by `hardware/tools/core/pinlist.py` from `circuit.py`. Do not edit by hand.\n")
    print("\"Dir\" is seen from the card. Odd contacts are on the card's top face (away from the face board), even ones")
    print("underneath. Contact n sits 20.5 - n/4 mm from the long edge by contact 75.\n")
    print("Four ground contacts, %s, are ground on the face board only: the card does not join them to anything,"
          % ", ".join(str(n) for n in sorted(circuit.EDGE_FACE_GROUND)))
    print("so the face board must. They lie between the audio contacts and screen them from each other.\n")
    print("## Short part (contacts 1 to 23): analogue audio on top, quiet lines underneath\n")
    print(rows(c, range(1, 24)))
    print("\n## Long part, by the key (32 to 39): the speaker, and 5 V for the audio\n")
    print(rows(c, range(32, 40)))
    print("\n## Long part, middle (40 to 67): digital. Screen bus and I2C on top; LEDs, USB, serial and the card underneath\n")
    print(rows(c, range(40, 68)))
    print("\n## Long part, far end (68 to 75): power for the logic\n")
    print(rows(c, range(68, 76)))
    print("\nCount: %d signals, %d power, %d ground." % (sig, sum(v.startswith("+") for v in e.values()), sum(v == "GND" for v in e.values())))


if __name__ == "__main__":
    main()
