# Sun or Shade? — Bryant Park (V11)

An interactive explorer of modeled potential direct sunlight in Bryant Park, New York City.

## Run
Extract into the existing finalProject folder, replacing frontend files while retaining all existing data and preprocessing scripts. From the project root run:

```powershell
& "D:\Anaconda\python.exe" -m http.server 8000
```

Open http://localhost:8000/ or use VS Code Live Server. Do not open index.html via file://. Internet access is required for the pinned Three.js and D3 CDN imports. No npm installation is required.

Required processed files: scene.json, daily_sunlight.json, horizon_profiles.json and days/2026-01-01.json through days/2026-12-31.json under data/processed/. The update archive does not contain these files. Keep the original Python preprocessing scripts. Optional park_details.json and its preparation script are included.

## Explore
- Global month/day and time controls, seasonal shortcuts and playback. Dates refer to the 2026 model; DST days use their actual timestamp counts.
- Spatial sunlight: instantaneous sample states and illustrative 3D shadows. Left-drag rotates; right-drag or Shift-left drag pans; wheel zooms. In 2D, drag to pan. Reset restores the active view. Sample size and opacity are display settings, not changes to sampling resolution.
- Select up to two locations; default locations are the annual maximum and median. Click again to deselect. A/B follow selection order; point IDs remain fixed.
- Daily comparison: aligned intervals, hatched night encoding, shared time cursor and daily totals.
- Solar path & skyline: focused location, optional independent month/day comparison, draggable current solar path, and building obstruction highlighting when applicable.
- Annual exposure: aligned calendars for both locations or a shared trend chart. Hover for details; click to change the global date. Show on map locates a sample. On narrow screens, scroll the annual chart horizontally.
- Overview metrics summarize sampled locations, not exact park area. Tied maxima use the first sample in data order.

## Data and model
NYC Open Data building footprints and park boundaries; OpenStreetMap context (ODbL); pvlib solar geometry. UTM 18N local coordinates, true-north correction, flat ground, LOD1-style extrusions, 10 m sample spacing, 15-minute time steps and 1-degree horizon sampling. Trees and weather are excluded. Missing building heights are excluded and geographic coverage is limited. The results are modeled potential direct sunlight, not observations or thermal comfort. Three.js shadow mapping is illustrative and can differ from the quantitative horizon model. OSM paths without mapped area use illustrative 1.6 m widths; relation-only areas are not reconstructed. Distant buildings remain shadow casters but are not drawn as visible surfaces.

## Verification
Check date/time linkage, 2D/3D navigation and opacity, A/B selection, timeline and solar dragging, comparison date, obstruction location, calendar/trend selection and keyboard controls. V11 adds redundant night texture, explicit timeline legend and end tick, DST note, elevation axis label, annual minimum display width and consistent nearest-date trend selection. The palette is not certified perceptually uniform or CVD-safe. Full browser, WebGL, accessibility, performance and field validation remain to be performed. If WebGL fails, use the 2D fallback.

### Daily exposure map
Switch between Instant and Daily exposure. Daily defaults to 2D, uses a fixed 0–9 h scale shared with the annual calendar, and disables dynamic shadows in 3D. The minimum sunlight slider uses 15-minute increments; samples below the threshold turn gray but remain selectable. Clear restores the zero threshold. Date changes preserve the threshold; time changes still update the other views. Locate blocking building returns to Instant 3D.
