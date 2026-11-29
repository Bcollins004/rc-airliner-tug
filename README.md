# RC Airliner Tug

A semi-scale RC **towbarless aircraft tug**, styled after the Goldhofer AST-2, that tows the RC airliners (2-5 kg: the Windrider 787, the RC 757) by lifting their nose wheels. It has its own car-style radio, so the aircraft's X20RS stays with the aircraft while towing. Printed in ASA by Chalawan 3D (Bangkok); target under 7,000 baht, prints included.

**Status (29 Nov 2026):** concept revision 3, styled after the **Goldhofer AST-2** (older generation), is approved; the parts can be bought, and the front section is designed next. The mechanics, the layout's working parts and the parts to buy are as approved. Open it in Print Centre (or `docs/viewer.html`) under **Concept: whole tug**; the references are in `components/concept/references.md`.

## The concept in brief

- **Look:** the Goldhofer AST-2 that Swissport runs at Zurich, from the owner's photo and Commons photos. A tall cab, three quarters of the width, on the right front corner behind a bumper with a mesh grille guard; a step plate and the equipment box on the left; the front wheels under arches; a deck with a ramp down to each of two low, perforated beams and a lower floor between them; the side panels flush the whole length, the rear wheels in arches at the back under mudguards, lamp boxes behind them. 495 × 220 mm, cab roof 121 mm: about 1:17, with the AST-2's proportions.
- **Drive:** a 12 V worm gearmotor (JGY-370, 150-160 rpm) in each beam drives a rear wheel. Both run off one brushed ESC (QuicRun WP 1060), which lets them share the load like a differential. Worm gears don't run back, so the tug holds still on a slope.
- **Steering:** the front wheels, from one servo. Mini RC 2.5" PU wheels all round.
- **Catching the aircraft:** reverse onto the nose wheels until they sit in a round cup, close a gate behind them, then lift the cup 15 mm. The cup lets the wheels turn freely, so the aircraft's nose steering servo is never forced round.
- **Radio:** RadioLink RC4GS V3 (Mini RC). CH1 steering, CH2 drive, CH3 knob: lift, CH4 button: gate.
- **Weight and grip:** about 2 kg with 1 kg of steel ballast in the beams. On tarmac and concrete it pulls a 5 kg aircraft with about 1.7 times the grip it needs.
- **Budget:** about 8,550 baht with 0.8 mm body walls (the approved block concept was about 7,660). The owner puts the geometry first and accepts a higher print cost. The printed share assumes 12.2 baht/g, the only Chalawan price so far.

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
