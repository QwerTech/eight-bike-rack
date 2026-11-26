#!/usr/bin/env python3
"""Generate the Rev B rack assemblies and build sheet using build123d and reportlab."""

from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import atan, cos, degrees, hypot, pi, sin, sqrt

from build123d import Color, Compound, Edge, Face, Plane, Solid, Text, Wire, export_step, extrude, import_step
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen.canvas import Canvas

from bike_rack import (
    A_COL, B_COL, BEAM, BRACE, END_POLY, HALF, IN, INK, MUTED, OUT, PALE,
    SKID_LENGTH, STOP_COL, TIMBER, TOP, Station, copy, dim, dot,
    line, poly, prism, rect, solid_box, text, v,
)

FACE_A, FACE_B = 6.5, -2.0
BACKER_BOTTOM = 55.25
RAIL_H = 3.5
LOW_HEADER = 59.5
LOWER_TIE = 34.25
RAILS = (TOP, LOW_HEADER, LOWER_TIE)
LOW_SEAT, HIGH_SEAT, CLEAT_TOP_ALLOWANCE = 68.5, 82.5, 6
FRAME_HEIGHT = HIGH_SEAT + CLEAT_TOP_ALLOWANCE
HOOK_REACH = 3.3
HOOK_RADIUS = .185
RIM_RADIUS, RIM_TUBE = 12.15, .31
TIRE_RADIUS, TIRE_TUBE = 13.5, .82
WHEELBASE = 41.0
SKID_H = 3.0
BRACE_SCREWS = ((.875, 18.125), (.875, 20.125), (17, 2.25), (19, 2.25))
SKID_STITCHES = (-30, -15, 5, 15, 30)
POST_STITCHES = (13, 26, 47, 54)


class RevBStation(Station):
    @property
    def seat(self):
        return HIGH_SEAT if self.high else LOW_SEAT


def station_layout(n):
    return [RevBStation(i + 1, (i - (n - 1) / 2) * 9, "AB"[i % 2],
                        i % 4 in (1, 2)) for i in range(n)]


def spec(n):
    if n == 4:
        posts, rail = [-24.5, 24.5], 54.0
    elif n == 8:
        posts, rail = [-36.0, 0.0, 36.0], 77.0
    else:
        raise ValueError(f"No verified layout for {n} stations")
    return posts, rail, station_layout(n)


def orient(st):
    return (1, FACE_A) if st.side == "A" else (-1, FACE_B)


def rear_diag(a, b):
    m = 29 / (b - a)
    pad = HALF * hypot(1, m)
    x0, x1 = a - HALF, b + HALF
    z0, z1 = 9 - HALF * m, 38 + HALF * m
    return [(x0, z0 - pad), (x1, z1 - pad), (x1, z1 + pad), (x0, z0 + pad)]


def named(shape, label, color=None):
    shape.label = label
    if color:
        shape.color = Color(color)
    return shape


def tube(a, b, radius):
    axis = v(b) - v(a)
    return Solid.make_cylinder(radius * IN, axis.length, Plane(origin=v(a), z_dir=axis))


def storage_hook(st):
    side, face = orient(st)

    def at(x, y, z):
        return v((st.x + side * x, face + side * y, st.seat + z - HOOK_RADIUS))

    path = Edge.make_spline([at(*p) for p in [
        (-.08, .01, 1.03), (-.10, .50, 1.03), (-.816, 1.18, .64),
        (-1.056, 2.6, .13), (-.43, 3.36, 0), (0, HOOK_REACH, 0),
        (.61, 3.24, .13), (1.212, 2.89, .64),
    ]])
    section = Face(Wire.make_circle(HOOK_RADIUS * IN, Plane(origin=path @ 0, z_dir=path % 0)))
    clip = solid_box(st.x-6, face-10 if side==1 else face, st.seat-5, 12, 10, 10)
    return named(Solid.sweep(section, path).cut(clip),
                 f"Hook {st.id} - screw-in envelope", "#354658")


def rack_parts(n):
    return layout_parts(*spec(n))


