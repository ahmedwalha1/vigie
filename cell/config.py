"""Configuration loader and models for the Wildfire Planning Cell Assistant.

All thresholds and external paths live here (FR-60, A-4..A-8, A-14..A-16).
No magic numbers in code.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class RagConfig(BaseModel):
    url: str | None = None  # base URL of the rag service (container mode); unset -> in-process rag_cards
    enabled: bool = True  # false -> doctrine reported as unavailable
    rerank: bool = True


class LLMConfig(BaseModel):
    provider: str = "ollama"
    ollama_host: str = "http://127.0.0.1:11434"
    model: str = "gemma4:e4b"
    api_base: str | None = None
    api_model: str | None = None
    num_ctx: int = 12288  # Ollama context window; its default truncates rendition + doctrine + prompt
    num_predict: int = 3000  # output token cap: a looping model otherwise never stops (qwen2.5 did, data/prompt_eval)


class VegetationLayerConfig(BaseModel):
    raster: str
    kind: str


class PathsConfig(BaseModel):
    dem: str = "//nas70b642/data/terrain/dem/france/2015/terrain_dem_france_20260417_30m_epsg2154_cog.tif"
    canopy_height: str = "//nas70b642/data/vegetation/height/france/2026/vegetation_heightp95_france_20260427_10m_epsg2154_cog.tif"
    osm_dir: str = "D:/osm/sf-osm-data-engine/output_data/geojson/by_department"
    departements: str | None = "D:/DATA/shpaefile_departement/DDD/france_dep/FRA_shp/gadm41_FRA_2.shp"  # GADM level 2: detects a fire's département
    vegetation: dict[str, VegetationLayerConfig] = Field(default_factory=dict)
    fire_stations: str | None = "//nas70b642/data/other/fireStation/Fire_Station_point.geojson"
    hazards_extra: str | None = "//nas70b642/data/other/pointSensible"
    sensitive_sites: str | None = None
    test_incidents: str | None = "fixtures/real/rebaute_real_inHeight_MNH_mean.geojson"
    eval_incidents: str | None = "//nas70b642/data/other/historic_fire"


class SeverityThresholds(BaseModel):
    critical_eta_min: float = 60.0
    high_eta_min: float = 180.0
    medium_eta_min: float = 360.0
    evac_high_window_min: float = 30.0  # evacuation window at or below this -> 'high'


class EvacuationTimesConfig(BaseModel):
    school: float = 45.0
    care_home: float = 180.0
    hospital: float = 240.0
    lodging: float = 90.0
    other_erp: float = 60.0
    residential_cluster: float = 60.0


class TruckRoadsConfig(BaseModel):
    fclasses: list[str] = Field(
        default_factory=lambda: [
            "motorway",
            "motorway_link",
            "trunk",
            "trunk_link",
            "primary",
            "primary_link",
            "secondary",
            "secondary_link",
            "tertiary",
            "tertiary_link",
            "residential",
            "unclassified",
            "service",
            "living_street",
            "track_grade1",
            "track_grade2",
        ]
    )
    # road cuts reported as findings and drawn on the map; the road graph (dead ends, single access) keeps `fclasses`
    reported_fclasses: list[str] = Field(
        default_factory=lambda: [
            "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
        ]
    )
    speeds_kmh: dict[str, float] = Field(
        default_factory=lambda: {
            "motorway": 80.0,
            "trunk": 70.0,
            "primary": 60.0,
            "secondary": 50.0,
            "tertiary": 40.0,
            "residential": 30.0,
            "unclassified": 30.0,
            "service": 20.0,
            "living_street": 15.0,
            "track_grade1": 20.0,
            "track_grade2": 15.0,
            "default": 30.0,
        }
    )


class WuiConfig(BaseModel):
    buffer_inner_m: float = 50.0
    buffer_outer_m: float = 100.0


class DrynessThresholds(BaseModel):
    rain_event_min_mm: float = 2.0
    tmax_high_c: float = 30.0
    rh_low_pct: float = 30.0


class WeatherThresholds(BaseModel):
    wind_shift_angle_deg: float = 45.0
    wind_shift_window_hours: float = 3.0
    gust_peak_kmh: float = 50.0
    stale_hours: float = 3.0
    grid_trigger_bbox_km: float = 10.0
    archive_after_days: float = 5.0  # windows that ended earlier use the Open-Meteo archive (forecast API has no past)
    dryness: DrynessThresholds = Field(default_factory=DrynessThresholds)


class GridConfig(BaseModel):
    resolution_m: float = 25.0
    working_crs: str = "EPSG:2154"
    display_crs: str = "EPSG:4326"


class SpreadConfig(BaseModel):
    resample_spacing_m: float = 100.0
    head_ros_percentile: float = 95.0
    active_perimeter_ratio: float = 0.5
    stall_drop_pct: float = 50.0
    acceleration_rise_pct: float = 100.0
    wind_consistency_angle_deg: float = 60.0


class WaterThresholds(BaseModel):
    near_flank_m: float = 500.0
    uncovered_gap_m: float = 1000.0


class TerrainThresholds(BaseModel):
    chimney_slope_deg: float = 25.0
    chimney_wind_alignment_deg: float = 30.0


class DoctrineThresholds(BaseModel):
    max_queries: int = 8
    top_k: int = 3


class AppThresholds(BaseModel):
    focus_radius_m: float = 1000.0
    upload_max_bytes: int = 209715200  # 200 MB
    single_access_cut_horizon_min: float = 120.0


class ThresholdsConfig(BaseModel):
    severity: SeverityThresholds = Field(default_factory=SeverityThresholds)
    evacuation_times_min: EvacuationTimesConfig = Field(default_factory=EvacuationTimesConfig)
    truck_roads: TruckRoadsConfig = Field(default_factory=TruckRoadsConfig)
    wui: WuiConfig = Field(default_factory=WuiConfig)
    weather: WeatherThresholds = Field(default_factory=WeatherThresholds)
    grid: GridConfig = Field(default_factory=GridConfig)
    spread: SpreadConfig = Field(default_factory=SpreadConfig)
    water: WaterThresholds = Field(default_factory=WaterThresholds)
    terrain: TerrainThresholds = Field(default_factory=TerrainThresholds)
    doctrine: DoctrineThresholds = Field(default_factory=DoctrineThresholds)
    app: AppThresholds = Field(default_factory=AppThresholds)


class AppConfig(BaseModel):
    rag: RagConfig = Field(default_factory=RagConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    thresholds: ThresholdsConfig = Field(default_factory=ThresholdsConfig)


Config = AppConfig



def compute_config_hash(cfg: AppConfig) -> str:
    """SHA-256 of what cached layers and situations depend on (paths, thresholds): switching llm/rag keeps caches valid."""
    data = cfg.model_dump(mode="json", include={"paths", "thresholds"})
    normalized_json = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized_json.encode("utf-8")).hexdigest()


def data_dir() -> Path:
    """Base data directory: $CELL_DATA_DIR, default ./data."""
    return Path(os.environ.get("CELL_DATA_DIR") or "data")


def dept_cache_path(dept_code: str, cache_dir: str | Path | None = None) -> Path:
    """Per-département cache directory under `cache_dir` (default <data>/cache)."""
    return Path(cache_dir if cache_dir is not None else data_dir() / "cache") / str(dept_code)


def _remap_paths(node: Any, prefix_map: str) -> Any:
    """Rewrite host path prefixes to container ones: "//nas/data=/nas;D:/osm=/osm" (first match wins)."""
    pairs = [p.split("=", 1) for p in prefix_map.split(";") if "=" in p]
    if isinstance(node, dict):
        return {k: _remap_paths(v, prefix_map) for k, v in node.items()}
    if isinstance(node, str):
        for src, dst in pairs:
            if node.startswith(src):
                return dst + node[len(src):]
    return node


def _apply_env(cfg: AppConfig) -> AppConfig:
    """Deployment settings come from the environment so one image runs anywhere; the YAML keeps the doctrine/thresholds."""
    env = os.environ
    if env.get("OLLAMA_URL"):
        cfg.llm.ollama_host = env["OLLAMA_URL"]
    if env.get("RAG_URL"):
        cfg.rag.url = env["RAG_URL"]
    if env.get("CELL_PATH_PREFIX_MAP"):
        cfg.paths = PathsConfig.model_validate(_remap_paths(cfg.paths.model_dump(), env["CELL_PATH_PREFIX_MAP"]))
    return cfg


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """Load and validate application configuration from YAML file or defaults, then apply environment overrides."""
    target_path: Path
    if config_path is not None:
        target_path = Path(config_path)
    elif "CELL_CONFIG" in os.environ:
        target_path = Path(os.environ["CELL_CONFIG"])
    else:
        target_path = Path("config.yaml")

    if target_path.exists():
        with open(target_path, encoding="utf-8") as f:
            raw_data = yaml.safe_load(f) or {}
        return _apply_env(AppConfig.model_validate(raw_data))

    return _apply_env(AppConfig())
