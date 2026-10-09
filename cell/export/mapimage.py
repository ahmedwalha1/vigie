"""Static situation map (satellite background + fire perimeters + exposed assets) for the Word report."""

from __future__ import annotations

import io
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Circle, Polygon, Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

from cell.export.docx import cardinal  # noqa: E402
from cell.layers import export  # noqa: E402

TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
BRAND = "#551530"
GOLD = "#c9a24a"
INK = "#1c1118"
HOUR_CMAP = LinearSegmentedColormap.from_list("hours", ["#ffe45e", "#ff9a3c", "#ff453a", "#d6249f", "#8f2a5a"])
R = 6378137.0


def _merc(lon: float, lat: float) -> tuple[float, float]:
    return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _tile_xy(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2.0**z
    x = (lon + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n
    return x, y


def _basemap(west: float, south: float, east: float, north: float, max_px: int = 1400) -> tuple[Image.Image, tuple[float, float, float, float]] | None:
    """Stitched satellite tiles covering the box; returns (image, extent in EPSG:3857) or None if offline."""
    z = 17
    while z > 6:
        x0, y1 = _tile_xy(west, south, z)
        x1, y0 = _tile_xy(east, north, z)
        if (x1 - x0) * 256 <= max_px and (y1 - y0) * 256 <= max_px:
            break
        z -= 1
    tx0, tx1, ty0, ty1 = int(x0), int(x1), int(y0), int(y1)
    coords = [(x, y) for y in range(ty0, ty1 + 1) for x in range(tx0, tx1 + 1)]
    if len(coords) > 64:
        return None

    def fetch(xy: tuple[int, int]) -> Image.Image | None:
        try:
            r = httpx.get(TILE_URL.format(z=z, x=xy[0], y=xy[1]), timeout=10.0)
            r.raise_for_status()
            return Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception:  # noqa: BLE001 - offline or tile missing: the map is drawn without background
            return None

    with ThreadPoolExecutor(8) as pool:
        tiles = list(pool.map(fetch, coords))
    if not any(tiles):
        return None
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (40, 40, 40))
    for (x, y), tile in zip(coords, tiles, strict=True):
        if tile is not None:
            canvas.paste(tile, ((x - tx0) * 256, (y - ty0) * 256))

    def lonlat(tx: float, ty: float) -> tuple[float, float]:
        n = 2.0**z
        return tx / n * 360.0 - 180.0, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty / n))))

    wl, nl = lonlat(tx0, ty0)
    el, sl = lonlat(tx1 + 1, ty1 + 1)
    (mx0, my1), (mx1, my0) = _merc(wl, nl), _merc(el, sl)
    return canvas, (mx0, mx1, my0, my1)


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _to_merc(coords: Any) -> np.ndarray:
    a = np.asarray(coords, dtype=float)
    return np.column_stack([R * np.radians(a[:, 0]), R * np.log(np.tan(np.pi / 4 + np.radians(a[:, 1]) / 2))])


def _rings(geom: dict[str, Any]) -> list[Any]:
    t = geom["type"]
    if t == "Polygon":
        return [geom["coordinates"][0]]
    if t == "MultiPolygon":
        return [p[0] for p in geom["coordinates"]]
    return []


def _lines(geom: dict[str, Any]) -> list[Any]:
    t = geom["type"]
    return [geom["coordinates"]] if t == "LineString" else list(geom["coordinates"]) if t == "MultiLineString" else []


def _compass(fig: Any, rect: tuple[float, float, float, float]) -> None:
    """Compass rose in its own square axes: white north needle, muted south needle, N label."""
    cx = fig.add_axes(rect)
    cx.set_xlim(-1.25, 1.25)
    cx.set_ylim(-1.25, 1.45)
    cx.set_aspect("equal")
    cx.axis("off")
    cx.add_patch(Circle((0, 0), 1.18, facecolor="#1c1118", edgecolor=GOLD, lw=1.4, alpha=0.88))
    cx.add_patch(Circle((0, 0), 1.0, facecolor="none", edgecolor="white", lw=0.5, alpha=0.5))
    for ang in range(0, 360, 45):
        r0, r1 = (0.86, 1.0) if ang % 90 == 0 else (0.92, 1.0)
        cx.plot([r0 * math.sin(math.radians(ang)), r1 * math.sin(math.radians(ang))], [r0 * math.cos(math.radians(ang)), r1 * math.cos(math.radians(ang))], color="white", lw=0.8, alpha=0.8)
    cx.add_patch(Polygon([(0, 0.92), (0.2, 0), (0, 0.1), (-0.2, 0)], closed=True, facecolor="white", edgecolor="white", lw=0.4))
    cx.add_patch(Polygon([(0, -0.92), (0.2, 0), (0, -0.1), (-0.2, 0)], closed=True, facecolor="#7a6a72", edgecolor="#7a6a72", lw=0.4))
    cx.add_patch(Polygon([(0, 0.92), (0.2, 0), (0, 0.1)], closed=True, facecolor=GOLD, edgecolor=GOLD, lw=0.4))
    cx.text(0, 1.2, "N", color="white", fontsize=15, fontweight="bold", ha="center", va="bottom", family="serif",
            path_effects=[pe.withStroke(linewidth=3, foreground="#1c1118")])


