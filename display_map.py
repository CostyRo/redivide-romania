#!/usr/bin/env python3
"""
Reference map viewer for Romania county-redistricting maps and student solutions.

Maps in `maps/` use a minimal dictionary mapping each county name to its list of
locality SIRUTA IDs:
    {"County 1": [1026, 1035, ...], "County 2": [...]}

Usage examples:
    python3 display_map.py
    python3 display_map.py proposed_15_ccir.json
    python3 display_map.py proposed_15_ccir --compare current_counties
    python3 display_map.py my_counties.json --show-cities --border --save out.png
    python3 display_map.py current_counties.json --no-labels
"""

from __future__ import annotations

import argparse
import colorsys
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath


BASE_DIR = Path(__file__).resolve().parent
MAPS_DIR = BASE_DIR / "maps"
ASSETS_DIR = BASE_DIR / "assets"
DATA_DIR = BASE_DIR / "data"

DEFAULT_MAP_PATH = MAPS_DIR / "current_counties.json"
UAT_POLYGONS_PATH = ASSETS_DIR / "uat_polygons.json"
LOCALITY_POLYGONS_PATH = ASSETS_DIR / "locality_polygons.json"
BORDER_PATH = ASSETS_DIR / "romania_border.json"
LOCALITIES_CSV_PATH = DATA_DIR / "localities.csv"


