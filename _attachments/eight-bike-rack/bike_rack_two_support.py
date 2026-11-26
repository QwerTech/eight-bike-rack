#!/usr/bin/env python3
"""Generate the eight-bike, two-support prototype and its separate FEA geometry."""

from collections import Counter
from itertools import combinations
from math import hypot, isclose

from build123d import Compound, export_step, import_step
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen.canvas import Canvas

import bike_rack_rev_b as base
from bike_rack import A_COL, BEAM, BRACE, IN, INK, MUTED, OUT, PALE, TIMBER
from bike_rack import copy, dim, dot, line, poly, prism, rect, solid_box, text, v

POSTS = (-36, 36)
HEADER_HEIGHT = 7.25
HEADER_BOTTOM = base.TOP - HEADER_HEIGHT
HEADER_SCREWS = (HEADER_BOTTOM + 1.5, base.TOP - 1.5)
SEAT_BLOCK = 10
SEAT_SCREWS = tuple(HEADER_BOTTOM - offset for offset in (8, 5, 2))
PART_LENGTH = {
    "F": 72, "P": 61, "R": 77, "D": 84, "U": 33.25, "L": 19.25, "E": 31.5, "S": SEAT_BLOCK,
}
CUTS = (
    (4, 8, "F L"),
    (4, 8, "P U"),
    (1, 8, "E E E"),
    (1, 8, "D S"),
    (1, 10, "R E S"),
)


def parts():
    _, length, stations = base.spec(8)
    old_wood, hooks = base.rack_parts(8)
    wood = [p for p in old_wood if p.label.startswith(
        ("F1.", "F3.", "P1.", "P3.", "E1", "E3", "R ")
    )]
    wood.append(base.named(solid_box(-length / 2, 1.5, HEADER_BOTTOM, length, 1.5, HEADER_HEIGHT),
                           "H - 2x8 continuous header", BEAM))
    for tag, x in zip(("1", "3"), POSTS):
        wood.append(base.named(solid_box(x - base.HALF, 1.5, HEADER_BOTTOM - SEAT_BLOCK,
                                         3.5, 1.5, SEAT_BLOCK), f"S{tag} - 2x4 header seat block", TIMBER))
    wood.append(base.named(prism([(x, -1.5, z) for x, z in base.rear_diag(*POSTS)], (0, -1.5, 0)),
                           "D - 2x4 full-width diagonal", BRACE))
    wood.extend(old_wood[-len(stations):])
    return wood, hooks, stations


def screw_paths(stations):
    for x, s in zip(POSTS, (-1, 1)):
        for y in base.SKID_STITCHES:
            yield (x, y, 3), (0, 0, -1), 2.5
        for z in base.POST_STITCHES:
            yield (x, 1.5, z), (0, -1, 0), 2.5
        for side in (-1, 1):
            for y, z in base.BRACE_SCREWS:
                yield (x + s * (base.HALF + 1.5), side * y, z), (-s, 0, 0), 3.5
        for z in (*HEADER_SCREWS, *SEAT_SCREWS, base.LOWER_TIE - 1, base.LOWER_TIE - 2.5):
            yield (x, 3, z), (0, -1, 0), 3.5
    for x, z in zip(POSTS, (9, 38)):
        for offset in (-1, 1):
            yield (x, -3, z + offset), (0, 1, 0), 3.5
    for st in stations:
        sign, _ = base.orient(st)
        for z in HEADER_SCREWS:
            yield (st.x, 1.5 if sign == 1 else 3, z), (0, sign, 0), 3.5


def check_screws(wood, stations):
    counts = Counter()
    for start, direction, length in screw_paths(stations):
        counts[length] += 1
        hits = []
        for depth in (.2, 1.495, 1.505, length - .01):
            point = v(tuple(a + depth * d for a, d in zip(start, direction)))
            members = [p.label for p in wood if p.is_inside(point)]
            assert len(members) == 1, (start, depth, members)
            hits.append(members[0])
        assert hits[0] == hits[1] and hits[2] != hits[1], (start, hits)
    assert counts == {2.5: 18, 3.5: 50}


def write_step(assembly, filename):
    path = OUT / filename
    assert export_step(assembly, path), path
    readback = import_step(path)
    assert len(readback.solids()) == len(assembly.solids())
    assert all(part.is_valid and part.volume > 0 for part in readback.solids())
    return readback


