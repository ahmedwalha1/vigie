"""Analysis 1: Exposure of sensitive sites, WUI zones, and buildings with evacuation windows (F-5; FR-28).

Computes fire arrival time (ETA) for exposed infrastructure, derives evacuation window
for sensitive sites (evac_window_min = ETA - evac_time), and applies operational severity rules (A-4, A-6).
"""

from __future__ import annotations

import geopandas as gpd
from shapely.geometry import box

from cell.analyses import TO_4326, to_2154
from cell.config import load_config
from cell.incident.toa import ToAGrid
from cell.situation.model import SITE_KIND_FR, Finding, GeometryRef, determine_severity, when_fr


def analyze_exposure(
    toa_grid: ToAGrid,
    sensitive_sites: gpd.GeoDataFrame | None = None,
    wui_zones: gpd.GeoDataFrame | None = None,
    buildings: gpd.GeoDataFrame | None = None,
) -> list[Finding]:
    """Analyze exposure for sensitive sites, WUI zones, and buildings reached by fire front (FR-28)."""
    cfg = load_config()
    evac_times_cfg = cfg.thresholds.evacuation_times_min
    sev_cfg = cfg.thresholds.severity

    findings: list[Finding] = []

    # Bounding box of burned area to quickly cull unreached features
    burned_bounds = toa_grid.bounds  # (minx, miny, maxx, maxy)
    burned_box = box(*burned_bounds)

    # 1. Sensitive Sites (FR-28, A-6)
    if sensitive_sites is not None and len(sensitive_sites) > 0:
        sites_2154 = to_2154(sensitive_sites)

        # Fast spatial filter
        candidate_sites = sites_2154[sites_2154.intersects(burned_box)]

        for _, site in candidate_sites.iterrows():
            geom = site.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)

            # Evacuation time from site attribute or config
            site_kind = str(site.get("site_kind") or "other_erp").lower()
            evac_t = float(
                site.get("evac_time_min")
                or getattr(evac_times_cfg, site_kind, None)
                or getattr(evac_times_cfg, "other_erp", 60.0)
            )

            # Evacuation window (FR-28): ETA - evac_time (negative = already too late)
            evac_window_min = round(eta_min - evac_t, 1)

            sev = determine_severity(
                eta_min=eta_min,
                evac_window_min=evac_window_min,
                thresholds=sev_cfg,
            )

            site_name = str(site.get("name") or f"Site {site_kind}")
            title = (
                f"{site_name} ({SITE_KIND_FR.get(site_kind, site_kind)}) — atteint {when_fr(eta_min)} "
                f"(fenêtre d'évacuation : {int(evac_window_min)} min{' — dépassée' if evac_window_min <= 0 else ''})"
            )

            # Geometry reference in WGS84
            pt_2154 = geom.representative_point() if geom.geom_type != "Point" else geom
            lon, lat = TO_4326.transform(pt_2154.x, pt_2154.y)

            geom_ref = GeometryRef(
                type="point",
                osm_id=str(site.get("osm_id") or ""),
                coordinates=[round(lon, 6), round(lat, 6)],
            )

            findings.append(Finding(
                id=f"exp:site:{site.get('osm_id') or len(findings) + 1}",
                kind="exposure",
                severity=sev,
                eta_min=eta_min,
                evac_window_min=evac_window_min,
                title=title,
                geometry_ref=geom_ref,
                data_quality=str(site.get("data_quality") or "OSM dérivé"),
                details={
                    "site_kind": site_kind,
                    "site_name": site_name,
                    "evac_time_min": evac_t,
                    "evac_window_min": evac_window_min,
                },
            ))

    # 2. WUI Zones (FR-28, A-7)
    if wui_zones is not None and len(wui_zones) > 0:
        wui_2154 = to_2154(wui_zones)

        candidate_wui = wui_2154[wui_2154.intersects(burned_box)]

        for _, wui in candidate_wui.iterrows():
            geom = wui.geometry
            if geom is None or geom.is_empty:
                continue

            arr_res = toa_grid.arrival_time(geom, crs="EPSG:2154")
            if arr_res.first_contact is None:
                continue

            eta_min = round(float(arr_res.first_contact), 1)
            sev = determine_severity(
                eta_min=eta_min,
                thresholds=sev_cfg,
            )

            zone_type = str(wui.get("zone_type") or "interface")
            bldg_cnt = int(wui.get("building_count") or 1)
            zone_fr = {"inner": "à moins de 50 m du combustible", "outer": "à 50-100 m du combustible"}.get(zone_type, "en lisière de forêt")
            title = f"Quartier habité {zone_fr} — {bldg_cnt} bâtiment{'s' if bldg_cnt > 1 else ''}, atteint {when_fr(eta_min)}"

            pt_2154 = geom.representative_point()
            lon, lat = TO_4326.transform(pt_2154.x, pt_2154.y)

            findings.append(Finding(
                id=f"exp:wui:{wui.get('wui_id') or len(findings) + 1}",
                kind="exposure",
                severity=sev,
                eta_min=eta_min,
                title=title,
                geometry_ref=GeometryRef(
                    type="polygon",
                    coordinates=[round(lon, 6), round(lat, 6)],
                ),
                data_quality="WUI dérivé bâtiment-combustible",
                details={
                    "zone_type": zone_type,
                    "building_count": bldg_cnt,
                    "area_ha": float(wui.get("area_ha") or 0.0),
                },
            ))

    # Sort findings by severity (critical, high, medium, low) then by eta_min
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(key=lambda f: (severity_order.get(f.severity, 4), f.eta_min if f.eta_min is not None else 99999))

    return findings
