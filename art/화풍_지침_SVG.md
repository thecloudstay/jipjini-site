# 화풍 지침 — 코드(SVG)로 그릴 때 (2026-11-30)

규격서 판 2의 비율·선·채색 규칙을 코드로 옮긴 영문 지침이다. 작가·작품·캐릭터 이름은 쓰지 않는다.

### 1. Proportions & Anatomy (4.5-Head Model)
- Unit: `H` = head height. Total height `4.5H` = head `1H` + torso (chin to crotch) `1.5H` + legs (crotch to sole) `2H`.
- viewBox: `0 0 4H 5H` (e.g. `0 0 480 600`, `H = 120`). Margins `0.25H` top and bottom. Bands: head `0.25H→1.25H`, torso `1.25H→2.75H`, legs `2.75H→4.75H`. Center on `x = 2H`.
- Head: wide ellipse `rx ≈ 0.52H`, `ry ≈ 0.48H`. Eye line `0.55H–0.6H` below skull top. Eyes are tall ovals `0.15H × 0.22H`, `0.36H` apart. Nose is one short hook stroke. Mouth up to `0.5H` wide.
- Hair: 5–9 large closed clump shapes with convex sides and one tip each. No single strands.
- Torso: rounded box `0.9H–1.0H` wide, corner radius `≥ 0.15H`. Shoulders no wider than the head. Neck `≤ 0.2H`.
- Limbs: tapered cylinders, no joint corners. Upper arm `0.20H`, forearm `0.22H`, thigh and calf `≈ 0.30H`. Bends are smooth arcs.
- Hands: near-circles `0.30H–0.33H` with 2–3 knuckle arcs. Feet: rounded blocks `0.48H × 0.38H` plus a sole slab `0.12H`.
- Props and machines: shorten length, inflate radius, build from cylinders, spheres and rounded boxes. Show bolts, seams and pipes as small circles and short strokes.

### 2. Line Art & Outlines (Ink Specifications)
- Color: warm near-black `#1B1B1B`–`#2B2118`. No pure black, no colored outlines.
- Weights (viewBox width `W`): silhouette `0.010W–0.012W`, interior `0.006W`, micro detail `0.004W–0.005W`.
- `stroke-linecap="round"`, `stroke-linejoin="round"` everywhere.
- Every filled region is a closed path. T-junctions come from draw order (back to front).
- Limb construction: stroke each limb polyline twice, first in outline color at `thickness + 2 × contour`, then in fill color at `thickness`.
- Hand-inked feel: occasional short contour gap at a highlight; 3–5 hatch ticks (`0.05H`) only at shadow edges. No sketch lines, double contours or dashes.

### 3. Cel-Shading & Color Mechanics
- Two tones per color area: base fill + one hard-edged shadow path. No gradients, blur filters or opacity blends.
- Shadow color: same hue shifted 5–10° (warm brown for skin and yellows, cool blue-violet for blues and greens), lightness −12 to −18%. Pairs: skin `#F6C9A0 / #DDA77C`, yellow `#E8B23A / #C48F22`, steel `#B9C4CC / #8E9BA5`.
- Shadow covers 20–30% of each form on the side away from the light: an edge strip on cylinders, crescents under chin, hair clumps and overlaps.
- Key light from upper-left, about 45°. Highlights are small unpainted white shapes on eyes, glass, metal and glossy hair only.
- Ground: one flat ellipse under the feet. No soft drop shadow.
- Palette: 8–12 fills. Warm primaries (orange, vermilion, mustard) against one cool counterweight (teal or mid-blue). Solid black only for pupils, tires and small accents.
- Backdrop: off-white paper `#F4EAD2` plus one flat pastel shape (circle, band or stripe).
- The reference art uses soft transparent washes over ink; in SVG each wash becomes the hard-edged two-tone block above.

### 4. Key SVG Token List (10 Tags)
- `4.5-heads-tall`
- `chunky-cylindrical-limbs`
- `oversized-hands-and-feet`
- `bold-uniform-ink-outline`
- `round-linecap-linejoin`
- `two-tone-hard-edge-shading`
- `no-gradient-flat-fill`
- `upper-left-key-light`
- `warm-primary-retro-palette`
- `pastel-geometric-backdrop`
