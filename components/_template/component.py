"""<Component name>: <one line on what it is>. Every number comes from params.py.

The worked example is the shared fit test coupon, ../rc-757-build/components/fit test coupon/
component.py. The tools are in cad/kit:
kit.checks (clash, gap, sizes, tool access), kit.guards (safe CAD cuts), kit.photo
(measuring from photos and drawing the model back onto them).
"""
from build123d import Box, Pos, Rot  # noqa: F401

import params as P
from kit import checks, guards  # noqa: F401


def build(c):
    c.frame = "aircraft"          # or leave "local" and describe the axes in c.axes
    c.pair_offset = 0             # aircraft frame: the left copy lands in its true place

    body = Pos(0, 0, P.THICKNESS / 2) * Box(P.LENGTH, P.WIDTH, P.THICKNESS)
    body = guards.one_solid(body, "body")

    m = c.part("body", body, name="Body", mirror=True, orient="flat side down")
    c.check(checks.at_most("Weight, each", c.mass("body"), P.MASS_TARGET_G))

    # c.reference("foam_part", stock_shape, name="Stock foam part (approx.)")
    # c.check(checks.clearance("Gap round the servo", m, servo_mesh, P.CLEARANCE))
    # c.estimate("Chord at the tip", f"{P.WIDTH} mm", "from photo")
    # c.note("How it goes together, one step per note.")
