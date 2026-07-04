"""
city_layout.py
================
Pure Python / NumPy module that computes the abstract 2D layout of a
sci-fi city block: which grid cells are streets, towers, ruins, or
plazas, plus a matching height field for tower cells.

This module has ZERO dependency on `bpy`. It can be imported and unit
tested with a plain Python interpreter (as long as numpy is installed),
independent of Blender. `mesh_builder.py` is the only module allowed to
translate this data into 3D geometry.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Tuple

import numpy as np


class ZoneType(Enum):
    """Enumerates every possible zoning classification for a grid cell."""

    STREET = "street"   # Empty traversable road cell, no vertical geometry.
    TOWER = "tower"      # Tall sci-fi tower / skyscraper footprint.
    RUIN = "ruin"        # Low-poly rubble / collapsed structure scatter.
    PLAZA = "plaza"      # Deliberately empty open space (parks, squares).


@dataclass
class CityLayout:
    """
    Container for a fully computed city layout.

    Attributes:
        width: Number of cells along the X axis.
        height: Number of cells along the Y axis.
        zone_grid: 2D list[List[ZoneType]] of shape (height, width).
        height_grid: 2D numpy array (float) of shape (height, width),
            giving the intended world-space height of any geometry that
            should be built at that cell (0.0 for streets/plazas).
        seed: The RNG seed used to produce this layout (for reproducibility).
        cell_size: World-space size, in meters, of one grid cell.
    """

    width: int
    height: int
    zone_grid: List[List[ZoneType]]
    height_grid: np.ndarray
    seed: int
    cell_size: float = 4.0

    def zone_counts(self) -> Dict[str, int]:
        """Returns a dict mapping zone name -> number of cells with that zone."""
        counts: Dict[str, int] = {zone.value: 0 for zone in ZoneType}
        for row in self.zone_grid:
            for zone in row:
                counts[zone.value] += 1
        return counts

    def iter_cells(self):
        """Yields (row_index, col_index, ZoneType, height) for every cell."""
        for r in range(self.height):
            for c in range(self.width):
                yield r, c, self.zone_grid[r][c], float(self.height_grid[r, c])


def _radial_density(row: int, col: int, width: int, height: int) -> float:
    """
    Computes a normalized [0, 1] density value for a cell based on its
    distance from the grid's center. 1.0 = at the very center (highest
    density, most likely to host a tall tower). 0.0 = at the furthest
    corner (lowest density, most likely to be a ruin).
    """
    center_r, center_c = (height - 1) / 2.0, (width - 1) / 2.0
    max_dist = math.hypot(center_r, center_c) or 1.0
    dist = math.hypot(row - center_r, col - center_c)
    density = 1.0 - (dist / max_dist)
    return max(0.0, min(1.0, density))


def _is_street_cell(row: int, col: int, block_period: int) -> bool:
    """
    Determines whether a given cell falls on the regular street grid.
    Every `block_period`-th row or column is carved out as a street,
    forming a lattice of rectangular city blocks.
    """
    if block_period <= 0:
        return False
    return (row % block_period == 0) or (col % block_period == 0)


def _sample_zone(
    density: float,
    rng: random.Random,
    plaza_chance: float = 0.06,
) -> ZoneType:
    """
    Given a density value in [0, 1] (higher = more "downtown core"),
    stochastically picks a zone type for a non-street cell.

    High density strongly favors TOWER, low density strongly favors RUIN,
    and a small constant chance anywhere yields an open PLAZA to break
    up the skyline and give the city some breathing room.
    """
    # Small, constant chance of a plaza regardless of density.
    if rng.random() < plaza_chance:
        return ZoneType.PLAZA

    # Add a little noise to the density so the boundary between
    # "downtown" and "ruins" is organic rather than a perfect circle.
    noisy_density = density + rng.uniform(-0.18, 0.18)
    noisy_density = max(0.0, min(1.0, noisy_density))

    # Probabilistic threshold: roll against the noisy density.
    roll = rng.random()
    if roll < noisy_density:
        return ZoneType.TOWER
    return ZoneType.RUIN


def _sample_tower_height(
    density: float,
    rng: random.Random,
    min_height: float,
    max_height: float,
) -> float:
    """
    Samples a tower height biased toward `max_height` for high-density
    (downtown-core) cells and toward `min_height` for low-density cells.
    Uses a triangular distribution so heights cluster around the
    density-implied midpoint rather than being uniformly random.
    """
    implied_mid = min_height + (max_height - min_height) * density
    low = max(min_height, implied_mid - (max_height - min_height) * 0.25)
    high = min(max_height, implied_mid + (max_height - min_height) * 0.25)
    if low >= high:
        return implied_mid
    return rng.triangular(low, high, implied_mid)


def _sample_ruin_height(rng: random.Random, base_rubble_height: float = 1.5) -> float:
    """Samples a small rubble height for ruin cells (short, uneven debris)."""
    return max(0.2, rng.uniform(base_rubble_height * 0.3, base_rubble_height))


def generate_layout(
    width: int = 20,
    height: int = 20,
    block_period: int = 5,
    seed: int = 42,
    cell_size: float = 4.0,
    min_tower_height: float = 4.0,
    max_tower_height: float = 60.0,
    plaza_chance: float = 0.06,
) -> CityLayout:
    """
    Generates a complete, reproducible CityLayout.

    Args:
        width: Grid cells along X.
        height: Grid cells along Y.
        block_period: Spacing (in cells) between street rows/columns.
        seed: RNG seed. Same seed + same params -> identical layout.
        cell_size: World-space size of one cell, in meters.
        min_tower_height / max_tower_height: Bounds for sampled tower heights.
        plaza_chance: Base probability any non-street cell becomes a plaza.

    Returns:
        A fully populated CityLayout instance.
    """
    rng = random.Random(seed)

    zone_grid: List[List[ZoneType]] = [
        [ZoneType.STREET for _ in range(width)] for _ in range(height)
    ]
    height_grid = np.zeros((height, width), dtype=np.float64)

    for r in range(height):
        for c in range(width):
            if _is_street_cell(r, c, block_period):
                zone_grid[r][c] = ZoneType.STREET
                height_grid[r, c] = 0.0
                continue

            density = _radial_density(r, c, width, height)
            zone = _sample_zone(density, rng, plaza_chance=plaza_chance)
            zone_grid[r][c] = zone

            if zone is ZoneType.TOWER:
                height_grid[r, c] = _sample_tower_height(
                    density, rng, min_tower_height, max_tower_height
                )
            elif zone is ZoneType.RUIN:
                height_grid[r, c] = _sample_ruin_height(rng)
            else:
                height_grid[r, c] = 0.0

    return CityLayout(
        width=width,
        height=height,
        zone_grid=zone_grid,
        height_grid=height_grid,
        seed=seed,
        cell_size=cell_size,
    )


if __name__ == "__main__":
    # Quick standalone smoke test — runnable with plain Python + numpy,
    # no Blender required. Prints a text-art rendering of the layout.
    layout = generate_layout(width=16, height=16, block_period=4, seed=7)
    symbols = {
        ZoneType.STREET: ".",
        ZoneType.TOWER: "#",
        ZoneType.RUIN: "x",
        ZoneType.PLAZA: "o",
    }
    for row in layout.zone_grid:
        print("".join(symbols[z] for z in row))
    print("Zone counts:", layout.zone_counts())
