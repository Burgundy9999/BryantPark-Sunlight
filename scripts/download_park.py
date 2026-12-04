
import requests
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "raw"
OUTPUT.mkdir(parents=True, exist_ok=True)

url = "https://data.cityofnewyork.us/resource/enfh-gkve.geojson"

params = {
    "$where": "upper(signname) like '%BRYANT PARK%'",
    "$limit": 100
}

response = requests.get(url, params=params, timeout=120)
response.raise_for_status()

data = response.json()
features = data.get("features", [])

if not features:
    raise ValueError("Bryant Park not found")

path = OUTPUT / "park.geojson"

with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f)

print("Download successful!")
print("Number of features:", len(features))

for feature in features:
    p = feature["properties"]
    print("Park name:", p.get("signname"))
    print("Park ID:", p.get("gispropnum"))
    print("Area (acres):", p.get("acres"))
    print("Geometry:", feature["geometry"]["type"])

print("Saved to:", path)
