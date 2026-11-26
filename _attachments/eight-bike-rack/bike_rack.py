#!/usr/bin/env python3
"""Generate the bike rack STEP and build drawings. Needs build123d and reportlab."""

from dataclasses import dataclass
from itertools import combinations
from math import hypot, sqrt
from pathlib import Path

from build123d import (
    Color, Compound, Edge, Face, Plane, Solid, Vector, Wire, export_step, import_step,
)
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

OUT = Path(__file__).resolve().parent
IN = 25.4
POST = 24.5
HALF = 1.75
FACE_A, FACE_B = 6.75, -1.75
TOP, STOP = 64.0, 28.25
RAIL_H = 7.25
BACKER_BOTTOM = 55.25
RAIL_LENGTH, SKID_LENGTH = 54.0, 72.0
BRACE_TRIM, BRACE_SUM = 0.5, 20.0
BRACE_M = 29 / (2 * POST)
END_POLY = [
    (0, BRACE_SUM - HALF * sqrt(2)),
    (BRACE_SUM - HALF * sqrt(2) - BRACE_TRIM, BRACE_TRIM),
    (BRACE_SUM + HALF * sqrt(2) - BRACE_TRIM, BRACE_TRIM),
    (0, BRACE_SUM + HALF * sqrt(2)),
]
REAR_OUT = POST + HALF

INK, MUTED, RULE = "#203346", "#496075", "#cbd8e1"
TIMBER, BEAM, BRACE, STOP_COL = "#e3bc87", "#d9a570", "#bd8858", "#deb885"
A_COL, B_COL, PALE = "#08736f", "#445b99", "#edf3f7"


@dataclass(frozen=True)
class Station:
    id: int
    x: float
    side: str
    high: bool

    @property
    def seat(self):
        return 88.5 if self.high else 74.5

    @property
    def color(self):
        return A_COL if self.side == "A" else B_COL


STATIONS = (
    Station(1, -13.5, "A", False),
    Station(2, -4.5, "B", True),
    Station(3, 4.5, "A", True),
    Station(4, 13.5, "B", False),
)


def v(point):
    return Vector(*(a * IN for a in point))


def solid_box(x, y, z, dx, dy, dz):
    return Solid.make_box(dx * IN, dy * IN, dz * IN, Plane(origin=v((x, y, z))))


def prism(points, delta):
    face = Face(Wire.make_polygon([v(point) for point in points], close=True))
    return Solid.extrude(face, v(delta))


def rear_z(x):
    return 9 + (x + POST) * BRACE_M


def rear_poly():
    offset = HALF * hypot(1, BRACE_M)
    return [
        (-REAR_OUT, rear_z(-REAR_OUT) - offset),
        (REAR_OUT, rear_z(REAR_OUT) - offset),
        (REAR_OUT, rear_z(REAR_OUT) + offset),
        (-REAR_OUT, rear_z(-REAR_OUT) + offset),
    ]


def hook(station):
    sign = 1 if station.side == "A" else -1
    face = FACE_A if sign == 1 else FACE_B
    seat = station.seat

    def at(x, y, z):
        return (station.x + sign * x, face + sign * y, seat + z)

    # Schematic hardware only: nominal envelope and attachment face, not a drill template.
    plate = [(-.60, -10.65), (.60, -10.65), (1.66, -8.67), (1.66, -5.15),
             (.48, -3.1), (-.48, -3.1), (-1.66, -5.15), (-1.66, -8.67)]
    base = prism([at(x, 0, z) for x, z in plate], (0, sign * .18, 0))
    path = Edge.make_spline([v(at(*p)) for p in [
        (-.32, .17, -3.38), (-.65, .71, -2.44), (-1.17, 1.81, -.93),
        (-1.15, 3.04, -.04), (-.54, 4.55, .07), (.39, 4.88, -.01),
        (1.22, 4.20, -.26),
    ]])
    profile = Face(Wire.make_circle(.17 * IN, Plane(
        origin=path @ 0, z_dir=path % 0,
    )))
    body = base.fuse(Solid.sweep(profile, path))
    assert isinstance(body, Solid), f"Station {station.id}: disconnected hook"
    return body


