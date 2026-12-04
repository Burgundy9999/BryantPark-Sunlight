
from pathlib import Path
import json
import time

import geopandas as gpd
import numpy as np
import pandas as pd

from shapely.geometry import LineString
from shapely.geometry.polygon import orient
from shapely.strtree import STRtree
from pyproj import Proj


# ==========================================
# 1. Configuration
# ==========================================

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "processed"

OUTPUT.mkdir(parents=True, exist_ok=True)

CRS = "EPSG:32618"

RAY_LENGTH = 2000.0
AZIMUTH_STEP = 1
INTERVAL_MINUTES = 15

start_time = time.perf_counter()


# ==========================================
# 2. Load data
# ==========================================

print("Loading geographic data...")

buildings = gpd.read_file(
    RAW / "buildings.geojson"
).to_crs(CRS)

park = gpd.read_file(
    RAW / "park.geojson"
).to_crs(CRS)

samples = gpd.read_file(
    OUTPUT / "sample_points.geojson"
).to_crs(CRS)

samples = samples.sort_values(
    "point_id"
).reset_index(drop=True)

buildings["geometry"] = (
    buildings.geometry.make_valid()
)

park["geometry"] = park.geometry.make_valid()

park_geom = park.geometry.union_all()

buildings["height_m"] = (
    pd.to_numeric(
        buildings["height_roof"],
        errors="coerce"
    ) * 0.3048
)

valid = (
    buildings["height_m"].notna()
    & (buildings["height_m"] > 0)
    & (~buildings.geometry.is_empty)
    & buildings.geometry.notna()
)

buildings = buildings.loc[valid].copy()

buildings = buildings.explode(
    index_parts=False
).reset_index(drop=True)

buildings = buildings[
    buildings.geometry.geom_type == "Polygon"
].reset_index(drop=True)

# Flat-ground approximation:
# All buildings and sample points share z = 0.

heights = buildings["height_m"].to_numpy(
    dtype=float
)

geometries = list(buildings.geometry)

print("Building polygons:", len(geometries))
print("Observation points:", len(samples))


# ==========================================
# 3. Local coordinate system
# ==========================================

center = park_geom.centroid

origin_x = float(center.x)
origin_y = float(center.y)

center_wgs84 = gpd.GeoSeries(
    [center], crs=CRS
).to_crs("EPSG:4326").iloc[0]

# Correct the difference between
# UTM grid north and geographic true north.

projection = Proj(CRS)

convergence = float(
    projection.get_factors(
        center_wgs84.x,
        center_wgs84.y
    ).meridian_convergence
)

print("Grid convergence:", convergence)

# Azimuth convention:
# 0 = North, 90 = East,
# 180 = South, 270 = West.

angles = np.arange(
    0, 360, AZIMUTH_STEP,
    dtype=float
)

grid_angles = np.radians(
    angles - convergence
)

dx = np.sin(grid_angles)
dy = np.cos(grid_angles)


# ==========================================
# 4. Build spatial index
# ==========================================

print("Building spatial index...")

tree = STRtree(geometries)

n_points = len(samples)
n_angles = len(angles)

horizon = np.zeros(
    (n_points, n_angles),
    dtype=np.float32
)

blockers = np.full(
    (n_points, n_angles),
    -1,
    dtype=np.int32
)


# ==========================================
# 5. Calculate horizon profiles
# ==========================================

print("\nCalculating horizon profiles...")

for i, point in enumerate(samples.geometry):

    rays = [
        LineString([
            (point.x, point.y),
            (
                point.x + RAY_LENGTH * vx,
                point.y + RAY_LENGTH * vy
            )
        ])
        for vx, vy in zip(dx, dy)
    ]

    # Query only buildings intersecting each ray.
    pairs = tree.query(
        rays,
        predicate="intersects"
    )

    for ray_idx, building_idx in zip(
        pairs[0], pairs[1]
    ):

        ray_idx = int(ray_idx)
        building_idx = int(building_idx)

        intersection = rays[ray_idx].intersection(
            geometries[building_idx]
        )

        if intersection.is_empty:
            continue

        distance = max(
            point.distance(intersection),
            0.01
        )

        height = heights[building_idx]

        obstruction = np.degrees(
            np.arctan2(height, distance)
        )

        if obstruction > horizon[i, ray_idx]:

            horizon[i, ray_idx] = obstruction

            blockers[i, ray_idx] = building_idx

    if (i + 1) % 10 == 0 or i + 1 == n_points:

        elapsed = time.perf_counter() - start_time

        print(
            f"Points: {i + 1}/{n_points} "
            f"| Elapsed: {elapsed:.1f}s"
        )


