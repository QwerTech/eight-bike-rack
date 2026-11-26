#!/usr/bin/env python3
"""Generate the eight- or eleven-bike two-support prototypes."""

from argparse import ArgumentParser
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from math import ceil, hypot, isclose

from build123d import Compound, export_step, import_step
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen.canvas import Canvas

import bike_rack_rev_b as base
from bike_rack import A_COL, BEAM, BRACE, IN, INK, MUTED, OUT, PALE, TIMBER
from bike_rack import copy, dim, dot, line, poly, rect, solid_box, text, v

HEADER_TOPS = (base.TOP, base.LOW_HEADER)
HEADER_SCREWS = tuple(top - offset for top in HEADER_TOPS for offset in (1, 2.5))


@dataclass(frozen=True)
class Layout:
    count: int
    half_span: float
    rail: float
    diagonal_blank: float
    cuts: tuple[tuple[int, int, str], ...]

    @property
    def posts(self):
        return (-self.half_span, self.half_span)

    @property
    def width(self):
        return max(self.rail, 2 * (self.half_span + base.HALF + 1.5))

    @property
    def stem(self):
        return f"{self.count}-bike-rack-two-support"


EIGHT = Layout(8, 36, 77, 84, (
    (4, 8, "F L"),
    (4, 8, "P U"),
    (2, 8, "H"),
    (1, 8, "E E E"),
    (1, 8, "D"),
    (1, 10, "H E"),
))
ELEVEN = Layout(11, 39.5, 95.5, 90, (
    (4, 8, "F L"),
    (4, 8, "P U"),
    (3, 8, "H"),
    (1, 8, "D"),
    (1, 8, "E E E"),
    (1, 8, "E U L"),
    (1, 8, "U"),
))


def parts(layout):
    stations = base.station_layout(layout.count)
    wood, hooks = base.layout_parts(layout.posts, layout.rail, stations, post_numbers=(1, 3))
    next(p for p in wood if p.label.startswith("D1 ")).label = "D - 2x4 full-width diagonal"
    return wood, hooks, stations


def screw_paths(layout, stations):
    for x, s in zip(layout.posts, (-1, 1)):
        for y in base.SKID_STITCHES:
            yield (x, y, 3), (0, 0, -1), 2.5
        for z in base.POST_STITCHES:
            yield (x, 1.5, z), (0, -1, 0), 2.5
        for side in (-1, 1):
            for y, z in base.BRACE_SCREWS:
                yield (x + s * (base.HALF + 1.5), side * y, z), (-s, 0, 0), 3.5
        for z in (*HEADER_SCREWS, base.LOWER_TIE - 1, base.LOWER_TIE - 2.5):
            yield (x, 3, z), (0, -1, 0), 3.5
    for x, z in zip(layout.posts, (9, 38)):
        for offset in (-1, 1):
            yield (x, -3, z + offset), (0, 1, 0), 3.5
    for st in stations:
        sign, _ = base.orient(st)
        for z in HEADER_SCREWS:
            yield (st.x, 1.5 if sign == 1 else 3, z), (0, sign, 0), 3.5


def check_screws(layout, wood, stations):
    counts = Counter()
    for start, direction, length in screw_paths(layout, stations):
        counts[length] += 1
        hits = []
        for depth in (.2, 1.495, 1.505, length - .01):
            point = v(tuple(a + depth * d for a, d in zip(start, direction)))
            members = [p.label for p in wood if p.is_inside(point)]
            assert len(members) == 1, (start, depth, members)
            hits.append(members[0])
        assert hits[0] == hits[1] and hits[2] != hits[1], (start, hits)
    assert counts == {2.5: 18, 3.5: 32 + 4 * layout.count}
    return counts


def write_step(assembly, filename):
    path = OUT / filename
    assert export_step(assembly, path), path
    readback = import_step(path)
    assert len(readback.solids()) == len(assembly.solids())
    assert all(part.is_valid and part.volume > 0 for part in readback.solids())
    return readback