def parts():
    members = []

    def add(label, solid, color):
        solid.label = label
        solid.color = Color(color)
        members.append(solid)

    for sign, side in [(-1, "left"), (1, "right")]:
        x = sign * POST
        add(f"F - 4x4 skid, {side}", solid_box(
            x - HALF, -SKID_LENGTH / 2, 0, 2 * HALF, SKID_LENGTH, 2 * HALF), TIMBER)
        add(f"P - 4x4 post, {side}", solid_box(
            x - HALF, -HALF, 2 * HALF, 2 * HALF, 2 * HALF, TOP - 2 * HALF), TIMBER)
        outer_side = sign * (POST + HALF)
        for direction, face in [(1, "A"), (-1, "B")]:
            add(f"E - 2x4 end brace, {side} to {face}", prism(
                [(outer_side, direction * y, z) for y, z in END_POLY],
                (sign * 1.5, 0, 0),
            ), BRACE)
    for name, height, color in [("H - 2x8 hook header", TOP, BEAM),
                                ("R - 2x8 rear tire stop", STOP, STOP_COL)]:
        add(name, solid_box(-RAIL_LENGTH / 2, HALF, height - RAIL_H,
                            RAIL_LENGTH, 1.5, RAIL_H), color)
    add("D - 2x4 rear diagonal", prism(
        [(x, -HALF, z) for x, z in rear_poly()], (0, -1.5, 0)), BRACE)
    for station in STATIONS:
        code = "U" if station.high else "L"
        y = FACE_A - 2 * HALF if station.side == "A" else FACE_B
        add(f"{code}{station.id} - 4x4 cleat, Side {station.side}", solid_box(
            station.x - HALF, y, BACKER_BOTTOM, 2 * HALF, 2 * HALF,
            station.seat + 6 - BACKER_BOTTOM), TIMBER)
    for station in STATIONS:
        add(f"Hook {station.id} - schematic", hook(station), station.color)
    return members


def write_and_check_step(members):
    assert len(members) == 19
    assert all(p.is_valid and p.volume > 0 for p in members)
    for a, b in combinations(members, 2):
        shared = a.intersect(b) or []
        assert sum(piece.volume for piece in shared) < 0.01, (a.label, b.label)
    rack = Compound(label="Four-bike rack - 9 inch centers", children=members)
    path = OUT / "four-bike-rack.step"
    assert export_step(rack, path)
    readback = import_step(path)
    solids = readback.solids()
    assert len(solids) == 19 and all(p.is_valid for p in solids)
    limits = readback.bounding_box().size
    assert all(abs(n / IN - m) < .001 for n, m in zip(limits, [55.5, 72, 94.5]))
    assert all(b.x - a.x == 9 for a, b in zip(STATIONS, STATIONS[1:]))
    for side in ("A", "B"):
        first, second = [station for station in STATIONS if station.side == side]
        assert second.x - first.x == 18 and abs(first.seat - second.seat) == 14
    wood_volume = sum(p.volume for p in members[:15]) / IN**3 / 1728
    print(f"STEP: {len(solids)} valid, non-overlapping solids; 55.5 x 72 x 94.5 in")
    print(f"Wood volume: {wood_volume:.2f} ft^3; at 24-32 lb/ft^3: "
          f"{wood_volume * 24:.0f}-{wood_volume * 32:.0f} lb")


def text(c, x, y, value, size=10, color=INK, bold=False, align="left"):
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.setFillColor(HexColor(color))
    draw = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}
    draw[align](x, y, value)


def copy(c, x, top, width, value, size=10.4, leading=14.1):
    style = ParagraphStyle("body", fontName="Helvetica", fontSize=size, leading=leading,
                           textColor=HexColor(INK))
    p = Paragraph(value, style)
    _, height = p.wrap(width, 550)
    p.drawOn(c, x, top - height)
    return top - height


def line(c, x1, y1, x2, y2, color=RULE, width=.7, dash=None):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.setDash(dash or [])
    c.line(x1, y1, x2, y2)
    c.setDash([])


