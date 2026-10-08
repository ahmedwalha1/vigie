"""Road graph construction, truck-usability filtering, dead-ends, and single-access zones (F-3; FR-17).

Builds a routable road network using igraph, filters truck-usable edges by fclass (A-5),
detects dead ends and single-access zones (bridges/articulation points isolating buildings),
and persists the graph to data/cache/<dept_code>/graph/roads.pkl and OSM layers.
"""

from __future__ import annotations

import datetime
import json
import os
import pickle
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd
import igraph as ig
from shapely.geometry import Point

from cell.config import compute_config_hash, load_config

# Default truck-usable road classes per A-5 and config
DEFAULT_TRUCK_FCLASSES: set[str] = {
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
}

DEFAULT_SPEEDS_KMH: dict[str, float] = {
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


def filter_truck_usable_roads(
    gdf_roads: gpd.GeoDataFrame,
    allowed_fclasses: list[str] | set[str] | None = None,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Filter roads into truck-usable and excluded unusable tracks/paths (A-5, FR-17)."""
    if allowed_fclasses is None:
        allowed_set = DEFAULT_TRUCK_FCLASSES
    else:
        allowed_set = set(allowed_fclasses)

    if len(gdf_roads) == 0:
        empty = gpd.GeoDataFrame(columns=gdf_roads.columns, crs=gdf_roads.crs)
        return empty, empty

    is_usable = gdf_roads["fclass"].astype(str).str.lower().isin(allowed_set)
    gdf_usable = gdf_roads[is_usable].copy()
    gdf_excluded = gdf_roads[~is_usable].copy()

    return gdf_usable, gdf_excluded


def _snap_coord(x: float, y: float, precision_m: float = 1.0) -> tuple[float, float]:
    """Snap coordinates to fixed precision to ensure topological node connectivity."""
    return (round(x / precision_m) * precision_m, round(y / precision_m) * precision_m)


def build_road_graph(
    gdf_truck_roads: gpd.GeoDataFrame,
    speeds_kmh: dict[str, float] | None = None,
    crs: str = "EPSG:2154",
) -> tuple[ig.Graph, gpd.GeoDataFrame]:
    """Build an igraph network from truck-usable road geometries (FR-17)."""
    if speeds_kmh is None:
        speeds_kmh = DEFAULT_SPEEDS_KMH

    default_speed = speeds_kmh.get("default", 30.0)

    node_to_id: dict[tuple[float, float], int] = {}
    edges_list: list[tuple[int, int]] = []
    edge_records: list[dict[str, Any]] = []

    for idx, row in gdf_truck_roads.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue

        # Extract segments from LineString or MultiLineString
        lines = [geom] if geom.geom_type == "LineString" else list(geom.geoms)

        fclass = str(row.get("fclass") or "unclassified").lower()
        speed = speeds_kmh.get(fclass, default_speed)
        osm_id = str(row.get("osm_id") or f"edge_{idx}")
        name = str(row.get("name") or "")
        bridge = str(row.get("bridge") or "F").upper() in ("T", "TRUE", "YES", "1")
        tunnel = str(row.get("tunnel") or "F").upper() in ("T", "TRUE", "YES", "1")
        oneway = str(row.get("oneway") or "B").upper()

        for line in lines:
            coords = list(line.coords)
            if len(coords) < 2:
                continue

            u_coord = _snap_coord(coords[0][0], coords[0][1])
            v_coord = _snap_coord(coords[-1][0], coords[-1][1])

            if u_coord not in node_to_id:
                node_to_id[u_coord] = len(node_to_id)
            if v_coord not in node_to_id:
                node_to_id[v_coord] = len(node_to_id)

            u_id = node_to_id[u_coord]
            v_id = node_to_id[v_coord]

            length_m = float(line.length)
            travel_time_min = (length_m / 1000.0) / speed * 60.0

            edge_idx = len(edges_list)
            edges_list.append((u_id, v_id))

            edge_records.append({
                "edge_id": edge_idx,
                "u": u_id,
                "v": v_id,
                "osm_id": osm_id,
                "fclass": fclass,
                "name": name,
                "length_m": round(length_m, 2),
                "speed_kmh": speed,
                "travel_time_min": round(travel_time_min, 3),
                "bridge": bridge,
                "tunnel": tunnel,
                "oneway": oneway,
                "geometry": line,
            })

    # Create igraph
    g = ig.Graph(n=len(node_to_id), edges=edges_list, directed=False)

    # Attach vertex coordinates
    v_coords_x = [0.0] * len(node_to_id)
    v_coords_y = [0.0] * len(node_to_id)
    for (x, y), vid in node_to_id.items():
        v_coords_x[vid] = x
        v_coords_y[vid] = y

    g.vs["x"] = v_coords_x
    g.vs["y"] = v_coords_y

    if edge_records:
        g.es["weight"] = [rec["travel_time_min"] for rec in edge_records]
        g.es["length_m"] = [rec["length_m"] for rec in edge_records]
        g.es["edge_id"] = [rec["edge_id"] for rec in edge_records]
        gdf_edges = gpd.GeoDataFrame(edge_records, crs=crs)
    else:
        gdf_edges = gpd.GeoDataFrame(
            columns=[
                "edge_id",
                "u",
                "v",
                "osm_id",
                "fclass",
                "name",
                "length_m",
                "speed_kmh",
                "travel_time_min",
                "bridge",
                "tunnel",
                "oneway",
                "geometry",
            ],
            crs=crs,
        )

    return g, gdf_edges


def detect_dead_ends(
    graph: ig.Graph,
    edges_gdf: gpd.GeoDataFrame,
    gdf_buildings: gpd.GeoDataFrame | None = None,
    buffer_building_m: float = 100.0,
) -> gpd.GeoDataFrame:
    """Identify dead ends (cul-de-sacs, degree-1 nodes) and associated buildings (FR-17)."""
    if graph.vcount() == 0 or len(edges_gdf) == 0:
        return gpd.GeoDataFrame(
            columns=["dead_end_id", "node_id", "edge_id", "name", "buildings_count", "geometry"],
            crs=edges_gdf.crs or "EPSG:2154",
        )

    degrees = graph.degree()
    degree_1_nodes = [vid for vid, deg in enumerate(degrees) if deg == 1]

    dead_end_records = []
    # Spatial index for buildings
    bldg_sindex = gdf_buildings.sindex if gdf_buildings is not None and len(gdf_buildings) > 0 else None

    for node_id in degree_1_nodes:
        x, y = graph.vs[node_id]["x"], graph.vs[node_id]["y"]
        pt = Point(x, y)

        incident_edges = graph.incident(node_id)
        if not incident_edges:
            continue
        edge_id = incident_edges[0]
        matching = edges_gdf[edges_gdf["edge_id"] == edge_id]
        if len(matching) == 0:
            continue
        edge_row = matching.iloc[0]

        # Check buildings within buffer of dead end point
        buildings_count = 0
        if bldg_sindex is not None and gdf_buildings is not None:
            buf = pt.buffer(buffer_building_m)
            possible = list(bldg_sindex.intersection(buf.bounds))
            if possible:
                candidates = gdf_buildings.iloc[possible]
                buildings_count = int(candidates.intersects(buf).sum())

        dead_end_records.append({
            "dead_end_id": f"deadend_{len(dead_end_records) + 1}",
            "node_id": node_id,
            "edge_id": edge_id,
            "name": edge_row["name"],
            "buildings_count": buildings_count,
            "geometry": pt,
        })

    if not dead_end_records:
        return gpd.GeoDataFrame(
            columns=["dead_end_id", "node_id", "edge_id", "name", "buildings_count", "geometry"],
            crs=edges_gdf.crs or "EPSG:2154",
        )

    return gpd.GeoDataFrame(dead_end_records, crs=edges_gdf.crs or "EPSG:2154")


def detect_single_access_zones(
    graph: ig.Graph,
    edges_gdf: gpd.GeoDataFrame,
    gdf_buildings: gpd.GeoDataFrame | None = None,
    max_zone_edges: int = 100,
    buffer_m: float = 50.0,
) -> gpd.GeoDataFrame:
    """Identify single-access zones isolated by bridges or cut edges (FR-17)."""
    if graph.ecount() == 0 or len(edges_gdf) == 0:
        return gpd.GeoDataFrame(
            columns=["zone_id", "bridge_edge_id", "bridge_name", "buildings_count", "geometry"],
            crs=edges_gdf.crs or "EPSG:2154",
        )

    # 1. Graph bridges (cut edges whose removal disconnects the component)
    bridge_edge_indices = set(graph.bridges())

    # 2. Also physical bridges marked in OSM
    for idx, row in edges_gdf.iterrows():
        if row["bridge"]:
            bridge_edge_indices.add(int(row["edge_id"]))

    zones = []
    bldg_sindex = gdf_buildings.sindex if gdf_buildings is not None and len(gdf_buildings) > 0 else None

    # Edge lookup map
    edge_map = {row["edge_id"]: row for _, row in edges_gdf.iterrows()}

    for edge_id in bridge_edge_indices:
        if edge_id >= graph.ecount():
            continue

        edge = graph.es[edge_id]
        u, v = edge.source, edge.target

        # Create graph without this edge to measure disconnected components
        g_copy = graph.copy()
        g_copy.delete_edges([edge_id])

        # Get connected components
        comps = g_copy.connected_components()
        comp_u = [n for n in comps if u in n]
        comp_v = [n for n in comps if v in n]

        if not comp_u or not comp_v or comp_u[0] == comp_v[0]:
            continue

        nodes_u = comp_u[0]
        nodes_v = comp_v[0]

        # The single access zone is the smaller side containing buildings
        smaller_nodes = nodes_u if len(nodes_u) <= len(nodes_v) else nodes_v
        if len(smaller_nodes) > max_zone_edges:
            continue

        # Collect edges within the smaller component
        zone_edges = [
            e_idx
            for e_idx in range(g_copy.ecount())
            if (g_copy.es[e_idx].source in smaller_nodes and g_copy.es[e_idx].target in smaller_nodes)
        ]

        # Geometries of edges in isolated zone (plus the cut edge itself)
        zone_geoms = [
            edge_map[orig_id].geometry
            for orig_id in [g_copy.es[eid]["edge_id"] for eid in zone_edges if "edge_id" in g_copy.es.attributes()]
            if orig_id in edge_map
        ]

        if not zone_geoms:
            # At minimum, end node of bridge
            p_node = Point(graph.vs[smaller_nodes[0]]["x"], graph.vs[smaller_nodes[0]]["y"])
            zone_poly = p_node.buffer(buffer_m)
        else:
            multi_line = gpd.GeoSeries(zone_geoms).union_all()
            zone_poly = multi_line.buffer(buffer_m)


        # Count buildings in zone
        buildings_count = 0
        if bldg_sindex is not None and gdf_buildings is not None:
            possible = list(bldg_sindex.intersection(zone_poly.bounds))
            if possible:
                candidates = gdf_buildings.iloc[possible]
                buildings_count = int(candidates.intersects(zone_poly).sum())

        # If zone contains buildings, it is an operational single-access zone
        if buildings_count > 0 or edge_map[edge_id]["bridge"]:
            zones.append({
                "zone_id": f"zone_{len(zones) + 1}",
                "bridge_edge_id": edge_id,
                "bridge_name": edge_map[edge_id]["name"] or "Pont / Voie unique",
                "buildings_count": buildings_count,
                "geometry": zone_poly,
            })

    if not zones:
        return gpd.GeoDataFrame(
            columns=["zone_id", "bridge_edge_id", "bridge_name", "buildings_count", "geometry"],
            crs=edges_gdf.crs or "EPSG:2154",
        )

    return gpd.GeoDataFrame(zones, crs=edges_gdf.crs or "EPSG:2154")


def build_road_graph_cache(
    dept_code: str,
    roads_source: Path | str | gpd.GeoDataFrame,
    buildings_source: Path | str | gpd.GeoDataFrame | None = None,
    cache_dir: Path | str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Build and persist road network graph and derivatives in cache (FR-17, FR-20)."""
    cfg = load_config()

    if cache_dir is None:
        data_root = os.environ.get("CELL_DATA_DIR", "data")
        dept_cache_dir = Path(data_root) / "cache" / str(dept_code)
    else:
        dept_cache_dir = Path(cache_dir) / str(dept_code)

    graph_dir = dept_cache_dir / "graph"
    osm_dir = dept_cache_dir / "osm"
    graph_dir.mkdir(parents=True, exist_ok=True)
    osm_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dept_cache_dir / "manifest.json"

    roads_pkl_path = graph_dir / "roads.pkl"
    dead_ends_path = osm_dir / "dead_ends.gpkg"
    single_access_path = osm_dir / "single_access.gpkg"

    cfg_hash = compute_config_hash(cfg)

    # Cache idempotence check
    if not force and manifest_path.exists():
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest_data = json.load(f)
            graph_info = manifest_data.get("roadgraph", {})
            if (
                manifest_data.get("config_hash") == cfg_hash
                and roads_pkl_path.exists()
                and dead_ends_path.exists()
                and single_access_path.exists()
            ):
                return {
                    "roads_pkl": roads_pkl_path,
                    "dead_ends": dead_ends_path,
                    "single_access": single_access_path,
                    "stats": graph_info,
                    "skipped": True,
                }
        except Exception:
            pass

    # Load input GeoDataFrames
    if isinstance(roads_source, gpd.GeoDataFrame):
        gdf_roads = roads_source
    else:
        gdf_roads = gpd.read_file(roads_source)

    gdf_buildings = None
    if buildings_source is not None:
        if isinstance(buildings_source, gpd.GeoDataFrame):
            gdf_buildings = buildings_source
        elif Path(buildings_source).exists():
            gdf_buildings = gpd.read_file(buildings_source)

    # 1. Filter truck-usable roads
    allowed_fclasses = cfg.thresholds.truck_roads.fclasses
    gdf_truck_usable, gdf_excluded = filter_truck_usable_roads(gdf_roads, allowed_fclasses=allowed_fclasses)

    # 2. Build graph
    speeds = cfg.thresholds.truck_roads.speeds_kmh
    graph, edges_gdf = build_road_graph(gdf_truck_usable, speeds_kmh=speeds)

    # 3. Detect dead ends and single access zones
    dead_ends_gdf = detect_dead_ends(graph, edges_gdf, gdf_buildings=gdf_buildings)
    single_access_gdf = detect_single_access_zones(graph, edges_gdf, gdf_buildings=gdf_buildings)

    # 4. Atomic pickle write
    graph_payload = {
        "graph": graph,
        "edges_gdf": edges_gdf,
        "dead_ends_gdf": dead_ends_gdf,
        "single_access_gdf": single_access_gdf,
        "truck_fclasses": list(allowed_fclasses),
        "excluded_count": len(gdf_excluded),
    }

    tmp_pkl = roads_pkl_path.with_name(f"roads.tmp.{uuid.uuid4().hex}.pkl")
    with open(tmp_pkl, "wb") as f:
        pickle.dump(graph_payload, f)
    os.replace(tmp_pkl, roads_pkl_path)

    # 5. Atomic write GPKG layers
    tmp_de = dead_ends_path.with_name(f"deadends.tmp.{uuid.uuid4().hex}.gpkg")
    dead_ends_gdf.to_file(tmp_de, layer="dead_ends", driver="GPKG")
    os.replace(tmp_de, dead_ends_path)

    tmp_sa = single_access_path.with_name(f"single_access.tmp.{uuid.uuid4().hex}.gpkg")
    single_access_gdf.to_file(tmp_sa, layer="single_access", driver="GPKG")
    os.replace(tmp_sa, single_access_path)

    # 6. Update manifest.json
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
    manifest_data["roadgraph"] = {
        "total_roads_in": len(gdf_roads),
        "truck_usable_roads": len(gdf_truck_usable),
        "excluded_roads": len(gdf_excluded),
        "nodes_count": graph.vcount(),
        "edges_count": graph.ecount(),
        "dead_ends_count": len(dead_ends_gdf),
        "single_access_count": len(single_access_gdf),
    }

    tmp_manifest = manifest_path.with_name(f"manifest.tmp.{uuid.uuid4().hex}.json")
    with open(tmp_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)
    os.replace(tmp_manifest, manifest_path)

    return {
        "roads_pkl": roads_pkl_path,
        "dead_ends": dead_ends_path,
        "single_access": single_access_path,
        "stats": manifest_data["roadgraph"],
        "skipped": False,
    }


def load_road_network(pkl_or_dir: Path | str) -> ig.Graph:
    """Load cached road igraph.Graph from roads.pkl or department directory."""
    path = Path(pkl_or_dir)
    if path.is_dir():
        pkl_path = path / "graph" / "roads.pkl"
    else:
        pkl_path = path

    if not pkl_path.exists():
        return ig.Graph()

    with open(pkl_path, "rb") as f:
        data = pickle.load(f)
        if isinstance(data, tuple) and len(data) >= 1:
            return data[0]
        elif isinstance(data, ig.Graph):
            return data
    return ig.Graph()

