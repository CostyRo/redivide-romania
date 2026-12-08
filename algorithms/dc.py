import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

uats = []
with (BASE / "data" / "uats.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        uats.append({
            "id": int(r["uat_siruta"]),
            "x": float(r["centroid_x_km"]),
            "y": float(r["centroid_y_km"]),
            "pop": int(r["pop_2021"]),
        })

locs_by_uat = {}
with (BASE / "data" / "localities.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        locs_by_uat.setdefault(int(r["uat_siruta"]), []).append(int(r["siruta"]))


def divide(group, depth):
    if depth == 4 or len(group) <= 1:
        return [group]
    key = "x" if depth % 2 == 0 else "y"
    ordered = sorted(group, key=lambda u: u[key])
    half = sum(u["pop"] for u in ordered) / 2
    running = 0
    best_i = 1
    best_diff = float("inf")
    for i in range(1, len(ordered)):
        running += ordered[i - 1]["pop"]
        diff = abs(running - half)
        if diff < best_diff:
            best_diff = diff
            best_i = i
    return divide(ordered[:best_i], depth + 1) + divide(ordered[best_i:], depth + 1)


groups = divide(uats, 0)
result = {}
for idx, group in enumerate(groups, start=1):
    ids = []
    for u in group:
        ids.extend(locs_by_uat[u["id"]])
    result[f"County {idx}"] = sorted(ids)

out = BASE / "maps" / "dc_16.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
