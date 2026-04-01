"""
Route optimization logic for delivery route planner.

Pipeline:
  geocode_stops → determine_num_routes → cluster_stops → adjust_for_distance
  → enforce_capacity → assign_trucks → attach_colors → build_routes
"""

from __future__ import annotations

import colorsys
import math
import warnings
from typing import Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

P1000_CAPACITY = 500   # cubes
P700_CAPACITY = 350    # cubes
P700_COUNT = 3         # max P700 trucks available
P1000_COUNT = 13       # max P1000 trucks available
TOTAL_TRUCKS = 16
MIN_STOPS = 135        # minimum stops per route


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in miles between two lat/lon points."""
    R = 3958.8  # Earth radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def nearest_neighbor_distance(coords: list[tuple[float, float]]) -> float:
    """
    Greedy nearest-neighbor TSP approximation.
    Returns total chain distance in miles for a list of (lat, lon) tuples.
    """
    if len(coords) < 2:
        return 0.0
    unvisited = list(range(len(coords)))
    current = 0
    unvisited.remove(current)
    total = 0.0
    while unvisited:
        nearest = min(unvisited, key=lambda i: haversine(*coords[current], *coords[i]))
        total += haversine(*coords[current], *coords[nearest])
        current = nearest
        unvisited.remove(current)
    return total


# ---------------------------------------------------------------------------
# Geocoding
# ---------------------------------------------------------------------------

def geocode_stops(df: pd.DataFrame, postal_col: str) -> Tuple[pd.DataFrame, list[str]]:
    """
    Add 'lat' and 'lon' columns to df by looking up postal codes via pgeocode.
    Returns (enriched_df, list_of_failed_postal_codes).
    Rows that cannot be geocoded are dropped.
    """
    import pgeocode

    nomi = pgeocode.Nominatim("US")
    unique_zips = df[postal_col].astype(str).str.strip().str.zfill(5).unique()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        geo = nomi.query_postal_code(unique_zips.tolist())

    zip_map = {}
    failed = []
    for _, row in geo.iterrows():
        pc = str(row.get("postal_code", "")).strip().zfill(5)
        lat = row.get("latitude")
        lon = row.get("longitude")
        if pd.notna(lat) and pd.notna(lon):
            zip_map[pc] = (float(lat), float(lon))
        else:
            failed.append(pc)

    df = df.copy()
    norm_postal = df[postal_col].astype(str).str.strip().str.zfill(5)
    df["lat"] = norm_postal.map(lambda z: zip_map.get(z, (None, None))[0])
    df["lon"] = norm_postal.map(lambda z: zip_map.get(z, (None, None))[1])

    before = len(df)
    df = df.dropna(subset=["lat", "lon"]).reset_index(drop=True)
    dropped = before - len(df)
    if dropped:
        failed_unique = list(set(
            norm_postal[norm_postal.map(lambda z: z not in zip_map)].tolist()
        ))
        failed = failed_unique

    return df, failed


# ---------------------------------------------------------------------------
# Route count determination
# ---------------------------------------------------------------------------

def determine_num_routes(total_stops: int, total_cubes: float) -> int:
    """
    Determine the optimal number of routes given stop count and total cubes.

    Lower bound: enough routes to fit all cubes in P1000 trucks (500 each).
    Upper bound: no route falls below MIN_STOPS threshold.
    Result clamped to [1, TOTAL_TRUCKS].
    """
    min_n = math.ceil(total_cubes / P1000_CAPACITY)
    max_n = max(1, total_stops // MIN_STOPS)
    n = max(min_n, 1)
    n = min(n, max_n, TOTAL_TRUCKS)
    return max(n, 1)


# ---------------------------------------------------------------------------
# Clustering
# ---------------------------------------------------------------------------

def cluster_stops(df: pd.DataFrame, n_routes: int) -> pd.DataFrame:
    """
    Assign each stop to a route cluster via KMeans on (lat, lon).
    Adds 'route_id' column (0-indexed int).
    """
    df = df.copy()
    coords = df[["lat", "lon"]].values
    scaler = StandardScaler()
    coords_scaled = scaler.fit_transform(coords)

    n = min(n_routes, len(df))
    km = KMeans(n_clusters=n, n_init=10, random_state=42)
    df["route_id"] = km.fit_predict(coords_scaled)
    return df


# ---------------------------------------------------------------------------
# Distance-based stop adjustment
# ---------------------------------------------------------------------------

def _route_miles(df: pd.DataFrame, route_id: int) -> float:
    mask = df["route_id"] == route_id
    coords = list(zip(df.loc[mask, "lat"], df.loc[mask, "lon"]))
    return nearest_neighbor_distance(coords)


def adjust_for_distance(df: pd.DataFrame, max_passes: int = 3) -> pd.DataFrame:
    """
    Reassign boundary stops between routes so that routes with more driving
    miles receive fewer stops (inverse-proportional target).

    target_stops[i] = total_stops / Σ(1/rd) / rd[i]
    where rd[i] = miles[i] / mean(miles)
    """
    df = df.copy()
    route_ids = sorted(df["route_id"].unique())
    n = len(route_ids)
    total_stops = len(df)

    for _ in range(max_passes):
        miles = {r: _route_miles(df, r) for r in route_ids}
        mean_miles = np.mean(list(miles.values()))
        if mean_miles == 0:
            break

        rd = {r: miles[r] / mean_miles for r in route_ids}
        # Avoid division by zero
        rd = {r: max(rd[r], 0.01) for r in route_ids}
        sum_inv_rd = sum(1 / v for v in rd.values())
        target = {r: (total_stops / sum_inv_rd) / rd[r] for r in route_ids}

        # Centroids
        centroids = {
            r: (df.loc[df["route_id"] == r, "lat"].mean(),
                df.loc[df["route_id"] == r, "lon"].mean())
            for r in route_ids
        }

        changed = False
        for r_over in route_ids:
            if len(df[df["route_id"] == r_over]) <= target[r_over] + 1:
                continue
            # Find neighbour routes that are under-target
            for r_under in route_ids:
                if r_under == r_over:
                    continue
                if len(df[df["route_id"] == r_under]) >= target[r_under] - 1:
                    continue

                # Pick boundary stop in r_over closest to r_under centroid
                mask_over = df["route_id"] == r_over
                c_lat, c_lon = centroids[r_under]
                dists = df.loc[mask_over].apply(
                    lambda row: haversine(row["lat"], row["lon"], c_lat, c_lon),
                    axis=1
                )
                if dists.empty:
                    continue
                swap_idx = dists.idxmin()
                df.at[swap_idx, "route_id"] = r_under
                changed = True

                # Recheck bounds
                if len(df[df["route_id"] == r_over]) <= target[r_over] + 1:
                    break

        if not changed:
            break

    return df


# ---------------------------------------------------------------------------
# Capacity enforcement
# ---------------------------------------------------------------------------

def enforce_capacity(df: pd.DataFrame, cube_col: str) -> pd.DataFrame:
    """
    Split any route whose total cubes exceed P1000_CAPACITY (500) into two
    sub-routes via KMeans(2). Re-indexes all route IDs sequentially.
    """
    df = df.copy()
    changed = True
    while changed:
        changed = False
        route_ids = sorted(df["route_id"].unique())
        new_max_id = max(route_ids) + 1
        for r in route_ids:
            mask = df["route_id"] == r
            total_cubes = df.loc[mask, cube_col].sum()
            if total_cubes > P1000_CAPACITY:
                sub = df.loc[mask, ["lat", "lon"]].values
                if len(sub) < 2:
                    continue
                km = KMeans(n_clusters=2, n_init=5, random_state=42)
                labels = km.fit_predict(sub)
                idxs = df.index[mask].tolist()
                for i, idx in enumerate(idxs):
                    if labels[i] == 1:
                        df.at[idx, "route_id"] = new_max_id
                new_max_id += 1
                changed = True

    # Reindex route IDs as 0, 1, 2, ...
    id_map = {old: new for new, old in enumerate(sorted(df["route_id"].unique()))}
    df["route_id"] = df["route_id"].map(id_map)
    return df


# ---------------------------------------------------------------------------
# Truck assignment
# ---------------------------------------------------------------------------

def assign_trucks(route_summary: pd.DataFrame) -> pd.DataFrame:
    """
    Assign truck types to routes.
    P700 (350 cubes) is assigned to up to P700_COUNT routes with the lowest
    cube totals, provided those totals do not exceed P700_CAPACITY.
    All other routes get P1000 (500 cubes).
    Adds: 'truck_type', 'truck_capacity', 'over_capacity' columns.
    """
    df = route_summary.copy().sort_values("total_cubes").reset_index(drop=True)
    df["truck_type"] = "P1000"
    df["truck_capacity"] = P1000_CAPACITY

    p700_assigned = 0
    for idx in df.index:
        if p700_assigned >= P700_COUNT:
            break
        if df.at[idx, "total_cubes"] <= P700_CAPACITY:
            df.at[idx, "truck_type"] = "P700"
            df.at[idx, "truck_capacity"] = P700_CAPACITY
            p700_assigned += 1

    df["over_capacity"] = df["total_cubes"] > df["truck_capacity"]
    return df.sort_values("route_id").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Color generation
# ---------------------------------------------------------------------------

def generate_route_colors(n: int) -> list[str]:
    """Return n evenly-spaced, visually distinct hex colors."""
    colors = []
    for i in range(n):
        hue = i / n
        r, g, b = colorsys.hls_to_rgb(hue, 0.45, 0.75)
        colors.append("#{:02x}{:02x}{:02x}".format(
            int(r * 255), int(g * 255), int(b * 255)
        ))
    return colors


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def build_routes(
    df: pd.DataFrame,
    col_map: dict[str, str],
) -> Tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """
    Full route-building pipeline.

    Parameters
    ----------
    df      : Raw DataFrame from uploaded CSV (already filtered to Delivery stops)
    col_map : Mapping of logical field → actual CSV column name, keys:
              'stop_id', 'postal_code', 'cube', 'address', 'city', 'state',
              'firm_name', 'stop_type', 'stop_class'

    Returns
    -------
    stops_df       : df enriched with lat, lon, route_id, route_label, color
    route_summary  : One row per route with stats + truck assignment
    failed_zips    : List of postal codes that could not be geocoded
    """
    cube_col = col_map["cube"]

    # 1. Geocode
    stops_df, failed_zips = geocode_stops(df, col_map["postal_code"])
    if stops_df.empty:
        raise ValueError("No stops could be geocoded. Check postal code column.")

    # Coerce cube column to numeric, fill missing with 0
    stops_df[cube_col] = pd.to_numeric(stops_df[cube_col], errors="coerce").fillna(0)

    total_stops = len(stops_df)
    total_cubes = stops_df[cube_col].sum()

    # 2. Determine route count
    n_routes = determine_num_routes(total_stops, total_cubes)

    # 3. Cluster
    stops_df = cluster_stops(stops_df, n_routes)

    # 4. Adjust for distance
    stops_df = adjust_for_distance(stops_df)

    # 5. Enforce capacity
    stops_df = enforce_capacity(stops_df, cube_col)

    # 6. Build route summary
    route_ids = sorted(stops_df["route_id"].unique())
    summary_rows = []
    for r in route_ids:
        mask = stops_df["route_id"] == r
        r_df = stops_df[mask]
        coords = list(zip(r_df["lat"], r_df["lon"]))
        summary_rows.append({
            "route_id": r,
            "stop_count": len(r_df),
            "total_cubes": round(r_df[cube_col].sum(), 2),
            "total_miles": round(nearest_neighbor_distance(coords), 2),
        })
    route_summary = pd.DataFrame(summary_rows)

    # 7. Assign trucks
    route_summary = assign_trucks(route_summary)

    # 8. Attach colors and labels
    n_final = len(route_summary)
    colors = generate_route_colors(n_final)
    route_summary["color"] = colors
    route_summary["route_label"] = [f"Route {i + 1}" for i in range(n_final)]

    # Merge labels and colors back to stops
    id_to_label = dict(zip(route_summary["route_id"], route_summary["route_label"]))
    id_to_color = dict(zip(route_summary["route_id"], route_summary["color"]))
    stops_df["route_label"] = stops_df["route_id"].map(id_to_label)
    stops_df["color"] = stops_df["route_id"].map(id_to_color)

    return stops_df, route_summary, failed_zips