def write_design(wood, hooks, stations):
    check_screws(wood, stations)
    assert len(wood) == 25
    assert all(isclose(a / IN, b, abs_tol=.001) for a, b in zip(
        Compound(children=wood).bounding_box().size, (78.5, 72, 88.5)
    ))
    assert [(p.label.split()[0], round(p.bounding_box().center().X / IN))
            for p in wood if p.label.startswith(("F1.1 ", "F3.1 "))] == [("F1.1", -36), ("F3.1", 36)]
    assert all(b.x - a.x == 9 for a, b in zip(stations, stations[1:]))
    for a, b in combinations(wood + hooks, 2):
        assert not base.overlaps(a, b), (a.label, b.label)
    bikes = [base.reference_bike(st) for st in stations]
    for bike, hook in zip(bikes, hooks):
        assert bike.bounding_box().min.Z > IN
        for p in wood + hooks:
            assert not base.overlaps(bike, p), (bike.label, p.label)
        front_rim = next(p for p in bike.children if p.label == "Front rim")
        assert hook.distance_to(front_rim) < .02 * IN, (bike.label, hook.label)
    for a, b in combinations(bikes, 2):
        assert not base.overlaps(a, b), (a.label, b.label)

    marks = base.dimension_model(POSTS, 77, stations)
    model = base.named(Compound(children=[
        base.named(Compound(children=wood + hooks), "Rack - wood and schematic hooks"),
        base.named(Compound(children=bikes), "Reference bikes - hide for woodworking"),
        marks,
    ]), "Eight-bike rack - two-support prototype")
    imported = write_step(model, "8-bike-rack-two-support.step")
    assert len(imported.children) == 3
    print(f"Design: {len(wood)} wood parts, {len(hooks)} hooks, {len(imported.solids())} STEP solids")


def load_face(part, station):
    sign, face = base.orient(station)
    center_y = face + sign * base.HOOK_REACH
    center = (station.x, center_y, station.seat)
    faces = [f for f in part.faces() if all(isclose(a / IN, b, abs_tol=1e-6)
             for a, b in zip(f.center(), center)) and isclose(f.area / IN**2, 1.125)]
    assert len(faces) == 1 and faces[0].normal_at().Z > .99, (part.label, center)


def write_static(wood, stations):
    solids = wood[:-len(stations)]
    for st, cleat in zip(stations, wood[-len(stations):]):
        side, face = base.orient(st)
        center = face + side * base.HOOK_REACH
        x = st.x - .75
        y0, y1 = sorted((face - side * .125, center + side * .375))
        arm = solid_box(x, y0, st.seat - 1.25, 1.5, y1 - y0, 1)
        pad = solid_box(x, center - .375, st.seat - .5, 1.5, .75, .5)
        part = base.named(cleat.fuse(arm, pad), f"Load_{st.id}_Side_{st.side}")
        assert part.is_valid and len(part.solids()) == 1
        load_face(part, st)
        solids.append(part)
    model = base.named(Compound(children=solids), "Eight-bike two-support rack - idealized static study")
    imported = write_step(model, "8-bike-rack-two-support-static-study.step")
    for st in stations:
        part = next(p for p in imported.children if p.label == f"Load_{st.id}_Side_{st.side}")
        load_face(part, st)
    print("Study: 25 STEP solids and eight verified equal-area top load faces")


def page(c, number, title, subtitle):
    rect(c, 0, 602, 792, 10, A_COL)
    text(c, 36, 568, "FREESTANDING EIGHT-BIKE RACK / TWO-SUPPORT PROTOTYPE", 10, A_COL, True)
    text(c, 36, 535, title, 26, INK, True)
    text(c, 36, 510, subtitle, 10, MUTED)
    line(c, 36, 495, 756, 495)
    line(c, 36, 39, 756, 39)
    text(c, 36, 24, "INCHES / DO NOT SCALE DRAWINGS / NOT LOAD RATED OR PHYSICALLY TESTED", 8, MUTED)
    text(c, 756, 24, f"{number} / 3", 8, MUTED, align="right")


