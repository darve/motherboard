"""The core card's circuit, written out as data: every part, and the net on every pin.

    python3 hardware/tools/core/circuit.py          # prints a summary and runs the checks

Where each block comes from (the netlists of boards that exist; see check_sources.py, which compares them):

  RP2350A + flash + crystal + core supply   megacondenser v6 (hardware/v6), which follows Raspberry Pi's minimal
                                            design. The chip is the 60-pin RP2350A, not v6's 80-pin RP2350B.
  ESP32-P4 + flash + crystal + 1.1 V supply megacondenser v5 (hardware/v5), which follows Espressif's reference.
  ES8388 codec, NS4150B amp, LP5907         megacondenser v4b (hardware/v4b): the board being built and heard.
  3.3 V converter                           megacondenser v5's (TLV62569, 2 A).

What is new here, and so has never been built: the link between the two chips, the M.2 edge, the test pads, a
bead in front of the codec's regulator, and the choice of pins on both chips. Each is marked NEW below.
"""
import collections

GND = "GND"


class Circuit:
    def __init__(self):
        self.parts = collections.OrderedDict()   # ref -> dict(value, fp, pins{pad: net}, lcsc, group, near, dnp, note)
        self._n = collections.Counter()

    def add(self, ref, value, fp, pins, lcsc="", group="", near=None, note="", side=None):
        assert ref not in self.parts, ref
        self.parts[ref] = dict(value=value, fp=fp, pins={str(k): v for k, v in pins.items()}, lcsc=lcsc,
                               group=group, near=near, note=note, side=side)
        return ref

    def two(self, prefix, value, fp, a, b, **kw):
        self._n[prefix] += 1
        return self.add("%s%d" % (prefix, self._n[prefix]), value, fp, {1: a, 2: b}, **kw)

    def nets(self):
        nets = collections.defaultdict(list)
        for ref, p in self.parts.items():
            for pad, net in p["pins"].items():
                if net:
                    nets[net].append((ref, pad))
        return nets


# ---------------------------------------------------------------- footprints and stock parts

C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
# KiCad's 0402 capacitor without the two short lines printed beside its pads (the card's own library). For the one
# capacitor that stands so close to the codec's regulator that its printed outline would touch the regulator's.
C0402_NOPRINT = "core:C_0402_1005Metric_NoPrint"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
R0402 = "Resistor_SMD:R_0402_1005Metric"
SOT235 = "Package_TO_SOT_SMD:SOT-23-5"
FLASH_FP = "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm"      # 0.8 mm tall. The SOIC-8 is 2.16 mm
XTAL = "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm"
TP = "TestPoint:TestPoint_Pad_D1.0mm"

# value -> (footprint, LCSC). Numbers are the ones the megacondenser boards already use; "" = still to look up.
CAPS = {
    "100nF": (C0402, "C1525"), "10nF": (C0402, "C15195"), "1uF": (C0402, "C52923"), "1uF/noprint": (C0402_NOPRINT, "C52923"), "4.7uF/0402": (C0402, "C23733"),
    "15pF": (C0402, "C1548"), "22pF": (C0402, "C1555"), "6.8pF": (C0402, "C1576"),
    "10uF": (C0603, "C19702"), "4.7uF": (C0603, "C19666"),
    "10uF/0805": (C0805, "C15850"), "22uF": (C0805, "C45783"), "100uF": (C1206, "C15008"),
}
RES = {
    "0R": "C17168", "22R": "C25092", "27R": "C25100", "33R": "C25105", "1k": "C11702", "2.2k": "C25879", "4.7k": "C25900",
    "10k": "C25744", "47k": "C25792", "100k": "C25741", "453k": "C170322", "499k": "C25793",
}