def write_design(layout, wood, hooks, stations):
    screws = check_screws(layout, wood, stations)
    assert len(wood) == 16 + layout.count
    assert all(isclose(a / IN, b, abs_tol=.001) for a, b in zip(
        Compound(children=wood).bounding_box().size, (layout.width, base.SKID_LENGTH, base.FRAME_HEIGHT)
    ))
    assert [(p.label.split()[0], round(p.bounding_box().center().X / IN, 4))
            for p in wood if p.label.startswith(("F1.1 ", "F3.1 "))] == list(zip(("F1.1", "F3.1"), layout.posts))
    assert all(b.x - a.x == 9 for a, b in zip(stations, stations[1:]))
    for side in "AB":
        same_face = [st for st in stations if st.side == side]
        assert all(b.x - a.x == 18 and abs(b.seat - a.seat) == 14 for a, b in zip(same_face, same_face[1:]))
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

    marks = base.dimension_model(layout.posts, layout.rail, stations)
    model = base.named(Compound(children=[
        base.named(Compound(children=wood + hooks), "Rack - wood and schematic hooks"),
        base.named(Compound(children=bikes), "Reference bikes - hide for woodworking"),
        marks,
    ]), f"{layout.count}-bike rack - all-2x4 two-support prototype")
    imported = write_step(model, f"{layout.stem}.step")
    assert len(imported.children) == 3
    rack_group, bike_group, marks_group = imported.children
    assert len(rack_group.children) == len(wood) + len(hooks)
    assert len(bike_group.children) == layout.count and marks_group.solids()
    print(f"Design: {len(wood)} wood parts, {len(hooks)} hooks, {len(imported.solids())} STEP solids")
    envelope = tuple(ceil(n / IN) for n in Compound(children=wood + hooks + bikes).bounding_box().size)
    return envelope, screws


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
    model = base.named(Compound(children=solids), "Eight-bike all-2x4 two-support rack - idealized static study")
    imported = write_step(model, "8-bike-rack-two-support-static-study.step")
    for st in stations:
        part = next(p for p in imported.children if p.label == f"Load_{st.id}_Side_{st.side}")
        load_face(part, st)
    print(f"Study: {len(imported.solids())} STEP solids and eight verified equal-area top load faces")


def page(c, layout, number, title, subtitle):
    rect(c, 0, 602, 792, 10, A_COL)
    text(c, 36, 568, f"FREESTANDING {layout.count}-BIKE RACK / ALL-2x4 TWO-SUPPORT PROTOTYPE", 10, A_COL, True)
    text(c, 36, 535, title, 26, INK, True)
    text(c, 36, 510, subtitle, 10, MUTED)
    line(c, 36, 495, 756, 495)
    line(c, 36, 39, 756, 39)
    text(c, 36, 24, "INCHES / DO NOT SCALE DRAWINGS / NOT LOAD RATED OR PHYSICALLY TESTED", 8, MUTED)
    text(c, 756, 24, f"{number} / 3", 8, MUTED, align="right")


def layout_page(c, layout, stations, envelope):
    page(c, layout, 1, "Two support frames, no middle leg",
         f"Two {base.inch(layout.rail)} 2x4 header rails lap onto the posts. A continuous rear diagonal ties the frames together.")
    text(c, 36, 470, "ROW VIEW FROM SIDE B", 11, A_COL, True)
    xz = lambda x, z: (230 + x * 3, 126 + z * 3)
    box = lambda x, z, w, h, color: rect(c, *xz(x, z), 3 * w, 3 * h, color, INK)
    for x in layout.posts:
        box(x - 1.75, 0, 3.5, base.TOP, TIMBER)
    for z in (*HEADER_TOPS, base.LOWER_TIE):
        box(-layout.rail / 2, z - base.RAIL_H, layout.rail, base.RAIL_H, BEAM)
    poly(c, [xz(x, z) for x, z in base.rear_diag(*layout.posts)], BRACE, MUTED)
    for st in stations:
        box(st.x - .75, base.BACKER_BOTTOM, 1.5, st.seat + 6 - base.BACKER_BOTTOM, PALE)
        dot(c, *xz(st.x, st.seat), 2.7, st.color)
    for a, b in zip(stations, stations[1:]):
        dim(c, xz(a.x, 102), xz(b.x, 102), '9"', xz(a.x, a.seat + 6), xz(b.x, b.seat + 6))
    a, b = layout.posts
    dim(c, xz(a, -8), xz(b, -8), f"{base.inch(b - a)} support centers", xz(a, 0), xz(b, 0))
    text(c, 36, 77, f'Wood envelope: {base.inch(layout.width)} wide x 72" deep x 88 1/2" high.', 10)
    text(c, 36, 58, 'Parked envelope: about %d" x %d" x %d", before aisle clearance.' % envelope, 9.5, MUTED)

    line(c, 424, 92, 424, 475)
    text(c, 448, 470, "END VIEW WITH REFERENCE BIKES", 11, A_COL, True)
    cx, cy, scale = 602, 126, 3.05
    rect(c, cx - 36 * scale, cy, 72 * scale, 3 * scale, TIMBER, INK)
    rect(c, cx - 1.5 * scale, cy + 3 * scale, 3 * scale, 61 * scale, TIMBER, INK)
    for sign in (-1, 1):
        poly(c, [(cx + sign * y * scale, cy + z * scale) for y, z in base.END_POLY], BRACE)
    for top in (*HEADER_TOPS, base.LOWER_TIE):
        rect(c, cx + 1.5 * scale, cy + (top - base.RAIL_H) * scale,
             1.5 * scale, base.RAIL_H * scale, BEAM, INK)
    for st in stations[:2]:
        base.parked_bike(c, cx, cy, scale, st)
        sign, face = base.orient(st)
        dot(c, cx + (face + sign * base.HOOK_REACH) * scale, cy + st.seat * scale, 2.7, st.color)
    copy(c, 448, 105, 300, 'The hooks are schematic. In Onshape, hide the <b>Reference bikes</b> and '
         '<b>Dimensions in inches</b> groups to work on the rack. Check wheel and handlebar clearance '
         'during lifting, not just parked.', 9.7, 13)
    c.showPage()


