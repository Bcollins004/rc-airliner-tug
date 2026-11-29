"""Data files for the 3D viewer (docs/viewer.html), screenshots of it, and a single-file copy.

The viewer is a fixed page. The build only writes data next to it:

    docs/viewer/components.js       the component list (from every components/*/component.toml)
    docs/viewer/data/<id>.js        one file per modelled component: meshes, checks, print spec

The page loads a component's data file when you pick it, so rebuilding one component never
touches the others. Everything works offline by double-clicking the page.

Meshes are stored as indexed triangles: int16 positions, each mesh with its own origin and
step (at most 0.02 mm), so whole-aircraft coordinates fit as well as small parts.
"""
import base64
import json
import os
import re
import subprocess
from urllib.parse import quote

import numpy as np
import trimesh

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCS = os.path.join(ROOT, "docs")
VIEWER_HTML = os.path.join(DOCS, "viewer.html")
VIEWER_DIR = os.path.join(DOCS, "viewer")
DATA_DIR = os.path.join(VIEWER_DIR, "data")

MIN_STEP = 0.02


def pack(mesh, max_faces=None):
    """trimesh -> {"o": origin, "s": step, "v": b64 int16, "f": b64 uint16/32, "i32", "faces"}"""
    m = mesh.copy()
    m.merge_vertices()
    if max_faces and len(m.faces) > max_faces:
        m = decimate(m, max_faces)
    lo, hi = m.bounds
    o = (lo + hi) / 2
    step = max(MIN_STEP, float(np.max(hi - lo)) / 2 / 32000)
    q = np.round((np.asarray(m.vertices) - o) / step)
    f = np.asarray(m.faces)
    i32 = len(m.vertices) > 65535
    return {"o": [round(float(x), 4) for x in o], "s": step,
            "v": base64.b64encode(q.astype("<i2").tobytes()).decode("ascii"),
            "f": base64.b64encode(f.astype("<u4" if i32 else "<u2").tobytes()).decode("ascii"),
            "i32": bool(i32), "faces": int(len(f))}


def decimate(mesh, target):
    """Quadric decimation through VTK (pyvista), keeping sharp edges. Viewer only."""
    import pyvista as pv
    faces = np.hstack([np.full((len(mesh.faces), 1), 3), mesh.faces]).astype(np.int64)
    pd = pv.PolyData(np.asarray(mesh.vertices), faces)
    red = 1.0 - target / len(mesh.faces)
    out = pd.decimate_pro(red, preserve_topology=True, feature_angle=35.0, splitting=False)
    f = out.faces.reshape(-1, 4)[:, 1:]
    return trimesh.Trimesh(np.asarray(out.points), f, process=True)


def _js(var, key, obj):
    blob = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    if key is None:
        return f"window.{var} = {blob};\n"
    return (f"window.{var} = window.{var} || {{}};\n"
            f"window.{var}[{json.dumps(key)}] = {blob};\n")


def write_component_data(cid, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, cid + ".js")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Written by cad/build.py. Do not edit.\n" + _js("WR_DATA", cid, data))
    return path


def write_manifest(manifest):
    os.makedirs(VIEWER_DIR, exist_ok=True)
    path = os.path.join(VIEWER_DIR, "components.js")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Written by cad/build.py from each component folder's component.toml. Do not edit.\n"
                + _js("WR_MANIFEST", None, manifest))
    return path


def prune_data(keep_ids):
    """Remove viewer data of components that no longer exist (deleted or renamed folders)."""
    gone = []
    if os.path.isdir(DATA_DIR):
        for name in os.listdir(DATA_DIR):
            if name.startswith("."):
                continue            # .gitkeep: keeps the folder so Print Centre reads the shared layout
            cid = name.split(".")[0]
            if cid not in keep_ids:
                os.remove(os.path.join(DATA_DIR, name))
                gone.append(name)
    return gone


def bundle(out_path):
    """One self-contained HTML file (page + three.js + every data file) for sending to
    someone. Not kept in git."""
    html = open(VIEWER_HTML, encoding="utf-8").read()

    def inline(match):
        src = os.path.join(DOCS, match.group(1).replace("/", os.sep))
        code = open(src, encoding="utf-8").read().replace("</script>", "<\\/script>")
        return "<script>" + code + "</script>"

    html = re.sub(r'<script src="([^"]+)"></script>', inline, html)
    extra = []
    if os.path.isdir(DATA_DIR):
        for name in sorted(os.listdir(DATA_DIR)):
            if name.endswith(".js"):
                code = open(os.path.join(DATA_DIR, name), encoding="utf-8").read()
                extra.append("<script>" + code.replace("</script>", "<\\/script>") + "</script>")
    html = html.replace("<!--__BUNDLED_DATA__-->", "\n".join(extra))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return os.path.getsize(out_path)


def browser():
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(p):
            return p
    return None


def screenshot(png_path, state="", size=(1600, 1000), wait_ms=8000, html_path=VIEWER_HTML):
    """Headless Chrome/Edge picture of the viewer in a given state, e.g.
    state="c=fit-test-coupon&view=iso&explode=60". Returns True on success."""
    exe = browser()
    if exe is None:
        return False
    url = "file:///" + quote(os.path.abspath(html_path).replace("\\", "/")) + ("#" + state if state else "")
    if os.path.exists(png_path):
        os.remove(png_path)
    os.makedirs(os.path.dirname(png_path), exist_ok=True)
    subprocess.run([exe, "--headless=new", "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                    "--hide-scrollbars", f"--window-size={size[0]},{size[1]}",
                    f"--virtual-time-budget={wait_ms}", f"--screenshot={os.path.abspath(png_path)}", url],
                   capture_output=True, timeout=180)
    return os.path.exists(png_path)