def build():
    c = Circuit()

    def cap(value, net, group, near=None, to=GND, **kw):
        fp, lcsc = CAPS[value]
        return c.two("C", value.split("/")[0], fp, net, to, lcsc=lcsc, group=group, near=near, **kw)

    def res(value, a, b, group, near=None, **kw):
        return c.two("R", value, R0402, a, b, lcsc=RES[value], group=group, near=near, **kw)

    def tp(net, label, group):
        return c.two("TP", label, TP, net, None, group=group)

    # ============================================================ RP2350A: everything seen and touched
    # Pin numbers are the QFN-60's, from KiCad's own RP2350A symbol (check_sources.py compares them).
    rp_gpio = {  # GPIO -> net
        0: "RP_D0", 1: "RP_D1", 2: "RP_D2", 3: "RP_D3", 4: "RP_D4", 5: "RP_D5", 6: "RP_D6", 7: "RP_D7",
        8: "LCD_TE", 9: "RP_WR", 10: "LCD_DC", 11: "LCD_CS",
        12: "I2C_SDA", 13: "I2C_SCL",          # I2C0: the face board's bus (key expander). Not the codec's
        14: "LED_DATA", 15: "LCD_BL",
        16: "ENC_A", 17: "ENC_B", 18: "KEY_INT",
        19: "P4_EN_RP",                        # the P4's reset: the lowest link pin, since its track leaves southwards
        20: "LINK_TX_RP", 21: "LINK_RX_RP",    # UART1: the link to the P4
        22: None,                              # spare, not used: no line can leave this pin (pin 34). It had a test pad
                                               # (TP15) until 2026-11-30; see the test pads below
        23: "P4_BOOT_RP", 24: "P4_READY",      # in this order the link's tracks reach the P4's pins without crossing
        25: "RP_GPIO25",                       # spare, on a test pad
        26: "SPARE", 27: "ADC_IN",             # both can read an analogue level; this way round their tracks do not cross
        28: "UART_TX", 29: "UART_RX",          # UART0: spare pair for the face board (MIDI one day)
    }
    rp_pad = {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 8, 6: 9, 7: 10, 8: 12, 9: 13, 10: 14, 11: 15, 12: 16, 13: 17, 14: 18,
              15: 19, 16: 27, 17: 28, 18: 29, 19: 31, 20: 32, 21: 33, 22: 34, 23: 35, 24: 36, 25: 37, 26: 40, 27: 41,
              28: 42, 29: 43}
    pins = {rp_pad[g]: n for g, n in rp_gpio.items()}
    for p in (1, 11, 20, 30, 38, 45):
        pins[p] = "+3V3"                        # IOVDD
    for p in (6, 23, 39):
        pins[p] = "RP_1V1"                      # DVDD
    pins.update({21: "RP_XIN", 22: "RP_XOUT", 24: "SWCLK", 25: "SWDIO", 26: "RP_RUN", 44: "+3V3",   # ADC_AVDD
                 46: "RP_VREG_AVDD", 47: GND, 48: "RP_VREG_LX", 49: "+3V3", 50: "RP_1V1",          # PGND, LX, VIN, FB
                 51: "RP_USB_DM", 52: "RP_USB_DP", 53: "+3V3", 54: "+3V3",                          # USB_OTP_VDD, QSPI_IOVDD
                 55: "RP_QSPI_SD3", 56: "RP_QSPI_SCLK", 57: "RP_QSPI_SD0", 58: "RP_QSPI_SD2", 59: "RP_QSPI_SD1",
                 60: "RP_QSPI_SS", 61: GND})
    c.add("U1", "RP2350A", "Package_DFN_QFN:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm", pins, lcsc="C42411118", group="RP")
    for p in (1, 11, 20, 30, 38, 45, 54):       # 100 nF at the 3.3 V pins, as Raspberry Pi's minimal design: one each,
        cap("100nF", "+3V3", "RP", near=("U1", p))   # with 44 + 45 sharing one and 53 + 54 sharing one
    # The 1.1 V pins: 100 nF at the two nearest the regulator, 4.7 uF at the one furthest from it (pin 23). That is
    # what Raspberry Pi's datasheet asks (6.1.3 and 6.3.8.1). Their minimal board, and megacondenser v6 after it,
    # have 100 nF at all three, and so had this card until 2026-11-30 (changed then; decided by David). The part
    # has the same 0402 pads, so no copper moved.
    for p in (6, 23, 39):
        cap("4.7uF/0402" if p == 23 else "100nF", "RP_1V1", "RP", near=("U1", p))
    cap("4.7uF/0402", "+3V3", "RP", near=("U1", 49), note="core supply in", side="F")
    cap("4.7uF/0402", "RP_1V1", "RP", near=("U1", 50), note="core supply out", side="F")
    cap("4.7uF/0402", "RP_VREG_AVDD", "RP", near=("U1", 46), side="F")
    res("33R", "+3V3", "RP_VREG_AVDD", "RP", near=("U1", 46), side="F")
    c.add("L1", "3.3uH", "rpi:abracon_aota-b201610s3r3-101-t", {1: "RP_1V1", 2: "RP_VREG_LX"}, lcsc="C42411119",
          group="RP", near=("U1", 48), note="AOTA-B201610S3R3-101-T. Pad 1 to 1.1 V, pad 2 to the chip. Do not substitute")
    cap("10uF", "+3V3", "RP", near=("U1", 49), side="F")
    # flash
    c.add("U2", "W25Q128JVPIQ", FLASH_FP, {1: "RP_QSPI_SS", 2: "RP_QSPI_SD1", 3: "RP_QSPI_SD2", 4: GND, 5: "RP_QSPI_SD0",
                                          6: "RP_QSPI_SCLK", 7: "RP_QSPI_SD3", 8: "+3V3", 9: GND}, lcsc="C190862", group="RP",
          near=("U1", 57))
    cap("100nF", "+3V3", "RP", near=("U2", 8))
    res("10k", "+3V3", "RP_QSPI_SS", "RP", near=("U1", 60))
    res("1k", "BOOT", "RP_QSPI_SS", "RP", near=("U1", 60), note="BOOT contact: a button to ground on the face board")
    # crystal
    c.add("Y1", "12MHz", XTAL, {1: "RP_XIN", 2: GND, 3: "RP_XTAL_O", 4: GND}, lcsc="C20625731", group="RP",
          near=("U1", 21), note="ABM8-272-T3, the one Raspberry Pi specify")
    cap("15pF", "RP_XIN", "RP", near=("Y1", 1), side="F")
    cap("15pF", "RP_XTAL_O", "RP", near=("Y1", 3), side="F")
    res("1k", "RP_XTAL_O", "RP_XOUT", "RP", near=("U1", 22), side="F")
    # USB, reset
    res("27R", "RP_USB_DP", "USB_DP", "RP", near=("U1", 52), side="F")
    res("27R", "RP_USB_DM", "USB_DM", "RP", near=("U1", 51), side="F")
    res("10k", "+3V3", "RP_RUN", "RP", near=("U1", 26), note="RESET contact is this net")
    # display: series resistors at the driving end
    for i in range(8):
        res("22R", "RP_D%d" % i, "LCD_D%d" % i, "RP", near=("U1", rp_pad[i]), side="F")
    res("22R", "RP_WR", "LCD_WR", "RP", near=("U1", rp_pad[9]), side="F")
    res("10k", "+3V3", "LCD_CS", "RP", near=("U1", rp_pad[11]))
    # the face board's I2C bus and the key interrupt
    res("4.7k", "+3V3", "I2C_SDA", "RP", near=("U1", rp_pad[12]))
    res("4.7k", "+3V3", "I2C_SCL", "RP", near=("U1", rp_pad[13]))
    res("10k", "+3V3", "KEY_INT", "RP", near=("U1", rp_pad[18]))

    # ============================================================ NEW: the link between the chips
    res("33R", "LINK_TX_RP", "P4_U0RXD", "LINK", near=("U1", rp_pad[20]))              # RP2350 -> P4
    res("33R", "P4_U0TXD", "LINK_RX_RP", "LINK", near=("U1", rp_pad[21]))              # P4 -> RP2350
    res("1k", "P4_EN_RP", "CHIP_PU", "LINK", near=("U1", rp_pad[19]), note="RP2350 pulls low to hold the P4 in reset")
    res("1k", "P4_BOOT_RP", "P4_BOOT", "LINK", near=("U1", rp_pad[23]), note="RP2350 pulls low for the P4's loader")
    res("100k", "P4_READY", GND, "LINK", near=("U1", rp_pad[24]), note="reads low until the P4 firmware drives it")

    # ============================================================ ESP32-P4: the sound engine
    # Pad numbers and names are megacondenser's ESP32-P4 symbol's, as in v5's netlist.
    p4 = {n: None for n in range(1, 106)}
    p4_gpio = {
        30: "P4_READY", 35: "P4_BOOT", 36: "P4_STRAP36", 37: "P4_U0TXD", 38: "P4_U0RXD",
        34: "P4_STRAP34",                  # start-up pin (where the debug port appears): only its pull-up hangs on it
        39: "SD_D0", 40: "SD_D1", 41: "SD_D2", 42: "SD_D3", 43: "P4_SD_CLK", 44: "SD_CMD",   # SD slot 0: fixed pins
        # 45-48 share the card's supply pin (VDD_IO_5), which stays at 3.3 V here: no 1.8 V card mode
        45: "AMP_EN", 46: "HP_DET", 47: "I2S_ASDOUT", 48: "P4_LRCK", 49: "P4_DSDIN", 50: "P4_SCLK", 51: "P4_MCLK",
        52: "AUD_SCL", 53: "AUD_SDA", 54: "P4_GPIO54",
        24: "P4_USB_DM", 25: "P4_USB_DP", 0: "P4_GPIO0",
    }
    p4_pad = {0: 104, 24: 52, 25: 53, 30: 60, 34: 65, 35: 66, 36: 68, 37: 69, 38: 70, 39: 80, 40: 81, 41: 82, 42: 83, 43: 84,
              44: 86, 45: 87, 46: 88, 47: 89, 48: 90, 49: 92, 50: 93, 51: 94, 52: 95, 53: 97, 54: 98}
    for g, n in p4_gpio.items():
        p4[p4_pad[g]] = n
    for p in (9, 21, 62, 85, 96, 101, 102, 75, 77, 51):   # VDD_LP, VDD_IO_0/4/5/6, VDD_ANA, VDD_BAT, VDD_LDO, VDD_DCDCC, VDD_USBPHY
        p4[p] = "+3V3"
    for p in (26, 76, 91):
        p4[p] = "P4_VDD_HP"
    p4.update({54: "P4_VDD_HP1", 27: "P4_FLASH_CS", 28: "P4_FLASH_Q", 29: "P4_FLASH_WP", 30: "P4_VDDO_FLASH",
               31: "P4_FLASH_HOLD", 32: "P4_FLASH_CK", 33: "P4_FLASH_D", 59: "P4_VDDO_PSRAM", 67: "P4_VDDO_PSRAM",
               71: "P4_VDDO_FLASH", 72: "P4_VDDO_PSRAM", 73: "P4_VDDO_3", 74: "P4_VDDO_4", 78: "P4_FB_DCDC",
               79: "P4_EN_DCDC", 99: "P4_XTAL_N", 100: "P4_XTAL_P", 103: "CHIP_PU", 105: GND})
    c.add("U3", "ESP32-P4NRW32X", "megacondenser:ESP32-P4", p4, lcsc="C54540373", group="P4",
          note="revision 3.x (the part with the X). 32 MB PSRAM inside")
    # decoupling, pad by pad, as v5 (hardware/v5/place_hints.json)
    cap("10uF", "+3V3", "P4", near=("U3", 9)); cap("100nF", "+3V3", "P4", near=("U3", 9))        # VDD_LP
    cap("100nF", "+3V3", "P4", near=("U3", 21))                                                    # VDD_IO_0
    cap("100nF", "+3V3", "P4", near=("U3", 62))                                                    # VDD_IO_4
    cap("100nF", "+3V3", "P4", near=("U3", 85))                                                    # VDD_IO_5 (SD)
    cap("100nF", "+3V3", "P4", near=("U3", 96))                                                    # VDD_IO_6
    cap("100nF", "+3V3", "P4", near=("U3", 101))                                                   # VDD_ANA
    cap("10uF", "+3V3", "P4", near=("U3", 102)); cap("100nF", "+3V3", "P4", near=("U3", 102))     # VDD_BAT
    cap("10uF", "+3V3", "P4", near=("U3", 75)); cap("100nF", "+3V3", "P4", near=("U3", 75))       # VDD_LDO
    cap("10uF", "+3V3", "P4", near=("U3", 77)); cap("100nF", "+3V3", "P4", near=("U3", 77))       # VDD_DCDCC
    cap("10nF", "+3V3", "P4", near=("U3", 51)); cap("100nF", "+3V3", "P4", near=("U3", 51))       # VDD_USBPHY
    cap("4.7uF", "+3V3", "P4", near=("U3", 51))
    cap("100nF", "P4_VDD_HP", "P4", near=("U3", 26)); cap("100nF", "P4_VDD_HP", "P4", near=("U3", 76))
    cap("100nF", "P4_VDD_HP", "P4", near=("U3", 91)); cap("100nF", "P4_VDD_HP1", "P4", near=("U3", 54))
    res("0R", "P4_VDD_HP", "P4_VDD_HP1", "P4", near=("U3", 54), note="pin 54 is VDD_HP_1 on revision 3 chips")
    cap("1uF", "P4_VDDO_FLASH", "P4", near=("U3", 71))
    cap("1uF", "P4_VDDO_FLASH", "P4", near=("U3", 30)); cap("100nF", "P4_VDDO_FLASH", "P4", near=("U3", 30))
    cap("1uF", "P4_VDDO_PSRAM", "P4", near=("U3", 72))
    cap("1uF", "P4_VDDO_PSRAM", "P4", near=("U3", 59)); cap("100nF", "P4_VDDO_PSRAM", "P4", near=("U3", 59))
    cap("100nF", "P4_VDDO_PSRAM", "P4", near=("U3", 67))
    cap("1uF", "P4_VDDO_3", "P4", near=("U3", 73)); cap("1uF", "P4_VDDO_4", "P4", near=("U3", 74))
    # the 1.1 V core supply: the chip switches it on (EN) and trims it (FB)
    c.add("U5", "TLV62569DBVR", SOT235, {1: "P4_EN_DCDC", 2: GND, 3: "P4_DCDC_SW", 4: "+3V3", 5: "P4_FB_DCDC"},
          lcsc="C141836", group="P4PWR", near=("U3", 78))
    c.add("L2", "2.2uH", "Inductor_SMD:L_1008_2520Metric", {1: "P4_DCDC_SW", 2: "P4_VDD_HP"}, lcsc="C279858",
          group="P4PWR", near=("U5", 3))
    cap("4.7uF", "+3V3", "P4PWR", near=("U5", 4))
    cap("22uF", "P4_VDD_HP", "P4PWR", near=("L2", 2)); cap("10uF", "P4_VDD_HP", "P4PWR", near=("L2", 2))
    res("499k", "P4_VDD_HP", "P4_FB_DCDC", "P4PWR", near=("U5", 5)); res("499k", "P4_FB_DCDC", GND, "P4PWR", near=("U5", 5))
    cap("22pF", "P4_VDD_HP", "P4PWR", near=("U5", 5), to="P4_FB_DCDC")
    # flash
    c.add("U4", "W25Q128JVPIQ", FLASH_FP, {1: "P4_FLASH_CS", 2: "P4_FLASH_Q", 3: "P4_FLASH_WP", 4: GND, 5: "P4_FLASH_D",
                                          6: "P4_FLASH_CK", 7: "P4_FLASH_HOLD", 8: "P4_VDDO_FLASH", 9: GND}, lcsc="C190862", group="P4",
          near=("U3", 30))
    cap("100nF", "P4_VDDO_FLASH", "P4", near=("U4", 8))
    res("10k", "P4_VDDO_FLASH", "P4_FLASH_CS", "P4", near=("U4", 1))
    # crystal
    c.add("Y2", "40MHz", XTAL, {1: "P4_XTAL_XI", 2: GND, 3: "P4_XTAL_XO", 4: GND}, lcsc="C9010", group="P4", near=("U3", 100),
          note="YXC X322540MPB4SI: 40 MHz, 10 ppm, 15 pF load. 40 MHz is the only frequency the P4 takes")
    cap("22pF", "P4_XTAL_XI", "P4", near=("Y2", 1), side="F"); cap("22pF", "P4_XTAL_XO", "P4", near=("Y2", 3), side="F")
    res("0R", "P4_XTAL_XI", "P4_XTAL_P", "P4", near=("U3", 100), side="F")
    res("0R", "P4_XTAL_XO", "P4_XTAL_N", "P4", near=("U3", 99), side="F")
    # reset, straps
    res("10k", "+3V3", "CHIP_PU", "P4", near=("U3", 103)); cap("1uF", "CHIP_PU", "P4", near=("U3", 103))
    c.add("U7", "APX803-29SAG", "Package_TO_SOT_SMD:SOT-23", {1: GND, 2: "CHIP_PU", 3: "+3V3"}, lcsc="C460551", group="P4",
          near=("U3", 103), note="holds the P4 in reset until 3.3 V is up. Open-drain; pinout checked against Diodes' sheet. "
                                 "Diodes mark it not for new designs: find a successor before a second order")
    res("10k", "+3V3", "P4_BOOT", "P4", near=("U3", 66)); res("10k", "+3V3", "P4_STRAP36", "P4", near=("U3", 68))
    # SD card (slot 0), for the face board's socket
    res("33R", "P4_SD_CLK", "SD_CLK", "P4", near=("U3", 84), side="B")
    # The five 47k pull-ups (command and four data lines) are NOT on the card: they belong on the face board,
    # beside the card socket, where megacondenser v5 had them. The P4's pins are too close for them here.
    # the P4's own USB (serial / JTAG), to pads: how it takes firmware before the link works
    res("33R", "P4_USB_DP", "P4_USB_DP_T", "P4", near=("U3", 53)); res("33R", "P4_USB_DM", "P4_USB_DM_T", "P4", near=("U3", 52))

    # ============================================================ audio: ES8388, as megacondenser v4b
    c.add("U8", "ES8388", "megacondenser:QFN-28-1EP_4x4mm_P0.45mm_EP2.6x2.6mm", {
        1: "I2S_MCLK", 2: "+3V3", 3: "+3V3", 4: GND, 5: "I2S_SCLK", 6: "I2S_DSDIN", 7: "I2S_LRCK", 8: "I2S_ASDOUT_C",
        9: None, 10: "VREF", 11: "HP_R", 12: "HP_L", 13: GND, 14: "SPK_IN_N", 15: "SPK_IN_P", 16: "+3V3A", 17: "+3V3A",
        18: GND, 19: "ADCVREF", 20: "VMID", 21: None, 22: None, 23: "LINE_R_C", 24: "LINE_L_C", 25: None, 26: GND,
        27: "AUD_SDA", 28: "AUD_SCL", 29: GND}, lcsc="C365736", group="AUD",
        note="LIN2 / RIN2 (the microphone inputs) are left open: no microphone")
    cap("100nF", "+3V3", "AUD", near=("U8", 2)); cap("10uF/0805", "+3V3", "AUD", near=("U8", 3))
    cap("100nF", "+3V3A", "AUD", near=("U8", 16)); cap("100nF", "+3V3A", "AUD", near=("U8", 17))
    cap("10uF", "+3V3A", "AUD", near=("U8", 17))
    cap("100nF", "VREF", "AUD", near=("U8", 10)); cap("10uF", "VREF", "AUD", near=("U8", 10))
    cap("100nF", "ADCVREF", "AUD", near=("U8", 19)); cap("10uF", "ADCVREF", "AUD", near=("U8", 19))
    cap("10uF", "VMID", "AUD", near=("U8", 20))
    # I2S, with the series resistors v4b has; I2C pull-ups
    res("33R", "P4_MCLK", "I2S_MCLK", "AUD", near=("U3", 94), side="F")
    res("33R", "P4_SCLK", "I2S_SCLK", "AUD", near=("U3", 93), side="F")
    res("33R", "P4_LRCK", "I2S_LRCK", "AUD", near=("U3", 90), side="F")
    res("33R", "P4_DSDIN", "I2S_DSDIN", "AUD", near=("U3", 92), side="F")
    res("33R", "I2S_ASDOUT_C", "I2S_ASDOUT", "AUD", near=("U8", 8), side="F")
    res("4.7k", "+3V3", "AUD_SDA", "AUD", near=("U8", 27)); res("4.7k", "+3V3", "AUD_SCL", "AUD", near=("U8", 28))
    # line in
    cap("1uF", "LINE_IN_L", "AUD", near=("U8", 24), to="LINE_L_C", side="F")
    cap("1uF", "LINE_IN_R", "AUD", near=("U8", 23), to="LINE_R_C", side="F")
    res("100k", "LINE_IN_L", GND, "AUD", near=("U8", 24), side="F"); res("100k", "LINE_IN_R", GND, "AUD", near=("U8", 23), side="F")
    # headphones
    # (v4b has the capacitor first and the 22R after it; here the 22R comes first. Same parts in series, and it
    #  lets the resistors stand between codec and capacitor.)
    res("22R", "HP_L", "HP_L_C", "AUD", near=("U8", 12), side="F"); res("22R", "HP_R", "HP_R_C", "AUD", near=("U8", 11), side="F")
    cap("100uF", "HP_L_C", "AUD", near=("U8", 12), to="HP_OUT_L", side="F")
    cap("100uF", "HP_R_C", "AUD", near=("U8", 11), to="HP_OUT_R", side="F")
    res("2.2k", "HP_OUT_L", GND, "AUD", near=("U8", 12)); res("2.2k", "HP_OUT_R", GND, "AUD", near=("U8", 11))
    # headphone detect: v5's values, made for a P4 pin. The contact is the jack's tip switch
    res("2.2k", "HP_DETECT", "HP_DET", "AUD", near=("U8", 11)); res("100k", "+3V3", "HP_DET", "AUD", near=("U3", 88))
    cap("4.7uF", "HP_DET", "AUD", near=("U8", 11))
    # the codec's own quiet supply
    c.add("U10", "LP5907MFX-3.3", SOT235, {1: "+5VA_F", 2: GND, 3: "+5VA_F", 4: None, 5: "+3V3A"}, lcsc="C80670",
          group="AUD", near=("U8", 17))
    c.add("FB3", "600R", "Inductor_SMD:L_0603_1608Metric", {1: "+5VA", 2: "+5VA_F"}, lcsc="C85833", group="AUD", near=("U10", 1),
          note="NEW: a bead between the amp's 5 V and the regulator. Not on v4b")
    cap("1uF/noprint", "+5VA_F", "AUD", near=("U10", 1)); cap("1uF", "+3V3A", "AUD", near=("U10", 5))

    # ============================================================ speaker amp: NS4150B, as v4b
    c.add("U9", "NS4150B", "Package_SO:MSOP-8_3x3mm_P0.65mm", {
        1: "AMP_EN", 2: "AMP_BYP", 3: "AMP_INP", 4: "AMP_INN", 5: "SPK_LN", 6: "+5VA", 7: GND, 8: "SPK_LP"},
        lcsc="C189961", group="AMP")
    cap("100nF", "SPK_IN_P", "AMP", near=("U8", 15), to="AMP_CP"); cap("100nF", "SPK_IN_N", "AMP", near=("U8", 14), to="AMP_CN")
    res("100k", "AMP_CP", "AMP_INP", "AMP", near=("U9", 3)); res("100k", "AMP_CN", "AMP_INN", "AMP", near=("U9", 4))
    cap("1uF", "AMP_BYP", "AMP", near=("U9", 2)); res("100k", "AMP_EN", GND, "AMP", near=("U9", 1))
    c.add("FB1", "600R 1.5A", "Inductor_SMD:L_0805_2012Metric", {1: "SPK_LP", 2: "SPK_P"}, lcsc="C21286", group="AMP",
          near=("U9", 8), side="B")
    c.add("FB2", "600R 1.5A", "Inductor_SMD:L_0805_2012Metric", {1: "SPK_LN", 2: "SPK_N"}, lcsc="C21286", group="AMP",
          near=("U9", 5), side="B")
    cap("100nF", "+5VA", "AMP", near=("U9", 6)); cap("10uF/0805", "+5VA", "AMP", near=("U9", 6))
    cap("100uF", "+5VA", "AMP", near=("U9", 6), side="F"); cap("100uF", "+5VA", "AMP", near=("U9", 6), side="F")

    # ============================================================ 3.3 V for both chips and the face board
    c.add("U6", "TLV62569DBVR", SOT235, {1: "BUCK_EN", 2: GND, 3: "BUCK_SW", 4: "+5V", 5: "BUCK_FB"}, lcsc="C141836",
          group="PWR")
    c.add("L3", "2.2uH", "Inductor_SMD:L_1008_2520Metric", {1: "BUCK_SW", 2: "+3V3"}, lcsc="C279858", group="PWR",
          near=("U6", 3))
    cap("10uF/0805", "+5V", "PWR", near=("U6", 4)); cap("22uF", "+3V3", "PWR", near=("L3", 2)); cap("22uF", "+3V3", "PWR", near=("L3", 2))
    res("100k", "+5V", "BUCK_EN", "PWR", near=("U6", 1))
    res("453k", "BUCK_FB", "+3V3", "PWR", near=("U6", 5)); res("100k", "BUCK_FB", GND, "PWR", near=("U6", 5))
    cap("6.8pF", "BUCK_FB", "PWR", near=("U6", 5), to="+3V3")
    cap("10uF/0805", "+5V", "PWR", near=("J1", 73), note="where 5 V comes onto the card")
    # NEW, 2026-11-30: 100 nF from 5 V to ground where the six memory-card lines leave the 5 V strip. On the
    # underside they run along the top edge over that strip (layer 3), which is their return path there; its only
    # other capacitors are at its two ends, the nearer one 30 mm away. David, the same day: the card's speed
    # matters. Added last among the capacitors, so no other part's name changes.
    cap("100nF", "+5V", "PWR", near=("U3", 84), note="return path of the memory-card lines, at the P4 end of the 5 V strip")
    # NEW, 2026-11-30: a second 100 nF for the RP2350's flash, at the flash itself (decided by David). The first
    # one (C15, "near U2 pin 8" above) stands under the RP2350's flash pins, 5.6 mm from the flash, because nothing
    # nearer the flash can take a via; Raspberry Pi's own board has theirs 2.5 mm away. This one needs no via: on
    # the top face it joins the flash's supply pad straight to the flash's ground paddle. Added after every other
    # capacitor, so no other part's name changes.
    cap("100nF", "+3V3", "RP", near=("U2", 9), note="at the flash: its supply pad to its ground paddle")
    # NEW, 2026-11-30: a 10k pull-up on the P4's GPIO34 (pin 65). Espressif's datasheet: this start-up pin has no
    # pull resistor inside and must not be left floating; megacondenser v5 held it high with 10k too (there it
    # carried LCD_CS). High = the debug port stays on the chip's own USB pins, and GPIO2 to 5 stay ordinary pins.
    # It was open here until a scan found a place: the top face, just above the pin. Added after every other
    # resistor, so no other part's name changes.
    res("10k", "+3V3", "P4_STRAP34", "P4", near=("U3", 65), side="F",
        note="GPIO34 must not float (Espressif). To pin 62, the 3.3 V pin of this pin's own group")

    # ============================================================ NEW: the M.2 edge (key E, 67 contacts)
    c.add("J1", "M.2 key E", "core:M.2_2280-xx-E", {n: (None if n in EDGE_FACE_GROUND else net) for n, net in EDGE.items()},
          group="EDGE")

    # ============================================================ NEW: test pads
    # None for RESET, BOOT or the debug pair: those four lines are on contacts 16 to 22, and pads for them would
    # have stood on the far side of the RP2350 from where the lines leave it. (Decided by David, 2026-11-29.)
    # Two more were taken out on 2026-11-30 (decided by David): the codec's 3.3 V (was TP3) and the RP2350's 1.1 V
    # (was TP5). Each supply lives at the other end of the card from the pads' rows, and a track that long would
    # hang an aerial on a supply that must stay quiet. Measure them on C59 and on the marked end of L1 instead.
    # Their two numbers are skipped, not used again, so every other pad keeps the name it has had all along.
    # A third went the same day, also decided by David: GP22 (was TP15), the RP2350's spare pin GPIO22. The link's
    # vias and tracks shut that pin in on both faces; a scan of every via place beside it found none. GPIO22 is
    # left unused.
    for net, label in (("+5V", "5V"), ("+3V3", "3V3"), (None, "was 3V3A"), ("P4_VDD_HP", "1V1 P4"), (None, "was 1V1 RP"),
                       (GND, "GND"), (GND, "GND"), ("CHIP_PU", "P4 EN"), ("P4_BOOT", "P4 BOOT"), ("P4_U0TXD", "P4 TX"),
                       ("P4_U0RXD", "P4 RX"), ("P4_USB_DM_T", "P4 D-"), ("P4_USB_DP_T", "P4 D+"), ("P4_READY", "READY"),
                       (None, "was GP22"), ("RP_GPIO25", "GP25"), ("P4_GPIO54", "P4 IO54"), ("P4_GPIO0", "P4 IO0")):
        if net is None:
            c._n["TP"] += 1                     # a pad that was taken out: its number stays unused
        else:
            tp(net, label, "TP")
    return c


