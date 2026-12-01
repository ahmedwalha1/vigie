"""Deterministic analyses package for Wildfire Planning Cell Assistant."""

import geopandas as gpd
import pyproj

TO_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)
TO_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def to_2154(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Return `gdf` in EPSG:2154; a missing CRS is assumed to already be 2154 (layer caches are written in 2154)."""
    if gdf.crs is None:
        return gdf.set_crs("EPSG:2154")
    if gdf.crs.to_string() != "EPSG:2154":
        return gdf.to_crs("EPSG:2154")
    return gdf
