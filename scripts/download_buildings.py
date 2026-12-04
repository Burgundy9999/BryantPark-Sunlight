
import requests
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "raw"
OUTPUT.mkdir(parents=True, exist_ok=True)

url = "https://data.cityofnewyork.us/resource/5zhs-2jue.geojson"

# Approximate study area around Bryant Park
north = 40.763
south = 40.744
west = -73.996
east = -73.970

params = {
    "$where": (
        f"within_box(the_geom, {north}, {west}, "
        f"{south}, {east})"
    ),
    "$limit": 50000,
    "$select": (
        "the_geom, doitt_id, name, "
        "height_roof, ground_elevation"
    )
}

response = requests.get(url, params=params, timeout=120)
response.raise_for_status()

data = response.json()

if data.get("type") != "FeatureCollection":
    raise ValueError("Unexpected API response")

features = data["features"]

if not features:
    raise ValueError("No buildings returned")

path = OUTPUT / "buildings.geojson"

with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f)

print("Download successful!")
print("Number of buildings:", len(features))
print("Saved to:", path)

print("\nExample building:")
print(features[0]["properties"])