def layout_parts(posts, rail, slots, *, post_numbers=None):
    wood = []

    def add(shape, name, color=TIMBER):
        wood.append(named(shape, name, color))

    for i, x in zip(post_numbers or range(1, len(posts) + 1), posts):
        outer_sign = -1 if i == 1 else 1
        edge = x + outer_sign * HALF
        for layer in (0, 1):
            add(solid_box(x-HALF, -36, 1.5*layer, 3.5, SKID_LENGTH, 1.5),
                f"F{i}.{layer+1} - 2x4 skid ply")
            add(solid_box(x-HALF, -1.5+1.5*layer, SKID_H, 3.5, 1.5, TOP-SKID_H),
                f"P{i}.{layer+1} - 2x4 post ply")
        for sign, side in ((1, "A"), (-1, "B")):
            add(prism([(edge, y*sign, z) for y, z in END_POLY], (1.5*outer_sign, 0, 0)),
                f"E{i}{side} - 2x4 skid brace", BRACE)
    for z, label, color in [(TOP, "H1 - 2x4 upper header", BEAM),
                            (LOW_HEADER, "H2 - 2x4 lower header", BEAM),
                            (LOWER_TIE, "R - 2x4 lower tie rail", STOP_COL)]:
        add(solid_box(-rail/2, 1.5, z-RAIL_H, rail, 1.5, RAIL_H), label, color)
    for i, (a, b) in enumerate(zip(posts, posts[1:]), 1):
        add(prism([(x, -1.5, z) for x, z in rear_diag(a, b)], (0,-1.5,0)),
            f"D{i} - 2x4 row diagonal", BRACE)
    for st in slots:
        y = 3.0 if st.side == "A" else -2.0
        add(solid_box(st.x-.75, y, BACKER_BOTTOM, 1.5, 3.5, st.seat+CLEAT_TOP_ALLOWANCE-BACKER_BOTTOM),
            f"C{st.id} - 2x4 {'high' if st.high else 'low'} hook cleat")
    return wood, [storage_hook(st) for st in slots]


def bike_pose(st):
    sign, face = orient(st)
    rim_inner = RIM_RADIUS - RIM_TUBE - HOOK_RADIUS
    front_y = TIRE_RADIUS + .06
    front_z = st.seat - HOOK_RADIUS - sqrt(rim_inner**2 - (front_y - HOOK_REACH)**2) + .025
    rear_y = (TIRE_RADIUS - 3.0 if st.side == "A" else TIRE_RADIUS + 1.1)
    dy = front_y - rear_y
    dz = sqrt(WHEELBASE**2 - dy**2)

    def at(lateral, forward, height):
        return (st.x + sign*lateral, face + sign*(rear_y + (dy*forward + dz*height)/WHEELBASE),
                front_z - dz + (dz*forward - dy*height)/WHEELBASE)

    return at


FRAME_SEGMENTS = [
    ((0, 16, -2), (0, 11.4, 13.3), .66, "Seat tube"),
    ((0, 16, -2), (0, 34, 13.2), .83, "Down tube"),
    ((0, 11.4, 13.3), (0, 31.7, 19.25), .59, "Top tube"),
    ((0, 34, 13.2), (0, 31.7, 19.25), .74, "Head tube"),
    ((0, 11.4, 13.3), (0, 9.7, 19.0), .37, "Seatpost"),
    ((0, 8.25, 19), (0, 12.2, 19), .73, "Saddle"),
    ((0, 31.7, 19.25), (0, 34.8, 22.4), .48, "Stem"),
    ((-12, 34.8, 22.4), (12, 34.8, 22.4), .39, "Handlebar"),
    ((-14.2, 33.25, 22.55), (-11.6, 34.8, 22.4), .48, "Left grip"),
    ((14.2, 33.25, 22.55), (11.6, 34.8, 22.4), .48, "Right grip"),
]
for LEFT_RIGHT in (-1, 1):
    FRAME_SEGMENTS.extend([
        ((LEFT_RIGHT*1.52, 0, 0), (LEFT_RIGHT*.37, 11.4, 13.3), .37, "Seat stay"),
        ((LEFT_RIGHT*1.52, 0, 0), (LEFT_RIGHT*.64, 16, -2), .38, "Chain stay"),
        ((LEFT_RIGHT*1.49, WHEELBASE, 0), (LEFT_RIGHT*.56, 34, 13.2), .48, "Fork leg"),
    ])
