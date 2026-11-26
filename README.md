# Freestanding eight-bike rack

Two woodworking concepts for hanging eight adult bicycles vertically by their front wheels. Both use a **9 in projected hook pitch**, with the bikes alternating between the two faces and two heights. That gives **18 in between bikes on the same face**, with rim seats at **68 1/2 in and 82 1/2 in**. The frame is **78 1/2 in wide × 72 in deep × 88 1/2 in high**. The reference bikes occupy approximately **92 × 82 × 91 in** when parked; allow additional room to lift, turn and walk.

| Design | Structure | Lumber estimate |
|---|---|---:|
| Rev B, three supports | All 2×4; three support frames, two 36 in bays and two rear diagonals. | **C$63.71** at Swanson’s for 15 eight-foot and two ten-foot 2×4s; **C$74.64** at the earlier Home Depot Kitchener West prices. |
| Two-support prototype | No middle frame. Continuous 77 in 2×8 header on two end bearing blocks, one full-width rear 2×4 diagonal and one lower tie. End centers are 72 in apart. | **C$56.60** at Swanson’s listed prices: ten 8 ft 2×4s, one 10 ft 2×4 and one 8 ft 2×8. |

The two-support variant saves **C$7.11 in lumber** at the listed prices. It is a redesign, not a recommendation to remove the center support from Rev B. It keeps the original eight hook locations. Two separate modules pushed together leave **15 1/2 in**, not 9 in, between the nearest hooks. Check actual bike clearances during insertion and removal; the models show reference shapes, not a guarantee of fit.

## Lumber sourcing in Kitchener–Waterloo

Listed prices are in **CAD per board**, before tax, hardware and delivery. Prices and stock can change. New wood for the load-bearing members should be straight, dry and grade-stamped No. 2 or better. The quoted Swanson’s 2×8 needs its grade confirmed at purchase.

