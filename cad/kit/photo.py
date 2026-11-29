"""Measuring from the owner's photos, and drawing models back onto them.

The brief: parts are designed from the owner's ruler and tape measurements (a caliper only
from 18 Nov 2026) and straight-on photos with a ruler.
These tools turn such photos into millimetres and, just as important, draw the finished
model over the same photo so a match can be judged from evidence, not by eye.
(On the XRP 737 project the owner rejected an outline estimated by eye; the traced one,
checked by overlay, was accepted.)

Flat things (a control surface lying on the table, a door outline, a ruler beside it):
    H = homography(points_mm, points_px)      # 4+ known points: ruler marks, holes, corners
    img, mm_per_px = rectify(photo, H, bounds_mm)   # square-on, to scale
    outline_mm = trace_outline(photo, H, seed_px)   # edge of a light part on a dark table
    draw_outline(photo, H, model_outline_mm, out.jpg)  # evidence picture

3D things (a part photographed at an angle, with points of known position on it):
    cam, err, _ = solve_camera(points_3d, points_px, size, focal_px, start)
    overlay(photo, cam, [("mesh", trimesh, rgb, 3), ("line", polyline3d, rgb, 3)], out.jpg, ...)

Image coordinates are pixels, x right, y down, after EXIF rotation (load with load()).
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def font(size):
    for name in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def load(path):
    """Photo as an RGB PIL image, turned the way the phone meant it (EXIF)."""
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


# ------------------------------------------------------- flat: homography --
def scale_from_ruler(px_a, px_b, mm_between):
    """Pixels per mm from two marks on a ruler lying in the plane of the part."""
    return float(np.linalg.norm(np.subtract(px_a, px_b)) / mm_between)


def homography(src_mm, dst_px):
    """3x3 map from a flat plane in mm to photo pixels, from 4 or more point pairs.
    Normalised DLT, so it is well-conditioned whatever the units."""
    src = np.asarray(src_mm, float)
    dst = np.asarray(dst_px, float)
    if len(src) < 4:
        raise ValueError("need at least 4 points")
    mu, sc = src.mean(0), max(1e-9, float(np.abs(src - src.mean(0)).max()))
    A = []
    for (x, y), (u, v) in zip((src - mu) / sc, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    Hn = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    H = Hn @ np.array([[1 / sc, 0, -mu[0] / sc], [0, 1 / sc, -mu[1] / sc], [0, 0, 1]])
    return H / H[2, 2]


def apply_h(H, pts):
    pts = np.atleast_2d(np.asarray(pts, float))
    q = np.c_[pts, np.ones(len(pts))] @ np.asarray(H).T
    return q[:, :2] / q[:, 2:3]


def h_error_mm(H, src_mm, dst_px):
    """How far each known point lands from where the homography puts it, in mm."""
    back = apply_h(np.linalg.inv(H), dst_px)
    return np.linalg.norm(back - np.asarray(src_mm, float), axis=1)


def rectify(image, H, bounds_mm, px_per_mm=10.0):
    """Square-on, to-scale picture of the plane: bounds_mm = (xmin, ymin, xmax, ymax).
    Returns (PIL image, mm per pixel). Pixel (0, 0) is (xmin, ymax): y up in mm."""
    import cv2
    x0, y0, x1, y1 = bounds_mm
    w, h = int((x1 - x0) * px_per_mm), int((y1 - y0) * px_per_mm)
    # output pixel -> mm -> photo pixel
    to_mm = np.array([[1 / px_per_mm, 0, x0], [0, -1 / px_per_mm, y1], [0, 0, 1]])
    M = np.asarray(H) @ to_mm
    out = cv2.warpPerspective(np.asarray(image), M, (w, h), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR)
    return Image.fromarray(out), 1.0 / px_per_mm


def trace_outline(image, H, seed_px, light_part=True, blur=1.2):
    """Edge of a part against a contrasting background, to sub-pixel accuracy, in mm.
    seed_px: a pixel inside the part. Works best with a light part on a dark table (or
    the reverse with light_part=False). Returns an (n, 2) array of edge points in mm."""
    from scipy import ndimage as ndi
    g = ndi.gaussian_filter(np.asarray(image).astype(float).mean(axis=2), blur)
    if not light_part:
        g = g.max() - g
    sx, sy = int(seed_px[0]), int(seed_px[1])
    r = 60
    win = g[max(0, sy - r):sy + r, max(0, sx - r):sx + r]
    inside = float(np.median(win))
    thr = (inside + np.percentile(g, 10)) / 2
    lab, _ = ndi.label(ndi.binary_opening(g > thr))
    body = ndi.binary_fill_holes(lab == lab[sy, sx])
    ys, xs = np.nonzero(body & ~ndi.binary_erosion(body))
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)[ys, xs] + 1e-9
    step = (thr - g[ys, xs]) / mag
    keep = np.abs(step) < 1.5
    edge_px = np.c_[xs + step * gx[ys, xs] / mag, ys + step * gy[ys, xs] / mag][keep]
    return apply_h(np.linalg.inv(H), edge_px)


def draw_outline(image, H, outlines_mm, out_path, caption, legend=(), pad=60, width=1600):
    """Draw closed outlines given in mm (plane coordinates) onto the photo.
    outlines_mm: list of ((n, 2) array, rgb, line width)."""
    layers = [("px", apply_h(H, np.vstack([o, o[:1]])), col, w) for o, col, w in outlines_mm]
    return _sheet(image.copy(), layers, out_path, caption, legend, pad, width)


# ------------------------------------------------------------ 3D: cameras --
class Camera:
    """Pinhole camera: rotation vector, translation (mm), focal length (px), image size."""

    def __init__(self, rvec, tvec, f, size):
        from scipy.spatial.transform import Rotation
        self.rvec = np.asarray(rvec, float)
        self.R = Rotation.from_rotvec(self.rvec).as_matrix()
        self.t = np.asarray(tvec, float)
        self.f, self.size = float(f), tuple(size)

    def project(self, pts):
        q = np.atleast_2d(np.asarray(pts, float)) @ self.R.T + self.t
        return np.c_[self.f * q[:, 0] / q[:, 2] + self.size[0] / 2,
                     self.f * q[:, 1] / q[:, 2] + self.size[1] / 2]

    def to_dict(self):
        return {"rvec": self.rvec.tolist(), "tvec": self.t.tolist(), "f": self.f, "size": list(self.size)}

    @classmethod
    def from_dict(cls, d):
        return cls(d["rvec"], d["tvec"], d["f"], d["size"])


def solve_camera(points3d, pixels, size, f, start, free_focal=False):
    """Camera pose from points whose 3D position is known and whose pixel is picked on the
    photo. start = (rvec, tvec) first guess. Needs 4+ points, 6+ to trust it.
    Returns (camera, per-point error in px, solver result)."""
    from scipy.optimize import least_squares
    p3, p2 = np.asarray(points3d, float), np.asarray(pixels, float)

    def res(v):
        ff = v[6] if free_focal else f
        return (Camera(v[:3], v[3:6], ff, size).project(p3) - p2).ravel()

    x0 = np.r_[start[0], start[1], [f] if free_focal else []]
    r = least_squares(res, x0, x_scale="jac")
    err = np.sqrt((r.fun.reshape(-1, 2) ** 2).sum(1))
    return Camera(r.x[:3], r.x[3:6], r.x[6] if free_focal else f, size), err, r


def silhouette(mesh, cam, ds=2):
    """Outline(s) of a trimesh seen from the camera, as lists of pixel points."""
    import cv2
    uv = cam.project(mesh.vertices) / ds
    shape = (int(cam.size[1] / ds) + 1, int(cam.size[0] / ds) + 1)
    m = np.zeros(shape, np.uint8)
    for t in np.round(uv[mesh.faces] * 4).astype(np.int32):
        cv2.fillConvexPoly(m, t, 255, lineType=cv2.LINE_8, shift=2)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return [c.reshape(-1, 2) * ds for c in cnts if len(c) > 20]


def overlay(image, cam, layers, out_path, caption, legend=(), pad=80, width=1700):
    """Draw 3D things over the photo the camera was solved on.
    layers: list of (kind, data, rgb, line width):
        "mesh": a trimesh; its outline as this camera sees it is drawn
        "line": an (n, 3) polyline
    legend: list of (rgb, text)."""
    if image.size != tuple(cam.size):
        raise ValueError(f"photo size {image.size} does not match the solved camera {cam.size}")
    px_layers = []
    for kind, data, col, w in layers:
        if kind == "mesh":
            for c in silhouette(data, cam):
                px_layers.append(("px", np.vstack([c, c[:1]]), col, w))
        else:
            px_layers.append(("px", cam.project(data), col, w))
    return _sheet(image.copy(), px_layers, out_path, caption, legend, pad, width)


def _sheet(im, layers, out_path, caption, legend, pad, width):
    d = ImageDraw.Draw(im)
    allpx = []
    for _, px, col, w in layers:
        d.line([tuple(p) for p in px], fill=tuple(col), width=w)
        allpx.append(px)
    allpx = np.vstack(allpx)
    box = (max(0, int(allpx[:, 0].min()) - pad), max(0, int(allpx[:, 1].min()) - pad),
           min(im.width, int(allpx[:, 0].max()) + pad), min(im.height, int(allpx[:, 1].max()) + pad))
    c = im.crop(box)
    c = c.resize((width, max(1, int(c.height * width / c.width))), Image.LANCZOS)
    bar = 46 + 30 * len(legend)
    sheet = Image.new("RGB", (c.width, c.height + bar), "white")
    sheet.paste(c, (0, bar))
    ds = ImageDraw.Draw(sheet)
    ds.text((10, 8), caption, fill="black", font=font(24))
    for i, (col, text) in enumerate(legend):
        y = 44 + 30 * i
        ds.rectangle([12, y + 6, 40, y + 14], fill=tuple(col))
        ds.text((50, y), text, fill="black", font=font(20))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path, quality=88)
    return out_path