FRAME_SEGMENTS.extend([
    ((-2.8, 16, -2), (2.8, 16, -2), .43, "Crank spindle"),
    ((2.8, 16, -2), (3.3, 21.85, -2.8), .33, "Right crank"),
    ((-2.8, 16, -2), (-3.3, 10.15, -1.2), .33, "Left crank"),
    ((3.3, 21.85, -2.8), (6.2, 21.85, -2.8), .47, "Right pedal"),
    ((-3.3, 10.15, -1.2), (-6.2, 10.15, -1.2), .47, "Left pedal"),
])


def reference_bike(st):
    at = bike_pose(st)
    bike = [
        named(tube(at(*a), at(*b), r), name, st.color)
        for a, b, r, name in FRAME_SEGMENTS
    ]
    for f, wheel_name in ((0, "Rear"), (WHEELBASE, "Front")):
        plane = Plane(origin=v(at(0, f, 0)), z_dir=(1, 0, 0))
        bike.append(named(Solid.make_torus((TIRE_RADIUS-TIRE_TUBE)*IN, TIRE_TUBE*IN, plane),
                          f"{wheel_name} tire", "#273039"))
        bike.append(named(Solid.make_torus(RIM_RADIUS*IN, RIM_TUBE*IN, plane),
                          f"{wheel_name} rim", "#a4afb9"))
        bike.append(named(tube(at(-1.6, f, 0), at(1.6, f, 0), .54),
                          f"{wheel_name} hub", "#809397"))
        for i in range(10):
            angle = i*pi/5
            a, b = 11.96*cos(angle), 11.96*sin(angle)
            bike.append(named(tube(at(.58*(-1)**i, f, 0), at(0, f+a, b), .045),
                              f"{wheel_name} spoke {i+1}", "#b2bec6"))
    return named(Compound(children=bike), f"Bike {st.id} - {st.side} {'high' if st.high else 'low'}")


def verified_screws(n, wood):
    posts, rail, stations = spec(n)
    fasteners = []

    def screw(origin, direction, length):
        fasteners.append((origin, direction, length))

    for i, x in enumerate(posts):
        s = -1 if i == 0 else 1
        for y in SKID_STITCHES:
            screw((x, y, 3), (0, 0, -1), 2.5)
        for z in POST_STITCHES:
            screw((x, 1.5, z), (0, -1, 0), 2.5)
        for s2 in (-1, 1):
            for y, z in BRACE_SCREWS:
                screw((x+s*(HALF+1.5), s2*y, z), (-s,0,0), 3.5)
        for height in RAILS:
            for z in (height-1, height-RAIL_H+1):
                screw((x, 3, z), (0,-1,0), 3.5)
    for a, b in zip(posts, posts[1:]):
        for x, z in ((a, 9), (b, 38)):
            for dz in (-1, 1):
                screw((x,-3,z+dz), (0,1,0), 3.5)
    for st in stations:
        s, _ = orient(st)
        for height in (TOP, LOW_HEADER):
            for z in (height-1, height-RAIL_H+1):
                screw((st.x, 1.5 if s == 1 else 3.0, z), (0,s,0), 3.5)
    count = tuple(sum(item[2] == length for item in fasteners) for length in (2.5, 3.5))
    assert count == ((18, 48) if n == 4 else (27, 82))
    for start, direction, length in fasteners:
        hits = []
        for depth in (.2, 1.495, 1.505, length-.01):
            point = v(tuple(a+depth*b for a, b in zip(start, direction)))
            members = [p.label for p in wood if p.is_inside(point)]
            assert len(members) == 1, (start, depth, members)
            hits.append(members[0])
        assert hits[0] == hits[1] and hits[1] != hits[2], (start, hits)
    return count


def overlaps(a, b):
    return sum(i.volume for i in (a.intersect(b) or ())) > .03


def frame_width(n):
    posts, _, _ = spec(n)
    return posts[-1] - posts[0] + 2 * (HALF + 1.5)


