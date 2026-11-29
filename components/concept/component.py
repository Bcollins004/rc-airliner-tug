"""Concept: the whole tug at its proposed size, for the owner's review. Every number comes from
params.py.

The printed pieces are drawn as hollow shells at their printed wall thickness (0.8 mm), so their
weights and costs are real estimates. Their print files exist only for that estimate: the pieces
get their own components, with mounts and ribs, once the layout is approved. Bought parts are
envelopes at their listed or estimated sizes. The aircraft is the RC 757 at 1:25 on the Freewing
AL37 nose gear; its nose shape is approximate and is there only to check clearances.
"""
import math
import os
import tomllib

import manifold3d as mf
import numpy as np

import params as P
from kit import materials as M
from kit import meshcad as MC
from kit.checks import INFO
from kit.component import ROOT, hinge

S = P.SKIN
R_WHEEL = P.WHEEL_D / 2
WHEEL_Y = P.HALF_W - P.WHEEL_INSET - P.WHEEL_W / 2          # wheel centre, right side
UPSIDE_DOWN = MC.rot("x", 180)                              # print pose: deck on the bed


# ------------------------------------------------------------------ helpers --
def box(x0, x1, y0, y1, z0, z1):
    return mf.Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def rrect(x0, x1, y0, y1, r):
    """Plan-view rectangle, CCW, with corner radii (x0y0, x1y0, x1y1, x0y1); 0 = square."""
    pts = []
    for (cx, cy, rr, a0) in ((x0, y0, r[0], 180), (x1, y0, r[1], 270), (x1, y1, r[2], 0), (x0, y1, r[3], 90)):
        if rr <= 0:
            pts.append((cx, cy))
            continue
        ox = cx + (rr if cx == x0 else -rr)
        oy = cy + (rr if cy == y0 else -rr)
        for a in np.radians(np.linspace(a0, a0 + 90, 9)):
            pts.append((ox + rr * math.cos(a), oy + rr * math.sin(a)))
    return np.array(pts)


def prism(poly, z0, z1):
    return mf.CrossSection([MC.ccw(poly)]).extrude(z1 - z0).translate((0, 0, z0))


def side_prism(poly_xz, y0, y1):
    """A profile drawn in (X, Z), extruded across Y from y0 to y1."""
    return mf.CrossSection([MC.ccw(poly_xz)]).extrude(y1 - y0).rotate((90, 0, 0)).translate((0, y1, 0))


def cyl_y(x, z, y0, y1, r):
    return MC.cylinder((x, y0, z), (x, y1, z), r, 48)


def tm(m, what):
    return MC.to_trimesh(MC.check(m, what))


def size_of(m):
    lo, hi = m.bounds
    return hi - lo


# ------------------------------------------------------------------ pieces --
def front_section(s=P.SKIN):
    """Full-width front: electronics bay, steering, lift pivot; the cab sits on its front corner."""
    outer = prism(rrect(P.X_FRONT, P.X_SPLIT, -P.HALF_W, P.HALF_W, (P.CORNER_R, 0, 0, P.CORNER_R)),
                  P.Z_BOTTOM, P.Z_DECK)
    inner = prism(rrect(P.X_FRONT + s, P.X_SPLIT - s, -P.HALF_W + s, P.HALF_W - s,
                        (P.CORNER_R - s, 0, 0, P.CORNER_R - s)), P.Z_BOTTOM - 1, P.Z_DECK - s)
    wells, grown = [], []
    for sgn in (1, -1):
        y_in, y_out = P.FRONT_WELL_INNER_Y, P.HALF_W + 5
        ys = (y_in, y_out) if sgn > 0 else (-y_out, -y_in)
        ysg = (y_in - s, y_out) if sgn > 0 else (-y_out, -y_in + s)
        L = P.FRONT_WELL_HALF_L
        wells.append(box(P.X_FRONT_AXLE - L, P.X_FRONT_AXLE + L, *ys, -1, P.Z_DECK - s))
        grown.append(box(P.X_FRONT_AXLE - L - s, P.X_FRONT_AXLE + L + s, *ysg, -1, P.Z_DECK))
    shell = (outer - MC.union(wells)) - (inner - MC.union(grown))
    # slot in the rear wall: the lift arm passes under it and rises into it
    rise = P.LIFT * (P.X_SPLIT - P.PIVOT_X) / (0 - P.PIVOT_X)
    shell = shell - box(P.X_SPLIT - 5, P.X_SPLIT + 1, -P.ARM_HALF_W - 5, P.ARM_HALF_W + 5, -1, P.ARM_Z[1] + rise + 5)
    return tm(shell, "front section")