def rect(c, x, y, w, h, color, outline=None):
    c.setFillColor(HexColor(color))
    c.setStrokeColor(HexColor(outline or color))
    c.setLineWidth(.65)
    c.rect(x, y, w, h, fill=1, stroke=bool(outline))


def poly(c, points, color, outline=INK):
    path = c.beginPath()
    path.moveTo(*points[0])
    for point in points[1:]:
        path.lineTo(*point)
    path.close()
    c.setFillColor(HexColor(color))
    c.setStrokeColor(HexColor(outline))
    c.setLineWidth(.66)
    c.drawPath(path, fill=1, stroke=1)


def dot(c, x, y, r, color):
    c.setFillColor(HexColor(color))
    c.circle(x, y, r, stroke=0, fill=1)


def dim(c, a, b, label, extension_a=None, extension_b=None):
    ax, ay = a
    bx, by = b
    if extension_a:
        line(c, *extension_a, ax, ay)
    if extension_b:
        line(c, *extension_b, bx, by)
    line(c, ax, ay, bx, by, MUTED)
    for x, y in (a, b):
        line(c, x - 2.5, y - 2.5, x + 2.5, y + 2.5, MUTED)
    if ay == by:
        text(c, (ax + bx) / 2, ay + 4, label, 8.5, MUTED, align="center")
    else:
        text(c, ax - 5, (ay + by) / 2 - 3, label, 8.5, MUTED, align="right")


def page(c, number, kicker, title, sub):
    rect(c, 0, 602, 792, 10, A_COL)
    text(c, 36, 567, kicker, 10, A_COL, True)
    text(c, 36, 536, title, 27, INK, True)
    text(c, 36, 515, sub, 10.5, MUTED)
    line(c, 36, 495, 756, 495)
    line(c, 36, 39, 756, 39)
    text(c, 36, 24, "4-BIKE RACK  /  REV A  /  INCHES  /  DO NOT SCALE DRAWINGS", 8, MUTED)
    text(c, 756, 24, f"{number} / 3", 8, MUTED, align="right")


def elevation(c, cx, cy, scale):
    def at(x, z):
        return (cx + x * scale, cy + z * scale)

    def block(x, z, w, h, color):
        rect(c, *at(x, z), w * scale, h * scale, color, INK)

    for x in (-POST, POST):
        block(x - HALF - 1.5 if x < 0 else x + HALF, .5, 1.5, 22, BRACE)
        block(x - HALF, 0, 3.5, 3.5, TIMBER)
        block(x - HALF, 3.5, 3.5, TOP - 3.5, TIMBER)
    poly(c, [at(x, z) for x, z in rear_poly()], BRACE, MUTED)
    for station in STATIONS:
        if station.side == "B":
            block(station.x - HALF, BACKER_BOTTOM, 3.5,
                  station.seat + 6 - BACKER_BOTTOM, "#dee5fa")
    block(-27, STOP - RAIL_H, 54, RAIL_H, STOP_COL)
    block(-27, TOP - RAIL_H, 54, RAIL_H, BEAM)
    for station in STATIONS:
        if station.side == "A":
            block(station.x - HALF, BACKER_BOTTOM, 3.5,
                  station.seat + 6 - BACKER_BOTTOM, "#bde8df")
        x, z = at(station.x, station.seat)
        dot(c, x, z, 3.6, station.color)
        text(c, x, z + 10, str(station.id), 9, station.color, True, "center")
    line(c, *at(-31, 0), *at(31, 0), MUTED)
    dim(c, at(-27, -5), at(27, -5), '54" rail', at(-27, 0), at(27, 0))
    for a, b in zip(STATIONS, STATIONS[1:]):
        dim(c, at(a.x, 100), at(b.x, 100), '9"',
            at(a.x, a.seat + 4), at(b.x, b.seat + 4))


