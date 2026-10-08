"""Water points provider and OSM implementation (F-3; FR-19).

Provides a WaterPointProvider protocol and OSMWaterPointProvider implementation
covering water polygons (lakes, reservoirs), waterways, and swimming pools
(flagged low-confidence and private when access=private).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import geopandas as gpd
from shapely.geometry import box


@runtime_checkable
class WaterPointProvider(Protocol):
    """Protocol for fire service water point sources (FR-19)."""

    def get_water_points(
        self,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> gpd.GeoDataFrame:
        """Return water points within optional bounding box (minx, miny, maxx, maxy) in EPSG:2154.

        Columns:
            water_id: unique identifier
            name: optional name
            source_type: 'water_polygon' | 'waterway' | 'swimming_pool' | 'hydrant'
            confidence: 'high' | 'medium' | 'low'
            is_private: bool
            usable_for_draft: bool
            geometry: shapely Point in EPSG:2154
        """
        ...


class OSMWaterPointProvider:
    """OSM implementation of WaterPointProvider (FR-19).

    Derives usable drafting/scooping water points from:
    - Water polygons (lakes, reservoirs, ponds): high confidence
    - Waterways (rivers, streams, canals): medium confidence
    - Swimming pools: low confidence, flagged private if access=private
    """

    def __init__(
        self,
        water_source: gpd.GeoDataFrame | Path | str | None = None,
        dept_code: str | None = None,
    ) -> None:
        self.dept_code = str(dept_code) if dept_code is not None else None
        self._gdf: gpd.GeoDataFrame | None = None

        if isinstance(water_source, gpd.GeoDataFrame):
            self._gdf = water_source
        elif water_source is not None:
            self.source_path = Path(water_source)
        elif self.dept_code is not None:
            data_root = os.environ.get("CELL_DATA_DIR", "data")
            self.source_path = Path(data_root) / "cache" / self.dept_code / "osm" / "water.gpkg"
        else:
            self.source_path = None

    def _load_data(self) -> gpd.GeoDataFrame:
        if self._gdf is not None:
            return self._gdf

        if self.source_path is not None and self.source_path.exists():
            gdf = gpd.read_file(self.source_path)
            if gdf.crs is None:
                gdf.set_crs("EPSG:2154", inplace=True)
            elif gdf.crs.to_string() != "EPSG:2154":
                gdf = gdf.to_crs("EPSG:2154")
            self._gdf = gdf
            return gdf

        # Fallback empty
        return gpd.GeoDataFrame(
            columns=["osm_id", "name", "geometry"],
            crs="EPSG:2154",
        )

    def get_water_points(
        self,
        bbox: tuple[float, float, float, float] | None = None,
    ) -> gpd.GeoDataFrame:
        """Query and return water points as EPSG:2154 Points."""
        raw_gdf = self._load_data()

        if len(raw_gdf) == 0:
            return gpd.GeoDataFrame(
                columns=[
                    "water_id",
                    "name",
                    "source_type",
                    "confidence",
                    "is_private",
                    "usable_for_draft",
                    "geometry",
                ],
                crs="EPSG:2154",
            )

        # Filter by bounding box if provided
        if bbox is not None:
            bbox_geom = box(*bbox)
            raw_gdf = raw_gdf[raw_gdf.intersects(bbox_geom)]
            if len(raw_gdf) == 0:
                return gpd.GeoDataFrame(
                    columns=[
                        "water_id",
                        "name",
                        "source_type",
                        "confidence",
                        "is_private",
                        "usable_for_draft",
                        "geometry",
                    ],
                    crs="EPSG:2154",
                )

        records: list[dict[str, Any]] = []

        for idx, row in raw_gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            # Determine point location
            if geom.geom_type == "Point":
                pt = geom
            elif geom.geom_type in ("Polygon", "MultiPolygon"):
                pt = geom.representative_point()
            elif geom.geom_type in ("LineString", "MultiLineString"):
                pt = geom.interpolate(0.5, normalized=True)
            else:
                pt = geom.centroid

            # Determine classification
            fclass = str(row.get("fclass") or "").lower()
            amenity = str(row.get("amenity") or "").lower()
            layer_name = str(row.get("layer_name") or "").lower()
            feature_class = str(row.get("feature_class") or "").lower()
            name_val = row.get("name")
            name_str = str(name_val or "").lower()
            access_val = str(row.get("access") or "").lower()

            is_swimming_pool = (
                "swimming" in layer_name
                or "swimming" in feature_class
                or amenity == "swimming_pool"
                or "piscine" in name_str
            )
            is_waterway = (
                geom.geom_type in ("LineString", "MultiLineString")
                or "waterway" in layer_name
                or fclass in ("stream", "river", "canal", "drain")
            )

            if is_swimming_pool:
                source_type = "swimming_pool"
                confidence = "low"  # FR-19: pools are low-confidence
                is_private = access_val in ("private", "no") or access_val == ""
            elif is_waterway:
                source_type = "waterway"
                confidence = "medium"
                is_private = access_val in ("private", "no")
            else:
                source_type = "water_polygon"
                confidence = "high"
                is_private = access_val in ("private", "no")

            water_id = str(row.get("osm_id") or f"water_{idx}")
            clean_name = name_val if name_val and str(name_val).strip() else None

            records.append({
                "water_id": water_id,
                "name": clean_name,
                "source_type": source_type,
                "confidence": confidence,
                "is_private": bool(is_private),
                "usable_for_draft": True,
                "geometry": pt,
            })

        if not records:
            return gpd.GeoDataFrame(
                columns=[
                    "water_id",
                    "name",
                    "source_type",
                    "confidence",
                    "is_private",
                    "usable_for_draft",
                    "geometry",
                ],
                crs="EPSG:2154",
            )

        return gpd.GeoDataFrame(records, crs="EPSG:2154")