def dimension_model(posts, rail, slots):
    marks = []

    def label(value, point, right, normal, size=1.9):
        plane = Plane(origin=v(point), x_dir=right, z_dir=normal)
        word = Text(value, size * IN, font="Helvetica")
        for solid in extrude(word, amount=.07 * IN).moved(plane.location).solids():
            marks.append(named(solid, value, "#3565a4"))

    def segment(a, b):
        marks.append(named(tube(a, b, .055), "Dimension line", "#3565a4"))

    width = max(rail, posts[-1] - posts[0] + 2 * (HALF + 1.5))
    front, end = -40, width / 2 + 11
    for a, b, z, value in [(-width/2, width/2, -4, f"{width:g} in frame width"),
                           (-rail/2, rail/2, -9, f"{rail:g} in rails"),
                           (posts[0], posts[1], -14, f"{posts[1]-posts[0]:g} in support centers"),
                           (slots[0].x, slots[-1].x, 103, f"{slots[-1].x-slots[0].x:g} in first to last hook")]:
        segment((a, front, z), (b, front, z))
        for x in (a, b):
            segment((x, front, z-.8), (x, front, z+.8))
        label(value, ((a+b)/2, front, z+1.6 if z>0 else z-2),
              (1,0,0), (0,-1,0))
    for st in slots:
        segment((st.x, front, 102.2), (st.x, front, 103.8))
    label("9 in projected / 18 in same face", (0,front,108), (1,0,0), (0,-1,0))
    segment((end,-36,-4), (end,36,-4))
    for y in (-36,36):
        segment((end,y,-4.8), (end,y,-3.2))
    label("72 in skid depth", (end,0,-6), (0,1,0), (1,0,0))
    segment((end,-40,0), (end,-40,FRAME_HEIGHT))
    for z in (0,LOW_SEAT,HIGH_SEAT,FRAME_HEIGHT):
        segment((end,-40.8,z), (end,-39.2,z))
    for z,value in [(48,f"{FRAME_HEIGHT:g} in frame height"), (LOW_SEAT,f"{LOW_SEAT:g} in low rim seat"),
                    (HIGH_SEAT,f"{HIGH_SEAT:g} in high rim seat")]:
        label(value, (end,-26,z), (0,1,0), (1,0,0), 1.55)
    return named(Compound(children=marks), "Dimensions in inches - hide for woodworking")


def export(n):
    posts, rail, slots = spec(n)
    wood, hooks = rack_parts(n)
    assert all(p.is_valid and p.volume > 0 for p in wood + hooks)
    for a, b in combinations(wood + hooks, 2):
        assert not overlaps(a, b), (a.label, b.label)
    counts = verified_screws(n, wood)
    assert all(q.x-p.x == 9 for p, q in zip(slots, slots[1:]))
    for side in "AB":
        items = [st for st in slots if st.side == side]
        assert all(q.x-p.x == 18 and abs(p.seat-q.seat) == 14 for p, q in zip(items, items[1:]))
    bikes = [reference_bike(st) for st in slots]
    limits = Compound(children=wood).bounding_box().size
    assert all(abs(q/IN-p) < .001 for p, q in zip([frame_width(n), SKID_LENGTH, FRAME_HEIGHT], limits))
    for bike, hook in zip(bikes, hooks):
        assert bike.bounding_box().min.Z > IN
        assert bike.bounding_box().max.Z < 91 * IN
        assert all(p.is_valid for p in bike.solids())
        for p in wood + hooks:
            assert not overlaps(bike, p), (bike.label, p.label)
        front_rim = next(p for p in bike.children if p.label == "Front rim")
        assert hook.distance_to(front_rim) < .02 * IN, (bike.label, hook.label)
    for a, b in combinations(bikes, 2):
        assert not overlaps(a, b), (a.label, b.label)
    rack = Compound(children=[named(Compound(children=wood+hooks), "Rack - wood and schematic hooks"),
                              named(Compound(children=bikes), "Reference bikes - hide for woodworking"),
                              dimension_model(posts, rail, slots)],
                    label=f"{n}-bike rack - Rev B")
    step = OUT / f"{n}-bike-rack-rev-b.step"
    assert export_step(rack, step)
    imported = import_step(step)
    assert len(imported.solids()) == len(rack.solids()) and all(s.is_valid for s in imported.solids())
    assert [part.label.replace(" ", "_") for part in rack.children] == [part.label for part in imported.children]
    print(f"{n} bikes: {len(wood)} wood parts, {len(hooks)} hooks, {len(imported.solids())} STEP solids, "
          f"{counts[0]} short and {counts[1]} long structural screw paths")


