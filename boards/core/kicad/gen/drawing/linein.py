"""Line input page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def zone(s, a, b, words):
    """A frame with a title round one job of the chain."""
    (x0, y0), (x1, y1) = a, b
    s.shapes.append(("rect", (x0 * 2.54, y0 * 2.54), (x1 * 2.54, y1 * 2.54), 0.15, (170, 182, 200), None))
    s.text((x0 + 0.6, y0 + 0.6), words, 1.6, True, (28, 78, 140))


def tap(s, y, a, b, f, c, hi, lo):
    """One speaker line: divider, filter, DC block and centring. Returns its end."""
    r = s.put(a, (3, y), "right", text="above")
    s.label(r.start, "left")
    m = s.wire(r.end, r.end.right(2))
    s.name(m.right(1))
    s.put(b, m, "down")
    n = s.wire(m, m.right(7))
    s.put(f, n, "down")
    k = s.put(c, n.right(5), "right", text="above")
    s.wire(n, k.start)
    t = s.wire(k.end, k.end.right(3))
    s.put(hi, t, "up")
    s.put(lo, t, "down")
    return t


def driver(s, at, q, r, up, low=None):
    t = s.put(q, at, "down", pin="C")
    b = s.wire(t["B"], t["B"].left(6 if low else 3))
    s.name(t["B"].left(5 if low else 2.5))
    s.label(s.put(r, b, "left").end, "left")
    if low:
        s.put(low, b, "down")
    c = s.wire(t["C"], t["C"].up(1))
    s.put(up, c, "up")
    return c


def draw(p):
    p.title("Line input", "Takes a DJ controller or another source, and picks what the amplifiers play and what the ESP32 records.")

    s = p.section("chain", "From the socket to the amplifiers and the recorder",
                  "Follow the two wires from J5, left to right. They reach both switches: U14 feeds the amplifiers and U20 feeds the recording converter.")

    # 1: the socket and its dividers
    zone(s, (-10, -13), (40, 27), "1  Line input: halves the level from the socket")
    j = s.ic("J5", (-7, 0), right="1 - - - - - - - - - 3", bottom="2", w=6)
    d = s.pair("D8", (6, 5), ends="1 2", joined="3", kind="tvs")
    for n, y0 in (("1", 0), ("2", 10)):
        s.wire(d[n], d[n].left(1), d[n].left(1).to_y(y0))
    line = {}
    for n, a, b, c, e, o in (("1", "R100", "R101", "C100", "R102", "L"), ("3", "R110", "R111", "C110", "R112", "R")):
        s.name(j[n].right(7))
        r = s.put(a, j[n].right(14), "right", text="above")
        s.wire(j[n], r.start)
        m = s.wire(r.end, r.end.right(2))
        s.put(b, m, "down")
        k = s.put(c, m.right(6), "right", text="above")
        s.wire(m, k.start)
        s.name(m.right(1))
        t = s.wire(k.end, k.end.right(3))
        z = s.put(e, t, "down").end
        s.label(s.wire(z, z.down(1)), "right")
        line[o] = t
        s.name(t.right(2))
    s.note("4.7k / (4.7k + 4.7k) = 1/2. A 2 V rms source becomes 1 V rms.\n"
           "While the ESP32 records, the converter's 8k takes it down to about 0.76 V rms.\n"
           "C100 and C110 block DC. R102 and R112 centre the signal on VREF, 2.5 V.\nD8 catches static at the socket.", "Level", at=(-8, 18.5))

    # 2: the switch in front of the amplifiers, above the main line
    zone(s, (-10, -48), (80, -15), "2  What the amplifiers play: music from U10, or the halved line input")
    u = s.ic("U14", (56, -28), pin="2", left="1 5 - 2 4 - 9 7", right="- - - 10 6", top="8", bottom="3", w=10)
    s.power(s.put("C125", (72, -38), "down").start)
    c = driver(s, (24, -30), "Q6", "R121", "R122")
    a = s.wire(u["1"], u["1"].left(2))
    s.wire(a, a.down(1), u["5"])
    s.wire(c, a)
    s.name(a.left(6))
    s.table([("DJ_DIRECT", "DJ_SEL", "The amplifiers play"), ("low", "high", "U10: normal music"), ("high", "low", "the line input")], "Choice", at=(-8, -43))
    s.note("Q6 turns DJ_DIRECT over and lifts it from 3.3 V to 5 V.\nUntil the firmware acts, DJ_SEL is high.", at=(-8, -21))

    # 3: the switch in front of the converter, on the main line
    zone(s, (48, -13), (80, 40), "3  What the ESP32 records")
    v = s.ic("U20", (57, 0), pin="2", left="2 4 - - 9 7", right="10 6", top="8", bottom="3 - - - 1 5", w=10)
    s.power(s.put("C132", (72, -8), "down").start)
    lo, ro = line["L"], line["R"]
    x = s.wire(lo, lo.to_x(42))
    s.wire(x, v["2"])
    s.wire(x, x.to_y(u["9"].y), u["9"])
    y = s.wire(ro, ro.to_x(45), v["4"].to_x(45))
    s.wire(y, v["4"])
    s.wire(y, y.to_y(u["7"].y), u["7"])
    c = driver(s, (75, 20), "Q7", "R133", "R135", "R134")
    a = s.wire(v["1"], v["1"].down(1))
    s.wire(a, a.to_x(v["5"].x), v["5"])
    s.wire(c, c.to_x(a.x), a)
    s.name(c.left(5))
    s.table([("TAP_SEL_IO", "TAP_SEL", "The ESP32 hears"), ("low", "high", "the line input"), ("high", "low", "the speakers")], "Choice", at=(54, 30.5))
    s.note("Q7 turns TAP_SEL_IO over, like Q6 in box 2.\nUntil the firmware acts, TAP_SEL is high.", at=(54, 37))

    # 4: speaker taps, wired up into the same switch
    zone(s, (-10, 29), (40, 62), "4  Speaker measurement: feeds speaker pair A back, so the board can check itself")
    for y0, x0, pin, refs in ((41, 50, "9", ("R130", "R131", "C130", "C131", "R132", "R149")), (54, 52, "7", ("R136", "R137", "C136", "C137", "R138", "R150"))):
        z = tap(s, y0, *refs)
        s.wire(z, z.to_x(x0), v[pin].to_x(x0), v[pin])
        s.name(z.right(3))
    zone(s, (81, 42), (140, 62), "Sums for box 4, speaker measurement")
    s.note("The 10k has two 100k and the converter's 8k in parallel: 4.1k.\n4.1k / (150k + 4.1k) = 1/38 of one amplifier output.\n"
           "The speaker sits between two of them, so that is about 1/75 of its voltage.\n"
           "R132 and R149 centre the signal: 3.3 V x 100k / (100k + 100k) = 1.65 V.\n"
           "150k and 4.1k in parallel are 4k. With 470 pF they cut above 85 kHz,\nto remove what is left of the amplifier's switching.", "Level and filter", at=(83, 47))

    # 5: the converter at the end of the main line
    zone(s, (81, -13), (140, 40), "5  Recording converter: turns the chosen signal into digital audio for the ESP32")
    w = s.ic("U13", (99, 0), pin="9", left="9 - - 10 - - - - - - - 16 - - 15", right="3 6 7 - 19 18 - 11 - - - - 14 - - - - 20 8 17 2", top="12 - - - 1 5", bottom="4 13 21", w=13)
    for n, o, ref, bend in (("9", "10", "C101", None), ("16", "6", "C111", 78)):
        k = s.put(ref, w[n].left(6), "left", text="above")
        s.wire(w[n], k.start)
        s.name(w[n].left(5))
        if bend:
            s.wire(v[o], v[o].to_x(bend), k.end.to_x(bend), k.end)
        else:
            s.wire(v[o], k.end)
        s.name(k.end.left(6))
    for n, ref in (("10", "C102"), ("15", "C112")):
        s.put(ref, s.wire(w[n], w[n].left(6)), "down", text="left")
        s.name(w[n].left(5))
    t = s.wire(w["1"], w["1"].up(1))
    s.wire(t, w["5"].up(1), w["5"])
    s.power(t)
    for n, ref in (("11", "C123"), ("14", "C124")):
        s.put(ref, s.wire(w[n], w[n].right(7)), "down")
        s.name(w[n].right(0.5))
    a = s.wire(w["3"], w["3"].right(9))
    s.put("R120", a, "down")
    s.label(s.wire(a, a.right(2)), "right")
    s.power(s.put("C122", (117, -9), "down").start)
    s.power(s.bank((125, -9), ["C120", "C121"])[0].start)
    s.note("The sound comes in on one pin of each pair.\nC102 and C112 hold the other still at GND for sound.\n"
           "R120, AD0 and AD1 low set the I2C address.", "Inputs and address", at=(83, 32))

    # 6: not on the main line
    zone(s, (81, -48), (140, -15), "6  Optical input: for a TV. Not fitted yet: a red cross is a bare pad")
    o = s.ic("U19", (112, -34), left="1", right="3 4 5", bottom="2", w=10, h=4)
    a = s.wire(o["1"], o["1"].left(5))
    s.put("C126", a, "down")
    f = s.put("FB3", a.left(3), "left")
    s.wire(a, f.start)
    s.name(o["1"].left(4.5))
    s.power(s.wire(f.end, f.end.left(2)))

    p.rows(["chain"])
