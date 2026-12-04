
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import json
import requests
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

RAW.mkdir(parents=True, exist_ok=True)

# ==========================================
# 1. Calculate bounding box
# ==========================================

park = gpd.read_file(
    RAW / "park.geojson"
).to_crs("EPSG:32618")

area = park.geometry.union_all().buffer(30)

area_wgs84 = gpd.GeoSeries(
    [area], crs="EPSG:32618"
).to_crs("EPSG:4326")

west, south, east, north = area_wgs84.total_bounds

bbox = f"{west},{south},{east},{north}"

print("Bounding box:", bbox)

# ==========================================
# 2. Download from official OSM API
# ==========================================

url = "https://api.openstreetmap.org/api/0.6/map"

print("\nDownloading OpenStreetMap data...")

response = requests.get(
    url,
    params={"bbox": bbox},
    timeout=(10, 60),
    headers={
        "User-Agent": "BryantParkStudentVisualization/1.0"
    }
)

print("HTTP status:", response.status_code)

response.raise_for_status()

xml_path = RAW / "park_details.osm"
xml_path.write_bytes(response.content)

print("Raw OSM file saved:", xml_path)

# ==========================================
# 3. Parse XML
# ==========================================

root = ET.fromstring(response.content)

nodes = {}
ways = {}
elements = []

def get_tags(element):

    return {
        tag.attrib["k"]: tag.attrib["v"]
        for tag in element.findall("tag")
    }

# ==========================================
# 4. Parse nodes
# ==========================================

for node in root.findall("node"):

    node_id = int(node.attrib["id"])

    item = {
        "type": "node",
        "id": node_id,
        "lat": float(node.attrib["lat"]),
        "lon": float(node.attrib["lon"]),
        "tags": get_tags(node)
    }

    nodes[node_id] = item

    if item["tags"]:
        elements.append(item)

# ==========================================
# 5. Parse ways
# ==========================================

for way in root.findall("way"):

    way_id = int(way.attrib["id"])

    refs = [
        int(nd.attrib["ref"])
        for nd in way.findall("nd")
    ]

    geometry = [
        {
            "lat": nodes[ref]["lat"],
            "lon": nodes[ref]["lon"]
        }
        for ref in refs
        if ref in nodes
    ]

    item = {
        "type": "way",
        "id": way_id,
        "nodes": refs,
        "geometry": geometry,
        "tags": get_tags(way),
        "geometry_complete": all(
            ref in nodes for ref in refs
        )
    }

    ways[way_id] = item

    if item["tags"]:
        elements.append(item)

# ==========================================
# 6. Parse relations
# ==========================================

for relation in root.findall("relation"):

    members = []

    for member in relation.findall("member"):

        member_type = member.attrib["type"]
        ref = int(member.attrib["ref"])

        item = {
            "type": member_type,
            "ref": ref,
            "role": member.attrib.get("role", "")
        }

        if member_type == "way" and ref in ways:

            item["geometry"] = ways[ref]["geometry"]
            item["geometry_complete"] = (
                ways[ref]["geometry_complete"]
            )

        elif member_type == "node" and ref in nodes:

            item["lat"] = nodes[ref]["lat"]
            item["lon"] = nodes[ref]["lon"]

        members.append(item)

    elements.append({
        "type": "relation",
        "id": int(relation.attrib["id"]),
        "tags": get_tags(relation),
        "members": members
    })

# ==========================================
# 7. Export JSON
# ==========================================

output = RAW / "park_details_osm.json"

data = {
    "source": "OpenStreetMap",
    "license": "ODbL",
    "elements": elements
}

with open(output, "w", encoding="utf-8") as f:

    json.dump(
        data,
        f,
        ensure_ascii=False,
        indent=2
    )

print("\n=== Download Statistics ===")
print("Total nodes:", len(nodes))
print("Total ways:", len(ways))
print("Tagged elements:", len(elements))

# ==========================================
# 8. Inspect feature categories
# ==========================================

keys = [
    "leisure",
    "landuse",
    "natural",
    "highway",
    "amenity",
    "surface",
    "barrier",
    "man_made",
    "area:highway",
    "building",
    "tourism"
]

counts = Counter()

for element in elements:

    tags = element.get("tags", {})

    for key in keys:

        if key in tags:

            counts[f"{key}={tags[key]}"] += 1

print("\n=== Feature Categories ===")

for key, count in counts.most_common():

    print(f"{key}: {count}")

print("\n=== Named Features ===")

for element in elements:

    tags = element.get("tags", {})

    if "name" in tags:

        print(
            tags["name"],
            "|",
            element["type"]
        )

print("\n=== Completed ===")
print("Saved to:", output)
