"""Thin-walled printed parts built as meshes with manifold3d (robust booleans), for shapes the
B-rep kernel handles badly: lofted 0.45 mm skins with dozens of ribs, sleeves and vents
(the printed-construction rules: every wall drawn at its printed thickness, the inside empty).

Everything is a manifold3d.Manifold until it is handed to the kit as a trimesh (to_trimesh),
which Build.part accepts and exports as STL only (Chalawan takes STL only).

    from kit import meshcad as MC
    outer = MC.loft([ring0, ring1, ...])           # rings: (n, 3) arrays, same n, same winding
    skin = outer - MC.loft(inner_rings)
    part = MC.to_trimesh(skin + ribs - holes)
"""
import math

import manifold3d as mf
import numpy as np
import trimesh


# ------------------------------------------------------------------ conversion --
def from_arrays(V, F):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(F, np.uint32)))


def to_trimesh(m, tol=0.002):
    """manifold3d.Manifold -> trimesh.Trimesh. Edges shorter than `tol` mm (slivers left by the
    booleans) are collapsed first by manifold3d itself, which keeps the mesh manifold; trimesh's own
    vertex merging is NOT used (it can pinch such slivers into non-manifold edges)."""
    if tol:
        m = m.simplify(tol)
    mesh = m.to_mesh()
    V = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    F = np.asarray(mesh.tri_verts).astype(np.int64)
    t = trimesh.Trimesh(V, F, process=False)
    t.remove_unreferenced_vertices()
    return t


def from_trimesh(t):
    return from_arrays(t.vertices, t.faces)


def check(m, what):
    """Raise unless the manifold is valid and not empty (manifold3d reports failures quietly)."""
    if m.status() != mf.Error.NoError:
        raise RuntimeError(f"{what}: manifold3d error {m.status()}")
    if m.is_empty():
        raise RuntimeError(f"{what}: empty result")
    return m


def bodies(m):
    return len(m.decompose())


# ------------------------------------------------------------------ 2D sections --
def signed_area(poly):
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def ccw(poly):
    poly = np.asarray(poly, float)
    return poly if signed_area(poly) > 0 else poly[::-1]


def offset(poly, d, join="miter"):
    """Offset a simple closed 2D polygon by d (negative = inwards). Returns the largest resulting
    polygon (CCW), or None if it vanishes. Clipper2 via manifold3d: robust at sharp trailing edges."""
    jt = {"miter": mf.JoinType.Miter, "round": mf.JoinType.Round, "square": mf.JoinType.Square}[join]
    cs = mf.CrossSection([ccw(poly)]).offset(d, jt, 2.0)
    polys = [np.asarray(p, float) for p in cs.to_polygons()]
    polys = [p for p in polys if len(p) >= 3 and signed_area(p) > 1e-6]
    if not polys:
        return None
    return ccw(max(polys, key=signed_area))


