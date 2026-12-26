"""Cover page of the hi-fi receiver's main board, drawn by schem_draw.py."""

HEAD = 5   # rows a page box needs above its first pin

POWER = "PVDD_EN ISENSE USB_DP USB_DM - I2C_SCL I2C_SDA".split()
UI = "ENC_A ENC_B ENC_SW BTN_1 BTN_2 - IR_IN LED_STATUS - LCD_SCLK LCD_MOSI LCD_CS LCD_DC LCD_BL - EXP_INT - I2C_SCL I2C_SDA".split()
ETH = "ETH_CLK RMII_TXD0 RMII_TXD1 RMII_TX_EN - RMII_RXD0 RMII_RXD1 RMII_CRS_DV - MDC MDIO PHY_RST".split()
DAC = "I2S_BCK I2S_LRCK I2S_DOUT_MAIN I2S_DOUT_SUB - DAC_EN - I2C_SCL I2C_SDA".split()
LINE = "I2S_DIN DJ_DIRECT TAP_SEL_IO - I2S_BCK I2S_LRCK - I2C_SCL I2C_SDA".split()
AMPS = "AMP_A_RST AMP_B_RST AMP_FAULT AMP_OTW".split()


def two_rows(p, per_row=5, down=6):
    """Fold the tool's one long row of power flags in two, so the page fits A3."""
    one_row = p._extras

    def folded():
        one_row()
        s = p.aux
        starts = sorted({q["c"][0] for q in s.powers if not q.get("flag")})
        if len(starts) <= per_row:
            return
        x0, step = starts[per_row], 2       # cells are half units
        def move(c):
            return (c[0] - x0, c[1] + down * step) if c[0] >= x0 - 1 else c
        for item in s.powers + s.labels:
            item["c"] = move(item["c"])
        s.segs[:] = [tuple(move(c) for c in seg) for seg in s.segs]
        moved = {move(c) for c in s.ends}
        s.ends.clear()
        s.ends.update(moved)
    p._extras = folded