def page(c, number, title, sub):
    rect(c, 0, 602, 792, 10, A_COL)
    text(c, 36, 567, "FREESTANDING BIKE RACK   /   REV B", 10, A_COL, True)
    text(c, 36, 535, title, 26, INK, True)
    text(c, 36, 511, sub, 10, MUTED)
    line(c, 36, 495, 756, 495)
    line(c, 36, 39, 756, 39)
    text(c, 36, 24, "INCHES   /   DO NOT SCALE DRAWINGS   /   NOT A LOAD-TESTED ASSEMBLY", 8, MUTED)
    text(c, 755, 24, f"{number} / 4", 8, MUTED, align="right")


def row_view(c, n, cx, cy, scale):
    posts, rail, slots = spec(n)

    def at(x, z):
        return (cx+x*scale, cy+z*scale)

    for a, b in zip(posts, posts[1:]):
        poly(c, [at(x,z) for x,z in rear_diag(a,b)], BRACE, MUTED)
    for x in posts:
        rect(c, *at(x-HALF,0), 3.5*scale, TOP*scale, TIMBER, INK)
    for h in RAILS:
        rect(c, *at(-rail/2,h-RAIL_H), rail*scale, RAIL_H*scale, BEAM, INK)
    for st in slots:
        rect(c, *at(st.x-.75,BACKER_BOTTOM), 1.5*scale, (st.seat+CLEAT_TOP_ALLOWANCE-BACKER_BOTTOM)*scale,
             "#bde8df" if st.side == "A" else "#dee5fa", st.color)
        dot(c, *at(st.x,st.seat), 2.6, st.color)
    for a, b in zip(slots, slots[1:]):
        dim(c, at(a.x,101), at(b.x,101), '9"', at(a.x,a.seat+6), at(b.x,b.seat+6))
    for a, b in zip(posts, posts[1:]):
        dim(c, at(a,-7), at(b,-7), f'{b-a:g}"', at(a,0), at(b,0))


def parked_bike(c, cx, cy, scale, st):
    at = bike_pose(st)

    def p(value):
        _, y, z = at(*value)
        return (cx+y*scale, cy+z*scale)

    for f in (0, WHEELBASE):
        center = p((0, f, 0))
        c.setStrokeColor(HexColor(st.color))
        c.setLineWidth(1.6)
        c.circle(*center, TIRE_RADIUS*scale, stroke=1, fill=0)
        for i in range(10):
            a = i*pi/5
            line(c, *center, center[0]+TIRE_RADIUS*scale*cos(a), center[1]+TIRE_RADIUS*scale*sin(a),
                 st.color, .35)
        dot(c, *center, 1.5, INK)
    for a, b, _, _ in FRAME_SEGMENTS:
        line(c, *p(a), *p(b), st.color, 2.0)


def overview(c):
    page(c, 1, "Eight-bike rack, all 2x4s",
         "9-inch hook pitch across the row; 18 inches on each side. Keep both loading aisles accessible.")
    text(c, 36, 471, "8-BIKE ROW LAYOUT / AS SEEN FROM SIDE B", 11, INK, True)
    row_view(c, 8, 225, 148, 2.77)
    text(c, 36, 110, '8 bikes: three braced frames, two 36" bays, 63" between outer hooks.', 9.8)
    text(c, 36, 93, 'Repeat A low, B high, A high, B low across the row.', 9.8)
    text(c, 36, 76, 'Bare frame: 78 1/2" wide x 72" deep x 88 1/2" high.', 9.8)
    text(c, 36, 59, 'With reference bikes: about 92" wide x 82" deep x 91" high.', 9.5, MUTED)
    line(c, 435, 76, 435, 474)
    text(c, 455, 471, "END VIEW / REFERENCE BIKES", 11, INK, True)
    cx, cy, sc = 607, 124, 3.05
    rect(c, cx-36*sc, cy, 72*sc, 3*sc, TIMBER, INK)
    rect(c, cx-1.5*sc, cy+3*sc, 3*sc, 61*sc, TIMBER, INK)
    for side in (-1, 1):
        poly(c, [(cx+side*y*sc, cy+z*sc) for y,z in END_POLY], BRACE)
    for h in RAILS:
        rect(c, cx+1.5*sc, cy+(h-RAIL_H)*sc, 1.5*sc, RAIL_H*sc, BEAM, INK)
    for st in (spec(8)[2][0], spec(8)[2][1]):
        parked_bike(c, cx, cy, sc, st)
        side, face = orient(st)
        rect(c, cx+(3 if side==1 else -2)*sc, cy+BACKER_BOTTOM*sc, 3.5*sc,
             (st.seat+CLEAT_TOP_ALLOWANCE-BACKER_BOTTOM)*sc, TIMBER, INK)
        dot(c, cx+(face+side*HOOK_REACH)*sc, cy+st.seat*sc, 2.5, st.color)
    text(c, 480, 442, "B / HIGH", 9, B_COL, True)
    text(c, 708, 442, "A / LOW", 9, A_COL, True)
    copy(c, 455, 106, 300, 'The parked dimensions do not include room to lift and walk. '
         'Check the clearances using your actual bikes. In Onshape, hide the <b>Reference bikes</b> and '
         '<b>Dimensions in inches</b> subassemblies to work on the rack.', 9.4, 12)
    c.showPage()


