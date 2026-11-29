"""Still pictures for review (off-screen pyvista), and photo-beside-render sheets.

Ported from the XRP 737 nacelle project. Look at every picture yourself before showing it
to the owner.
"""
import numpy as np


def render(path, objects, direction, up=(0, 0, 1), points=(), size=(1400, 1000), zoom=1.0,
           parallel=True, background="white"):
    """objects: list of dict(mesh=trimesh, color=0xRRGGBB, opacity=1.0, frame=True).
    direction: from the model towards the camera. parallel=True frames the bounding box
    exactly (orthographic), which is what you want for comparing with drawings."""
    import pyvista as pv
    pl = pv.Plotter(off_screen=True, window_size=list(size))
    pl.set_background(background)
    if any(o.get("opacity", 1.0) < 1.0 for o in objects):
        pl.enable_depth_peeling(12)
    lo = hi = None
    for o in objects:
        m = o["mesh"]
        faces = np.hstack([np.full((len(m.faces), 1), 3), m.faces]).astype(np.int64)
        pd = pv.PolyData(np.asarray(m.vertices), faces)
        pl.add_mesh(pd, color="#%06x" % o.get("color", 0x8E9BA7), opacity=o.get("opacity", 1.0),
                    smooth_shading=False, specular=0.1, show_edges=False)
        if o.get("frame", True):
            a, b = m.bounds
            lo = a if lo is None else np.minimum(lo, a)
            hi = b if hi is None else np.maximum(hi, b)
    for p in points:
        pl.add_mesh(pv.Sphere(radius=p.get("r", 0.7), center=tuple(p["at"])), color="#%06x" % p.get("color", 0xD62728))
    centre = (lo + hi) / 2
    dist = float(np.linalg.norm(hi - lo)) * 2.5
    d = np.asarray(direction, float)
    d /= np.linalg.norm(d)
    upv = np.asarray(up, float)
    upv = upv - d * float(np.dot(upv, d))
    upv /= np.linalg.norm(upv)
    right = np.cross(upv, d)
    pl.camera.position = tuple(centre + d * dist)
    pl.camera.focal_point = tuple(centre)
    pl.camera.up = tuple(upv)
    if parallel:
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                            for z in (lo[2], hi[2])]) - centre
        half_up = np.abs(corners @ upv).max()
        half_right = np.abs(corners @ right).max()
        pl.enable_parallel_projection()
        pl.camera.parallel_scale = max(half_up, half_right * size[1] / size[0]) * 1.12 / zoom
        pl.camera.clipping_range = (1.0, dist * 3)
    else:
        pl.reset_camera()
        pl.camera.zoom(zoom)
    pl.screenshot(path)
    pl.close()


def side_by_side(out, photo, render_png, caption_left, caption_right, height=900, crop=None):
    """Reference photo next to a render, for judging by eye. crop = fractions (l, t, r, b)."""
    from PIL import Image, ImageDraw, ImageOps
    from .photo import font
    a = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    if crop:
        w, h = a.size
        a = a.crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
    b = Image.open(render_png).convert("RGB")
    a = a.resize((int(a.width * height / a.height), height), Image.LANCZOS)
    b = b.resize((int(b.width * height / b.height), height), Image.LANCZOS)
    bar = 44
    sheet = Image.new("RGB", (a.width + b.width + 12, height + bar), "white")
    sheet.paste(a, (0, bar))
    sheet.paste(b, (a.width + 12, bar))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), caption_left, fill="black", font=font(24))
    d.text((a.width + 22, 8), caption_right, fill="black", font=font(24))
    sheet.save(out, quality=90)
