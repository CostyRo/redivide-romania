import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROWS = 4
COLS = 4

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


def partition_dp(items, k_parts):
    n = len(items)
    pref = [0] * (n + 1)
    for i in range(n):
        pref[i + 1] = pref[i] + items[i]["pop"]
    target = pref[n] / k_parts

    inf = float("inf")
    dp = [[inf] * (n + 1) for _ in range(k_parts + 1)]
    parent = [[-1] * (n + 1) for _ in range(k_parts + 1)]
    dp[0][0] = 0.0

    for k in range(1, k_parts + 1):
        for i in range(k, n + 1):
            for j in range(i - 1, k - 2, -1):
                group_pop = pref[i] - pref[j]
                penalty = (group_pop - target) ** 2
                if group_pop > target and penalty >= dp[k][i]:
                    break
                cost = dp[k - 1][j] + penalty
                if cost < dp[k][i]:
                    dp[k][i] = cost
                    parent[k][i] = j

    parts = []
    cur = n
    for k in range(k_parts, 0, -1):
        prev = parent[k][cur]
        parts.append(items[prev:cur])
        cur = prev
    parts.reverse()
    return parts


by_y = sorted(uats, key=lambda u: u["y"])
bands = partition_dp(by_y, ROWS)

groups = []
for band in bands:
    by_x = sorted(band, key=lambda u: u["x"])
    groups.extend(partition_dp(by_x, COLS))

result = {}
for idx, group in enumerate(groups, start=1):
    ids = []
    for u in group:
        ids.extend(locs_by_uat[u["id"]])
    result[f"County {idx}"] = sorted(ids)

out = BASE / "maps" / "dp_16.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
