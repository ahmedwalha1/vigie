"""Incident storage and lifecycle management (F-10; FR-59).

Manages incident creation, retrieval, listing, renaming, deletion,
and associated artifacts (polygons.gpkg, toa.tif, spread.json, validation.json)
under data/incidents/<id32hex>/ with atomic writes and path traversal protection.
"""

from __future__ import annotations

import datetime
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal

import geopandas as gpd
from pydantic import BaseModel, Field, field_validator

from cell.incident.spread import SpreadMetrics
from cell.incident.toa import ToAGrid, export_toa_geotiff
from cell.incident.validate import ValidatedIncident

HEX32_REGEX = re.compile(r"^[0-9a-f]{32}$")


class InvalidIncidentIdError(ValueError):
    """Raised when an incident ID does not strictly match 32-character lowercase hex."""


class IncidentNotFoundError(FileNotFoundError):
    """Raised when an incident directory or metadata file is not found."""


class IgnitionPoint(BaseModel):
    """Ignition point in WGS84 coordinates."""

    lon: float
    lat: float
    ignition_defaulted: bool = False


class Incident(BaseModel):
    """Incident metadata model matching backend schema (05 §3)."""

    id: str = Field(..., description="32-hex lowercase unique identifier")
    scenario_id: str = "default"
    name: str = Field(..., min_length=1, max_length=120)
    departement: str = Field(..., description="Département code (e.g. '11', '83')")
    t0: datetime.datetime
    ignition: IgnitionPoint
    polygons_semantics: Literal["cumulative", "front"]
    n_steps: int
    step_minutes: float
    first_polygon_min: float = 0.0
    duration_min: float
    created_at: datetime.datetime
    updated_at: datetime.datetime
    config_hash: str = ""

    @field_validator("id")
    @classmethod
    def validate_id_hex32(cls, v: str) -> str:
        if not isinstance(v, str) or not HEX32_REGEX.match(v):
            raise InvalidIncidentIdError(
                f"Incident ID '{v}' is invalid: must be exactly 32 lowercase hexadecimal characters."
            )
        return v


def validate_incident_id(incident_id: str) -> str:
    """Validate that incident_id is strictly a 32-character lowercase hex string.

    Prevents any path traversal attacks (e.g., '../', absolute paths, special characters).
    """
    if not isinstance(incident_id, str) or not HEX32_REGEX.match(incident_id):
        raise InvalidIncidentIdError(
            f"Invalid incident ID '{incident_id}': must be a 32-character hexadecimal string."
        )
    return incident_id


