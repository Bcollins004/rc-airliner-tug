"""Concept (revision 3): the whole tug styled after the Goldhofer AST-2 (older generation), for the
owner's review. Every number comes from params.py; the references are listed in references.md.

The printed pieces are drawn as hollow shells at their printed wall thickness (0.8 mm), so their
weights and costs are real estimates. They are shown but not exported: each piece is designed and
printed as its own component. Bought parts are envelopes at their listed or estimated sizes. The
aircraft is the RC 757 at 1:25 on the Freewing AL37 nose gear; its nose shape is approximate and is
there only to check clearances.
"""
import math
import os
import tomllib

import manifold3d as mf
import numpy as np

import params as P
from kit import checks as C
from kit import export as X
from kit import materials as M
from kit import meshcad as MC
from kit.checks import INFO
from kit.component import PALETTE, ROOT, hinge

S = P.SKIN
R_WHEEL = P.WHEEL_D / 2
WHEEL_Y = P.HALF_W - P.WHEEL_INSET - P.WHEEL_W / 2          # front wheel centre, right side
REAR_WHEEL_Y = P.REAR_WHEEL_Y0 + P.WHEEL_W / 2               # rear wheel centre, right side
UPSIDE_DOWN = MC.rot("x", 180)                              # print pose: deck on the bed (bed check)
union = MC.union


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


def cyl_y(x, z, y0, y1, r, seg=48):
    return MC.cylinder((x, y0, z), (x, y1, z), r, seg)


def tm(m, what):
    return MC.to_trimesh(MC.check(m, what))


def arch(x, r, z_axle, y0, y1):
    """Wheel-arch opening: a half-disc on a rectangle down to below the ground, across Y."""
    t = np.linspace(0, np.pi, 33)
    poly = [(x + r, -1.0)] + [(x + r * math.cos(a), z_axle + r * math.sin(a)) for a in t] + [(x - r, -1.0)]
    return side_prism(np.array(poly), y0, y1)


class Shell:
    """A hollow body with an open bottom, built from blocks. Each block brings its own inset copy; the
    cavity is the union of the insets, so where two blocks meet an internal rib (two walls) remains."""

    def __init__(self, s=S):
        self.s, self.outer, self.inner, self.cuts, self.grown = s, [], [], [], []

    def block(self, x0, x1, y0, y1, z0, z1, r=(0, 0, 0, 0)):
        s = self.s
        self.outer.append(prism(rrect(x0, x1, y0, y1, r), z0, z1))
        ri = tuple(max(v - s, 0) for v in r)
        self.inner.append(prism(rrect(x0 + s, x1 - s, y0 + s, y1 - s, ri), z0 - 1, z1 - s))

    def side(self, poly_xz, y0, y1):
        s = self.s
        poly = np.asarray(poly_xz, float)
        self.outer.append(side_prism(poly, y0, y1))
        ip = MC.offset(poly, -s)
        ip[ip[:, 1] < poly[:, 1].min() + s + 0.01, 1] = poly[:, 1].min() - 1     # open bottom
        self.inner.append(side_prism(ip, y0 + s, y1 - s))

    def connect(self, x0, x1, y0, y1, z0, z1):
        """Join two blocks' cavities through the walls between them (no doubled internal walls)."""
        self.inner.append(box(x0, x1, y0, y1, z0, z1))

    def cut(self, outer, grown):
        """An opening with walls round it (wheel arch): `grown` is the opening grown by the skin."""
        self.cuts.append(outer)
        self.grown.append(grown)

    def build(self):
        o = union(self.outer)
        i = union(self.inner)
        if self.cuts:
            o = o - union(self.cuts)
            i = i - union(self.grown)
        return o - i


def perforate(face_y, y_dir, x0, x1, z0, z1):
    """Round holes through a side wall at Y = face_y (y_dir +1: the wall's outside faces +Y)."""
    holes = []
    p = P.PERF_PITCH
    for k, z in enumerate(np.arange(z0, z1, p * 0.866)):
        off = p / 2 if k % 2 else 0.0
        for x in np.arange(x0 + off, x1, p):
            holes.append(cyl_y(x, z, face_y - 2.5 * y_dir, face_y + 2.5 * y_dir, P.PERF_D / 2, 10))
    return union(holes)


