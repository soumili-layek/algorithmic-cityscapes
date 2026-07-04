"""
src package
============
Groups the three core modules of Algorithmic Cityscapes:

- city_layout:     pure Python/NumPy zoning + layout math (no bpy).
- mesh_builder:     bpy-only 3D geometry generation.
- metrics_grapher:  matplotlib-only analytics/plotting (no bpy).

Kept as a real package (rather than three standalone scripts) so the
modules can use clean relative imports between each other while still
being independently importable/testable.
"""