STOCK_CENTS = {8: 418, 10: 597}
CUT_STOCK = [(8, 4, "F L"), (8, 2, "F"), (8, 4, "P E"), (8, 2, "P U"),
             (8, 3, "H"), (10, 2, "D U E")]


def inch(value):
    whole = int(value)
    rest = Fraction(value - whole)
    return f'{whole}{f" {rest}" if rest else ""}"'


def stock(c):
    page(c, 2, "Cut list and station dimensions",
         "All wood is nominal 2x4 (actual 1 1/2 x 3 1/2 in). No 4x4, 2x8 or sheet goods.")
    posts, rail, slots = spec(8)
    amounts = {"F": SKID_LENGTH, "P": TOP-SKID_H, "H": rail,
               "L": LOW_SEAT+CLEAT_TOP_ALLOWANCE-BACKER_BOTTOM,
               "U": HIGH_SEAT+CLEAT_TOP_ALLOWANCE-BACKER_BOTTOM,
               "E": 31.5, "D": 54}
    stock_counts, part_counts = Counter(), Counter()
    text(c, 36, 471, "BOARD-BY-BOARD CUT MAP", 11, A_COL, True)
    text(c, 408, 471, "HOOK LAYOUT / AS SEEN FROM SIDE B", 11, A_COL, True)
    text(c, 40, 448, "BUY", 9.5, INK, True)
    text(c, 115, 448, "CUT FROM EACH BOARD", 9.5, INK, True)
    for i, (feet, count, ids) in enumerate(CUT_STOCK):
        codes = ids.split()
        stock_counts[feet] += count
        for code in codes:
            part_counts[code] += count
        assert .125 + sum(amounts[code]+.125 for code in codes) <= feet * 12
        y = 427-i*21
        if i % 2 == 0:
            rect(c, 36, y-6, 344, 20, PALE)
        cuts = "  +  ".join(f"{code} {inch(amounts[code])}" for code in codes)
        text(c, 40, y, f"{count} x {feet}-ft", 10, INK, True)
        text(c, 115, y, cuts, 10)
    assert part_counts == {"F": 6, "P": 6, "H": 3, "L": 4, "U": 4, "E": 6, "D": 2}
    cost = sum(qty * STOCK_CENTS[size] for size, qty in stock_counts.items()) / 100
    text(c, 36, 298, f"Buy {stock_counts[8]} x 8-ft + {stock_counts[10]} x 10-ft: C${cost:.2f} lumber",
         10, INK, True)
    copy(c, 36, 282, 344,
         '<b>Cut key:</b> F skid ply, P post ply, H full-width rail (H1/H2/R), '
         'L low cleat, U high cleat, D row diagonal blank, E skid brace blank.<br/>'
         '<b>Kerf:</b> Allow 1/8" per cut and for end trim. The 10-ft pattern is tight; measure before cutting.',
         9.5, 13)
    copy(c, 36, 209, 344, '<b>Home Depot Kitchener West pickup:</b> '
         '<link href="https://www.homedepot.ca/product/1000112108" color="#08736f">8-ft C$4.18</link> and '
         '<link href="https://www.homedepot.ca/product/1000100158" color="#08736f">10-ft C$5.97</link> per board. '
         'Prices exclude tax and hardware.', 9.5, 13)
    text(c, 36, 156, '82 x 3 1/2" and 27 x 2 1/2" structural screws; 8 hooks.', 9.5)
    columns = (412, 476, 606, 670)
    for x, heading in zip(columns, ("STATION", "FROM LEFT RAIL END", "SIDE", "RIM SEAT")):
        text(c, x, 448, heading, 9, INK, True)
    for i, st in enumerate(slots):
        y = 427-i*18
        if i % 2 == 0:
            rect(c, 408, y-5, 348, 17, PALE)
        for x, value in zip(columns, (str(st.id), inch(st.x+rail/2), st.side, inch(st.seat))):
            text(c, x, y, value, 9.5)
    supports = ", ".join(inch(x+rail/2) for x in posts)
    copy(c, 408, 274, 348, f'<b>Support centers:</b> {supports} from the same left end '
         f'({inch(posts[1]-posts[0])} apart). Rails extend {inch(rail/2-abs(posts[-1])-HALF)} beyond each outer post.<br/>'
         f'<b>Rail tops:</b> {inch(TOP)}, {inch(LOW_HEADER)} and {inch(LOWER_TIE)}, all on the A face.<br/>'
         f'<b>Cleat bottoms:</b> {inch(BACKER_BOTTOM)} above the floor on both faces.', 9.5, 13)
    line(c, 36, 122, 756, 122)
    copy(c, 36, 107, 720,
         '<b>Keep the rails continuous.</b> Do not substitute a butt joint in any 77" rail. Two separate racks '
         'touching leave 15 1/2" between their nearest hooks, not 9". Check actual end-bike and aisle clearance '
         'before positioning multiple racks.', 9.7, 13.2)
    c.showPage()


