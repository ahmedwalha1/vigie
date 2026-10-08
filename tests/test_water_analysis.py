"""Tests for Water coverage and reachability analysis (T-22; FR-33)."""

import geopandas as gpd
import pyproj
from shapely.geometry import Point

from cell.analyses.water import analyze_water
from cell.incident.spread import SpreadMetrics
from cell.situation.model import Finding, GeometryRef

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def test_water_uncovered_gap_and_near_flanks() -> None:
    """Test uncovered zone listed when nearest water point > 1000 m (T-22; FR-33)."""
    # 1. Exposed site at (650000, 6250000)
    x0, y0 = 650000.0, 6250000.0
    lon0, lat0 = transformer_2154_to_4326.transform(x0, y0)

    exp_finding = Finding(
        id="exp:site:school_1",
        kind="exposure",
        severity="critical",
        eta_min=45.0,
        title="École Isolée",
        geometry_ref=GeometryRef(type="point", coordinates=[lon0, lat0]),
    )

    # 2. Water point 1: at distance 1400m (> 1000m uncovered gap threshold)
    wp_pt = Point(x0 + 1400.0, y0)
    water_gdf = gpd.GeoDataFrame(
        {
            "water_id": ["lake_1"],
            "name": ["Lac Lointain"],
            "source_type": ["water_polygon"],
            "confidence": ["high"],
            "is_private": [False],
            "geometry": [wp_pt],
        },
        crs="EPSG:2154",
    )

    # 3. Spread metrics with active perimeter 400m from water point
    flank_wkt = f"LINESTRING({x0 + 1100.0} {y0 - 200.0}, {x0 + 1100.0} {y0 + 200.0})"
    spread = SpreadMetrics(
        active_perimeter_wkt={1: flank_wkt},
    )

    analysis = analyze_water(
        water_points=water_gdf,
        exposure_findings=[exp_finding],
        spread_metrics=spread,
    )

    # Verify uncovered zone finding (> 1000m)
    assert len(analysis.uncovered_exposed_zones) == 1
    gap_f = analysis.uncovered_exposed_zones[0]
    assert gap_f.kind == "water_gap"
    assert "Déficit hydraulique" in gap_f.title
    assert "1400m" in gap_f.title
    assert gap_f.details["nearest_water_distance_m"] == 1400.0

    # Verify near flank point (distance = 300m <= 500m)
    assert len(analysis.near_flanks) == 1
    flank_wp = analysis.near_flanks[0]
    assert flank_wp["water_id"] == "lake_1"
    assert flank_wp["distance_m"] == 300.0