# The edge. Odd contacts are on the card's top face, even ones underneath. Contact n sits 20.5 - n/4 mm from
# the long side by contact 75... see docs/core-module-study.md for the table in words.
EDGE = {
    # ---- short part: analogue on top, quiet lines underneath. (7, 11, 15, 19: see EDGE_FACE_GROUND below)
    1: GND, 3: GND, 5: "LINE_IN_L", 7: GND, 9: "LINE_IN_R", 11: GND, 13: "HP_DETECT", 15: GND, 17: "HP_OUT_L",
    19: GND, 21: "HP_OUT_R", 23: GND,
    2: GND, 4: GND, 6: "SPARE", 8: "ADC_IN", 10: "KEY_INT", 12: "ENC_B", 14: "ENC_A", 16: "RP_RUN", 18: "SWDIO",
    20: "SWCLK", 22: "BOOT",
    # ---- long part, by the key: speaker and the amp's own 5 V
    32: "SPK_N", 33: "SPK_N", 34: "SPK_P", 35: "SPK_P", 36: "+5VA", 37: "+5VA", 38: GND, 39: GND,
    # ---- long part, middle: digital. Top face: the screen bus and I2C
    41: "I2C_SCL", 43: "I2C_SDA", 45: "LCD_CS", 47: "LCD_DC", 49: "LCD_WR", 51: "LCD_TE", 53: "LCD_D7", 55: "LCD_D6",
    57: "LCD_D5", 59: "LCD_D4", 61: "LCD_D3", 63: "LCD_D2", 65: "LCD_D1", 67: "LCD_D0",
    # underneath: LED, backlight, USB, the spare serial pair, the card
    40: "LED_DATA", 42: "LCD_BL", 44: "USB_DM", 46: "USB_DP", 48: "UART_RX", 50: "UART_TX",
    52: "SD_CMD", 54: GND, 56: "SD_CLK", 58: GND, 60: "SD_D3", 62: "SD_D2", 64: "SD_D1", 66: "SD_D0",
    # ---- long part, far end: power for the logic
    68: "+3V3", 69: "+3V3", 70: GND, 71: GND, 72: "+5V", 73: "+5V", 74: GND, 75: GND,
}

