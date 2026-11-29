"""Components, and the build context each component's build(c) function receives.

A component is a folder in components/ with a component.toml. Once it is being designed it
also has params.py (every dimension) and component.py, which defines:

    def build(c):                       # c is a Build, below
        plate = ...                     # build123d solids, made from params.py values
        c.part("plate", plate, name="Base plate", orient="flat side down")
        c.check(checks.no_overlap("Peg against plate", m1, m2))

Build exports every printed part (STEP + STL, laid on the bed in its print pose), runs the
standard checks on each, works out weights, and on finish() writes:

    components/<name>/output/*.step, *.stl     print files
    components/<name>/check_report.md          every check, PASS / FAIL
    components/<name>/print_spec.md            the sheet that goes to the print service
    docs/viewer/data/<id>.js                   what the viewer shows
"""
import datetime
import glob
import json
import os
import re
import tomllib

import numpy as np

from . import checks as C
from . import export as X
from . import guards
from . import materials as M
from . import report as R
from . import viewer as V

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COMPONENTS = os.path.join(ROOT, "components")

STATUSES = ("not-started", "measuring", "design", "review", "test-print", "approved", "fitted")
CATEGORY_ORDER = ("Reference", "Fuselage", "Wings", "Tail", "Motor mast", "Flight controls", "Landing gear",
                  "Structure", "Electronics", "Test prints")

# Chalawan3D (Bangkok): Bambu Lab H2S / P1S / A2L. The order form offers only layers 0.08 / 0.16 /
# 0.24 mm and infill 10 / 25 / 50 / 80 %; walls go in the order notes. Largest part 340 x 320 x 340
# (owner, 24 Nov 2026), designed to 320 x 300 x 320 for margin. Everything printed is ASA.
DEFAULT_PRINT = dict(
    process="FDM",            # FDM, SLS, MJF or SLA
    material="ASA",           # see cad/kit/materials.py
    colour="white or light grey (it will be primed and painted)",
    nozzle=0.4,
    layer_height=0.16,        # the shop's default
    line_width=0.42,          # Bambu default for a 0.4 nozzle
    walls=2,                  # Bambu default wall loops; anything else goes in the order notes
    top_bottom=4,             # solid layers top and bottom
    infill=10,                # percent: the shop's lightest
    pattern="gyroid",
    supports="none",
    bed=(320, 300, 320),      # shop maximum 340 x 320 x 340, less margin  [D]
    min_wall=None,            # None = two perimeters (2 x line_width)
    notes=[],
)

PRINT_COLOUR = 0x8E9BA7       # slate: the default for printed parts in the viewer
PALETTE = (0x8E9BA7, 0xC49A62, 0x7FA88A, 0xB07FA0, 0x6F94C0, 0xC9B458)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def load_meta(folder):
    with open(os.path.join(folder, "component.toml"), "rb") as f:
        meta = tomllib.load(f)
    base = os.path.basename(os.path.normpath(folder))
    meta.setdefault("name", base.capitalize())
    meta["id"] = meta.get("id") or slug(base)
    meta["folder"] = os.path.relpath(folder, ROOT).replace("\\", "/")
    meta.setdefault("category", "Other")
    meta.setdefault("status", "not-started")
    meta.setdefault("revision", 0)
    meta.setdefault("order", 50)
    for k in ("summary", "material"):
        meta.setdefault(k, "")
    for k in ("needs_first", "questions", "decisions"):
        meta.setdefault(k, [])
    if meta["status"] not in STATUSES:
        raise ValueError(f"{meta['folder']}/component.toml: status {meta['status']!r} must be one of {STATUSES}")
    meta["has_code"] = os.path.exists(os.path.join(folder, "component.py"))
    return meta


def find_components():
    """Every components/<folder>/component.toml, skipping folders that start with _ or ."""
    out = []
    for d in sorted(os.listdir(COMPONENTS)):
        p = os.path.join(COMPONENTS, d)
        if d[0] in "_." or not os.path.isfile(os.path.join(p, "component.toml")):
            continue
        out.append(p)
    return out