def resolve_map_path(spec: str) -> Path:
    """Resolve a map argument from maps/ (with or without .json), direct path, or assets/."""
    candidates = [
        MAPS_DIR / spec,
        MAPS_DIR / f"{spec}.json",
        Path(spec),
        ASSETS_DIR / spec,
        ASSETS_DIR / f"{spec}.json",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand

    available = sorted(p.name for p in MAPS_DIR.glob("*.json")) if MAPS_DIR.exists() else []
    avail_str = ", ".join(available) if available else "(none)"
    raise FileNotFoundError(
        f"Map file '{spec}' not found in '{MAPS_DIR}' or as a direct path. Available maps in maps/: {avail_str}"
    )


def ring_signed_area(ring: list[tuple[float, float]] | list[list[float]]) -> float:
    """Compute signed shoelace area (>0 for CCW, <0 for CW)."""
    area = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    return 0.5 * area


def normalize_ring(raw_ring: list[Any], ccw: bool) -> list[tuple[float, float]]:
    """Clean, orient, and close a polygon coordinate ring."""
    pts: list[tuple[float, float]] = []
    for pt in raw_ring:
        if isinstance(pt, (list, tuple)) and len(pt) >= 2:
            pts.append((float(pt[0]), float(pt[1])))
    if len(pts) < 3:
        return []
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return []

    area = ring_signed_area(pts)
    if abs(area) < 1e-12:
        return []
    if (ccw and area < 0) or (not ccw and area > 0):
        pts.reverse()
    pts.append(pts[0])
    return pts


def extract_rings(region: dict[str, Any]) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Extract normalized outer rings (CCW) and hole rings (CW) from a region dict."""
    raw_polys = region.get("polygons", [])
    if not isinstance(raw_polys, list) or not raw_polys:
        return [], []

    if isinstance(raw_polys[0], (list, tuple)) and raw_polys[0] and isinstance(raw_polys[0][0], (int, float)):
        raw_polys = [raw_polys]

    outers = [r for rp in raw_polys if isinstance(rp, list) and (r := normalize_ring(rp, ccw=True))]
    holes = [r for rh in (region.get("holes", []) or []) if isinstance(rh, list) and (r := normalize_ring(rh, ccw=False))]
    return outers, holes


def stitch_directed_edges(edges: set[tuple[tuple[float, float], tuple[float, float]]]) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Stitch directed boundary segments into closed CCW outer rings and CW hole rings."""
    adj: dict[tuple[float, float], list[tuple[float, float]]] = defaultdict(list)
    for u, v in edges:
        adj[u].append(v)

    outers: list[list[tuple[float, float]]] = []
    holes: list[list[tuple[float, float]]] = []

    while adj:
        start = next(iter(adj))
        nxt = adj[start].pop()
        if not adj[start]:
            del adj[start]
        ring = [start, nxt]
        cur = nxt
        while cur != start and cur in adj:
            v = adj[cur].pop()
            if not adj[cur]:
                del adj[cur]
            ring.append(v)
            cur = v

        if len(ring) >= 4 and ring[0] == ring[-1]:
            area = ring_signed_area(ring[:-1])
            if abs(area) > 1e-8:
                if area > 0:
                    outers.append(ring)
                else:
                    holes.append(ring)

    return outers, holes


def dissolve_geometries_pure_python(entries: list[dict[str, Any]]) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Dissolve touching polygons by canceling shared reversed directed edges in O(V)."""
    edges: set[tuple[tuple[float, float], tuple[float, float]]] = set()
    for entry in entries:
        outers, holes = extract_rings(entry)
        for ring in outers + holes:
            for i in range(len(ring) - 1):
                p1, p2 = ring[i], ring[i + 1]
                if p1 == p2:
                    continue
                rev = (p2, p1)
                if rev in edges:
                    edges.remove(rev)
                else:
                    edges.add((p1, p2))
    return stitch_directed_edges(edges)


def dissolve_geometries(entries: list[dict[str, Any]], has_split_uats: bool) -> tuple[list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """
    Dissolve county component polygons into clean outer and hole rings.
    Uses exact O(V) directed-edge cancellation for whole-UAT coverage, and uses
    shapely unary_union (when installed) if any UAT was split across counties.
    """
    if not has_split_uats:
        return dissolve_geometries_pure_python(entries)

    try:
        import shapely
        from shapely.geometry import MultiPolygon, Polygon

        shp_polys = []
        for entry in entries:
            outers, holes = extract_rings(entry)
            outer_objs = [Polygon(o) for o in outers]
            hole_lists = [[] for _ in outer_objs]
            for h in holes:
                pt = Polygon(h).representative_point()
                for i, op in enumerate(outer_objs):
                    if op.contains(pt):
                        hole_lists[i].append(h)
                        break
            for op, hs in zip(outer_objs, hole_lists):
                p = Polygon(op.exterior.coords, hs)
                if not p.is_valid:
                    p = p.buffer(0)
                if not p.is_empty:
                    shp_polys.append(p)

        merged = shapely.unary_union(shp_polys)
        # Close microscopic <=15m rounding gaps between clipped sub-UAT Voronoi cells
        merged = merged.buffer(0.015, join_style="mitre").buffer(-0.015, join_style="mitre")
        if not merged.is_valid:
            merged = merged.buffer(0)

        out_outers: list[list[tuple[float, float]]] = []
        out_holes: list[list[tuple[float, float]]] = []
        polys = []
        if isinstance(merged, Polygon):
            polys = [merged]
        elif isinstance(merged, MultiPolygon):
            polys = list(merged.geoms)
        elif hasattr(merged, "geoms"):
            polys = [g for g in merged.geoms if isinstance(g, Polygon)]

        for p in polys:
            if p.is_empty or p.area <= 0.05:
                continue
            ext = normalize_ring(list(p.exterior.coords), ccw=True)
            if ext:
                out_outers.append(ext)
            for h in p.interiors:
                if Polygon(h).area > 0.05:
                    hr = normalize_ring(list(h.coords), ccw=False)
                    if hr:
                        out_holes.append(hr)
        return out_outers, out_holes
    except ImportError:
        return dissolve_geometries_pure_python(entries)


class GeometryAssets:
    """Lazy loader for UAT and sub-UAT locality polygons in assets/."""

    def __init__(self) -> None:
        self._uat_polys: dict[int, dict[str, Any]] | None = None
        self._loc_polys: dict[int, dict[str, Any]] | None = None
        self._uat_loc_counts: dict[int, int] | None = None

    def ensure_loaded(self) -> None:
        if self._loc_polys is not None:
            return
        uat_list = json.loads(UAT_POLYGONS_PATH.read_text(encoding="utf-8"))
        self._uat_polys = {int(item["id"]): item for item in uat_list}

        raw_locs = json.loads(LOCALITY_POLYGONS_PATH.read_text(encoding="utf-8"))
        self._loc_polys = {int(k): v for k, v in raw_locs.items()}

        counts: dict[int, int] = defaultdict(int)
        for item in self._loc_polys.values():
            counts[int(item["uat_siruta"])] += 1
        self._uat_loc_counts = counts

    def build_region_from_localities(self, name: str, locality_ids: list[int]) -> dict[str, Any]:
        self.ensure_loaded()
        assert self._uat_polys is not None and self._loc_polys is not None and self._uat_loc_counts is not None

        by_uat: dict[int, list[int]] = defaultdict(list)
        for lid in locality_ids:
            lid_int = int(lid)
            entry = self._loc_polys.get(lid_int)
            if entry is not None:
                by_uat[int(entry["uat_siruta"])].append(lid_int)

        entries_to_merge: list[dict[str, Any]] = []
        has_split = False
        for uid, lids in by_uat.items():
            # Deduplicate IDs in case student list repeats a locality ID
            unique_lids = set(lids)
            if len(unique_lids) == self._uat_loc_counts[uid] and uid in self._uat_polys:
                entries_to_merge.append(self._uat_polys[uid])
            else:
                has_split = True
                for lid in unique_lids:
                    entries_to_merge.append(self._loc_polys[lid])

        outers, holes = dissolve_geometries(entries_to_merge, has_split_uats=has_split)
        return {
            "name": name,
            "polygons": outers,
            "holes": holes,
        }


ASSETS_CACHE = GeometryAssets()


def load_regions(path: Path) -> list[dict[str, Any]]:
    """
    Load county definitions from:
      1) Minimal dict: {"Alba": [loc_id1, loc_id2, ...], ...}
      2) Optional list of objects with "localities" or "polygons".
    """
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    # Canonical minimal map format: {"County Name": [locality_siruta, ...], ...}
    if isinstance(data, dict) and "type" not in data:
        for list_key in ("counties", "regions", "items", "data"):
            if isinstance(data.get(list_key), list):
                data = data[list_key]
                break
        else:
            regions: list[dict[str, Any]] = []
            for cname, loc_ids in data.items():
                if isinstance(loc_ids, list):
                    regions.append(ASSETS_CACHE.build_region_from_localities(str(cname), loc_ids))
            return regions

    if isinstance(data, list):
        regions = []
        for idx, item in enumerate(data, start=1):
            if not isinstance(item, dict):
                continue
            if "polygons" in item:
                regions.append(item)
            elif "localities" in item:
                cname = str(item.get("name") or item.get("id") or f"Region {idx}")
                regions.append(ASSETS_CACHE.build_region_from_localities(cname, item["localities"]))
        return regions

    raise ValueError(f"Unsupported JSON structure in {path}. Expected {{county_name: [locality_ids...]}}.")


def generate_palette(n: int) -> list[tuple[float, float, float]]:
    """Generate n visually distinct colors deterministically."""
    colors: list[tuple[float, float, float]] = []
    sat_levels = (0.58, 0.75, 0.45)
    val_levels = (0.90, 0.80, 0.95)
    for i in range(max(n, 1)):
        hue = (i * 0.618033988749895 + 0.08) % 1.0
        sat = sat_levels[i % len(sat_levels)]
        val = val_levels[(i // len(sat_levels)) % len(val_levels)]
        colors.append(colorsys.hsv_to_rgb(hue, sat, val))
    return colors


def point_in_ring(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    """Standard ray-casting point-in-polygon check."""
    inside = False
    n = len(ring) - 1
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        if (y1 > y) != (y2 > y):
            x_inter = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < x_inter:
                inside = not inside
    return inside


def label_position(
    outers: list[list[tuple[float, float]]],
    holes: list[list[tuple[float, float]]],
) -> tuple[float, float] | None:
    """Compute a clean label position inside the largest outer ring and outside any holes."""
    best_ring = None
    best_area = -1.0
    for ring in outers:
        area = abs(ring_signed_area(ring[:-1]))
        if area > best_area:
            best_area = area
            best_ring = ring
    if not best_ring or best_area <= 0:
        return None

    pts = best_ring[:-1]
    cx = 0.0
    cy = 0.0
    signed = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        signed += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    signed *= 0.5
    if abs(signed) < 1e-12:
        lx, ly = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    else:
        lx, ly = cx / (6.0 * signed), cy / (6.0 * signed)

    if point_in_ring(lx, ly, best_ring) and not any(point_in_ring(lx, ly, h) for h in holes):
        return lx, ly

    ys = [p[1] for p in best_ring]
    min_y, max_y = min(ys), max(ys)
    for frac in (0.78, 0.22, 0.85, 0.15, 0.65, 0.35):
        cy_try = min_y + frac * (max_y - min_y)
        if point_in_ring(lx, cy_try, best_ring) and not any(point_in_ring(lx, cy_try, h) for h in holes):
            return lx, cy_try

    xs = [p[0] for p in best_ring]
    min_x, max_x = min(xs), max(xs)
    for frac in (0.78, 0.22, 0.85, 0.15):
        cx_try = min_x + frac * (max_x - min_x)
        if point_in_ring(cx_try, ly, best_ring) and not any(point_in_ring(cx_try, ly, h) for h in holes):
            return cx_try, ly

    return lx, ly


def build_compound_path(outers: list[list[tuple[float, float]]], holes: list[list[tuple[float, float]]]) -> MplPath | None:
    """Build a single matplotlib compound Path from outer CCW rings and CW hole rings."""
    verts: list[tuple[float, float]] = []
    codes: list[int] = []
    for ring in outers + holes:
        if len(ring) < 4:
            continue
        verts.extend(ring)
        codes.append(MplPath.MOVETO)
        codes.extend([MplPath.LINETO] * (len(ring) - 2))
        codes.append(MplPath.CLOSEPOLY)
    if not verts:
        return None
    return MplPath(verts, codes)


def plot_regions(
    ax: plt.Axes,
    regions: list[dict[str, Any]],
    *,
    fill: bool = True,
    alpha: float = 0.72,
    linewidth: float = 0.9,
    edgecolor: str = "#1f2937",
    show_labels: bool = True,
    border_path: Path | None = None,
    show_localities: bool = False,
    show_cities: bool = False,
    localities_path: Path = LOCALITIES_CSV_PATH,
    title: str = "",
) -> None:
    """Render regions and optional overlays onto a matplotlib Axes."""
    palette = generate_palette(len(regions))
    min_x, min_y = float("inf"), float("inf")
    max_x, max_y = float("-inf"), float("-inf")

    if border_path is not None and border_path.exists():
        border_regions = load_regions(border_path)
        for breg in border_regions:
            b_outers, _ = extract_rings(breg)
            for ring in b_outers:
                xs = [p[0] for p in ring]
                ys = [p[1] for p in ring]
                ax.plot(xs, ys, color="#111827", linewidth=1.4, linestyle="--", alpha=0.55, zorder=1)
                min_x, max_x = min(min_x, *xs), max(max_x, *xs)
                min_y, max_y = min(min_y, *ys), max(max_y, *ys)

    patches: list[PathPatch] = []
    for idx, region in enumerate(regions):
        outers, holes = extract_rings(region)
        path = build_compound_path(outers, holes)
        if path is None:
            continue

        xs = [p[0] for r in outers for p in r]
        ys = [p[1] for r in outers for p in r]
        min_x, max_x = min(min_x, *xs), max(max_x, *xs)
        min_y, max_y = min(min_y, *ys), max(max_y, *ys)

        facecolor = region.get("color", palette[idx]) if fill else "none"
        patch = PathPatch(
            path,
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=linewidth,
            alpha=alpha if fill else 1.0,
            joinstyle="round",
            zorder=2,
        )
        patches.append(patch)

        if show_labels:
            center = label_position(outers, holes)
            if center is not None:
                label = str(region.get("name") or region.get("id") or idx + 1)
                txt = ax.text(
                    center[0],
                    center[1],
                    label,
                    fontsize=7.5 if len(regions) > 25 else 9.0,
                    fontweight="semibold",
                    ha="center",
                    va="center",
                    color="#111827",
                    zorder=5,
                )
                txt.set_path_effects([pe.withStroke(linewidth=2.2, foreground="white")])

    if len(patches) > 150:
        collection = PatchCollection(patches, match_original=True, zorder=2)
        ax.add_collection(collection)
    else:
        for patch in patches:
            ax.add_patch(patch)

    if (show_localities or show_cities) and localities_path.exists():
        villages_x, villages_y = [], []
        cities_x, cities_y = [], []
        seats_x, seats_y = [], []
        with localities_path.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                x = float(row["x_km"])
                y = float(row["y_km"])
                if row.get("is_county_seat") == "1":
                    seats_x.append(x)
                    seats_y.append(y)
                elif row.get("is_urban") == "1" and row.get("is_uat_seat") == "1":
                    cities_x.append(x)
                    cities_y.append(y)
                elif show_localities:
                    villages_x.append(x)
                    villages_y.append(y)

        if villages_x:
            ax.scatter(villages_x, villages_y, s=2.0, color="#374151", alpha=0.42, linewidths=0, zorder=3, label="Villages")
        if cities_x:
            ax.scatter(cities_x, cities_y, s=16, color="#2563eb", edgecolors="white", linewidths=0.45, zorder=4, label="Cities & Towns")
        if seats_x:
            ax.scatter(seats_x, seats_y, s=42, marker="*", color="#dc2626", edgecolors="#111827", linewidths=0.4, zorder=4.5, label="County Seats")
        ax.legend(loc="lower left", fontsize=8, framealpha=0.92)

    if min_x < max_x and min_y < max_y:
        pad_x = max((max_x - min_x) * 0.03, 5.0)
        pad_y = max((max_y - min_y) * 0.03, 5.0)
        ax.set_xlim(min_x - pad_x, max_x + pad_x)
        ax.set_ylim(min_y - pad_y, max_y + pad_y)

    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("East–West (km)")
    ax.set_ylabel("South–North (km)")
    if title:
        ax.set_title(title, fontsize=12, fontweight="bold")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.4)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Display county borders for Romania from maps/ JSON files.")
    parser.add_argument(
        "map_file",
        nargs="?",
        default=DEFAULT_MAP_PATH.name,
        help="JSON filename inside maps/ (e.g. current_counties.json, proposed_15_ccir.json) or path to a JSON file. Defaults to current_counties.json.",
    )
    parser.add_argument("--compare", type=str, default=None, help="Optional second map filename (in maps/) or path for side-by-side comparison.")
    parser.add_argument("--border", action="store_true", help="Overlay Romania's national border outline (assets/romania_border.json).")
    parser.add_argument("--show-localities", action="store_true", help="Overlay all localities (villages, towns, cities) from data/localities.csv.")
    parser.add_argument("--show-cities", action="store_true", help="Overlay urban towns, cities, and county seats.")
    parser.add_argument("--no-labels", action="store_true", help="Hide county/region names (labels are drawn by default).")
    parser.add_argument("--no-fill", action="store_true", help="Draw borders only without polygon fill colors.")
    parser.add_argument("--alpha", type=float, default=0.72, help="Polygon fill opacity (default: 0.72).")
    parser.add_argument("--linewidth", type=float, default=0.9, help="Border line width (default: 0.9).")
    parser.add_argument("--title", type=str, default=None, help="Custom plot title.")
    parser.add_argument("--save", type=str, default=None, help="Save figure to image path (e.g. map.png) instead of opening GUI window.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    primary_path = resolve_map_path(args.map_file)
    primary_regions = load_regions(primary_path)
    border_path = BORDER_PATH if args.border else None
    show_labels = not args.no_labels

    if args.compare:
        compare_path = resolve_map_path(args.compare)
        compare_regions = load_regions(compare_path)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7.2), constrained_layout=True)
        plot_regions(
            ax1,
            primary_regions,
            fill=not args.no_fill,
            alpha=args.alpha,
            linewidth=args.linewidth,
            show_labels=show_labels,
            border_path=border_path,
            show_localities=args.show_localities,
            show_cities=args.show_cities,
            title=f"{primary_path.stem} ({len(primary_regions)} regions)",
        )
        plot_regions(
            ax2,
            compare_regions,
            fill=not args.no_fill,
            alpha=args.alpha,
            linewidth=args.linewidth,
            show_labels=show_labels,
            border_path=border_path,
            show_localities=args.show_localities,
            show_cities=args.show_cities,
            title=f"{compare_path.stem} ({len(compare_regions)} regions)",
        )
        if args.title:
            fig.suptitle(args.title, fontsize=14, fontweight="bold")
    else:
        fig, ax = plt.subplots(figsize=(11, 8.2), constrained_layout=True)
        default_title = f"Romania Regions — {primary_path.name} ({len(primary_regions)} regions)"
        plot_regions(
            ax,
            primary_regions,
            fill=not args.no_fill,
            alpha=args.alpha,
            linewidth=args.linewidth,
            show_labels=show_labels,
            border_path=border_path,
            show_localities=args.show_localities,
            show_cities=args.show_cities,
            title=args.title or default_title,
        )

    if args.save:
        out_path = Path(args.save)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=200)
        print(f"Saved map image to {out_path}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
