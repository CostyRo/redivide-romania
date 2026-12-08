# Bonus Seminar Homework — Algorithmic Redistricting of Romania

> Technical dataset details, full column tables, coordinate math, and viewer flags live in [README.md](README.md). Quick answers on rules, libraries, troubleshooting, and Git forks live in [FAQ.md](FAQ.md). Start here for the assignment brief, workflow, baseline explanations, starter code, pitfalls, and self-checks.

---

## 1. Goal

Design and implement an algorithm in Python that divides Romania into counties.

This is an open-ended seminar bonus assignment: **there is no single "correct" answer**. You choose:
- **How many counties (`K`)** Romania should have (`8`, `12`, `15`, `16`, `25`, ...).
- **Which algorithm(s)** to use (Divide & Conquer, Greedy, Dynamic Programming, BFS/Dijkstra, clustering, local search, hybrid approaches, etc.).
- **What to optimize** (population balance, geographic compactness, mountain/river barriers, hospital/airport/rail access, economic sector mix, historical regions, etc.).
- **What granularity to work at:** keep all **3,181 UATs** (`data/uats.csv`) intact, or assign the **13,750 individual localities** (`data/localities.csv`) freely.

---

## 2. Rules vs. Design Freedom

### Hard Validity Rules (Required for Every Map)
Your output JSON file (e.g. `maps/my_counties.json`) **must**:
1. Be a single JSON dictionary mapping each county name (`str`) to a non-empty list of integer locality `siruta` IDs:
   ```json
   {
     "County 1": [1026, 1035, 1044],
     "County 2": [1080, 1099]
   }
   ```
2. Contain **every single one of the `13,750` locality `siruta` IDs** from `data/localities.csv` **exactly once** — no missing localities, no duplicates, no empty counties, and no unknown IDs.

### Open Design Choices (Up to You)
- **Number of counties (`K`):** Any `K >= 2` that makes sense for your criteria.
- **Contiguity (connectedness):** Not strictly enforced by the JSON format, though disconnected fragments or enclaves are usually a flaw worth avoiding or explaining.
- **UAT-level vs. locality-level:** Grouping the `3,181` UATs and expanding each UAT to its localities is simpler and renders using official ANCPI UAT polygons. Splitting UATs into individual villages is allowed too (`display_map.py` dissolves sub-UAT Voronoi cells when `shapely` is installed).

---

## 3. Step-by-Step Workflow

### Step 0 — Fork & Clone
1. **Fork** this repository to your own account on GitHub/GitLab (do **not** open a Pull Request back to the upstream repository).
2. Clone your fork locally:
   ```bash
   git clone <your-fork-url>
   cd redivide-romania
   ```

### Setup
You can write your entire algorithm using **pure Python (standard library only: `csv`, `json`, `math`, `collections`, `heapq`, `pathlib`)**.

To render maps with [display_map.py](display_map.py), install `matplotlib` (and install `shapely` if your solution splits individual UATs across counties):

```bash
pip install matplotlib
# optional (only needed if you split UATs at the village level):
pip install shapely
```

### Step 1 — Inspect the Reference Maps
Explore the current map and the 15-county CCIR proposal from the project root:

```bash
python3 display_map.py
python3 display_map.py proposed_15_ccir.json --border
python3 display_map.py proposed_15_ccir --compare current_counties --show-cities
```

Notice how real-world and proposed counties sit around major urban centers, stay fairly compact, and often follow natural barriers like Carpathian ridges or large rivers.

### Step 2 — Run and Study the 3 Example Baselines (`algorithms/`)
We provided three minimal, comment-free baseline scripts in `algorithms/`. All three use **only one variable (`pop_2021`)** to produce `16` counties:

```bash
python3 algorithms/dc.py && python3 display_map.py dc_16 --border
python3 algorithms/greedy.py && python3 display_map.py greedy_16 --border
python3 algorithms/dp.py && python3 display_map.py dp_16 --border
```

Understand how each baseline works — and **why each 1-variable version falls short**:

1. **`algorithms/dc.py` — Divide & Conquer (`maps/dc_16.json`)**
   - *How it works:* Recursively splits UATs into 2 nearly equal-population halves, alternating East–West (`centroid_x_km`) and South–North (`centroid_y_km`) cuts for 4 levels (`2^4 = 16` counties).
   - *Flaws to beat:* Straight coordinate cuts ignore mountains, rivers, and roads, and yield noticeable population spread (`min = 719,493`, `max = 1,966,833`).

2. **`algorithms/greedy.py` — Greedy Connected Region Growing (`maps/greedy_16.json`)**
   - *How it works:* Takes the `16` most populated UATs as seeds, builds the adjacency graph from `data/uat_neighbors.json` using `shared_border_km >= 2.0`, and repeatedly adds the smallest neighbor to the currently least-populated county.
   - *Flaws to beat:* Keeps counties connected along neighbor borders, but starting from top-population seeds (clustered near major cities) and picking only by population produces winding shapes, a `178.59 km^2` enclave hole inside `County 15`, and wide population spread (`min = 596,854`, `max = 1,716,961`).

3. **`algorithms/dp.py` — Dynamic Programming (`maps/dp_16.json`)**
   - *How it works:* Sorts UATs South–North (`centroid_y_km`), runs 1D DP (`partition_dp`) to form `4` balanced horizontal population bands minimizing squared deviation from the target population, then runs DP West–East (`centroid_x_km`) inside each band into `4` counties (`4 x 4 = 16`).
   - *Flaws to beat:* Tighter population balance (`min = 929,601`, `max = 1,716,961`) than `dc.py`/`greedy.py`, yet still grid-based — cuts right across Carpathian relief/rivers, pinches a tiny `County 3` next to Bucharest, and can still drop a county's neighbor edge below `2.0 km` (`County 16` splits into 2 components under the `>= 2.0 km` border threshold).

---

## 4. Starter Template & Map Validator

### Starter Script (`my_counties.py`)
Save this in the project root, replace the placeholder section with your algorithm, and run `python3 my_counties.py`:

```python
import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

with (BASE / "data" / "uats.csv").open(encoding="utf-8") as f:
    uats = list(csv.DictReader(f))

locs_by_uat = {}
with (BASE / "data" / "localities.csv").open(encoding="utf-8") as f:
    for r in csv.DictReader(f):
        locs_by_uat.setdefault(int(r["uat_siruta"]), []).append(int(r["siruta"]))

with (BASE / "data" / "uat_neighbors.json").open(encoding="utf-8") as f:
    raw_nbrs = json.load(f)
neighbors = {
    int(u): [e["neighbor_siruta"] for e in edges if e["shared_border_km"] >= 2.0]
    for u, edges in raw_nbrs.items()
}

# --- REPLACE THIS PLACEHOLDER WITH YOUR ALGORITHM ---
# Example: 10 simple West-to-East slices of equal UAT count
K = 10
uats_sorted = sorted(uats, key=lambda r: float(r["centroid_x_km"]))
chunk = (len(uats_sorted) + K - 1) // K
groups = [uats_sorted[i : i + chunk] for i in range(0, len(uats_sorted), chunk)]
# ---------------------------------------------------

result = {}
for idx, group in enumerate(groups, start=1):
    ids = []
    for r in group:
        ids.extend(locs_by_uat[int(r["uat_siruta"])])
    result[f"County {idx}"] = sorted(ids)

out = BASE / "maps" / "my_counties.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(f"Wrote {len(result)} counties to {out}")
```

*(Note: if you place your script inside `algorithms/` instead of the root folder, change `BASE = Path(__file__).resolve().parent.parent`.)*

### Self-Check Validator (`check_map.py`)
Save this in the project root and run `python3 check_map.py maps/my_counties.json` to verify validity, population range, UAT splits, and county connectedness:

```python
import csv
import json
import sys
from collections import deque
from pathlib import Path

BASE = Path(__file__).resolve().parent
arg = sys.argv[1] if len(sys.argv) > 1 else "maps/my_counties.json"
map_path = Path(arg) if Path(arg).is_file() else BASE / "maps" / arg

with (BASE / "data" / "localities.csv").open(encoding="utf-8") as f:
    loc_to_uat = {int(r["siruta"]): int(r["uat_siruta"]) for r in csv.DictReader(f)}

with (BASE / "data" / "uats.csv").open(encoding="utf-8") as f:
    uat_pop = {int(r["uat_siruta"]): int(r["pop_2021"]) for r in csv.DictReader(f)}

with (BASE / "data" / "demographics.csv").open(encoding="utf-8") as f:
    loc_pop = {int(r["siruta"]): int(r["pop_2021"]) for r in csv.DictReader(f)}

with (BASE / "data" / "uat_neighbors.json").open(encoding="utf-8") as f:
    raw_nbrs = json.load(f)
adj = {
    int(u): {e["neighbor_siruta"] for e in edges if e["shared_border_km"] >= 2.0}
    for u, edges in raw_nbrs.items()
}

data = json.loads(map_path.read_text(encoding="utf-8"))
seen = []
empty = [name for name, ids in data.items() if not ids]
for ids in data.values():
    seen.extend(ids)

seen_set = set(seen)
all_ids = set(loc_to_uat)
missing = len(all_ids - seen_set)
duplicates = len(seen) - len(seen_set)
unknown = len(seen_set - all_ids)
is_valid = (len(empty) == 0 and missing == 0 and duplicates == 0 and unknown == 0)

print(f"File: {map_path.name} | Status: {'VALID' if is_valid else 'INVALID'}")
print(f"Counties: {len(data)} | Localities: {len(seen)} (missing={missing}, dup={duplicates}, unknown={unknown}, empty={len(empty)})")

uat_owners = {}
for cname, ids in data.items():
    for sid in ids:
        if sid in loc_to_uat:
            uat_owners.setdefault(loc_to_uat[sid], set()).add(cname)
split_uats = sum(1 for cs in uat_owners.values() if len(cs) > 1)

pops = []
disconnected = []
for cname, ids in data.items():
    if split_uats == 0 and all(sid in loc_to_uat for sid in ids):
        cuats = {loc_to_uat[sid] for sid in ids}
        pops.append(sum(uat_pop[u] for u in cuats))
        unvisited = set(cuats)
        comps = 0
        while unvisited:
            comps += 1
            q = deque([unvisited.pop()])
            while q:
                cur = q.popleft()
                for nb in adj[cur]:
                    if nb in unvisited:
                        unvisited.remove(nb)
                        q.append(nb)
        if comps > 1:
            disconnected.append((cname, comps))
    else:
        pops.append(sum(loc_pop.get(sid, 0) for sid in ids))

print(f"Split UATs: {split_uats}")
print(f"Population: min={min(pops):,}, max={max(pops):,}, avg={sum(pops) // len(pops):,}")
if split_uats == 0:
    print(f"Disconnected counties (shared_border_km >= 2.0): {disconnected}")
```

Then visualize and compare your result:

```bash
python3 display_map.py my_counties.json --border --compare current_counties
```

---

## 5. Python & Dataset Pitfalls to Watch Out For

1. **Output IDs must be locality `siruta` (`13,750`), not `uat_siruta` (`3,181`).**
   Forgetting to expand UATs back to their localities via `data/localities.csv` leaves most villages missing from your JSON.

2. **`str` keys vs. `int` IDs in `data/uat_neighbors.json`.**
   JSON dictionary keys are always strings (`"1017"`), while `e["neighbor_siruta"]` inside each edge is an `int` (`1017`). Convert keys with `int(u)` when loading so graph lookups don't silently fail.

3. **Corner touches vs. real shared borders (`shared_border_km`).**
   `data/uat_neighbors.json` has `9,277` undirected edges; `946` of them have `shared_border_km < 2.0` (diagonal corner touches or tiny boundary slivers). Filtering to `shared_border_km >= 2.0` keeps `8,331` solid border edges — and the entire `3,181`-UAT graph still stays **1 connected component**.

4. **Multi-polygon UATs.**
   A few Romanian UATs consist of two disconnected polygons (an exclave separated by neighboring UATs). Coordinate-only sorting (`centroid_x_km`, `centroid_y_km`) can occasionally isolate one piece inside another county; graph-based methods or post-processing connectivity checks catch this easily.

