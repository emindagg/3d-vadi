"""
terrain_basin.py — Watertight 3D Stratigraphic Tectonic Bowl-Valley Block Diagram.

Builds `Terrain_Basin` inside `COL_Terrain` for Blender 5.3.1:
- Top surface: 320 x 224 quad grid (321 x 225 = 72,225 smooth quads) depicting a 10 km x 7 km
  tectonic bowl valley with alpine mountain ridges, winter snow peaks, radial dendritic katabatic
  gullies, talus/alluvial aprons, a sheltered +X wind pass saddle, and a flat urban/industrial floor.
- Closed watertight stratigraphic block walls down to Z = -1.6 BU + triangulated bottom cap
  (73,314 verts, 73,856 faces, 0 boundary edges, 0 non-manifold edges, 2,180 native sharp edges).
- Material slots:
    Slot 0: `Mat_Basin_Terrain` (top surface)
    Slot 1: `Mat_Basin_Walls`   (4 vertical cutaway walls + bottom cap)
- Point-domain vertex attributes for photorealistic Blender 5.3.1 shaders (`materials.py`):
    - `basin_masks` (FLOAT_COLOR): (rock_slope, snow, forest, urban_floor)
    - `basin_aux`   (FLOAT_VECTOR): (gully, scree, basin_depth)
    - `z_bedrock`   (FLOAT): exact stratigraphic bedrock/alluvium horizon elevation (BU)
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

import bpy
import bmesh
from bpy_extras import anim_utils
import numpy as np

import config


def get_action_fcurves(anim_data: Optional[bpy.types.AnimData]):
    """Blender 5.3.1 Slotted-Action-safe F-curve accessor."""
    if anim_data is None or anim_data.action is None:
        return []
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None:
            return cb.fcurves
    return getattr(anim_data.action, "fcurves", [])


def set_fcurve_interpolation(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> int:
    """Set F-curve keyframe interpolation safely in Blender 5.3.1 Slotted Actions."""
    updated = 0
    for fc in get_action_fcurves(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


def configure_scene_timeline(scene: Optional[bpy.types.Scene] = None) -> bpy.types.Scene:
    """Configure scene timeline to 240 frames @ 24 FPS."""
    if scene is None:
        scene = bpy.context.scene
    scene.frame_start = config.FRAME_START
    scene.frame_end = config.FRAME_END
    scene.render.fps = config.FPS
    scene.render.fps_base = 1.0
    return scene


def _get_or_create_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _get_or_create_placeholder_material(name: str, rgba: Tuple[float, float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bc = node.inputs.get("Base Color")
            if bc is not None:
                bc.default_value = rgba
            rg = node.inputs.get("Roughness")
            if rg is not None:
                rg.default_value = 0.80
            break
    return mat


def _build_basin_block_topology() -> Tuple[
    np.ndarray,
    np.ndarray,
    List[Tuple[int, ...]],
    List[int],
    List[bool],
    List[Tuple[int, int]],
    List[int],
    int,
]:
    """Build exact closed watertight manifold topology for the 320x224 bowl-valley block."""
    nx = config.GRID_NX
    ny = config.GRID_NY
    n_top = nx * ny

    _, _, X, Y = config.make_basin_grid_xy(nx, ny)
    top_x = X.ravel()
    top_y = Y.ravel()

    # CCW top perimeter ring (viewed from +Z)
    top_ring: List[int] = []
    for ix in range(nx - 1):
        top_ring.append(0 * nx + ix)
    for iy in range(ny - 1):
        top_ring.append(iy * nx + (nx - 1))
    for ix in range(nx - 1, 0, -1):
        top_ring.append((ny - 1) * nx + ix)
    for iy in range(ny - 1, 0, -1):
        top_ring.append(iy * nx + 0)

    p_len = len(top_ring)
    corner_positions = {0, nx - 1, (nx - 1) + (ny - 1), 2 * (nx - 1) + (ny - 1)}

    bot_ring = [n_top + p for p in range(p_len)]
    bot_center_idx = n_top + p_len
    n_total = n_top + p_len + 1

    vx = np.empty(n_total, dtype=np.float64)
    vy = np.empty(n_total, dtype=np.float64)
    vx[:n_top] = top_x
    vy[:n_top] = top_y
    ring_arr = np.asarray(top_ring, dtype=np.int64)
    vx[n_top : n_top + p_len] = top_x[ring_arr]
    vy[n_top : n_top + p_len] = top_y[ring_arr]
    vx[bot_center_idx] = 0.0
    vy[bot_center_idx] = 0.0

    faces: List[Tuple[int, ...]] = []
    mat_indices: List[int] = []
    smooth_flags: List[bool] = []

    # 1. Top terrain surface quads (Slot 0, smooth)
    for iy in range(ny - 1):
        r0 = iy * nx
        r1 = (iy + 1) * nx
        for ix in range(nx - 1):
            faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
    n_top_faces = (nx - 1) * (ny - 1)
    mat_indices.extend([0] * n_top_faces)
    smooth_flags.extend([True] * n_top_faces)

    # 2. Vertical stratigraphic cutaway walls (Slot 1, flat, sharp perimeter/corner edges)
    sharp_edges: List[Tuple[int, int]] = []
    for p in range(p_len):
        p_next = (p + 1) % p_len
        t0, t1 = top_ring[p], top_ring[p_next]
        b0, b1 = bot_ring[p], bot_ring[p_next]
        faces.append((t0, b0, b1, t1))
        sharp_edges.append((t0, t1))
        sharp_edges.append((b0, b1))
        if p in corner_positions:
            sharp_edges.append((t0, b0))
    mat_indices.extend([1] * p_len)
    smooth_flags.extend([False] * p_len)

    # 3. Closed bottom cap triangles (Slot 1, flat)
    for p in range(p_len):
        p_next = (p + 1) % p_len
        faces.append((bot_ring[p_next], bot_ring[p], bot_center_idx))
    mat_indices.extend([1] * p_len)
    smooth_flags.extend([False] * p_len)

    return vx, vy, faces, mat_indices, smooth_flags, sharp_edges, top_ring, n_top


def build_basin_terrain(
    collection: Optional[bpy.types.Collection] = None,
    name: str = config.OBJ_TERRAIN,
) -> bpy.types.Object:
    """Create watertight 3D stratigraphic bowl-valley block `Terrain_Basin` with DEM attributes."""
    t0 = time.perf_counter()

    if collection is None:
        collection = _get_or_create_collection(config.COL_TERRAIN)

    old_obj = bpy.data.objects.get(name)
    if old_obj is not None:
        old_mesh = old_obj.data
        bpy.data.objects.remove(old_obj, do_unlink=True)
        if old_mesh is not None and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    vx, vy, faces, mat_indices, smooth_flags, sharp_edges, top_ring, n_top = _build_basin_block_topology()
    n_total = vx.size
    p_len = len(top_ring)
    ring_arr = np.asarray(top_ring, dtype=np.int64)

    # Evaluate physical bowl-valley DEM on top grid vertices
    dem = config.evaluate_basin_dem(vx[:n_top], vy[:n_top])

    coords = np.empty((n_total, 3), dtype=np.float32)
    coords[:, 0] = vx.astype(np.float32)
    coords[:, 1] = vy.astype(np.float32)
    coords[:n_top, 2] = dem["z_terrain"].astype(np.float32)
    coords[n_top:, 2] = np.float32(config.BLOCK_BASE_Z)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(coords.tolist(), [], faces)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    for f, m_idx, is_smooth in zip(bm.faces, mat_indices, smooth_flags):
        f.material_index = m_idx
        f.smooth = is_smooth

    sharp_lookup = {(a, b) if a < b else (b, a) for a, b in sharp_edges}
    for e in bm.edges:
        i0, i1 = e.verts[0].index, e.verts[1].index
        if ((i0, i1) if i0 < i1 else (i1, i0)) in sharp_lookup:
            e.smooth = False

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Normalized top-down UVMap
    uv_layer = bm.loops.layers.uv.new("UVMap")
    inv_lx = 1.0 / config.DOMAIN_LENGTH_X
    inv_ly = 1.0 / config.DOMAIN_WIDTH_Y
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.x - config.X_MIN) * inv_lx, (co.y - config.Y_MIN) * inv_ly)

    boundary_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold_edges = sum(1 for e in bm.edges if len(e.link_faces) > 2)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    if boundary_edges != 0 or non_manifold_edges != 0:
        raise RuntimeError(
            f"{name} is not watertight manifold: boundary={boundary_edges}, non_manifold={non_manifold_edges}"
        )

    # Attach material slots WITHOUT calling materials.clear() and enforce polygon material_index
    mat_terrain = _get_or_create_placeholder_material(
        config.MAT_NAMES["terrain"], config.COLORS_LINEAR["conifer_forest"]
    )
    mat_walls = _get_or_create_placeholder_material(
        config.MAT_NAMES["walls"], config.COLORS_LINEAR["bedrock_wall"]
    )
    mesh.materials.append(mat_terrain)
    mesh.materials.append(mat_walls)
    mesh.polygons.foreach_set("material_index", mat_indices)

    # Write point-domain vertex attributes for Mat_Basin_Terrain & Mat_Basin_Walls
    def _extend_to_block(arr_top: np.ndarray, bot_center_val: float) -> np.ndarray:
        full = np.empty(n_total, dtype=np.float32)
        full[:n_top] = arr_top.astype(np.float32)
        full[n_top : n_top + p_len] = arr_top[ring_arr].astype(np.float32)
        full[n_top + p_len] = np.float32(bot_center_val)
        return full

    # 1. basin_masks (FLOAT_COLOR): R=rock_slope, G=snow, B=forest, A=urban_floor
    masks_rgba = np.empty((n_total, 4), dtype=np.float32)
    masks_rgba[:, 0] = _extend_to_block(dem["rock_slope_mask"], 0.0)
    masks_rgba[:, 1] = _extend_to_block(dem["snow_mask"], 0.0)
    masks_rgba[:, 2] = _extend_to_block(dem["forest_mask"], 0.0)
    masks_rgba[:, 3] = _extend_to_block(dem["urban_floor_mask"], 0.0)
    attr_masks = mesh.color_attributes.new(name="basin_masks", type="FLOAT_COLOR", domain="POINT")
    attr_masks.data.foreach_set("color", masks_rgba.ravel())

    # 2. basin_aux (FLOAT_VECTOR): X=gully, Y=scree, Z=basin_depth
    aux_vec = np.empty((n_total, 3), dtype=np.float32)
    aux_vec[:, 0] = _extend_to_block(dem["gully_mask"], 0.0)
    aux_vec[:, 1] = _extend_to_block(dem["scree_mask"], 0.0)
    aux_vec[:, 2] = _extend_to_block(dem["basin_depth_mask"], 0.0)
    attr_aux = mesh.attributes.new(name="basin_aux", type="FLOAT_VECTOR", domain="POINT")
    attr_aux.data.foreach_set("vector", aux_vec.ravel())

    # 3. z_bedrock (FLOAT): exact bedrock elevation (constant vertically on cutaway walls!)
    z_bedr_full = _extend_to_block(dem["z_bedrock"], float(config.BASIN_FLOOR_Z - 0.58))
    attr_bedr = mesh.attributes.new(name="z_bedrock", type="FLOAT", domain="POINT")
    attr_bedr.data.foreach_set("value", z_bedr_full)

    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj["n_top_verts"] = int(n_top)
    obj["grid_nx"] = int(config.GRID_NX)
    obj["grid_ny"] = int(config.GRID_NY)

    elapsed = time.perf_counter() - t0
    print(
        f"[terrain_basin] Built watertight '{name}': {len(mesh.vertices)} verts, "
        f"{len(mesh.polygons)} faces (71680 smooth top + 2176 flat walls/cap), "
        f"Z=[{dem['z_terrain'].min():+.3f}, {dem['z_terrain'].max():+.3f}] BU in {elapsed:.2f}s"
    )
    return obj


def get_basin_metrics(terrain_obj: bpy.types.Object) -> Dict[str, object]:
    """Return topological & elevation verification metrics for `Terrain_Basin`."""
    mesh = terrain_obj.data
    n_top = int(terrain_obj.get("n_top_verts", config.GRID_NX * config.GRID_NY))
    co_buf = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co_buf)
    top_z = co_buf.reshape(-1, 3)[:n_top, 2]

    m_idx = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("material_index", m_idx)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_man = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    sharp = sum(1 for e in bm.edges if not e.smooth)
    bm.free()

    return {
        "name": terrain_obj.name,
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "slot0_faces": int(np.sum(m_idx == 0)),
        "slot1_faces": int(np.sum(m_idx == 1)),
        "boundary_edges": boundary,
        "non_manifold_edges": non_man,
        "sharp_edges": sharp,
        "attributes": [a.name for a in mesh.attributes],
        "z_min_bu": round(float(np.min(top_z)), 4),
        "z_max_bu": round(float(np.max(top_z)), 4),
        "z_min_m": round(float(np.min(top_z) * config.METERS_PER_BU_Z), 1),
        "z_max_m": round(float(np.max(top_z) * config.METERS_PER_BU_Z), 1),
    }
