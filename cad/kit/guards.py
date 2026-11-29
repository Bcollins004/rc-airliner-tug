"""Loud guards around the CAD kernel.

On the XRP 737 nacelle project the kernel (OpenCascade, under build123d) failed SILENTLY:
  * a loft whose outline had a 4e-8 mm gap came out invalid, and cutting it away then did
    nothing, so a whole cavity stayed solid;
  * cutting a round duct out of a lofted body along shared or tangent surfaces removed about
    1 % of what it should, with only an "Unable to clean" warning;
  * the kernel's own intersection volume said two halves did not overlap when they did by
    96 mm3 (a mesh boolean found it).

So: check every risky operation and raise instead of carrying on. Never let a cutting tool
share a face with the body it cuts (let it poke through by 0.5 mm or more), snap outline
pieces end to start, and confirm clashes with mesh booleans (kit.checks), not the kernel.
"""


class CADError(RuntimeError):
    pass


def valid(shape, what="shape"):
    """Raise unless the shape is valid in the kernel's own opinion."""
    if shape is None or not shape.is_valid:
        raise CADError(f"{what}: the CAD kernel made an invalid shape")
    return shape


def mesh_part(mesh, what="part"):
    """Raise unless a mesh part (kit.meshcad) is one closed, consistently wound shell with volume."""
    if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
        raise CADError(f"{what}: the mesh is not one closed shell with volume")
    n = len(mesh.split(only_watertight=False))
    if n != 1:
        raise CADError(f"{what}: expected one body, got {n}")
    return mesh


def one_solid(shape, what="part"):
    """Raise unless the shape is exactly one solid (a print part must be one piece)."""
    n = len(shape.solids())
    if n != 1:
        raise CADError(f"{what}: expected one solid, got {n}")
    return shape


def precise_volume(shape, eps=1e-7):
    """Volume by adaptive integration. The quick .volume can be off by about 1e-4 of the
    whole (8 mm3 on a big lofted nacelle half), which swamps a small hole."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    if shape is None:
        return 0.0
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape.wrapped, p, eps, False, False)
    return p.Mass()


def _local_box(tool, grow=1.0):
    from build123d import Box, Pos
    bb = tool.bounding_box()
    c = ((bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2, (bb.min.Z + bb.max.Z) / 2)
    return Pos(*c) * Box(bb.size.X + 2 * grow, bb.size.Y + 2 * grow, bb.size.Z + 2 * grow)


def checked_cut(base, tool, what="cut", expect=None, min_fraction=0.98, local=False):
    """base - tool, and make sure the cut really happened.

    `expect` is the volume the cut should remove (mm3). Leave it None when the tool sits
    wholly inside the base; then the tool's own volume is expected. If the tool pokes out
    of the base on purpose, pass the inside volume yourself.

    local=True measures what was removed only inside a box round the tool, with precise
    volumes. Use it for small cuts in big curved bodies (see precise_volume)."""
    valid(base, what + " (body)")
    valid(tool, what + " (tool)")
    out = base - tool
    valid(out, what + " (result)")
    if local:
        box = _local_box(tool)
        removed = precise_volume(base & box) - precise_volume(out & box)
        if expect is None:
            expect = precise_volume(tool)
        elif expect == "auto":
            expect = precise_volume(base & tool)
    else:
        removed = base.volume - out.volume
    want = tool.volume if expect is None else expect
    if removed < min_fraction * want:
        raise CADError(f"{what}: removed {removed:.2f} mm3, expected about {want:.2f} mm3 "
                       f"(the kernel probably failed silently; move the tool off shared faces)")
    return out


def checked_fuse(a, b, what="fuse"):
    """a + b, valid, and not smaller than the bigger of the two."""
    out = valid(a, what) + valid(b, what)
    valid(out, what + " (result)")
    if out.volume < max(a.volume, b.volume) - 1e-6:
        raise CADError(f"{what}: the result is smaller than one of its inputs")
    return out
