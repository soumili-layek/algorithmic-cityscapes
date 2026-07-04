"""
metrics_grapher.py
====================
Consumes the plain-data metrics dictionary produced by `mesh_builder.py`
(and, optionally, the `CityLayout` from `city_layout.py`) and renders a
set of clean, readable analytical charts to PNG files using
`matplotlib`.

This module has ZERO dependency on `bpy` — it only ever touches plain
Python data structures (lists, dicts, numpy arrays), so it can be
exercised and unit tested outside Blender entirely.
"""

from __future__ import annotations

import os
from typing import Dict, Optional

import numpy as np
import matplotlib

# Use a non-interactive backend: Blender embeds its own OpenGL/Qt context
# and does not provide a GUI backend matplotlib can hook into. "Agg" only
# rasterizes to files, which is exactly what we need here.
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from .city_layout import CityLayout, ZoneType

# Shared style constants so every chart looks consistent.
_FIGSIZE = (8, 5)
_DPI = 150
_FACE_COLOR = "#101014"
_GRID_COLOR = "#333333"
_TEXT_COLOR = "#EAEAEA"
_ACCENT_COLORS = ["#1B8CE0", "#17E0B8", "#A626D9", "#F25A25", "#26E056"]

_ZONE_DISPLAY_COLORS = {
    ZoneType.STREET.value: "#2A2A2E",
    ZoneType.TOWER.value: "#1B8CE0",
    ZoneType.RUIN.value: "#8A6D4B",
    ZoneType.PLAZA.value: "#26E056",
}


def _apply_dark_style(fig, ax) -> None:
    """Applies a consistent, readable dark theme to a figure/axes pair."""
    fig.patch.set_facecolor(_FACE_COLOR)
    ax.set_facecolor(_FACE_COLOR)
    ax.grid(True, color=_GRID_COLOR, linestyle="--", linewidth=0.6, alpha=0.7)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color(_GRID_COLOR)
    ax.tick_params(colors=_TEXT_COLOR, labelsize=9)
    ax.title.set_color(_TEXT_COLOR)
    ax.xaxis.label.set_color(_TEXT_COLOR)
    ax.yaxis.label.set_color(_TEXT_COLOR)


def _ensure_output_dir(output_dir: str) -> str:
    """Creates the output directory if it doesn't already exist."""
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