def assembly(c):
    page(c, 3, "Assembly and hook fit",
         "Use dry, straight No. 2 or better stock, clear of knots at the joints. Test fit and stability before full use.")
    text(c, 36, 474, "WOODWORK", 11, A_COL, True)
    text(c, 408, 474, "HOOKS AND BIKES", 11, A_COL, True)
    left = [
        '<b>1. Build the plies.</b> Stack each 2x4 skid flat for a 3 1/2" wide x 3" tall base. '
        'Stitch the plies from the top with five 2 1/2" structural screws on the centerline, at '
        '-30, -15, +5, +15 and +30" from center. Pair the post plies face-to-face, keeping the wide face '
        'toward the rail. Use four 2 1/2" screws at floor heights 13, 26, 47 and 54".',
        '<b>2. Fit E braces.</b> Center the post on the skid. Lap a mirrored 45-degree pair on one x-face of '
        'each frame (outboard on end frames; right side on the middle frame, viewed from B). '
        'Centerlines cross the middle of the post at 20" above floor. '
        'Cut ends plumb at that center and level 1/2" off floor; long edge about 31.08". On each brace, '
        'drive two 3 1/2" screws into the post 7/8" out from the midpoint and 1" above/below the diagonal '
        'centerline; two into the top skid ply at floor height 2 1/4", 17" and 19" from center.',
        '<b>3. Tie the row together.</b> Lap all three rails onto the A face, and each D onto the B face. '
        'For D, the diagonal centerline is 9" at the left post center and 38" at the right; left and right '
        'are viewed from B. Plumb-cut ends flush with the posts. Screw D through each post centerline '
        '1" above/below the diagonal centerline. Use two 3 1/2" screws per rail/post lap: one 1" from each long edge.',
        '<b>4. Fasten the cleats.</b> Set each 2x4 on edge (1 1/2" visible width, 3 1/2" depth). '
        'Put A cleats in front of H1/H2 and B cleats behind. Use two 3 1/2" screws from each rail into each cleat '
        'from the opposite face, same pattern as step 3. Use rated structural screws and follow their instructions.',
    ]
    right = [
        '<b>Match the hardware.</b> Home Depot lists the <link href="https://www.homedepot.ca/product/'
        'everbilt-5-16-x-5-in-screw-in-bike-hook-25lb/1000827202" color="#08736f">Everbilt 5/16 x 5 in hook</link> '
        'at <b>25 lb maximum</b> and lists horizontal and vertical installation. This plan uses face mounting: '
        'center the shank in the 1 1/2" face of the cleat and into its 3 1/2" depth, not into end grain or the '
        '1 1/2"-thick rail. Follow the packaging for pilot hole and seating, and keep it clear of framing screws.',
        '<b>Weigh bikes as stored.</b> Do not use a 25 lb hook on a heavier bike. For heavier bikes use a suitably '
        'rated, compatible hook with an approved wood-stud mount; changing hook type or load calls for a fit and '
        'stability recheck. The STEP hook is schematic. Mark the real hook from the specified rim-seat height, '
        'not from the model shank. Confirm the hook cradles the rim with room for the tire and no contact with spokes.',
        '<b>Test the tight spacing.</b> Hooks are 18" apart on the same side. Check ceiling and rear tire clearance, '
        'bars, levers and pedals through the whole loading motion. Check whether rear tires can swing into bikes '
        'opposite; the lower rail does not restrain every wheel. Leave an incompatible station empty.',
        '<b>Keep the rack freestanding only on a level, grippy floor.</b> Keep the full skids and all braces. '
        'Use the staged load check on page 4 before storing bikes. Keep both approaches clear, and do not use '
        'freestanding where children may climb or people can bump it.',
    ]
    for x, blocks in [(36,left),(408,right)]:
        y = 456
        for block in blocks:
            y = copy(c, x, y, 344, block, 9.5, 12.8)-8
        assert y > 45
    c.showPage()


