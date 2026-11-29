"""Markdown written on every build: the check report and the print spec sheet."""


def _md_escape(s):
    return str(s).replace("|", "\\|")


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(_md_escape(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def check_report(name, when, rows):
    """rows: (section, check, result, status)."""
    fails = sum(1 for r in rows if r[3] == "FAIL")
    passes = sum(1 for r in rows if r[3] == "PASS")
    head = (f"**All {passes} checks pass.**" if not fails else
            f"**{fails} check{'s' if fails > 1 else ''} FAIL**, {passes} pass.")
    out = [f"# Check report: {name}", "",
           f"Written by `cad/build.py` on {when}. Units are mm and grams.", "", head, ""]
    sections = []
    for r in rows:
        if r[0] not in sections:
            sections.append(r[0])
    for s in sections:
        out += [f"### {s}", "", table(["Check", "Result", ""], [(r[1], r[2], r[3]) for r in rows if r[0] == s]), ""]
    return "\n".join(out)


def _settings_rows(spec):
    rows = [("Process", spec["process"]), ("Material", spec["material"])]
    if spec.get("colour"):
        rows.append(("Colour", spec["colour"]))
    if spec["process"] == "FDM":
        walls_mm = spec["walls"] * spec["line_width"]
        rows += [("Nozzle", f"{spec['nozzle']} mm"),
                 ("Layer height", f"{spec['layer_height']} mm"),
                 ("Walls (perimeters)", f"{spec['walls']} (about {walls_mm:.1f} mm)"),
                 ("Top / bottom layers", f"{spec['top_bottom']} / {spec['top_bottom']}"),
                 ("Infill", f"{spec['infill']} % {spec['pattern']}"),
                 ("Supports", spec["supports"])]
    else:
        rows.append(("Finish", spec.get("finish", "none (no dyeing, no smoothing)")))
    return rows


def _parts_table(parts, spec):
    from .materials import cost_baht
    total = sum(p["qty"] * p["mass"] * len(p["files"]) for p in parts)
    rows = [(f"`{f.replace('.step', '.stl')}`", p["qty"], p["size"], f"{p['mass']:.1f} g", f"{cost_baht(p['mass']):.0f} baht")
            for p in parts for f in p["files"]]
    return [table(["File to upload (the shop takes STL only)", "Qty", "Size as it sits on the bed",
                   "Est. weight each", "Est. cost each"], rows),
            "", f"Estimated total for the quantities above: **{total:.0f} g** in {spec['material']}, "
                f"about **{cost_baht(total):.0f} baht** (shop factor applied, no reprint margin).", ""]


def print_spec(meta, when, spec, parts, variants=None):
    """The sheet that goes to the print service with the files.
    parts: list of dict(files, qty, size, mass, orient, spec_over, note).
    variants: [{"id", "label"}, ...]; when given, each variant gets its own parts list
    (one order each), parts shared by several variants appearing in each."""
    out = [f"# Print spec: {meta['name']}", "",
           f"RC Airliner Tug project. Revision {meta.get('revision', 1)}, written {when} by `cad/build.py`. "
           "Units are millimetres. Please print at 100 % scale.", ""]
    if variants:
        out += ["Each list below is a separate order. Print only the list you are sending.", ""]
        for v in variants:
            vp = [p for p in parts if p["variant"] is None or p["variant"] == v["id"]
                  or (not isinstance(p["variant"], str) and v["id"] in p["variant"])]
            if vp:
                out += [f"## Parts: {v['label']}", ""] + _parts_table(vp, spec)
    else:
        out += ["## Parts", ""] + _parts_table(parts, spec)
    out += ["## Print settings", "", table(["Setting", "Value"], _settings_rows(spec)), ""]
    overs = [(p["name"], k, v) for p in parts for k, v in p["spec_over"].items()]
    if overs:
        out += ["Different on some parts:", "", table(["Part", "Setting", "Value"], overs), ""]
    out += ["## Orientation on the bed", "",
            "Each file is already turned the way it should print, lying on the bed at z = 0.", ""]
    out += [f"- **{p['name']}**: {p['orient'] or 'as laid out in the file'}" for p in parts]
    notes = list(spec.get("notes", [])) + [f"{p['name']}: {p['note']}" for p in parts if p.get("note")]
    if notes:
        out += ["", "## Notes for the printer", ""] + [f"- {n}" for n in notes]
    return "\n".join(out) + "\n"
