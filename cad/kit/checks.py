"""Scripted checks, run on every build.

Each check returns one row or a list of rows:  (check name, result text, status)
with status "PASS", "FAIL", "info" or "n/a". A FAIL anywhere makes the build exit non-zero.

Most of these come from the XRP 737 nacelle project. Clash and clearance checks use mesh
booleans and distances (trimesh + manifold3d), because the CAD kernel's own overlap volumes
were wrong there.
"""
import math

import numpy as np
import trimesh

PASS, FAIL, INFO, NA = "PASS", "FAIL", "info", "n/a"
MESH_SLACK = 0.03          # STL facets sit up to ~0.012 mm off each true surface


def ok(flag):
    return PASS if flag else FAIL


# ---------------------------------------------------------------- the file --
def mesh_file(path):
    """Re-open an exported STL from disk: closed, one shell, no non-manifold edges."""
    m = trimesh.load(path, process=True)
    edges = np.sort(m.edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    bad_edges = int(np.sum(counts != 2))
    shells = len(m.split(only_watertight=False))
    good = m.is_watertight and m.is_winding_consistent and bad_edges == 0 and shells == 1 and m.volume > 0
    txt = f"closed={m.is_watertight}, shells={shells}, non-manifold edges={bad_edges}, {len(m.faces)} triangles"
    return ("Print file is one closed shell", txt, ok(good)), m


# ------------------------------------------------------------------- walls --
def wall_thickness(mesh, rule, n=60000, seed=1):
    """Shoot a ray inwards from many surface points and measure the material it crosses.

    A WALL is where the two faces are parallel (within 5 degrees); the printing rule is about
    those. Where faces meet at an angle the material tapers to an edge (chamfers, trailing
    edges); that is reported separately as info."""
    pts, fid = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = mesh.face_normals[fid]
    loc, ray_i, tri_i = mesh.ray.intersects_location(pts - nrm * 1e-4, -nrm, multiple_hits=False)
    if len(ray_i) == 0:
        return [("Minimum wall thickness", "no rays hit (open mesh?)", FAIL)]
    dist = np.linalg.norm(loc - pts[ray_i], axis=1)
    cos = np.einsum("ij,ij->i", nrm[ray_i], mesh.face_normals[tri_i])
    good = dist > 1e-3
    wall = dist[good & (cos < -0.996)]
    taper = dist[good & (cos >= -0.996) & (cos < -0.5)]
    if len(wall) == 0:
        return [("Minimum wall thickness", "no parallel walls found", NA)]
    thinnest = float(np.percentile(wall, 0.2))
    frac = float(np.mean(wall < rule - MESH_SLACK)) * 100
    rows = [("Minimum wall thickness",
             f"thinnest {thinnest:.2f} mm (rule {rule:.2f}); {frac:.1f} % of walls under the rule",
             ok(thinnest >= rule - MESH_SLACK))]
    thin_taper = float(np.sum(taper < rule - MESH_SLACK)) / max(1, len(dist)) * 100
    if thin_taper > 0.2:
        rows.append(("Edges that taper below the wall rule",
                     f"{thin_taper:.1f} % of the surface (chamfers, sharp edges)", INFO))
    return rows


# --------------------------------------------------------------- print bed --
def fits_bed(mesh, bed):
    """Does the part fit the printer's build volume (any axis-aligned orientation)?"""
    size = np.sort(mesh.extents)
    vol = np.sort(np.asarray(bed, float))
    txt = " x ".join(f"{v:.0f}" for v in mesh.extents) + " mm; bed " + " x ".join(f"{v:.0f}" for v in bed)
    return ("Fits the print bed", txt, ok(bool(np.all(size <= vol))))


def overhangs(mesh, limit_deg=45.0, bed_tol=0.2):
    """Down-facing area steeper than `limit_deg` from vertical that is not on the bed.
    Measured on the part in its print pose. Info only: some overhangs are fine."""
    n = mesh.face_normals
    down = -n[:, 2]
    steep = down > math.cos(math.radians(limit_deg))
    off_bed = mesh.triangles_center[:, 2] > mesh.bounds[0][2] + bed_tol
    area = float(mesh.area_faces[steep & off_bed].sum()) / 100.0
    txt = f"{area:.1f} cm2 face down past {limit_deg:.0f} deg" + ("" if area < 0.05 else " (needs supports, or bridges)")
    return ("Overhangs in the print orientation", txt, INFO)


# ------------------------------------------------------------ clash and gap --
def overlap_volume(a, b):
    """Volume shared by two closed meshes (mesh boolean)."""
    with np.errstate(invalid="ignore", divide="ignore"):     # an empty result has no centre
        i = trimesh.boolean.intersection([a, b], engine="manifold")
        return 0.0 if i is None or len(i.faces) == 0 else abs(float(i.volume))


def no_overlap(label, a, b, tol=1.0):
    v = overlap_volume(a, b)
    return (label, f"overlap {v:.2f} mm3", ok(v < tol))


def min_gap(a, b, n=20000, seed=2):
    """Smallest distance between the surfaces of two meshes (sampled both ways). Zero or
    negative means they touch or overlap; check overlap_volume for that."""
    best = math.inf
    for p, q in ((a, b), (b, a)):
        pts, _ = trimesh.sample.sample_surface(p, n, seed=seed)
        pts = np.vstack([pts, p.vertices])
        _, d, _ = trimesh.proximity.closest_point(q, pts)
        best = min(best, float(d.min()))
    return best


def clearance(label, a, b, want_min, want_max=None):
    g = min_gap(a, b)
    hi = (" or more" if want_max is None else "" if abs(want_max - want_min) < 1e-9 else f" to {want_max:.2f}")
    good = g >= want_min - MESH_SLACK and (want_max is None or g <= want_max + MESH_SLACK)
    return (label, f"{g:.2f} mm (want {want_min:.2f}{hi})", ok(good))


# ------------------------------------------------------------------ values --
def value(label, got, want, tol, unit="mm"):
    return (label, f"{got:.2f} {unit} (want {want:.2f} ± {tol:.2f})", ok(abs(got - want) <= tol))


def at_most(label, got, limit, unit="g"):
    return (label, f"{got:.1f} {unit} (limit {limit:.1f})", ok(got <= limit))


# --------------------------------------------------------- CAD inspection --
def cylinders(part, radius, tol=1e-3):
    """Cylindrical faces of a given radius in a CAD solid (holes, pins), as a list of
    (point on axis, axis direction) numpy pairs."""
    from build123d import GeomType
    out = []
    for f in part.faces():
        if f.geom_type != GeomType.CYLINDER or f.radius is None or abs(f.radius - radius) > tol:
            continue
        ax = f.axis_of_rotation
        if ax is None:
            continue
        out.append((np.array([ax.position.X, ax.position.Y, ax.position.Z]),
                    np.array([ax.direction.X, ax.direction.Y, ax.direction.Z])))
    return out


def tool_access(parts, start, direction, diameter, length=70.0):
    """True if a screwdriver (a cylinder `diameter` wide, `length` long, from `start` along
    `direction`) passes clear of every CAD solid in `parts`."""
    from build123d import Cylinder, Plane
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    centre = np.asarray(start, float) + d * (length / 2)
    cyl = Plane(origin=tuple(centre), z_dir=tuple(d)) * Cylinder(diameter / 2, length)
    for p in parts:
        hit = p & cyl
        if hit is not None and sum(s.volume for s in hit.solids()) >= 0.02:
            return False
    return True
