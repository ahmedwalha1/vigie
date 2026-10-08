"""Time of Arrival (ToA) raster surface and arrival_time calculations (F-2; FR-8, FR-9, NFR-1).

Rasterizes cumulative fire polygons onto a regular grid (default 25 m, EPSG:2154)
with linear distance-to-perimeter interpolation between consecutive perimeters.
Provides arrival_time(geometry) for Point, LineString, and Polygon.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyproj
import rasterio
import shapely
from rasterio.features import rasterize
from rasterio.transform import Affine, from_origin
from scipy.ndimage import distance_transform_edt
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry

from cell.incident.validate import ValidatedIncident

transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


@dataclass
class ArrivalResult:
    """Result of querying fire arrival time on a geometry (FR-9)."""

    first_contact: float | None = None
    last_contact: float | None = None
    fraction_reached: float = 0.0
    geometry_type: str = "Unknown"

    @property
    def eta_min(self) -> float | None:
        """Alias for first_contact (first time fire reaches geometry)."""
        return self.first_contact


@dataclass
class ToAGrid:
    """ToA raster surface and spatial metadata."""

    data: np.ndarray  # 2D float32 array, np.nan for unburned
    transform: Affine
    crs: str = "EPSG:2154"
    resolution_m: float = 25.0
    bounds: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    width: int = 0
    height: int = 0
    nodata: float = -9999.0
    t0: datetime.datetime | None = None

    def save(self, filepath: Path | str) -> Path:
        """Save ToA raster surface to a GeoTIFF file (F-2)."""
        target = Path(filepath)
        target.parent.mkdir(parents=True, exist_ok=True)
        out_data = np.where(np.isnan(self.data), self.nodata, self.data).astype(np.float32)
        with rasterio.open(
            target,
            "w",
            driver="GTiff",
            height=self.height,
            width=self.width,
            count=1,
            dtype=np.float32,
            crs=self.crs,
            transform=self.transform,
            nodata=self.nodata,
        ) as dst:
            dst.write(out_data, 1)
        return target

    def row_col(self, x: float, y: float) -> tuple[int, int]:
        """Convert EPSG:2154 (x, y) coordinates to (row, col) grid indices."""
        row, col = rasterio.transform.rowcol(self.transform, x, y)
        return int(row), int(col)

    def point_eta(self, x: float, y: float, crs: str = "EPSG:2154") -> float | None:
        """Return ETA in minutes since t0 for a point, or None if unreached."""
        if crs in ("EPSG:4326", "WGS84", "CRS84") or (-180.0 <= x <= 180.0 and -90.0 <= y <= 90.0):
            x, y = transformer_4326_to_2154.transform(x, y)

        r, c = self.row_col(x, y)
        if 0 <= r < self.height and 0 <= c < self.width:
            val = float(self.data[r, c])
            if not np.isnan(val) and val != self.nodata:
                return round(val, 2)
        return None

    def arrival_time(self, geometry: BaseGeometry | dict[str, Any], crs: str = "EPSG:2154") -> ArrivalResult:
        """Query fire arrival time on a geometry (Point, Line, Polygon) (FR-9)."""
        if isinstance(geometry, dict):
            geom = shapely.geometry.shape(geometry)
        else:
            geom = geometry

        # Reproject to EPSG:2154 if in WGS84
        if crs in ("EPSG:4326", "WGS84") or (
            hasattr(geom, "bounds")
            and -180.0 <= geom.bounds[0] <= 180.0
            and -90.0 <= geom.bounds[1] <= 90.0
            and -180.0 <= geom.bounds[2] <= 180.0
            and -90.0 <= geom.bounds[3] <= 90.0
        ):
            from shapely.ops import transform
            geom = transform(transformer_4326_to_2154.transform, geom)

        if geom is None or geom.is_empty:
            return ArrivalResult(geometry_type="Empty")

        gtype = geom.geom_type

        # 1. Point
        if isinstance(geom, Point):
            eta = self.point_eta(geom.x, geom.y, crs="EPSG:2154")
            return ArrivalResult(
                first_contact=eta,
                last_contact=eta,
                fraction_reached=1.0 if eta is not None else 0.0,
                geometry_type=gtype,
            )

        # 2. LineString / MultiLineString
        if isinstance(geom, (LineString, MultiLineString)):
            # Rasterize line onto grid
            line_mask = rasterize(
                [(geom, 1)],
                out_shape=(self.height, self.width),
                transform=self.transform,
                fill=0,
                dtype=np.uint8,
                all_touched=True,
            )
            touched_indices = np.where(line_mask == 1)
            if len(touched_indices[0]) == 0:
                # If very short line missed pixels, sample midpoint
                mid = geom.interpolate(0.5, normalized=True)
                eta = self.point_eta(mid.x, mid.y, crs="EPSG:2154")
                return ArrivalResult(
                    first_contact=eta,
                    last_contact=eta,
                    fraction_reached=1.0 if eta is not None else 0.0,
                    geometry_type=gtype,
                )

            vals = self.data[touched_indices]
            valid_vals = vals[~np.isnan(vals) & (vals != self.nodata)]
            if len(valid_vals) == 0:
                return ArrivalResult(first_contact=None, last_contact=None, fraction_reached=0.0, geometry_type=gtype)

            fraction = float(len(valid_vals) / len(vals))
            return ArrivalResult(
                first_contact=round(float(np.min(valid_vals)), 2),
                last_contact=round(float(np.max(valid_vals)), 2),
                fraction_reached=round(fraction, 4),
                geometry_type=gtype,
            )

        # 3. Polygon / MultiPolygon
        if isinstance(geom, (Polygon, MultiPolygon)):
            poly_mask = rasterize(
                [(geom, 1)],
                out_shape=(self.height, self.width),
                transform=self.transform,
                fill=0,
                dtype=np.uint8,
                all_touched=False,
            )
            # If tiny polygon didn't touch cell centroids, retry with all_touched=True
            if not np.any(poly_mask):
                poly_mask = rasterize(
                    [(geom, 1)],
                    out_shape=(self.height, self.width),
                    transform=self.transform,
                    fill=0,
                    dtype=np.uint8,
                    all_touched=True,
                )

            indices = np.where(poly_mask == 1)
            if len(indices[0]) == 0:
                centroid = geom.centroid
                eta = self.point_eta(centroid.x, centroid.y, crs="EPSG:2154")
                return ArrivalResult(
                    first_contact=eta,
                    last_contact=eta,
                    fraction_reached=1.0 if eta is not None else 0.0,
                    geometry_type=gtype,
                )

            vals = self.data[indices]
            valid_vals = vals[~np.isnan(vals) & (vals != self.nodata)]
            total_cells = len(vals)
            if len(valid_vals) == 0:
                return ArrivalResult(first_contact=None, last_contact=None, fraction_reached=0.0, geometry_type=gtype)

            fraction = float(len(valid_vals) / total_cells)
            return ArrivalResult(
                first_contact=round(float(np.min(valid_vals)), 2),
                last_contact=round(float(np.max(valid_vals)), 2),
                fraction_reached=round(fraction, 4),
                geometry_type=gtype,
            )

        return ArrivalResult(geometry_type=gtype)

    def save_geotiff(self, out_path: str | Path) -> Path:
        """Save ToA raster to GeoTIFF atomically (NFR-12)."""
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(".tmp.tif")

        # Prepare data with nodata value
        out_data = self.data.copy()
        out_data[np.isnan(out_data)] = self.nodata

        profile = {
            "driver": "GTiff",
            "height": self.height,
            "width": self.width,
            "count": 1,
            "dtype": "float32",
            "crs": self.crs,
            "transform": self.transform,
            "nodata": self.nodata,
            "compress": "deflate",
        }

        with rasterio.open(tmp_path, "w", **profile) as dst:
            dst.write(out_data.astype(np.float32), 1)

        tmp_path.replace(target)
        return target


def build_toa_raster(
    incident: ValidatedIncident,
    resolution_m: float = 25.0,
    buffer_m: float = 100.0,
) -> ToAGrid:
    """Build ToA raster from validated cumulative fire polygons (FR-8, NFR-1).

    Rasterizes cumulative polygons and performs distance-to-perimeter linear interpolation
    between consecutive perimeter pairs.
    """
    gdf = incident.gdf_cumulative
    if len(gdf) == 0:
        raise ValueError("Cannot build ToA on empty cumulative GeoDataFrame.")

    minx, miny, maxx, maxy = gdf.total_bounds
    minx -= buffer_m
    miny -= buffer_m
    maxx += buffer_m
    maxy += buffer_m

    width = int(np.ceil((maxx - minx) / resolution_m))
    height = int(np.ceil((maxy - miny) / resolution_m))
    transform = from_origin(minx, maxy, resolution_m, resolution_m)

    n_steps = len(gdf)
    times = [float(t) for t in gdf["time_min"]]

    # 1. Rasterize cumulative polygons in reverse order to identify earliest step containing each cell
    # Step indices are 1..N
    shapes_reverse = [(gdf.geometry.iloc[idx], idx + 1) for idx in range(n_steps - 1, -1, -1)]
    step_grid = np.zeros((height, width), dtype=np.int16)
    rasterize(
        shapes_reverse,
        out=step_grid,
        transform=transform,
        fill=0,
        dtype=np.int16,
    )

    # 2. Compute ToA values
    toa = np.full((height, width), np.nan, dtype=np.float32)

    # Step 1 cells: pre-burned at t0 (time = times[0], FR-8)
    toa[step_grid == 1] = float(times[0])

    # Subsequent steps: distance-to-perimeter interpolation between times[k-2] and times[k-1]
    for k in range(2, n_steps + 1):
        mask_k = (step_grid == k)
        if not np.any(mask_k):
            continue

        rows, cols = np.where(mask_k)
        r0 = max(0, int(rows.min()) - 1)
        r1 = min(height, int(rows.max()) + 2)
        c0 = max(0, int(cols.min()) - 1)
        c1 = min(width, int(cols.max()) + 2)

        sub_step = step_grid[r0:r1, c0:c1]
        sub_k = (sub_step == k)
        # Inner boundary: previous burned cells
        sub_in = (sub_step < k) & (sub_step > 0)
        # Outer boundary: unburned or later cells
        sub_out = (sub_step > k) | (sub_step == 0)

        d_in = distance_transform_edt(~sub_in)[sub_k]
        d_out = distance_transform_edt(~sub_out)[sub_k]
        denom = d_in + d_out
        denom[denom == 0.0] = 1.0
        fraction = d_in / denom

        t_prev = times[k - 2]
        t_curr = times[k - 1]
        toa[r0:r1, c0:c1][sub_k] = t_prev + fraction * (t_curr - t_prev)

    return ToAGrid(
        data=toa,
        transform=transform,
        crs="EPSG:2154",
        resolution_m=resolution_m,
        bounds=(minx, miny, maxx, maxy),
        width=width,
        height=height,
        nodata=-9999.0,
        t0=incident.t0,
    )


def arrival_time(
    grid: ToAGrid,
    geometry: BaseGeometry | dict[str, Any],
    crs: str = "EPSG:2154",
) -> ArrivalResult:
    """Convenience function querying fire arrival time on geometry via ToAGrid (FR-9)."""
    return grid.arrival_time(geometry, crs=crs)


# Alias matching implementation plan naming
compute_toa = build_toa_raster


def export_toa_geotiff(grid: ToAGrid, out_path: str | Path) -> Path:
    """Export ToAGrid to GeoTIFF file."""
    return grid.save_geotiff(out_path)



