"""Map layer export for the web UI (F-9, FR-54): small, clipped, simplified layers."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, box

from cell.layers import export


def _incident(tmp_path: Path) -> Path:
    """Fire growing 100 m/min from (900000, 6250000): 30 steps of 3 min -> 0..87 min."""
    inc = tmp_path / "inc"
    inc.mkdir()
    cx, cy = 900_000.0, 6_250_000.0
    times = [i * 3.0 for i in range(30)]
    gdf = gpd.GeoDataFrame(
        {"step": range(1, 31), "time_min": times, "id": [str(i) for i in range(30)]},
        geometry=[Point(cx, cy).buffer(100.0 * t + 50.0) for t in times],
        crs="EPSG:2154",
    )
    gdf.to_file(inc / "polygons.gpkg", layer="steps", driver="GPKG")

    # ToA raster: minutes = distance / 100 m/min, 50 m cells
    size, res = 400, 50.0
    x0, y0 = cx - size * res / 2, cy + size * res / 2
    xs = x0 + (np.arange(size) + 0.5) * res
    ys = y0 - (np.arange(size) + 0.5) * res
    dist = np.hypot(xs[None, :] - cx, ys[:, None] - cy)
    data = (dist / 100.0).astype("float32")
    data[dist > 3000] = -9999.0
    with rasterio.open(
        inc / "toa.tif", "w", driver="GTiff", height=size, width=size, count=1, dtype="float32",
        crs="EPSG:2154", transform=from_origin(x0, y0, res, res), nodata=-9999.0,
    ) as dst:
        dst.write(data, 1)
    return inc


def test_polygons_are_thinned_and_simplified(tmp_path: Path) -> None:
    inc = _incident(tmp_path)
    out = tmp_path / "polygons.geojson"
    export._polygons(inc, out)
    fc = json.loads(out.read_text(encoding="utf-8"))
    times = [f["properties"]["time_min"] for f in fc["features"]]
    # 30-minute spacing over 0..87 min, plus the last perimeter
    assert times[0] == 0.0 and times[-1] == 87.0
    assert len(times) <= 5
    assert all(f["properties"]["area_ha"] > 0 for f in fc["features"])


def test_toa_sampler_matches_distance_over_speed(tmp_path: Path) -> None:
    inc = _incident(tmp_path)
    toa = export.ToaSampler(inc / "toa.tif")
    got = toa.sample(np.array([900_000.0 + 1500.0, 900_000.0 + 9000.0]), np.array([6_250_000.0, 6_250_000.0]))
    assert abs(got[0] - 15.0) < 0.6  # 1.5 km at 100 m/min, within one 50 m cell
    assert np.isnan(got[1])  # outside the raster: never reached


def test_line_eta_is_first_contact(tmp_path: Path) -> None:
    inc = _incident(tmp_path)
    toa = export.ToaSampler(inc / "toa.tif")
    road = gpd.GeoDataFrame(
        {"fclass": ["track"]},
        geometry=[LineString([(900_000.0 + 500.0, 6_250_000.0), (900_000.0 + 2500.0, 6_250_000.0)])],
        crs="EPSG:2154",
    )
    eta = export._with_eta_lines(road, toa)["eta_min"].iloc[0]
    assert abs(eta - 5.0) < 0.6  # the near end is reached first


def test_raster_overlay_has_geographic_corners(tmp_path: Path) -> None:
    inc = _incident(tmp_path)
    cache = tmp_path / "cache"
    png, meta = export.raster_files("toa", inc, cache)
    assert png.stat().st_size > 0
    (w, n), (e, _), (_, s) = json.loads(meta.read_text())["coordinates"][:3]
    assert w < e and s < n
    assert box(w, s, e, n).contains(Point(*export._to_4326.transform(900_000.0, 6_250_000.0)))


def test_viewport_layer_is_limited_by_zoom_and_serves_any_area(tmp_path: Path) -> None:
    inc = _incident(tmp_path)
    cache = tmp_path / "cache"
    (cache / "osm").mkdir(parents=True)
    gpd.GeoDataFrame(
        {"type": ["house", "house"]},
        geometry=[Point(900_100.0, 6_250_000.0), Point(950_000.0, 6_300_000.0)],  # one near the fire, one far away
        crs="EPSG:2154",
    ).to_file(cache / "osm" / "buildings.gpkg", driver="GPKG")
    whole = (-1.0, 40.0, 10.0, 52.0)  # whole of France
    got = json.loads(export.vector_viewport("buildings", inc, cache, whole, zoom=13))
    assert len(got["features"]) == 2  # not limited to the fire area
    assert any(f["properties"]["eta_min"] is not None for f in got["features"])  # near house has an ETA
    wide = json.loads(export.vector_viewport("buildings", inc, cache, whole, zoom=8))["features"]
    assert len(wide) == 1 and wide[0]["properties"]["eta_min"] is not None  # wide view: only buildings the fire reaches