def _scale_bar(ax: Any, mx0: float, mx1: float, my0: float, lat: float) -> None:
    ground_per_unit = math.cos(math.radians(lat))
    width_m = (mx1 - mx0) * ground_per_unit
    km = next((k for k in (0.5, 1, 2, 5, 10, 20, 50) if k * 1000 >= width_m * 0.14), 50)
    length = km * 1000 / ground_per_unit
    x0, y0 = mx0 + (mx1 - mx0) * 0.03, my0 + (ax.get_ylim()[1] - my0) * 0.045
    h = (ax.get_ylim()[1] - my0) * 0.012
    for i in range(4):
        ax.add_patch(Rectangle((x0 + i * length / 4, y0), length / 4, h, facecolor="white" if i % 2 == 0 else "#1c1118", edgecolor="white", lw=0.6, zorder=12))
    label = f"{km:g} km" if km >= 1 else f"{km * 1000:.0f} m"
    ax.text(x0, y0 + h * 1.8, "0", color="white", fontsize=8, zorder=12, path_effects=[pe.withStroke(linewidth=2.5, foreground="#1c1118")])
    ax.text(x0 + length, y0 + h * 1.8, label, color="white", fontsize=8, ha="right", zorder=12, path_effects=[pe.withStroke(linewidth=2.5, foreground="#1c1118")])