# ------------------------------------------------------------------ pieces --
def front_section(s=S):
    """Cab platform, step plate, box, deck over the front axle; behind the deck a ramp on each side down
    to the beams, with a lower floor between them, as on the AST-2."""
    sh = Shell(s)
    W, B = P.HALF_W, P.OPEN_HALF_W
    xc, yc = P.CAB_X[1], P.CAB_Y[0]
    lo = P.Z_BOTTOM - 1
    sh.block(P.X_BODY, xc, yc, W, P.Z_BOTTOM, P.Z_LOW, (0, 0, 0, P.CORNER_R))              # under the cab
    sh.block(P.X_BODY, P.X_BOX, -W, yc, P.Z_BOTTOM, P.Z_STEP, (P.CORNER_R, 0, 0, 0))      # step plate
    sh.block(P.X_BOX, xc, -W, yc, P.Z_BOTTOM, P.Z_DECK)                                   # box
    sh.block(xc, P.X_RAMP, -W, W, P.Z_BOTTOM, P.Z_DECK)                                   # deck behind the cab
    ramp = [(P.X_RAMP, P.Z_BOTTOM), (P.X_SPLIT, P.Z_BOTTOM), (P.X_SPLIT, P.Z_BEAM), (P.X_RAMP, P.Z_DECK)]
    sh.side(ramp, B, W)                                                                  # ramps
    sh.side(ramp, -W, -B)
    sh.block(P.X_RAMP, P.X_SPLIT, -B, B, P.Z_BOTTOM, P.Z_FLOOR)                           # floor between them
    sh.connect(xc - 1, xc + 1, -W + s, yc - s, lo, P.Z_DECK - s)                         # box | deck
    sh.connect(xc - 1, xc + 1, yc + s, W - s, lo, P.Z_LOW - s)                           # cab platform | deck
    sh.connect(P.X_BOX - 1, P.X_BOX + 1, -W + s, yc - s, lo, P.Z_STEP - s)               # step | box
    sh.connect(P.X_BODY + s, P.X_BOX - s, yc - 1, yc + 1, lo, P.Z_STEP - s)              # step | cab platform
    sh.connect(P.X_BOX + s, xc - s, yc - 1, yc + 1, lo, P.Z_LOW - s)                     # box | cab platform
    sh.connect(P.X_RAMP - 1, P.X_RAMP + 1, -B + s, B - s, lo, P.Z_FLOOR - s)             # deck | floor
    for y0, y1 in ((B + s, W - s), (-W + s, -B - s)):
        sh.connect(P.X_RAMP - 1, P.X_RAMP + 1, y0, y1, lo, P.Z_DECK - s)                 # deck | ramp
    for y0, y1 in ((B - 1, B + 1), (-B - 1, -B + 1)):
        sh.connect(P.X_RAMP + s, P.X_SPLIT - s, y0, y1, lo, P.Z_FLOOR - s)               # floor | ramp
    for sgn in (1, -1):
        y_in, y_out = P.FRONT_WELL_INNER_Y, W + 5
        ys = (y_in, y_out) if sgn > 0 else (-y_out, -y_in)
        ysg = (y_in - s, y_out) if sgn > 0 else (-y_out, -y_in + s)
        sh.cut(arch(P.X_FRONT_AXLE, P.ARCH_R, R_WHEEL, *ys), arch(P.X_FRONT_AXLE, P.ARCH_R + s, R_WHEEL, *ysg))
    body = sh.build()
    # the lift arm passes under the rear wall and rises into this slot
    rise = P.LIFT * (P.X_SPLIT - P.PIVOT_X) / (0 - P.PIVOT_X)
    body = body - box(P.X_SPLIT - 5, P.X_SPLIT + 1, -P.ARM_HALF_W - 5, P.ARM_HALF_W + 5, -1, P.ARM_Z[1] + rise + 5)
    # perforated panels on both sides under the ramps, and vents in the top of the box
    for sgn in (1, -1):
        body = body - perforate(sgn * W, sgn, P.X_RAMP + 20, P.X_SPLIT - 8, P.Z_BOTTOM + 6, P.Z_BEAM - 6)
    vents = union([box(x, x + 1.8, -W + 8, yc - 8, P.Z_DECK - 3, P.Z_DECK + 1)
                   for x in np.arange(P.X_BOX + 8, xc - 6, 4.0)])
    return tm(body - vents, "front section")


