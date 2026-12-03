"""Département detection from fire polygons and OSM folder lookup."""

import geopandas as gpd
from shapely.geometry import box

from cell.incident import departement as dep


def _boundaries(tmp_path):
    # two side-by-side départements in EPSG:2154, saved in WGS84 like the GADM file
    gdf = gpd.GeoDataFrame({"CC_2": ["04", "83"], "NAME_2": ["Alpes-de-Haute-Provence", "Var"]},
                           geometry=[box(900000, 6300000, 950000, 6350000), box(950000, 6300000, 1000000, 6350000)], crs="EPSG:2154")
    path = tmp_path / "deps.gpkg"
    gdf.to_crs("EPSG:4326").to_file(path)
    return str(path)


def test_fire_goes_to_the_departement_holding_most_of_it(tmp_path):
    path = _boundaries(tmp_path)
    fire = gpd.GeoDataFrame(geometry=[box(945000, 6310000, 965000, 6320000)], crs="EPSG:2154")  # 5 km in 04, 15 km in 83
    assert dep.detect_departement(fire, path) == "83"


def test_fire_outside_every_departement_is_not_placed(tmp_path):
    fire = gpd.GeoDataFrame(geometry=[box(100000, 6000000, 101000, 6001000)], crs="EPSG:2154")
    assert dep.detect_departement(fire, _boundaries(tmp_path)) is None


def test_osm_folder_is_found_by_departement_name(tmp_path, monkeypatch):
    path = _boundaries(tmp_path)
    monkeypatch.setattr(dep, "departement_name", lambda code: dep._boundaries(path).set_index("code").loc[code, "name"])
    (tmp_path / "osm" / "alpes_de_haute_provence").mkdir(parents=True)
    (tmp_path / "osm" / "var").mkdir()
    assert dep.find_osm_dept_dir(tmp_path / "osm", "04").name == "alpes_de_haute_provence"
    assert dep.find_osm_dept_dir(tmp_path / "osm", "83").name == "var"