# Four of the ground contacts are ground ON THE FACE BOARD ONLY. On the card they join nothing. (Decided by David,
# 2026-11-30.) Each lies on the top face between two audio contacts. On the card the audio tracks either side shut
# it in, so it could only reach ground through a via of its own, and underneath, the nine quiet lines leave no
# place for one (scanned on a 0.01 mm grid, both faces: none). Through the connector they are still at the face
# board's ground, so they still screen the audio contacts from each other. THE FACE BOARD MUST GROUND THEM. The
# audio's return current has contacts 1, 2, 3, 4, 23, 38 and 39.
# EDGE above still calls them GND: that is what the face board sees. J1's pads for them carry no net.
EDGE_FACE_GROUND = {7, 11, 15, 19}


def check(c):
    """Rules any circuit of this kind must meet. Returns a list of complaints."""
    bad = []
    nets = c.nets()
    for net, nodes in sorted(nets.items()):
        refs = {r for r, _ in nodes}
        if len(nodes) < 2:
            bad.append("net %s has one pin only: %s" % (net, nodes))
        elif len(refs) == 1 and net != GND and not net.startswith("+"):
            if not (refs == {"J1"}):
                bad.append("net %s stays on one part: %s" % (net, nodes))
    used = collections.Counter(n for n in EDGE.values())
    assert len(EDGE) == 67 and set(EDGE) == set(range(1, 24)) | set(range(32, 76)), "edge must have 67 contacts"
    for net in used:
        if net not in nets or len({r for r, _ in nets[net]}) < 2:
            bad.append("edge net %s goes nowhere on the card" % net)
    for ref, p in c.parts.items():
        if p["near"] and p["near"][0] not in c.parts:
            bad.append("%s is to stand near %s, which does not exist" % (ref, p["near"][0]))
    return bad


if __name__ == "__main__":
    c = build()
    groups = collections.Counter(p["group"] for p in c.parts.values())
    print("parts:", len(c.parts), dict(groups))
    print("nets:", len(c.nets()))
    kinds = collections.Counter((p["value"], p["fp"].split(":")[1]) for p in c.parts.values() if p["group"] != "TP")
    print("part types (without test pads):", len(kinds))
    e = collections.Counter(EDGE.values())
    print("edge: %d ground, %d power, %d signal contacts" % (
        e[GND], sum(v for k, v in e.items() if k.startswith("+")), 67 - e[GND] - sum(v for k, v in e.items() if k.startswith("+"))))
    assert all(EDGE[n] == GND for n in EDGE_FACE_GROUND)
    print("   of the ground contacts, %d are ground on the face board only and join nothing on the card: %s"
          % (len(EDGE_FACE_GROUND), ", ".join(str(n) for n in sorted(EDGE_FACE_GROUND))))
    bad = check(c)
    print("checks:", "all pass" if not bad else "")
    for b in bad:
        print("  -", b)
