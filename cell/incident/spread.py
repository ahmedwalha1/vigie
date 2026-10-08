"""Spread metrics computation for Wildfire Planning Cell Assistant (F-2; FR-10, FR-11, FR-13).

Computes area, perimeter, growth, vertex normal ROS, sector classification,
head ROS and direction, active perimeter, stalls, and accelerations.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pyproj
import shapely
from pydantic import BaseModel, Field
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge

from cell.incident.validate import ValidatedIncident

transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


class SectorMetric(BaseModel):
    """Sector spread classification (FR-11)."""

    start_deg: float
    end_deg: float
    kind: str  # "head", "flank", "rear"
    ros: float  # m/min


class SpreadEvent(BaseModel):
    """Significant spread event: stall or acceleration (FR-13)."""

    hour: int
    kind: str  # "stall", "acceleration"
    value: float  # percentage change


class SpreadMetrics(BaseModel):
    """Complete spread metrics model matching backend schema (05 §3)."""

    step: list[int] = Field(default_factory=list)
    time_min: list[float] = Field(default_factory=list)
    area_ha: list[float] = Field(default_factory=list)
    perimeter_m: list[float] = Field(default_factory=list)
    growth_ha_per_h: list[float] = Field(default_factory=list)
    head_ros_m_min: list[float] = Field(default_factory=list)  # per hour
    head_dir_deg: list[float] = Field(default_factory=list)  # per hour
    sectors: dict[int, list[SectorMetric]] = Field(default_factory=dict)  # hour -> sectors
    active_perimeter_wkt: dict[int, str] = Field(default_factory=dict)  # hour -> WKT
    events: list[SpreadEvent] = Field(default_factory=list)
    consistency_notes: list[str] = Field(default_factory=list)


def resample_ring(ring: LineString, spacing_m: float = 100.0) -> list[tuple[float, float]]:
    """Resample polygon boundary to fixed vertex spacing (FR-11)."""
    length = ring.length
    if length <= spacing_m:
        return list(ring.coords)

    distances = np.arange(0, length, spacing_m)
    coords = []
    for d in distances:
        pt = ring.interpolate(float(d))
        coords.append((float(pt.x), float(pt.y)))
    return coords


def _vector_bearing_deg(dx: float, dy: float) -> float:
    """Calculate meteorological bearing in degrees [0, 360) clockwise from North."""
    deg = (450.0 - math.degrees(math.atan2(dy, dx))) % 360.0
    return deg


def _circular_mean_deg(angles_deg: list[float]) -> float:
    """Compute the circular mean of a list of angles in degrees."""
    if not angles_deg:
        return 0.0
    sin_sum = sum(math.sin(math.radians(a)) for a in angles_deg)
    cos_sum = sum(math.cos(math.radians(a)) for a in angles_deg)
    mean_rad = math.atan2(sin_sum, cos_sum)
    return (math.degrees(mean_rad)) % 360.0


def _get_exterior(geom: Any) -> LineString | None:
    """Extract exterior ring from Polygon or largest polygon of MultiPolygon."""
    if hasattr(geom, "exterior") and geom.exterior is not None:
        return geom.exterior
    if hasattr(geom, "geoms") and len(geom.geoms) > 0:
        largest = max(geom.geoms, key=lambda g: g.area)
        return getattr(largest, "exterior", None)
    return None


def mean_boundary_distance(p1: Any, p2: Any, num_samples: int = 64) -> float:
    """Compute average distance from the exterior of p1 to the exterior of p2."""
    ring1 = _get_exterior(p1)
    ring2 = _get_exterior(p2)
    if ring1 is None or ring2 is None or ring1.length == 0:
        return 0.0
    distances = []
    for d in np.linspace(0, ring1.length, num=num_samples, endpoint=False):
        pt = ring1.interpolate(float(d))
        distances.append(float(ring2.distance(pt)))
    return float(np.mean(distances)) if distances else 0.0


def interpolate_perimeter_at_time(
    gdf_cumulative: Any,
    target_time_min: float,
    ignition_pt: Point | None = None,
) -> Polygon | Point | None:
    """Get or interpolate cumulative polygon at a given time in minutes."""
    times = list(gdf_cumulative["time_min"])
    if not times:
        return None

    # Before first step: return ignition point if target_time is 0
    if target_time_min < times[0]:
        if target_time_min == 0.0 and ignition_pt is not None:
            return ignition_pt
        if ignition_pt is not None and times[0] > 0:
            fraction = target_time_min / times[0]
            p1 = gdf_cumulative.geometry.iloc[0]
            ring1 = _get_exterior(p1)
            d = float(ring1.distance(ignition_pt)) if ring1 else 0.0
            interp = ignition_pt.buffer(fraction * d, quad_segs=16)
            return interp if interp.is_valid and not interp.is_empty else p1
        return gdf_cumulative.geometry.iloc[0]

    # Exact or after last
    if target_time_min <= times[0]:
        return gdf_cumulative.geometry.iloc[0]
    if target_time_min >= times[-1]:
        return gdf_cumulative.geometry.iloc[-1]

    # Find bounding steps
    for i in range(len(times) - 1):
        t1, t2 = times[i], times[i + 1]
        if t1 <= target_time_min <= t2:
            if abs(target_time_min - t1) < 1e-4:
                return gdf_cumulative.geometry.iloc[i]
            if abs(target_time_min - t2) < 1e-4:
                return gdf_cumulative.geometry.iloc[i + 1]
            fraction = (target_time_min - t1) / (t2 - t1)
            p1 = gdf_cumulative.geometry.iloc[i]
            p2 = gdf_cumulative.geometry.iloc[i + 1]
            d_mean = mean_boundary_distance(p1, p2)
            interp = p1.buffer(fraction * d_mean, quad_segs=16)
            return p2.intersection(interp) if interp.is_valid and not interp.is_empty else p2

    return gdf_cumulative.geometry.iloc[-1]


def compute_spread_metrics(
    incident: ValidatedIncident,
    resample_spacing_m: float = 100.0,
    head_ros_percentile: float = 95.0,
    active_perimeter_ratio: float = 0.5,
    stall_drop_pct: float = 50.0,
    acceleration_rise_pct: float = 100.0,
    weather_data: dict[str, Any] | None = None,
    wind_consistency_angle_deg: float = 60.0,
) -> SpreadMetrics:
    """Compute complete spread metrics per step and per hour (FR-10, FR-11, FR-13)."""
    gdf = incident.gdf_cumulative
    n_steps = len(gdf)

    steps = list(range(1, n_steps + 1))
    times = [float(t) for t in gdf["time_min"]]
    areas_ha = [round(float(geom.area / 10000.0), 2) for geom in gdf.geometry]
    perims_m = [round(float(geom.length), 2) for geom in gdf.geometry]

    # Growth ha per hour between steps
    growth_ha_h: list[float] = [0.0]
    for i in range(1, n_steps):
        dt_h = (times[i] - times[i - 1]) / 60.0
        if dt_h > 0:
            d_area = areas_ha[i] - areas_ha[i - 1]
            growth_ha_h.append(round(d_area / dt_h, 2))
        else:
            growth_ha_h.append(0.0)

    # Hourly metrics
    total_duration_min = times[-1] if times else 0.0
    n_hours = max(1, int(math.ceil(total_duration_min / 60.0)))

    head_ros_hourly: list[float] = []
    head_dir_hourly: list[float] = []
    sectors_hourly: dict[int, list[SectorMetric]] = {}
    active_perim_hourly: dict[int, str] = {}
    events: list[SpreadEvent] = []

    # Ignition point in EPSG:2154
    ign_pt = None
    if incident.ignition:
        x_ign, y_ign = transformer_4326_to_2154.transform(incident.ignition["lon"], incident.ignition["lat"])
        ign_pt = Point(x_ign, y_ign)

    for h in range(1, n_hours + 1):
        t_prev = (h - 1) * 60.0
        t_curr = min(total_duration_min, h * 60.0)
        dt_min = t_curr - t_prev
        if dt_min <= 0:
            continue

        p_prev = interpolate_perimeter_at_time(gdf, t_prev, ignition_pt=ign_pt)
        p_curr = interpolate_perimeter_at_time(gdf, t_curr, ignition_pt=ign_pt)

        if p_prev is None or p_curr is None or p_prev.is_empty or p_curr.is_empty:
            head_ros_hourly.append(0.0)
            head_dir_hourly.append(0.0)
            continue

        # Exterior ring of p_curr (the active front to resample)
        ring_curr = _get_exterior(p_curr)
        if ring_curr is None or ring_curr.length == 0:
            head_ros_hourly.append(0.0)
            head_dir_hourly.append(0.0)
            continue

        resampled_coords = resample_ring(ring_curr, spacing_m=resample_spacing_m)
        if len(resampled_coords) == 0:
            head_ros_hourly.append(0.0)
            head_dir_hourly.append(0.0)
            continue

        # Geometry of previous perimeter to measure outward distance from
        if isinstance(p_prev, Point):
            prev_geom = p_prev
        else:
            prev_ring = _get_exterior(p_prev)
            prev_geom = prev_ring if prev_ring is not None else p_prev

        vertex_ros: list[float] = []
        vertex_bearings: list[float] = []

        for x, y in resampled_coords:
            pt = Point(x, y)
            dist = float(prev_geom.distance(pt))
            ros = dist / dt_min
            vertex_ros.append(ros)

            # Nearest point on previous perimeter (where fire expanded from)
            nearest_prev = shapely.ops.nearest_points(prev_geom, pt)[0]
            dx = float(x - nearest_prev.x)
            dy = float(y - nearest_prev.y)
            bearing = _vector_bearing_deg(dx, dy) if dist > 1e-3 else 0.0
            vertex_bearings.append(bearing)

        # Head ROS = 95th percentile (A-15, FR-11)
        h_ros = float(np.percentile(vertex_ros, head_ros_percentile))
        head_ros_hourly.append(round(h_ros, 2))

        # Head direction = mean bearing of vertices in top 5% ROS
        top_indices = [i for i, r in enumerate(vertex_ros) if r >= h_ros]
        top_bearings = [vertex_bearings[i] for i in top_indices] if top_indices else vertex_bearings
        h_dir = _circular_mean_deg(top_bearings)
        head_dir_hourly.append(round(h_dir, 1))

        # Active perimeter (A-15, FR-13): vertices with ROS >= active_perimeter_ratio * head_ros
        threshold_active = active_perimeter_ratio * h_ros
        active_points = [
            resampled_coords[i] for i, r in enumerate(vertex_ros) if r >= threshold_active
        ]
        if len(active_points) >= 2:
            lines = []
            for i in range(len(resampled_coords)):
                if vertex_ros[i] >= threshold_active:
                    next_i = (i + 1) % len(resampled_coords)
                    if vertex_ros[next_i] >= threshold_active:
                        lines.append(LineString([resampled_coords[i], resampled_coords[next_i]]))
            if lines:
                active_line = linemerge(lines) if len(lines) > 1 else lines[0]
                active_perim_hourly[h] = active_line.wkt
            else:
                active_perim_hourly[h] = LineString(active_points[:2]).wkt
        else:
            active_perim_hourly[h] = ""

        # Sectors classification (head, flank, rear in 8 45° angular bins)
        sectors: list[SectorMetric] = []
        for b_start in range(0, 360, 45):
            b_end = b_start + 45.0
            sector_ros_list = [
                vertex_ros[i]
                for i, b in enumerate(vertex_bearings)
                if (b_start <= b < b_end)
            ]
            avg_ros = float(np.mean(sector_ros_list)) if sector_ros_list else 0.0

            # Sector kind based on ROS relative to head_ros
            if avg_ros >= 0.75 * h_ros and h_ros > 0:
                kind = "head"
            elif avg_ros >= 0.25 * h_ros and h_ros > 0:
                kind = "flank"
            else:
                kind = "rear"

            sectors.append(SectorMetric(
                start_deg=float(b_start),
                end_deg=float(b_end),
                kind=kind,
                ros=round(avg_ros, 2),
            ))
        sectors_hourly[h] = sectors

        # Stall and acceleration detection (FR-13)
        if h >= 2 and len(head_ros_hourly) >= 2:
            ros_prev = head_ros_hourly[-2]
            ros_curr = head_ros_hourly[-1]
            if ros_prev > 0:
                pct_change = ((ros_curr - ros_prev) / ros_prev) * 100.0
                if pct_change <= -stall_drop_pct:
                    events.append(SpreadEvent(
                        hour=h,
                        kind="stall",
                        value=round(abs(pct_change), 1),
                    ))
                elif pct_change >= acceleration_rise_pct:
                    events.append(SpreadEvent(
                        hour=h,
                        kind="acceleration",
                        value=round(pct_change, 1),
                    ))

    metrics = SpreadMetrics(
        step=steps,
        time_min=times,
        area_ha=areas_ha,
        perimeter_m=perims_m,
        growth_ha_per_h=growth_ha_h,
        head_ros_m_min=head_ros_hourly,
        head_dir_deg=head_dir_hourly,
        sectors=sectors_hourly,
        active_perimeter_wkt=active_perim_hourly,
        events=events,
        consistency_notes=[],
    )

    if weather_data is not None:
        metrics = join_weather_consistency(
            spread_metrics=metrics,
            weather_data=weather_data,
            wind_consistency_angle_deg=wind_consistency_angle_deg,
        )

    return metrics


def join_weather_consistency(
    spread_metrics: SpreadMetrics,
    weather_data: dict[str, Any],
    wind_consistency_angle_deg: float = 60.0,
) -> SpreadMetrics:
    """Compare hourly fire head direction to forecast wind direction (FR-12).

    Fire propagates downwind. Wind direction is given as meteorological origin
    (direction the wind blows from). Downwind propagation direction is (wind_dir + 180) % 360.
    If the angular deviation between fire head direction and downwind direction exceeds
    wind_consistency_angle_deg (default 60°), records a data-quality note in consistency_notes.
    """
    hourly_weather = weather_data.get("hourly", [])
    if not hourly_weather or not spread_metrics.head_dir_deg:
        return spread_metrics

    notes: list[str] = list(spread_metrics.consistency_notes)

    for h, head_dir in enumerate(spread_metrics.head_dir_deg, start=1):
        target_t = h * 60.0
        # Find closest weather record
        best_rec = min(hourly_weather, key=lambda r: abs(float(r.get("t_min", 0.0)) - target_t))
        w_dir = best_rec.get("wind_dir_deg")
        if w_dir is None:
            continue

        downwind_dir = (float(w_dir) + 180.0) % 360.0
        diff = abs(float(head_dir) - downwind_dir) % 360.0
        if diff > 180.0:
            diff = 360.0 - diff

        if diff > wind_consistency_angle_deg:
            note = (
                f"Hour {h}: fire head spread direction ({head_dir:.1f}°) deviates by {diff:.1f}° "
                f"from forecast wind downwind direction ({downwind_dir:.1f}°, wind from {float(w_dir):.1f}°)"
            )
            notes.append(note)

    res = spread_metrics.model_copy()
    res.consistency_notes = notes
    return res
