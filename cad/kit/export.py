"""Turning CAD solids into print files and meshes.

Carried over from the XRP 737 nacelle project, where these settings were proven:
  * the STL is meshed to an absolute sag (mm), not the CAD library's default, which treats
    its tolerance as a fraction of the part size and leaves visible flats on big parts;
  * the written STL is welded at float32 precision and re-opened from disk before it is
    checked, so the checks test the file the print service will actually receive.
"""
import os
import tempfile

import numpy as np
import trimesh
from build123d import Location, Plane, export_step, mirror


def write_stl(part, path, sag=0.012, angle=0.14):
    """Write a binary STL whose facets stay within `sag` mm of the true surface."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    from OCP.StlAPI import StlAPI_Writer
    BRepTools.Clean_s(part.wrapped)
    BRepMesh_IncrementalMesh(part.wrapped, sag, False, angle, True)
    writer = StlAPI_Writer()
    writer.ASCIIMode = False
    if not writer.Write(part.wrapped, path):
        raise RuntimeError(f"STL writer failed for {path}")


def clean_stl(path):
    """Weld vertices at float32 precision, drop collapsed faces, fix normals, rewrite."""
    m = trimesh.load(path, process=False)
    v = m.vertices.astype(np.float32).astype(np.float64)
    m = trimesh.Trimesh(vertices=v, faces=m.faces, process=False)
    m.merge_vertices(digits_vertex=5)
    f = m.faces
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    m.update_faces(ok & m.nondegenerate_faces(height=1e-9))
    m.remove_unreferenced_vertices()
    m.fix_normals()
    m.export(path)
    return m


def to_mesh(part, sag=0.04, angle=0.2):
    """CAD solid -> trimesh (for checks and the viewer). Coarser than the print STL."""
    if isinstance(part, trimesh.Trimesh):
        return part
    fd, tmp = tempfile.mkstemp(suffix=".stl")
    os.close(fd)
    try:
        write_stl(part, tmp, sag=sag, angle=angle)
        return trimesh.load(tmp, process=True)
    finally:
        os.remove(tmp)


def mirror_y(part):
    """Left-hand copy of a right-hand part (mirror across the X-Z plane, y -> -y)."""
    if isinstance(part, trimesh.Trimesh):
        m = part.copy()
        m.apply_transform(np.diag([1.0, -1.0, 1.0, 1.0]))
        m.invert()
        return m
    return mirror(part, about=Plane.XZ)


def to_print_pose(part, rotation=None):
    """Turn the part to how it sits on the print bed and put it there: lowest point on
    z = 0, centred on x and y. `rotation` is a build123d Rot (or Location), or None; for a
    mesh part (trimesh) a 3x3 rotation matrix, or None."""
    if isinstance(part, trimesh.Trimesh):
        m = part.copy()
        if rotation is not None:
            T = np.eye(4)
            T[:3, :3] = np.asarray(rotation, float)
            m.apply_transform(T)
        lo, hi = m.bounds
        m.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
        return m
    p = part if rotation is None else rotation * part
    bb = p.bounding_box()
    return Location((-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z)) * p


def export_part(part, out_dir, name):
    """STEP (send this one) and a cleaned STL. Returns (step_path, stl_path). A mesh part
    (trimesh) is exported as STL only: (None, stl_path)."""
    os.makedirs(out_dir, exist_ok=True)
    if isinstance(part, trimesh.Trimesh):
        stl = os.path.join(out_dir, name + ".stl")
        part.export(stl)
        clean_stl(stl)
        return None, stl
    step = os.path.join(out_dir, name + ".step")
    stl = os.path.join(out_dir, name + ".stl")
    if not export_step(part, step):
        raise RuntimeError(f"STEP export failed for {name}")
    write_stl(part, stl)
    clean_stl(stl)
    return step, stl
