"""Controller page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Controller", "The ESP32 runs the receiver. U17 gives it 16 more lines, for slow signals.")

    s = p.section("esp", "1  ESP32 module", "Runs Bluetooth, Wi-Fi and Ethernet, and controls everything else.")
    s.ic("U7", (0, 0), left="2 - 3 - 35 34 - 16 13 - 24 26 29 14 4 - 6 7 5",
         right="25 37 30 - 31 36 33 10 11 12 - 9 8 23 - 17 18 19 20 21 22 27 28 32", bottom="1 15 38 39", w=14)
    b = s.bank((-24, 0), ["C30", "C31"])
    s.power(b[0].start)
    for x, ref in ((-27, "R31"), (-17, "R34"), (-27, "R35")):
        y = 18 if ref == "R35" else 8
        e = s.put(ref, (x, y), "down").end
        s.label(s.wire(e, e.down(1)), "right")
    s.note("IO0 is also the boot pin: R31 holds it high for a normal start.\n"
           "After that it takes the 50 MHz clock from the network page.", "Two jobs for IO0")

    s = p.section("reset", "3  Reset", "Holds the ESP32 off until its supply is good.")
    u = s.ic("U21", (0, 0), left="VDD", right="RESET", bottom="GND", w=8, h=3)
    s.power(s.wire(u["VDD"], u["VDD"].left(3)))
    o = s.wire(u["RESET"], u["RESET"].right(5))
    s.put("R30", o, "up")
    s.put("C32", o, "down")
    s.label(s.wire(o, o.right(5)), "right")
    s.note("R30 x C32 = 10k x 1 uF = 10 ms.\nU21 also resets the board if 3.3 V sags below 2.93 V.", "Start-up")

    s = p.section("serial", "2  USB to serial", "A computer on the USB-C socket can load firmware and read the log.")
    u = s.ic("U8", (0, 0), left="16 4 - - - - 5 6", right="2 3 - 13 14 - 7 8 9 10 11 12 15", bottom="1", w=9)
    c = s.put("C33", u["16"].left(8), "down")
    s.wire(c.start, u["16"])
    s.wire(u["4"], u["4"].left(1), u["16"].left(1))
    s.power(c.start)
    for x, q, r in ((-3, "Q4", "R32"), (16, "Q5", "R33")):
        t = s.put(q, (x, 20), "down", pin="C")
        s.label(s.wire(t["C"], t["C"].up(1)), "right")
        s.label(s.wire(t["E"], t["E"].down(1)), "right")
        b = s.wire(t["B"], t["B"].left(3))
        s.label(s.put(r, b, "left").end, "left")
    s.table([("DTR", "RTS", "What happens"), ("high", "low", "Q4 pulls ESP_EN low: reset"),
             ("low", "high", "Q5 pulls IO0 low: firmware loading"), ("same", "same", "nothing")], "Automatic firmware loading")

    s = p.section("more", "5  More control lines", "U17 adds 16 lines over I2C.")
    u = s.ic("U17", (0, 0), left="24 - 3 - 22 23 1 - 21 2", right="4 5 6 7 8 9 10 11 - 13 14 15 16 17 18 19 20", bottom="12", w=10)
    c = s.put("C34", u["24"].left(10), "down")
    s.wire(c.start, u["24"])
    s.power(c.start)
    e = s.put("R36", (-22, 9), "down").end
    s.label(s.wire(e, e.down(1)), "right")
    s.note("A0 and A1 to GND: I2C address 0x74.\nU17 pulls EXP_INT low when an input changes.", "Address")

    s = p.section("off", "6  Off until told", "These hold each line low until the firmware takes over.")
    for i, ref in enumerate(("R40", "R41", "R42", "R43", "R44", "R45", "R57")):
        r = s.put(ref, (10 * (i % 4), 9 * (i // 4)), "down")
        s.label(s.wire(r.start, r.start.up(1)), "right")
    s.note("The amplifiers, PVDD, the DACs and the network chip all start off.\nR57 keeps the display selected.", "")

    s = p.section("ups", "7  Pull-ups", "These hold a line high until something pulls it low.")
    for i, ref in enumerate(("R50", "R51", "R55", "R56", "R58")):
        e = s.put(ref, (9 * i, 0), "down").end
        s.label(s.wire(e, e.down(1)), "right")

    s = p.section("knob", "4  Knob inputs", "A pull-up and a small capacitor clean up each contact.")
    for i, (r, c) in enumerate((("R52", "C37"), ("R53", "C38"), ("R54", "C39"))):
        k = s.chain((12 * i, 0), [r, c], gap=2)
        s.label(k[1].start, "right")
    s.note("10k x 10 nF = 0.1 ms.", "Filter")

    p.rows(["esp", "serial", ("reset", "knob")], ["more", "off", "ups"])
