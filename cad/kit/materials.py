"""Material densities and weight estimates.

RC Airliner Tug project. What it is, and what its weight has to do (light, or heavy enough for
traction), hasn't been described yet (29 Nov 2026): rewrite this paragraph once the owner has.
Every printed part reports its estimated weight and cost on every build.

Shop correction (Chalawan3D, ASA, rule 7 of its README, 29 Nov 2026): weights use the FULL estimate
(SHOP_FACTOR 1.0) for balance and strength, and the likely real weight, about LIKELY_REAL (0.9) x the
estimate, is quoted beside it. One nacelle printed at 0.9 of its estimate; a thin-walled 787 set at
1.08. Update both whenever real print weights come back (the Chalawan weight log).
Cost: that part cost about 650 baht, so about 12.2 baht per printed gram.

FDM parts are not solid: the slicer prints a few perimeter lines and fills the inside
sparsely. fdm_mass() estimates that from the print settings. SLS / MJF parts are solid.
"""

# g/cm3. [P] = typical published figure, not measured on our prints.
DENSITY = {
    "PETG": 1.27,      # [P]
    "PLA": 1.24,       # [P] avoid for anything near the fans or left in the Bangkok sun
    "LW-PLA": 0.55,    # [P] foaming PLA; 0.4 to 1.2 depending on print temperature
    "ASA": 1.07,       # [P] everything on this project (Bangkok heat)
    "ABS": 1.04,       # [P]
    "PA12": 1.01,      # [P] nylon, SLS / MJF
    "TPU": 1.21,       # [P]
    "Resin": 1.15,     # [P] standard SLA resin; brittle, not for loaded parts
}

SOLID_PROCESSES = ("SLS", "MJF", "SLA")

SHOP_FACTOR = 1.0       # [D] full estimate for weight and balance (Chalawan rule 7)
LIKELY_REAL = 0.9       # [M] likely real / estimated, Chalawan3D ASA (737 nacelle: 53.4 g / 59.1 g)
BAHT_PER_G = 12.2       # [M] Chalawan3D price per printed gram (737 nacelle: about 650 baht / 53.4 g)
REPRINT_MARGIN = 0.15   # [D] added to cost budgets for reprints


def cost_baht(grams):
    """Shop price of a printed part of this (corrected) weight, without the reprint margin."""
    return grams * BAHT_PER_G


def density(material):
    try:
        return DENSITY[material]
    except KeyError:
        raise KeyError(f"no density for material {material!r}; add it to cad/kit/materials.py")


def solid_mass(volume_mm3, material):
    return volume_mm3 / 1000.0 * density(material)


def fdm_mass(mesh, spec):
    """Estimated weight of an FDM print, from the part's volume and surface area and the
    print settings in `spec` (walls, line_width, infill). Returns grams.

    Shell = surface area x perimeter thickness, capped at the whole volume (thin parts
    print solid). The rest is filled at the infill percentage."""
    vol = abs(float(mesh.volume))
    t = spec.get("walls", 3) * spec.get("line_width", 0.45)
    shell = min(vol, float(mesh.area) * t)
    fill = spec.get("infill", 20) / 100.0
    return (shell + fill * (vol - shell)) / 1000.0 * density(spec["material"])


def fdm_mass_by_distance(mesh, spec, n_inside=40000, seed=3):
    """FDM weight for parts that mix thin walls and thick solid regions (a nacelle skin
    with a solid pylon on it). fdm_mass() caps the perimeter shell at the WHOLE volume,
    so on such parts it counts the thick regions as solid. Here random points inside the
    part are each tested for their distance to the surface: within the perimeter
    thickness they are solid, deeper they get the infill percentage."""
    import numpy as np
    import trimesh
    vol = abs(float(mesh.volume))
    t = spec.get("walls", 3) * spec.get("line_width", 0.45)
    fill = spec.get("infill", 20) / 100.0
    rng = np.random.default_rng(seed)
    lo, hi = mesh.bounds
    box_vol = float(np.prod(hi - lo))
    pts = []
    got = 0
    while got < n_inside:
        cand = lo + rng.random((int(min(2e6, 1.3 * (n_inside - got) * box_vol / max(vol, 1e-9))) + 1000, 3)) * (hi - lo)
        cand = cand[mesh.contains(cand)]
        pts.append(cand)
        got += len(cand)
    pts = np.vstack(pts)[:n_inside]
    _, d, _ = trimesh.proximity.closest_point(mesh, pts)
    shell = float(np.mean(d <= t))
    return vol * (shell + fill * (1 - shell)) / 1000.0 * density(spec["material"])


def part_mass(mesh, spec):
    """Expected printed weight in grams: the formula estimate, times SHOP_FACTOR for FDM."""
    raw = part_mass_raw(mesh, spec)
    return raw * (SHOP_FACTOR if spec.get("process", "FDM") == "FDM" else 1.0)


def part_mass_raw(mesh, spec):
    """Weight in grams for the process in `spec`, straight from the formulas above (no shop
    correction). spec["mass_method"] = "distance" uses fdm_mass_by_distance (slower, right
    for mixed thin and thick parts)."""
    if spec.get("process", "FDM") in SOLID_PROCESSES:
        return solid_mass(abs(float(mesh.volume)), spec["material"])
    if spec.get("mass_method") == "distance":
        return fdm_mass_by_distance(mesh, spec)
    return fdm_mass(mesh, spec)