def layout_page(c, stations):
    page(c, 1, "Two end frames, no middle leg",
         "A 77-inch 2x8 header bears on the end blocks. A continuous rear diagonal ties the two frames together.")
    text(c, 36, 470, "ROW VIEW FROM SIDE B", 11, A_COL, True)
    xz = lambda x, z: (230 + x * 3, 126 + z * 3)
    box = lambda x, z, w, h, color: rect(c, *xz(x, z), 3 * w, 3 * h, color, INK)
    for x in POSTS:
        box(x - 1.75, 0, 3.5, 64, TIMBER)
        box(x - 1.75, HEADER_BOTTOM - SEAT_BLOCK, 3.5, SEAT_BLOCK, TIMBER)
    box(-38.5, HEADER_BOTTOM, 77, HEADER_HEIGHT, BEAM)
    box(-38.5, base.LOWER_TIE - 3.5, 77, 3.5, BEAM)
    poly(c, [xz(x, z) for x, z in base.rear_diag(*POSTS)], BRACE, MUTED)
    for st in stations:
        box(st.x - .75, base.BACKER_BOTTOM, 1.5, st.seat + 6 - base.BACKER_BOTTOM, PALE)
        dot(c, *xz(st.x, st.seat), 2.7, st.color)
    for a, b in zip(stations, stations[1:]):
        dim(c, xz(a.x, 102), xz(b.x, 102), '9"', xz(a.x, a.seat + 6), xz(b.x, b.seat + 6))
    dim(c, xz(-36, -8), xz(36, -8), '72" support centers', xz(-36, 0), xz(36, 0))
    text(c, 36, 77, 'Wood envelope: 78 1/2" wide x 72" deep x 88 1/2" high.', 10)
    text(c, 36, 58, 'Reference parked envelope: about 92" x 82" x 91", before aisle clearance.', 9.5, MUTED)

    line(c, 424, 92, 424, 475)
    text(c, 448, 470, "END VIEW WITH REFERENCE BIKES", 11, A_COL, True)
    cx, cy, scale = 602, 126, 3.05
    rect(c, cx - 36 * scale, cy, 72 * scale, 3 * scale, TIMBER, INK)
    rect(c, cx - 1.5 * scale, cy + 3 * scale, 3 * scale, 61 * scale, TIMBER, INK)
    for sign in (-1, 1):
        poly(c, [(cx + sign * y * scale, cy + z * scale) for y, z in base.END_POLY], BRACE)
    for z, h in ((HEADER_BOTTOM, HEADER_HEIGHT), (base.LOWER_TIE - 3.5, 3.5)):
        rect(c, cx + 1.5 * scale, cy + z * scale, 1.5 * scale, h * scale, BEAM, INK)
    for st in stations[:2]:
        base.parked_bike(c, cx, cy, scale, st)
        sign, face = base.orient(st)
        dot(c, cx + (face + sign * base.HOOK_REACH) * scale, cy + st.seat * scale, 2.7, st.color)
    copy(c, 448, 105, 300, 'The hooks are schematic. In Onshape, hide the <b>Reference bikes</b> and '
         '<b>Dimensions in inches</b> groups to work on the rack. Check wheel and handlebar clearance '
         'during lifting, not just parked.', 9.7, 13)
    c.showPage()


def cuts_page(c, stations):
    page(c, 2, "Cut list and station dimensions",
         "Use dry, straight, grade-stamped No. 2 or better wood: 1 1/2 x 3 1/2 and 1 1/2 x 7 1/4 actual sizes.")
    text(c, 36, 471, "CUT MAP", 11, A_COL, True)
    text(c, 408, 471, "HOOKS / MEASURE FROM LEFT HEADER END", 11, A_COL, True)
    totals = Counter()
    for i, (qty, feet, codes) in enumerate(CUTS):
        y = 439 - i * 22
        items = codes.split()
        assert .125 + sum(PART_LENGTH[key] + .125 for key in items) <= 12 * feet
        for key in items:
            totals[key] += qty
        rect(c, 36, y - 6, 344, 20, PALE if i % 2 == 0 else "#ffffff")
        text(c, 43, y, f"{qty} x 2x4 x {feet} ft", 10, INK, True)
        text(c, 155, y, " + ".join(f"{key} {base.inch(PART_LENGTH[key])}" for key in items), 10)
    assert totals == {"F": 4, "P": 4, "R": 1, "D": 1, "U": 4, "L": 4, "E": 4, "S": 2}
    text(c, 43, 329, '1 x 2x8 x 8 ft', 10, INK, True)
    text(c, 155, 329, 'H 77"', 10)
    copy(c, 36, 309, 344, '<b>Cut key:</b> F skid ply, P post ply, R lower tie, D row diagonal blank, '
         'U high cleat, L low cleat, E skid brace blank, S header seat block, H header.<br/>'
         '<b>Kerf:</b> Allow 1/8" per cut and for end trim. Measure stock before cutting; several patterns are tight.',
         9.7, 13.5)
    long_blank = hypot(75.5, 75.5 * 29 / 72) + 3.5 * (29 / 72) / hypot(1, 29 / 72)
    assert long_blank < PART_LENGTH["D"]
    copy(c, 36, 220, 344, '<b>Budget:</b> C$56.60 at the 2026-11-26 Swanson\'s Kitchener listed prices '
         '(10 x 8-ft 2x4, 1 x 10-ft 2x4 and 1 x 8-ft 2x8). Excludes tax, hardware and delivery; '
         '2x8 grade and pickup stock must be checked at purchase.', 9.7, 13.5)
    text(c, 36, 142, '50 x 3 1/2" and 18 x 2 1/2" structural screws; 8 rated hooks.', 9.5)
    for i, st in enumerate(stations):
        y = 439 - 18 * i
        if i % 2 == 0:
            rect(c, 408, y - 5, 348, 17, PALE)
        for x, value in zip((414, 475, 598, 670), (st.id, base.inch(st.x + 38.5), st.side, base.inch(st.seat))):
            text(c, x, y, str(value), 9.7)
    copy(c, 408, 283, 348, '<b>Columns:</b> Station / offset / side / rim-seat height.<br/>'
         '<b>Support centers:</b> 2 1/2" and 74 1/2" from the left end.<br/>'
         '<b>Header:</b> Top 64", bottom 56 3/4". Lower tie top 34 1/4". '
         'Cleat bottoms 55 1/4". Rim seats 68 1/2" low and 82 1/2" high.',
         9.7, 13.5)
    line(c, 36, 115, 756, 115)
    copy(c, 36, 99, 710, '<b>Keep H, R and D continuous.</b> Do not splice a rail or remove the diagonal. '
         'Modules touching at the ends leave 15 1/2" between their nearest hooks, not 9".', 9.7, 13.5)
    c.showPage()


