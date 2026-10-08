"""Analysis 7: Hazards analysis - power lines, gas infrastructure, fuel stations (F-5; FR-34).

Identifies hazardous industrial and energy infrastructures crossed or threatened
by the fire front (with ETA), attaching specific operational safety notes (FR-34).
"""

from __future__ import annotations

import geopandas as gpd
import pyproj
from shapely.geometry import box

from cell.config import load_config
from cell.incident.toa import ToAGrid
from cell.situation.model import Finding, GeometryRef, determine_severity

transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def analyze_hazards(
    toa_grid: ToAGrid,
    power_lines: gpd.GeoDataFrame | None = None,
    gas_infrastructure: gpd.GeoDataFrame | None = None,
    fuel_stations: gpd.GeoDataFrame | None = None,
) -> list[Finding]:
    """Analyze high-risk hazard infrastructure in the fire path (FR-34)."""
    cfg = load_config()
    crit_eta = cfg.thresholds.severity.critical_eta_min
    high_eta = cfg.thresholds.severity.high_eta_min
    med_eta = cfg.thresholds.severity.medium_eta_min

    burned_bounds = toa_grid.bounds
    burned_box = box(*burned_bounds)

    findings: list[Finding] = []

    # 1. Electric power lines & substations
    if power_lines is not None and len(power_lines) > 0:
        pw_2154 = power_lines
        if pw_2154.crs is None:
            pw_2154 = pw_2154.set_crs("EPSG:2154")
        elif pw_2154.crs.to_string() != "EPSG:2154":
            pw_2154 = pw_2154.to_crs("EPSG:2154")

        candidate_pw = pw_2154[pw_2154.intersects(burned_box)]

        for idx, row in candidate_pw.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)
            sev = determine_severity(
                eta_min=eta_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            voltage = str(row.get("voltage") or "haute tension")
            name = str(row.get("name") or f"Ligne électrique ({voltage})")
            title = f"{name} atteinte à T+{int(eta_min)}min"

            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            safety_note = (
                "Risque d'arc électrique dans les fumées : interdiction de jet droit "
                "sous la ligne, demander coupure d'urgence RTE/Enedis."
            )

            findings.append(Finding(
                id=f"hazard:power:{row.get('osm_id') or idx + 1}",
                kind="hazard",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="linestring" if geom.geom_type in ("LineString", "MultiLineString") else "point",
                    osm_id=str(row.get("osm_id") or ""),
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM infrastructure électrique",
                details={
                    "hazard_type": "power_line",
                    "voltage": voltage,
                    "safety_note": safety_note,
                    "eta_min": eta_min,
                },
            ))

    # 2. Gas pipelines and stations
    if gas_infrastructure is not None and len(gas_infrastructure) > 0:
        gas_2154 = gas_infrastructure
        if gas_2154.crs is None:
            gas_2154 = gas_2154.set_crs("EPSG:2154")
        elif gas_2154.crs.to_string() != "EPSG:2154":
            gas_2154 = gas_2154.to_crs("EPSG:2154")

        candidate_gas = gas_2154[gas_2154.intersects(burned_box)]

        for idx, row in candidate_gas.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)
            sev = determine_severity(
                eta_min=eta_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            name = str(row.get("name") or "Canalisation de gaz")
            title = f"{name} menacée à T+{int(eta_min)}min"

            pt_repr = geom.representative_point()
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            safety_note = (
                "Risque d'explosion/rupture : établir un périmètre de sécurité de 500m, "
                "solliciter coupure d'urgence GRTgaz/GRDF."
            )

            findings.append(Finding(
                id=f"hazard:gas:{row.get('osm_id') or idx + 1}",
                kind="hazard",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="linestring" if geom.geom_type in ("LineString", "MultiLineString") else "point",
                    osm_id=str(row.get("osm_id") or ""),
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM infrastructure gazière",
                details={
                    "hazard_type": "gas_pipeline",
                    "safety_note": safety_note,
                    "eta_min": eta_min,
                },
            ))

    # 3. Fuel stations
    if fuel_stations is not None and len(fuel_stations) > 0:
        fs_2154 = fuel_stations
        if fs_2154.crs is None:
            fs_2154 = fs_2154.set_crs("EPSG:2154")
        elif fs_2154.crs.to_string() != "EPSG:2154":
            fs_2154 = fs_2154.to_crs("EPSG:2154")

        candidate_fs = fs_2154[fs_2154.intersects(burned_box)]

        for idx, row in candidate_fs.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)
            sev = determine_severity(
                eta_min=eta_min,
                critical_eta_min=crit_eta,
                high_eta_min=high_eta,
                medium_eta_min=med_eta,
            )

            name = str(row.get("name") or "Station-service carburant")
            title = f"{name} menacée à T+{int(eta_min)}min"

            pt_repr = geom.representative_point() if geom.geom_type != "Point" else geom
            lon, lat = transformer_2154_to_4326.transform(pt_repr.x, pt_repr.y)

            safety_note = (
                "Risque d'explosion de cuves et BLEVE : évacuation immédiate du public, "
                "arrêt d'urgence de la distribution, rideau d'eau protecteur sur les réservoirs."
            )

            findings.append(Finding(
                id=f"hazard:fuel_station:{row.get('osm_id') or idx + 1}",
                kind="hazard",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="point",
                    osm_id=str(row.get("osm_id") or ""),
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="OSM station carburant",
                details={
                    "hazard_type": "fuel_station",
                    "safety_note": safety_note,
                    "eta_min": eta_min,
                },
            ))

    findings.sort(key=lambda f: f.eta_min if f.eta_min is not None else 99999)
    return findings
