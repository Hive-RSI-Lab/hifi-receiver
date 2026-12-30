# Sheet plan

A cover (`lite-main.kicad_sch`) and four pages, written by `kicad/gen/root.py` and
drawn by the plans in `kicad/gen/drawing/`:

| Page | File | What is on it |
|---|---|---|
| 2 | `power.kicad_sch` | USB-C input, speaker supply switch, 5 V, 3.3 V, codec supply, voltage sensing |
| 3 | `control.kicad_sch` | ESP32, USB to serial, spare header, remote control, buttons, status light |
| 4 | `sound.kicad_sch` | line input, codec, speaker amplifier, filters and sockets, speaker measurement |
| 5 | `subwoofer.kicad_sch` | subwoofer output and its mute |

A net on two or more pages is `/NAME` in the netlist. A net on one page is
`/PAGE/NAME`, for example `/sound/AMP_GAIN`. Rails are power symbols with no path:
`VBUS`, `PVDD`, `+5V`, `+3V3`, `+3V3A`, `IR_VCC`, `GND`. Reports, reviews and route
logs from before 30 December 2026 use the old names without the page.
