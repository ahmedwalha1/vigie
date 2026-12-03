"""Département of a fire, detected from its polygons (GADM level-2 boundaries, `paths.departements`).

Also maps a département code to its OSM source folder (named after the département, e.g. "alpes_de_haute_provence").
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import geopandas as gpd

from cell.config import load_config


@lru_cache(maxsize=2)
def _boundaries(path: str) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(path, columns=["CC_2", "NAME_2"])
    return gdf.rename(columns={"CC_2": "code", "NAME_2": "name"}).to_crs("EPSG:2154")


def load_departements(path: str | None = None) -> gpd.GeoDataFrame | None:
    """Département polygons (code, name, geometry) in EPSG:2154, or None when the file is not configured or missing."""
    path = path or load_config().paths.departements
    if not path or not Path(path).exists():
        return None
    return _boundaries(str(path))


def detect_departement(fire_2154: gpd.GeoDataFrame, path: str | None = None) -> str | None:
    """Code of the département holding most of the fire's final extent (EPSG:2154 polygons); None if outside them all."""
    deps = load_departements(path)
    if deps is None or fire_2154.empty:
        return None
    extent = fire_2154.geometry.union_all()
    overlap = deps.geometry.intersection(extent).area
    if overlap.max() <= 0:
        return None
    return str(deps["code"].iloc[int(overlap.to_numpy().argmax())])


def departement_name(code: str, path: str | None = None) -> str | None:
    deps = load_departements(path)
    if deps is None:
        return None
    hit = deps.loc[deps["code"] == str(code), "name"]
    return str(hit.iloc[0]) if len(hit) else None


def _slug(text: str) -> str:
    """'Côtes-d'Armor' -> 'cotesdarmor': accents, case and separators ignored, to match folder names."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_text.lower())


def find_osm_dept_dir(osm_root: Path, code: str) -> Path | None:
    """OSM folder of a département (folders are named after it); the code itself is tried when the name is unknown."""
    if not osm_root.exists():
        return None
    wanted = {_slug(code)}
    name = departement_name(code)
    if name:
        wanted.add(_slug(name))
    for d in sorted(osm_root.iterdir()):
        if d.is_dir() and _slug(d.name) in wanted:
            return d
    return None
