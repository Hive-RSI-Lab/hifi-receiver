"""Power input page of the hi-fi receiver's main board, drawn by schem_draw.py."""
from copy import copy


def draw(p):
    p.title("Power input", "One USB-C cable brings 28 V. This page asks for it, measures it and switches it to the amplifiers.")

    s = p.section("usb", "1  USB-C input", "Power and USB data share one socket.")
    j = s.ic("J1", (0, 0), right="A4 A9 B4 B9 - - A5 - - - B5 - - A6 B6 - A7 B7 - A8 B8", bottom="A1 A12 B1 B12 S1", w=8)
    v = j["A4"].right(1)
    for n in ("A4", "A9", "B4", "B9"):
        s.wire(j[n], j[n].right(1))
    s.wire(v, j["B9"].right(1))
    d = s.wire(v, v.right(6))
    s.put("D1", d, "down")
    s.label(s.wire(d, d.right(4)), "right")
    for n, ref, a, b, x in (("A5", "D6", "1", "2", 18), ("B5", "D9", "2", "1", 9)):
        t = s.pair(ref, j[n].right(x), ends=f"{a} {b}", joined="3", kind="tvs")
        s.wire(j[n], t[a])
        s.name(j[n].right(2))
    for a, b in (("A6", "B6"), ("A7", "B7")):
        s.wire(j[b], j[b].right(1), j[a].right(1))
        s.label(s.wire(j[a], j[a].right(2)), "right")
    s.ic("U2", (32, 16), left="1 - 3", right="6 - 4", top="5", bottom="2", w=6)
    s.note("D1 clamps spikes on the supply, D6 and D9 on the CC pins.\nU2 catches static on the data pins.", "Protection")

    s = p.section("ask", "2  Asking for 28 V", "U1 talks to the charger over the CC pins.")
    u = s.ic("U1", (0, 0), left="8 1 - 6 7 - 4 5", right="10 - - 2 3 - - 9", bottom="11", w=10)
    v = s.wire(u["8"], u["8"].left(7))
    s.wire(u["1"], u["1"].left(1), u["8"].left(1))
    s.name(u["8"].left(6))
    c = s.put("C1", v, "down")
    r = s.put("R17", c.start.left(2), "left")
    s.wire(c.start, r.start)
    s.power(s.wire(r.end, r.end.left(3)))
    g = s.wire(u["10"], u["10"].right(5))
    s.put("R20", g, "up")
    s.label(s.wire(g, g.right(2)), "right")
    s.put("R2", s.wire(u["9"], u["9"].right(5)), "down")
    s.note("R2 (210k) tells U1 to ask for 28 V.\nPD_PG goes low once the charger agrees.\n"
           "CC1 and CC2 reach U1 swapped on purpose: U1 treats\nthem alike and the tracks stay short.", "How 28 V is asked for")

    s = p.section("sense", "3  Current sensing", "Measures the current of the whole receiver.")
    a = s.put("R1", (6, 0), "right", text="above")
    left, right = s.wire(a.start, a.start.left(6)), s.wire(a.end, a.end.right(5))
    s.label(left, "left")
    s.power(right)
    u = s.ic("U3", (20, 5), left="5 - - - 4", right="6", top="3", bottom="1 2", w=8)
    n = s.put("R19", a.end.right(1), "down")
    q = s.put("R18", a.start.left(1), "down")
    lo = s.wire(q.end, q.end.to_y(u["4"]), u["4"])
    hi = s.wire(n.end, n.end.to_y(u["5"]), u["5"])
    c = s.put("C9", u["5"].left(5), "down")
    s.wire(c.end, c.end.to_y(u["4"]))
    r = s.put("R3", u["6"].right(7), "right")
    s.wire(u["6"], r.start)
    o = s.wire(r.end, r.end.right(2))
    s.put("C3", o, "down")
    s.label(s.wire(o, o.right(2)), "right")
    s.put("C2", (36, -3), "down")
    s.note("10 mohm x 25 (the gain of U3) = 0.25 V per ampere, so 5 A reads 1.25 V.", "Scale")

    s = p.section("over", "5  Overvoltage cut-off", "Turns the speaker supply off if the input goes too high.")
    z = s.put("D2", (-2, 0), "down", kind="zener", anode="2", pin="1")
    s.power(z["1"])
    r = s.put("R8", z["2"].down(1), "down")
    s.wire(z["2"], r.start)
    m = s.wire(r.end, r.end.down(2))
    s.put("R9", m, "down")
    t = half(s, "Q3", 1, "612", m.right(8).up(2))
    s.wire(m, m.to_y(t["B"]), t["B"])
    s.label(s.wire(t["C"], t["C"].up(2)), "right")
    s.note("D2 is a 33 V zener, cathode to VBUS. Above that it conducts,\nQ3 pulls PVDD_ENG low and Q1 opens.\nThe amplifiers must never see more than 37 V.", "Limit")

    s = p.section("switch", "4  Speaker supply switch", "Q1 connects PVDD only when the ESP32 asks and the charger has agreed to 28 V.")
    G = 9
    q = s.put("Q1", (42, 0), "right", pin="1", kind="pmos", text="above", flip=True)
    rail = s.wire(q["S"], q["S"].to_x(s_pt(q, 0)))
    s.power(rail)
    r = s.put("R404", rail, "down")
    n = s.wire(r.end, r.end.down(2.5))
    d = s.put("D5", n.right(1), "right", text="below")
    s.wire(n, d.start)
    t = half(s, "Q3", 2, "354", d.end.right(8).to_y(n.up(2)))
    s.wire(d.end, d.end.to_y(t["B"]), t["B"])
    s.wire(t["C"], t["C"].to_y(rail))
    gate = s.wire(q["G"], q["G"].to_y(rail.down(G)))
    e = s.wire(t["E"], t["E"].to_y(gate))
    s.wire(e, gate)
    for x, ref in ((19, "D4"), (27, "C8"), (34, "R4")):
        k = s.put(ref, rail.right(x), "down")
        s.wire(k.end, k.end.to_y(gate))
    c = s.put("C4", gate.right(3), "right")
    s.wire(gate, c.start)
    s.name(gate.to_x(rail.right(20)))
    s.wire(c.end, c.end.to_y(q["D"]))
    s.power(s.wire(q["D"], q["D"].right(9)))
    k = s.put("R5", gate.to_x(rail.right(34)).down(1), "down")
    s.wire(k.start, k.start.up(1))
    low = k.end.down(1)
    s.wire(k.end, low)
    s.wire(n, n.to_y(low), low)
    f = s.put("Q2", low.down(1), "down", pin="D")
    s.wire(low, f["D"])
    s.label(s.wire(f["S"], f["S"].down(1)), "right")
    b = s.wire(f["G"], f["G"].left(5))
    s.put("R7", b, "down")
    s.name(b.right(0.5))
    r = s.put("R6", b.left(2), "left")
    s.wire(b, r.start)
    s.label(r.end, "left")
    s.note("28 V x 470k / (470k + 470k) = 14 V between source and gate when on. D4 stops it at 15 V.", "Gate voltage")
    s.note("When Q2 opens, R404 lifts D5 and Q3, and Q3 pulls the gate up to VBUS at once.\nC8 keeps Q1 off when the cable is plugged in. C4 slows the rise of PVDD.", "Off fast, on slowly")

    s = p.section("bulk", "6  Speaker supply capacitors", "The store for loud passages.")
    s.power(s.bank((0, 0), ["C5", "C6", "C7"], pitch=8)[0].start)

    p.rows(["usb", "ask", "sense"], ["switch", "over", "bulk"])


def half(s, ref, unit, pins, at):
    """One transistor of a two-transistor part: the tool draws whole parts only, so hand it three of the six pins."""
    sym = copy(s._sym(ref))
    sym.pins = [q for q in sym.pins if q.num in pins]
    was, sym.unit = sym.unit, unit
    part = s._put_three(sym, at, "down", "C", "npn", None, False)
    sym.unit = was              # the sheet holds it as one part: the writer must see that this half is new
    return part


def s_pt(q, x):
    a = copy(q["S"])
    a.x = x
    return a
