"""Line input page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def taps(s):
    for y, a, b, f, c, hi, lo in ((0, "R130", "R131", "C130", "C131", "R132", "R149"), (11, "R136", "R137", "C136", "C137", "R138", "R150")):
        r = s.put(a, (0, y), "right")
        s.label(r.start, "left")
        m = s.wire(r.end, r.end.right(2))
        s.put(b, m, "down")
        n = s.wire(m, m.right(6))
        s.put(f, n, "down")
        k = s.put(c, n.right(4), "right")
        s.wire(n, k.start)
        t = s.wire(k.end, k.end.right(2))
        s.put(hi, t, "up")
        s.put(lo, t, "down")
        s.label(s.wire(t, t.right(5)), "right")


def driver(s, x, q, r, up, low=None):
    t = s.put(q, (x, 0), "down", pin="C")
    b = s.wire(t["B"], t["B"].left(6 if low else 3))
    s.name(t["B"].left(5 if low else 2.5))
    s.label(s.put(r, b, "left").end, "left")
    if low:
        s.put(low, b, "down")
    c = s.wire(t["C"], t["C"].up(1))
    s.put(up, c, "up")
    s.label(s.wire(c, c.right(3)), "right")


def draw(p):
    p.title("Line input", "Takes a DJ controller or another source, and picks what the amplifiers play and what the ESP32 records.")

    s = p.section("in", "1  Line input", "Halves the level from the socket, so the chips behind it can take it.")
    j = s.ic("J5", (0, 0), right="1 - - - - - - - - - 3", bottom="2", w=8)
    for n, a, b, c, d in (("1", "R100", "R101", "C100", "R102"), ("3", "R110", "R111", "C110", "R112")):
        s.name(j[n].right(0.5))
        r = s.put(a, j[n].right(6), "right")
        s.wire(j[n], r.start)
        m = s.wire(r.end, r.end.right(2))
        s.put(b, m, "down")
        k = s.put(c, m.right(6), "right")
        s.wire(m, k.start)
        s.name(m.right(0.5))
        t = s.wire(k.end, k.end.right(2))
        e = s.put(d, t, "down").end
        s.label(s.wire(e, e.down(1)), "right")
        s.label(s.wire(t, t.right(5)), "right")
    s.pair("D8", (41, 3), ends="1 2", joined="3", kind="tvs")
    s.note("4.7k / (4.7k + 4.7k) = 1/2. A 2 V rms source becomes 1 V rms.\n"
           "While the ESP32 records, the converter's 8k takes it down to about 0.76 V rms.\n"
           "C100 and C110 block DC. R102 and R112 centre the signal on VREF.\nD8 catches static at the socket.", "Level")

    s = p.section("pick", "3  What the amplifiers play", "Music from U10, or the line input straight through.")
    u = s.ic("U14", (0, 0), left="2 4 - 9 7 - 1 5", right="10 6", top="8", bottom="3", w=10)
    s.power(s.put("C125", (14, 7), "down").start)
    s.table([("DJ_DIRECT", "DJ_SEL", "The amplifiers play"), ("low", "high", "U10: normal music"), ("high", "low", "the line input")], "Choice")

    s = p.section("rec", "4  What the ESP32 records", "The line input, or the speaker signal from section 6.")
    u = s.ic("U20", (0, 0), left="2 4 - 9 7 - 1 5", right="10 6", top="8", bottom="3", w=10)
    s.power(s.put("C132", (15, 7), "down").start)
    s.table([("TAP_SEL_IO", "TAP_SEL", "The ESP32 hears"), ("low", "high", "the line input"), ("high", "low", "the speakers")], "Choice")

    s = p.section("drive", "5  Switch drivers", "Raise the 3.3 V control lines to the 5 V that U14 and U20 need.")
    driver(s, 0, "Q6", "R121", "R122")
    driver(s, 28, "Q7", "R133", "R135", "R134")
    s.note("Each transistor turns its signal over: a high control line gives a low switch line.\n"
           "Until the firmware acts, both switch lines are high.")

    s = p.section("taps", "6  Speaker measurement", "Feeds speaker pair A back, so the board can check itself.")
    taps(s)
    s.note("The 10k has two 100k and the converter's 8k in parallel: 4.1k.\n4.1k / (150k + 4.1k) = 1/38 of one amplifier output.\nThe speaker sits between two of them, so that is about 1/75 of its voltage.\nR132 and R149 centre the signal: 3.3 V x 100k / (100k + 100k) = 1.65 V.", "Level", side="right")
    s.note("150k and 4.1k in parallel are 4k. With 470 pF they cut above 85 kHz,\nto remove what is left of the amplifier's switching.", "Filter", side="right")

    s = p.section("adc", "7  Recording converter", "Turns the chosen signal into digital audio for the ESP32.")
    u = s.ic("U13", (0, 0), left="9 - - 10 - - - - - - - 16 - - 15", right="3 6 7 - 19 18 - 11 - - - - 14 - - - - 20 8 17 2", top="12 - - - 1 5", bottom="4 13 21", w=13)
    for n, ref in (("9", "C101"), ("16", "C111")):
        k = s.put(ref, u[n].left(6), "left")
        s.wire(u[n], k.start)
        s.name(u[n].left(5.5))
        s.label(k.end, "left")
    for n, ref in (("10", "C102"), ("15", "C112")):
        s.put(ref, s.wire(u[n], u[n].left(6)), "down", text="left")
        s.name(u[n].left(5.5))
    t = s.wire(u["1"], u["1"].up(1))
    s.wire(t, u["5"].up(1), u["5"])
    s.power(t)
    for n, ref in (("11", "C123"), ("14", "C124")):
        s.put(ref, s.wire(u[n], u[n].right(7)), "down")
        s.name(u[n].right(0.5))
    a = s.wire(u["3"], u["3"].right(6))
    s.put("R120", s.wire(a, a.right(7)), "down")
    s.label(s.wire(a.right(7), a.right(9)), "right")
    s.power(s.put("C122", (-27, 0), "down").start)
    s.power(s.bank((-27, 9), ["C120", "C121"])[0].start)
    s.note("The sound comes in on one pin of each pair. C102 and C112 tie the other to GND.\n"
           "R120, AD0 and AD1 low set the I2C address.", "Inputs and address")

    s = p.section("opt", "2  Optical input", "For a TV. Not fitted yet: a red cross is a bare pad.")
    u = s.ic("U19", (0, 0), left="1", right="3 4 5", bottom="2", w=10, h=4)
    a = s.wire(u["1"], u["1"].left(5))
    s.put("C126", a, "down")
    f = s.put("FB3", a.left(3), "left")
    s.wire(a, f.start)
    s.name(u["1"].left(4.5))
    s.power(s.wire(f.end, f.end.left(2)))

    p.rows(["in", "opt", "pick", "rec"], [("drive", "taps"), "adc"])
