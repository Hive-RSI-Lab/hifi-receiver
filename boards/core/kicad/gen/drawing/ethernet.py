"""Ethernet page of the hi-fi receiver's main board, drawn by schem_draw.py."""


def draw(p):
    p.title("Ethernet", "A wired network connection. U9 turns the ESP32's logic signals into the signals on the cable.")

    s = p.section("clock", "3  50 MHz clock", "U9 and the ESP32 share it. It runs only while PHY_RST is high.")
    y = s.ic("Y2", (0, 0), left="1 - - 4", right="3", bottom="2", w=9)
    s.label(s.wire(y["1"], y["1"].left(3)), "left")
    c = s.put("C46", y["4"].left(4), "down")
    s.wire(c.start, y["4"])
    s.power(c.start)
    s.name(y["3"].right(0.5))
    r = s.put("R60", y["3"].right(7), "right")
    s.wire(y["3"], r.start)
    s.label(s.wire(r.end, r.end.right(1)), "right")
    s.note("ETH_CLK also reaches the ESP32's boot pin, IO0. The clock stays off\n"
           "until the firmware sets PHY_RST, so it can't upset the start.", "Why it can be switched off")

    s = p.section("reset", "4  Reset delay", "Lets the clock settle before U9 starts.")
    k = s.put("R67", (0, 0), "right")
    s.label(k.start, "left")
    m = s.wire(k.end, k.end.right(3))
    s.put("C47", m, "down")
    s.label(s.wire(m, m.right(4)), "right")
    s.note("R67 x C47 = 10k x 1 uF = 10 ms.", "Delay")

    s = p.section("phy", "1  Network chip", "10 or 100 Mbit/s. The ESP32 talks to it over the RMII and MDIO lines.")
    u = s.ic("U9", (0, 0), left="13 12 - 16 17 18 - 11 8 7 - 5 - 15", right="21 20 - 23 22 - 6 - - - - - 24 - - - - 2 3 4 10 14",
             top="1 19 - - 9", bottom="25", w=15)
    t = s.wire(u["1"], u["1"].up(1))
    s.wire(t, u["19"].up(1), u["19"])
    s.power(t)
    b = s.bank(u["6"].right(6), ["C40", "C41"])
    s.wire(u["6"], b[0].start)
    s.name(u["6"].right(0.5))
    s.put("R61", s.wire(u["24"], u["24"].right(6)), "down")
    s.name(u["24"].right(0.5))
    s.power(s.bank((-33, 0), ["C42", "C43"])[0].start)
    s.power(s.put("C44", (-23, 0), "down").start)
    e = s.put("R62", (-28, 9), "down").end
    s.label(s.wire(e, e.down(1)), "right")
    s.note("C42 sits at pin 1, C43 at pin 19 and C44 at pin 9.\n"
           "C40 and C41 steady U9's own core supply. R61 sets its bias current.", "Around the chip")

    s = p.section("jack", "2  Network socket", "The transformers that isolate the cable are inside J2.")
    j = s.ic("J2", (0, 0), left="1 - - - - - 2 - - - - - 3 - - - - - 6 - - - - 4 5", right="7 9 10 11 12", bottom="8 SH1 SH2", w=11)
    for n, r in (("1", "R63"), ("2", "R64"), ("3", "R65"), ("6", "R66")):
        a = j[n].left(6)
        s.wire(a, j[n])
        s.put(r, a, "up")
        s.label(s.wire(a, a.left(3)), "left")
    t = s.wire(j["4"], j["4"].left(1))
    s.wire(t, j["5"].left(1), j["5"])
    c = s.put("C45", t.left(5), "down")
    s.wire(c.start, t)
    s.power(c.start)
    s.note("The two resistors of a pair make 49.9 + 49.9 = 99.8 ohm, to match the 100 ohm cable.\n"
           "Pins 4 and 5 feed the transformers' centre taps. The socket's lights aren't used.", "Line resistors")

    p.rows(["phy", "jack"], ["clock", "reset"])
