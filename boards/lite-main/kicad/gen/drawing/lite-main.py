"""Cover page of the lite-main board, drawn by schem_draw.py."""

POWER = "PVDD_EN PD_PG - VBUS_SENSE PVDD_SENSE - USB_DP USB_DM - I2C_SCL I2C_SDA".split()
SOUND = "I2S_MCLK I2S_BCLK I2S_LRCK I2S_DOUT I2S_DIN - AMP_SDZ_IO AMP_FAULTZ".split()
BUS = ["I2C_SCL", "I2C_SDA"]
SUB = "SUB_L_RAW SUB_R_RAW".split()


def draw(p):
    p.title("Lite receiver main board",
            "Bluetooth and line input to two speakers and a subwoofer output. One USB-C cable powers it all.")
    s = p.section("pages", "Pages", "Click a box to open its page. A name is the same wire on every page.")
    b = {"power": s.sheet("power", (0, 0), "Power", "Asks for 20 V, switches it to the\namplifier, makes 5 V and 3.3 V", right=POWER, w=20),
         "control": s.sheet("control", (31, 0), "Control", "The ESP32, USB data, buttons,\nremote control, spare pins", left=POWER, right=SOUND, w=20),
         "sound": s.sheet("sound", (62, 0), "Sound", "Line input, codec, amplifier\nand the speaker sockets", left=SOUND + ["-", "-", "-", "-", "-"] + BUS, right=SUB, w=20),
         "sub": s.sheet("subwoofer", (93, 0), "Subwoofer", "Line output, muted when\nthe cable is pulled", left=SUB, w=20)}
    for x, y, names in (("power", "control", POWER), ("control", "sound", SOUND), ("sound", "sub", SUB)):
        for n in names:
            if n != "-":
                s.wire(b[x][n], b[y][n])
    # the control bus also goes on to the codec, under the Control box
    for i, n in enumerate(BUS):
        a, z = b["power"][n].right(4 - 1.5 * i), b["sound"][n]
        s.wire(a, a.to_y(z), z)

    h = p.section("how", "How it works", "Music arrives by radio or by cable and leaves at the speaker sockets.")
    h.flow([("Bluetooth, Wi-Fi", "ESP32 U5"), ("Codec U7", "mixes in the line input"), ("Amplifier U8", "two channels, class D"),
            ("Filters", "L1 to L4"), ("Speakers", "sockets J4 to J7")])

    w = p.section("power", "Supplies", "Everything starts at the one USB-C cable.")
    w.table([("Supply", "Made by", "Used by"),
             ("VBUS", "The charger, 20 V", "U2 and PVDD"),
             ("PVDD", "VBUS, switched by Q1", "Amplifier U8"),
             ("+5V", "U2", "U3, U4, subwoofer mute"),
             ("+3V3", "U3", "ESP32 U5, U6, U7 and all logic"),
             ("+3V3A", "U4", "Codec U7, analog side"),
             ("IR_VCC", "+3V3, through R65", "Remote control sensor U9")])

    f = p.section("find", "Where to find a part", "The main parts of each page.")
    f.table([("Page", "Chips", "Sockets and buttons"),
             ("Power", "U1 to U4, Q1, Q4", "J1: USB-C"),
             ("Control", "U5, U6, U9, Q2, Q3", "J8: spare pins. SW1 to SW3"),
             ("Sound", "U7, U8", "J2: line input. J4 to J7: speakers"),
             ("Subwoofer", "Q11 to Q15", "J3: subwoofer")])

    n = p.section("names", "How to read a name", "The same start always belongs to the same job.")
    n.table([("Starts with", "What it is"),
             ("I2S_", "Digital audio: DOUT leaves the ESP32, DIN comes back"),
             ("I2C_", "The slow control bus: codec U7, and U1 through R2 and R3"),
             ("PD_", "Asking the charger for 20 V"),
             ("AMP_", "The amplifier: SDZ low is off, FAULTZ low is trouble"),
             ("SPK_   OUT_", "After and before the output filters"),
             ("_L   _R   _P   _N", "Left, right, plus, minus")])
    p.rows(["pages"], ["how"], ["power", "find", "names"])
