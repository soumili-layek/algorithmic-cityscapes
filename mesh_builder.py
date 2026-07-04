"""
mesh_builder.py
================
The ONLY module in this project allowed to import `bpy`. It consumes a
`CityLayout` (produced by `city_layout.py`, which knows nothing about
Blender) and turns it into real 3D geometry: sci-fi towers, scattered
ruin debris, a ground plane, and basic materials.

This module intentionally contains no `matplotlib` import and no
zoning/math logic — it only reads the layout it is given and builds
what it's told to build. It returns a plain-data metrics dictionary so
`metrics_grapher.py` can chart the results without ever touching `bpy`.
"""

from __future__ import annotations

import random
from typing import Dict, List

import bpy

from .city_layout import CityLayout, ZoneType

# Blender collection name used to group everything this script creates,
# making manual cleanup / re-runs easy and non-destructive to unrelated data.
CITY_COLLECTION_NAME = "AlgorithmicCityscape"


# ---------------------------------------------------------------------------
# Scene management
# ---------------------------------------------------------------------------

def clear_scene(remove_orphans: bool = True) -> None:
    """
    Safely clears the current Blender scene of all objects (including the
    default cube/camera/light) and, optionally, purges orphaned mesh/
    material/light data left behind so repeated runs don't bloat the
    .blend file with unused data-blocks.

    This does NOT touch Blender preferences, workspaces, or add-ons —
    only scene contents.
    """
    # Deselect everything first to avoid surprises from operators that
    # act on the current selection.
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    if remove_orphans:
        # Purge orphaned data-blocks of every type we might create below.
        for mesh in list(bpy.data.meshes):
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        for mat in list(bpy.data.materials):
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        for light in list(bpy.data.lights):
            if light.users == 0:
                bpy.data.lights.remove(light)

    # Remove a stale city collection if one exists from a previous run,
    # then create a fresh one to hold everything we're about to build.
    if CITY_COLLECTION_NAME in bpy.data.collections:
        stale = bpy.data.collections[CITY_COLLECTION_NAME]
        bpy.data.collections.remove(stale)

    city_collection = bpy.data.collections.new(CITY_COLLECTION_NAME)
    bpy.context.scene.collection.children.link(city_collection)


def _get_city_collection() -> "bpy.types.Collection":
    """Fetches the collection created in clear_scene(), creating it if missing."""
    if CITY_COLLECTION_NAME not in bpy.data.collections:
        bpy.data.collections.new(CITY_COLLECTION_NAME)
        bpy.context.scene.collection.children.link(
            bpy.data.collections[CITY_COLLECTION_NAME]
        )
    return bpy.data.collections[CITY_COLLECTION_NAME]


def _link_only_to_city_collection(obj: "bpy.types.Object") -> None:
    """
    Moves a newly created object out of whatever collection the active
    `bpy.ops` call auto-linked it to, and into our dedicated city
    collection, keeping the outliner tidy.
    """
    city_collection = _get_city_collection()
    for coll in list(obj.users_collection):
        coll.objects.unlink(obj)
    city_collection.objects.link(obj)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def _make_emissive_material(name: str, base_color, emission_strength: float = 2.0):
    """Creates a simple emissive/metallic sci-fi material using Principled BSDF."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.25
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*base_color, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _make_rubble_material(name: str = "RuinRubble"):
    """Creates a rough, desaturated material for ruin/debris scatter meshes."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.25, 0.23, 0.21, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.05
        bsdf.inputs["Roughness"].default_value = 0.95
    return mat


