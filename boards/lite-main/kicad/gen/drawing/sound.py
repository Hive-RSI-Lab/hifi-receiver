"""Sound page of the lite-main board, drawn by schem_draw.py."""


def zone(s, a, b, words):
    """A frame with a title round one job of the chain."""
    (x0, y0), (x1, y1) = a, b
    s.shapes.append(("rect", (x0 * 2.54, y0 * 2.54), (x1 * 2.54, y1 * 2.54), 0.15, (170, 182, 200), None))
    s.text((x0 + 0.6, y0 + 0.6), words, 1.6, True, (28, 78, 140))


def draw(p):
    p.title("Sound", "Takes digital audio from the ESP32 or a cable from a DJ controller, and drives two speakers.")
    s = p.section("chain", "From the inputs to the speakers",
                  "Read it left to right: line input, codec, amplifier, filters, speaker sockets. Box 4 brings the speaker signal back to the codec.")

    # 1: line input, straight into the codec
    zone(s, (-6, -20), (30, 23), "1  Line input: turns the level down")
    j = s.ic("J2", (-5, 3), right="1 - - - - - - - - - 3", bottom="2", w=5, pin=None)
    line = []
    for n, d, cf, r1, r2, cc in (("1", "D3", "C42", "R30", "R31", "C41"), ("3", "D4", "C45", "R33", "R34", "C44")):
        a = s.wire(j[n], j[n].right(10.5))
        s.put(d, j[n].right(2.5), "down")
        s.put(cf, a, "down")
        s.name(j[n].right(3))
        r = s.put(r1, a.right(4), "right", text="above")
        s.wire(a, r.start)
        m = s.wire(r.end, r.end.right(1.5))
        s.put(r2, m, "down")
        c = s.put(cc, m.right(5), "right", text="above")
        s.wire(m, c.start)
        line.append(c.end)
    s.note("The codec's own 20k is in parallel with the 10k (R31, R34): 6.7k.\n6.7k / (15k + 6.7k) = 0.31. The controller's 2.1 V rms becomes 0.65 V rms.",
           "Level", at=(-5, -8))
    s.note("D3 and D4 catch static. C42 and C45 keep radio signals out.\nC41 and C44 block DC.", at=(-5, 20))

    # 4: the speaker signal, back into the codec's second input
    zone(s, (-6, 24), (30, 56), "4  Speaker measurement: the board checks its own sound")
    tap = []
    for y, a, b, f, c, src in ((31, "R66", "R67", "C81", "C82", "from J4"), (40, "R68", "R69", "C83", "C84", "from J6")):
        r = s.put(a, (3, y), "right", text="above")
        s.label(r.start, "left")
        s.text((-4, y + 1), src)
        m = s.wire(r.end, r.end.right(1.5))
        s.put(b, m, "down")
        n = s.wire(m, m.right(6))
        s.name(m.right(0.5))
        s.put(f, n, "down")
        k = s.put(c, n.right(5), "right", text="above")
        s.wire(n, k.start)
        tap.append(k.end)
    s.note("The codec's own 20k is in parallel with the 10k (R67, R69): 6.7k.\n6.7k / (100k + 6.7k) = 1/16 of one amplifier output. The speaker sits\n"
           "between two of them, so that is 1/32 of its voltage.\nC81 and C83 remove what is left of the amplifier's switching.", "Level", at=(-5, 49))

    # 2: the codec
    zone(s, (31, -20), (74.5, 56), "2  Codec: digital audio to sound, and back")
    u = s.ic("U7", (45, 0), pin=None, left="24 - - 23 - - 22 - 21 - - 1 5 7 6 8 - - 28 27 26 - 9 25",
             right="12 - - - - - - - 11 - 15 - 14 - - - 10 - - - - - - 19 - - - - - - 20", top="2 3 - - - 16 17", bottom="4 13 18 29", w=12)
    s.wire(line[0], u["24"])
    s.wire(line[1], line[1].to_x(32), u["23"].to_x(32), u["23"])
    s.wire(tap[0], tap[0].to_x(33.5), u["22"].to_x(33.5), u["22"])
    s.wire(tap[1], tap[1].to_x(35), u["21"].to_x(35), u["21"])
    for n in ("24", "23", "22", "21"):
        s.name(u[n].left(7))
    for n, c in (("10", ["C35", "C36"]), ("19", ["C37", "C38"]), ("20", ["C39", "C40"])):
        b = s.bank(u[n].right(3), c)
        s.wire(u[n], b[0].start)
    y = -12
    b = s.bank((35, y), ["C30", "C31"])
    s.wire(b[-1].start, u["2"].to_y(y), u["2"])
    s.wire(u["2"].to_y(y), u["3"].to_y(y), u["3"])
    s.power(b[0].start)
    b = s.bank((u["17"].x + 4, y), ["C34", "C33", "C32"])
    s.wire(b[0].start, u["17"].to_y(y), u["17"])
    s.wire(u["17"].to_y(y), u["16"].to_y(y), u["16"])
    s.power(b[-1].start)
    s.note("I2S_DOUT brings music from the ESP32.\nI2S_DIN takes the recording back.\nPin 26 low sets the I2C address, 0x10.\n"
           "SUB_L_RAW and SUB_R_RAW go to the\nSubwoofer page.\nC35 to C40 steady the codec's own\nreference voltages.", "Around the chip", at=(45, 44))

    # 3: the amplifier, its supply, filters and sockets
    zone(s, (75.5, -20), (143.5, 56), "3  Speaker amplifier: 26 dB (20 times), one filter and one socket for each output")
    v = s.ic("U8", (96, 0), pin=None, left="4 - - - 5 - - - 10 - - - 11 - - - - 3 - - - 2 - - - - - - 6 7 - 8 - 16",
             right="30 - - 29 - - - - 26 - - 27 - - - - 24 - - 23 - - - - 20 - - 21",
             top="17 18 19 - - 31 32", bottom="1 12 13 14 15 - 9 22 25 28 33", w=13)
    for n, ref, src in (("4", "C60", "12"), ("10", "C62", "11")):
        c = s.put(ref, v[n].left(4), "left", text="above")
        s.wire(v[n], c.start)
        s.wire(u[src], c.end)
        s.name(u[src].right(5))
    for n, ref in (("5", "C61"), ("11", "C63")):
        s.put(ref, s.wire(v[n], v[n].left(4)), "left", text="above")
    s.text((77, -5), "Left enters the chip's right channel on")
    s.text((77, -3.7), "purpose: the tracks don't cross.")
    f = s.wire(v["3"], v["3"].left(10))
    s.put("R53", f, "up")
    s.label(f, "left")
    e = s.wire(v["2"], v["2"].left(5.5))
    s.put("C26", v["2"].left(4.5), "down")
    r = s.put("R54", e, "left", text="above")
    o = s.wire(r.end, r.end.left(2))
    s.put("R52", o, "down")
    s.label(o, "left")
    g = s.wire(v["6"], v["6"].left(14))
    s.wire(v["7"], v["7"].left(1), v["6"].left(1))
    s.put("C50", g, "down")
    r = s.chain(v["6"].left(8), ["R51", "R50"])
    s.wire(r[0].end, v["8"])
    s.name(v["8"].left(5))
    s.name(v["6"].left(7))
    for bs, out, cb, coil, cf, jack, words in (
            ("30", "29", "C64", "L1", "C68", "J4", "Left +"), ("26", "27", "C65", "L2", "C69", "J5", "Left -"),
            ("24", "23", "C66", "L3", "C70", "J6", "Right +"), ("20", "21", "C67", "L4", "C71", "J7", "Right -")):
        b = s.put(cb, s.wire(v[bs], v[bs].right(3)), "down")
        s.wire(v[out], b.end)
        s.name(b.end.right(1))
        k = s.put(coil, b.end.right(5), "right", text="above")
        s.wire(b.end, k.start)
        q = s.ic(jack, k.end.right(8), left="1 2", w=5, pin="1")
        s.wire(k.end, q["1"])
        s.wire(q["2"], q["2"].left(1), q["1"].left(1))
        s.put(cf, k.end.right(1.5), "down")
        s.name(k.end.right(3.5))
        s.text(q["1"].right(1).down(2.8), words, bold=True)
    y = -12
    b = s.bank((79, y), ["C51", "C52", "C53", "C54"])
    first = v["17"].to_y(y)
    s.wire(b[-1].start, first)
    s.power(b[0].start)
    top = [v[n].to_y(y) for n in ("17", "18", "19", "31", "32")]
    for n, t in zip(("17", "18", "19", "31", "32"), top):
        s.wire(v[n], t)
    for a, t in zip(top, top[1:]):
        s.wire(a, t)
    c = s.bank((v["32"].x + 3, y), ["C55", "C56", "C57"])
    s.wire(top[-1], c[0].start)
    k = s.put("C58", c[-1].start.right(5), "down", kind="cp")
    m = s.put("C59", k.start.right(9.5), "down", kind="cp")
    s.wire(c[-1].start, k.start, m.start)
    s.wire(c[-1].end, k.end)
    s.wire(k.end, m.end)
    s.text((79, -16.5), "PVDD: 20 V from the Power page (p 2)")
    s.text((79, -15), "C51 sits at pin 17, C52 to C54 at pins 18 and 19")
    s.text((v["32"].x + 3, -16.5), "C55 to C57 sit at pins 31 and 32")
    s.text((v["32"].x + 3, -15), "C58 and C59 are the bulk store")
    s.note("AMP_FAULTZ goes low when U8 sees trouble. R53 holds it high.\n"
           "R52 keeps the amplifier off until the ESP32 turns it on.\nR54 x C26 = 10k x 47 nF = 0.47 ms makes that edge gentle, as U8 needs.\n"
           "R50 (20k) and R51 (100k) set the gain of 26 dB.\nC61 and C63 ground the unused half of each input.\nC64 to C67 power the upper output transistors.\n"
           "Pins 1 and 12 to 15 low: BD mode, not muted, switching at 400 kHz.",
           "Around the chip", at=(78, 47))
    s.note("L1 to L4 with C68 to C71 pass everything below\n1 / (2 pi x sqrt(10 uH x 1 uF)) = 50 kHz: the music, not the switching.\n"
           "SPK_L_P and SPK_R_P also go to box 4.", "Output filters", at=(110, 47))
    p.rows(["chain"])