def manifest():
    comps = []
    for folder in find_components():
        m = load_meta(folder)
        summ = os.path.join(V.DATA_DIR, m["id"] + ".summary.json")
        has_data = os.path.exists(os.path.join(V.DATA_DIR, m["id"] + ".js"))
        built = json.load(open(summ, encoding="utf-8")) if has_data and os.path.exists(summ) else None
        comps.append({k: m[k] for k in ("id", "name", "category", "order", "status", "revision", "summary",
                                        "material", "needs_first", "questions", "decisions", "folder")}
                     | {"model": has_data, "built": built})
    cats = [c for c in CATEGORY_ORDER if any(x["category"] == c for x in comps)]
    cats += sorted({x["category"] for x in comps} - set(cats))
    comps.sort(key=lambda x: (cats.index(x["category"]), x["order"], x["name"]))
    return {"project": "RC Airliner Tug", "categories": cats, "statuses": list(STATUSES),
            "generated": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "components": comps}


def hexcol(c):
    return c if isinstance(c, str) else "#%06x" % c


def _is_mesh(shape):
    import trimesh
    return isinstance(shape, trimesh.Trimesh)


def hinge(label, at, axis, lo=-25.0, hi=25.0, pair="same"):
    """A hinge for the viewer: parts given the same `label` turn together about the line
    through `at` (mm, model frame) along `axis`, between `lo` and `hi` degrees. Positive
    turns right-handed about `axis` (point the right thumb along it; the fingers curl the
    positive way). For mirrored pairs, pair="same" moves the left copy as the mirror image
    (elevators, flaps) and pair="opposite" moves it the other way (ailerons).
    Pass the result as hinge= to Build.part or Build.hardware."""
    if pair not in ("same", "opposite"):
        raise ValueError("hinge pair must be 'same' or 'opposite'")
    return {"label": label, "o": [float(v) for v in at], "d": [float(v) for v in axis],
            "min": float(lo), "max": float(hi), "pair": pair}


def _hinge(h):
    if h is None:
        return None
    if not {"label", "o", "d", "min", "max", "pair"} <= set(h):
        raise ValueError("hinge must come from kit.component.hinge()")
    return h