def draw(p):
    two_rows(p)
    p.title("Hi-fi receiver: main board",
            "Plays music from Wi-Fi, Bluetooth, Ethernet or a cable. One USB-C cable powers the board and its speakers.")

    s = p.section("pages", "Pages", "Click a box to open its page. A name is the same wire on every page.")
    once = [n for n in UI if not n.startswith("I2C")][:-1]
    left = POWER + ["-"] * (HEAD + 2) + once + ["-"] * (HEAD + 5) + ETH
    right = DAC[:6] + ["-"] * (HEAD + 5) + LINE[:3] + ["-"] * (HEAD + 8) + AMPS
    L, M, R, A = 0, 28, 57, 87
    at = {n: i for i, n in enumerate(left) if n != "-"} | {n: i for i, n in enumerate(right) if n != "-"}

    b = {}
    b["power_in"] = s.sheet("power_in", (L, 0), "Power input", "Asks for 28 V, measures it,\nswitches it to the amplifiers", right=POWER, w=19)
    s.sheet("rails", (R, at["I2S_DIN"] + 19), "Supply rails", "Makes 5 V, 3.3 V and quiet\ncopies for the audio parts", w=19)
    mcu = s.sheet("mcu", (M, 0), "Controller", "The ESP32, its USB socket lines\nand 16 extra lines", left=left, right=right, w=20)
    b["ui"] = s.sheet("ui", (L, at["ENC_A"]), "Knob, buttons and screen", "Also the remote control sensor\nand the status light", right=UI, w=19)
    b["ethernet"] = s.sheet("ethernet", (L, at["ETH_CLK"]), "Ethernet", "The network chip\nand its socket", right=ETH, w=19)
    b["dac"] = s.sheet("dac", (R, 0), "Music converters", "Digital audio to sound, for\nspeakers and subwoofer", left=DAC,
                       right="MAIN_L MAIN_R - VREF - OPT_SPDIF", w=19)
    line = b["linein"] = s.sheet("linein", (R, at["I2S_DIN"]), "Line input", "Picks what plays, and\nrecords for the ESP32", left=LINE,
                                 right="AMP_IN_L AMP_IN_R - A_SPK_L+ A_SPK_R+ - MAIN_L MAIN_R - VREF - OPT_SPDIF", w=19)
    amp = "AMP_IN_L AMP_IN_R - {}AMP_{}_RST AMP_FAULT AMP_OTW - AMP_OSCM AMP_OSCP"
    a = s.sheet("amp_a", (A, at["I2S_DIN"]), "Speaker amplifier A", "Plus: the left speaker.\nUltra: a pair", left=amp.format("A_SPK_L+ A_SPK_R+ - ", "A"), w=19)
    s.sheet("amp_b", (A, at["I2S_DIN"] + 19), "Speaker amplifier B", "Plus: the right speaker.\nUltra: a second pair", left=amp.format("", "B"), w=19)
    done = set()
    for box, names in (("power_in", POWER), ("ui", once), ("ethernet", ETH), ("dac", DAC[:6]), ("linein", LINE[:3])):
        for n in names:
            if n != "-" and n not in done:
                done.add(n)
                s.wire(b[box][n], mcu[n])
    for n in ("AMP_IN_L", "AMP_IN_R", "A_SPK_L+", "A_SPK_R+"):
        s.wire(line[n], a[n])

    h = p.section("how", "How it works", "The ESP32 gets the music and sends it down the line to the speakers.")
    h.flow([("ESP32", "Wi-Fi, Bluetooth, Ethernet"), ("Converter U10", "digital audio to sound"), ("Switch U14", "music or line input"),
            ("Amplifiers", "U15 and U16"), ("Speakers", "red and black sockets")])

    w = p.section("power", "Supplies", "Everything starts at the one USB-C cable.")
    w.table([("Supply", "Made by", "Used by"),
             ("VBUS", "The charger, 28 V", "U4 and PVDD"),
             ("PVDD", "VBUS, switched by the ESP32", "Speaker outputs of U15, U16"),
             ("+5V", "U4", "U5, U6, amplifier logic, cable J3"),
             ("+3V3", "U5", "The ESP32 and all logic"),
             ("+3V3A", "U6", "The audio converters"),
             ("+5VA", "+5V, through bead FB1", "Op-amps and audio switches"),
             ("+3V3E", "+3V3, through bead FB2", "The network chip")])

    f = p.section("find", "Where to find a part", "Two pages share the 40s, and two the 50s.")
    f.table([("Numbers", "Page", "Main parts"),
             ("1 to 9, 17 to 20", "Power input", "USB-C socket J1, U1, U2, U3"),
             ("10 to 22", "Supply rails", "U4, U5, U6"),
             ("30 to 58", "Controller", "ESP32 U7, expander U17"),
             ("40 to 47, 60 to 67", "Ethernet", "U9, socket J2"),
             ("50 to 93, 142 to 151", "Music converters", "U10, U11, U12, socket J4"),
             ("100 to 150", "Line input", "Socket J5, U13, U14, U20"),
             ("201 to 237", "Speaker amplifier A", "U15, sockets J20 to J23"),
             ("301 to 335", "Speaker amplifier B", "U16, sockets J24 to J27"),
             ("400 to 403", "Knob, buttons and screen", "SW1 to SW3, U18, J3")])

    n = p.section("names", "How to read a name", "The same start always belongs to the same job.")
    n.table([("Starts with", "What it is"),
             ("I2S_", "Digital audio: DOUT leaves the ESP32, DIN comes back"),
             ("I2C_", "The slow control bus every settable chip shares"),
             ("MAIN_   AMP_IN_", "Sound from U10, and sound into the amplifiers"),
             ("RMII_", "Between the ESP32 and the network chip"),
             ("A_   B_", "Inside amplifier A or amplifier B"),
             ("AMP_FAULT   AMP_OTW", "Trouble and heat warnings from both"),
             ("LCD_   ENC_   BTN_", "Screen, volume knob, buttons")])

    v = p.section("versions", "Two versions", "The Plus and the Ultra use the same board. A red cross is a bare pad.")
    v.table([("Version", "Speakers", "Knob, buttons, remote sensor"),
             ("Plus", "One pair: A left, B right", "On this board"),
             ("Ultra", "Two pairs, one for each amplifier", "On a front board, by cable J3")])
    p.rows([("pages", "how"), ("power", "find", "names", "versions")])
