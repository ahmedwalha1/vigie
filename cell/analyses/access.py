"""Analysis 2: Access analysis - roads cut, dead ends, and single-access zones (F-5; FR-29).

Identifies truck-usable roads cut by the fire front with cut times (ETA),
affected dead ends (cul-de-sacs with trapped buildings), and single-access zones
isolated before the configured horizon (default 120 min).
"""

from __future__ import annotations

import geopandas as gpd
import pyproj
from shapely.geometry import box

from cell.config import load_config
from cell.incident.toa import ToAGrid
from cell.situation.model import (
    ROAD_CLASS_FR,
    AccessAnalysis,
    Finding,
    GeometryRef,
    determine_severity,
    when_fr,
)

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def analyze_access(
    toa_grid: ToAGrid,
    edges_gdf: gpd.GeoDataFrame,
    dead_ends: gpd.GeoDataFrame | None = None,
    single_access_zones: gpd.GeoDataFrame | None = None,
) -> AccessAnalysis:
    """Analyze roads cut, dead ends, and single-access zones (FR-29)."""
    cfg = load_config()
    cut_horizon_min = cfg.thresholds.app.single_access_cut_horizon_min
    crit_eta = cfg.thresholds.severity.critical_eta_min
    high_eta = cfg.thresholds.severity.high_eta_min
    med_eta = cfg.thresholds.severity.medium_eta_min

    burned_bounds = toa_grid.bounds
    burned_box = box(*burned_bounds)

    roads_cut_findings: list[Finding] = []
    cut_times_by_edge: dict[int, float] = {}

    # 1. Roads Cut (FR-29)
    if edges_gdf is not None and len(edges_gdf) > 0:
        edges_2154 = edges_gdf
        if edges_2154.crs is None:
            edges_2154 = edges_2154.set_crs("EPSG:2154")
        elif edges_2154.crs.to_string() != "EPSG:2154":
            edges_2154 = edges_2154.to_crs("EPSG:2154")

        candidate_roads = edges_2154[edges_2154.intersects(burned_box)]
        # footpaths, steps and rough tracks are not routes for fire trucks
        candidate_roads = candidate_roads[candidate_roads["fclass"].isin(cfg.thresholds.truck_roads.fclasses)]

        for _, road in candidate_roads.iterrows():
            geom = road.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            cut_time_min = round(float(arr_res.first_contact), 1)
            edge_id = road.get("edge_id")
            if edge_id is not None:
                cut_times_by_edge[int(edge_id)] = cut_time_min

            sev = determine_severity(
                eta_min=cut_time_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            fclass = str(road.get("fclass") or "unclassified")
            road_name = str(road.get("name") or road.get("ref") or "")
            label = ROAD_CLASS_FR.get(fclass, "Route")
            title = f"{label}{f' {road_name}' if road_name else ''} coupée {when_fr(cut_time_min)}"

            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            roads_cut_findings.append(Finding(
                id=f"access:road_cut:{road.get('osm_id') or edge_id or len(roads_cut_findings) + 1}",
                kind="road_cut",
                severity=sev,
                eta_min=cut_time_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="linestring",
                    osm_id=str(road.get("osm_id") or ""),
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM réseau routier",
                details={
                    "fclass": fclass,
                    "name": road_name,
                    "cut_time_min": cut_time_min,
                },
            ))

    roads_cut_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    # 2. Dead Ends Affected (FR-29)
    dead_end_findings: list[Finding] = []
    if dead_ends is not None and len(dead_ends) > 0:
        de_2154 = dead_ends
        if de_2154.crs is None:
            de_2154 = de_2154.set_crs("EPSG:2154")
        elif de_2154.crs.to_string() != "EPSG:2154":
            de_2154 = de_2154.to_crs("EPSG:2154")

        candidate_de = de_2154[de_2154.intersects(burned_box)]

        for _, de in candidate_de.iterrows():
            geom = de.geometry
            if geom is None or geom.is_empty:
                continue

            edge_id = de.get("edge_id")
            # Cut time from edge or arrival at dead end point
            cut_time = cut_times_by_edge.get(int(edge_id)) if edge_id is not None else None
            if cut_time is None:
                arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
                if arr_res.first_contact is not None:
                    cut_time = round(float(arr_res.first_contact), 1)

            if cut_time is None:
                continue

            bldgs = int(de.get("buildings_count") or 0)
            # Elevate severity if buildings are trapped
            sev = determine_severity(
                eta_min=cut_time,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )
            if bldgs > 0 and sev in ("medium", "low"):
                sev = "high"

            de_name = str(de.get("name") or "Impasse sans nom")
            title = f"Impasse {de_name} atteinte à T+{int(cut_time)}min ({bldgs} bâtiments piégés)"

            lon, lat = transformer_2154_to_4326.transform(geom.x, geom.y)

            dead_end_findings.append(Finding(
                id=f"access:dead_end:{de.get('dead_end_id') or len(dead_end_findings) + 1}",
                kind="dead_end",
                severity=sev,
                eta_min=cut_time,
                title=title,
                geometry_ref=GeometryRef(
                    type="point",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM topologie réseau",
                details={
                    "name": de_name,
                    "buildings_count": bldgs,
                    "cut_time_min": cut_time,
                },
            ))

    dead_end_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    # 3. Single-Access Zones (FR-29)
    single_access_findings: list[Finding] = []
    if single_access_zones is not None and len(single_access_zones) > 0:
        saz_2154 = single_access_zones
        if saz_2154.crs is None:
            saz_2154 = saz_2154.set_crs("EPSG:2154")
        elif saz_2154.crs.to_string() != "EPSG:2154":
            saz_2154 = saz_2154.to_crs("EPSG:2154")

        for _, saz in saz_2154.iterrows():
            bridge_edge_id = saz.get("bridge_edge_id")
            cut_time = cut_times_by_edge.get(int(bridge_edge_id)) if bridge_edge_id is not None else None

            # Or test arrival time on the polygon/bridge geometry
            if cut_time is None and saz.geometry is not None:
                arr_res = toa_grid.arrival_time(saz.geometry, crs="EPSG:2154")
                if arr_res.first_contact is not None:
                    cut_time = round(float(arr_res.first_contact), 1)

            if cut_time is None:
                continue

            bldgs = int(saz.get("buildings_count") or 0)
            sev = determine_severity(
                eta_min=cut_time,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            # Flag if unique access cut before horizon (default 120 min)
            if cut_time <= cut_horizon_min:
                sev = "critical" if cut_time <= crit_eta else "high"

            bridge_name = str(saz.get("bridge_name") or "Pont / Goulet d'étranglement")
            title = (
                f"Zone d'accès unique ({bridge_name}) isolée à T+{int(cut_time)}min "
                f"({bldgs} bâtiments)"
            )

            pt_repr = saz.geometry.representative_point() if saz.geometry else None
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y) if pt_repr else (0.0, 0.0)

            single_access_findings.append(Finding(
                id=f"access:single_access:{saz.get('zone_id') or len(single_access_findings) + 1}",
                kind="single_access",
                severity=sev,
                eta_min=cut_time,
                title=title,
                geometry_ref=GeometryRef(
                    type="polygon",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM analyse de connectivité",
                details={
                    "bridge_name": bridge_name,
                    "buildings_count": bldgs,
                    "cut_time_min": cut_time,
                    "cut_before_horizon": cut_time <= cut_horizon_min,
                },
            ))

    single_access_findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)

    return AccessAnalysis(
        roads_cut=roads_cut_findings,
        dead_ends_affected=dead_end_findings,
        single_access_zones=single_access_findings,
        routes=[],
    )
