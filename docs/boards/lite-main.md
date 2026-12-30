# lite-main: the Lite tier board

The Lite tier's only board. The design lives in [`boards/lite-main-main/`](../../boards/lite-main-main/):
its [README](../../boards/lite-main-main/README.md) covers what the board is, every design
decision and why, how to rebuild and re-check it, and how to test a built one.
[`HWDE-SNAGS.md`](../../boards/lite-main-main/HWDE-SNAGS.md) lists what hwde got wrong on
the way.

- **What it is:** a 2-layer, 100 x 90 mm board.
  - **Power:** USB-C PD at 20 V (CH224A).
  - **Streaming and control:** an ESP32-WROVER-E with a CH340C for console and
    flashing.
  - **Audio:** an ES8388 codec, wired like the ESP32-A1S kit so
    squeezelite-esp32 runs on it as is, and a TPA3118D2 amp (2 x 43 W into
    4 ohm at 20 V).
  - **Rear edge:** RCA line in, RCA sub out, USB-C and four 4 mm banana
    sockets for the speakers (J4-J7, fitted by JLC; 118 x 90 mm board).
  - **Front edge:** three buttons, IR and an LED.
- **Package:** `boards/lite-main-main/fab/` holds the Gerbers, BOM and CPL with LCSC
  numbers, ready for JLC's assembly flow. Ten boards were ordered on 2026-11-05, five of
  them assembled. All five run.
- **Cost:** $14.54 per board at 100: parts, assembly and PCB
  (`python3 tools/hwcheck.py cost`).
  - The product page estimated $12.3. Most of the difference is the CH224A,
    the polymer bulk cap and the TVS/IR changes.
  - Since 10-30 the speaker outputs are board-mounted banana sockets (J4-J7):
    the board is $14.54 at 100 with them, and nothing is bought off-board.
- **Open when it was ordered:**
  - the RCA jacks' exact depth against a real part
  - the banana sockets' 9.40 mm collar against the rear wall's 10.2 mm round holes
  - the IR receiver's lens direction

  All three are mechanical and only matter for the enclosure. Details are in
  the README.

## What today's checks find

The board passed the checks of its day, and still passes the version this repo's CI
pins. On 2026-12-30 the newest hive-hwde `verify` found 35 errors on the same copper.
The ten boards are made and the five assembled ones work, so the copper stays. Each
kind has a fix for the next revision, if there is one.

| Errors | What it found | Why the built boards stay | Next revision |
|---|---|---|---|
| 16 | U8's (the amp's) heat pad has sixteen 0.30 mm via holes under its solder paste. Solder can run down them and leave gaps under the chip | The amps run. How well the pads soldered isn't known: no X-ray was taken, and we found no record of the temperature test in [`docs/bringup/lite-main.md`](../bringup/lite-main.md) section 9.1. That test decides it: the case must stay under 100 °C at 1/8 power | Split the paste into windows between the holes, or have the holes filled and capped |
| 16 | Tiny sidesteps in the tracks: 15 net-and-layer groups, and 268 steps, splits and width changes over 1702 pieces for the whole board (16 %, 5 % allowed) | Looks only. The autorouter left them, and the board passes the DRC | Redraw those tracks straight |
| 2 | J1's CC1 and CC2 go straight to U1. If a cable shorts one to VBUS during a surge, the clamp D1 can let 35.5 V through, and the pin stands 32 V | D1 reaches 35.5 V only at its full 16.9 A surge. A plain short puts the charger's 20 V on the pin, which is inside its limit. A surge and a short together could still kill U1 | A series resistor or a clamp on each CC line, checked against what USB-C PD allows there |
| 1 | U2 (the 5 V buck) is worked out to run 40.06 °C above the air, against 40.0 °C allowed | 0.06 °C is far smaller than the error of the estimate | One more ground via at U2 |

None of these has a signed waiver. A board built from these files again should get the
fixes first.