def plot_height_distribution(
    metrics: Dict, output_dir: str, filename: str = "height_distribution.png"
) -> str:
    """
    Renders a histogram of all generated tower heights, giving a sense
    of the city's overall skyline profile.
    """
    heights = metrics.get("heights", [])
    fig, ax = plt.subplots(figsize=_FIGSIZE, dpi=_DPI)
    _apply_dark_style(fig, ax)

    if heights:
        bins = min(20, max(5, len(heights) // 3))
        ax.hist(heights, bins=bins, color=_ACCENT_COLORS[0], edgecolor="#0A0A0C", alpha=0.9)
        mean_height = float(np.mean(heights))
        ax.axvline(
            mean_height, color=_ACCENT_COLORS[3], linestyle="--", linewidth=1.5,
            label=f"Mean height: {mean_height:.1f} m",
        )
        ax.legend(facecolor=_FACE_COLOR, edgecolor=_GRID_COLOR, labelcolor=_TEXT_COLOR)
    else:
        ax.text(0.5, 0.5, "No towers generated", ha="center", va="center",
                 color=_TEXT_COLOR, transform=ax.transAxes)

    ax.set_title("Tower Height Distribution")
    ax.set_xlabel("Height (meters)")
    ax.set_ylabel("Number of Towers")
    fig.tight_layout()

    path = os.path.join(output_dir, filename)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def plot_zone_density(
    metrics: Dict, output_dir: str, filename: str = "zone_density.png"
) -> str:
    """
    Renders a bar chart of how many grid cells fall into each zone type,
    giving an at-a-glance measure of city density and composition.
    """
    zone_counts = metrics.get("zone_counts", {})
    labels = list(zone_counts.keys())
    values = [zone_counts[label] for label in labels]
    colors = [_ZONE_DISPLAY_COLORS.get(label, "#888888") for label in labels]

    fig, ax = plt.subplots(figsize=_FIGSIZE, dpi=_DPI)
    _apply_dark_style(fig, ax)

    bars = ax.bar(labels, values, color=colors, edgecolor="#0A0A0C")
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max(values) * 0.01 if values else 0.1,
            str(value),
            ha="center", va="bottom", color=_TEXT_COLOR, fontsize=9,
        )

    total_cells = sum(values) if values else 1
    density_pct = (zone_counts.get(ZoneType.TOWER.value, 0) / total_cells) * 100.0

    ax.set_title(f"City Zone Density  (Tower coverage: {density_pct:.1f}%)")
    ax.set_xlabel("Zone Type")
    ax.set_ylabel("Cell Count")
    fig.tight_layout()

    path = os.path.join(output_dir, filename)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def plot_polygon_counts(
    metrics: Dict, output_dir: str, filename: str = "polygon_counts.png"
) -> str:
    """
    Renders a bar chart of polygon counts broken down by geometry
    category (towers, ruins, ground), plus the overall total — useful
    for keeping an eye on scene complexity / performance budget.
    """
    polycounts = metrics.get("polycounts", {})
    category_labels = [k for k in polycounts.keys() if k != "total"]
    values = [polycounts[k] for k in category_labels]

    fig, ax = plt.subplots(figsize=_FIGSIZE, dpi=_DPI)
    _apply_dark_style(fig, ax)

    bars = ax.bar(
        category_labels, values,
        color=_ACCENT_COLORS[: len(category_labels)],
        edgecolor="#0A0A0C",
    )
    for bar, value in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + (max(values) * 0.01 if values else 0.1),
            f"{value:,}",
            ha="center", va="bottom", color=_TEXT_COLOR, fontsize=9,
        )

    total = polycounts.get("total", sum(values))
    ax.set_title(f"Polygon Count by Category  (Total: {total:,})")
    ax.set_xlabel("Geometry Category")
    ax.set_ylabel("Polygon Count")
    fig.tight_layout()

    path = os.path.join(output_dir, filename)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def plot_zone_heatmap(
    layout: CityLayout, output_dir: str, filename: str = "zone_heatmap.png"
) -> str:
    """
    Renders a 2D categorical heatmap of the city's zone grid, giving a
    top-down "map view" of where towers, ruins, plazas, and streets
    ended up.
    """
    zone_order = [ZoneType.STREET, ZoneType.RUIN, ZoneType.PLAZA, ZoneType.TOWER]
    zone_to_index = {zone: i for i, zone in enumerate(zone_order)}

    grid_indices = np.array(
        [[zone_to_index[zone] for zone in row] for row in layout.zone_grid]
    )

    cmap_colors = [_ZONE_DISPLAY_COLORS[zone.value] for zone in zone_order]
    cmap = matplotlib.colors.ListedColormap(cmap_colors)

    fig, ax = plt.subplots(figsize=(6, 6), dpi=_DPI)
    _apply_dark_style(fig, ax)
    ax.grid(False)

    im = ax.imshow(grid_indices, cmap=cmap, origin="lower", vmin=-0.5, vmax=len(zone_order) - 0.5)

    # Build a discrete legend rather than a continuous colorbar, since
    # zone types are categorical, not numeric.
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=_ZONE_DISPLAY_COLORS[zone.value])
        for zone in zone_order
    ]
    labels = [zone.value.capitalize() for zone in zone_order]
    legend = ax.legend(
        handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.08),
        ncol=len(zone_order), facecolor=_FACE_COLOR, edgecolor=_GRID_COLOR,
        labelcolor=_TEXT_COLOR, fontsize=8,
    )

    ax.set_title(f"City Zone Heatmap (seed={layout.seed})")
    ax.set_xlabel("Grid X")
    ax.set_ylabel("Grid Y")
    fig.tight_layout()

    path = os.path.join(output_dir, filename)
    fig.savefig(path, facecolor=fig.get_facecolor(), bbox_extra_artists=(legend,), bbox_inches="tight")
    plt.close(fig)
    return path


def generate_graphs(
    metrics: Dict,
    layout: Optional[CityLayout] = None,
    output_dir: str = "output",
) -> Dict[str, str]:
    """
    Generates the full suite of analytical PNG graphs for a build.

    Args:
        metrics: The metrics dict returned by mesh_builder.build_city().
        layout: The CityLayout used for the build (required for the
            zone heatmap; the other three charts work without it).
        output_dir: Directory to save PNGs into (created if missing).

    Returns:
        dict mapping chart name -> saved file path.
    """
    output_dir = _ensure_output_dir(output_dir)
    saved_paths: Dict[str, str] = {}

    saved_paths["height_distribution"] = plot_height_distribution(metrics, output_dir)
    saved_paths["zone_density"] = plot_zone_density(metrics, output_dir)
    saved_paths["polygon_counts"] = plot_polygon_counts(metrics, output_dir)

    if layout is not None:
        saved_paths["zone_heatmap"] = plot_zone_heatmap(layout, output_dir)

    return saved_paths


if __name__ == "__main__":
    # Standalone smoke test using synthetic data — runnable with plain
    # Python + matplotlib + numpy, no Blender required.
    from .city_layout import generate_layout

    fake_layout = generate_layout(width=16, height=16, block_period=4, seed=7)
    fake_metrics = {
        "heights": list(np.random.uniform(4, 60, size=40)),
        "zone_counts": fake_layout.zone_counts(),
        "polycounts": {"tower": 480, "ruin": 900, "ground": 4, "total": 1384},
    }
    paths = generate_graphs(fake_metrics, layout=fake_layout, output_dir="output")
    print("Saved:", paths)
