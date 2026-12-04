
from pathlib import Path
from typing import Any
import json

import numpy as np
import pandas as pd
import pvlib
import matplotlib.pyplot as plt


# ==========================================
# 1. Configuration
# ==========================================

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "processed"
OUTPUT.mkdir(parents=True, exist_ok=True)

LATITUDE = 40.7536
LONGITUDE = -73.9832
TIMEZONE = "America/New_York"

YEAR = 2026
INTERVAL_MINUTES = 15


# ==========================================
# 2. Generate timestamps
# ==========================================

times = pd.date_range(
    start=f"{YEAR}-01-01",
    end=f"{YEAR + 1}-01-01",
    freq=f"{INTERVAL_MINUTES}min",
    tz=TIMEZONE,
    inclusive="left"
)

print("Calculating solar positions...")
print("Number of timestamps:", len(times))


# ==========================================
# 3. Calculate solar positions
# ==========================================

solar_raw = pd.DataFrame(
    pvlib.solarposition.get_solarposition(
        time=times,
        latitude=LATITUDE,
        longitude=LONGITUDE,
        method="nrel_numpy"
    )
)

# Explicitly construct a DataFrame
# to avoid ambiguous type inference.

elevation = solar_raw["elevation"].to_numpy(dtype=float)
azimuth = solar_raw["azimuth"].to_numpy(dtype=float)

solar = pd.DataFrame(
    {
        "elevation": elevation,
        "azimuth": azimuth,
        "date": times.strftime("%Y-%m-%d"),
        "time": times.strftime("%H:%M"),
        "daylight": elevation > 0
    },
    index=times
)

solar.index.name = "timestamp"


# ==========================================
# 4. Validate solar data
# ==========================================

if not np.isfinite(elevation).all():
    raise ValueError("Invalid solar elevation values")

if not np.isfinite(azimuth).all():
    raise ValueError("Invalid solar azimuth values")

if np.any((azimuth < 0) | (azimuth >= 360)):
    raise ValueError("Solar azimuth outside valid range")

if np.any((elevation < -90) | (elevation > 90)):
    raise ValueError("Solar elevation outside valid range")

print("Solar data validation passed.")


# ==========================================
# 5. Export CSV
# ==========================================

csv_path = OUTPUT / "solar_positions.csv"

solar.to_csv(
    csv_path,
    index=True,
    index_label="timestamp"
)

print("CSV saved:", csv_path)


# ==========================================
# 6. Export JSON for the dashboard
# ==========================================

result: dict[str, list[dict[str, Any]]] = {}

for i in range(len(times)):

    timestamp = pd.Timestamp(times[i])

    date_str = timestamp.strftime("%Y-%m-%d")
    time_str = timestamp.strftime("%H:%M")

    az = float(azimuth[i])
    el = float(elevation[i])

    record = {
        "time": time_str,
        "timestamp": timestamp.isoformat(),
        "azimuth": round(az, 6),
        "elevation": round(el, 6),
        "daylight": el > 0
    }

    if date_str not in result:
        result[date_str] = []

    result[date_str].append(record)

json_path = OUTPUT / "solar_positions.json"

with open(json_path, "w", encoding="utf-8") as f:
    json.dump(
        result,
        f,
        separators=(",", ":"),
        allow_nan=False
    )

print("JSON saved:", json_path)


# ==========================================
# 7. Representative seasonal dates
# ==========================================

seasons = [
    ("Spring", f"{YEAR}-03-20", "#009E73", "-"),
    ("Summer", f"{YEAR}-06-21", "#E69F00", "--"),
    ("Autumn", f"{YEAR}-09-22", "#0072B2", "-."),
    ("Winter", f"{YEAR}-12-21", "#CC79A7", ":")
]

date_labels = np.asarray(
    times.strftime("%Y-%m-%d")
)

fig, ax = plt.subplots(figsize=(11, 6))


# ==========================================
# 8. Plot seasonal solar paths
# ==========================================

print("\n=== Seasonal Solar Statistics ===")

for season, date, color, linestyle in seasons:

    mask = (
        (date_labels == date)
        & (elevation > 0)
    )

    day_azimuth = azimuth[mask]
    day_elevation = elevation[mask]

    if day_elevation.size == 0:
        print("No daylight data for:", date)
        continue

    max_elevation = float(np.max(day_elevation))

    daylight_hours = (
        day_elevation.size
        * INTERVAL_MINUTES
        / 60
    )

    ax.plot(
        day_azimuth,
        day_elevation,
        label=season,
        color=color,
        linestyle=linestyle,
        linewidth=2.5
    )

    print(f"\n{season}: {date}")
    print(f"Maximum elevation: {max_elevation:.2f} degrees")
    print(f"Daylight hours: {daylight_hours:.2f}")


# ==========================================
# 9. Chart styling
# ==========================================

ax.set_xlim(0, 360)
ax.set_ylim(0, 90)

ax.set_xticks([0, 90, 180, 270, 360])

ax.set_xticklabels([
    "N (0°)",
    "E (90°)",
    "S (180°)",
    "W (270°)",
    "N (360°)"
])

ax.set_yticks(np.arange(0, 91, 15))

ax.set_xlabel("Solar Azimuth (degrees)")
ax.set_ylabel("Solar Elevation (degrees)")

ax.set_title(
    "Seasonal Solar Paths — Bryant Park",
    fontsize=16,
    fontweight="bold"
)

ax.grid(
    True,
    alpha=0.15,
    linestyle="--"
)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

ax.legend(
    loc="upper right",
    frameon=False
)

fig.tight_layout()


# ==========================================
# 10. Save chart
# ==========================================

plot_path = OUTPUT / "solar_paths.png"

fig.savefig(
    plot_path,
    dpi=200,
    bbox_inches="tight"
)

print("\n=== Solar Data Summary ===")
print("Year:", YEAR)
print("Timezone:", TIMEZONE)
print("Interval:", INTERVAL_MINUTES, "minutes")
print("Total timestamps:", len(times))
print("Number of days:", len(result))
print("CSV file:", csv_path)
print("JSON file:", json_path)
print("Plot file:", plot_path)

print("\nAll solar data generated successfully!")

plt.show()

