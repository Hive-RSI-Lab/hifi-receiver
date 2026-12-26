"""Speaker amplifier A page of the hi-fi receiver's main board, drawn by schem_draw.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _amp import page  # noqa: E402


def settings(s):
    a = s.put("R213", (0, 0), "up")
    s.label(a.end, "up")
    s.put("R212", a.start, "down")
    s.label(s.wire(a.start, a.start.right(2)), "right")
    b = s.bank((14, 0), ["R214", "R215"])
    s.label(s.wire(b[0].start, b[0].start.left(1)), "left")
    c = s.put("R216", (33, 0), "up")
    s.label(c.end, "up")
    s.label(s.wire(c.start, c.start.right(2)), "right")
    d = s.put("R217", (46, 0), "down")
    s.label(s.wire(d.start, d.start.right(2)), "right")
    e = s.put("C211", (60, 0), "down")
    s.label(s.wire(e.start, e.start.right(2)), "right")
    s.note("R212 / (R212 + R213) = 20k / 120k = 1/6 of A_AVDD: U15 leads, with 24 dB of gain (16 times).\n"
           "R214 and R215 in parallel are 50k: U15 switches at 600 kHz.\n"
           "R216 and R217 hold the clock pair to U16. C211 is the mute timer.", "How they are chosen")


def draw(p):
    page(p, "U15", ["C218", "C219", "C220", "C221"], ["C223", "C222", "C225", "C224"],
         [("L2", "C229", "R230", "C231", "J20", "Left +"), ("L1", "C226", "R227", "C228", "J21", "Left -"),
          ("L4", "C235", "R236", "C237", "J22", "Right +"), ("L3", "C232", "R233", "C234", "J23", "Right -")],
         {"vdd": ["C201", "C202"], "avdd": ("R203", "C204"), "gvdd": ("R205", "C206")},
         (["C207", "C208", "C209", "C210"], None), settings,
         {"title": "Speaker amplifier A", "sub": "On the Plus it plays the left speaker. On the Ultra it drives a pair.",
          "amp": "U15 turns the signal over. U11 on the converters page turns it back.",
          "set_says": "Resistors tell U15 its gain, its speed and that it leads U16.",
          "supply": "4.7 ohm and 1 uF keep fast noise off each small supply.",
          "left": "Red is +, black is -.", "right": "Ultra only: a red cross is a bare pad."})
