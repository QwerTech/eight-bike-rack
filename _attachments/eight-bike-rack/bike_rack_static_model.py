#!/usr/bin/env python3
"""Export an eight-bike bending-study model, not a fabrication model."""

from math import isclose

from build123d import Compound, export_step, import_step

from bike_rack_rev_b import HOOK_REACH, IN, OUT, named, orient, rack_parts, solid_box, spec


def export_static_model():
    wood, _ = rack_parts(8)
    _, _, stations = spec(8)
    structure = wood[:-len(stations)]
    for st, cleat in zip(stations, wood[-len(stations):]):
        side, face = orient(st)
        center = face + side * HOOK_REACH
        x = st.x - .75
        y0, y1 = sorted((face - side * .125, center + side * .375))
        arm = solid_box(x, y0, st.seat-1.25, 1.5, y1-y0, 1)
        # The equal-area top faces locate the numerical forces at the rim seats.
        pad = solid_box(x, center-.375, st.seat-.5, 1.5, .75, .5)
        part = cleat.fuse(arm, pad)
        assert part.is_valid and len(part.solids()) == 1
        load_faces = [f for f in part.faces() if all(isclose(a / IN, b, abs_tol=1e-6) for a, b in
                      zip(f.center(), (st.x, center, st.seat))) and isclose(f.area / IN**2, 1.125)]
        assert len(load_faces) == 1 and load_faces[0].normal_at().Z > .99
        structure.append(named(part, f"Load_{st.id}_Side_{st.side}"))
    assert len(structure) == 31
    assembly = named(Compound(children=structure), "Eight-bike rack - idealized static study")
    path = OUT / "8-bike-rack-static-study.step"
    assert export_step(assembly, path)
    result = import_step(path)
    assert len(result.solids()) == 31 and all(s.is_valid for s in result.solids())
    return path


if __name__ == "__main__":
    print(export_static_model())
