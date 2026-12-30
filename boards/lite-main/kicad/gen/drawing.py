"""How the lite-main schematic is drawn: schem_draw.py runs draw(p). The nets come from the sheet itself."""


def draw(p):
    p.title("Lite receiver main board",
            "Bluetooth and line input to two speakers and a subwoofer output. One USB-C cable powers it all.")
    power(p)
    control(p)
    audio(p)
    a = p.about("How it works")
    a.flow([("Bluetooth, Wi-Fi", "ESP32 U5"), ("Codec U7", "mixes in the line input"), ("Amplifier U8", "two channels, class D"),
            ("Filters", "L1 to L4"), ("Speakers", "J4 to J7")])
    a.flow([("VBUS, 20 V", "USB-C socket J1"), ("PVDD, 20 V", "switched by Q1"), ("Amplifier U8", "both speakers")])
    a.flow([("VBUS, 20 V", "USB-C socket J1"), ("+5V", "U2"), ("+3V3", "U3"), ("ESP32 and logic", "U5, U6, U7, U9")])
    a.flow([("+5V", "U2"), ("+3V3A", "U4, quiet supply"), ("Codec U7", "analog side")])
    p.rows(["usb", "switch", ("buck5", "buck3"), ("ldo", "sense")],
           ["esp", "serial", ("header", "ir"), ("buttons", "led"), "codec"],
           ["amp", "bulk", ("subout", "mute"), ("linein", "taps")])


