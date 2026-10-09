"""Situation Object builder orchestrating all deterministic analyses (F-5; FR-36, FR-38, FR-62, NFR-2, NFR-4).

Coordinates:
1. Incident loading & ToA raster generation
2. Spread metrics & sector ROS
3. Static layers loading (terrain, fuel, OSM, graph, WUI)
4. Weather fetch, caching, and spread consistency check
5. The 7 deterministic analyses (exposure, access, terrain, fuel, weather, water, hazards)
6. Assembly and atomic persistence of situation.json, status.json, and data_gaps
"""

from __future__ import annotations

import datetime
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd

from cell.analyses.access import analyze_access
from cell.analyses.exposure import analyze_exposure
from cell.analyses.fuel import analyze_fuel
from cell.analyses.hazards import analyze_hazards
from cell.analyses.terrain import analyze_terrain
from cell.analyses.water import analyze_water
from cell.analyses.weather import analyze_weather_impact
from cell.config import compute_config_hash, load_config
from cell.incident.spread import compute_spread_metrics
from cell.incident.toa import compute_toa
from cell.incident.validate import validate_incident
from cell.layers.roadgraph import load_graph_payload
from cell.layers.water import OSMWaterPointProvider
from cell.layers.weather import WeatherClient, build_weather_object
from cell.situation.model import SituationObject
from cell.store import IncidentStore


