
from pathlib import Path

import geopandas as gpd
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

# 1. Load geographic data
buildings = gpd.read_file(RAW / "buildings.geojson")
park = gpd.read_file(RAW / "park.geojson")

print("=== Original Data ===")
print("Buildings:", len(buildings))
print("Park features:", len(park))
print("Building CRS:", buildings.crs)
print("Park CRS:", park.crs)

# 2. Check building heights
for col in ["height_roof", "ground_elevation"]:
    buildings[col] = pd.to_numeric(
        buildings[col], errors="coerce"
    )

valid_height = (
    buildings["height_roof"].notna()
    & (buildings["height_roof"] > 0)
)

print("\n=== Data Quality ===")
print("Valid heights:", valid_height.sum())
print("Missing or invalid heights:", (~valid_height).sum())
print(
    "Missing ground elevations:",
    buildings["ground_elevation"].isna().sum()
)

# Convert feet to meters
buildings["height_m"] = buildings["height_roof"] * 0.3048
buildings["ground_m"] = buildings["ground_elevation"] * 0.3048

print("\nBuilding height statistics (meters):")
print(buildings.loc[valid_height, "height_m"].describe())

# 3. Convert geographic coordinates to UTM
# EPSG:32618 = UTM Zone 18N, meters
buildings = buildings.to_crs("EPSG:32618")
park = park.to_crs("EPSG:32618")

buildings["geometry"] = buildings.geometry.make_valid()
park["geometry"] = park.geometry.make_valid()

park_geom = park.geometry.unary_union

print("\n=== Park Geometry ===")
print("Park area (m²):", round(park_geom.area, 2))

# 4. Generate observation points
spacing = 10

minx, miny, maxx, maxy = park_geom.bounds

points = []

for x in np.arange(minx, maxx, spacing):
    for y in np.arange(miny, maxy, spacing):
        point = Point(x, y)

        if park_geom.contains(point):
            points.append(point)

samples = gpd.GeoDataFrame(
    geometry=points,
    crs=park.crs
)

print("\n=== Sampling ===")
print("Initial observation points:", len(samples))

# Remove points located inside buildings
nearby = buildings[
    buildings.intersects(park_geom)
]

if not nearby.empty:
    occupied = nearby.geometry.unary_union
    samples = samples[
        ~samples.geometry.intersects(occupied)
    ].copy()

samples = samples.reset_index(drop=True)
samples["point_id"] = samples.index

print("Outdoor observation points:", len(samples))

# 5. Save observation points
samples.to_crs("EPSG:4326").to_file(
    PROCESSED / "sample_points.geojson",
    driver="GeoJSON"
)

# 6. Draw a map
fig, ax = plt.subplots(figsize=(12, 10))

display_area = park_geom.buffer(250)

local_buildings = buildings[
    buildings.intersects(display_area)
]

local_buildings.plot(
    ax=ax,
    color="#cccccc",
    edgecolor="white",
    linewidth=0.3
)

local_buildings[
    local_buildings["height_m"] > 0
].plot(
    ax=ax,
    column="height_m",
    cmap="viridis",
    legend=True,
    edgecolor="white",
    linewidth=0.3,
    legend_kwds={
        "label": "Building Height (m)",
        "shrink": 0.7
    }
)

park.plot(
    ax=ax,
    facecolor="#dce8c8",
    edgecolor="#52734d",
    linewidth=1.5,
    alpha=0.6
)

samples.plot(
    ax=ax,
    color="#b52b35",
    markersize=6
)

ax.set_xlim(minx - 250, maxx + 250)
ax.set_ylim(miny - 250, maxy + 250)

ax.set_title(
    "Bryant Park — Buildings and Observation Points",
    fontsize=16
)

ax.set_aspect("equal")
ax.set_axis_off()

plt.tight_layout()

plt.savefig(
    PROCESSED / "initial_map.png",
    dpi=200,
    bbox_inches="tight"
)

print("\nMap saved successfully!")

plt.show()