def power(p):
    s = p.section("usb", "1  USB-C input", "U1 asks the charger for 20 V. The same socket carries USB data.")
    j = s.ic("J1", (0, 0), right="A4B9 B4A9 - A5 B5 - A6 B6 - - - - A7 B7 - A8 B8", bottom="A1B12 B1A12 1 2 3 4", w=8)
    u = s.ic("U1", (34, 0), left="8 1 - 6 7 - 4 5", right="10 - - 2 - - 3 - - 9", bottom="11", w=9)
    v = j["A4B9"].right(2)
    s.wire(j["B4A9"], j["B4A9"].right(2), v)
    s.wire(j["A4B9"], v)
    rail = s.wire(v, v.up(6.5))
    s.power(rail)
    end = s.wire(rail, rail.to_x(u["8"].left(3)), u["8"].left(3))
    s.wire(end, u["8"])
    s.wire(u["1"], u["1"].left(3), end)
    s.put("D1", rail.right(3), "down")
    s.put("C1", rail.right(10), "down")
    s.wire(j["A5"], u["6"])
    s.wire(j["B5"], u["7"])
    s.name(j["A5"].right(6))
    s.name(j["B5"].right(6))
    for a, b, d in (("A6", "B6", "D7"), ("A7", "B7", "D8")):
        x = 9 if a == "A6" else 5
        s.wire(j[b], j[b].right(1), j[a].right(1))
        e = s.wire(j[a], j[a].right(x))
        s.put(d, e, "down")
        s.label(e, "right")
    g = s.wire(u["10"], u["10"].right(4))
    s.put("R4", g, "up")
    s.label(s.wire(g, g.right(2)), "right")
    for n, ref in (("2", "R2"), ("3", "R3")):
        r = s.put(ref, u[n].right(3), "right")
        s.wire(u[n], r.start)
        s.label(r.end, "right")
    s.put("R1", s.wire(u["9"], u["9"].right(4)), "down")
    s.note("R1 (120k) tells U1 to ask for 20 V. PD_PG goes low once the charger agrees.\n"
           "CC1 and CC2 reach U1 swapped on purpose: U1 treats them alike and the tracks stay short.", "How 20 V is asked for")
    s.note("D1 clamps spikes on VBUS. D7 and D8 catch static on the data pins.")

    s = p.section("switch", "2  Speaker supply switch", "Q1 connects PVDD only when the ESP32 asks and the charger has agreed to 20 V.")
    q = s.put("Q1", (13, 0), "right", pin="S", kind="pmos", text="above", flip=True)
    a = s.wire(q["S"], q["S"].left(15))
    s.power(a)
    g = s.wire(q["G"], q["G"].to_y(4.5 + q["S"].y))
    for x, ref in ((4, "C19"), (8.5, "R5")):
        t = s.put(ref, a.right(x), "down")
        s.wire(t.end, t.end.to_y(g), g)
    r, c = s.chain(g.right(1), ["R15", "C2"], "right", text="below", gap=5)
    s.wire(g, r.start)
    s.wire(c.end, c.end.to_y(q["D"]))
    o = s.wire(q["D"], q["D"].right(15))
    s.power(o)
    s.put("R16", o, "down")
    r = s.put("R6", g.down(1), "down")
    s.wire(g, r.start)
    t = s.put("Q4", r.end.down(2), "down", pin="C")
    s.wire(r.end, t["C"])
    s.label(r.end.down(1.5), "right")
    s.label(s.wire(t["E"], t["E"].down(1)), "right")
    b = s.wire(t["B"], t["B"].left(3))
    r = s.put("R7", b, "left")
    e = s.wire(r.end, r.end.left(2))
    s.put("R8", e, "down")
    s.label(e, "left")
    s.note("Q1's gate sits 20 V x 100k / (100k + 220k) = 6.3 V below VBUS when on.", "Gate voltage")
    s.note("During the ramp the gate sits about 2 V below VBUS:\n"
           "18 V / 220k - 2 V / 100k = 62 uA into C2 (100 nF) = 0.62 V per ms.\n"
           "PVDD takes about 32 ms, and its 690 uF draws about 0.43 A.", "Soft start")
    s.note("C19 keeps Q1 off for about 0.1 s after the cable is plugged in. R16 drains PVDD after switch-off.")

    s = p.section("sense", "6  Voltage sensing", "The ESP32 measures both 20 V rails.")
    for x, (a, b, c) in ((0, ("R13", "R14", "C17")), (15, ("R17", "R18", "C18"))):
        r = s.chain((x, 0), [a, b], gap=1)
        s.power(r[0].start)
        m = s.wire(r[1].start, r[1].start.right(5))
        s.put(c, m, "down")
        s.label(m, "right")
    s.note("21 V x 10k / (100k + 10k) = 1.9 V", "At the highest input")

    s = p.section("buck5", "3  5 V supply", "Steps 20 V down to 5 V. Runs whenever the cable is in.")
    u = s.ic("U2", (0, 0), left="VIN - - EN", right="BOOT - - SW - - FB", bottom="GND", w=8)
    c = s.bank(u["VIN"].left(20), ["C3", "C4", "C5"])
    s.wire(c[-1].start, u["VIN"])
    s.power(c[0].start)
    b = s.put("C6", s.wire(u["BOOT"], u["BOOT"].right(5)), "down")
    buck(s, u["SW"], b.end, u["FB"], "L5", ["R9", "R10"], "C9", ["C7", "C8", "C25"])
    s.note(f"0.596 V x (1 + 100k / 13k) = {0.596 * (1 + 100 / 13):.2f} V. EN is left open: U2 is on by itself.", "Output voltage")

    s = p.section("buck3", "4  3.3 V supply", "Steps 5 V down to 3.3 V for the ESP32 and the logic.")
    u = s.ic("U3", (0, 0), left="IN - EN", right="LX - - FB", bottom="GND", w=7)
    c = s.bank(u["IN"].left(13), ["C10", "C11"])
    s.wire(c[-1].start, u["IN"])
    s.wire(u["EN"], u["EN"].left(1), u["IN"].left(1))
    s.power(c[0].start)
    buck(s, u["LX"], u["LX"].right(1), u["FB"], "L6", ["R11", "R12"], "C14", ["C12", "C13"])
    s.note(f"0.6 V x (1 + 150k / 33k) = {0.6 * (1 + 150 / 33):.2f} V", "Output voltage")

    s = p.section("ldo", "5  Codec supply", "A quiet 3.3 V for the analog side.")
    u = s.ic("U4", (0, 0), left="IN - EN", right="OUT - 4", bottom="GND", w=7)
    i = s.wire(u["IN"], u["IN"].left(6))
    s.wire(u["EN"], u["EN"].left(1), u["IN"].left(1))
    s.power(i)
    s.put("C15", i, "down")
    o = s.wire(u["OUT"], u["OUT"].right(5))
    s.power(o)
    s.put("C16", o, "down")


def buck(s, sw, node, fb, coil, divider, ff, caps):
    """The output side both step-down supplies share: coil, feedback divider, capacitors."""
    s.wire(sw, node)
    c = s.put(coil, node.right(8), "right")
    s.wire(node, c.start)
    s.name(node.right(3.5))
    top = c.end.right(2)
    r = s.chain(top, divider)
    s.wire(r[0].end, fb)
    f = s.put(ff, top.right(5), "down")
    s.wire(f.end, r[0].end)
    b = s.bank(top.right(10), caps)
    s.wire(c.end, b[0].start)
    s.power(b[-1].start)


