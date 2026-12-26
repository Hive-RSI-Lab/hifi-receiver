"""One speaker amplifier page. amp_a.py and amp_b.py are the same circuit twice; only the numbers and the settings differ."""


def leg(s, y, coil, cap, r, c, jack, words):
    k = s.put(coil, (0, y), "right")
    s.label(s.wire(k.start, k.start.left(5)), "left")
    a = k.end.right(2)
    s.put(cap, a, "down")
    b = a.right(7)
    s.chain(b, [r, c], "down", gap=2)
    j = s.ic(jack, b.right(10), left="1 2", w=6, pin="1")
    s.wire(k.end, j["1"])
    s.wire(j["2"], j["2"].left(1), j["1"].left(1))
    if jack in ("J20", "J22"):                   # these two also leave the page, to be measured
        s.label(s.wire(b.right(2), b.right(2).up(3)), "right")
    else:
        s.name(b.right(3))
    s.text(j["1"].right(8), words, bold=True)


def page(p, chip, c_in, c_boot, legs, supply, pvdd, settings, words):
    """words: the text that differs."""
    p.title(words["title"], words["sub"])

    s = p.section("amp", "1  Speaker amplifier", "Drives a left and a right speaker from PVDD.")
    u = s.ic(chip, (0, 0), left="8 - 9 - - - - - - - 15 - 16 - - - - - - 10 - 4 3 - 12 13 - 2 14 17 - 1 - - 21 22",
             right="44 - - 39 40 - - 43 - - 35 - - - 24 - - 32 - - - 23 - - 27 28",
             top="36 37 38 29 30 31", bottom="5 6 7 11 18 19 20 25 26 33 34 41 42 45", w=17)
    for n, ref in (("8", c_in[0]), ("15", c_in[2])):
        a = s.wire(u[n], u[n].left(6))
        s.name(u[n].left(5.5))
        s.label(s.put(ref, a, "left").end, "left")
    for n, ref in (("9", c_in[1]), ("16", c_in[3])):
        a = s.wire(u[n], u[n].left(6))
        s.name(u[n].left(5.5))
        s.put(ref, a, "down", text="left")
    for bst, out, twin, ref in (("44", "39", "40", c_boot[0]), ("43", "35", None, c_boot[1]),
                                ("24", "32", None, c_boot[2]), ("23", "27", "28", c_boot[3])):
        b = s.put(ref, s.wire(u[bst], u[bst].right(6)), "down")
        s.name(u[bst].right(0.5))
        s.wire(u[out], b.end)
        if twin:
            s.wire(u[twin], u[twin].right(1), u[out].right(1))
        s.label(s.wire(b.end, b.end.right(2)), "right")
    s.note(f"{c_in[1]} and {c_in[3]} ground the unused half of each input.\n"
           f"{min(c_boot)} to {max(c_boot)} power the upper output transistors.\n" + words["amp"], "Around the chip")

    s = p.section("set", "2  Settings", words["set_says"])
    settings(s)

    s = p.section("supply", "3  Supply capacitors", f"They sit right at {chip}'s supply pins.")
    b = s.bank((0, 0), supply["vdd"])
    s.power(b[0].start)
    for x, (r, c) in ((20, supply["avdd"]), (39, supply["gvdd"])):
        r = s.put(r, (x, 0), "right")
        s.power(s.wire(r.start, r.start.left(3)))
        n = s.wire(r.end, r.end.right(2))
        s.put(c, n, "down")
        s.label(s.wire(n, n.right(2)), "right")
    b = s.bank((0, 9), pvdd[0])
    s.power(b[0].start)
    if pvdd[1]:
        s.power(s.put(pvdd[1], (34, 9), "down", kind="cp").start)
    s.note(words["supply"])

    for key, title, says, pair in (("left", "4  Left speaker", words["left"], legs[:2]), ("right", "5  Right speaker", words["right"], legs[2:])):
        s = p.section(key, title, says)
        for i, x in enumerate(pair):
            leg(s, 11 * i, *x)
        if key == "left":
            s.note("The coil and the 1 uF capacitor pass everything below 1 / (2 pi x sqrt(10 uH x 1 uF)) = 50 kHz:\n"
                   "the music, not the switching.", "Output filter")
        else:
            s.note("With no speaker connected, the filter would ring near 50 kHz.\n4.7 ohm in series with 470 nF damps it.", "Damper")

    p.rows(["amp", ("set", "supply")], ["left", "right"])