def side_beam(s=S):
    """Right-hand beam, full width to the body side as on the AST-2: low and perforated along the
    opening, rising at the rear over the drive; the rear wheel in an arch at the back of the side, the
    lamp box behind it."""
    sh = Shell(s)
    y0, W = P.OPEN_HALF_W, P.HALF_W
    y_arch = P.REAR_WHEEL_Y0 - 3                     # inner wall of the rear wheel's arch
    xr0, xr1 = P.X_RISE
    sh.side([(P.X_SPLIT, P.Z_BOTTOM), (P.X_REAR, P.Z_BOTTOM), (P.X_REAR, P.Z_REAR), (xr1, P.Z_REAR),
             (xr0, P.Z_BEAM), (P.X_SPLIT, P.Z_BEAM)], y0, W)
    ex0, ex1 = P.ENDCAP_X
    ez0, ez1 = P.ENDCAP_Z
    sh.block(ex0, ex1, y_arch, W, P.Z_BOTTOM, ez1, (0, 0, 4, 0))                    # lamp box
    r_arch = R_WHEEL + P.FENDER_GAP
    sh.cut(arch(P.X_REAR_AXLE, r_arch, R_WHEEL, y_arch, W + 5),
           arch(P.X_REAR_AXLE, r_arch + s, R_WHEEL, y_arch - s, W + 5))
    body = sh.build()
    body = body - perforate(W, 1, P.X_SPLIT + 10, P.X_REAR_AXLE - r_arch - 8, P.Z_BOTTOM + 6, P.Z_BEAM - 5)
    body = body - cyl_y(P.X_REAR_AXLE, R_WHEEL, y_arch - 5, y_arch + 1, 5.0)          # drive shaft
    lamps = union([box(ex1 - 2, ex1 + 1, y_arch + 4, y_arch + 16, ez1 - 15, ez1 - 7),  # headlamp
                   MC.cylinder((ex1 - 2, y_arch + 8, ez0 + 20), (ex1 + 1, y_arch + 8, ez0 + 20), 3.0, 20),
                   MC.cylinder((ex1 - 2, y_arch + 19, ez0 + 20), (ex1 + 1, y_arch + 19, ez0 + 20), 3.0, 20)])
    return tm(body - lamps, "side beam"), y_arch


def cab(s=S):
    x0, x1 = P.CAB_X
    y0, y1 = P.CAB_Y
    zb, zt = P.Z_LOW, P.CAB_TOP
    zs, lean = P.CAB_SCREEN
    prof = np.array([(x0, zb), (x1, zb), (x1, zt - 3), (x1 - 3, zt), (x0 + lean, zt), (x0, zs)])
    outer = side_prism(prof, y0, y1)
    ip = MC.offset(prof, -s)
    ip[ip[:, 1] < zb + s + 0.01, 1] = zb - 1
    shell = outer - side_prism(ip, y0 + s, y1 - s)
    w0, w1 = P.CAB_WINDOW_Z
    windows = union([
        box(x0 - 8, x0 + 12, y0 + 6, y1 - 6, w0 + 2, w1),            # windscreen
        box(x0 + 14, x0 + 50, y0 - 5, y1 + 5, w0, w1),               # door windows, both sides
        box(x0 + 56, x1 - 8, y0 - 5, y1 + 5, w0, w1),                # rear side windows
        box(x1 - 6, x1 + 5, y0 + 8, y1 - 8, w0 + 4, w1),             # rear window
    ])
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    roof = union([
        box(cx - 20, cx + 20, cy - 20, cy + 20, zt - 0.5, zt + 1.5) - box(cx - 17, cx + 17, cy - 17, cy + 17, zt, zt + 2),
        box(x0 + 12, x1 - 12, y1 - 7, y1 - 2, zt + 4, zt + 8),         # light bar on posts
        box(x0 + 14, x0 + 18, y1 - 6, y1 - 3, zt - 0.5, zt + 4.5),
        box(x1 - 18, x1 - 14, y1 - 6, y1 - 3, zt - 0.5, zt + 4.5),
        MC.cylinder((x0 + 10, y0 + 6, zt - 0.5), (x0 + 10, y0 + 6, zt + 5), 3.0, 20),   # beacons
        MC.cylinder((x0 + 10, y1 - 12, zt - 0.5), (x0 + 10, y1 - 12, zt + 5), 3.0, 20),
    ])
    mirrors = []
    for (ya, yb) in ((y1 - 1, y1 + 16), (y0 + 1, y0 - 16)):
        mirrors.append(MC.cylinder((x0 + 3, ya, w0 + 30), (x0 - 18, yb, w0 + 38), 1.2, 12))
        mirrors.append(box(x0 - 22, x0 - 17, yb - 4, yb + 4, w0 + 26, w0 + 46))
    return tm(union([shell - windows, roof] + mirrors), "cab")


def bumper():
    """Bumper bar across the front, mesh grille guard in front of the cab, tow jaw."""
    x0 = P.X_FRONT
    x1 = P.X_BODY
    b0, b1 = P.BUMPER_Z
    y0, y1 = P.CAB_Y
    bar = (box(x0, x1, -P.HALF_W, P.HALF_W, b0, b1)                              # hollow, open at the back
           - box(x0 + S, x1 + 1, -P.HALF_W + S, P.HALF_W - S, b0 + S, b1 - S))
    parts = [bar,
             box(x0, x0 + 4, y0 + 2, y0 + 6, b1 - 0.5, P.GUARD_TOP),          # posts
             box(x0, x0 + 4, y1 - 6, y1 - 2, b1 - 0.5, P.GUARD_TOP),
             box(x0, x0 + 4, (y0 + y1) / 2 - 2, (y0 + y1) / 2 + 2, b1 - 0.5, P.GUARD_TOP),
             box(x0, x0 + 4, y0 + 2, y1 - 2, P.GUARD_TOP - 4, P.GUARD_TOP)]   # top rail
    mesh = box(x0 + 1, x0 + 3, y0 + 6, y1 - 6, b1 - 0.5, P.GUARD_TOP - 4)
    holes = union([box(x0, x0 + 4, y, y + 3, z, z + 3)
                   for y in np.arange(y0 + 7, y1 - 9, 5.0) for z in np.arange(b1 + 1, P.GUARD_TOP - 7, 5.0)])
    jaw = box(x0 - 7, x0 + 0.5, -9, 9, b0 + 2, b1 - 2) - box(x0 - 8, x0 - 1, -4, 4, b0 + 5, b1 - 5)
    return tm(union(parts + [mesh - holes, jaw]), "bumper")