# ==========================================
# 6. Save horizon profiles
# ==========================================

np.save(
    OUTPUT / "horizon_profiles.npy",
    horizon
)

np.save(
    OUTPUT / "blocking_buildings.npy",
    blockers
)

horizon_data = {
    "azimuths": angles.tolist(),
    "profiles": np.round(
        horizon.astype(float), 2
    ).tolist(),
    "blockers": blockers.tolist()
}

with open(
    OUTPUT / "horizon_profiles.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        horizon_data,
        f,
        separators=(",", ":"),
        allow_nan=False
    )

print("\nHorizon profiles saved.")


# ==========================================
# 7. Calculate annual sunlight
# ==========================================

print("Calculating annual sunlight states...")

solar = pd.read_csv(
    OUTPUT / "solar_positions.csv"
)

solar_azimuth = solar["azimuth"].to_numpy(
    dtype=float
)

solar_elevation = solar["elevation"].to_numpy(
    dtype=float
)

# Interpolate between neighboring
# horizon azimuth samples.

positions = solar_azimuth / AZIMUTH_STEP

left = np.floor(positions).astype(int) % n_angles

right = (left + 1) % n_angles

weight = positions - np.floor(positions)

# Matrix shape:
# observation points x timestamps

threshold = (
    horizon[:, left] * (1 - weight)
    + horizon[:, right] * weight
)

sunlit = (
    (solar_elevation[None, :] > 0)
    & (
        solar_elevation[None, :]
        > threshold
    )
)

print("Sunlight matrix shape:", sunlit.shape)

np.save(
    OUTPUT / "sunlight_matrix.npy",
    sunlit
)


# ==========================================
# 8. Aggregate daily sunlight duration
# ==========================================

dates = solar["date"].astype(str).to_numpy()

unique_dates = np.unique(dates)

daily_hours = np.zeros(
    (n_points, len(unique_dates)),
    dtype=np.float32
)

for j, date in enumerate(unique_dates):

    mask = dates == date

    daily_hours[:, j] = (
        sunlit[:, mask].sum(axis=1)
        * INTERVAL_MINUTES / 60
    )

annual_hours = daily_hours.sum(axis=1)

daily_data = {
    "dates": unique_dates.tolist(),
    "hours": daily_hours.tolist(),
    "annual_hours": annual_hours.tolist()
}

with open(
    OUTPUT / "daily_sunlight.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        daily_data,
        f,
        separators=(",", ":"),
        allow_nan=False
    )

print("Daily sunlight duration saved.")


# ==========================================
# 9. Export individual days
# ==========================================

# Each day is loaded only when needed.
# State encoding:
# 0 = Shade
# 1 = Direct sunlight
# 2 = Night

daily_folder = OUTPUT / "days"

daily_folder.mkdir(
    parents=True,
    exist_ok=True
)

for date in unique_dates:

    indices = np.flatnonzero(
        dates == date
    )

    day_states = sunlit[:, indices].astype(
        np.uint8
    )

    night = solar_elevation[indices] <= 0

    day_states[:, night] = 2

    # Store each point as a compact string.
    # Character positions correspond to
    # the day's actual timestamps.

    states = [
        "".join(map(str, row.tolist()))
        for row in day_states
    ]

    records = {
        "date": str(date),
        "timestamps": solar.iloc[
            indices
        ]["timestamp"].tolist(),
        "times": solar.iloc[
            indices
        ]["time"].tolist(),
        "azimuth": np.round(
            solar_azimuth[indices], 4
        ).tolist(),
        "elevation": np.round(
            solar_elevation[indices], 4
        ).tolist(),
        "states": states
    }

    with open(
        daily_folder / f"{date}.json",
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            records,
            f,
            separators=(",", ":"),
            allow_nan=False
        )

