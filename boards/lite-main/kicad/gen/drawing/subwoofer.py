"""Subwoofer page of the lite-main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Subwoofer output", "Line level for a powered subwoofer, with a mute that stops the thump when the cable is pulled.")
    s = p.section("sub", "From the codec to the subwoofer socket",
                  "The sound runs along the top wire (left) and the bottom wire (right). The mute sits between them and shorts both to ground.")
    j = s.ic("J3", (62, 0), left="1 - - - - - - - - - 3", bottom="2", w=6)
    out = {}
    for n, y, c, r, b, d in (("1", j["1"].y, "C47", "R36", "R37", "D5"), ("3", j["1"].y + 28, "C48", "R38", "R39", "D6")):
        k = s.put(c, (0, y), "right", text="above")
        s.label(k.start, "left")
        t = s.put(r, k.end.right(8), "right", text="above")
        s.wire(k.end, t.start)
        s.name(k.end.right(2))
        e = s.wire(t.end, t.end.to_x(58))
        s.put(b, t.end.to_x(47), "down")
        s.put(d, t.end.to_x(53), "down")
        s.wire(e, j[n]) if n == "1" else s.wire(e, j[n].to_x(58), j[n])
        s.name(t.end.right(4))
        out[n] = t.end
    # the switch between the two lines
    x = 32
    a = s.put("Q13", (x, out["1"].y + 5), "down", pin="D")
    s.wire(out["1"].to_x(x), a["D"])
    b = s.put("Q15", (x, out["3"].y - 5), "up", pin="D")
    s.wire(out["3"].to_x(x), b["D"])
    mid = s.wire(a["S"], a["S"].to_y(14))
    s.wire(b["S"], mid)
    g = s.put("Q14", mid.right(7), "left", pin="S", flip=True, text="above")
    s.wire(mid, g["S"])
    s.name(mid.right(1.5))
    bus = 27
    s.wire(a["G"], a["G"].to_x(bus), b["G"].to_x(bus), b["G"])
    s.wire(g["G"], g["G"].to_y(17), a["G"].to_x(bus).to_y(17))
    # what drives it
    q = s.put("Q11", (3, 7), "right", pin="C", text="above")
    v = s.wire(q["C"], q["C"].left(2))
    s.wire(q["B"], q["B"].to_x(v), v)
    s.power(v)
    e = s.wire(q["E"], q["E"].right(12))
    s.put("C90", e, "down")
    s.name(q["E"].right(5))
    r = s.put("R82", q["E"].right(4), "down")
    m = s.wire(r.end, r.end.to_y(14))
    t = s.put("Q12", m.down(3), "down", pin="C")
    s.wire(m, t["C"])
    s.wire(m, m.to_x(bus))
    s.name(m.right(3))
    d = s.chain((t["B"].x - 9, t["B"].y - 3), ["R80", "R81"])
    s.wire(d[0].end, t["B"])
    s.name(t["B"].left(6))
    s.note("Q12 lets go when +5V drops below 0.64 V x (120k + 22k) / 22k = 4.1 V.\n"
           "C90 still holds charge. R82 then turns on Q13, Q14 and Q15, and they short both outputs to ground.\n"
           "Q11 works as a diode, so C90 can't drain back into +5V.\n"
           "Q13 and Q15 face Q14, so their body diodes never conduct while music plays.", "When the cable is pulled", at=(-6, 35))
    s.note("C47 and C48 block the codec's 1.65 V. R37 and R39 keep the outputs at 0 V.\n"
           "R36 and R38 let the mute transistors win. Into a 10k input they cost 1.0 dB.\nD5 and D6 catch static.", "Along the two wires", at=(38, 35))
    p.rows(["sub"])
