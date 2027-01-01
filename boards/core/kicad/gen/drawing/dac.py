"""Digital-to-analogue page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Music converters", "Two converters turn the ESP32's digital audio into sound signals: U10 for the speakers, U12 for the subwoofer.")

    s = p.section("main", "1  Main converter", "Makes the left and right signals for the speakers. Y1 is its clock.")
    u = s.ic("U10", (0, 0), left="27 26 25 - 3 4 5 - 28 - 7 - 24", right="13 14 - 9 10 - - 21 - - - - 2 6 19 22 23",
             top="15 16 17 - - 18", bottom="1 8 11 12 20 29", w=15)
    t = s.wire(u["15"], u["15"].up(1))
    s.wire(t, u["16"].up(1), u["17"].up(1), u["17"])
    s.wire(u["16"], u["16"].up(1))
    s.power(t)
    c = s.put("C56", s.wire(u["21"], u["21"].right(7)), "down")
    s.name(u["21"].right(0.5))
    a = s.wire(u["24"], u["24"].left(4))
    s.put("R70", a, "down")
    s.label(s.wire(a, a.left(3)), "left")
    s.power(s.bank((-39, 0), ["C50", "C51", "C52"])[0].start)
    s.power(s.bank((-39, 9), ["C53", "C54"])[0].start)
    s.power(s.put("C55", (-26, 9), "down").start)
    y = s.ic("Y1", (-37, 21), left="4 1", right="3", bottom="2", w=9)
    c = s.put("C57", y["4"].left(5), "down")
    s.wire(c.start, y["4"])
    s.wire(y["1"], y["1"].left(1), y["4"].left(1))
    s.power(c.start)
    s.name(y["3"].right(0.5))
    r = s.put("R71", y["3"].right(6), "right")
    s.wire(y["3"], r.start)
    s.label(s.wire(r.end, r.end.right(1)), "right")
    s.note("C50 and C51 sit at pin 15, C52 and C53 at pin 16, C54 at pin 17, C55 at pin 18.\n"
           "C56 steadies the 1.2 V supply that U10 makes for itself.\n"
           "R70 holds the optical input low when U19 isn't fitted.\n"
           "Y1 runs at 1024 x 48 kHz = 49.152 MHz. U10 takes 50 MHz at most.", "Around the chip")

    s = p.section("diff", "2  Difference amplifiers", "U10 sends each channel as two opposite signals. U11 takes one from the other, so noise on both cancels.")
    for x, top, bot, n, q, o, rn, rf, cf, rp, rv, cv in (
            (0, "8", "4", "2", "3", "1", "R74", "R75", "C143", "R72", "R73", "C142"),
            (44, "", "", "6", "5", "7", "R82", "R83", "C151", "R80", "R81", "C150")):
        u = s.amp("U11", (x, 0), q, n, o, top=top, bottom=bot, pin=n)
        a = u[n].left(8)
        s.wire(a, u[n])
        s.name(u[n].left(5))
        r = s.put(rn, (a.x - 5, a.y), "right")
        s.label(r.start, "left")
        s.wire(r.end, a)
        out = s.wire(u[o], u[o].right(5))
        s.label(s.wire(out, out.right(1)), "right")
        for up, ref in ((7, rf), (11, cf)):
            f = s.put(ref, a.up(up).right(8), "right")
            s.wire(a, a.up(up), f.start)
            s.wire(f.end, out.to_y(a.up(up)), out)
        low = u[q].left(2).down(2)
        b = low.left(6)
        s.wire(b, low, low.up(2), u[q])
        s.name(b.right(0.5))
        r = s.put(rp, (b.x - 5, b.y), "right")
        s.label(r.start, "left")
        s.wire(r.end, b)
        k = s.put(rv, b, "down", text="left")
        d = s.put(cv, low.left(2), "down")
        g = s.wire(k.end, k.end.down(1))
        s.wire(d.end, d.end.down(1), g)
        s.label(s.wire(g, g.left(1)), "left")
    s.note("Gain = 1.3k / (2k + 806) = 0.46. The 806 ohm is inside U10, in series with each output.\n"
           "1.3k and 1 nF roll off above 122 kHz, far over anything you can hear.\n"
           "The two inputs are swapped on purpose: the speaker amplifier turns the signal over again.", "Gain and polarity")

    s = p.section("vref", "5  Half supply", "The audio signals swing around VREF.")
    r = s.chain((0, 0), ["R90", "R91"], gap=2)
    s.power(r[0].start)
    m = r[0].end.down(1)
    c = s.put("C64", s.wire(m, m.right(7)), "down")
    s.label(s.wire(c.start, c.start.right(5)), "right")
    s.power(s.bank((22, 1), ["C58", "C59"])[0].start)
    s.note("5 V x 470 / (470 + 470) = 2.5 V.\nC64 keeps supply noise above 6.8 Hz out of VREF.\nC58 and C59 are U11's supply capacitors.", "Level", side="right")

    s = p.section("sub", "3  Subwoofer converter", "Has its own data line, so the subwoofer can get a different mix.")
    u = s.ic("U12", (0, 0), left="13 15 14 - 17 - 12 10 11 16", right="6 7 - 2 - - 4 - 5 - - - - 18", top="1 8 - - - 20", bottom="3 9 19", w=13)
    t = s.wire(u["1"], u["1"].up(1))
    s.wire(t, u["8"].up(1), u["8"])
    s.power(t)
    for n in ("2", "4"):
        s.name(u[n].right(0.5))
    c = s.put("C65", s.wire(u["2"], u["2"].right(7)), "down")
    s.wire(c.end, u["4"])
    for n, ref in (("5", "C66"), ("18", "C67")):
        s.put(ref, s.wire(u[n], u[n].right(7)), "down")
        s.name(u[n].right(0.5))
    s.power(s.bank((-30, 0), ["C68", "C69"])[0].start)
    s.power(s.put("C70", (-30, 9), "down").start)
    s.note("C65 and C66 let U12 make its own negative supply, so its outputs sit at 0 V.\n"
           "SCK to GND: U12 makes its master clock from I2S_BCK.\nDAC_EN low mutes U12 and holds U10 in reset.", "Around the chip")

    s = p.section("subout", "4  Subwoofer output", "Line level for a powered subwoofer.")
    j = s.ic("J4", (22, 0), left="1 - - - - - - 3", bottom="2", w=8)
    for n, r, c in (("1", "R92", "C71"), ("3", "R93", "C72")):
        k = s.put(r, (j[n].x - 18, j[n].y), "right")
        s.label(k.start, "left")
        s.wire(k.end, j[n])
        s.put(c, k.end.right(4), "down")
        s.name(k.end.right(7))
    s.pair("D7", (44, 2), ends="1 2", joined="3", kind="tvs")
    s.note("U12 gives up to 2.1 V rms. R92 and C71 keep radio noise out: 470 ohm x 1 nF cuts above 339 kHz.\n"
           "D7 catches static at the socket.", "Level and filter")

    p.rows([("main", "diff"), ("sub", "subout", "vref")])
