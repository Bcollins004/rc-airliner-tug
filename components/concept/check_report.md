# Check report: Concept: whole tug

Written by `cad/build.py` on 2026-11-29 19:41. Units are mm and grams.

**1 check FAIL**, 23 pass.

### Front section (concept)

| Check | Result |  |
|---|---|---|
| Print file is one closed shell | closed=True, shells=1, non-manifold edges=0, 236 triangles | PASS |
| Minimum wall thickness | thinnest 0.80 mm (rule 0.75); 0.0 % of walls under the rule | PASS |
| Fits the print bed | 270 x 220 x 58 mm; bed 320 x 300 x 320 | PASS |
| Overhangs in the print orientation | 0.0 cm2 face down past 45 deg | info |
| Estimated weight | 105.4 g in ASA (10 % infill; likely real about 94.9 g); about 1286 baht | info |

### Side beam (concept)

| Check | Result |  |
|---|---|---|
| Print file is one closed shell (right) | closed=True, shells=1, non-manifold edges=0, 384 triangles | PASS |
| Minimum wall thickness | thinnest 0.80 mm (rule 0.75); 0.0 % of walls under the rule | PASS |
| Fits the print bed | 130 x 60 x 58 mm; bed 320 x 300 x 320 | PASS |
| Overhangs in the print orientation | 0.1 cm2 face down past 45 deg (needs supports, or bridges) | info |
| Estimated weight | 27.4 g in ASA (10 % infill; likely real about 24.7 g); about 335 baht | info |
| Print file is one closed shell (left) | closed=True, shells=1, non-manifold edges=0, 384 triangles | PASS |

### Cab (concept)

| Check | Result |  |
|---|---|---|
| Print file is one closed shell | closed=True, shells=1, non-manifold edges=0, 124 triangles | PASS |
| Minimum wall thickness | thinnest 0.80 mm (rule 0.75); 0.0 % of walls under the rule | PASS |
| Fits the print bed | 76 x 58 x 60 mm; bed 320 x 300 x 320 | PASS |
| Overhangs in the print orientation | 1.6 cm2 face down past 45 deg (needs supports, or bridges) | info |
| Estimated weight | 12.4 g in ASA (10 % infill; likely real about 11.2 g); about 152 baht | info |

### Lift arm and wheel cup (concept)

| Check | Result |  |
|---|---|---|
| Print file is one closed shell | closed=True, shells=1, non-manifold edges=0, 1360 triangles | PASS |
| Minimum wall thickness | thinnest 1.20 mm (rule 0.75); 0.0 % of walls under the rule | PASS |
| Edges that taper below the wall rule | 0.8 % of the surface (chamfers, sharp edges) | info |
| Fits the print bed | 204 x 84 x 16 mm; bed 320 x 300 x 320 | PASS |
| Overhangs in the print orientation | 32.5 cm2 face down past 45 deg (needs supports, or bridges) | info |
| Estimated weight | 30.4 g in ASA (50 % infill; likely real about 27.4 g); about 371 baht | info |

### Gate (concept)

| Check | Result |  |
|---|---|---|
| Print file is one closed shell | closed=True, shells=1, non-manifold edges=0, 440 triangles | PASS |
| Minimum wall thickness | thinnest 3.43 mm (rule 0.75); 0.0 % of walls under the rule | PASS |
| Fits the print bed | 12 x 71 x 10 mm; bed 320 x 300 x 320 | PASS |
| Overhangs in the print orientation | 4.6 cm2 face down past 45 deg (needs supports, or bridges) | info |
| Estimated weight | 3.1 g in ASA (50 % infill; likely real about 2.8 g); about 38 baht | info |

### Fit with the aircraft (757 at 1:25, AL37 nose gear)

| Check | Result |  |
|---|---|---|
| Cab clear of the nose tip, at any angle | cab 251 mm from the cup centre; nose tip 236 ahead of the nose axle | PASS |
| Body under the belly before lifting | deck 70, belly about 95 (estimate): 25 mm | PASS |
| Nose wheels enter between the fence ends | 4.5 mm each side | PASS |
| Wheels can turn in the cup (aircraft at any angle to the tug) | wheel corners reach 29.5 mm at the fence top; fence and gate at 31.0 | PASS |
| Cup and gate servo clear of the beams | 2.0 mm each side (the cup rises past the beams) | PASS |
| Lift | 15 mm at the cup; the arm turns 5.7 deg about its pivot 150 mm ahead | info |

### Driving

| Check | Result |  |
|---|---|---|
| Turning radius (rear axle centre) | 468 mm at 30 deg steering | info |
| Speed | about 0.49 m/s (1.8 km/h) with 200 rpm gearmotors on 3S | info |

### Towing a 5 kg aircraft

| Check | Result |  |
|---|---|---|
| Grip on tarmac or concrete | needs 6.3 N (2 % slope, pulling away at 0.3 m/s2); the driven wheels grip to about 12.3 N | PASS |
| Grip on short grass | needs 13.8 N against 12.3 N: marginal; slow and steady | info |
| Gearmotor torque to use all the grip | about 2.0 kg·cm per wheel | info |

### Cost

| Check | Result |  |
|---|---|---|
| Budget | 7,618 baht: bought 4,370 + printed 3,248 (266 g at 12.2 baht/g); target 7,000 | FAIL |
| Budget with single-wall body skins | 6,702 baht: front section, beams and cab with 0.45 mm skins, printed 191 g in all; cheaper, but dents more easily | PASS |
