# Frequently Asked Questions (FAQ)

> Quick answers covering assignment rules, Python libraries, dataset quirks, `display_map.py` troubleshooting, and Git fork submission. See [ASSIGNMENT.md](ASSIGNMENT.md) for the full workflow and [README.md](README.md) for dataset specs.

---

## 1. Assignment Rules & Design Choices

### Can I work in pairs or teams?
No — this is an **individual bonus homework**. Each student must submit their own fork and write their own code. Discussing high-level ideas with classmates is fine, as long as your implementation and presentation are your own.

### How many counties (`K`) should I choose, and must they be contiguous?
You can choose **any `K >= 2`** (`8`, `12`, `15`, `16`, `25`, etc.) that fits your criteria. Contiguity is not enforced by the JSON format, though avoiding disconnected islands and enclaves is strongly recommended (or clearly explain why an exception occurs).

### Should I keep UATs intact or split villages?
Either works:
- **UAT-level (`3,181` UATs from `data/uats.csv`):** Easier to work with, uses the adjacency graph (`data/uat_neighbors.json`), and renders using exact official UAT borders.
- **Locality-level (`13,750` localities from `data/localities.csv`):** Lets you break apart existing communes/cities freely (`display_map.py` renders sub-UAT Voronoi cells).

### Can I manually edit county names or the output JSON?
- **County partitions/borders** must be computed **algorithmically** by your Python script (do not hand-pick which localities go where in a JSON editor).
- **County names** (the dictionary keys in your JSON) **can be edited manually** — and giving your counties **relevant, meaningful names** (e.g., main city, historical region, or river basin instead of `County 1`, `County 2`) is **recommended**!

### Why can't any UAT-level map have `max_pop` below `1,716,961`?
Bucharest (`uat_siruta = 179132`) is a single UAT (`1` locality, `seat_siruta = 179132`) with `1,716,961` residents. Any partition that keeps UATs intact has a lower bound of `1,716,961` on its largest county.

---

## 2. Libraries, Data Usage & Repo Files

### Can I use external Python libraries (`numpy`, `pandas`, `scikit-learn`, `networkx`, OR-Tools, etc.)?
**Yes — any Python library is allowed with no restriction.** Just note any extra packages needed (`pip install ...`) in [SOLUTION.md](SOLUTION.md) so anyone testing your fork can run your script cleanly.

### Can I bring in external datasets beyond what is in `data/`?
Please keep `data/` unchanged and self-contained in your fork. If you want an extra external data source or attribute added to the dataset, **open an Issue on the upstream repository** so it can be reviewed and added to the shared dataset for everyone.

### Which files in the repository must stay unchanged?
Keep these unmodified in your fork:
- `data/`
- `assets/`
- `display_map.py`
- `maps/current_counties.json` and `maps/proposed_15_ccir.json`

Add your own Python script (you can keep the `algorithms/` baselines intact for comparison), your output JSON in `maps/`, rendered PNGs in `images/`, your filled-out `SOLUTION.md`, and `README.md` with `SOLUTION.md` appended at the end.

### Can I use existing columns like `county_code`, `development_region`, or `historical_province`?
Yes — every file and column in `data/` is fair game, whether for grouping, constraints, or evaluating your results.

### Why does summing `pop_2021` in `demographics.csv` give a slightly smaller total than `uats.csv`?
In `data/demographics.csv`, `68` tiny villages (1–2 inhabitants) have confidential counts stored as `"0"` with `is_pop_suppressed == "1"` (`sum = 19,053,719`), whereas `data/uats.csv` contains the exact official national total (`19,053,815`).

---

## 3. Map Viewer & Python / OS Troubleshooting

### Why do I get a `KeyError` when looking up a UAT in `data/uat_neighbors.json`?
In JSON, object keys are always strings (`"1017"`), whereas `e["neighbor_siruta"]` inside each edge is an integer (`1017`). Convert keys on load with `{int(k): v for k, v in raw.items()}`.

### Why does my neighbor graph jump diagonally between UATs that barely touch at a corner?
`data/uat_neighbors.json` contains `9,277` total edges, including `946` short slivers/corner touches with `shared_border_km < 2.0`. Filtering to `e["shared_border_km"] >= 2.0` keeps `8,331` solid border edges — and all `3,181` UATs remain in **1 connected component**.

### Why do Romanian diacritics (`ăâîșț`) raise `UnicodeDecodeError` / `UnicodeEncodeError` or look garbled on Windows?
Always pass `encoding="utf-8"` when reading CSVs/JSONs (`open(..., encoding="utf-8")`) and writing files (`write_text(..., encoding="utf-8")`). When writing county names with diacritics to JSON, use `json.dumps(result, indent=2, ensure_ascii=False)`.

### Nothing appears when I run `python3 display_map.py ...` (WSL / SSH / headless Linux). How do I view my map?
Use `--save` to write a PNG image instead of opening an interactive GUI window:

```bash
python3 display_map.py my_counties.json --border --save images/my_counties.png
```

### I split UATs at the village level and `display_map.py` runs slowly or shows thin hairline gaps inside counties — why?
1. **Speed:** Splitting UATs dissolves up to `13,750` locality Voronoi polygons instead of `3,181` UAT polygons.
2. **Hairline gaps:** Without `shapely`, `display_map.py` falls back to pure-Python dissolution and cannot merge microscopic (`<= 15m`) Voronoi rounding gaps. Installing `shapely` (`pip install shapely`) eliminates those gaps cleanly.

### Why are villages missing or why does `display_map.py` draw only parts of Romania?
Make sure your output JSON lists **locality `siruta` IDs (`13,750` total)** from `data/localities.csv`, **not** UAT IDs (`3,181`). Run `check_map.py` from [ASSIGNMENT.md](ASSIGNMENT.md) to verify `missing=0, dup=0, unknown=0, empty=0`.

---

## 4. Git Fork & Submission

### Should I open a Pull Request (PR) back to the original repository?
**No.** Keep your work in your own fork and submit the URL to your fork. Opening a PR upstream exposes your solution to other students.

### Why do I need both `SOLUTION.md` and to append it at the end of `README.md`?
- `SOLUTION.md` gives a dedicated standalone file presenting your work.
- Appending its full contents at the bottom of `README.md` (below `<!-- Student Solution: append the contents of SOLUTION.md below -->`) makes your solution and map images immediately visible on your fork's main page.

### How do I make sure my map images work in both `SOLUTION.md` and `README.md`?
Save rendered PNGs directly inside `images/` (for example, `images/my_counties.png`) and reference them as relative paths like `![My Map](images/my_counties.png)`. Because both `SOLUTION.md` and `README.md` sit in the repository root, the exact same image links work in both files — just remember to commit and push the PNG files too!

### I accidentally modified `data/`, `display_map.py`, or a reference map — how do I restore them?
Run from the project root:

```bash
git checkout -- data assets display_map.py maps/current_counties.json maps/proposed_15_ccir.json
```