def cuts_page(c, layout, stations, screws):
    page(c, layout, 2, "Cut list and station dimensions",
         "Use dry, straight, grade-stamped No. 2 or better 2x4 lumber (1 1/2 x 3 1/2 actual size).")
    text(c, 36, 471, "CUT MAP", 11, A_COL, True)
    text(c, 408, 471, "HOOKS / MEASURE FROM LEFT HEADER END", 11, A_COL, True)
    lengths = {
        "F": base.SKID_LENGTH, "P": base.TOP - base.SKID_H, "H": layout.rail,
        "D": layout.diagonal_blank, "U": 33.25, "L": 19.25, "E": 31.5,
    }
    totals, stock = Counter(), Counter()
    for i, (qty, feet, codes) in enumerate(layout.cuts):
        y = 439 - i * 22
        items = codes.split()
        assert .125 + sum(lengths[key] + .125 for key in items) <= 12 * feet
        stock[feet] += qty
        for key in items:
            totals[key] += qty
        rect(c, 36, y - 6, 344, 20, PALE if i % 2 == 0 else "#ffffff")
        text(c, 43, y, f"{qty} x 2x4 x {feet} ft", 10, INK, True)
        text(c, 155, y, " + ".join(f"{key} {base.inch(lengths[key])}" for key in items), 10)
    high = sum(st.high for st in stations)
    assert totals == {"F": 4, "P": 4, "H": 3, "D": 1, "U": high, "L": layout.count - high, "E": 4}
    copy(c, 36, 286, 344, '<b>Cut key:</b> F skid ply, P post ply, H rail (H1, H2 or lower tie R), '
         'D row diagonal blank, U high cleat, L low cleat, E skid brace blank.<br/>'
         '<b>Kerf:</b> Allow 1/8" per cut and for end trim. Use measured full-length stock, not precut studs.',
         9.7, 13.5)
    span = 2 * layout.half_span
    slope = 29 / span
    long_blank = (span + 3.5) * hypot(1, slope) + 3.5 * slope
    assert long_blank + .25 < layout.diagonal_blank
    budget = sum(qty * {8: 3.55, 10: 5.23}[feet] for feet, qty in stock.items())
    basket = " and ".join(f"{qty} x {feet}-ft 2x4" for feet, qty in sorted(stock.items()))
    copy(c, 36, 214, 344, f"<b>Budget:</b> C${budget:.2f} at the 2026-11-26 Swanson's Kitchener listed prices "
         f"({basket}). Excludes tax, hardware and delivery; verify pickup stock before buying.", 9.7, 13.5)
    text(c, 36, 142, f'{screws[3.5]} x 3 1/2" and {screws[2.5]} x 2 1/2" structural screws; '
         f'{layout.count} rated hooks.', 9.5)
    for i, st in enumerate(stations):
        y = 439 - 18 * i
        if i % 2 == 0:
            rect(c, 408, y - 5, 348, 17, PALE)
        for x, value in zip((414, 475, 598, 670),
                            (st.id, base.inch(st.x + layout.rail / 2), st.side, base.inch(st.seat))):
            text(c, x, y, str(value), 9.7)
    supports = " and ".join(base.inch(x + layout.rail / 2) for x in layout.posts)
    copy(c, 408, 229, 348, '<b>Columns:</b> Station / offset / side / rim-seat height.<br/>'
         f'<b>Support centers:</b> {supports} from the left end, viewed from B.<br/>'
         '<b>Rail tops:</b> H1 64", H2 59 1/2", lower tie 34 1/4". '
         'Cleat bottoms 55 1/4". Rim seats 68 1/2" low and 82 1/2" high.',
         9.7, 13.5)
    line(c, 36, 115, 756, 115)
    gap = base.inch(layout.width - (stations[-1].x - stations[0].x))
    copy(c, 36, 99, 710, '<b>Keep all three rails and D continuous.</b> Do not splice a rail or remove the diagonal. '
         f'Modules touching at the ends leave {gap} between their nearest hooks, not 9". '
         'Leave room for bikes and loading; do not assume modules can touch.', 9.7, 13.5)
    c.showPage()


