"""How the ultra-front schematic is drawn: schem_draw.py runs draw(p). The nets come from the sheet itself."""


def draw(p):
    p.title("Ultra receiver front panel",
            "The screen, knob, buttons, remote control sensor and status light. One cable joins it to the core board.")

    s = p.section("core", "1  Cable to the core board", "Both supplies and every signal come in here.")
    j = s.ic("J1", (0, 0), right="2 19 - 3 18 - 5 7 8 9 10 - 12 13 14 - 15 16 17 - 1 4 6 11 20 21 22", w=5)
    a = s.wire(j["2"], j["2"].right(14))
    s.wire(j["19"], j["19"].right(1), j["2"].right(1))
    s.power(a)
    s.put("C2", a, "down")
    b = s.wire(j["3"], j["3"].right(7))
    s.wire(j["18"], j["18"].right(1), j["3"].right(1))
    s.power(b)
    s.put("C3", b, "down")
    s.table([("Pins", "Carry"), ("2, 19", "+3V3"), ("3, 18", "+5V"), ("5, 7, 8, 9", "Screen: clock, data, select, command"),
             ("10", "Backlight brightness (PWM)"), ("12, 13", "I2C clock and data"),
             ("14", "Interrupt from U1, active low"), ("15", "Remote control output"),
             ("16, 17", "Knob A and B, direct to the core"), ("1, 4, 6, 11, 20", "Ground, beside the fast lines")],
            side="right")

    s = p.section("expander", "2  Input and output expander", "Reads the knob and buttons and drives the lights over I2C.")
    u = s.ic("U1", (0, 0), left="INT SDA SCL - A0 A1 A2 - P00 P01 P02 P03 P04 P05",
             right="P10 P11 P12 P13 - P06 P07 P14 P15 P16 P17", top="VCC", bottom="GND", w=9)
    v = s.wire(u["VCC"], u["VCC"].up(1))
    s.power(v)
    s.put("C1", s.wire(v, v.right(13)), "down")
    i = s.wire(u["INT"], u["INT"].left(7))
    s.put("R7", i, "up")
    s.label(i, "left")
    top = u["P06"].right(2)
    for n in ("P07", "P14", "P15", "P16", "P17"):
        s.wire(u[n], u[n].right(2))
    last = u["P17"].right(2)
    s.wire(u["P06"], top, last)
    s.label(top, "right")
    s.put("R19", last, "down")
    s.note("A0, A1 and A2 are high: 0x27.", "I2C address")
    s.note("R19 holds the six spare pins low. A floating\npin would keep raising the interrupt.", "Spare pins")

    s = p.section("lcd", "5  Screen", "The screen's own flat cable plugs in here.")
    j = s.ic("J2", (0, 0), left="6 - 4 5 2 3 - 10 11", right="8 9 - 7 - 1 12 13 14", w=7.5)
    a = s.wire(j["8"], j["8"].right(6))
    s.wire(j["9"], j["9"].right(1), j["8"].right(1))
    s.power(a)
    s.put("C4", a, "down")
    r = s.wire(j["6"], j["6"].left(8))
    s.label(r, "left")
    s.put("R8", r, "up")

    s = p.section("backlight", "6  Screen backlight", "Q1 switches the light on and off fast; the core sets how bright.")
    r = s.bank((0, 0), ["R13", "R17", "R18"])
    s.power(r[1].start)
    s.label(s.wire(r[2].end, r[2].end.right(3)), "right")
    q = s.put("Q1", (6, 7), "down", pin="D")
    s.label(s.wire(q["D"], q["D"].up(1)), "right")
    g = s.wire(q["G"], q["G"].left(2))
    s.put("R11", g, "down", text="left")
    r = s.put("R12", g, "left")
    s.label(r.end, "left")
    s.note("(5 V - LED voltage) / 40R\nAbout 50 mA at 3 V. The limit is 80 mA.\n"
           "Three resistors share the heat.", "Backlight current")
    s.note("R11 keeps the light off until the core drives it.")

    s = p.section("knob", "7  Knob", "Turn it for A and B, press it for the switch.")
    k = s.ic("SW4", (0, 0), left="A", right="B - - - - D", bottom="C E F G", w=9, h=7)
    a = s.wire(k["A"], k["A"].left(4))
    s.put("R1", a, "up")
    s.put("C6", a, "down")
    s.label(a, "left")
    b = s.wire(k["B"], k["B"].right(4))
    s.put("R2", b, "up", text="left")
    s.put("C7", b, "down", text="left")
    s.label(b, "right")
    d = s.wire(k["D"], k["D"].right(12))
    s.put("R3", d, "up", text="left")
    s.label(d, "right")
    s.note("10k x 10nF = 0.1 ms smooths contact bounce on A and B.\nF and G are the metal lugs.")

    s = p.section("buttons", "8  Buttons", "A press pulls the line to ground.")
    for i in range(3):
        r, w = s.chain((10 * i, 0), [f"R{4 + i}", f"SW{1 + i}"], gap=2)
        s.label(w.start, "right")
    s.pair("D2", (29, 1), ends="2 1", joined="3", kind="tvs")
    s.pair("D3", (39, 1), ends="1 2", joined="3", kind="tvs")
    s.note("D2 and D3 catch static from a finger\non the three buttons and the knob switch.")

    s = p.section("ir", "4  Remote control sensor", "Receives the infrared remote and passes the code to the core.")
    u = s.ic("U2", (0, 0), left="VCC", right="VOUT", bottom="1 2", w=7, h=3)
    v = s.wire(u["VCC"], u["VCC"].left(5))
    s.put("R10", v, "up")
    s.put("C5", v, "down", text="left")
    o = s.wire(u["VOUT"], u["VOUT"].right(4))
    s.put("R9", o, "up", text="left")
    s.label(o, "right")
    s.note("R10 and C5 keep supply noise out of the sensor.")

    s = p.section("status", "3  Status light", "Red, green and blue in one part. U1 pulls a colour low to light it.")
    d = s.ic("D1", (0, 0), left="- 1", right="- 4 - - 3 - - 2", w=9)
    s.power(s.wire(d["1"], d["1"].left(2)))
    for n, ref in (("4", "R14"), ("3", "R15"), ("2", "R16")):
        r = s.put(ref, d[n].right(4), "right")
        s.wire(d[n], r.start)
        s.label(r.end, "right")
    s.note("Red (5 - 2) / 1k = 3 mA\nGreen and blue (5 - 3) / 680R = about 3 mA", "Current")

    a = p.about("How it works")
    a.flow([("Knob, buttons", "SW1 to SW4"), ("Expander U1", "I2C, address 0x27"), ("Core board", "through J1"),
            ("Screen", "through J2")])
    a.note("The knob's A and B also go straight to the core, so its pulse counter can read them.")

    p.rows(["core", "expander", ("status", "ir")], ["lcd", "backlight", "knob", "buttons"])
