"""Situation Object data models and schemas (F-5; FR-27, FR-35, A-4)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from cell.config import SeverityThresholds

Severity = Literal["critical", "high", "medium", "low"]


def hplus(eta_min: float) -> str:
    """'H+0', 'H+44 min', 'H+2 h', 'H+2 h 15' for minutes since t0 (same format as the UI)."""
    m = max(0, int(round(eta_min)))
    h, r = divmod(m, 60)
    if m == 0:
        return "H+0"
    return f"H+{r} min" if h == 0 else (f"H+{h} h" if r == 0 else f"H+{h} h {r:02d}")


def when_fr(eta_min: float | None) -> str:
    """French phrase for an arrival time in minutes since t0 (used in finding titles)."""
    if eta_min is None:
        return "jamais dans la simulation"
    if eta_min <= 0:
        return "dès le début de la simulation"
    return f"à {hplus(eta_min)}"


def plural(n: int, one: str, many: str) -> str:
    """'1 bâtiment', '3 bâtiments' (French: 0 and 1 take the singular)."""
    return f"{n} {one if n <= 1 else many}"


SITE_KIND_FR = {
    "school": "école", "hospital": "hôpital / clinique", "care_home": "établissement pour personnes âgées",
    "lodging": "hébergement", "other_erp": "établissement recevant du public",
}

ROAD_CLASS_FR = {
    "motorway": "Autoroute", "motorway_link": "Bretelle d'autoroute", "trunk": "Route nationale",
    "trunk_link": "Bretelle", "primary": "Route principale", "primary_link": "Bretelle",
    "secondary": "Route secondaire", "secondary_link": "Bretelle", "tertiary": "Route tertiaire",
    "tertiary_link": "Bretelle", "unclassified": "Route", "residential": "Rue", "service": "Voie de service",
    "living_street": "Zone de rencontre", "track_grade1": "Piste carrossable", "track_grade2": "Piste carrossable",
}


def determine_severity(
    eta_min: float | None,
    thresholds: SeverityThresholds,
    evac_window_min: float | None = None,
) -> Severity:
    """Finding severity (A-4): evacuation window first, then ETA bands from `thresholds.severity`.

    - evac_window_min <= 0 -> 'critical' (already too late to evacuate)
    - evac_window_min <= evac_high_window_min -> 'high'
    - eta_min <= critical / high / medium_eta_min -> 'critical' / 'high' / 'medium'
    - otherwise (or no ETA) -> 'low'
    """
    if evac_window_min is not None:
        if evac_window_min <= 0.0:
            return "critical"
        if evac_window_min <= thresholds.evac_high_window_min:
            return "high"

    if eta_min is None:
        return "low"

    if eta_min <= thresholds.critical_eta_min:
        return "critical"
    if eta_min <= thresholds.high_eta_min:
        return "high"
    if eta_min <= thresholds.medium_eta_min:
        return "medium"
    return "low"


class GeometryRef(BaseModel):
    """Reference to geometry for map linking and spatial inspection."""

    type: str  # "point", "linestring", "polygon", "osm_id"
    wkt_4326: str | None = None
    osm_id: str | None = None
    coordinates: Any | None = None


class Finding(BaseModel):
    """Common base entity for all tactical findings (FR-35)."""

    id: str
    kind: str  # "exposure", "road_cut", "dead_end", "single_access", "thalweg", "ridge", "fuel_break", "weather_event", "water_gap", "hazard", etc.
    severity: Severity
    eta_min: float | None = None
    evac_window_min: float | None = None
    title: str  # Short French label for UI (NFR-10)
    geometry_ref: GeometryRef
    data_quality: str = "OSM"
    doctrine: list[str] = Field(default_factory=list)  # Citation IDs attached by trigger engine
    details: dict[str, Any] = Field(default_factory=dict)


class AccessAnalysis(BaseModel):
    """Access analysis summary (FR-29)."""

    roads_cut: list[Finding] = Field(default_factory=list)
    dead_ends_affected: list[Finding] = Field(default_factory=list)
    single_access_zones: list[Finding] = Field(default_factory=list)
    routes: list[dict[str, Any]] = Field(default_factory=list)


class TerrainAnalysis(BaseModel):
    """Terrain analysis summary (FR-30)."""

    front_slope_by_hour: list[dict[str, Any]] = Field(default_factory=list)
    thalweg_crossings: list[Finding] = Field(default_factory=list)
    ridge_crossings: list[Finding] = Field(default_factory=list)


class FuelAnalysis(BaseModel):
    """Fuel analysis summary (FR-31)."""

    head_path_classes: list[dict[str, Any]] = Field(default_factory=list)
    continuity_breaks: list[Finding] = Field(default_factory=list)


class WaterAnalysis(BaseModel):
    """Water reachability and coverage summary (FR-33)."""

    near_flanks: list[dict[str, Any]] = Field(default_factory=list)
    uncovered_exposed_zones: list[Finding] = Field(default_factory=list)


class SituationObject(BaseModel):
    """Situation Object consolidating all deterministic analyses (F-5; FR-27, 05 §3)."""

    schema_version: str = "1.0"
    scenario_id: str = "default"
    incident: dict[str, Any] = Field(default_factory=dict)
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    spread: dict[str, Any] = Field(default_factory=dict)
    weather: dict[str, Any] = Field(default_factory=dict)
    weather_events: list[Finding] = Field(default_factory=list)
    exposure: list[Finding] = Field(default_factory=list)
    access: AccessAnalysis = Field(default_factory=AccessAnalysis)
    terrain: TerrainAnalysis = Field(default_factory=TerrainAnalysis)
    fuel: FuelAnalysis = Field(default_factory=FuelAnalysis)
    water: WaterAnalysis = Field(default_factory=WaterAnalysis)
    hazards: list[Finding] = Field(default_factory=list)
    safety: list[Finding] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)
    config_hash: str = ""
    software_version: str = "0.1.0"

    def all_findings(self) -> list[Finding]:
        """Aggregate all findings across all analyses in the Situation Object."""
        findings: list[Finding] = []
        findings.extend(self.exposure)
        findings.extend(self.weather_events)
        findings.extend(self.access.roads_cut)
        findings.extend(self.access.dead_ends_affected)
        findings.extend(self.access.single_access_zones)
        findings.extend(self.terrain.thalweg_crossings)
        findings.extend(self.terrain.ridge_crossings)
        findings.extend(self.fuel.continuity_breaks)
        findings.extend(self.water.uncovered_exposed_zones)
        findings.extend(self.hazards)
        findings.extend(self.safety)
        return findings


def export_situation_schema(output_path: Path | str | None = None) -> Path:
    """Export the Situation Object JSON Schema to docs/situation.schema.json (FR-27)."""
    target = Path(output_path) if output_path else Path("docs/situation.schema.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    schema_dict = SituationObject.model_json_schema()
    with open(target, "w", encoding="utf-8") as f:
        json.dump(schema_dict, f, indent=2)
    return target