def render_situation_map(inc_dir: Path, cache_root: Path, wind: tuple[float, float] | None = None, title: str = "") -> bytes:
    """PNG bytes of the situation map. Layers come from the same exports the web map uses."""
    west, south, east, north = export.bbox_4326(inc_dir)
    polys = _load(export.vector_path("polygons", inc_dir, cache_root))
    layers: dict[str, dict[str, Any]] = {}
    for name in ("roads", "buildings", "sites", "fire_stations"):
        try:
            layers[name] = _load(export.vector_path(name, inc_dir, cache_root))
        except FileNotFoundError:
            layers[name] = {"features": []}

    base = _basemap(west, south, east, north)
    mx0, my0 = _merc(west, south)
    mx1, my1 = _merc(east, north)
    aspect = min(0.9, max(0.5, (my1 - my0) / (mx1 - mx0)))
    # crop the view to the figure's aspect so the map fills the picture edge to edge
    cy, h = (my0 + my1) / 2, (mx1 - mx0) * aspect
    my0, my1 = cy - h / 2, cy + h / 2
    fig = plt.figure(figsize=(10, 10 * aspect), dpi=150, facecolor=INK)
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    if base:
        img, (ex0, ex1, ey0, ey1) = base
        ax.imshow(img, extent=(ex0, ex1, ey0, ey1), origin="upper", zorder=0)
    else:
        ax.set_facecolor("#2b2b2b")
    ax.add_patch(Rectangle((mx0, my0), mx1 - mx0, my1 - my0, facecolor="#0b0508", alpha=0.18, zorder=0.5))

    times = sorted(polys["features"], key=lambda f: float(f["properties"]["time_min"]))
    norm = Normalize(0, (float(times[-1]["properties"]["time_min"]) if times else 60.0) / 60.0 or 1.0)
    # cumulative perimeters: biggest (latest) first so earlier ones stack on top, like an arrival-time map
    for f in reversed(times):
        col = HOUR_CMAP(norm(float(f["properties"]["hour"])))
        for ring in _rings(f["geometry"]):
            xy = _to_merc(ring)
            ax.fill(xy[:, 0], xy[:, 1], facecolor=col, edgecolor="white", lw=0.25, alpha=0.62, zorder=2)
    if times:
        for ring in _rings(times[-1]["geometry"]):
            xy = _to_merc(ring)
            ax.plot(xy[:, 0], xy[:, 1], color="white", lw=1.8, zorder=4)

    for f in layers["roads"]["features"]:
        p = f["properties"]
        if p.get("fclass") not in export.MAJOR_ROADS:
            continue
        cut = p.get("eta_min") is not None
        for ln in _lines(f["geometry"]):
            xy = _to_merc(ln)
            if cut:
                ax.plot(xy[:, 0], xy[:, 1], color="white", lw=2.6, alpha=0.7, zorder=5, solid_capstyle="round")
                ax.plot(xy[:, 0], xy[:, 1], color="#e5262b", lw=1.3, zorder=6, solid_capstyle="round")
            else:
                ax.plot(xy[:, 0], xy[:, 1], color="#f4f1e8", lw=0.7, alpha=0.6, zorder=3)

    pts = [(f["geometry"]["coordinates"], f["properties"].get("eta_min")) for f in layers["buildings"]["features"]]
    hit = np.array([p[0] for p in pts if p[1] is not None]).reshape(-1, 2)
    if len(hit):
        xy = _to_merc(hit)
        ax.scatter(xy[:, 0], xy[:, 1], s=5, color="#fff3f0", edgecolor="#e5262b", linewidth=0.35, zorder=7)

    outline = [pe.withStroke(linewidth=2.6, foreground="#1c1118")]
    hit_sites = [f for f in layers["sites"]["features"] if f["properties"].get("eta_min") is not None]
    for f in layers["sites"]["features"]:
        reached = f["properties"].get("eta_min") is not None
        x, y = _to_merc([f["geometry"]["coordinates"]])[0]
        ax.scatter([x], [y], s=95 if reached else 28, marker="s", color="#e5262b" if reached else "#8fb6e8", edgecolor="white", linewidth=1.3, zorder=9)
    for f in sorted(hit_sites, key=lambda f: f["properties"]["eta_min"])[:8]:
        x, y = _to_merc([f["geometry"]["coordinates"]])[0]
        nm = str(f["properties"].get("name") or "Site sensible")[:26]
        ax.annotate(nm, (x, y), xytext=(8, 7), textcoords="offset points", color="white", fontsize=6.6, fontweight="bold", zorder=11, path_effects=outline)
    fs = np.array([f["geometry"]["coordinates"] for f in layers["fire_stations"]["features"]]).reshape(-1, 2)
    if len(fs):
        xy = _to_merc(fs)
        ax.scatter(xy[:, 0], xy[:, 1], s=95, marker="P", color=BRAND, edgecolor="white", linewidth=1.3, zorder=9)

    ax.set_xlim(mx0, mx1)
    ax.set_ylim(my0, my1)
    ax.set_aspect("equal", adjustable="datalim")
    ax.axis("off")
    _scale_bar(ax, mx0, mx1, my0, (south + north) / 2)
    comp_h = 0.1 / aspect * 1.08
    _compass(fig, (0.885, 0.955 - comp_h, 0.1, comp_h))

    cax = fig.add_axes((0.04, 0.115, 0.2, 0.016))
    cb = fig.colorbar(ScalarMappable(norm=norm, cmap=HOUR_CMAP), cax=cax, orientation="horizontal")
    cb.outline.set_edgecolor("white")
    cb.ax.tick_params(colors="white", labelsize=7, length=2)
    cax.set_title("Heure d'arrivée du feu (h)", color="white", fontsize=7.5, pad=3, loc="left", path_effects=outline)

    handles = [
        Line2D([], [], color="#e5262b", lw=2.2, label="Axe principal coupé par le feu"),
        Line2D([], [], color="#f4f1e8", lw=1, label="Axe principal non atteint"),
        Line2D([], [], marker="o", ls="", markerfacecolor="#fff3f0", markeredgecolor="#e5262b", markersize=4, label="Bâtiment atteint"),
        Line2D([], [], marker="s", ls="", markerfacecolor="#e5262b", markeredgecolor="white", markersize=7, label="Site sensible atteint"),
        Line2D([], [], marker="P", ls="", markerfacecolor=BRAND, markeredgecolor="white", markersize=8, label="Caserne de pompiers"),
    ]
    leg = ax.legend(handles=handles, loc="lower right", bbox_to_anchor=(0.995, 0.03), fontsize=7, framealpha=0.92, facecolor="#1c1118", labelcolor="white", borderpad=0.9, labelspacing=0.55)
    leg.get_frame().set_edgecolor(GOLD)
    leg.get_frame().set_linewidth(0.9)

    if wind:
        speed, from_deg = wind
        to = math.radians(from_deg + 180.0)
        wx, wy = 0.80, 0.865
        ax.annotate("", xy=(wx + 0.04 * math.sin(to), wy + 0.04 * math.cos(to) * 1 / aspect * 0.5), xytext=(wx - 0.04 * math.sin(to), wy - 0.04 * math.cos(to) / aspect * 0.5),
                    xycoords="axes fraction", zorder=12, arrowprops={"arrowstyle": "simple,head_width=1.0,head_length=0.9,tail_width=0.3", "color": "#ffd23c", "ec": "#1c1118", "lw": 0.8})
        ax.text(wx, wy - 0.075, f"Vent {speed:.0f} km/h de {cardinal(from_deg)}", transform=ax.transAxes, color="#ffd23c", ha="center", fontsize=8, fontweight="bold", zorder=12, path_effects=outline)
    if title:
        ax.text(0.015, 0.975, title, transform=ax.transAxes, color="white", fontsize=11.5, fontweight="bold", va="top", family="serif", zorder=12,
                bbox={"boxstyle": "round,pad=0.55,rounding_size=0.3", "facecolor": BRAND, "edgecolor": GOLD, "lw": 1.0, "alpha": 0.95})
    ax.text(0.995, 0.008, "Fond : Esri World Imagery · Données : OpenStreetMap, simulation", transform=ax.transAxes, color="white", fontsize=5.5, ha="right", va="bottom", alpha=0.85, zorder=12)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=INK)
    plt.close(fig)
    return buf.getvalue()