def _make_ground_material(name: str = "GroundPlate"):
    """Creates a neutral dark material for the ground plane / streets."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.3
        bsdf.inputs["Roughness"].default_value = 0.6
    return mat


# A small rotating palette of sci-fi neon accent colors for tower variety.
_TOWER_PALETTE = [
    (0.10, 0.55, 0.95),  # electric blue
    (0.10, 0.90, 0.75),  # cyan-teal
    (0.65, 0.15, 0.85),  # violet
    (0.95, 0.35, 0.15),  # warning orange
    (0.15, 0.95, 0.35),  # toxic green
]


# ---------------------------------------------------------------------------
# Geometry builders
# ---------------------------------------------------------------------------

def _build_tower(
    world_x: float,
    world_y: float,
    cell_size: float,
    tower_height: float,
    material,
) -> "bpy.types.Object":
    """
    Extrudes a single sci-fi tower: a scaled cube primitive, footprint
    slightly inset from the full cell to leave a visible street gap.
    """
    footprint = cell_size * 0.8
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(world_x, world_y, tower_height / 2.0),
    )
    tower = bpy.context.active_object
    tower.name = f"Tower_{world_x:.1f}_{world_y:.1f}"
    tower.scale = (footprint / 2.0, footprint / 2.0, tower_height / 2.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    if tower.data.materials:
        tower.data.materials[0] = material
    else:
        tower.data.materials.append(material)

    _link_only_to_city_collection(tower)
    return tower


def _build_ruin_scatter(
    world_x: float,
    world_y: float,
    cell_size: float,
    base_height: float,
    material,
    rng: random.Random,
    debris_count: int = 5,
) -> List["bpy.types.Object"]:
    """
    Scatters several small, randomly rotated/scaled debris cubes within
    a cell footprint to represent a collapsed/ruined structure, rather
    than a single clean primitive.
    """
    debris_objects: List["bpy.types.Object"] = []
    half_extent = (cell_size * 0.8) / 2.0

    for i in range(debris_count):
        offset_x = rng.uniform(-half_extent, half_extent) * 0.7
        offset_y = rng.uniform(-half_extent, half_extent) * 0.7
        piece_height = max(0.15, base_height * rng.uniform(0.3, 1.0))
        piece_footprint = rng.uniform(0.5, 1.4)

        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(world_x + offset_x, world_y + offset_y, piece_height / 2.0),
        )
        debris = bpy.context.active_object
        debris.name = f"Ruin_{world_x:.1f}_{world_y:.1f}_{i}"
        debris.scale = (piece_footprint / 2.0, piece_footprint / 2.0, piece_height / 2.0)
        debris.rotation_euler = (
            rng.uniform(-0.35, 0.35),
            rng.uniform(-0.35, 0.35),
            rng.uniform(0, 6.28318),
        )
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        if debris.data.materials:
            debris.data.materials[0] = material
        else:
            debris.data.materials.append(material)

        _link_only_to_city_collection(debris)
        debris_objects.append(debris)

    return debris_objects


def _build_ground_plane(width: int, height: int, cell_size: float, material) -> "bpy.types.Object":
    """Builds a single ground plane sized to cover the entire grid footprint."""
    plane_w = width * cell_size
    plane_h = height * cell_size
    center_x = ((width - 1) * cell_size) / 2.0
    center_y = ((height - 1) * cell_size) / 2.0

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(center_x, center_y, 0.0))
    ground = bpy.context.active_object
    ground.name = "GroundPlane"
    ground.scale = (plane_w / 2.0, plane_h / 2.0, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    if ground.data.materials:
        ground.data.materials[0] = material
    else:
        ground.data.materials.append(material)

    _link_only_to_city_collection(ground)
    return ground


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_city(layout: CityLayout, debris_per_ruin: int = 5) -> Dict:
    """
    Builds the full 3D city from a CityLayout and returns a metrics
    dictionary describing what was built.

    Args:
        layout: A CityLayout produced by city_layout.generate_layout().
        debris_per_ruin: Number of scattered debris meshes per ruin cell.

    Returns:
        dict with keys:
            "heights": list[float] of every tower's height.
            "zone_counts": dict[str, int] cell counts per zone type.
            "polycounts": dict[str, int] polygon counts per category
                          ("tower", "ruin", "ground", "total").
            "grid_size": (width, height) tuple.
    """
    rng = random.Random(layout.seed)

    tower_material_cache = {}
    rubble_material = _make_rubble_material()
    ground_material = _make_ground_material()

    heights: List[float] = []
    polycount_tower = 0
    polycount_ruin = 0
    polycount_ground = 0

    for r, c, zone, cell_height in layout.iter_cells():
        world_x = c * layout.cell_size
        world_y = r * layout.cell_size

        if zone is ZoneType.TOWER:
            palette_index = (r * layout.width + c) % len(_TOWER_PALETTE)
            if palette_index not in tower_material_cache:
                tower_material_cache[palette_index] = _make_emissive_material(
                    f"TowerMat_{palette_index}", _TOWER_PALETTE[palette_index]
                )
            tower = _build_tower(
                world_x, world_y, layout.cell_size, cell_height,
                tower_material_cache[palette_index],
            )
            heights.append(cell_height)
            polycount_tower += len(tower.data.polygons)

        elif zone is ZoneType.RUIN:
            debris_objects = _build_ruin_scatter(
                world_x, world_y, layout.cell_size, cell_height,
                rubble_material, rng, debris_count=debris_per_ruin,
            )
            for debris in debris_objects:
                polycount_ruin += len(debris.data.polygons)

        # STREET and PLAZA cells intentionally receive no vertical geometry.

    ground = _build_ground_plane(layout.width, layout.height, layout.cell_size, ground_material)
    polycount_ground += len(ground.data.polygons)

    total_polycount = polycount_tower + polycount_ruin + polycount_ground

    metrics = {
        "heights": heights,
        "zone_counts": layout.zone_counts(),
        "polycounts": {
            "tower": polycount_tower,
            "ruin": polycount_ruin,
            "ground": polycount_ground,
            "total": total_polycount,
        },
        "grid_size": (layout.width, layout.height),
    }
    return metrics