def side_beam(s=P.SKIN):
    """Right-hand beam beside the opening: drive gearmotor, rear wheel, ballast."""
    y_well = WHEEL_Y - P.WHEEL_W / 2 - 3
    outer = prism(rrect(P.X_SPLIT, P.X_REAR, P.OPEN_HALF_W, P.HALF_W, (0, 6, P.CORNER_R, 0)), P.Z_BOTTOM, P.Z_DECK)
    inner = prism(rrect(P.X_SPLIT + s, P.X_REAR - s, P.OPEN_HALF_W + s, P.HALF_W - s, (0, 6 - s, P.CORNER_R - s, 0)),
                  P.Z_BOTTOM - 1, P.Z_DECK - s)
    L = R_WHEEL + P.WELL_CLEAR
    well = box(P.X_REAR_AXLE - L, P.X_REAR_AXLE + L, y_well, P.HALF_W + 5, -1, P.Z_DECK - s)
    grown = box(P.X_REAR_AXLE - L - s, P.X_REAR_AXLE + L + s, y_well - s, P.HALF_W + 5, -1, P.Z_DECK)
    shell = (outer - well) - (inner - grown)
    shell = shell - cyl_y(P.X_REAR_AXLE, R_WHEEL, y_well - 5, y_well + 1, 5.0)     # drive shaft hole
    return tm(shell, "side beam"), y_well


def cab(s=P.SKIN):
    x0, x1 = P.CAB_X
    y0, y1 = P.CAB_Y
    zb, zt = P.Z_DECK, P.CAB_TOP
    prof = np.array([(x0, zb), (x1, zb), (x1, zt - 4), (x1 - 4, zt), (x0 + 11, zt), (x0, zt - 26)])
    outer = side_prism(prof, y0, y1)
    inner_prof = MC.offset(prof, -s)
    inner_prof[inner_prof[:, 1] < zb + s + 0.01, 1] = zb - 1      # open bottom: the cavity runs out through it
    shell = outer - side_prism(inner_prof, y0 + s, y1 - s)
    w0, w1 = P.CAB_WINDOW_Z
    windows = MC.union([
        box(x0 - 5, x0 + 12, y0 + 5, y1 - 5, w0 + 6, w1),            # windscreen (sloped face)
        box(x0 + 14, x1 - 8, y0 - 5, y1 + 5, w0, w1),                 # both side windows
        box(x1 - 6, x1 + 5, y0 + 6, y1 - 6, w0, w1),                  # rear window
    ])
    return tm(shell - windows, "cab")


def cradle():
    """Lift arm with the nose wheel cup, as one piece (lowered)."""
    a0, a1 = P.ARM_Z
    w = P.ARM_WALL
    x_end = -P.CUP_R_IN - P.CUP_WALL + 4
    channel = (box(P.PIVOT_X - 8, x_end, -P.ARM_HALF_W, P.ARM_HALF_W, a0, a1)
               - box(P.PIVOT_X - 8 + w, -P.CUP_R_IN - P.CUP_WALL - 3, -P.ARM_HALF_W + w, P.ARM_HALF_W - w, a0 - 1, a1 - w))
    boss = cyl_y(P.PIVOT_X, P.PIVOT_Z, -P.ARM_HALF_W - 3, P.ARM_HALF_W + 3, 7.0)
    r_plate = P.CUP_R_IN + P.CUP_WALL + 1
    p0, p1 = P.PLATE_Z
    plate = MC.union([
        MC.cylinder((0, 0, p0), (0, 0, p1), r_plate, 72),
        box(0, P.RAMP_X[0], -r_plate, r_plate, p0, p1),
        side_prism(np.array([(P.RAMP_X[0], p0), (P.RAMP_X[1], p0), (P.RAMP_X[1], p0 + 0.4), (P.RAMP_X[0], p1)]),
                   -r_plate, r_plate),
        box(6, 34, r_plate - 6, P.OPEN_HALF_W - 2, p0, p1),         # ear for the gate servo
    ])
    fence = (MC.tube((0, 0, p1 - 0.1), (0, 0, P.FENCE_TOP), P.CUP_R_IN + P.CUP_WALL, P.CUP_R_IN, 96)
             ^ box(-60, P.FENCE_END_X, -60, 60, 0, 40))
    part = MC.union([channel, boss, plate, fence]) - cyl_y(P.PIVOT_X, P.PIVOT_Z, -40, 40, 2.1)
    return tm(part, "lift arm and cup")


