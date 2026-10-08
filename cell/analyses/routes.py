"""Candidate routes analysis avoiding roads cut by fire before arrival (T-38; F-11, FR-64)."""

from __future__ import annotations

import math
from typing import Any

import igraph as ig
import pyproj
from shapely.geometry import LineString, mapping

from cell.situation.model import Finding

transformer_4326_to_2154 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
transformer_2154_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)


def compute_candidate_route(
    graph: ig.Graph,
    origin_4326: tuple[float, float],
    target_4326: tuple[float, float],
    roads_cut: list[Finding] | None = None,
    truck_speed_kmh: float = 40.0,
) -> dict[str, Any]:
    """Find fastest truck route from origin to target avoiding roads cut before arrival (FR-64)."""
    if graph.vcount() == 0:
        return {"status": "no_graph", "message": "Réseau routier non disponible"}

    ox, oy = transformer_4326_to_2154.transform(origin_4326[0], origin_4326[1])
    tx, ty = transformer_4326_to_2154.transform(target_4326[0], target_4326[1])

    xs = graph.vs["x"] if "x" in graph.vs.attributes() else [0.0] * graph.vcount()
    ys = graph.vs["y"] if "y" in graph.vs.attributes() else [0.0] * graph.vcount()

    # Find nearest nodes
    def find_nearest_node(x: float, y: float) -> tuple[int, float]:
        best_idx = 0
        best_dist = float("inf")
        for i in range(graph.vcount()):
            d = math.hypot(xs[i] - x, ys[i] - y)
            if d < best_dist:
                best_dist = d
                best_idx = i
        return best_idx, best_dist

    v_orig, d_orig = find_nearest_node(ox, oy)
    v_targ, d_targ = find_nearest_node(tx, ty)

    # Cut edges time mapping
    cuts = roads_cut or []
    cut_edges_time: dict[tuple[int, int], float] = {}
    for c in cuts:
        eta = c.eta_min if c.eta_min is not None else 0.0
        if "u" in c.details and "v" in c.details:
            u, v = int(c.details["u"]), int(c.details["v"])
            cut_edges_time[(u, v)] = eta
            cut_edges_time[(v, u)] = eta

    # Compute weights on edges
    weights: list[float] = []
    truck_speed_m_min = (truck_speed_kmh * 1000.0) / 60.0

    has_len = "length_m" in graph.es.attributes()
    for e in graph.es:
        l_m = e["length_m"] if has_len else 100.0
        t_min = (l_m / truck_speed_m_min) if truck_speed_m_min > 0 else 1.0
        weights.append(t_min)

    # Get shortest path
    paths = graph.get_shortest_paths(v_orig, to=v_targ, weights=weights, output="epath")
    if not paths or not paths[0]:
        # Check if origin and target are the same vertex
        if v_orig == v_targ:
            pt_4326 = transformer_2154_to_4326.transform(xs[v_orig], ys[v_orig])
            return {
                "status": "ok",
                "message": "Destination immédiate",
                "travel_time_min": 0.0,
                "distance_m": 0.0,
                "geometry": {"type": "Point", "coordinates": list(pt_4326)},
            }
        return {
            "status": "no_route",
            "message": "Aucun itinéraire praticable vers cette destination",
        }

    epath = paths[0]
    elapsed_time_min = 0.0
    blocked_by: str | None = None
    path_coords_2154: list[tuple[float, float]] = [(xs[v_orig], ys[v_orig])]

    curr_v = v_orig
    for e_idx in epath:
        edge = graph.es[e_idx]
        u, v = edge.source, edge.target
        next_v = v if curr_v == u else u

        e_time = weights[e_idx]
        e_cut_eta = cut_edges_time.get((curr_v, next_v))
        if e_cut_eta is not None and e_cut_eta <= elapsed_time_min:
            blocked_by = f"Axe coupé à H+{e_cut_eta:.0f}min"
            break

        elapsed_time_min += e_time
        path_coords_2154.append((xs[next_v], ys[next_v]))
        curr_v = next_v

    path_coords_4326 = [
        transformer_2154_to_4326.transform(x, y) for x, y in path_coords_2154
    ]

    total_dist_m = elapsed_time_min * truck_speed_m_min
    geom = mapping(LineString(path_coords_4326)) if len(path_coords_4326) >= 2 else None

    return {
        "status": "blocked" if blocked_by else "ok",
        "message": blocked_by or "Itinéraire praticable",
        "travel_time_min": round(elapsed_time_min, 1),
        "distance_m": round(total_dist_m, 0),
        "geometry": geom,
    }