5. **CSV string types, empty `major_rivers`, and census suppression.**
   - `csv.DictReader` returns all values as strings (`str`) — cast with `int(...)` / `float(...)`.
   - `major_rivers` in `data/uats.csv` is `""` (empty string) for `1,643` UATs without a major river, and uses `|` when multiple rivers cross a UAT (e.g. `"Mureș|Sebeș"`).
   - Binary CSV flags (`is_urban`, `has_motorway`, `has_airport`, etc.) are `"0"` / `"1"` strings, whereas `crosses_major_river` and `connected_by_major_road` in `data/uat_neighbors.json` are JSON booleans (`True` / `False`).
   - In `data/demographics.csv`, `68` tiny villages (1–2 inhabitants) have confidential counts stored as `"0"` with `is_pop_suppressed == "1"`, so summing `demographics.csv` gives `19,053,719` while `uats.csv` holds the exact official national total of `19,053,815`.

6. **Bucharest (`uat_siruta = 179132`) is a single `1,716,961`-person UAT.**
   If you keep all UATs intact, no county can split Bucharest — meaning `max_pop` cannot go below `1,716,961` (~`9%` of Romania's population).

---

## 6. Ideas to Spark Your Approach

There is no prescribed recipe — invent your own strategy or combine multiple ideas:

- **Algorithm directions:**
  - *Graph algorithms:* Multi-source BFS or Dijkstra from chosen hub cities, minimum spanning tree (Prim/Kruskal) edge cutting, bottom-up agglomerative UAT merging, graph partitioning.
  - *Spatial & iterative heuristics:* Improved Greedy (scoring distance, compactness, or barriers instead of population alone), clustering/Voronoi + contiguity repair, Local Search / Hill Climbing / Simulated Annealing swapping border UATs.
- **Criteria you could combine from `data/`:**
  - *Natural barriers & shape:* `elevation_diff_m`, `crosses_major_river`, `relief_macro`, `centroid_dist_km`, compactness (area vs. perimeter).
  - *Services & accessibility:* `dist_to_nearest_hospital_km`, `dist_to_nearest_university_km`, `dist_to_airport_km`, `connected_by_major_road`, `schools_count`.
  - *Socio-economic & regional factors:* `share_agriculture_pct`, `share_industry_pct`, `share_services_pct`, `unemployment_rate_pct`, urban/rural balance, `historical_province`.

---

## 7. Submission (Git Fork) & Seminar Presentation

Submit your solution as a **fork of this repository** (submit your fork URL — **do NOT open a Pull Request** back to the upstream repository).

### Required Files in Your Fork
1. **Your Python script** producing your county map reproducibly (e.g., `algorithms/my_solution.py` or `my_counties.py` in the root).
2. **Your generated map JSON** in `maps/` (e.g., `maps/my_counties.json`), verified `VALID` with `check_map.py`.
3. **Your rendered PNG image(s)** in `images/` saved via `display_map.py --save`:
   ```bash
   python3 display_map.py my_counties.json --border --save images/my_counties.png
   python3 display_map.py my_counties.json --border --compare current_counties --save images/my_counties_compare.png
   ```
   *(Saving PNGs inside `images/` ensures relative links like `images/my_counties.png` render cleanly in both `SOLUTION.md` and `README.md`.)*
4. **Completed [SOLUTION.md](SOLUTION.md)**: Fill out the template with your student info, `K` & granularity choice, algorithm + complexity, criteria used, validation/population metrics, embedded PNG maps, and comparison/trade-offs.
5. **Appended at the end of [README.md](README.md)**: Paste/append the full contents of your completed `SOLUTION.md` at the bottom of `README.md` right below the `<!-- Student Solution: append the contents of SOLUTION.md below -->` marker so anyone viewing your fork sees your solution right away:
   ```bash
   cat SOLUTION.md >> README.md
   ```
6. **Commit and push** everything to your fork:
   ```bash
   git add .
   git commit -m "Add my redistricting solution"
   git push origin main
   ```

### What to Walk Through in the Seminar
Be ready to briefly present:
- Why you chose your number of counties `K` (and UAT vs. locality granularity).
- How your algorithm works and its time/space complexity.
- Which variables/objectives you optimized and what trade-offs you observed.
- How your result compares visually and numerically against `current_counties.json`, `proposed_15_ccir.json`, and the `algorithms/` baselines.