def control(p):
    s = p.section("esp", "7  ESP32 module", "Runs Bluetooth and Wi-Fi, and controls everything else.")
    s.ic("U5", (0, 0), left="2 - 3 - 25 12 10 11 7 - 8 9 - 35 34 - 29 23 - 20 21 22",
         right="6 5 26 30 - 33 37 - 4 16 31 - 13 36 - 14 24 27 28 32 17 18 19", bottom="1 15 38 39", w=14)
    b = s.bank((-24, 0), ["C20", "C21"])
    s.power(b[0].start)
    r, c = s.chain((-24, 7), ["R20", "C22"], gap=2)
    s.label(c.start, "right")
    for x, y, ref in ((-13, 7, "R21"), (-24, 19, "R22"), (-13, 19, "R23")):
        e = s.put(ref, (x, y), "down").end
        s.label(s.wire(e, e.down(1)), "right")
    s.note("IO0 is also the boot pin: R21 holds it high for a normal start.\nAfter that it sends the codec its master clock.\n"
           "R20 x C22 = 10k x 1 uF = 10 ms, so power is steady before U5 starts.", "Start-up")

    s = p.section("serial", "8  USB to serial", "A computer on the USB-C socket can load firmware and read the log.")
    u = s.ic("U6", (0, 0), left="16 4 - - - - 5 6", right="2 3 - 13 14 - 7 8 9 10 11 12 15", bottom="1", w=9)
    b = s.bank(u["16"].left(12), ["C23", "C24"])
    s.wire(b[-1].start, u["16"])
    s.wire(u["4"], u["4"].left(1), u["16"].left(1))
    s.power(b[0].start)
    for x, q, r in ((-3, "Q2", "R24"), (16, "Q3", "R25")):
        t = s.put(q, (x, 20), "down", pin="C")
        s.label(s.wire(t["C"], t["C"].up(1)), "right")
        s.label(s.wire(t["E"], t["E"].down(1)), "right")
        b = s.wire(t["B"], t["B"].left(3))
        s.label(s.put(r, b, "left").end, "left")
    s.table([("DTR", "RTS", "What happens"), ("high", "low", "Q2 pulls ESP_EN low: reset"),
             ("low", "high", "Q3 pulls IO0 low: firmware loading"), ("same", "same", "nothing")], "Automatic firmware loading")

    s = p.section("header", "9  Spare header", "For adding other hardware to the ESP32.")
    s.ic("J8", (0, 0), left="1 3 - 5 7", right="2 - 4 - 6 8", w=8)
    s.note("GPIO5 and GPIO15 set boot options: leave\nthem alone while the board starts.\nThe serial pins are shared with U6.")

    s = p.section("ir", "10  Remote control sensor", "Receives the infrared remote.")
    u = s.ic("U9", (0, 0), left="VCC", right="OUT", bottom="GND", w=7, h=3)
    v = s.wire(u["VCC"], u["VCC"].left(7))
    s.power(s.wire(v, v.left(5)))
    s.put("R65", v, "up")
    s.put("C80", v, "down", text="left")
    o = s.wire(u["OUT"], u["OUT"].right(4))
    s.put("R63", o, "up", text="left")
    s.label(o, "right")
    s.note("R65 and C80 keep supply noise out of the sensor.")

    s = p.section("buttons", "11  Buttons", "A press pulls the line to ground.")
    for i in range(3):
        r, w = s.chain((11 * i, 0), [f"R{60 + i}", f"SW{1 + i}"], gap=2)
        s.label(w.start, "right")

    s = p.section("led", "12  Status light", "Lit by the ESP32.")
    r, d = s.chain((0, 0), ["R64", "D2"], gap=1)
    s.label(r.start, "left")
    s.note("(3.3 V - 2 V) / 1k = 1.3 mA", "Current")