def load_check(c):
    page(c, 4, "Simple service-load check",
         "Use the loads you actually plan to store. This is a shakedown, not a proof test or a rack rating.")
    blocks = [
        '<b>1. Set up.</b> Assemble all braces and set the rack on its intended level, grippy floor. With a helper, '
        'keep the fall zone clear and use an independent, suitably rated anti-tip restraint that stays slack in '
        'normal loading. Do not attempt a loaded freestanding check if you cannot control a fall. Mark the foot '
        'positions on the floor and note the unloaded position of the rail against a fixed reference.',
        '<b>2. Add weight gradually.</b> Weigh each bike as stored, including accessories. For a preliminary '
        'downward-load check, use a secured water container and rated sling seated in the hook cradle; keep the '
        'container just off the floor and include it and the sling in the weight. Apply the planned load slowly; '
        'never exceed 25 lb on an Everbilt hook. Jugs do not reproduce the way bikes lean, swing or load the rack.',
        '<b>3. Check one side at a time.</b> Start on an outer hook, then load the rest of that side one position '
        'at a time. Unload and repeat on the other side. Then check both sides loaded, and unload one at a time. '
        'Pause and observe at each stage. Do not push or pull the rack to see when it tips.',
        '<b>4. Repeat with actual bikes.</b> Use the same staged sequence with the intended bikes. Check clearance '
        'while lifting and removing, as well as parked. Stop if a foot lifts, the rack slides or continues to lean, '
        'a hook turns, a joint opens, wood splits, or movement remains after unloading. Keep people clear and '
        'unload safely before investigating. Recheck the hooks and joints after initial use.',
    ]
    y = 477
    for block in blocks:
        y = copy(c, 36, y, 720, block, 10.1, 13.8)-11
    line(c, 36, y+3, 756, y+3)
    y = copy(c, 36, y-9, 720,
             '<b>Tools:</b> A scale, tape measure and simple spreadsheet are enough. Log the hook numbers, '
             'weight per hook, rail movement under load, joint/foot observations and any movement after unloading. '
             '<link href="https://cad.onshape.com/help/Content/Assembly/simulation.htm" color="#08736f">'
             'Onshape Simulation</link> can estimate member bending with suitable materials and connections; '
             'fixing the feet in the model hides the tip risk and does not check the actual screw joints.',
             10, 13.8)
    assert y > 45
    c.showPage()


def write_plan():
    path = OUT / "8-bike-rack-rev-b-build-plan.pdf"
    plan = Canvas(str(path), pagesize=landscape(letter))
    plan.setTitle("Freestanding eight-bike rack - Rev B")
    overview(plan)
    stock(plan)
    assembly(plan)
    load_check(plan)
    plan.save()
    return path


if __name__ == "__main__":
    export(8)
    write_plan()