print("Individual daily files saved.")


# ==========================================
# 10. Export Three.js scene geometry
# ==========================================

print("\nExporting 3D scene geometry...")


def local_ring(ring):

    return [
        [
            round(float(x - origin_x), 3),
            round(float(y - origin_y), 3)
        ]
        for x, y in ring.coords
    ]


def polygon_data(polygon):

    polygon = orient(
        polygon,
        sign=1.0
    )

    return {
        "outer": local_ring(
            polygon.exterior
        ),
        "holes": [
            local_ring(ring)
            for ring in polygon.interiors
        ]
    }


scene_buildings = []

for i, row in buildings.iterrows():

    geometry = row.geometry

    name = row.get("name")

    if pd.isna(name):
        name = None

    scene_buildings.append({
        "id": int(i),
        "name": name,
        "height": round(
            float(row["height_m"]), 3
        ),
        "polygon": polygon_data(geometry)
    })


park_polygons = []

for geometry in park.geometry:

    if geometry.geom_type == "Polygon":

        park_polygons.append(
            polygon_data(geometry)
        )

    elif geometry.geom_type == "MultiPolygon":

        for polygon in geometry.geoms:

            park_polygons.append(
                polygon_data(polygon)
            )


scene_points = []

for i, row in samples.iterrows():

    scene_points.append({
        "id": int(i),
        "point_id": int(row["point_id"]),
        "x": round(
            float(row.geometry.x - origin_x), 3
        ),
        "y": round(
            float(row.geometry.y - origin_y), 3
        )
    })


scene = {
    "coordinate_system": {
        "crs": CRS,
        "units": "meters",
        "origin_x": origin_x,
        "origin_y": origin_y,
        "grid_convergence": convergence
    },
    "model": {
        "ground": "flat",
        "azimuth_step": AZIMUTH_STEP,
        "interval_minutes": INTERVAL_MINUTES,
        "ray_length": RAY_LENGTH,
        "building_model": "LOD1-style extrusion"
    },
    "buildings": scene_buildings,
    "park": park_polygons,
    "points": scene_points
}

with open(
    OUTPUT / "scene.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        scene,
        f,
        separators=(",", ":"),
        allow_nan=False
    )


# ==========================================
# 11. Validation and summary
# ==========================================

print("\n=== Horizon Statistics ===")

print("Minimum angle:", float(horizon.min()))
print("Maximum angle:", float(horizon.max()))
print("Mean angle:", float(horizon.mean()))

print("\n=== Annual Sunlight Statistics ===")

print("Observation points:", n_points)

print(
    "Minimum annual hours:",
    float(annual_hours.min())
)

print(
    "Maximum annual hours:",
    float(annual_hours.max())
)

print(
    "Mean annual hours:",
    float(annual_hours.mean())
)

print("\n=== Representative Dates ===")

for date in [
    "2026-03-20",
    "2026-06-21",
    "2026-09-22",
    "2026-12-21"
]:

    matches = np.flatnonzero(
        unique_dates == date
    )

    if len(matches) == 0:
        continue

    values = daily_hours[:, matches[0]]

    print(
        f"{date}: "
        f"min={values.min():.2f}h, "
        f"mean={values.mean():.2f}h, "
        f"max={values.max():.2f}h"
    )

assert np.isfinite(horizon).all()
assert np.all(horizon >= 0)
assert np.all(horizon <= 90)

assert not sunlit[
    :, solar_elevation <= 0
].any()

assert len(scene_points) == n_points

elapsed = time.perf_counter() - start_time

print("\n=== Completed ===")

print("Scene buildings:", len(scene_buildings))
print("Scene points:", len(scene_points))
print("Total days:", len(unique_dates))
print(f"Total runtime: {elapsed:.1f} seconds")

print("All files saved to:", OUTPUT)
