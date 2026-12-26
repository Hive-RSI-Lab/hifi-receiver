"""Speaker amplifier B page of the hi-fi receiver's main board, drawn by schem_draw.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _amp import page  # noqa: E402


def settings(s):
    a = s.put("R314", (0, 0), "up")
    s.label(a.end, "up")
    s.put("R313", a.start, "down")
    s.label(s.wire(a.start, a.start.right(2)), "right")
    b = s.put("R315", (18, 0), "up")
    s.label(b.end, "up")
    s.label(s.wire(b.start, b.start.right(2)), "right")
    e = s.put("C312", (36, 0), "down")
    s.label(s.wire(e.start, e.start.right(2)), "right")
    s.note("R313 / (R313 + R314) = 75k / 122k = 0.61 of B_AVDD: U16 follows, with 24 dB of gain (16 times).\n"
           "R315 turns U16's own clock off. It uses U15's, on AMP_OSCM and AMP_OSCP.\n"
           "C312 is the mute timer.", "How they are chosen")


def draw(p):
    page(p, "U16", ["C316", "C317", "C318", "C319"], ["C321", "C320", "C323", "C322"],
         [("L6", "C327", "R328", "C329", "J24", "Left +"), ("L5", "C324", "R325", "C326", "J25", "Left -"),
          ("L8", "C333", "R334", "C335", "J26", "Right +"), ("L7", "C330", "R331", "C332", "J27", "Right -")],
         {"vdd": ["C301", "C302"], "avdd": ("R303", "C304"), "gvdd": ("R305", "C306")},
         (["C307", "C308", "C309", "C310"], "C311"), settings,
         {"title": "Speaker amplifier B", "sub": "On the Plus it plays the right speaker. On the Ultra it drives a second pair.",
          "amp": "U16 turns the signal over. U11 on the converters page turns it back.",
          "set_says": "Resistors tell U16 its gain and that it follows U15.",
          "supply": "4.7 ohm and 1 uF keep fast noise off each small supply. C311 is the store for loud passages.",
          "left": "Ultra only: a red cross is a bare pad.", "right": "Red is +, black is -."})