def end_elevation(c, cx, cy, scale):
    def at(y, z):
        return (cx + y * scale, cy + z * scale)

    def block(y, z, w, h, color):
        rect(c, *at(y, z), w * scale, h * scale, color, INK)

    block(-36, 0, 72, 3.5, TIMBER)
    block(-HALF, 3.5, 3.5, TOP - 3.5, TIMBER)
    for z, color in [(TOP, BEAM), (STOP, STOP_COL)]:
        block(HALF, z - RAIL_H, 1.5, RAIL_H, color)
        line(c, *at(3.25, z), *at(8.5, z), MUTED)
        text(c, *at(9.5, z - .9), f'{z:g}" rail top', 8, MUTED)
    for side, x, color, fill in [
        ("B", FACE_B, B_COL, "#dee5fa"), ("A", FACE_A - 3.5, A_COL, "#bde8df"),
    ]:
        block(x, BACKER_BOTTOM, 3.5, 94.5 - BACKER_BOTTOM, fill)
        hook_dir = 1 if side == "A" else -1
        face = FACE_A if side == "A" else FACE_B
        for h in (74.5, 88.5):
            line(c, *at(face, h - 2.6), *at(face + hook_dir * 4.6, h), color, 1.5)
        text(c, *at(hook_dir * 25, 82), f"Side {side}", 9, color, True, "center")
    for sign in (-1, 1):
        poly(c, [at(sign * y, z) for y, z in END_POLY], BRACE)
    dim(c, at(-36, -5), at(36, -5), '72" skid', at(-36, 0), at(36, 0))
    dim(c, at(-39, 0), at(-39, 94.5), '94 1/2"', at(-36, 0), at(FACE_B, 94.5))


def layout_page(c):
    page(c, 1, "DESIGN / 01", "Freestanding vertical bike rack",
         "Four front-wheel hooks. Alternating loading faces preserve 9-inch centers across the rack.")
    text(c, 37, 473, "SIDE A ELEVATION", 10.5, INK, True)
    text(c, 37, 457, "Side B stations and rear brace also shown.", 9, MUTED)
    text(c, 337, 473, "END ELEVATION", 10.5, INK, True)
    text(c, 337, 457, "Two identical braced skid assemblies.", 9, MUTED)
    elevation(c, 175, 113, 3.18)
    end_elevation(c, 475, 113, 3.18)

    left = 617
    rect(c, left, 136, 139, 313, PALE)
    text(c, left + 10, 428, "HOOK SCHEDULE", 10, INK, True)
    text(c, left + 10, 411, "X from left end of 54\" rail,", 8.3, MUTED)
    text(c, left + 10, 399, "looking at Side A.", 8.3, MUTED)
    text(c, left + 10, 378, "ID / FACE", 8, MUTED, True)
    text(c, left + 82, 378, "X", 8, MUTED, True, "right")
    text(c, left + 128, 378, "RIM SEAT", 8, MUTED, True, "right")
    for i, station in enumerate(STATIONS):
        y = 360 - i * 22
        line(c, left + 10, y - 7, left + 128, y - 7)
        text(c, left + 10, y, f"{station.id}  /  {station.side}", 9, station.color, True)
        text(c, left + 82, y, f'{station.x + 27:g}"', 9, align="right")
        text(c, left + 128, y, f'{station.seat:g}"', 9, align="right")
    copy(c, left + 10, 268, 118, '<b>18"</b> between hooks on the same side; '
         '<b>14"</b> of vertical stagger. Rim seat height is above the floor, not the screw location.', 9, 12.5)
    copy(c, left + 10, 191, 118, '<b>Wood envelope</b><br/>55 1/2" W x 72" D<br/>x 94 1/2" H', 9.4, 12.4)
    copy(c, 37, 74, 710, '<b>Onshape:</b> Create &gt; Import files &gt; select the STEP &gt; Import to a single document. '
         'Use Z up. The wood members are separate solids; hook shapes are schematic and screws are not modeled.', 9, 12)
    c.showPage()