def fender(y_beam):
    """Black mudguard over the right rear wheel, on a bracket from the beam."""
    ri = R_WHEEL + P.FENDER_GAP
    ro = ri + P.FENDER_T
    t = np.radians(np.linspace(15, 165, 31))
    poly = ([(P.X_REAR_AXLE + ro * math.cos(a), R_WHEEL + ro * math.sin(a)) for a in t]
            + [(P.X_REAR_AXLE + ri * math.cos(a), R_WHEEL + ri * math.sin(a)) for a in t[::-1]])
    guard = side_prism(np.array(poly), P.REAR_WHEEL_Y0 - 1, P.HALF_W)
    bracket = box(P.X_REAR_AXLE - 10, P.X_REAR_AXLE + 10, y_beam, P.REAR_WHEEL_Y0 - 0.5, R_WHEEL + ri - 6, R_WHEEL + ro)
    return tm(guard + bracket, "fender")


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
    plate = union([
        MC.cylinder((0, 0, p0), (0, 0, p1), r_plate, 72),
        box(0, P.RAMP_X[0], -r_plate, r_plate, p0, p1),
        side_prism(np.array([(P.RAMP_X[0], p0), (P.RAMP_X[1], p0), (P.RAMP_X[1], p0 + 0.4), (P.RAMP_X[0], p1)]),
                   -r_plate, r_plate),
        box(6, 34, r_plate - 6, P.OPEN_HALF_W - 2, p0, p1),         # ear for the gate servo
    ])
    fence = (MC.tube((0, 0, p1 - 0.1), (0, 0, P.FENCE_TOP), P.CUP_R_IN + P.CUP_WALL, P.CUP_R_IN, 96)
             ^ box(-60, P.FENCE_END_X, -60, 60, 0, 40))
    part = union([channel, boss, plate, fence]) - cyl_y(P.PIVOT_X, P.PIVOT_Z, -40, 40, 2.1)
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
def wheel(x, yc):
    y0, y1 = yc - P.WHEEL_W / 2, yc + P.WHEEL_W / 2
    tyre = cyl_y(x, R_WHEEL, y0, y1, R_WHEEL)
    return tm(tyre - cyl_y(x, R_WHEEL, y1 - 5, y1 + 1, R_WHEEL * 0.55), "wheel")


def gearmotor(y_wall):
    gx, gy, gz = P.GEARBOX
    yb1 = y_wall - S - 0.5
    gb = box(P.X_REAR_AXLE - gx / 2, P.X_REAR_AXLE + gx / 2, yb1 - gy, yb1, R_WHEEL - gz / 2, R_WHEEL + gz / 2)
    xm = P.X_REAR_AXLE + gx / 2
    motor = MC.cylinder((xm, yb1 - gy / 2, R_WHEEL + 5), (xm + P.MOTOR_L, yb1 - gy / 2, R_WHEEL + 5), P.MOTOR_D / 2, 40)
    shaft = cyl_y(P.X_REAR_AXLE, R_WHEEL, yb1, REAR_WHEEL_Y, 3.0)
    return tm(union([gb, motor, shaft]), "gearmotor")


def block(c0, dims):
    """A box from its low corner c0 = (x, y, z) and dims = (dx, dy, dz)."""
    return tm(box(c0[0], c0[0] + dims[0], c0[1], c0[1] + dims[1], c0[2], c0[2] + dims[2]), "block")


def nose_profile(d):
    """757 nose (approximate): (half-width, bottom z, top z) at d mm aft of the tip."""
    s = min(max(d, 0.0) / P.NOSE_TAPER, 1.0)
    f = math.sqrt(1 - (1 - s) ** 2)
    w = max(P.FUS_W * f, 4.0)
    zb = P.NOSE_TIP_Z - (P.NOSE_TIP_Z - P.BELLY_Z) * f
    zt = max(P.NOSE_TIP_Z + (P.BELLY_Z + P.FUS_H - P.NOSE_TIP_Z) * f, zb + 4)
    return w / 2, zb, zt


def aircraft_nose():
    rings = []
    for d in (0.5, 4, 12, 25, 45, 70, 100, 140, 190, 250, 300, 420, 600):
        hw, zb, zt = nose_profile(d)
        t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        x = d - P.NOSE_OVERHANG
        rings.append(np.column_stack([np.full_like(t, x), hw * np.cos(t), (zb + zt) / 2 + (zt - zb) / 2 * np.sin(t)]))
    return tm(MC.loft(rings), "aircraft nose")


