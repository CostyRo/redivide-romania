import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
K = 16

pop = {}
with (BASE / "data" / "uats.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        pop[int(r["uat_siruta"])] = int(r["pop_2021"])

with (BASE / "data" / "uat_neighbors.json").open(encoding="utf-8") as f:
    raw_nbrs = json.load(f)
neighbors = {
    int(u): [e["neighbor_siruta"] for e in edges if e["shared_border_km"] >= 2.0]
    for u, edges in raw_nbrs.items()
}

locs_by_uat = {}
with (BASE / "data" / "localities.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        locs_by_uat.setdefault(int(r["uat_siruta"]), []).append(int(r["siruta"]))

seeds = sorted(pop, key=lambda u: pop[u], reverse=True)[:K]
owner = {}
county_uats = [[] for _ in range(K)]
county_pop = [0] * K
frontier = [set() for _ in range(K)]

for c, seed in enumerate(seeds):
    owner[seed] = c
    county_uats[c].append(seed)
    county_pop[c] = pop[seed]

for c, seed in enumerate(seeds):
    for nb in neighbors[seed]:
        if nb not in owner:
            frontier[c].add(nb)

while len(owner) < len(pop):
    active = [c for c in range(K) if frontier[c]]
    c = min(active, key=lambda i: county_pop[i])
    best_u = min(frontier[c], key=lambda u: pop[u])
    owner[best_u] = c
    county_uats[c].append(best_u)
    county_pop[c] += pop[best_u]
    for fset in frontier:
        fset.discard(best_u)
    for nb in neighbors[best_u]:
        if nb not in owner:
            frontier[c].add(nb)

result = {}
for c in range(K):
    ids = []
    for u in county_uats[c]:
        ids.extend(locs_by_uat[u])
    result[f"County {c + 1}"] = sorted(ids)

out = BASE / "maps" / "greedy_16.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
