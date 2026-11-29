"""Shared tools for every printed part of the RC Airliner Tug project (copied from the RC ASK 21 Mi
project's kit on 29 Nov 2026, which came from the RC 757 and Windrider 787 kits, so the projects
work the same way).

    kit.component   Build: the context a component's build(c) receives; component list
    kit.export      STEP / STL export (absolute-sag meshing, STL clean-up), mirroring, print pose
    kit.checks      scripted checks: closed shell, wall thickness, bed fit, overhangs,
                    clash (mesh boolean), clearance, tool access, hole finding
    kit.guards      loud failures around the CAD kernel, which fails silently otherwise
    kit.materials   densities and weight estimates (FDM infill aware)
    kit.photo       measuring from photos, drawing models back onto them
    kit.render      still pictures, photo-beside-render sheets
    kit.viewer      data for docs/viewer.html, screenshots, single-file bundle
    kit.report      check report and print spec sheet (markdown)
"""
from . import checks, export, guards, materials, report, viewer  # noqa: F401
from .component import Build  # noqa: F401
