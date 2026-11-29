"""
Builds the printed parts and refreshes the 3D viewer.

From PowerShell in the project folder:

    & "$env:LOCALAPPDATA\\windrider-venv\\Scripts\\python.exe" cad\\build.py

    cad\\build.py                     every component that has a component.py, then the viewer
    cad\\build.py nacelles "nose gear"    only these (folder names or ids)
    cad\\build.py --viewer            only refresh the viewer's component list
                                      (after editing a component.toml; takes a second)
    cad\\build.py --list              list the components and where each one stands
    cad\\build.py --bundle            also write docs\\viewer_single_file.html, one file to send
    --no-pictures                     skip the viewer screenshots (faster)

Each component builds in its own Python process, so a slow or broken one cannot spoil the
others. The command exits non-zero if any check FAILs.
"""
import importlib
import os
import subprocess
import sys
import time
import traceback

CAD = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(CAD)
sys.path.insert(0, CAD)

from kit import component as K  # noqa: E402
from kit import viewer as V  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def build_one(folder, pictures):
    """Runs inside the child process."""
    sys.path.insert(0, folder)
    params = importlib.import_module("params") if os.path.exists(os.path.join(folder, "params.py")) else None
    comp = importlib.import_module("component")
    c = K.Build(folder, params, pictures)
    print(f"Building {c.meta['name']} ...", flush=True)
    comp.build(c)
    ok = c.finish()
    V.write_manifest(K.manifest())
    w = max([len(r[1]) for r in c.rows] + [10])
    section = None
    for s, a, b, st in c.rows:
        if s != section:
            print(f"\n  {s}")
            section = s
        print(f"    [{st:4s}] {a:<{w}}  {b}")
    if pictures:
        for name, state in (c.screenshots or c.default_screenshots()):
            png = os.path.join(c.render_dir, name + ".png")
            if V.screenshot(png, f"c={c.id}&{state}"):
                print(f"  picture: {os.path.relpath(png, ROOT)}")
            else:
                print("  (no Chrome or Edge found: viewer pictures skipped)")
                break
    return ok


def main(argv):
    if "--one" in argv:
        folder = argv[argv.index("--one") + 1]
        try:
            return 0 if build_one(folder, "--no-pictures" not in argv) else 1
        except Exception:
            traceback.print_exc()
            return 2

    folders = K.find_components()
    metas = {f: K.load_meta(f) for f in folders}

    if "--list" in argv:
        for f, m in metas.items():
            code = "code" if m["has_code"] else "    "
            print(f"  {m['id']:<22} {m['category']:<16} {m['status']:<12} {code}  {m['folder']}")
        return 0

    if "--viewer" not in argv:
        names = [a for a in argv if not a.startswith("--")]
        if names:
            pick = []
            for n in names:
                hit = [f for f, m in metas.items() if n in (m["id"], os.path.basename(f), m["name"])]
                if not hit:
                    print(f"No component called {n!r}. Try --list.")
                    return 2
                pick += hit
        else:
            pick = [f for f, m in metas.items() if m["has_code"]]
        results = []
        for f in pick:
            m = metas[f]
            if not m["has_code"]:
                print(f"\n{m['name']}: no component.py yet, nothing to build.")
                continue
            t0 = time.time()
            cmd = [sys.executable, "-u", os.path.abspath(__file__), "--one", f] + \
                  (["--no-pictures"] if "--no-pictures" in argv else [])
            env = dict(os.environ, PYTHONIOENCODING="utf-8")
            code = subprocess.call(cmd, cwd=ROOT, env=env)
            results.append((m["name"], code, time.time() - t0))

    for name in V.prune_data({m["id"] for m in metas.values()}):
        print(f"Removed old viewer data: {name}")
    V.write_manifest(K.manifest())
    print(f"\nViewer list refreshed: {os.path.relpath(os.path.join(V.VIEWER_DIR, 'components.js'), ROOT)}")
    if "--bundle" in argv:
        out = os.path.join(ROOT, "docs", "viewer_single_file.html")
        print(f"Single-file viewer: {os.path.relpath(out, ROOT)} ({V.bundle(out) / 1e6:.1f} MB)")

    if "--viewer" in argv:
        return 0
    if not results:
        print("Nothing was built.")
        return 0
    print("\nSummary")
    worst = 0
    for name, code, secs in results:
        txt = {0: "all checks pass", 1: "SOME CHECKS FAIL", 2: "BUILD ERROR (see above)"}.get(code, f"exit {code}")
        print(f"  {name:<28} {txt:<26} {secs:5.0f} s")
        worst = max(worst, code)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