class StatusTracker:
    """Tracks step progress in status.json per FR-38 and 05 §3."""

    def __init__(self, incident_dir: Path) -> None:
        self.incident_dir = incident_dir
        self.status_file = incident_dir / "status.json"
        self.steps: list[dict[str, Any]] = []
        self.state = "idle"
        self._write()

    def _write(self) -> None:
        data = {
            "state": self.state,
            "steps": self.steps,
            "updated_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        tmp = self.status_file.with_name(f"status.tmp.{uuid.uuid4().hex}.json")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, self.status_file)

    def start_step(self, step_name: str) -> None:
        self.state = "running"
        self.steps.append({
            "name": step_name,
            "state": "running",
            "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "duration_s": 0.0,
            "message": "",
        })
        self._write()

    def complete_step(self, step_name: str, duration_s: float, message: str = "") -> None:
        for s in self.steps:
            if s["name"] == step_name:
                s["state"] = "done"
                s["duration_s"] = round(duration_s, 2)
                s["message"] = message
        self._write()

    def fail_step(self, step_name: str, error_msg: str) -> None:
        self.state = "failed"
        for s in self.steps:
            if s["name"] == step_name:
                s["state"] = "failed"
                s["message"] = error_msg
        self._write()

    def finish(self) -> None:
        self.state = "done"
        self._write()


# data-gap notes cached by older OSM builds were written in English
_GAPS_FR = {
    "surface and width missing from road extract": "Revêtement et largeur des routes absents de l'extraction OSM",
    "power towers absent (lines only)": "Pylônes électriques absents (lignes seulement)",
    "hydrants and fire tanks absent from OSM extract": "Poteaux incendie et citernes DFCI absents de l'extraction OSM",
    "campsites omitted; care homes dependent on name matching": "Campings non traités ; maisons de retraite repérées par leur nom",
}

def build_situation(
    incident_id: str,
    data_dir: Path | str | None = None,
    force: bool = False,
    mock_weather: dict[str, Any] | None = None,
) -> SituationObject:
    """Build Situation Object and write situation.json deterministically (FR-36, NFR-4)."""
    cfg = load_config()
    cfg_hash = compute_config_hash(cfg)
    store = IncidentStore(base_dir=Path(data_dir) / "incidents" if data_dir else None)
    incident_meta = store.get(incident_id)

    incident_dir = store.get_incident_dir(incident_id)
    situation_path = incident_dir / "situation.json"
    tracker = StatusTracker(incident_dir)

    # Check idempotence if not force
    if not force and situation_path.exists():
        try:
            with open(situation_path, encoding="utf-8") as f:
                cached_sit = json.load(f)
            if cached_sit.get("config_hash") == cfg_hash:
                return SituationObject.model_validate(cached_sit)
        except Exception:
            pass

    data_gaps: list[str] = []
    provenance: list[dict[str, Any]] = []

    # 1. Step: validate / load polygons
    t_start = time.perf_counter()
    tracker.start_step("validate")
    poly_path = incident_dir / "polygons.gpkg"
    validated = validate_incident(poly_path, layer="steps")
    tracker.complete_step("validate", time.perf_counter() - t_start, f"{validated.n_steps} steps, {validated.semantics}")

    # 2. Step: ToA raster
    t_start = time.perf_counter()
    tracker.start_step("toa")
    grid_res = cfg.thresholds.grid.resolution_m
    toa_grid = compute_toa(validated, resolution_m=grid_res)
    # Save toa.tif
    toa_path = incident_dir / "toa.tif"
    toa_grid.save(toa_path)
    provenance.append({
        "layer": "toa",
        "file": str(toa_path.name),
        "resolution_m": grid_res,
        "crs": cfg.thresholds.grid.working_crs,
    })
    tracker.complete_step("toa", time.perf_counter() - t_start, f"Resolution {grid_res}m")

    # 3. Step: Spread metrics
    t_start = time.perf_counter()
    tracker.start_step("spread")
    spread_metrics = compute_spread_metrics(
        incident=validated,
        resample_spacing_m=cfg.thresholds.spread.resample_spacing_m,
        head_ros_percentile=cfg.thresholds.spread.head_ros_percentile,
        active_perimeter_ratio=cfg.thresholds.spread.active_perimeter_ratio,
        stall_drop_pct=cfg.thresholds.spread.stall_drop_pct,
        acceleration_rise_pct=cfg.thresholds.spread.acceleration_rise_pct,
    )
    tracker.complete_step("spread", time.perf_counter() - t_start, f"{len(spread_metrics.head_ros_m_min)} hours analyzed")

    # 4. Step: Static layers
    t_start = time.perf_counter()
    tracker.start_step("static_layers")
    dept_code = str(incident_meta.departement)
    cache_root = store.base_dir.parent / "cache" / dept_code

    # Read manifest for static layer data gaps
    manifest_file = cache_root / "manifest.json"
    if manifest_file.exists():
        try:
            with open(manifest_file, encoding="utf-8") as f:
                manifest_data = json.load(f)
            data_gaps.extend(_GAPS_FR.get(g, g) for g in manifest_data.get("osm", {}).get("data_gaps", []))
        except Exception:
            pass
    else:
        data_gaps.append(f"Cache département {dept_code} absent ou incomplet")

    # Load cached static layers
    def _read_gpkg_safe(p: Path) -> gpd.GeoDataFrame | None:
        if p.exists():
            try:
                return gpd.read_file(p)
            except Exception:
                return None
        return None

    gdf_roads = _read_gpkg_safe(cache_root / "osm" / "roads.gpkg")
    gdf_buildings = _read_gpkg_safe(cache_root / "osm" / "buildings.gpkg")
    gdf_sites = _read_gpkg_safe(cache_root / "osm" / "sites.gpkg")
    gdf_water = _read_gpkg_safe(cache_root / "osm" / "water.gpkg")
    gdf_power = _read_gpkg_safe(cache_root / "osm" / "power.gpkg")
    gdf_gas = _read_gpkg_safe(cache_root / "osm" / "gas.gpkg")
    gdf_wui = _read_gpkg_safe(cache_root / "wui" / "wui.gpkg")
    gdf_thalwegs = _read_gpkg_safe(cache_root / "dem" / "thalwegs.gpkg")
    gdf_ridges = _read_gpkg_safe(cache_root / "dem" / "ridges.gpkg")
    gdf_continuity = _read_gpkg_safe(cache_root / "fuel" / "continuity.gpkg")

    slope_path = cache_root / "dem" / "slope.tif"
    aspect_path = cache_root / "dem" / "aspect.tif"
    fuel_path = cache_root / "fuel" / "fuel.tif"

    tracker.complete_step("static_layers", time.perf_counter() - t_start, "Couches statiques chargées")

    # 5. Step: Weather
    t_start = time.perf_counter()
    tracker.start_step("weather")
    weather_client = WeatherClient(cache_dir=store.base_dir.parent / "cache" / "weather")
    t0_dt = incident_meta.t0
    ign = {"lon": incident_meta.ignition.lon, "lat": incident_meta.ignition.lat}

    if mock_weather is not None:
        weather_obj = mock_weather
    else:
        try:
            weather_obj = build_weather_object(
                lon=ign["lon"],
                lat=ign["lat"],
                t0=t0_dt,
                duration_min=incident_meta.duration_min,
                client=weather_client,
            )
        except Exception as e:
            data_gaps.append(f"Météo temps réel indisponible: {e}")
            weather_obj = {
                "point": ign,
                "hourly": [],
                "history_15d": {},
                "provenance": {"source": "offline-fallback"},
                "dryness": {"class": "moderate", "days_since_rain": 5, "tmax_7d_mean": 28.0, "rh_min": 35.0},
                "wind_shifts": [],
                "gust_peaks": [],
                "rh_minima": [],
                "sunrise_local": "2026-07-15T06:15",
                "sunset_local": "2026-07-15T21:25",
            }

    # Save weather.json
    weather_file = incident_dir / "weather.json"
    tmp_w = weather_file.with_name(f"weather.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_w, "w", encoding="utf-8") as f:
        json.dump(weather_obj, f, indent=2)
    os.replace(tmp_w, weather_file)

    # Re-evaluate spread weather consistency notes
    from cell.incident.spread import join_weather_consistency
    spread_metrics = join_weather_consistency(
        spread_metrics=spread_metrics,
        weather_data=weather_obj,
        wind_consistency_angle_deg=cfg.thresholds.spread.wind_consistency_angle_deg,
    )

    # Save spread.json
    spread_file = incident_dir / "spread.json"
    tmp_s = spread_file.with_name(f"spread.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_s, "w", encoding="utf-8") as f:
        json.dump(spread_metrics.model_dump(), f, indent=2)
    os.replace(tmp_s, spread_file)

    tracker.complete_step("weather", time.perf_counter() - t_start, f"Dryness {weather_obj.get('dryness', {}).get('class')}")

    # 6. Step: Analyses (1 through 7)
    t_start = time.perf_counter()
    tracker.start_step("analyses")

    # Analysis 1: Exposure
    exposure_findings = analyze_exposure(
        toa_grid=toa_grid,
        sensitive_sites=gdf_sites,
        wui_zones=gdf_wui,
        buildings=gdf_buildings,
    )

    # Analysis 2: Access
    road_payload = load_graph_payload(cache_root)
    access_analysis = analyze_access(
        toa_grid=toa_grid,
        edges_gdf=gdf_roads if gdf_roads is not None else gpd.GeoDataFrame(),
        dead_ends=road_payload.get("dead_ends_gdf"),
        single_access_zones=road_payload.get("single_access_gdf"),
    )

    # Analysis 3: Terrain
    terrain_analysis = analyze_terrain(
        toa_grid=toa_grid,
        spread_metrics=spread_metrics,
        thalwegs=gdf_thalwegs,
        ridges=gdf_ridges,
        slope_path=slope_path if slope_path.exists() else None,
        aspect_path=aspect_path if aspect_path.exists() else None,
        weather_data=weather_obj,
    )

    # Analysis 4: Fuel
    fuel_analysis = analyze_fuel(
        toa_grid=toa_grid,
        spread_metrics=spread_metrics,
        fuel_path=fuel_path if fuel_path.exists() else None,
        continuity_patches=gdf_continuity,
    )

    # Analysis 5: Weather impact
    weather_findings = analyze_weather_impact(
        weather_data=weather_obj,
        exposure_findings=exposure_findings,
        t0=t0_dt,
    )

    # Analysis 6: Water
    water_provider = OSMWaterPointProvider(water_source=gdf_water)
    water_points_gdf = water_provider.get_water_points()
    water_analysis = analyze_water(
        water_points=water_points_gdf,
        exposure_findings=exposure_findings,
        spread_metrics=spread_metrics,
    )

    # Analysis 7: Hazards
    hazards_findings = analyze_hazards(
        toa_grid=toa_grid,
        power_lines=gdf_power,
        gas_infrastructure=gdf_gas,
    )

    tracker.complete_step("analyses", time.perf_counter() - t_start, f"{len(exposure_findings)} exposures, {len(access_analysis.roads_cut)} cuts")

    # 7. Assemble SituationObject
    sit_obj = SituationObject(
        schema_version="1.0",
        scenario_id="default",
        incident=incident_meta.model_dump(mode="json"),
        provenance=provenance,
        spread=spread_metrics.model_dump(),
        weather=weather_obj,
        weather_events=weather_findings,
        exposure=exposure_findings,
        access=access_analysis,
        terrain=terrain_analysis,
        fuel=fuel_analysis,
        water=water_analysis,
        hazards=hazards_findings,
        safety=[],
        data_gaps=list(set(data_gaps)),
        config_hash=cfg_hash,
        software_version="0.1.0",
    )

    # Write situation.json atomically
    tmp_sit = situation_path.with_name(f"situation.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_sit, "w", encoding="utf-8") as f:
        json.dump(sit_obj.model_dump(mode="json"), f, indent=2)
    os.replace(tmp_sit, situation_path)

    tracker.finish()
    return sit_obj
