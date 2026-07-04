"""
main.py
========
Master execution script for Algorithmic Cityscapes. Designed to be
opened and run from inside Blender's **Scripting** workspace (Run Script
/ Alt+P).

Pipeline:
    1. Locate and import the `src` package (layout, mesh, metrics).
    2. Clear the default Blender scene safely.
    3. Generate an abstract city layout (pure Python/NumPy math).
    4. Build the corresponding 3D geometry with bpy.
    5. Render analytical PNG graphs describing the result.

All tunable parameters live in the CONFIGURATION block below.
"""

import importlib
import os
import sys

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------

GRID_WIDTH = 20
GRID_HEIGHT = 20
CELL_SIZE = 4.0
BLOCK_PERIOD = 5          # Every Nth row/column becomes a street.
SEED = 42                 # Change this to get a different (but reproducible) city.
MIN_TOWER_HEIGHT = 4.0
MAX_TOWER_HEIGHT = 60.0
PLAZA_CHANCE = 0.06
DEBRIS_PER_RUIN = 5

# Where analytical PNGs get saved. Relative paths are resolved against
# REPO_ROOT (see path resolution below), so "output" -> <repo>/output/.
OUTPUT_DIR_NAME = "output"


# ---------------------------------------------------------------------------
# PATH RESOLUTION
# ---------------------------------------------------------------------------
# Blender's text editor does not always populate `__file__` reliably
# (e.g. for unsaved/"in-memory" text blocks it may be missing or point
# somewhere unexpected). We try a few strategies, falling back to a
# manual override if needed.
#
# If auto-detection fails for your setup, simply hardcode REPO_ROOT to
# the absolute path of this repository on disk, e.g.:
#   REPO_ROOT = "/home/yourname/projects/algorithmic-cityscapes"

REPO_ROOT = None

try:
    # Works when main.py was opened from disk (not a brand-new unsaved
    # text block) and Blender populated __file__ for it.
    REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
except NameError:
    REPO_ROOT = None

if not REPO_ROOT or not os.path.isdir(os.path.join(REPO_ROOT, "src")):
    # Fallback: try Blender's text-block filepath API directly.
    try:
        import bpy
        text_block = bpy.data.texts.get("main.py")
        if text_block is not None and text_block.filepath:
            REPO_ROOT = os.path.dirname(os.path.abspath(bpy.path.abspath(text_block.filepath)))
    except Exception:
        pass

if not REPO_ROOT or not os.path.isdir(os.path.join(REPO_ROOT, "src")):
    # Last resort — EDIT THIS to your repository's absolute path if
    # auto-detection didn't work in your environment.
    REPO_ROOT = "/absolute/path/to/algorithmic-cityscapes"

if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

OUTPUT_DIR = os.path.join(REPO_ROOT, OUTPUT_DIR_NAME)


# ---------------------------------------------------------------------------
# IMPORTS (after path setup)
# ---------------------------------------------------------------------------

from src import city_layout, mesh_builder, metrics_grapher  # noqa: E402

# Reload modules on every run. This matters a lot inside Blender's
# Scripting workspace, where the Python process stays alive between
# "Run Script" presses — without reloading, edits to src/*.py wouldn't
# take effect until Blender was restarted.
importlib.reload(city_layout)
importlib.reload(mesh_builder)
importlib.reload(metrics_grapher)


# ---------------------------------------------------------------------------
# PIPELINE
# ---------------------------------------------------------------------------

def run() -> None:
    """Executes the full generation pipeline end-to-end."""
    print("=" * 60)
    print("Algorithmic Cityscapes — starting generation")
    print(f"Repo root:  {REPO_ROOT}")
    print(f"Output dir: {OUTPUT_DIR}")
    print("=" * 60)

    # 1. Clear the scene safely (removes default cube/camera/light, and
    #    anything left over from a previous run of this script).
    mesh_builder.clear_scene()

    # 2. Generate the abstract layout — pure math, no Blender involved.
    layout = city_layout.generate_layout(
        width=GRID_WIDTH,
        height=GRID_HEIGHT,
        block_period=BLOCK_PERIOD,
        seed=SEED,
        cell_size=CELL_SIZE,
        min_tower_height=MIN_TOWER_HEIGHT,
        max_tower_height=MAX_TOWER_HEIGHT,
        plaza_chance=PLAZA_CHANCE,
    )
    zone_counts = layout.zone_counts()
    print(f"Layout generated: {GRID_WIDTH}x{GRID_HEIGHT} grid, seed={SEED}")
    print(f"  Zone counts: {zone_counts}")

    # 3. Build the actual 3D geometry from that layout.
    metrics = mesh_builder.build_city(layout, debris_per_ruin=DEBRIS_PER_RUIN)
    print(f"City built. Tower heights sampled: {len(metrics['heights'])}")
    print(f"  Polygon counts: {metrics['polycounts']}")

    # 4. Render analytical graphs describing the build.
    saved_paths = metrics_grapher.generate_graphs(metrics, layout=layout, output_dir=OUTPUT_DIR)
    print("Graphs saved:")
    for name, path in saved_paths.items():
        print(f"  {name}: {path}")

    print("=" * 60)
    print("Done.")
    print("=" * 60)


if __name__ == "__main__":
    run()
