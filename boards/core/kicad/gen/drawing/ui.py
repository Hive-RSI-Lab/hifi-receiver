"""Knob, buttons, remote control and screen page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Knob, buttons and screen", "What a person touches and sees. On the Ultra these sit on a front board, joined by a flat cable.")

    s = p.section("knob", "1  Volume knob", "Turn for volume, press to select.")
    s.ic("SW1", (0, 0), left="A B - D", bottom="C E F G", w=9)
    s.note("A and B pulse one after the other,\nso the ESP32 knows which way it turned.")

    s = p.section("buttons", "2  Buttons", "A press pulls the line to ground.")
    for x, ref in ((0, "SW2"), (14, "SW3")):
        b = s.put(ref, (x, 0), "down", pin="1")
        s.label(s.wire(b.start, b.start.left(2)), "left")

    s = p.section("ir", "3  Remote control sensor", "Receives the infrared remote.")
    u = s.ic("U18", (0, 0), left="VCC", right="OUT", bottom="GND", w=7, h=3)
    v = s.wire(u["VCC"], u["VCC"].left(8))
    s.name(u["VCC"].left(5))
    s.power(s.put("R400", v, "up").end)
    s.put("C400", v, "down", text="left")
    s.note("R400 and C400 keep supply noise out of the sensor.")

    s = p.section("led", "4  Status light", "Lit by the ESP32.")
    r = s.chain((0, 0), ["R401", "D3"], gap=2)
    s.label(s.wire(r[0].start, r[0].start.left(2)), "left")
    s.note("(3.3 V - 2 V) / 470 = 2.8 mA", "Current")

    s = p.section("ffc", "5  Front board cable", "Ultra only: a red cross is a bare pad.")
    j = s.ic("J3", (0, 0), left="19 2 18 3 - 13 12 - 14 15 16 17", right="5 - - 7 - - 8 9 10", bottom="1 4 6 11 20 21 22", w=12)
    for ref, n in (("R402", "5"), ("R403", "7")):
        r = s.put(ref, j[n].right(6), "right")
        s.wire(j[n], r.start)
        s.name(j[n].right(0.5))
        s.label(r.end, "right")
    s.note("R402 and R403 calm the edges of the two fast screen lines.\n"
           "The supply pins mirror each other, 1 and 20, 2 and 19, 3 and 18,\nso a cable put in backwards shorts no supply.", "Cable")

    p.rows([("knob", "buttons"), ("ir", "led"), "ffc"])