def cuts_page(c):
    page(c, 2, "FABRICATION / 02", "Cut list and brace layout",
         "Six stock boards. All straight members are square-cut; only the five braces need miters.")
    left, top = 36, 474
    text(c, left, top, "BUY AND CUT", 11, INK, True)
    cut_rows = [
        ("2 x 4x4 x 12 ft", 'Each: F 72" skid + P 60 1/2" post'),
        ("1 x 4x4 x 12 ft", '2 x L 25 1/4" low cleat + 2 x U 39 1/4" high cleat'),
        ("1 x 2x8 x 10 ft", 'H and R: two 54" rails'),
        ("2 x 2x4 x 8 ft", 'First: 3 x E (31 1/2" blanks); second: 1 x E + 1 x D (63 1/2" blank)'),
    ]
    for i, (stock, cuts) in enumerate(cut_rows):
        row = 453 - i * 25
        if i % 2 == 0:
            rect(c, left, row - 8, 720, 24, PALE)
        text(c, left + 8, row, stock, 10, INK, True)
        text(c, left + 140, row, cuts, 10)
    copy(c, left, 356, 720,
         'Use straight, dry No. 2 or better lumber, free of splits and large knots at the joints. '
         'Actual stock: 4x4 = 3 1/2" square; 2x8 = 1 1/2" x 7 1/4"; 2x4 = 1 1/2" x 3 1/2". '
         'Check actual length and leave saw kerf, especially on the brace stock.', 9.5, 13.1)

    text(c, 36, 302, "E / FOUR SKID BRACES", 11, INK, True)
    text(c, 424, 302, "D / ONE REAR DIAGONAL", 11, INK, True)

    def e(y, z):
        return 93 + 8.2 * y, 92 + 8.2 * z

    rect(c, *e(-1.75, 0), 26 * 8.2, 3.5 * 8.2, TIMBER, INK)
    rect(c, *e(-1.75, 3.5), 3.5 * 8.2, 20.5 * 8.2, TIMBER, INK)
    poly(c, [e(y, z) for y, z in END_POLY], BRACE)
    line(c, *e(0, 20), *e(19.5, .5), "#ffffff", .85, [4, 3])
    for p in ((.875, 18.125), (.875, 20.125), (17, 2.0), (19, 2.0)):
        dot(c, *e(*p), 2.35, INK)
    text(c, 115, 252, 'Centerline at post: 20" above floor', 9, MUTED)
    text(c, 114, 132, 'Cut 1/2" above floor', 8.6, MUTED)
    copy(c, 279, 237, 110,
         '<b>Post screws:</b> 7/8" out from post center, 1" above and below the diagonal centerline.<br/><br/>'
         '<b>Skid screws:</b> 2" above floor, 17" and 19" from post center.', 8.6, 11.6)
    text(c, 36, 67, 'Two 45-degree cuts; opposite slopes. Long edge: 31.08".', 9)

    def d(x, z):
        return 586 + 5.25 * x, 91 + 4.0 * z

    for x in (-POST, POST):
        rect(c, *d(x - HALF, 0), 3.5 * 5.25, 44 * 4, TIMBER, INK)
    poly(c, [d(x, z) for x, z in rear_poly()], BRACE)
    line(c, *d(-POST, 9), *d(POST, 38), "#ffffff", .85, [4, 3])
    for x in (-POST, POST):
        for dz in (-1, 1):
            dot(c, *d(x, rear_z(x) + dz), 2.35, INK)
    text(c, *d(-POST + 3.4, 5), '9" center near left post', 8.6, MUTED)
    text(c, *d(POST - 3.4, 42), '38" center near right post', 8.6, MUTED, align="right")
    text(c, 424, 78, 'Viewed from Side A, through the rack.', 8.6, MUTED)
    text(c, 424, 62, 'Parallel cuts, 30.6 degrees off square; long edges about 61".', 9)
    c.showPage()


