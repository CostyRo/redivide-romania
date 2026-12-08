<!-- Fill out this file in your fork, then append its full contents at the end of README.md below the placeholder marker. -->

## Student Solution — <Short Title>

- **Student:** `<Full Name>` (`<Group / Seminar>`)
- **Counties (`K`):** `<e.g., 16>`
- **Granularity:** `<UAT-level (3,181 UATs) / Locality-level (13,750 localities)>`
- **Generator script:** `<e.g., algorithms/my_solution.py>` (`python3 <script>`)
- **Output map:** [`maps/my_counties.json`](maps/my_counties.json)

### 1. Approach & Algorithm
- **Algorithm:** `<e.g., Multi-source Dijkstra + local border swapping>`
- **How it works:** `<Brief step-by-step summary of your method>`
- **Complexity & runtime:** `<e.g., O(E log V), runs in ~0.3s>`
- **Why this choice:** `<Why you picked this K, granularity, and strategy>`

### 2. Optimization Criteria & Data Used
- `<Column/file 1 (e.g., pop_2021 from data/uats.csv) — why and how weighted>`
- `<Column/file 2 (e.g., crosses_major_river, elevation_diff_m from data/uat_neighbors.json)>`
- `<Column/file 3 (e.g., dist_to_nearest_hospital_km from data/public_services.csv)>`

### 3. Results & Key Metrics
*(Paste summary numbers from `check_map.py` and your own script metrics)*
- **Validity:** `<VALID — 13,750 localities, 0 missing/duplicates/empty, 0 split UATs>`
- **Population (`pop_2021`):** `min = <...>`, `max = <...>`, `avg = <...>`
- **Contiguity:** `<0 disconnected counties (all K counties single-component)>`
- **Additional metrics:** `<e.g., cross-river borders, avg hospital distance, compactness>`

### 4. Map Previews
*(Generate PNGs into `images/` with `python3 display_map.py my_counties.json --border --save images/my_counties.png` so the exact same image links work in both `SOLUTION.md` and `README.md`.)*

**Generated County Map**

![My Generated Map](images/my_counties.png)

**Comparison vs. Reference Map** (`--compare current_counties` or `--compare proposed_15_ccir`)

![Comparison Map](images/my_counties_compare.png)

### 5. Comparison & Trade-offs
- **Improvements vs. `current_counties` / `proposed_15_ccir` / `algorithms/` baselines:** `<What improved numerically or visually>`
- **Trade-offs & known limitations:** `<What sacrifices or edge cases remain>`