def audio(p):
    s = p.section("linein", "18  Line input", "Brings the DJ controller's level down to what the codec takes.")
    j = s.ic("J2", (0, 0), right="1 - - - - - - - 3", bottom="2", w=7)
    for n, d, cf, r1, r2, cc in (("1", "D3", "C42", "R30", "R31", "C41"), ("3", "D4", "C45", "R33", "R34", "C44")):
        a = s.wire(j[n], j[n].right(12))
        s.put(d, j[n].right(3), "down")
        s.put(cf, a, "down")
        r = s.put(r1, a.right(5), "right")
        s.wire(a, r.start)
        s.name(a.right(0.5))
        m = s.wire(r.end, r.end.right(2))
        s.put(r2, m, "down")
        c = s.put(cc, m.right(4), "right")
        s.wire(m, c.start)
        s.label(c.end, "right")
    s.note("The codec's own 20k is in parallel with the 10k: 6.7k.\n6.7k / (15k + 6.7k) = 0.31. The controller's 2.1 V rms becomes 0.65 V rms.", "Level")
    s.note("D3 and D4 catch static. C42 and C45 keep radio signals out.\nC41 and C44 block DC.")

    s = p.section("codec", "13  Audio codec", "Turns digital audio into sound signals, and mixes in the line input.")
    u = s.ic("U7", (0, 0), left="1 5 7 6 8 - 28 27 26 - 24 23 22 21 - 9 25", right="12 11 15 14 - 10 - - - - - 19 - - - - - 20",
             top="2 3 - - - 16 17", bottom="4 13 18 29", w=12)
    for a, b in (("2", "3"), ("16", "17")):
        t = s.wire(u[a], u[a].up(1))
        s.wire(t, u[b].up(1), u[b])
        s.power(t)
    for n, c in (("10", ["C35", "C36"]), ("19", ["C37", "C38"]), ("20", ["C39", "C40"])):
        b = s.bank(u[n].right(4), c)
        s.wire(u[n], b[0].start)
    s.power(s.bank((-33, 1), ["C30", "C31"])[0].start)
    s.power(s.bank((-33, 9), ["C32", "C33", "C34"])[0].start)
    s.note("C30 and C31 sit at pins 2 and 3, C34 at pin 16, C32 and C33 at pin 17.\n"
           "CE is tied low: that sets the codec's I2C address.", "Supply pins and address")

    s = p.section("taps", "19  Speaker measurement", "Feeds each speaker's signal back to the codec, so the board can check itself.")
    for y, a, b, f, c in ((0, "R66", "R67", "C81", "C82"), (9, "R68", "R69", "C83", "C84")):
        r = s.put(a, (0, y), "right")
        s.label(r.start, "left")
        m = s.wire(r.end, r.end.right(2))
        s.put(b, m, "down")
        n = s.wire(m, m.right(5))
        s.put(f, n, "down")
        k = s.put(c, n.right(4), "right")
        s.wire(n, k.start)
        s.label(k.end, "right")
    s.note("The codec's own 20k is in parallel with the 10k: 6.7k.\n6.7k / (100k + 6.7k) = 1/16 of one amplifier output.\nThe speaker sits between two of them, so that is 1/32 of its voltage.", "Level")
    s.note("C81 and C83 remove what is left of the amplifier's switching.")

    s = p.section("subout", "16  Subwoofer output", "Line level for a powered subwoofer.")
    j = s.ic("J3", (33, 0), left="1 - - - - - - - 3", bottom="2", w=7)
    for n, c, r, b, d in (("1", "C47", "R36", "R37", "D5"), ("3", "C48", "R38", "R39", "D6")):
        k = s.put(c, (j[n].x - 31, j[n].y), "right")
        s.label(k.start, "left")
        t = s.put(r, k.end.right(5), "right")
        s.wire(k.end, t.start)
        s.wire(t.end, j[n])
        s.put(b, t.end.right(5), "down")
        s.put(d, t.end.right(12), "down")
        s.name(t.end.right(0.5))
    s.note("C47 and C48 block the codec's 1.65 V. R37 and R39 keep the outputs at 0 V.\n"
           "R36 and R38 let the mute transistors win. Into a 10k input they cost 1.0 dB.\nD5 and D6 catch static.")

    s = p.section("mute", "17  Subwoofer mute", "Stops the loud thump a subwoofer would make when the cable is pulled.")
    q = s.put("Q11", (0, -7), "right", pin="C", text="above")
    a = s.wire(q["C"], q["C"].left(2))
    s.wire(q["B"], q["B"].to_x(a), a)
    s.power(a)
    e = s.wire(q["E"], q["E"].right(17))
    s.put("C90", e, "down")
    s.name(q["E"].right(5))
    r = s.put("R82", q["E"].right(4), "down")
    t = s.put("Q12", r.end.down(4), "down", pin="C")
    s.wire(r.end, t["C"])
    m = r.end.down(2)
    s.label(s.wire(m, m.right(3)), "right")
    d = s.chain((t["B"].x - 9, t["B"].y - 3), ["R80", "R81"])
    s.wire(d[0].end, t["B"])
    s.name(t["B"].left(5))
    x = 36
    f = []
    for k, ref in enumerate(("Q13", "Q15")):
        g = s.put(ref, (x + 15 * k, -7), "down", pin="D")
        s.label(s.wire(g["D"], g["D"].up(1)), "right")
        s.label(s.wire(g["G"], g["G"].left(1)), "left")
        f.append(g)
    g = s.put("Q14", (x + 7.5, 1), "up", pin="S")
    s.wire(f[0]["S"], f[0]["S"].down(2), f[1]["S"].down(2), f[1]["S"])
    s.wire(g["S"], g["S"].to_y(f[0]["S"].down(2)))
    s.name(f[0]["S"].down(2).right(1))
    s.label(s.wire(g["G"], g["G"].left(1)), "left")
    s.note("Q12 lets go when +5V drops below 0.64 V x (120k + 22k) / 22k = 4.1 V.\n"
           "C90 still holds charge. R82 then turns on Q13, Q14 and Q15, and they short both outputs to ground.\n"
           "Q11 works as a diode, so C90 can't drain back into +5V.", "When power goes")
    s.note("Q13 and Q15 face Q14, so their body diodes never conduct while music plays.")

    s = p.section("amp", "14  Speaker amplifier", "Drives both speakers from PVDD. The chip's right channel drives the left speaker, so no tracks cross.")
    u = s.ic("U8", (0, 0), left="4 - 5 - - - - 10 - 11 - - - 3 - - 2 - - - - - 6 7 - 8 - 16",
             right="30 - - 29 - - - 26 - - 27 - - - 24 - - 23 - - - 20 - - 21",
             top="17 18 19 31 32", bottom="1 12 13 14 15 - 9 22 25 28 33", w=15)
    for n, ref in (("4", "C60"), ("10", "C62")):
        s.wire(u[n], u[n].left(5))
        s.label(s.put(ref, u[n].left(5), "left").end, "left")
    for n, ref in (("5", "C61"), ("11", "C63")):
        s.wire(u[n], u[n].left(5))
        s.put(ref, u[n].left(5), "left", text="below")
    f = s.wire(u["3"], u["3"].left(13))
    s.put("R53", f, "up")
    s.label(f, "left")
    e = s.wire(u["2"], u["2"].left(8))
    s.put("C26", u["2"].left(7), "down")
    r = s.put("R54", e, "left")
    o = s.wire(r.end, r.end.left(2))
    s.put("R52", o, "down")
    s.label(o, "left")
    v = s.wire(u["6"], u["6"].left(13))
    s.wire(u["7"], u["7"].left(1), u["6"].left(1))
    s.put("C50", v, "down")
    r = s.chain(u["6"].left(8), ["R51", "R50"])
    s.wire(r[0].end, u["8"])
    s.name(u["8"].left(5))
    s.name(u["6"].left(7))
    for bs, out, cb, coil, cf, jack, words in (
            ("30", "29", "C64", "L1", "C68", "J4", "Left +"), ("26", "27", "C65", "L2", "C69", "J5", "Left -"),
            ("24", "23", "C66", "L3", "C70", "J6", "Right +"), ("20", "21", "C67", "L4", "C71", "J7", "Right -")):
        b = s.put(cb, s.wire(u[bs], u[bs].right(5)), "down")
        s.wire(u[out], b.end)
        k = s.put(coil, b.end.right(6), "right")
        s.wire(b.end, k.start)
        s.name(b.end.right(0.5))
        j = s.ic(jack, k.end.right(13), left="1 2", w=6, pin="1")
        s.wire(k.end, j["1"])
        s.wire(j["2"], j["2"].left(1), j["1"].left(1))
        s.put(cf, k.end.right(2), "down")
        s.name(k.end.right(6))
        s.text(j["1"].right(8), words, bold=True)
    s.note("R50 (20k) and R51 (100k) set 26 dB: 20 times the input voltage.\n"
           "L1 to L4 with C68 to C71 pass everything below 1 / (2 pi x sqrt(10 uH x 1 uF)) = 50 kHz: the music, not the switching.",
           "Gain and output filters")
    s.note("R52 keeps the amplifier off until the ESP32 turns it on. R54 x C26 = 0.47 ms makes that edge gentle, as U8 needs.\n"
           "C61 and C63 ground the unused half of each input. C64 to C67 power the upper output transistors.", "Around the chip")

    s = p.section("bulk", "15  Amplifier supply capacitors", "They sit right at U8's supply pins.")
    b = s.bank((0, 0), ["C51", "C52", "C53", "C54"])
    s.power(b[0].start)
    b = s.bank((0, 8), ["C55", "C56", "C57"])
    s.power(b[0].start)
    a = s.put("C58", (0, 16), "down", kind="cp")
    c = s.put("C59", (14, 16), "down", kind="cp")
    s.wire(a.start, c.start)
    s.wire(a.end, c.end)
    s.power(a.start)
    s.table([("Capacitors", "Where"), ("C51", "Pin 17"), ("C52, C53, C54", "Pins 18 and 19"),
             ("C55, C56, C57", "Pins 31 and 32"), ("C58", "Left side, bulk"), ("C59", "Right side, bulk")])
