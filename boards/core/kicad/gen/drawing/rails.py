"""Supply rails page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Supply rails", "Makes the low voltages from the 28 V input. They run whenever the cable is in.")

    s = p.section("buck5", "1  5 V supply", "Steps 28 V down to 5 V.")
    u = s.ic("U4", (0, 0), left="5 - - 8 - - 2", right="7 - - 6 - - 1", bottom="3 4", w=9)
    top = u["5"].left(10)
    b = s.bank(top.left(9.5), ["C10", "C11"])
    s.wire(b[-1].start, top, u["5"])
    s.power(b[0].start)
    r = s.put("R10", top, "down")
    s.wire(r.end, u["8"])
    s.name(r.end.right(2))
    s.put("R11", r.end, "down")
    s.put("R12", s.wire(u["2"], u["2"].left(4)), "down")
    b = s.put("C12", s.wire(u["7"], u["7"].right(5)), "down")
    buck(s, u["6"], b.end, u["1"], "L9", ["R13", "R14"], ["C13", "C14"])
    s.note("0.6 V x (1 + 15k / 2k) = 5.1 V", "Output voltage")
    s.note("R10 and R11 turn U4 on as soon as VBUS is there.\nR12 sets how fast U4 switches: about 1 MHz.", "Around the chip")

    s = p.section("buck3", "2  3.3 V supply", "Steps 5 V down to 3.3 V for the ESP32 and the logic.")
    u = s.ic("U5", (0, 0), left="4 - 1", right="3 - - 5", bottom="2", w=8)
    c = s.put("C15", u["4"].left(8), "down")
    s.wire(c.start, u["4"])
    s.power(c.start)
    s.wire(u["1"], u["1"].left(1), u["4"].left(1))
    buck(s, u["3"], u["3"].right(1), u["5"], "L10", ["R15", "R16"], ["C16", "C17"])
    s.note("0.6 V x (1 + 100k / 22k) = 3.33 V", "Output voltage")

    s = p.section("ldo", "3  Codec supply", "A quiet 3.3 V for U10, U12 and U13.")
    u = s.ic("U6", (0, 0), left="1 - 3", right="5 - 4", bottom="2", w=7)
    c = s.put("C18", u["1"].left(8), "down")
    s.wire(c.start, u["1"])
    s.power(c.start)
    s.wire(u["3"], u["3"].left(1), u["1"].left(1))
    c = s.put("C19", s.wire(u["5"], u["5"].right(6)), "down")
    s.power(c.start)

    s = p.section("beads", "4  Filtered supplies", "Beads keep fast noise out of the op-amps and the network chip.")
    for x, ref, cap in ((0, "FB1", "C21"), (17, "FB2", "C22")):
        f = s.put(ref, (x, 0), "right")
        s.power(s.wire(f.start, f.start.left(2)))
        c = s.put(cap, s.wire(f.end, f.end.right(4)), "down")
        s.power(s.wire(c.start, c.start.right(5)))

    s = p.section("who", "5  What each supply feeds", "")
    s.table([("Supply", "From", "Feeds"),
             ("+5V", "U4", "U5, U6, the amplifiers' logic, the front board"),
             ("+3V3", "U5", "the ESP32 and all logic"),
             ("+3V3A", "U6", "the audio converters"),
             ("+5VA", "FB1", "the op-amps and the audio switches"),
             ("+3V3E", "FB2", "the network chip")])

    p.rows([("buck5", "buck3"), ("ldo", "beads", "who")])


def buck(s, sw, node, fb, coil, divider, caps):
    """The output side both step-down supplies share: coil, feedback divider, capacitors."""
    s.wire(sw, node)
    c = s.put(coil, node.right(8), "right")
    s.wire(node, c.start)
    s.name(node.right(3))
    top = c.end.right(2)
    r = s.chain(top, divider)
    s.wire(r[0].end, fb)
    b = s.bank(top.right(5.5), caps)
    s.wire(c.end, b[0].start)
    s.power(b[-1].start)
