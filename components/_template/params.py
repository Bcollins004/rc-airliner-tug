"""
EVERY DIMENSION OF <COMPONENT NAME> LIVES IN THIS FILE.

Units: millimetres. Change a number, then rebuild this component:
    & "$env:LOCALAPPDATA\\windrider-venv\\Scripts\\python.exe" cad\\build.py "<folder name>"

Where each number came from is marked at the end of its line:
    [M] measured     owner's ruler or tape, read carefully, about +/-0.5
    [C] caliper      owner's digital caliper, about +/-0.2 (from 18 Nov 2026)
    [A] approximate  owner's ruler, about +/-2
    [P] from photo   Claude's estimate off a photo; a starting value only
    [D] design       a choice made for the printed part

Axes: aircraft frame. X aft from the nose tip, Y towards the right wing tip, Z up.
The right-hand part is modelled; the left is its mirror image.
"""

# ------------------------------------------------------------------ sizes --
LENGTH = 40.0               # example                                              [D]
WIDTH = 20.0                # example                                              [D]
THICKNESS = 3.0             # example                                              [D]

CLEARANCE = 0.35            # gap on each side for sliding fits (0.3-0.4)          [D]
MASS_TARGET_G = 10.0        # weight limit per part                                [D]

# -------------------------------------------------------------- printing --
# Anything left out uses the project defaults in cad/kit/component.py (DEFAULT_PRINT).
PRINT = dict(
    process="FDM",
    material="ASA",          # everything printed is ASA (Bangkok heat)
    layer_height=0.16,       # shop options: 0.08 / 0.16 / 0.24
    walls=2,                 # shop default; anything else goes in the Thai order notes
    top_bottom=4,
    infill=10,               # shop options: 10 / 25 / 50 / 80
    pattern="gyroid",
    supports="none",
    notes=[],                # Thai, polite, one request per line (see CLAUDE.md)
)