def assembly_page(c):
    page(c, 3, "ASSEMBLY / 03", "Fasteners, assembly and fit",
         "For up to four standard adult bikes; design assumption of 35 lb per bike, not a tested rack rating.")
    text(c, 36, 473, "HARDWARE", 11, A_COL, True)
    copy(c, 36, 455, 718,
         '<b>44 structural wood screws</b> (buy one 50-pack): 0.160" x 3 1/2" Simpson SDWS Framing '
         'SDWS16312Q or equivalent with published side-grain load data. No drywall or general-purpose deck screws. '
         '<b>Four fixed, padded front-wheel hooks</b> with included wood-stud screws; the drawing is sized around '
         '<link href="https://designbydelta.com/products/heavy-duty-single-bike-wall-mount" color="#08736f">'
         'Delta RS4007B</link> (40 lb hook rating; up to 2.5" tire, subject to rim fit). '
         'Use the actual backplate to mark the pilot holes; follow the hook and structural screw makers\' instructions.')
    text(c, 36, 383, "Estimated empty weight: about 96-128 lb, depending on lumber species and moisture.", 9.5, MUTED)
    line(c, 36, 366, 756, 366)
    text(c, 36, 344, "ASSEMBLE", 11, A_COL, True)
    text(c, 408, 344, "CHECK FIT AND STABILITY", 11, A_COL, True)
    x, y, w = 36, 327, 344
    blocks = [
        '<b>1. Build both end frames.</b> Center a post on each skid, flush on the sides. Clamp a pair of E braces '
        'to its outboard face. On each brace use two screws into the post and two into the skid (16 total). '
        'The page 2 dots show the pattern; keep screw heads off the floor.',
        '<b>2. Join the frames upright.</b> With a helper, set post centers 49" apart with skids parallel. '
        'Fit both rails to the Side A face of the posts with 3/4" overhang per end. Set rail tops to 64" and 28 1/4". '
        'Use three screws per rail/post lap (12 total) on the post centerline: rail center and 1 1/4" from each long edge.',
        '<b>3. Square and brace.</b> Put D on the back of the posts, ends flush with outside post edges. '
        'Set centerline heights at the post centers as shown on page 2, measured from floor. Screw at each post '
        'center, 1" above and 1" below the brace centerline (4 total).',
        '<b>4. Fit cleats and hooks.</b> Cleat bottoms are 55 1/4" above floor. Clamp each against its assigned '
        'header face. Use three centered screws per cleat (12 total), same pattern as step 2, from the opposite '
        'header face into the cleat. Confirm hook pilot holes miss framing screws. Keep the rim seats at the '
        'specified heights. Pad the stop rail if tires touch the edge.',
    ]
    for block in blocks:
        y = copy(c, x, y, w, block, 9.55, 13.0) - 8
    assert y >= 46, y
    x, y, w = 408, 327, 343
    blocks = [
        '<b>Measure before drilling.</b> With the bike near vertical, measure from the intended rim contact point '
        'to the bottom of the rear tire. Allow at least 1" of floor clearance: target spans at most 73 1/2" '
        'on low hooks or 87 1/2" on high hooks. Use high hooks for longer bikes. Verify overhead lift clearance '
        'at the high stations; start with 98" of clear ceiling height.',
        '<b>Dry-fit neighbors.</b> 9" is the projected pitch, not clear space. Confirm bars, brake levers and pedals '
        'clear the other bike during insertion and removal, not just at rest. Aim for bars no wider than 30". '
        'Check rear tires meet the stop before a bike can swing into the opposite side. If the fit fails, leave '
        'a station empty. No e-bikes or fat bikes in this layout.',
        '<b>Set it on a flat, grippy floor.</b> Keep the full 72" skids, all five braces, and clear approaches from '
        'both sides. With a helper guarding the rack, check it empty, then load one bike at a time, including '
        'one-side-only loading. Stop if a foot lifts, a joint moves, or the rack slides. Lift bikes off; do not '
        'yank outward or lean on the rack. Do not use freestanding where children can climb or bump it.',
    ]
    for block in blocks:
        y = copy(c, x, y, w, block, 9.55, 13.0) - 8
    assert y >= 46, y
    c.showPage()


def write_pdf():
    c = Canvas(str(OUT / "four-bike-rack-build-plan.pdf"), pagesize=landscape(letter))
    c.setTitle("Freestanding four-bike rack - build plan")
    c.setAuthor("Bike rack design")
    layout_page(c)
    cuts_page(c)
    assembly_page(c)
    c.save()


if __name__ == "__main__":
    write_and_check_step(parts())
    write_pdf()
