"""Deterministic synthetic fixtures generator for the Wildfire Planning Cell Assistant.

Generates:
1. Synthetic circle fires:
   - circle_12_cumulative.geojson (12 steps, cumulative, 0-720 min, r=100m/min*t)
   - circle_235_cumulative.geojson (235 steps, cumulative, id only, matching Rebaute)
   - circle_front.geojson (12 non-nested ring buffers to test front semantics)
2. Tiny OSM layers:
   - display_buildings.geojson (school with ETA 40m, hospital, residences)
   - display_roads.geojson (through-road cut at 30m, dead-end impasse)
   - display_water.geojson (water polygon, waterway)
   - display_power.geojson (power transmission line)
3. Tiny DEM raster (30m, EPSG:2154, with slope and thalweg)
4. Tiny Vegetation / Fuel raster (10m, EPSG:2154, categorized)

Follows NFR-5 and A-19. Deterministic and fast (< 3s).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyproj
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, Polygon, mapping

# Center in EPSG:2154 (Lambert-93) near Occitanie / Aude
ORIGIN_X = 650000.0
ORIGIN_Y = 6250000.0

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)
transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def project_geom_to_4326(geom):
    """Project a Shapely geometry from EPSG:2154 to EPSG:4326."""
    from shapely.ops import transform
    return transform(transformer_2154_to_4326.transform, geom)


def generate_circle_fires(fixtures_dir: Path) -> dict[str, Path]:
    """Generate 12-step cumulative, 235-step cumulative, and 12-step front fires."""
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    paths = {}

    # 1. circle_12_cumulative.geojson
    # 12 steps over 720 min: step 1 at 10 min, then steps up to 720 min
    # r(t) = 100 m/min * t, so at 10 min r=1000m, at 720 min r=72000m
    features_12 = []
    times_12 = [10.0] + [float(round(t, 2)) for t in np.linspace(70, 720, 11)]
    for idx, t in enumerate(times_12):
        radius = 100.0 * float(t)
        poly_2154 = Point(ORIGIN_X, ORIGIN_Y).buffer(radius, quad_segs=32)
        poly_4326 = project_geom_to_4326(poly_2154)
        features_12.append({
            "type": "Feature",
            "properties": {
                "id": idx + 1,
                "step": idx + 1,
                "time_min": float(round(t, 2)),
            },
            "geometry": mapping(poly_4326),
        })

    p12 = fixtures_dir / "circle_12_cumulative.geojson"
    with open(p12, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features_12}, f, indent=2)
    paths["circle_12_cumulative"] = p12

    # 2. circle_235_cumulative.geojson
    # 235 steps over 720 min, only "id" attribute (matching real Rebaute file format)
    features_235 = []
    times_235 = np.linspace(10, 720, 235)
    for idx, t in enumerate(times_235):
        radius = 100.0 * float(t)
        poly_2154 = Point(ORIGIN_X, ORIGIN_Y).buffer(radius, quad_segs=16)
        poly_4326 = project_geom_to_4326(poly_2154)
        features_235.append({
            "type": "Feature",
            "properties": {
                "id": idx + 5,  # Rebaute ids start at 5
            },
            "geometry": mapping(poly_4326),
        })

    p235 = fixtures_dir / "circle_235_cumulative.geojson"
    with open(p235, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features_235}, f, indent=2)
    paths["circle_235_cumulative"] = p235

    # 3. circle_front.geojson (non-nested rings to trigger "front" semantics)
    features_front = []
    for idx, t in enumerate(times_12):
        r_outer = 100.0 * float(t)
        if idx == 0:
            poly_2154 = Point(ORIGIN_X, ORIGIN_Y).buffer(r_outer, quad_segs=32)
        else:
            r_inner = 100.0 * float(times_12[idx - 1])
            # Ring: outer buffer minus inner buffer
            poly_2154 = Point(ORIGIN_X, ORIGIN_Y).buffer(r_outer, quad_segs=32).difference(
                Point(ORIGIN_X, ORIGIN_Y).buffer(r_inner, quad_segs=32)
            )
        poly_4326 = project_geom_to_4326(poly_2154)
        features_front.append({
            "type": "Feature",
            "properties": {
                "id": idx + 1,
                "step": idx + 1,
                "time_min": float(round(t, 2)),
            },
            "geometry": mapping(poly_4326),
        })

    p_front = fixtures_dir / "circle_front.geojson"
    with open(p_front, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": features_front}, f, indent=2)
    paths["circle_front"] = p_front

    return paths


def generate_tiny_osm(osm_dir: Path) -> dict[str, Path]:
    """Generate tiny OSM layers (buildings, roads, water, power, fire stations)."""
    osm_dir.mkdir(parents=True, exist_ok=True)
    paths = {}

    # 1. Buildings (WGS84)
    # School at x0 + 4000m -> reached at 40 min by 100m/min fire
    school_2154 = Polygon([
        (ORIGIN_X + 3950, ORIGIN_Y - 50),
        (ORIGIN_X + 4050, ORIGIN_Y - 50),
        (ORIGIN_X + 4050, ORIGIN_Y + 50),
        (ORIGIN_X + 3950, ORIGIN_Y + 50),
    ])
    # Hospital at x0 + 12000m -> reached at 120 min
    hospital_2154 = Polygon([
        (ORIGIN_X + 11900, ORIGIN_Y - 100),
        (ORIGIN_X + 12100, ORIGIN_Y - 100),
        (ORIGIN_X + 12100, ORIGIN_Y + 100),
        (ORIGIN_X + 11900, ORIGIN_Y + 100),
    ])
    # Residential cluster at x0 + 2000m, y0 + 1000m
    residence_2154 = Polygon([
        (ORIGIN_X + 1950, ORIGIN_Y + 950),
        (ORIGIN_X + 2050, ORIGIN_Y + 950),
        (ORIGIN_X + 2050, ORIGIN_Y + 1050),
        (ORIGIN_X + 1950, ORIGIN_Y + 1050),
    ])

    buildings = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/101",
                "fclass": "building",
                "type": "school",
                "name": "École Les Pins",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(school_2154)),
        },
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/102",
                "fclass": "building",
                "type": "hospital",
                "name": "Hôpital du Sud",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(hospital_2154)),
        },
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/103",
                "fclass": "building",
                "type": "residential",
                "name": "Résidence Les Chênes",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(residence_2154)),
        },
    ]

    p_bld = osm_dir / "display_buildings.geojson"
    with open(p_bld, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": buildings}, f, indent=2)
    paths["buildings"] = p_bld

    # 2. Roads (WGS84)
    # Primary through-road crossing N-S at x0 + 3000m (cut at ~30 min)
    road_through_2154 = LineString([
        (ORIGIN_X + 3000, ORIGIN_Y - 10000),
        (ORIGIN_X + 3000, ORIGIN_Y + 10000),
    ])
    # Dead-end road to residence
    road_deadend_2154 = LineString([
        (ORIGIN_X + 3000, ORIGIN_Y + 1000),
        (ORIGIN_X + 2000, ORIGIN_Y + 1000),
    ])

    roads = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/201",
                "fclass": "secondary",
                "name": "D123",
                "maxspeed": 80,
                "oneway": "B",
                "bridge": "F",
                "tunnel": "F",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(road_through_2154)),
        },
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/202",
                "fclass": "residential",
                "name": "Impasse des Cèdres",
                "maxspeed": 30,
                "oneway": "B",
                "bridge": "F",
                "tunnel": "F",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(road_deadend_2154)),
        },
    ]

    p_roads = osm_dir / "display_roads.geojson"
    with open(p_roads, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": roads}, f, indent=2)
    paths["roads"] = p_roads

    # 3. Water (WGS84)
    water_poly_2154 = Polygon([
        (ORIGIN_X + 1500, ORIGIN_Y + 1500),
        (ORIGIN_X + 2500, ORIGIN_Y + 1500),
        (ORIGIN_X + 2500, ORIGIN_Y + 2500),
        (ORIGIN_X + 1500, ORIGIN_Y + 2500),
    ])
    water = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/301",
                "fclass": "water",
                "name": "Lac de Rebaute",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(water_poly_2154)),
        }
    ]

    p_water = osm_dir / "display_water.geojson"
    with open(p_water, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": water}, f, indent=2)
    paths["water"] = p_water

    # 4. Power lines (WGS84)
    power_line_2154 = LineString([
        (ORIGIN_X + 5000, ORIGIN_Y - 8000),
        (ORIGIN_X + 5000, ORIGIN_Y + 8000),
    ])
    power = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": "way/401",
                "power": "line",
                "voltage": "63000",
                "name": "Ligne 63kV",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(power_line_2154)),
        }
    ]

    p_power = osm_dir / "display_power.geojson"
    with open(p_power, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": power}, f, indent=2)
    paths["power"] = p_power

    # 5. Fire stations (WGS84)
    fire_station_2154 = Point(ORIGIN_X - 6000, ORIGIN_Y)
    fire_stations = [
        {
            "type": "Feature",
            "properties": {
                "osm_id": "node/501",
                "amenity": "fire_station",
                "name": "CIS Rebaute",
                "department_code": "11",
                "department_name": "aude",
            },
            "geometry": mapping(project_geom_to_4326(fire_station_2154)),
        }
    ]
    p_fs = osm_dir / "display_fire_stations.geojson"
    with open(p_fs, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": fire_stations}, f, indent=2)
    paths["fire_stations"] = p_fs

    return paths


def generate_tiny_dem(dem_path: Path) -> Path:
    """Generate a tiny 30m DEM GeoTIFF (EPSG:2154) with a synthetic valley and ridge."""
    dem_path.parent.mkdir(parents=True, exist_ok=True)

    # Grid 100 x 100 cells at 30m resolution = 3000m x 3000m
    width = 100
    height = 100
    res = 30.0

    # Top-left corner
    west = ORIGIN_X - 1500.0
    north = ORIGIN_Y + 1500.0
    transform = from_origin(west, north, res, res)

    # Elevation: base 200m + slope along X + V-shaped valley along Y
    x_coords = np.arange(width)
    y_coords = np.arange(height)
    xx, yy = np.meshgrid(x_coords, y_coords)

    # Valley in the middle (x=50), slopes up to 35 degrees on sides
    # tan(30 deg) ~ 0.57 -> 0.57 * 30m ~ 17m per pixel
    dist_from_valley = np.abs(xx - 50)
    elev = 200.0 + (dist_from_valley * 18.0) + (yy * 2.0)
    elev = elev.astype(np.float32)

    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype=elev.dtype,
        crs="EPSG:2154",
        transform=transform,
        nodata=-9999.0,
    ) as dst:
        dst.write(elev, 1)

    return dem_path


def generate_tiny_fuel(fuel_path: Path) -> Path:
    """Generate a tiny 10m fuel GeoTIFF (EPSG:2154) with categorical classes."""
    fuel_path.parent.mkdir(parents=True, exist_ok=True)

    # Grid 300 x 300 cells at 10m resolution = 3000m x 3000m
    width = 300
    height = 300
    res = 10.0

    west = ORIGIN_X - 1500.0
    north = ORIGIN_Y + 1500.0
    transform = from_origin(west, north, res, res)

    # Fuel classes:
    # 0 = other_unclassified, 1 = forest_conifer, 2 = forest_broadleaf,
    # 3 = forest_mixed, 4 = shrub_garrigue, 5 = grass
    fuel = np.full((height, width), 4, dtype=np.uint8)  # default shrub garrigue
    fuel[:, :100] = 1  # conifer forest on west
    fuel[:, 200:] = 5  # grass on east
    fuel[140:160, :] = 0  # fuel break (road / bare soil) through middle

    with rasterio.open(
        fuel_path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype=fuel.dtype,
        crs="EPSG:2154",
        transform=transform,
        nodata=0,
    ) as dst:
        dst.write(fuel, 1)

    return fuel_path


def generate_all_fixtures(base_dir: Path | None = None) -> dict[str, Path]:
    """Generate all synthetic fixtures deterministically."""
    if base_dir is None:
        base_dir = Path("fixtures/synthetic")

    base_dir.mkdir(parents=True, exist_ok=True)
    results = {}

    circle_paths = generate_circle_fires(base_dir / "fires")
    results.update(circle_paths)

    osm_paths = generate_tiny_osm(base_dir / "osm")
    results.update(osm_paths)

    dem_path = generate_tiny_dem(base_dir / "dem" / "dem_tiny_2154.tif")
    results["dem"] = dem_path

    fuel_path = generate_tiny_fuel(base_dir / "fuel" / "fuel_tiny_2154.tif")
    results["fuel"] = fuel_path

    return results


if __name__ == "__main__":
    out = generate_all_fixtures()
    print("Generated synthetic fixtures successfully:")
    for k, v in out.items():
        print(f"  {k}: {v}")
