# RC Airliner Tug

A semi-scale RC **towbarless aircraft tug**, like the ones at international airports, that tows the RC airliners (2-5 kg: the Windrider 787, the RC 757) by lifting their nose wheels. It has its own car-style radio, so the aircraft's X20RS stays with the aircraft while towing. Printed in ASA by Chalawan 3D (Bangkok); target under 7,000 baht, prints included.

**Status (29 Nov 2026):** concept built and waiting for the owner's review: layout, size, the nose wheel cup and gate, and the budget. Open it in Print Centre (or `docs/viewer.html`) under **Concept: whole tug**.

## The concept in brief

- **Layout:** a full-width front section with the cab on its front-left corner, and two side beams either side of an open end. 400 × 220 mm, deck 70 mm, cab roof 130 mm: about 1:18. The cab stays clear of the 757's nose, which reaches 236 mm ahead of its nose wheels.
- **Drive:** a 12 V worm gearmotor in each beam drives a rear wheel. Both run off one brushed ESC (QuicRun WP 1060), which lets them share the load like a differential. Worm gears don't run back, so the tug holds still on a slope.
- **Steering:** the front wheels, from one servo. Mini RC 2.5" PU wheels all round.
- **Catching the aircraft:** reverse onto the nose wheels until they sit in a round cup, close a gate behind them, then lift the cup 15 mm. The cup lets the wheels turn freely, so the aircraft's nose steering servo is never forced round.
- **Radio:** RadioLink RC4GS V3 (Mini RC). CH1 steering, CH2 drive, CH3 gate, CH4 lift.
- **Weight and grip:** about 1.95 kg with 1 kg of steel ballast. On tarmac it pulls a 5 kg aircraft with about twice the grip it needs; short grass is marginal.
- **Budget:** about 7,600 baht with 0.8 mm body skins, or about 6,700 baht with 0.45 mm single-wall skins. The printed share assumes 12.2 baht/g, the only Chalawan price so far.

## Where things are

| File or folder | What is in it |
|---|---|
| `project.toml` | Print Centre's dashboard entry, and the parts the whole project needs (radio, battery, screws) |
| `components/<name>/` | One folder per printed part: `component.toml` (status, open questions, decisions, parts to buy), and once designed `params.py` (every dimension), `component.py` (the CAD script), `output/` (print files), `print_spec.md`, `check_report.md`, `renders/` |
| `components/concept/` | The whole tug as a concept, with the weight, grip and budget worked out on every build |
| `docs/viewer.html` | 3D viewer: double-click it; it works offline |
| `cad/build.py` | Rebuilds components and refreshes the viewer |
| `cad/kit/` | Shared tools (copied from the ASK 21 project): export, checks, weights and cost, viewer data |

## Rebuilding

Change a number in the component's `params.py`, then from this folder:

```powershell
& "$env:LOCALAPPDATA\windrider-venv\Scripts\python.exe" cad\build.py "concept"
& "C:\Users\bjorn\Documents\2. RC\3d printing\print-centre\bin\pc-check.exe" .
```