def assembly_page(c, layout):
    page(c, layout, 3, "Assembly and limitations",
         "Prototype only. Verify joints, hooks, stability and actual bike clearances before putting it into service.")
    columns = [
        [
            '<b>Skids and posts.</b> Stack each 72" skid flat. Use 2 1/2" screws at -30, -15, +5, +15, +30" '
            'from skid center. Pair the 61" post plies face-to-face with the wide face toward the rails; '
            'stitch with four 2 1/2" screws at floor heights 13, 26, 47, 54". Center each post on its skid.',
            '<b>Skid braces.</b> Lap a mirrored 45-degree pair on each outboard face. The brace centerline '
            'crosses the post center at 20" above floor. Cut plumb at that center and level 1/2" off floor. '
            'Fit two 3 1/2" screws into the post (7/8" out from its midpoint, 1" above and below the brace centerline) '
            'and two into the top skid ply (17" and 19" from center, at 2 1/4" height).',
            '<b>Rails.</b> Lap H1, H2 and R onto face A of both posts. Keep the 1" gap between '
            'H1 and H2. Through each rail at each post center, drive two screws, one 1" from each long edge. '
            'There are no bearing blocks; the rail/post screws transfer load.',
            '<b>Rear brace.</b> Lay out D at 9" on the left post center and 38" on the right, viewed from B. '
            'Plumb-cut its ends flush with the outer post edges. At each post center put one screw '
            '1" above and one 1" below the brace centerline.',
            '<b>Cleats.</b> Place A cleats in front of the header rails and B cleats behind. Center each '
            'cleat on its station. Drive two screws through each header rail into each cleat from the opposite face, '
            '1" from each long edge of that rail. '
            'Use rated structural screws and follow their manufacturer\'s installation and spacing limits.',
        ],
        [
            '<b>Hooks.</b> A 25 lb Everbilt screw-in hook cannot support a 20 kg (44.1 lb) bike. '
            'Select compatible hardware rated above the actual bike weight for the intended mount, '
            'and check the installed hook does not conflict with the cleat screws. The hook shown in STEP is schematic.',
            '<b>Unverified capacity.</b> Prior simulations do not apply. Closely spaced hooks and an unspliced '
            'rail do not establish strength or stability. Do not load this prototype until the rail span and '
            'overhang, joint and hook capacities, lateral racking and tip-over resistance have been checked.',
            '<b>Actual fit.</b> Check rim/tire fit, handlebar and pedal clearance, wheel swing, ceiling '
            'and loading aisles with the intended bikes. Keep people away from the possible fall zone.',
        ],
    ]
    for x, label, blocks in zip((36, 408), ("WOODWORK", "HARDWARE AND SAFETY"), columns):
        text(c, x, 471, label, 11, A_COL, True)
        y = 453
        for block in blocks:
            y = copy(c, x, y, 344, block, 9.6, 12.8) - 10
        assert y > 45
    c.showPage()


def write_plan(layout, stations, envelope, screws):
    plan = Canvas(str(OUT / f"{layout.stem}-build-plan.pdf"), pagesize=landscape(letter))
    plan.setTitle(f"Freestanding {layout.count}-bike rack - all-2x4 two-support prototype")
    plan.setAuthor("Bike rack design")
    layout_page(plan, layout, stations, envelope)
    cuts_page(plan, layout, stations, screws)
    assembly_page(plan, layout)
    plan.save()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bikes", type=int, choices=(8, 11), default=8)
    layout = EIGHT if parser.parse_args().bikes == 8 else ELEVEN
    wood, hooks, stations = parts(layout)
    if layout == EIGHT:
        write_static(wood, stations)
    envelope, screws = write_design(layout, wood, hooks, stations)
    write_plan(layout, stations, envelope, screws)
