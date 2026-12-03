"""
Correct fine-scan generator.
Creates small per-region boxes around discovered stores — never one giant bbox.
"""
import csv

GRID_STEP_COARSE = 0.018     # 2 km — same as coarse
GRID_STEP_FINE   = 0.00675   # 750 m — for fine pass
MAX_REGION_DEG   = 0.036     # ~4 km per side cap

rows = list(csv.DictReader(open("store_map.csv")))

# Only singletons: their 2km cells are likely under-sampled
singletons = [r for r in rows if int(r["num_discovery_points"]) == 1]
print(f"Singletons: {len(singletons)}")

# Build a 2km box centered on each singleton
half = GRID_STEP_COARSE / 2
boxes = []
for r in singletons:
    lat = float(r["representative_lat"])
    lon = float(r["representative_lon"])
    boxes.append({
        "la_lo": lat - half, "la_hi": lat + half,
        "lo_lo": lon - half, "lo_hi": lon + half,
    })

# Merge only boxes that overlap (keeps regions local — never jumps cities)
def overlaps(a, b):
    return (a["la_lo"] <= b["la_hi"] and a["la_hi"] >= b["la_lo"] and
            a["lo_lo"] <= b["lo_hi"] and a["lo_hi"] >= b["lo_lo"])

changed = True
while changed:
    changed = False
    out = []
    used = [False] * len(boxes)
    for i, a in enumerate(boxes):
        if used[i]:
            continue
        cur = dict(a)
        for j in range(i + 1, len(boxes)):
            if used[j]:
                continue
            if overlaps(cur, boxes[j]):
                cur["la_lo"] = min(cur["la_lo"], boxes[j]["la_lo"])
                cur["la_hi"] = max(cur["la_hi"], boxes[j]["la_hi"])
                cur["lo_lo"] = min(cur["lo_lo"], boxes[j]["lo_lo"])
                cur["lo_hi"] = max(cur["lo_hi"], boxes[j]["lo_hi"])
                used[j] = True
                changed = True
        out.append(cur)
    boxes = out

print(f"Merged into {len(boxes)} contiguous regions")

# Split any region bigger than 4km × 4km into tiles
final = []
for b in boxes:
    la = b["la_lo"]
    while la < b["la_hi"]:
        la_next = min(la + MAX_REGION_DEG, b["la_hi"])
        lo = b["lo_lo"]
        while lo < b["lo_hi"]:
            lo_next = min(lo + MAX_REGION_DEG, b["lo_hi"])
            final.append({
                "lat": (round(la, 6), round(la_next, 6)),
                "lon": (round(lo, 6), round(lo_next, 6)),
            })
            lo = lo_next
        la = la_next

print(f"Split into {len(final)} tiles (max 4km × 4km each)")

# Estimate fine points
total = 0
for b in final:
    n_la = int((b["lat"][1] - b["lat"][0]) / GRID_STEP_FINE) + 1
    n_lo = int((b["lon"][1] - b["lon"][0]) / GRID_STEP_FINE) + 1
    total += n_la * n_lo

print(f"Estimated fine points: {total:,}")
print(f"Sessions at 1500/day: {(total + 1499) // 1500}")

# Write config
with open("fine_config.py", "w") as f:
    f.write(f"GRID_STEP_DEG = {GRID_STEP_FINE}\n\n")
    f.write("CITIES = {\n")
    for i, b in enumerate(final):
        f.write(f'    "Region_{i:03d}": {{"lat": {b["lat"]}, "lon": {b["lon"]}}},\n')
    f.write("}\n")
print("Wrote fine_config.py")