def atomic_write(target_path: Path, content: str | bytes) -> None:
    """Write content to target_path atomically using a temp file in the same directory."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_name(f"{target_path.name}.tmp.{uuid.uuid4().hex}")
    try:
        if isinstance(content, str):
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(content)
        else:
            with open(tmp_path, "wb") as f:
                f.write(content)
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class IncidentStore:
    """Filesystem-backed incident store under data/incidents/<id32hex>/ (FR-59)."""

    def __init__(self, base_dir: Path | str | None = None) -> None:
        if base_dir is None:
            data_root = os.environ.get("CELL_DATA_DIR", "data")
            self.base_dir = Path(data_root) / "incidents"
        else:
            self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_dir(self, incident_id: str) -> Path:
        """Resolve and verify incident directory strictly inside base_dir."""
        valid_id = validate_incident_id(incident_id)
        resolved_base = self.base_dir.resolve()
        incident_dir = (self.base_dir / valid_id).resolve()
        if incident_dir.parent != resolved_base:
            raise InvalidIncidentIdError(f"Path traversal detected in incident ID '{incident_id}'")
        return incident_dir

    def get_incident_dir(self, incident_id: str) -> Path:
        """Get verified directory path for an incident."""
        return self._resolve_dir(incident_id)

    def create(
        self,
        name: str,
        departement: str,
        validated: ValidatedIncident,
        incident_id: str | None = None,
        source_path: Path | str | None = None,
        config_hash: str = "",
    ) -> Incident:
        """Create a new incident with atomic writes (FR-59)."""
        new_id = incident_id if incident_id is not None else uuid.uuid4().hex
        valid_id = validate_incident_id(new_id)

        inc_dir = self._resolve_dir(valid_id)
        if inc_dir.exists() and (inc_dir / "incident.json").exists():
            raise FileExistsError(f"Incident with ID '{valid_id}' already exists.")

        inc_dir.mkdir(parents=True, exist_ok=True)

        now = datetime.datetime.now(datetime.UTC)

        ign = getattr(validated, "ignition", None) or {"lon": 0.0, "lat": 0.0, "ignition_defaulted": True}
        ignition_model = IgnitionPoint(
            lon=float(ign.get("lon", 0.0)),
            lat=float(ign.get("lat", 0.0)),
            ignition_defaulted=bool(ign.get("ignition_defaulted", False)),
        )

        incident = Incident(
            id=valid_id,
            scenario_id="default",
            name=name.strip(),
            departement=str(departement).strip(),
            t0=validated.t0,
            ignition=ignition_model,
            polygons_semantics=validated.semantics,
            n_steps=validated.n_steps,
            step_minutes=validated.step_minutes,
            first_polygon_min=validated.first_polygon_min,
            duration_min=validated.duration_min,
            created_at=now,
            updated_at=now,
            config_hash=config_hash,
        )

        # 1. Write incident.json
        atomic_write(inc_dir / "incident.json", incident.model_dump_json(indent=2))

        # 2. Write validation.json
        validation_json = validated.report.model_dump_json(indent=2)
        atomic_write(inc_dir / "validation.json", validation_json)

        # 3. Write polygons.gpkg with layers 'steps' and 'cumulative'
        gpkg_path = inc_dir / "polygons.gpkg"
        validated.gdf_steps.to_file(gpkg_path, layer="steps", driver="GPKG")
        validated.gdf_cumulative.to_file(gpkg_path, layer="cumulative", driver="GPKG")

        # 4. Copy source file if provided
        if source_path is not None:
            src = Path(source_path)
            if src.exists():
                source_dir = inc_dir / "source"
                source_dir.mkdir(parents=True, exist_ok=True)
                if src.is_file():
                    shutil.copy2(src, source_dir / src.name)

        return incident

    def get(self, incident_id: str) -> Incident:
        """Retrieve an existing incident by ID."""
        inc_dir = self._resolve_dir(incident_id)
        meta_file = inc_dir / "incident.json"
        if not meta_file.exists():
            raise IncidentNotFoundError(f"Incident '{incident_id}' not found.")
        return Incident.model_validate_json(meta_file.read_text(encoding="utf-8"))

    def list(self) -> list[Incident]:
        """List all incidents sorted by created_at descending."""
        incidents: list[Incident] = []
        if not self.base_dir.exists():
            return incidents

        for entry in self.base_dir.iterdir():
            if entry.is_dir() and HEX32_REGEX.match(entry.name):
                meta_file = entry / "incident.json"
                if meta_file.exists():
                    try:
                        inc = Incident.model_validate_json(meta_file.read_text(encoding="utf-8"))
                        incidents.append(inc)
                    except Exception:
                        continue

        incidents.sort(key=lambda x: x.created_at, reverse=True)
        return incidents

    def rename(self, incident_id: str, new_name: str) -> Incident:
        """Rename an incident (1-120 characters)."""
        cleaned_name = new_name.strip()
        if not (1 <= len(cleaned_name) <= 120):
            raise ValueError("Incident name must be between 1 and 120 characters.")

        incident = self.get(incident_id)
        incident.name = cleaned_name
        incident.updated_at = datetime.datetime.now(datetime.UTC)

        inc_dir = self._resolve_dir(incident_id)
        atomic_write(inc_dir / "incident.json", incident.model_dump_json(indent=2))
        return incident

    def delete(self, incident_id: str) -> None:
        """Delete an incident directory permanently."""
        inc_dir = self._resolve_dir(incident_id)
        if not inc_dir.exists():
            raise IncidentNotFoundError(f"Incident '{incident_id}' not found.")
        shutil.rmtree(inc_dir)

    def get_polygons(self, incident_id: str, layer: str = "cumulative") -> gpd.GeoDataFrame:
        """Read polygons layer from polygons.gpkg ('steps' or 'cumulative')."""
        inc_dir = self._resolve_dir(incident_id)
        gpkg_path = inc_dir / "polygons.gpkg"
        if not gpkg_path.exists():
            raise FileNotFoundError(f"polygons.gpkg missing for incident '{incident_id}'")
        return gpd.read_file(gpkg_path, layer=layer)

    def save_toa(self, incident_id: str, grid: ToAGrid) -> Path:
        """Save ToA raster to incident's toa.tif."""
        inc_dir = self._resolve_dir(incident_id)
        out_path = inc_dir / "toa.tif"
        export_toa_geotiff(grid, out_path)
        return out_path

    def get_toa_path(self, incident_id: str) -> Path | None:
        """Get path to toa.tif if it exists."""
        inc_dir = self._resolve_dir(incident_id)
        p = inc_dir / "toa.tif"
        return p if p.exists() else None

    def save_spread(self, incident_id: str, metrics: SpreadMetrics) -> Path:
        """Save SpreadMetrics to spread.json."""
        inc_dir = self._resolve_dir(incident_id)
        out_path = inc_dir / "spread.json"
        atomic_write(out_path, metrics.model_dump_json(indent=2))
        return out_path

    def get_spread(self, incident_id: str) -> SpreadMetrics | None:
        """Get SpreadMetrics if spread.json exists."""
        inc_dir = self._resolve_dir(incident_id)
        p = inc_dir / "spread.json"
        if not p.exists():
            return None
        return SpreadMetrics.model_validate_json(p.read_text(encoding="utf-8"))

    def save_status(self, incident_id: str, status_data: dict[str, Any]) -> Path:
        """Save build status to status.json."""
        import json
        inc_dir = self._resolve_dir(incident_id)
        out_path = inc_dir / "status.json"
        atomic_write(out_path, json.dumps(status_data, indent=2))
        return out_path

    def get_status(self, incident_id: str) -> dict[str, Any] | None:
        """Get build status from status.json if it exists."""
        import json
        inc_dir = self._resolve_dir(incident_id)
        p = inc_dir / "status.json"
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))