def gate():
    z0, z1 = P.GATE_Z
    zc = (z0 + z1) / 2
    bar = box(P.GATE_X - P.GATE_T / 2, P.GATE_X + P.GATE_T / 2, -P.GATE_PIN_Y, P.GATE_PIN_Y, z0, z1)
    knuckle = MC.tube((P.GATE_X - P.GATE_T / 2 - 3, P.GATE_PIN_Y, zc), (P.GATE_X + P.GATE_T / 2 + 3, P.GATE_PIN_Y, zc),
                      5.0, 1.55, 32)
    return tm((bar - MC.cylinder((P.GATE_X - 10, P.GATE_PIN_Y, zc), (P.GATE_X + 10, P.GATE_PIN_Y, zc), 1.55, 24))
              + knuckle, "gate")


# --------------------------------------------------------------- bought parts --
def wheel(x):
    y0, y1 = WHEEL_Y - P.WHEEL_W / 2, WHEEL_Y + P.WHEEL_W / 2
    tyre = cyl_y(x, R_WHEEL, y0, y1, R_WHEEL)
    return tm(tyre - cyl_y(x, R_WHEEL, y1 - 5, y1 + 1, R_WHEEL * 0.55), "wheel")


def gearmotor(y_well):
    gx, gy, gz = P.GEARBOX
    yb1 = y_well - S - 0.5
    gb = box(P.X_REAR_AXLE - gx / 2, P.X_REAR_AXLE + gx / 2, yb1 - gy, yb1, R_WHEEL - gz / 2, R_WHEEL + gz / 2)
    xm = P.X_REAR_AXLE - gx / 2
    motor = MC.cylinder((xm, yb1 - gy / 2, R_WHEEL + 5), (xm - P.MOTOR_L, yb1 - gy / 2, R_WHEEL + 5), P.MOTOR_D / 2, 40)
    shaft = cyl_y(P.X_REAR_AXLE, R_WHEEL, yb1, WHEEL_Y, 3.0)
    return tm(MC.union([gb, motor, shaft]), "gearmotor")


def block(c0, dims):
    """A box from its low corner c0 = (x, y, z) and dims = (dx, dy, dz)."""
    return tm(box(c0[0], c0[0] + dims[0], c0[1], c0[1] + dims[1], c0[2], c0[2] + dims[2]), "block")


def aircraft_nose():
    rings = []
    for d in (0.5, 4, 12, 25, 45, 70, 100, 140, 190, 250, 300, 420, 560):
        s = min(d / P.NOSE_TAPER, 1.0)
        f = math.sqrt(1 - (1 - s) ** 2)
        w = max(P.FUS_W * f, 4.0)
        zb = P.NOSE_TIP_Z - (P.NOSE_TIP_Z - P.BELLY_Z) * f
        zt = P.NOSE_TIP_Z + (P.BELLY_Z + P.FUS_H - P.NOSE_TIP_Z) * f
        zt = max(zt, zb + 4)
        t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        x = d - P.NOSE_OVERHANG
        rings.append(np.column_stack([np.full_like(t, x), w / 2 * np.cos(t), (zb + zt) / 2 + (zt - zb) / 2 * np.sin(t)]))
    return tm(MC.loft(rings), "aircraft nose")