class Build:
    def __init__(self, folder, params=None, pictures=True):
        self.folder = folder
        self.meta = load_meta(folder)
        self.id = self.meta["id"]
        self.P = params
        self.spec = dict(DEFAULT_PRINT, **(getattr(params, "PRINT", None) or {}))
        if self.spec["min_wall"] is None:
            self.spec["min_wall"] = 2 * self.spec["line_width"]
        self.out_dir = os.path.join(folder, "output")
        self.render_dir = os.path.join(folder, "renders")
        self.pictures = pictures
        self.when = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.objects, self.printed, self.rows = [], [], []
        self.points, self.labels, self.notes, self.estimates, self.tables = [], [], [], [], []
        self.variant_list, self.default_variant = [], None
        self.pair_offset = "auto"   # mm the right-hand copy sits out from y = 0; 0 for aircraft frame
        self.frame = "local"        # "aircraft" once a component is modelled in aircraft coordinates
        self.axes = {"x": "aft", "y": "outboard on the right-hand part", "z": "up"}
        self.views = None
        self.summary = self.meta["summary"]
        self.screenshots = None     # list of (file name, viewer state); None = automatic
        self.notes_title = "How it goes together"
        # stale print files from an earlier build (renamed parts) must not linger
        for f in glob.glob(os.path.join(self.out_dir, "*.st[le]*")):
            os.remove(f)

    # ------------------------------------------------------------ declaring --
    def variants(self, items, default=None):
        """items: [(id, label), ...]. Parts with variant=None show in every variant."""
        self.variant_list = [{"id": i, "label": l} for i, l in items]
        self.default_variant = default or items[0][0]

    def _viewer_obj(self, key, shape, name, kind, colour, opacity, mirror, variant, explode, max_faces, info=None,
                    sag=0.05, hinge=None):
        mesh = X.to_mesh(shape, sag=sag)
        self.objects.append({"key": key, "name": name, "kind": kind, "colour": hexcol(colour),
                             "opacity": opacity, "mirror": bool(mirror),
                             "variants": None if variant is None else ([variant] if isinstance(variant, str) else list(variant)),
                             "explode": [float(v) for v in explode], "_mesh": mesh, "_max": max_faces,
                             "info": info or {}, "hinge": _hinge(hinge)})
        return mesh

    def part(self, key, solid, name, colour=None, qty=1, mirror=False, variant=None, explode=(0, 0, 0),
             pose=None, orient="", spec=None, note="", wall_rule=None, max_faces=120000, hinge=None):
        """A printed part. `solid` is a build123d solid in the component's model frame (right-hand
        part if mirror=True; the left is made by mirroring). `pose` is a build123d Rot that turns
        it to its print orientation. `hinge` makes it movable in the viewer (see hinge() below).
        Returns the model-frame mesh, for clash and gap checks."""
        is_mesh = _is_mesh(solid)
        if is_mesh:
            guards.mesh_part(solid, name)
        else:
            guards.valid(solid, name)
            guards.one_solid(solid, name)
        sp = dict(self.spec, **(spec or {}))
        rule = wall_rule if wall_rule is not None else sp["min_wall"]
        colour = PALETTE[len(self.printed) % len(PALETTE)] if colour is None else colour
        sides = [("right", solid), ("left", X.mirror_y(solid))] if mirror else [(None, solid)]
        # a part shared by several variants is the same file in each: no suffix
        suffix = "_" + variant if isinstance(variant, str) else ""
        files, mass, size, sect = [], None, None, f"{name}" + (f" ({variant})" if isinstance(variant, str) else "")
        for side, s in sides:
            fname = key + (f"_{side}" if side else "") + suffix
            printable = X.to_print_pose(s, pose)
            step, stl = X.export_part(printable, self.out_dir, fname)
            row, m = C.mesh_file(stl)
            self.check((row[0] + (f" ({side})" if side else ""), row[1], row[2]), sect)
            files.append(fname + (".stl" if is_mesh else ".step"))
            if side in (None, "right"):
                self.check(C.wall_thickness(m, rule), sect)
                self.check(C.fits_bed(m, sp["bed"]), sect)
                self.check(C.overhangs(m), sect)
                mass = M.part_mass(m, sp)
                size = " × ".join(f"{v:.0f}" for v in m.extents) + " mm"
                fdm = sp["process"] == "FDM"
                self.check(("Estimated weight", f"{mass:.1f} g in {sp['material']}"
                            + ("" if not fdm else f" ({sp['infill']} % infill; likely real about "
                                                  f"{mass * M.LIKELY_REAL:.1f} g)")
                            + f"; about {M.cost_baht(mass):.0f} baht", C.INFO), sect)
        over = {k: v for k, v in (spec or {}).items() if k != "notes"}
        self.printed.append({"key": key, "name": name + (" (right and left)" if mirror else ""), "files": files,
                             "qty": qty, "size": size, "mass": mass, "orient": orient, "spec_over": over,
                             "note": note, "variant": variant, "sides": len(sides)})
        info = {"qty": qty * (2 if mirror else 1), "size": size, "mass": round(mass, 1),
                "cost": round(M.cost_baht(mass)), "material": sp["material"], "files": [f"{self.meta['folder']}/output/{f}" for f in files]}
        # 0.02 mm sag: fine enough for clearance checks (kit.checks.MESH_SLACK is 0.03)
        return self._viewer_obj(key, solid, name, "print", colour, 1.0, mirror, variant, explode, max_faces, info, sag=0.02,
                                hinge=hinge)

    def mass(self, key):
        """Estimated weight (g) of one printed part, from the print settings."""
        return next(p["mass"] for p in self.printed if p["key"] == key)

    def reference(self, key, shape, name, colour=0xD8432C, opacity=0.35, mirror=False, variant=None, max_faces=60000):
        """Something shown for comparison only (stock part, airframe). Not exported."""
        return self._viewer_obj(key, shape, name, "ref", colour, opacity, mirror, variant, (0, 0, 0), max_faces)

    def hardware(self, key, shape, name, colour=0x3A3F43, explode=(0, 0, 0), mirror=False, variant=None, max_faces=30000,
                 hinge=None):
        """Bought parts shown in place (fan, servo, screws). Not exported."""
        return self._viewer_obj(key, shape, name, "hw", colour, 1.0, mirror, variant, explode, max_faces, hinge=hinge)

    def check(self, rows, section="Fit and function"):
        """A check row (name, result, status) or a list of them. status True/False is
        turned into PASS/FAIL."""
        if isinstance(rows, tuple):
            rows = [rows]
        for a, b, c in rows:
            c = C.ok(bool(c)) if isinstance(c, (bool, np.bool_)) else c
            self.rows.append((section, a, b, c))

    def point(self, label, at, colour=0xD62728, r=0.8):
        self.points.append({"label": label, "at": [float(v) for v in at], "colour": hexcol(colour), "r": r})

    def label(self, text, at):
        self.labels.append({"text": text, "at": [float(v) for v in at]})

    def note(self, text):
        """A step of 'How it goes together'."""
        self.notes.append(text)

    def estimate(self, label, value, src=""):
        """A value still to be replaced by a real measurement (shown in red)."""
        self.estimates.append({"label": label, "value": value, "src": src})

    def table(self, title, rows, head=None):
        """An extra table for the viewer's Overview tab. rows: (label, value[, note])."""
        self.tables.append({"title": title, "head": head,
                            "rows": [{"label": r[0], "value": r[1], "src": r[2] if len(r) > 2 else ""} for r in rows]})

    # ---------------------------------------------------------------- finish --
    def finish(self):
        name = self.meta["name"]
        fails = [r for r in self.rows if r[3] == "FAIL"]
        with open(os.path.join(self.folder, "check_report.md"), "w", encoding="utf-8") as f:
            f.write(R.check_report(name, self.when, self.rows))
        if self.printed:
            with open(os.path.join(self.folder, "print_spec.md"), "w", encoding="utf-8") as f:
                f.write(R.print_spec(self.meta, self.when, self.spec, self.printed, self.variant_list or None))
        objs = []
        for o in self.objects:
            d = {k: v for k, v in o.items() if not k.startswith("_")}
            d["mesh"] = V.pack(o["_mesh"], o["_max"])
            objs.append(d)
        counts = {s: sum(1 for r in self.rows if r[3] == s) for s in (C.PASS, C.FAIL)}
        data = {
            "id": self.id, "name": name, "built": self.when, "revision": self.meta["revision"],
            "summary": self.summary, "frame": self.frame, "axes": self.axes, "pairOffset": self.pair_offset,
            "variants": self.variant_list, "defaultVariant": self.default_variant,
            "objects": objs, "points": self.points, "labels": self.labels, "views": self.views,
            "checks": [list(r) for r in self.rows], "counts": counts,
            "print": {"spec": {k: v for k, v in self.spec.items() if k != "notes"},
                      "settings": R._settings_rows(self.spec), "notes": self.spec.get("notes", []),
                      "parts": [{k: p[k] for k in ("key", "name", "files", "qty", "size", "orient", "note", "variant")}
                                | {"mass": round(p["mass"], 1), "over": p["spec_over"]} for p in self.printed],
                      "folder": self.meta["folder"]},
            "notes": self.notes, "notesTitle": self.notes_title, "estimates": self.estimates, "tables": self.tables,
        }
        V.write_component_data(self.id, data)
        # the list shows the weight of one set: the default variant's parts (plus shared ones)
        def in_default(p):
            v = p["variant"]
            return v is None or self.default_variant is None or v == self.default_variant or                 (not isinstance(v, str) and self.default_variant in v)
        mass = sum(p["mass"] * p["qty"] * p["sides"] for p in self.printed if in_default(p))
        with open(os.path.join(V.DATA_DIR, self.id + ".summary.json"), "w", encoding="utf-8") as f:
            json.dump({"when": self.when, "pass": counts[C.PASS], "fail": counts[C.FAIL],
                       "parts": len(self.printed), "mass": round(mass, 1), "cost": round(M.cost_baht(mass))}, f)
        return not fails

    def default_screenshots(self):
        shots = [("viewer_iso", "view=iso")]
        if any(any(o["explode"]) for o in self.objects):
            shots.append(("viewer_open", "view=iso&explode=100"))
        return shots
