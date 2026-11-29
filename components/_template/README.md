# Component template

Folders whose names start with `_` are skipped by the build and the viewer.

To start designing a component, copy `params.py`, `component.py` and this README's sections below into its folder (the folder and its `component.toml` usually exist already). Then:

1. Put the owner's photos in `references/`, named by what they show.
2. List every feature as exact (holes, bores, fits to bought parts, seats, mating faces) or lenient (visible outer shapes). Confirm the list with the owner, then record it under `decisions` in `component.toml`.
3. Fill `params.py` with every dimension, each labelled `[M]`, `[A]`, `[P]` or `[D]`.
4. Write `build(c)` in `component.py`. `..\rc-757-build\components\fit test coupon\component.py` (the fit test coupon shared by every project) is a worked example.
5. Set `status = "design"` and `revision = 1` in `component.toml`.
6. Build: `& "$env:LOCALAPPDATA\windrider-venv\Scripts\python.exe" cad\build.py "<folder name>"`

---

# <Component name>

<One paragraph: what the part does, where it goes, what it replaces.>

## Decisions

- <What was decided, and when.>

## Revisions

| Rev | Date | What changed |
|---|---|---|
| 1 | <date> | First build |