def nose_gear():
    r = P.NOSE_WHEEL_D / 2
    za = P.PLATE_Z[1] + r
    yc = P.NOSE_WHEELS_ACROSS / 2 - P.NOSE_WHEEL_W / 2
    parts = [cyl_y(0, za, s * yc - P.NOSE_WHEEL_W / 2, s * yc + P.NOSE_WHEEL_W / 2, r) for s in (1, -1)]
    parts.append(cyl_y(0, za, -P.NOSE_WHEELS_ACROSS / 2, P.NOSE_WHEELS_ACROSS / 2, 2.5))
    parts.append(MC.cylinder((0, 0, za), (0, 0, P.BELLY_Z + 25), P.NOSE_LEG_D / 2, 32))
    return tm(union(parts), "nose gear")


def top_height(x):
    """Highest point of the tug's body at station x (cab excluded), for the nose clearance check."""
    if x < P.X_BODY:
        return P.BUMPER_Z[1]
    if x < P.X_RAMP:
        return P.Z_DECK
    if x < P.X_SPLIT:
        return P.Z_DECK + (P.Z_BEAM - P.Z_DECK) * (x - P.X_RAMP) / (P.X_SPLIT - P.X_RAMP)
    if x < P.X_RISE[0]:
        return P.Z_BEAM
    return P.ENDCAP_Z[1]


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
    c.axes = {"x": "aft, from the bumper to the open end", "y": "to the right", "z": "up from the ground"}
    c.notes_title = "How it works"
    col = P.COLOURS

    # ---- printed pieces: hollow shells at their printed wall thickness, shown with their estimated
    # weight and cost but not exported (each piece gets its own component with print files)
    masses = {}

    def show(key, mesh, name, mirror=False, pose=None, spec=None, explode=(0, 0, 0), hinge=None):
        sp = dict(c.spec, **(spec or {}))
        g1 = M.part_mass(mesh, sp)
        masses[key] = g1 * (2 if mirror else 1)
        posed = X.to_print_pose(mesh, pose)
        c.check(C.fits_bed(posed, sp["bed"]), name)
        c.check(("Estimated weight", f"{g1:.1f} g in {sp['material']}" + (" each" if mirror else "")
                 + f"; about {M.cost_baht(g1):.0f} baht", INFO), name)
        info = {"qty": 2 if mirror else 1, "size": " × ".join(f"{v:.0f}" for v in posed.extents) + " mm",
                "mass": round(g1, 1), "cost": round(M.cost_baht(g1)), "material": sp["material"], "files": []}
        return c._viewer_obj(key, mesh, name, "print", PALETTE[len(masses) % len(PALETTE)], 1.0, mirror, None,
                             explode, 120000, info, sag=0.02, hinge=hinge)

    show("front_section", front_section(), "Front section (concept)", pose=UPSIDE_DOWN, explode=(-30, 0, 0))
    beam, y_wall = side_beam()
    show("side_beam", beam, "Side beam with lamp box (concept)", mirror=True, pose=UPSIDE_DOWN, explode=(30, 25, 0))
    show("cab", cab(), "Cab (concept)", pose=UPSIDE_DOWN, explode=(0, 0, 70))
    show("bumper", bumper(), "Bumper and grille guard (concept)", explode=(-40, 0, 0))
    show("fender", fender(y_wall), "Rear mudguard (concept)", mirror=True, spec=P.SOLID_SPEC, explode=(0, 20, 20))
    lift_deg = math.degrees(math.asin(P.LIFT / (0 - P.PIVOT_X)))
    lift = hinge("Lift", (P.PIVOT_X, 0, P.PIVOT_Z), (0, -1, 0), 0.0, lift_deg)
    cradle_mesh = show("cradle", cradle(), "Lift arm and wheel cup (concept)", spec=P.CRADLE_SPEC, hinge=lift)
    show("gate", gate(), "Gate (concept)", spec=P.CRADLE_SPEC,
         hinge=hinge("Gate", (P.GATE_X, P.GATE_PIN_Y, sum(P.GATE_Z) / 2), (-1, 0, 0), 0.0, 90.0))

    # ---- bought parts
    steer = hinge("Steering", (P.X_FRONT_AXLE, WHEEL_Y, R_WHEEL), (0, 0, 1), -P.STEER_MAX, P.STEER_MAX, pair="opposite")
    c.hardware("front_wheel", wheel(P.X_FRONT_AXLE, WHEEL_Y), name='Front wheel, steered: PU 2.5" (Mini RC)',
               colour=col["tyre"], mirror=True, hinge=steer)
    c.hardware("rear_wheel", wheel(P.X_REAR_AXLE, REAR_WHEEL_Y), name='Rear wheel, driven: PU 2.5" (Mini RC)',
               colour=col["tyre"], mirror=True)
    c.hardware("gearmotor", gearmotor(y_wall), name="Worm gearmotor JGY-370, 12 V, 150-160 rpm", colour=col["motor"],
               mirror=True)
    bl, bw, bh, _ = P.BATTERY
    c.hardware("battery", block((P.X_SPLIT - bl, -P.ARM_HALF_W - 3 - bw, P.Z_FLOOR - S - bh - 0.3), (bl, bw, bh)),
               name="Battery: own Helicox 3S 1500 (size estimated)",
               colour=col["battery"])
    el, ew, eh, _ = P.ESC
    c.hardware("esc", block((-300, 20, 13), (el, ew, eh)), name="ESC QuicRun WP 1060", colour=col["esc"])
    rl, rw, rh, _ = P.RECEIVER
    c.hardware("receiver", block((-255, 20, 13), (rl, rw, rh)), name="Receiver RadioLink R6FG (size estimated)",
               colour=col["esc"])
    sl, sw, sh, _ = P.SERVO_STEER
    c.hardware("servo_steer", block((P.X_FRONT_AXLE - 43, -sw / 2, 40), (sl, sw, sh)), name="Steering servo JX PDI-1181MG",
               colour=col["servo"])
    ll, lw, lh, _ = P.SERVO_LIFT
    c.hardware("servo_lift", block((-190, P.ARM_HALF_W + 4, 14), (ll, lh, lw)), name="Lift servo Tower Pro MG946R, on its side",
               colour=col["servo"])
    gl, gw, gh, _ = P.SERVO_GATE
    gate_servo = c.hardware("servo_gate", block((6, P.OPEN_HALF_W - 2 - gw - 1, P.PLATE_Z[1]), (gl, gw, gh)),
                            name="Gate servo JX PDI-1109MG", colour=col["servo"], hinge=lift)
    bx0, bx1 = P.BALLAST_X
    bal = ((bx0, P.OPEN_HALF_W + 2, P.Z_BOTTOM + 1), (bx1 - bx0, y_wall - S - P.OPEN_HALF_W - 3, P.Z_BEAM - P.Z_BOTTOM - 3))
    ballast_g = 2 * bal[1][0] * bal[1][1] * bal[1][2] / 1000 * P.STEEL_DENSITY
    c.hardware("ballast", block(*bal), name="Steel ballast", colour=col["ballast"], mirror=True)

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
    gaps = []
    for x in np.linspace(-P.NOSE_OVERHANG, P.X_REAR, 200):
        if abs(x) < P.CUP_R_IN + P.CUP_WALL + 2:
            continue                                         # the nose gear itself
        _, zb, _ = nose_profile(x + P.NOSE_OVERHANG)
        gaps.append((zb - top_height(x), x))
    g_min, x_min = min(gaps)
    c.check(("Body under the nose and belly, straight", f"closest {g_min:.0f} mm, at x {x_min:.0f} "
             f"(belly {P.BELLY_Z:.0f} and nose tip {P.NOSE_TIP_Z:.0f} are estimates)", g_min >= 10), sec)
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
    pm = masses.get
    items = [  # (name, grams, x)
        ("Front section", pm("front_section"), (P.X_BODY + P.X_SPLIT) / 2),
        ("Side beams with lamp boxes", pm("side_beam"), (P.X_SPLIT + P.X_REAR) / 2),
        ("Cab", pm("cab"), sum(P.CAB_X) / 2),
        ("Bumper and mudguards", pm("bumper") + pm("fender"), -150.0),
        ("Lift arm, cup and gate", pm("cradle") + pm("gate"), -40.0),
        ("Small printed parts (allowance)", P.SMALL_PRINTED_G, -150.0),
        ("Wheels", 4 * P.WHEEL_G, (P.X_FRONT_AXLE + P.X_REAR_AXLE) / 2),
        ("Gearmotors", 2 * P.GEARMOTOR_G, P.X_REAR_AXLE + 10),
        ("Battery", P.BATTERY[3], P.X_SPLIT - P.BATTERY[0] / 2),
        ("ESC and receiver", P.ESC[3] + P.RECEIVER[3], -270.0),
        ("Servos", P.SERVO_STEER[3] + P.SERVO_LIFT[3] + P.SERVO_GATE[3], -150.0),
        ("Screws, axles, pushrods, wires", P.SMALL_HW_G, -150.0),
        ("Steel ballast", ballast_g, sum(P.BALLAST_X) / 2),
    ]
    tug_g = sum(m for _, m, _ in items)
    rear_share = lambda x: (x - P.X_FRONT_AXLE) / wb             # noqa: E731
    rear_g = sum(m * rear_share(x) for _, m, x in items)
    nose_kg = P.AIRCRAFT_KG * P.NOSE_LOAD_SHARE
    n_rear = g * (rear_g / 1000 + nose_kg * rear_share(0.0))
    f_grip = P.GRIP * n_rear
    m_tug = tug_g / 1000
    f_tar = (P.AIRCRAFT_KG * (1 - P.NOSE_LOAD_SHARE) * g * P.ROLL_TARMAC + P.AIRCRAFT_KG * g * P.SLOPE
             + (m_tug + nose_kg) * g * (P.ROLL_TARMAC + P.SLOPE) + (P.AIRCRAFT_KG + m_tug) * P.ACCEL)
    sec = f"Towing a {P.AIRCRAFT_KG:g} kg aircraft (tarmac and concrete only)"
    c.check(("Grip", f"needs {f_tar:.1f} N (2 % slope, pulling away at {P.ACCEL} m/s2); "
             f"the driven wheels grip to about {f_grip:.1f} N", f_grip >= 1.3 * f_tar), sec)
    t_need = f_tar / 2 * R_WHEEL / 1000 / g * 100
    c.check(("Gearmotor torque", f"about {t_need:.1f} kg·cm per wheel to pull away; the motor stalls at "
             f"{P.GEARMOTOR_STALL} (keep under half of that)", t_need <= 0.5 * P.GEARMOTOR_STALL), sec)
    v = P.GEARMOTOR_RPM * P.BATTERY_V / 12 * P.LOAD_FACTOR * math.pi * P.WHEEL_D / 1000 / 60
    c.check(("Speed", f"about {v:.2f} m/s ({v * 3.6:.1f} km/h) with {P.GEARMOTOR_RPM:.0f} rpm gearmotors on 3S",
             INFO), "Driving")

    # ---- budget
    rows = buy_lists()
    bought = sum(q * (p or 0) for _, _, q, shop, p, st in rows if shop != "own" and st != "have")
    unpriced = [part for _, part, _, shop, p, st in rows if p is None and shop != "own" and st != "have"]
    printed_g = sum(masses.values()) + P.SMALL_PRINTED_G
    printed_thb = M.cost_baht(printed_g)
    total = bought + printed_thb
    c.check(("Budget", f"{total:,.0f} baht: bought {bought:,.0f} + printed {printed_thb:,.0f} "
             f"({printed_g:.0f} g at {M.BAHT_PER_G} baht/g); first target {P.BUDGET_THB:,}, {P.BUDGET_NOTE}", INFO),
            "Cost")
    if unpriced:
        c.check(("Parts without a price", "; ".join(unpriced), INFO), "Cost")

    # ---- tables
    L, D = P.LENGTH, P.WHEEL_D
    frac = lambda x: (x - P.X_FRONT) / L                         # noqa: E731
    c.table("Size", [
        ("Length × width", f"{L:.0f} × {2 * P.HALF_W:.0f} mm"),
        ("Heights", f"cab roof {P.CAB_TOP:.0f}, box and deck {P.Z_DECK:.0f}, beams {P.Z_BEAM:.0f}, "
                    f"rear section {P.Z_REAR:.0f}, ground clearance {P.Z_BOTTOM:.0f} mm"),
        ("Wheelbase", f"{wb:.0f} mm"),
        ("Opening between the beams", f"{2 * P.OPEN_HALF_W:.0f} mm wide, {P.X_REAR - P.X_SPLIT:.0f} mm deep"),
        ("Nose wheel cup", f"{2 * P.CUP_R_IN:.0f} mm across inside, fence {P.FENCE_TOP - P.PLATE_Z[1]:.0f} mm tall; "
                           f"lifts {P.LIFT:.0f} mm"),
        ("Wheels", f'Mini RC PU 2.5": {D} × {P.WHEEL_W:.0f} mm'),
        ("Scale", f"about 1:{8550 / L:.0f} against the AST-2's 8.55 m", "length from one listing, unconfirmed"),
    ])
    c.table("Proportions against the Goldhofer AST-2 (L length, D wheel)", [
        ("Length", f"{L / D:.1f} D", "7.8 D"),
        ("Front axle", f"{frac(P.X_FRONT_AXLE):.2f} L", "0.31 L"),
        ("Nose wheel (cup)", f"{frac(0):.2f} L", "0.74 L"),
        ("Rear axle", f"{frac(P.X_REAR_AXLE):.2f} L", "0.84 L"),
        ("Cab", f"{frac(P.CAB_X[0]):.2f}-{frac(P.CAB_X[1]):.2f} L, roof {P.CAB_TOP / D:.1f} D", "0.02-0.27 L, 1.9 D"),
        ("Box and deck", f"{P.Z_DECK / D:.1f} D", "1.2 D"),
        ("Ramps", f"{frac(P.X_RAMP):.2f}-{frac(P.X_SPLIT):.2f} L", "0.36-0.54 L"),
        ("Beams; rear section", f"{P.Z_BEAM / D:.2f} D; {P.Z_REAR / D:.1f} D", "0.76 D; 1.0 D"),
    ], head=["", "This concept", "AST-2 photo"])
    c.table(f"Weight and grip (towing {P.AIRCRAFT_KG:g} kg)",
            [(n, f"{m:.0f} g", f"x {x:.0f}") for n, m, x in items]
            + [("Tug, ready to run", f"{tug_g:.0f} g", ""),
               ("On the driven (rear) wheels", f"{rear_g:.0f} g + {nose_kg * rear_share(0.0) * 1000:.0f} g of the "
                                               f"aircraft's nose", ""),
               ("Grip available / needed", f"{f_grip:.1f} N / {f_tar:.1f} N", "grip 0.6 estimated")])
    by_where = {}
    for where, part, q, shop, p, st in rows:
        if shop == "own" or st == "have":
            continue
        by_where[where] = by_where.get(where, 0) + q * (p or 0)
    c.table("Budget (baht)", [(w, f"{v:,.0f}") for w, v in by_where.items()]
            + [("Printed parts", f"{printed_thb:,.0f}", f"{printed_g:.0f} g × {M.BAHT_PER_G} (one Chalawan price so far)"),
               ("Total", f"{total:,.0f}", P.BUDGET_NOTE)])
    c.table("Radio channels (RadioLink RC4GS V3)", [
        ("CH1, wheel", "steering"), ("CH2, trigger", "drive: forward, brake, reverse"),
        ("CH3, knob", "lift: down to up"),
        ("CH4, button", "gate: open / closed, if the button can be set to latch (check the manual)"),
    ])

    for k, val, src in (
        ("Belly height beside the nose gear (757)", f"{P.BELLY_Z:.0f} mm", "estimate: measure on the 787 and the 757"),
        ("Nose tip height (757)", f"{P.NOSE_TIP_Z:.0f} mm", "estimate"),
        ("Nose gear's share of the aircraft weight", f"{P.NOSE_LOAD_SHARE:.0%}", "estimate: weigh on two scales"),
        ("Gearmotor shaft position on the gearbox", "centred, as drawn", "JGY-370: measure the ones bought"),
        ("Battery size", " × ".join(f"{v:.0f}" for v in P.BATTERY[:3]) + " mm", "owner's Helicox 3S 1500: measure"),
        ("PU tyre grip on tarmac", f"{P.GRIP}", "estimate"),
    ):
        c.estimate(k, val, src)

    for n in (
        "Concept, revision 3: styled after the Goldhofer AST-2 (older generation), from the owner's photo and the "
        "photos in references.md. The shapes show size, look and weight; each piece is designed and printed as its "
        "own component.",
        "Layout as on the AST-2: the cab on the right front corner behind a bumper with a mesh grille guard; a step "
        "plate and the equipment box on the left; the front wheels under arches; a deck that ramps down to two low, "
        "perforated beams; the rear wheels outside the beams under mudguards, with lamp boxes behind them.",
        "Driving: the two rear wheels each have a 12 V worm gearmotor, wired in parallel to one brushed ESC, so they "
        "share the load like a differential. The front wheels steer from one servo. Worm gears don't run back, so the "
        "tug holds still on a slope with the throttle at neutral.",
        "Catching the nose wheels: lower the cup and open the gate. Reverse slowly; the wheels roll up the 3 mm ramp "
        "into the cup until they touch its front. Close the gate behind them, then lift: the cup rises 15 mm and the "
        "nose wheels leave the ground.",
        "The round cup lets the nose wheels turn in place when the aircraft is at an angle to the tug, so the "
        "aircraft's nose steering servo is never forced round.",
        "Towing: forwards, the aircraft follows like a trailer. Pushing back is like reversing a trailer: go slowly "
        "and keep the angle small (under about 60 degrees).",
        "Sliders: Lift raises the arm and cup, Gate swings the gate up (shown with the cup lowered), Steering turns "
        "the front wheels.",
    ):
        c.note(n)

    c.views = {"plan": {"th": 0.0, "ph": math.pi / 2, "label": "Plan"},
               "side": {"th": -math.pi / 2, "ph": 0.0, "label": "Side"},
               "rear": {"th": 0.0, "ph": 0.15, "label": "Open end"},
               "front": {"th": math.pi, "ph": 0.15, "label": "Front"},
               "ref": {"th": -2.25, "ph": 0.45, "label": "As photo 1"},
               "cup": {"th": 2.4, "ph": 0.6, "label": "Cup", "t": [0, 0, 20], "r": 380}}
    c.screenshots = [("viewer_iso", "view=iso"), ("viewer_side", "view=side&ortho=1"),
                     ("viewer_plan", "view=plan&ortho=1"), ("viewer_ref", "view=ref"), ("viewer_rear", "view=rear"),
                     ("viewer_front", "view=front"),
                     ("viewer_cup", "view=cup")]
