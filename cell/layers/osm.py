"""OSM layers ingestion, reprojection to EPSG:2154, and sensitive sites derivation (F-3; FR-16, FR-20).

Ingests display_* GeoJSON layers per département, converts to projected GPKG with spatial index,
derives sensitive sites (schools, hospitals, care homes, lodging, other ERP) with evacuation times,
and logs layer counts and data gaps into manifest.json.
"""

from __future__ import annotations

import datetime
import json
import os
import unicodedata
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd
import pyproj

from cell.config import compute_config_hash, load_config

transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)


def strip_accents(text: str) -> str:
    """Normalize and remove accents for robust name matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def derive_sensitive_sites(gdf_buildings: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Derive sensitive sites from buildings layer based on type and accent-insensitive name matching (FR-16, 07 §A.2)."""
    if len(gdf_buildings) == 0:
        return gpd.GeoDataFrame(
            columns=["osm_id", "name", "site_kind", "evac_time_min", "geometry"],
            crs=gdf_buildings.crs or "EPSG:2154",
        )

    records: list[dict[str, Any]] = []

    school_types = {"school", "kindergarten", "college", "university"}
    lodging_types = {"hotel", "dormitory"}
    erp_types = {
        "church",
        "chapel",
        "cathedral",
        "civic",
        "public",
        "government",
        "sports_centre",
        "sports_hall",
        "stadium",
        "museum",
        "mall",
        "supermarket",
    }

    for _, row in gdf_buildings.iterrows():
        b_type = str(row.get("type") or "").strip().lower()
        raw_name = str(row.get("name") or "").strip()
        norm_name = strip_accents(raw_name)

        site_kind = None
        evac_time = 0.0

        # 1. School (45 min)
        if b_type in school_types or "ecole" in norm_name or "college" in norm_name or "lycee" in norm_name:
            site_kind = "school"
            evac_time = 45.0
        # 2. Hospital (240 min)
        elif b_type == "hospital" or "hopital" in norm_name or "clinique" in norm_name or "ch " in norm_name:
            site_kind = "hospital"
            evac_time = 240.0
        # 3. Care home (180 min)
        elif (
            "ehpad" in norm_name
            or "maison de retraite" in norm_name
            or "residence senior" in norm_name
            or "foyer logement" in norm_name
        ):
            site_kind = "care_home"
            evac_time = 180.0
        # 4. Lodging (90 min)
        elif b_type in lodging_types or "hotel" in norm_name or "auberge" in norm_name:
            site_kind = "lodging"
            evac_time = 90.0
        # 5. Other ERP (60 min)
        elif b_type in erp_types or "mairie" in norm_name or "salle des fetes" in norm_name:
            site_kind = "other_erp"
            evac_time = 60.0

        if site_kind is not None:
            records.append({
                "osm_id": str(row.get("osm_id") or f"site_{len(records) + 1}"),
                "name": raw_name or f"Site {site_kind}",
                "site_kind": site_kind,
                "evac_time_min": evac_time,
                "geometry": row.geometry,
            })

    if not records:
        return gpd.GeoDataFrame(
            columns=["osm_id", "name", "site_kind", "evac_time_min", "geometry"],
            crs=gdf_buildings.crs or "EPSG:2154",
        )

    return gpd.GeoDataFrame(records, crs=gdf_buildings.crs or "EPSG:2154")


def find_latest_display_files(dept_dir: Path) -> dict[str, Path]:
    """Find the latest display_* GeoJSON files in a department directory."""
    import re

    files = list(dept_dir.glob("display_*.geojson"))
    groups: dict[str, list[Path]] = {}

    for f in files:
        name = f.stem
        # Extract prefix stripped of department and date suffixes
        # e.g., display_roads_lines_aude_20261006_epsg4326 -> display_roads_lines
        clean_key = re.sub(r"_[a-zA-Z]+_\d{8}_epsg\d+.*$", "", name)
        groups.setdefault(clean_key, []).append(f)

    # Sort each group by filename (which sorts timestamps chronologically) and take the latest
    selected: dict[str, Path] = {}
    for key, flist in groups.items():
        flist.sort(key=lambda p: p.name)
        selected[key] = flist[-1]

    return selected


