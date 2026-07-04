# Algorithmic Cityscapes

Procedurally generated sci-fi city blocks and ruins, built entirely inside **Blender** using the `bpy` Python API. A grid-based spatial algorithm decides zoning (towers, ruins, plazas, streets), a mesh-building module extrudes and dresses the 3D geometry, and an analytics module renders `matplotlib` graphs describing the resulting city (height distribution, zone density, polygon counts).

![status](https://img.shields.io/badge/blender-4.0%2B-orange) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green)

---

## Table of Contents

- [Overview](#overview)
- [How the Generation Works](#how-the-generation-works)
- [Repository Structure](#repository-structure)
- [Installation](#installation)
  - [Installing pip packages into Blender's Python](#installing-pip-packages-into-blenders-python)
- [Usage](#usage)
- [Configuration](#configuration)
- [Output](#output)
- [Extending the Project](#extending-the-project)
- [License](#license)

---

## Overview

**Algorithmic Cityscapes** treats a city block as a 2D grid. Each cell in the grid is classified into a zone (tower, ruin, plaza, or street) using a deterministic, seedable algorithm. That abstract layout is then handed off to a separate module that is the *only* place in the codebase that touches `bpy` — it walks the grid and extrudes actual 3D geometry: tall glass-and-metal sci-fi towers near the "core" of the district, and crumbling low-poly ruin debris scattered toward the edges. Finally, a metrics module collects statistics from the build (heights, polygon counts, zone counts) and renders them as clean PNG charts using `matplotlib`.

The project deliberately separates **layout math** from **3D geometry** from **analysis/plotting**, so each concern can be tested, tuned, or replaced independently (e.g. swap in a different zoning algorithm without touching any Blender code at all).

## How the Generation Works

1. **Grid construction** (`src/city_layout.py`)
   - A `width x height` grid is initialized with `STREET` cells.
   - A regular street network is carved out every `block_period` cells, splitting the grid into rectangular "blocks."
   - For every non-street cell, a **radial density field** is computed: cells closer to the grid center have a higher probability of being zoned as `TOWER`, while cells farther from the center trend toward `RUIN`. A `PLAZA` zone occasionally interrupts the pattern as open space.
   - Zone assignment is perturbed with seeded pseudo-random noise so results are complex and organic but fully reproducible given the same seed.
   - A parallel `height_grid` assigns each `TOWER` cell a height sampled from a distribution biased by the same radial density field (taller near the core, shorter near the edges). `RUIN` cells get a small rubble height.

2. **Mesh generation** (`src/mesh_builder.py`)
   - Clears the default Blender scene safely (camera/light/cube), including orphan mesh/material data.
   - Iterates the layout grid cell-by-cell:
     - `TOWER` → extrudes a scaled cube primitive to the sampled height, applies a procedural emissive sci-fi material.
     - `RUIN` → scatters several small, randomly rotated/scaled debris meshes across the cell footprint, applies a rough "rubble" material.
     - `PLAZA` / `STREET` → left clear, contributing to a ground plane.
   - A single ground plane is generated under the whole grid.
   - Returns a metrics dictionary (heights, per-zone polygon counts, zone counts) — no `matplotlib` import ever appears in this module.

3. **Analytics** (`src/metrics_grapher.py`)
   - Consumes the metrics dictionary and the layout grid (no `bpy` import here at all).
   - Produces and saves PNGs to `output/`:
     - `height_distribution.png` — histogram of tower heights.
     - `zone_density.png` — bar chart of cell counts per zone type.
     - `polygon_counts.png` — bar chart of polygon counts per zone category.
     - `zone_heatmap.png` — a 2D categorical heatmap of the city grid layout.

4. **Orchestration** (`main.py`)
   - Meant to be pasted into (or run via "Run Script" from) Blender's **Scripting** workspace.
   - Wires the three modules together: clear scene → generate layout → build meshes → generate graphs.

## Repository Structure

```
algorithmic-cityscapes/
├── README.md
├── requirements.txt
├── .gitignore
├── main.py
└── src/
    ├── city_layout.py       # Pure Python/NumPy grid + zoning algorithm (no bpy)
    ├── mesh_builder.py      # bpy-only module: geometry, materials, scattering
    └── metrics_grapher.py   # matplotlib-only module: analytics + PNG export
```

## Installation

You need two things:

1. **Blender 4.0+** — [download here](https://www.blender.org/download/).
2. **`numpy` and `matplotlib` installed into Blender's bundled Python interpreter.** Blender ships its own Python; your system `pip install` will *not* be visible to it.

### Installing pip packages into Blender's Python

Blender bundles its own Python interpreter, separate from your system Python. You must install packages directly into it.

**Option A — via Blender's Python executable (recommended)**

Find Blender's bundled `python.exe` / `python3.1x` binary, then run pip through it directly.

```bash
# Linux example (adjust the version folder to match your Blender install)
/path/to/blender/4.2/python/bin/python3.11 -m ensurepip
/path/to/blender/4.2/python/bin/python3.11 -m pip install -r requirements.txt

# macOS example
/Applications/Blender.app/Contents/Resources/4.2/python/bin/python3.11 -m ensurepip
/Applications/Blender.app/Contents/Resources/4.2/python/bin/python3.11 -m pip install -r requirements.txt

# Windows example (PowerShell)
& "C:\Program Files\Blender Foundation\Blender 4.2\4.2\python\bin\python.exe" -m ensurepip
& "C:\Program Files\Blender Foundation\Blender 4.2\4.2\python\bin\python.exe" -m pip install -r requirements.txt
```

To find the exact path on your machine, run this inside Blender's **Python Console** (Scripting workspace):

```python
import sys
print(sys.exec_prefix)
```

**Option B — from within Blender's Python Console**

```python
import subprocess
import sys

python_exe = sys.executable
subprocess.call([python_exe, "-m", "ensurepip"])
subprocess.call([python_exe, "-m", "pip", "install", "numpy", "matplotlib"])
```

Restart Blender after installation so the interpreter picks up the new packages.

> **Note:** `bpy` itself is only importable *from inside* Blender's own Python — it cannot be `pip install`ed for a standalone script. `city_layout.py` and `metrics_grapher.py` are written to have zero `bpy` dependency, so they *can* be unit-tested outside Blender with a plain Python interpreter that has `numpy`/`matplotlib` installed. Only `mesh_builder.py` requires being run inside Blender.

## Usage

1. Clone or download this repository somewhere on disk.
2. Open Blender and switch to the **Scripting** workspace.
3. Open `main.py` in Blender's text editor (Open → navigate to the repo).
4. Confirm the `REPO_SRC_PATH` at the top of `main.py` is correct (see comments in the file — Blender's text editor does not always populate `__file__` reliably, so the path may need to be set manually the first time).
5. Press **Run Script** (▶) or `Alt+P`.
6. Watch the 3D viewport populate with towers, ruin debris, and streets.
7. Check the `output/` folder (created next to the repo, or at the path you configured) for the generated PNG analytics.

## Configuration

All tunable parameters live at the top of `main.py`:

| Parameter          | Description                                         | Default |
|---------------------|------------------------------------------------------|---------|
| `GRID_WIDTH`        | Number of cells across (X axis)                     | `20`    |
| `GRID_HEIGHT`       | Number of cells across (Y axis)                      | `20`    |
| `CELL_SIZE`         | World-space size of one grid cell (meters)           | `4.0`   |
| `BLOCK_PERIOD`      | Street spacing — every Nth row/column is a road      | `5`     |
| `SEED`              | RNG seed for reproducible layouts                    | `42`    |
| `MIN_TOWER_HEIGHT`  | Minimum tower height (meters)                        | `4.0`   |
| `MAX_TOWER_HEIGHT`  | Maximum tower height (meters)                        | `60.0`  |
| `OUTPUT_DIR`        | Where PNG graphs are saved                            | `output/` |

## Output

After running `main.py`, expect:

- A fully built city block in the active Blender scene (towers, ruin scatter, ground plane, streets left clear).
- Four PNG files in `output/`:
  - `height_distribution.png`
  - `zone_density.png`
  - `polygon_counts.png`
  - `zone_heatmap.png`

## Extending the Project

- **New zone types**: add an entry to the `ZoneType` enum in `city_layout.py`, extend the zoning probability logic, then add a matching geometry branch in `mesh_builder.py`.
- **Different noise fields**: swap the radial density function in `city_layout.py` for Perlin/Simplex noise (e.g. via the `noise` package) without touching `mesh_builder.py` or `metrics_grapher.py` at all.
- **Materials**: `mesh_builder.py` centralizes material creation in small helper functions — swap node setups there for PBR/emissive variations.
- **Batch runs**: because `city_layout.py` has no Blender dependency, you can loop over many seeds headlessly to pre-analyze layouts with `metrics_grapher.py` before ever opening Blender.

## License

MIT — see [LICENSE](LICENSE) (add one if distributing publicly).