def resample(poly, n, anchor):
    """Resample a closed CCW polygon to n points evenly by arc length, starting at the point of
    the polygon nearest `anchor` (keeps the rings of a loft in step)."""
    p = np.asarray(poly, float)
    # start at the nearest point on any edge (not just a vertex), for a smooth loft
    a = np.asarray(anchor, float)
    q = np.roll(p, -1, axis=0)
    e = q - p
    t = np.clip(np.einsum("ij,ij->i", a - p, e) / np.maximum(np.einsum("ij,ij->i", e, e), 1e-12), 0, 1)
    proj = p + e * t[:, None]
    k = int(np.argmin(np.linalg.norm(proj - a, axis=1)))
    start = proj[k]
    loop = np.vstack([start, p[k + 1:], p[: k + 1], start])
    seg = np.linalg.norm(np.diff(loop, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    L = s[-1]
    u = np.linspace(0, L, n, endpoint=False)
    x = np.interp(u, s, loop[:, 0])
    y = np.interp(u, s, loop[:, 1])
    return np.column_stack([x, y])


# ------------------------------------------------------------------ solids --
def loft(rings):
    """Closed manifold through rings (each (n, 3), same n, same winding as seen along the loft
    direction). The end caps are triangulated with manifold3d.triangulate (fine for concave
    sections such as a cusped airfoil)."""
    rings = [np.asarray(r, float) for r in rings]
    n = len(rings[0])
    if any(len(r) != n for r in rings):
        raise ValueError("loft: rings must have the same number of points")
    V = np.vstack(rings)
    F = []
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        i = np.arange(n)
        j = (i + 1) % n
        F.append(np.column_stack([a + i, a + j, b + j]))
        F.append(np.column_stack([a + i, b + j, b + i]))
    F = np.vstack(F)
    # side faces must face away from the loft's axis: test the face with the largest area
    c0 = rings[0].mean(0)
    tri = V[F[0]]
    nrm = np.cross(tri[1] - tri[0], tri[2] - tri[0])
    if np.dot(nrm, tri.mean(0) - c0 - np.dot(tri.mean(0) - c0, _unit(rings[1].mean(0) - c0)) * _unit(rings[1].mean(0) - c0)) < 0:
        F = F[:, ::-1]
    caps = []
    for k, nb in ((0, 1), (len(rings) - 1, len(rings) - 2)):
        r = rings[k]
        c = r.mean(0)
        out = _unit(c - rings[nb].mean(0))          # the cap faces away from its neighbour ring
        _, _, vt = np.linalg.svd(r - c)
        u, v = vt[0], vt[1]
        p2 = np.column_stack([(r - c) @ u, (r - c) @ v])
        if signed_area(p2) < 0:
            tris = np.asarray(mf.triangulate([p2[::-1]]), np.int64)
            tris = (n - 1) - tris
        else:
            tris = np.asarray(mf.triangulate([p2]), np.int64)
        t0 = r[tris[0]]
        if np.dot(np.cross(t0[1] - t0[0], t0[2] - t0[0]), out) < 0:
            tris = tris[:, ::-1]
        caps.append(tris + k * n)
    F = np.vstack([F] + caps)
    m = from_arrays(V, F)
    if m.status() != mf.Error.NoError:
        raise RuntimeError(f"loft: manifold3d error {m.status()}")
    if m.volume() <= 0:
        raise RuntimeError("loft: non-positive volume")
    return m


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _frame(d):
    """3x3 rotation taking +z to the unit vector d."""
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(z, d)
    s, c = np.linalg.norm(v), float(np.dot(z, d))
    if s < 1e-12:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx * ((1 - c) / s ** 2)


def place(m, R, t):
    """Apply rotation R (3x3) then translation t."""
    M = np.hstack([np.asarray(R, float), np.asarray(t, float).reshape(3, 1)])
    return m.transform(M)


def cylinder(p0, p1, r, segments=40):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = float(np.linalg.norm(p1 - p0))
    c = mf.Manifold.cylinder(L, r, r, segments)
    return place(c, _frame(p1 - p0), p0)


def cone(p0, p1, r0, r1, segments=40):
    """A truncated cone from p0 (radius r0) to p1 (radius r1)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = float(np.linalg.norm(p1 - p0))
    c = mf.Manifold.cylinder(L, r0, r1, segments)
    return place(c, _frame(p1 - p0), p0)


def tube(p0, p1, r_out, r_in, segments=40):
    return cylinder(p0, p1, r_out, segments) - cylinder(_ext(p0, p1, -0.5), _ext(p1, p0, -0.5), r_in, segments)


def _ext(p, q, d):
    """Point p moved d further away from q (negative d moves it beyond p, away from q)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    u = (p - q) / np.linalg.norm(p - q)
    return p - u * d


def slab(origin, u, v, w, size_u, size_v, size_w):
    """A box centred on `origin` with edges along the unit vectors u, v, w (right-handed) and
    lengths size_u, size_v, size_w."""
    u, v, w = (np.asarray(a, float) / np.linalg.norm(a) for a in (u, v, w))
    b = mf.Manifold.cube((size_u, size_v, size_w), True)
    return place(b, np.column_stack([u, v, w]), origin)


def halfspace_box(axis, lo, hi, big=5000.0):
    """A huge box limited to lo <= coordinate[axis] <= hi."""
    size = [big, big, big]
    size[axis] = hi - lo
    centre = [0.0, 0.0, 0.0]
    centre[axis] = (lo + hi) / 2
    return mf.Manifold.cube(size, True).translate(centre)


def union(items):
    items = [m for m in items if m is not None and not m.is_empty()]
    if not items:
        return mf.Manifold()
    return mf.Manifold.batch_boolean(items, mf.OpType.Add)


# ------------------------------------------------------------------ poses --
def rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