def nose_gear():
    r = P.NOSE_WHEEL_D / 2
    za = P.PLATE_Z[1] + r
    yc = P.NOSE_WHEELS_ACROSS / 2 - P.NOSE_WHEEL_W / 2
    parts = [cyl_y(0, za, s * yc - P.NOSE_WHEEL_W / 2, s * yc + P.NOSE_WHEEL_W / 2, r) for s in (1, -1)]
    parts.append(cyl_y(0, za, -P.NOSE_WHEELS_ACROSS / 2, P.NOSE_WHEELS_ACROSS / 2, 2.5))
    parts.append(MC.cylinder((0, 0, za), (0, 0, P.BELLY_Z + 25), P.NOSE_LEG_D / 2, 32))
    return tm(MC.union(parts), "nose gear")


# ------------------------------------------------------------------ budget --
def buy_lists():
    """Every [[buy]] entry in project.toml and the components: (where, part, qty, shop, price, status)."""
    files = [("project", os.path.join(ROOT, "project.toml"))]
    comp_dir = os.path.join(ROOT, "components")
    for d in sorted(os.listdir(comp_dir)):
        f = os.path.join(comp_dir, d, "component.toml")
        if d[0] not in "_." and os.path.isfile(f):
            files.append((d, f))
    rows = []
    for where, f in files:
        with open(f, "rb") as fh:
            for b in tomllib.load(fh).get("buy", []):
                rows.append((where, b["part"], b["qty"], b["shop"], b.get("price_thb"), b["status"]))
    return rows