| Source | 2×4 × 8 ft | 2×4 × 10 ft | 2×4 × 12 ft | Other notes |
|---|---:|---:|---:|---|
| [Swanson’s Home Hardware, Kitchener](https://hbcpricing.com/?LocationId=17049) | $3.55 | $5.23 | $6.42 | Listed 2×8 × 8 ft at $15.87. Branch price list checked 2026-11-26; pickup inventory not shown. |
| Home Depot Kitchener West | [$4.18](https://www.homedepot.ca/product/1000112108) | [$5.97](https://www.homedepot.ca/product/1000100158) | [$7.78](https://www.homedepot.ca/product/1000100159) | Earlier pickup pricing used for the baseline, not a live quote. The [8 ft 2×8](https://www.homedepot.ca/product/1000100168) was $19.25. |
| RONA+ Kitchener | [About $4.22](https://www.rona.ca/en/product/2-in-x-4-in-x-8-ft-spf-select-lumber-034-02013-0971073) | Not verified | Not verified | Older listing with conflicting availability; not a confirmed pickup price. |
| [Turkstra Lumber, Cambridge](https://turkstralumber.com/pages/cambridge) | [$4.18](https://turkstralumber.com/products/2-x4-x8-kiln-dried-spruce-construction-lumber) | [$6.00](https://turkstralumber.com/products/2-x4-x10-kiln-dried-spruce-construction-lumber) | [$7.20](https://turkstralumber.com/products/2-x4-x12-kiln-dried-spruce-construction-lumber) | Branch stock shown; a different Rev B cut layout using mixed stock comes to about $73.10. Verify the grade before buying. |
| [Fairway Lumber, St. Jacobs](https://www.fairwaylumber.ca/contact-us/) | Quote | Quote | Quote | Construction-grade lumber; ask for a total pickup quote, especially for multiple racks. |
| Reno Liquidators | $3.75 listed | Not verified | Not verified | Grade and Cambridge pickup not confirmed. |

Swanson’s was the cheapest new-lumber basket found with listed prices for every required size. A different Rev B cut layout using sixteen 8 ft boards and one 12 ft board lowers the estimate to **C$63.22**. The drawings use the original C$63.71 layout.

For larger savings, look for **unused job leftovers**. [Habitat ReStore Waterloo Region](https://www.habitatwr.ca/site/restore-locations-habitat-for-humanity-waterloo) showed its online lumber listing sold out, and no comparable graded bundle was confirmed in local classifieds. Rev B can be cut from 18 full-length 8 ft boards with a different cut layout: **C$54 at $3 per board**. Confirm quantity, lengths, condition and grade. Avoid pallet wood, ungraded rough-sawn stock, and wet or damaged pieces for structural members. Home Depot Kitchener West listed 1×3 and 1×4 furring at $3.16 and $3.96, respectively; neither is a substitute for the specified 2× members.

## Load-study method and limitations

The two idealized static geometries use identical load locations. A 20 kg bike is modeled as **196.133 N vertically downward at the rim seat**, 3.3 in from its mounting face. Load faces have equal area. Side A is stations 1/3/5/7 and side B is 2/4/6/8. “Left half” means global −X, stations 1–4, not the viewer’s left from either face.

| Case | Loaded stations | Total vertical bike load |
|---|---|---:|
| All eight | 1–8 | 1,569.1 N |
| Side A only | 1, 3, 5, 7 | 784.5 N |
| Side B only | 2, 4, 6, 8 | 784.5 N |
| Left half across both faces | 1, 2, 3, 4 | 784.5 N, 392.3 N per face group |

The model uses approximate isotropic wood (E = 12 GPa, ν = 0.10, density = 500 kg/m³), vertical gravity, bonded contacts and fixed skid undersides. The two-support model starts from 32 automatically detected contacts and a 19 mm maximum mesh edge. The numerical load arms are **not hardware or fabrication parts**. The calculation does not establish a safe working load and does not check sliding, uplift and tip-over, real fastener or hook strength, wood splitting, creep, or horizontal racking.

All four cases were submitted in a separate SimScale project for the two-support geometry. Submission is not a result; no numerical result is used here to recommend removing the center support. The Community plan warned that numerical post-processing may be limited by its run allowance.

**Hardware limit:** the [Everbilt 5/16 × 5 in screw-in hook](https://www.homedepot.ca/product/1000827202) is rated for **25 lb**, not **20 kg (44.1 lb)**. Use a compatible hook rated for the actual bike and intended mounting. Check joint details and freestanding stability independently before use.

## Files

Import the **design STEP** into Onshape for the assembly, reference bikes and inch dimensions. The dimension marks are imported geometry, not editable Onshape constraints. Hide the reference-bike and dimension groups for woodworking. Import the **study STEP** into the solver; it includes only structural volumes and numerical rim-seat pads.

| Version | Design STEP | Drawings | Static geometry |
|---|---|---|---|
| Eight bikes, Rev B | [CAD](_attachments/eight-bike-rack/8-bike-rack-rev-b.step) | [Build plan](_attachments/eight-bike-rack/8-bike-rack-rev-b-build-plan.pdf) | [Study STEP](_attachments/eight-bike-rack/8-bike-rack-static-study.step) |
| Eight bikes, two-support prototype | [CAD](_attachments/eight-bike-rack/8-bike-rack-two-support.step) | [Prototype plan](_attachments/eight-bike-rack/8-bike-rack-two-support-build-plan.pdf) | [Study STEP](_attachments/eight-bike-rack/8-bike-rack-two-support-static-study.step) |
| Four bikes, Rev B (historical) | [CAD](_attachments/eight-bike-rack/4-bike-rack-rev-b.step) | [Combined Rev B plan](_attachments/eight-bike-rack/bike-rack-rev-b-build-plan.pdf) | — |
| Original four bikes (historical) | [CAD](_attachments/eight-bike-rack/four-bike-rack.step) | [Build plan](_attachments/eight-bike-rack/four-bike-rack-build-plan.pdf) | — |

**Generator sources:** [original rack](_attachments/eight-bike-rack/bike_rack.py), [Rev B](_attachments/eight-bike-rack/bike_rack_rev_b.py), [Rev B study](_attachments/eight-bike-rack/bike_rack_static_model.py), [two-support design and study](_attachments/eight-bike-rack/bike_rack_two_support.py). These use Python 3.12, `build123d` 0.11.1 and `reportlab` 5.0.0.