def _load_reproject_geojson(
    filepath: Path,
    target_crs: str = "EPSG:2154",
) -> gpd.GeoDataFrame:
    """Load a GeoJSON and ensure it is reprojected to EPSG:2154."""
    gdf = gpd.read_file(filepath)
    if gdf.crs is None:
        gdf.set_crs("EPSG:4326", inplace=True)
    if gdf.crs.to_string() != target_crs:
        gdf = gdf.to_crs(target_crs)
    return gdf


def build_osm_cache(
    dept_code: str,
    osm_dir: Path | str | None = None,
    cache_dir: Path | str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Ingest OSM layers, derive sensitive sites, and cache projected GPKG layers (FR-16, FR-20)."""
    cfg = load_config()

    if osm_dir is None:
        osm_root = Path(cfg.paths.osm_dir)
    else:
        osm_root = Path(osm_dir)

    if cache_dir is None:
        data_root = os.environ.get("CELL_DATA_DIR", "data")
        dept_cache_dir = Path(data_root) / "cache" / str(dept_code)
    else:
        dept_cache_dir = Path(cache_dir) / str(dept_code)

    out_osm_dir = dept_cache_dir / "osm"
    out_osm_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dept_cache_dir / "manifest.json"

    cfg_hash = compute_config_hash(cfg)

    # Check cache idempotence
    if not force and manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
            osm_info = manifest_data.get("osm", {})
            if (
                manifest_data.get("config_hash") == cfg_hash
                and (out_osm_dir / "roads.gpkg").exists()
                and (out_osm_dir / "buildings.gpkg").exists()
                and (out_osm_dir / "sites.gpkg").exists()
                and (out_osm_dir / "water.gpkg").exists()
            ):
                return {
                    "roads": out_osm_dir / "roads.gpkg",
                    "buildings": out_osm_dir / "buildings.gpkg",
                    "sites": out_osm_dir / "sites.gpkg",
                    "water": out_osm_dir / "water.gpkg",
                    "counts": osm_info.get("layer_counts", {}),
                    "skipped": True,
                }
        except Exception:
            pass

    # Find department folder
    dept_names = {"11": "aude", "83": "var"}
    target_name = dept_names.get(str(dept_code).lower(), str(dept_code).lower())

    source_dept_dir = osm_root / target_name
    if not source_dept_dir.exists():
        # Match case-insensitive or synthetic folder
        matching = [d for d in osm_root.iterdir() if d.is_dir() and target_name in d.name.lower()]
        if matching:
            source_dept_dir = matching[0]
        elif (osm_root / "osm").exists():
            source_dept_dir = osm_root / "osm"
        elif any(osm_root.glob("display_*.geojson")):
            source_dept_dir = osm_root
        else:
            raise FileNotFoundError(f"OSM directory for département '{dept_code}' not found in {osm_root}")

    display_files = find_latest_display_files(source_dept_dir)
    layer_counts: dict[str, int] = {}

    # 1. Roads
    road_files = [p for k, p in display_files.items() if "road" in k]
    if road_files:
        gdf_roads = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in road_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_roads = gpd.GeoDataFrame(columns=["osm_id", "fclass", "name", "geometry"], crs="EPSG:2154")

    roads_path = out_osm_dir / "roads.gpkg"
    tmp_roads = roads_path.with_name(f"roads.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_roads.to_file(tmp_roads, layer="roads", driver="GPKG")
    os.replace(tmp_roads, roads_path)
    layer_counts["roads"] = len(gdf_roads)

    # 2. Buildings & Sensitive Sites
    bldg_files = [p for k, p in display_files.items() if "building" in k]
    if bldg_files:
        gdf_buildings = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in bldg_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_buildings = gpd.GeoDataFrame(columns=["osm_id", "type", "name", "geometry"], crs="EPSG:2154")

    buildings_path = out_osm_dir / "buildings.gpkg"
    tmp_bldg = buildings_path.with_name(f"buildings.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_buildings.to_file(tmp_bldg, layer="buildings", driver="GPKG")
    os.replace(tmp_bldg, buildings_path)
    layer_counts["buildings"] = len(gdf_buildings)

    # Derive sensitive sites
    gdf_sites = derive_sensitive_sites(gdf_buildings)
    sites_path = out_osm_dir / "sites.gpkg"
    tmp_sites = sites_path.with_name(f"sites.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_sites.to_file(tmp_sites, layer="sites", driver="GPKG")
    os.replace(tmp_sites, sites_path)
    layer_counts["sites"] = len(gdf_sites)

    # 3. Water (water polygons, waterways, swimming pools)
    water_files = [p for k, p in display_files.items() if any(w in k for w in ["water", "swimming"])]
    if water_files:
        gdf_water = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in water_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_water = gpd.GeoDataFrame(columns=["osm_id", "name", "geometry"], crs="EPSG:2154")

    water_path = out_osm_dir / "water.gpkg"
    tmp_water = water_path.with_name(f"water.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_water.to_file(tmp_water, layer="water", driver="GPKG")
    os.replace(tmp_water, water_path)
    layer_counts["water"] = len(gdf_water)

    # 4. Power (electric lines, stations, transformers)
    power_files = [p for k, p in display_files.items() if any(pw in k for pw in ["electric", "electrical", "transformer", "power"])]
    if power_files:
        gdf_power = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in power_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_power = gpd.GeoDataFrame(columns=["osm_id", "power", "voltage", "geometry"], crs="EPSG:2154")

    power_path = out_osm_dir / "power.gpkg"
    tmp_power = power_path.with_name(f"power.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_power.to_file(tmp_power, layer="power", driver="GPKG")
    os.replace(tmp_power, power_path)
    layer_counts["power"] = len(gdf_power)

    # 5. Gas
    gas_files = [p for k, p in display_files.items() if any(g in k for g in ["gaz", "gas"])]
    if gas_files:
        gdf_gas = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in gas_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_gas = gpd.GeoDataFrame(columns=["osm_id", "geometry"], crs="EPSG:2154")

    gas_path = out_osm_dir / "gas.gpkg"
    tmp_gas = gas_path.with_name(f"gas.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_gas.to_file(tmp_gas, layer="gas", driver="GPKG")
    os.replace(tmp_gas, gas_path)
    layer_counts["gas"] = len(gdf_gas)

    # 6. Fire stations
    fs_files = [p for k, p in display_files.items() if "fire" in k]
    if fs_files:
        gdf_fs = gpd.GeoDataFrame(
            gpd.pd.concat([_load_reproject_geojson(f) for f in fs_files], ignore_index=True),
            crs="EPSG:2154",
        )
    else:
        gdf_fs = gpd.GeoDataFrame(columns=["osm_id", "name", "geometry"], crs="EPSG:2154")

    fs_path = out_osm_dir / "fire_stations.gpkg"
    tmp_fs = fs_path.with_name(f"fs.tmp.{uuid.uuid4().hex}.gpkg")
    gdf_fs.to_file(tmp_fs, layer="fire_stations", driver="GPKG")
    os.replace(tmp_fs, fs_path)
    layer_counts["fire_stations"] = len(gdf_fs)

    # 7. Data gaps record
    data_gaps = [
        "Revêtement et largeur des routes absents de l'extraction OSM",
        "Pylônes électriques absents (lignes seulement)",
        "Poteaux incendie et citernes DFCI absents de l'extraction OSM",
        "Campings non traités ; maisons de retraite repérées par leur nom",
    ]

    # Update manifest.json
    manifest_data = {}
    if manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception:
            manifest_data = {}

    manifest_data["department_code"] = str(dept_code)
    manifest_data["config_hash"] = cfg_hash
    manifest_data["updated_at"] = datetime.datetime.now(datetime.UTC).isoformat()
    manifest_data["osm"] = {
        "source_dir": str(source_dept_dir),
        "layer_counts": layer_counts,
        "data_gaps": data_gaps,
    }

    tmp_manifest = manifest_path.with_name(f"manifest.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    os.replace(tmp_manifest, manifest_path)

    return {
        "roads": roads_path,
        "buildings": buildings_path,
        "sites": sites_path,
        "water": water_path,
        "power": power_path,
        "gas": gas_path,
        "fire_stations": fs_path,
        "counts": layer_counts,
        "data_gaps": data_gaps,
        "skipped": False,
    }
