"""Control page of the lite-main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Control", "The ESP32 runs the board. Around it: loading firmware over USB, the buttons, the remote control and spare pins.")

    s = p.section("esp", "1  ESP32 module", "Runs Bluetooth and Wi-Fi, and controls everything else.")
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

    s = p.section("serial", "2  USB to serial", "A computer on the USB-C socket can load firmware and read the log.")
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

    s = p.section("header", "3  Spare header", "For adding other hardware to the ESP32.")
    s.ic("J8", (0, 0), left="1 3 - 5 7", right="2 - 4 - 6 8", w=8)
    s.note("GPIO5 and GPIO15 set boot options: leave\nthem alone while the board starts.\nThe serial pins are shared with U6.")

    s = p.section("ir", "4  Remote control sensor", "Receives the infrared remote.")
    u = s.ic("U9", (0, 0), left="VCC", right="OUT", bottom="GND", w=7, h=3)
    v = s.wire(u["VCC"], u["VCC"].left(7))
    s.power(s.wire(v, v.left(5)))
    s.put("R65", v, "up")
    s.put("C80", v, "down", text="left")
    o = s.wire(u["OUT"], u["OUT"].right(4))
    s.put("R63", o, "up", text="left")
    s.label(o, "right")
    s.note("R65 and C80 keep supply noise out of the sensor.")

    s = p.section("buttons", "5  Buttons", "A press pulls the line to ground.")
    for i in range(3):
        r, w = s.chain((11 * i, 0), [f"R{60 + i}", f"SW{1 + i}"], gap=2)
        s.label(w.start, "right")

    s = p.section("led", "6  Status light", "Lit by the ESP32.")
    r, d = s.chain((0, 0), ["R64", "D2"], gap=1)
    s.label(r.start, "left")
    s.note("(3.3 V - 2 V) / 1k = 1.3 mA", "Current")

    p.rows(["esp", "serial"], ["header", "ir", "buttons", "led"])