def assembly_page(c):
    page(c, 3, "Assembly and limitations",
         "Prototype only. Verify joints, hooks, stability and actual bike clearances before putting it into service.")
    columns = [
        [
            '<b>End frames.</b> Copy the two Rev B end frames: doubled 72" skids, doubled 61" posts '
            'and a mirrored pair of E braces on the outboard face of each end frame. See Rev B sheet 3, '
            'steps 1 and 2, for the matching cuts and lap screw positions. Assemble the plies first.',
            '<b>Header and bearing blocks.</b> Fit each S block on face A directly under the header, '
            'with full bearing at 56 3/4". At each support center, screw each block into the post at '
            '48 3/4", 51 3/4" and 54 3/4". Lap H over the front face of the posts and screw it at '
            '58 1/4" and 62 1/2". Fit R below using two screws at each post, 1" from each long edge.',
            '<b>Rear brace.</b> Lay out D at 9" on the left post center and 38" on the right, viewed from B. '
            'Plumb-cut its ends flush with the posts. At each post center put one screw 1" above and one '
            '1" below the brace centerline. This replaces both original Rev B row diagonals.',
            '<b>Cleats.</b> Keep the same cleat face orientation as Rev B. Center cleats at their station '
            'marks. Drive through the 2x8 into each cleat from the opposite face at 58 1/4" and 62 1/2". '
            'Use rated structural screws and follow their manufacturer\'s installation and spacing limits.',
        ],
        [
            '<b>Hooks.</b> A 25 lb Everbilt screw-in hook cannot support a 20 kg (44.1 lb) bike. '
            'Select compatible hardware rated above the actual bike weight for the intended mount, '
            'and check the installed hook does not conflict with the cleat screws. The hook shown in STEP is schematic.',
            '<b>Load study.</b> The separate static STEP uses eight small force pads at the rim seats, '
            'idealized bonded joints, generic isotropic material and fixed skid undersides. '
            'The comparison covers eight loaded, side A only, side B only, and the same left half across both sides.',
            '<b>Not a capacity or stability check.</b> The calculation does not validate hook or screw pull-out, '
            'wood splitting, long-term creep, horizontal racking or sliding and tip-over. It is not approval '
            'to build or load the prototype. Check the real joints and stability independently; '
            'use a suitably rated anti-tip restraint where stability is uncertain.',
            '<b>Actual fit.</b> Check rim/tire fit, handlebar and pedal clearance, wheel swing, ceiling '
            'and loading aisles with the intended bikes. Keep people away from the possible fall zone.',
        ],
    ]
    for x, label, blocks in zip((36, 408), ("WOODWORK", "HARDWARE AND SAFETY"), columns):
        text(c, x, 471, label, 11, A_COL, True)
        y = 453
        for block in blocks:
            y = copy(c, x, y, 344, block, 10, 13.5) - 12
        assert y > 45
    c.showPage()


def write_plan(stations):
    plan = Canvas(str(OUT / "8-bike-rack-two-support-build-plan.pdf"), pagesize=landscape(letter))
    plan.setTitle("Freestanding eight-bike rack - two-support prototype")
    plan.setAuthor("Bike rack design")
    layout_page(plan, stations)
    cuts_page(plan, stations)
    assembly_page(plan)
    plan.save()


if __name__ == "__main__":
    wood, hooks, stations = parts()
    write_static(wood, stations)
    write_design(wood, hooks, stations)
    write_plan(stations)