# ------------------------------------------------------------------- build --
def build(c):
    c.frame = "local"
    c.pair_offset = 0
    c.axes = {"x": "aft, from the cab end to the open end", "y": "to the right", "z": "up from the ground"}
    c.notes_title = "How it works"
    col = P.COLOURS

    # ---- printed pieces (hollow shells; their weights and costs are the estimate)
    front = front_section()
    c.part("front_section", front, name="Front section (concept)", pose=UPSIDE_DOWN,
           orient="deck on the bed, open bottom up", explode=(-40, 0, 0))
    beam, y_well = side_beam()
    c.part("side_beam", beam, name="Side beam (concept)", mirror=True, pose=UPSIDE_DOWN,
           orient="deck on the bed, open bottom up", explode=(30, 25, 0))
    c.part("cab", cab(), name="Cab (concept)", pose=UPSIDE_DOWN, orient="roof on the bed", explode=(0, 0, 60))
    lift_deg = math.degrees(math.asin(P.LIFT / (0 - P.PIVOT_X)))
    lift = hinge("Lift", (P.PIVOT_X, 0, P.PIVOT_Z), (0, -1, 0), 0.0, lift_deg)
    cradle_mesh = c.part("cradle", cradle(), name="Lift arm and wheel cup (concept)", spec=P.CRADLE_SPEC,
                         orient="floor on the bed", hinge=lift)
    c.part("gate", gate(), name="Gate (concept)", spec=P.CRADLE_SPEC, orient="flat",
           hinge=hinge("Gate", (P.GATE_X, P.GATE_PIN_Y, sum(P.GATE_Z) / 2), (-1, 0, 0), 0.0, 90.0))

    # ---- bought parts
    steer = hinge("Steering", (P.X_FRONT_AXLE, WHEEL_Y, R_WHEEL), (0, 0, 1), -P.STEER_MAX, P.STEER_MAX, pair="opposite")
    c.hardware("front_wheel", wheel(P.X_FRONT_AXLE), name='Front wheel, steered: PU 2.5" (Mini RC)',
               colour=col["tyre"], mirror=True, hinge=steer)
    c.hardware("rear_wheel", wheel(P.X_REAR_AXLE), name='Rear wheel, driven: PU 2.5" (Mini RC)',
               colour=col["tyre"], mirror=True)
    c.hardware("gearmotor", gearmotor(y_well), name="Worm gearmotor, 12 V (size estimated)", colour=col["motor"],
               mirror=True)
    bl, bw, bh, _ = P.BATTERY
    c.hardware("battery", block((-205, -62, 13), (bl, bw, bh)), name="Battery: own Helicox 3S 1500 (size estimated)",
               colour=col["battery"])
    el, ew, eh, _ = P.ESC
    c.hardware("esc", block((-200, 28, 13), (el, ew, eh)), name="ESC QuicRun WP 1060 (size estimated)", colour=col["esc"])
    rl, rw, rh, _ = P.RECEIVER
    c.hardware("receiver", block((-140, 28, 13), (rl, rw, rh)), name="Receiver RadioLink R6FG (size estimated)",
               colour=col["esc"])
    sl, sw, sh, _ = P.SERVO_STEER
    c.hardware("servo_steer", block((P.X_FRONT_AXLE + 14, -sw / 2, 30), (sl, sw, sh)), name="Steering servo JX PDI-1181MG",
               colour=col["servo"])
    ll, lw, lh, _ = P.SERVO_LIFT
    c.hardware("servo_lift", block((-118, -lw / 2, 22), (ll, lw, lh)), name="Lift servo Tower Pro MG946R",
               colour=col["servo"])
    gl, gw, gh, _ = P.SERVO_GATE
    gate_servo = c.hardware("servo_gate", block((6, P.OPEN_HALF_W - 2 - gw - 1, P.PLATE_Z[1]), (gl, gw, gh)),
                            name="Gate servo JX PDI-1109MG", colour=col["servo"], hinge=lift)
    ballast = [((P.X_REAR_AXLE + P.GEARBOX[0] / 2 + 2, 52, 13), (P.X_REAR - 2 - (P.X_REAR_AXLE + P.GEARBOX[0] / 2 + 2), 27, 32)),
               ((P.X_SPLIT - 42, 24, 13), (40, 36, 28))]
    ballast_g = 0.0
    for i, (c0, dims) in enumerate(ballast):
        ballast_g += 2 * dims[0] * dims[1] * dims[2] / 1000 * P.STEEL_DENSITY
        c.hardware(f"ballast_{i}", block(c0, dims), name="Steel ballast", colour=col["ballast"], mirror=True)

    # ---- the aircraft (reference)
    c.reference("aircraft_nose", aircraft_nose(), name="RC 757 nose at 1:25 (shape approximate)",
                colour=col["aircraft"], opacity=0.25)
    c.reference("nose_gear", nose_gear(), name="Freewing AL37 nose gear, caught in the cup", colour=col["aircraft"],
                opacity=0.6)

    # ---- fit checks
    sec = "Fit with the aircraft (757 at 1:25, AL37 nose gear)"
    cx = max(P.CAB_X[0], min(0.0, P.CAB_X[1]))
    cy = max(P.CAB_Y[0], min(0.0, P.CAB_Y[1]))
    d_cab = math.hypot(cx, cy)
    c.check(("Cab clear of the nose tip, at any angle", f"cab {d_cab:.0f} mm from the cup centre; nose tip "
             f"{P.NOSE_OVERHANG:.0f} ahead of the nose axle", d_cab >= P.NOSE_OVERHANG + 5), sec)
    c.check(("Body under the belly before lifting", f"deck {P.Z_DECK:.0f}, belly about {P.BELLY_Z:.0f} (estimate): "
             f"{P.BELLY_Z - P.Z_DECK:.0f} mm", P.BELLY_Z - P.Z_DECK >= 10), sec)
    r = P.NOSE_WHEEL_D / 2
    y_end = math.sqrt(P.CUP_R_IN ** 2 - P.FENCE_END_X ** 2)
    gap = y_end - P.NOSE_WHEELS_ACROSS / 2
    c.check(("Nose wheels enter between the fence ends", f"{gap:.1f} mm each side", gap >= 3), sec)
    h = P.FENCE_TOP - P.PLATE_Z[1]
    corner = math.hypot(math.sqrt(r ** 2 - (r - h) ** 2), P.NOSE_WHEELS_ACROSS / 2)
    limit = min(P.CUP_R_IN, P.GATE_X - P.GATE_T / 2)
    c.check(("Wheels can turn in the cup (aircraft at any angle to the tug)",
             f"wheel corners reach {corner:.1f} mm at the fence top; fence and gate at {limit:.1f}", corner <= limit - 1),
            sec)
    side = P.OPEN_HALF_W - max(float(cradle_mesh.bounds[1][1]), float(gate_servo.bounds[1][1]))
    c.check(("Cup and gate servo clear of the beams", f"{side:.1f} mm each side (the cup rises past the beams)",
             side >= 1.5), sec)
    c.check(("Lift", f"{P.LIFT:.0f} mm at the cup; the arm turns {lift_deg:.1f} deg about its pivot "
             f"{-P.PIVOT_X:.0f} mm ahead", INFO), sec)
    wb = P.X_REAR_AXLE - P.X_FRONT_AXLE
    c.check(("Turning radius (rear axle centre)", f"{wb / math.tan(math.radians(P.STEER_MAX)):.0f} mm at "
             f"{P.STEER_MAX:.0f} deg steering", INFO), "Driving")

    # ---- weight, traction, speed
    g = 9.81
    printed = {o["key"]: o for o in c.printed}
    pm = lambda k: c.mass(k) * printed[k]["sides"]           # noqa: E731
    items = [  # (name, grams, x)
        ("Front section", pm("front_section"), (P.X_FRONT + P.X_SPLIT) / 2),
        ("Side beams", pm("side_beam"), (P.X_SPLIT + P.X_REAR) / 2),
        ("Cab", pm("cab"), sum(P.CAB_X) / 2),
        ("Lift arm, cup and gate", pm("cradle") + pm("gate"), -40.0),
        ("Small printed parts (allowance)", P.SMALL_PRINTED_G, -100.0),
        ("Wheels", 4 * P.WHEEL_G, (P.X_FRONT_AXLE + P.X_REAR_AXLE) / 2),
        ("Gearmotors", 2 * P.GEARMOTOR_G, P.X_REAR_AXLE),
        ("Battery", P.BATTERY[3], -152.0),
        ("ESC and receiver", P.ESC[3] + P.RECEIVER[3], -160.0),
        ("Servos", P.SERVO_STEER[3] + P.SERVO_LIFT[3] + P.SERVO_GATE[3], -120.0),
        ("Screws, axles, pushrods, wires", P.SMALL_HW_G, -120.0),
        ("Steel ballast", ballast_g, None),
    ]
    bal_x = [(c0[0] + dims[0] / 2, dims[0] * dims[1] * dims[2]) for c0, dims in ballast]
    items[-1] = ("Steel ballast", ballast_g, sum(x * v for x, v in bal_x) / sum(v for _, v in bal_x))
    tug_g = sum(m for _, m, _ in items)
    rear_share = lambda x: (x - P.X_FRONT_AXLE) / wb             # noqa: E731
    rear_g = sum(m * rear_share(x) for _, m, x in items)
    nose_kg = P.AIRCRAFT_KG * P.NOSE_LOAD_SHARE
    n_rear = g * (rear_g / 1000 + nose_kg * rear_share(0.0))
    f_grip = P.GRIP * n_rear
    m_tug = tug_g / 1000

    def need(roll):
        return (P.AIRCRAFT_KG * (1 - P.NOSE_LOAD_SHARE) * g * roll + P.AIRCRAFT_KG * g * P.SLOPE
                + (m_tug + nose_kg) * g * (roll + P.SLOPE) + (P.AIRCRAFT_KG + m_tug) * P.ACCEL)

    f_tar, f_grass = need(P.ROLL_TARMAC), need(P.ROLL_GRASS)
    sec = f"Towing a {P.AIRCRAFT_KG:g} kg aircraft"
    c.check(("Grip on tarmac or concrete", f"needs {f_tar:.1f} N (2 % slope, pulling away at {P.ACCEL} m/s2); "
             f"the driven wheels grip to about {f_grip:.1f} N", f_grip >= 1.3 * f_tar), sec)
    c.check(("Grip on short grass", f"needs {f_grass:.1f} N against {f_grip:.1f} N: marginal; slow and steady",
             INFO), sec)
    torque = f_grip / 2 * R_WHEEL / 1000 / g * 100
    c.check(("Gearmotor torque to use all the grip", f"about {torque:.1f} kg·cm per wheel", INFO), sec)
    v = P.GEARMOTOR_RPM * P.BATTERY_V / 12 * P.LOAD_FACTOR * math.pi * P.WHEEL_D / 1000 / 60
    c.check(("Speed", f"about {v:.2f} m/s ({v * 3.6:.1f} km/h) with {P.GEARMOTOR_RPM:.0f} rpm gearmotors on 3S",
             INFO), "Driving")

    # ---- budget
    rows = buy_lists()
    bought = sum(q * (p or 0) for _, _, q, shop, p, st in rows if shop != "own" and st != "have")
    unpriced = [part for _, part, _, shop, p, st in rows if p is None and shop != "own" and st != "have"]
    printed_g = sum(pm(k) for k in printed) + P.SMALL_PRINTED_G
    printed_thb = M.cost_baht(printed_g)
    total = bought + printed_thb
    c.check(("Budget", f"{total:,.0f} baht: bought {bought:,.0f} + printed {printed_thb:,.0f} "
             f"({printed_g:.0f} g at {M.BAHT_PER_G} baht/g); target {P.BUDGET_THB:,}", total <= P.BUDGET_THB), "Cost")
    # the same body with single-wall skins (printed-construction rule 2), for comparison
    t1 = P.SKIN_SINGLE
    single_g = (front_section(t1).volume + 2 * side_beam(t1)[0].volume + cab(t1).volume) / 1000 * M.density("ASA")
    alt_g = printed_g - (pm("front_section") + pm("side_beam") + pm("cab")) + single_g
    alt_total = bought + M.cost_baht(alt_g)
    c.check(("Budget with single-wall body skins", f"{alt_total:,.0f} baht: front section, beams and cab with "
             f"{t1} mm skins, printed {alt_g:.0f} g in all; cheaper, but dents more easily", alt_total <= P.BUDGET_THB),
            "Cost")
    if unpriced:
        c.check(("Parts without a price", "; ".join(unpriced), INFO), "Cost")

    # ---- tables
    length = P.X_REAR - P.X_FRONT
    c.table("Size", [
        ("Length × width", f"{length:.0f} × {2 * P.HALF_W:.0f} mm"),
        ("Height", f"deck {P.Z_DECK:.0f} mm, cab roof {P.CAB_TOP:.0f} mm, ground clearance {P.Z_BOTTOM:.0f} mm"),
        ("Wheelbase; track", f"{wb:.0f} mm; {2 * WHEEL_Y:.0f} mm"),
        ("Opening between the beams", f"{2 * P.OPEN_HALF_W:.0f} mm wide, {P.X_REAR - P.X_SPLIT:.0f} mm deep"),
        ("Nose wheel cup", f"{2 * P.CUP_R_IN:.0f} mm across inside, fence {P.FENCE_TOP - P.PLATE_Z[1]:.0f} mm tall; "
                           f"lifts {P.LIFT:.0f} mm"),
        ("Wheels", f'Mini RC PU 2.5": {P.WHEEL_D} × {P.WHEEL_W:.0f} mm'),
        ("Scale", f"about 1:{7000 / length:.0f} against a narrowbody towbarless tug about 7 m long", "estimate"),
    ])
    c.table(f"Weight and grip (towing {P.AIRCRAFT_KG:g} kg)",
            [(n, f"{m:.0f} g", "" if x is None else f"x {x:.0f}") for n, m, x in items]
            + [("Tug, ready to run", f"{tug_g:.0f} g", ""),
               ("On the driven (rear) wheels", f"{rear_g:.0f} g + {nose_kg * rear_share(0.0) * 1000:.0f} g of the "
                                               f"aircraft's nose", ""),
               ("Grip available / needed on tarmac", f"{f_grip:.1f} N / {f_tar:.1f} N", "grip 0.6 estimated")])
    by_where = {}
    for where, part, q, shop, p, st in rows:
        if shop == "own" or st == "have":
            continue
        by_where[where] = by_where.get(where, 0) + q * (p or 0)
    c.table("Budget (baht)", [(w, f"{v:,.0f}") for w, v in by_where.items()]
            + [("Printed parts", f"{printed_thb:,.0f}", f"{printed_g:.0f} g × {M.BAHT_PER_G} (one Chalawan price so far)"),
               ("Total", f"{total:,.0f}", f"target {P.BUDGET_THB:,}"),
               (f"Total with {P.SKIN_SINGLE} mm body skins", f"{alt_total:,.0f}", f"printed {alt_g:.0f} g")])
    c.table("Radio channels (RadioLink RC4GS V3)", [
        ("CH1, wheel", "steering"), ("CH2, trigger", "drive: forward, brake, reverse"),
        ("CH3", "gate: open / closed"), ("CH4", "lift: down / up"),
    ])

    for k, val, src in (
        ("Belly height beside the nose gear (757)", f"{P.BELLY_Z:.0f} mm", "estimate: measure on the 787 and the 757"),
        ("Nose tip height (757)", f"{P.NOSE_TIP_Z:.0f} mm", "estimate"),
        ("Nose gear's share of the aircraft weight", f"{P.NOSE_LOAD_SHARE:.0%}", "estimate: weigh on two scales"),
        ("Worm gearmotor size and weight", f"{P.GEARBOX[0]:.0f} × {P.GEARBOX[1]:.0f} × {P.GEARBOX[2]:.0f} gearbox, "
                                           f"{P.GEARMOTOR_G:.0f} g", "typical JGY-370; measure the ones bought"),
        ("Battery size", " × ".join(f"{v:.0f}" for v in P.BATTERY[:3]) + " mm", "owner's Helicox 3S 1500: measure"),
        ("PU tyre grip on tarmac", f"{P.GRIP}", "estimate"),
    ):
        c.estimate(k, val, src)

    for n in (
        "Concept only. The shapes show size, look and weight; the print files it writes are for the weight and cost "
        "estimate. Don't order them.",
        "Layout of a towbarless tug: a full-width front section with the cab on its front corner, and two side beams "
        "either side of an open end. The aircraft's nose wheels go into the opening.",
        "Driving: the two rear wheels each have a 12 V worm gearmotor, wired in parallel to one brushed ESC, so they "
        "share the load like a differential. The front wheels steer from one servo. Worm gears don't run back, so the "
        "tug holds still on a slope with the throttle at neutral.",
        "Catching the nose wheels: lower the cup and open the gate. Reverse slowly; the wheels roll up the 3 mm ramp "
        "into the cup until they touch its front. Close the gate behind them, then lift: the cup rises 15 mm and the "
        "nose wheels leave the ground.",
        "Why a cup and not a clamp: the round cup lets the nose wheels turn in place when the aircraft is at an angle "
        "to the tug, so the aircraft's nose steering servo is never forced round. The tug pulls and pushes through "
        "the cup and the gate; it never steers the nose gear.",
        "Towing: forwards, the aircraft follows like a trailer. Pushing back is like reversing a trailer: go slowly "
        "and keep the angle small (under about 60 degrees).",
        "Releasing: stop with the aircraft straight, lower the cup, open the gate and drive forward.",
        "Sliders: Lift raises the arm and cup, Gate swings the gate up (shown with the cup lowered), Steering turns "
        "the front wheels.",
    ):
        c.note(n)

    c.views = {"plan": {"th": 0.0, "ph": math.pi / 2, "label": "Plan"},
               "side": {"th": -math.pi / 2, "ph": 0.0, "label": "Side"},
               "rear": {"th": math.pi, "ph": 0.15, "label": "Open end"},
               "cup": {"th": 2.4, "ph": 0.6, "label": "Cup", "t": [0, 0, 20], "r": 380}}
    c.screenshots = [("viewer_iso", "view=iso"), ("viewer_side", "view=side&ortho=1"),
                     ("viewer_plan", "view=plan&ortho=1"), ("viewer_cup", "view=cup")]
