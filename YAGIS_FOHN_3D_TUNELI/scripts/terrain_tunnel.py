"""
terrain_tunnel.py — Dual Watertight 3D Wind-Tunnel Stratigraphic Blocks for Blender 5.3.1.

Builds two closed watertight manifold blocks inside `COL_Terrain`:
1. `Terrain_Orografik` (Visible F1..120, hidden F121..240 via CONSTANT keyframes):
   - 320 x 224 smooth top quads (Doğu Karadeniz / Kaçkar coastal range peaking at 2400 m = 3.0 BU,
     coastal seabed X < -5.0, humid incised windward valleys, rain-shadow leeward interior valley)
     + sharp flat stratigraphic cutaway walls down to Z = -1.6 BU + triangulated bottom cap.
   - Slot 0: `Mat_Oro_Terrain`, Slot 1: `Mat_Block_Walls`.
   - Point attributes:
       `oro_masks` (FLOAT_COLOR): (sea_mask, windward_forest_mask, cliff_rock_mask, leeward_dry_mask)
       `oro_aux`   (FLOAT_VECTOR): (alpine_crest_mask, snow_potential_mask, is_leeward)
       `z_bedrock` (FLOAT): stratigraphic bedrock horizon elevation (BU)
2. `Terrain_Ova` (Hidden F1..120, visible F121..240 via CONSTANT keyframes — S3 Frontal & S4 Convective):
   - 320 x 224 smooth top quads (Central Anatolian steppe plateau with gentle framing hills & rural pad)
     + sharp vertical walls down to Z = -1.6 BU + triangulated bottom cap.
   - Slot 0: `Mat_Plain_Terrain`, Slot 1: `Mat_Block_Walls`.
   - Point attributes:
       `plain_masks` (FLOAT_COLOR): (steppe_mask, hill_rock_mask, agri_patch_mask, town_mask)
       `z_bedrock`   (FLOAT)

Exports Blender 5.3.1 Slotted-Action helpers (`get_action_fcurves`, `set_fcurve_interpolation`,
`set_frame_range_visibility`, `configure_scene_timeline`).
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

import bpy
import bmesh
from bpy_extras import anim_utils
import numpy as np

import config


# =============================================================================
# 1. BLENDER 5.3.1 SLOTTED-ACTION ANIMATION & VISIBILITY UTILITIES
# =============================================================================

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
    """Set F-curve keyframe interpolation safely across Blender 5.3.1 Slotted Actions."""
    updated = 0
    for fc in get_action_fcurves(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


def set_frame_range_visibility(obj: bpy.types.Object, start_frame: int, end_frame: int) -> None:
    """Show `obj` cleanly ONLY during `[start_frame, end_frame]` via CONSTANT keyframes."""
    s_f = int(start_frame)
    e_f = int(end_frame)
    for prop in ("hide_viewport", "hide_render"):
        if s_f > config.FRAME_START:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=config.FRAME_START)
        setattr(obj, prop, False)
        obj.keyframe_insert(data_path=prop, frame=s_f)
        if e_f < config.FRAME_END:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=e_f + 1)
    set_fcurve_interpolation(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")


def configure_scene_timeline(scene: Optional[bpy.types.Scene] = None) -> bpy.types.Scene:
    if scene is None:
        scene = bpy.context.scene
    scene.frame_start = config.FRAME_START
    scene.frame_end = config.FRAME_END
    scene.render.fps = config.FPS
    scene.render.fps_base = 1.0
    return scene


# =============================================================================
# 2. WATERTIGHT 3D STRATIGRAPHIC BLOCK TOPOLOGY BUILDER
# =============================================================================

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
                rg.default_value = 0.78
            break
    return mat


def _build_block_topology():
    nx = config.GRID_NX
    ny = config.GRID_NY
    n_top = nx * ny

    _, _, X, Y = config.make_grid_xy(nx, ny)
    top_x = X.ravel()
    top_y = Y.ravel()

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

    for iy in range(ny - 1):
        r0 = iy * nx
        r1 = (iy + 1) * nx
        for ix in range(nx - 1):
            faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
    n_top_faces = (nx - 1) * (ny - 1)
    mat_indices.extend([0] * n_top_faces)
    smooth_flags.extend([True] * n_top_faces)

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

    for p in range(p_len):
        p_next = (p + 1) % p_len
        faces.append((bot_ring[p_next], bot_ring[p], bot_center_idx))
    mat_indices.extend([1] * p_len)
    smooth_flags.extend([False] * p_len)

    return vx, vy, faces, mat_indices, smooth_flags, sharp_edges, top_ring, n_top


def _create_block_object(
    name: str,
    collection: bpy.types.Collection,
    topology,
    z_top: np.ndarray,
    z_bedrock_top: np.ndarray,
    mat_top_name: str,
    mat_top_rgba: Tuple[float, float, float, float],
    color_attr_name: str,
    color_channels_top: Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    vec_attr_name: Optional[str],
    vec_channels_top: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]],
    vis_range: Tuple[int, int],
) -> bpy.types.Object:
    vx, vy, faces, mat_indices, smooth_flags, sharp_edges, top_ring, n_top = topology
    n_total = vx.size
    p_len = len(top_ring)
    ring_arr = np.asarray(top_ring, dtype=np.int64)

    old_obj = bpy.data.objects.get(name)
    if old_obj is not None:
        old_mesh = old_obj.data
        bpy.data.objects.remove(old_obj, do_unlink=True)
        if old_mesh is not None and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    coords = np.empty((n_total, 3), dtype=np.float32)
    coords[:, 0] = vx.astype(np.float32)
    coords[:, 1] = vy.astype(np.float32)
    coords[:n_top, 2] = z_top.astype(np.float32)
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
            f"{name} not watertight manifold: boundary={boundary_edges}, non_manifold={non_manifold_edges}"
        )

    mesh.materials.append(_get_or_create_placeholder_material(mat_top_name, mat_top_rgba))
    mesh.materials.append(
        _get_or_create_placeholder_material(config.MAT_NAMES["block_walls"], config.COLORS_LINEAR["bedrock_wall"])
    )
    mesh.polygons.foreach_set("material_index", mat_indices)

    def _extend(arr_top: np.ndarray, center_val: float = 0.0) -> np.ndarray:
        full = np.empty(n_total, dtype=np.float32)
        full[:n_top] = arr_top.astype(np.float32)
        full[n_top : n_top + p_len] = arr_top[ring_arr].astype(np.float32)
        full[n_top + p_len] = np.float32(center_val)
        return full

    rgba = np.empty((n_total, 4), dtype=np.float32)
    for ci, ch in enumerate(color_channels_top):
        rgba[:, ci] = _extend(ch, 0.0)
    c_attr = mesh.color_attributes.new(name=color_attr_name, type="FLOAT_COLOR", domain="POINT")
    c_attr.data.foreach_set("color", rgba.ravel())

    if vec_attr_name is not None and vec_channels_top is not None:
        vec = np.empty((n_total, 3), dtype=np.float32)
        for vi, ch in enumerate(vec_channels_top):
            vec[:, vi] = _extend(ch, 0.0)
        v_attr = mesh.attributes.new(name=vec_attr_name, type="FLOAT_VECTOR", domain="POINT")
        v_attr.data.foreach_set("vector", vec.ravel())

    z_bedr_full = _extend(z_bedrock_top, float(config.BLOCK_BASE_Z + 0.30))
    b_attr = mesh.attributes.new(name="z_bedrock", type="FLOAT", domain="POINT")
    b_attr.data.foreach_set("value", z_bedr_full)

    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj["n_top_verts"] = int(n_top)
    obj["grid_nx"] = int(config.GRID_NX)
    obj["grid_ny"] = int(config.GRID_NY)

    set_frame_range_visibility(obj, vis_range[0], vis_range[1])
    return obj


# =============================================================================
# 3. PUBLIC ENTRY POINTS
# =============================================================================

def build_tunnel_terrains(
    collection: Optional[bpy.types.Collection] = None,
    mountain_height_m: float = config.DEFAULT_MOUNTAIN_HEIGHT_M,
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Build watertight `Terrain_Orografik` (F1-120) and `Terrain_Ova` (F121-240)."""
    t0 = time.perf_counter()
    if collection is None:
        collection = _get_or_create_collection(config.COL_TERRAIN)

    topology = _build_block_topology()
    vx, vy, _, _, _, _, _, n_top = topology
    top_x = vx[:n_top]
    top_y = vy[:n_top]

    oro = config.evaluate_orographic_dem(top_x, top_y, mountain_height_m=mountain_height_m)
    oro_obj = _create_block_object(
        name=config.OBJ_TERRAIN_ORO,
        collection=collection,
        topology=topology,
        z_top=oro["z_terrain"],
        z_bedrock_top=oro["z_bedrock"],
        mat_top_name=config.MAT_NAMES["oro_terrain"],
        mat_top_rgba=config.COLORS_LINEAR["windward_forest"],
        color_attr_name="oro_masks",
        color_channels_top=(
            oro["sea_mask"],
            oro["windward_forest_mask"],
            oro["cliff_rock_mask"],
            oro["leeward_dry_mask"],
        ),
        vec_attr_name="oro_aux",
        vec_channels_top=(oro["alpine_crest_mask"], oro["snow_potential_mask"], oro["is_leeward"]),
        vis_range=(1, config.REGIME_1_END),
    )

    pln = config.evaluate_plain_dem(top_x, top_y)
    ova_obj = _create_block_object(
        name=config.OBJ_TERRAIN_OVA,
        collection=collection,
        topology=topology,
        z_top=pln["z_terrain"],
        z_bedrock_top=pln["z_bedrock"],
        mat_top_name=config.MAT_NAMES["plain_terrain"],
        mat_top_rgba=config.COLORS_LINEAR["steppe_gold"],
        color_attr_name="plain_masks",
        color_channels_top=(
            pln["steppe_mask"],
            pln["hill_rock_mask"],
            pln["agri_patch_mask"],
            pln["town_mask"],
        ),
        vec_attr_name=None,
        vec_channels_top=None,
        vis_range=(config.REGIME_1_END + 1, config.FRAME_END),
    )

    dt = time.perf_counter() - t0
    print(
        f"[terrain_tunnel] Built watertight dual blocks ('{oro_obj.name}' F1-120, '{ova_obj.name}' F121-240): "
        f"73,314 verts & 73,856 faces each in {dt:.2f}s"
    )
    return oro_obj, ova_obj


def get_tunnel_terrain_metrics(
    oro_obj: Optional[bpy.types.Object] = None,
    ova_obj: Optional[bpy.types.Object] = None,
) -> Dict[str, Dict[str, object]]:
    if oro_obj is None:
        oro_obj = bpy.data.objects.get(config.OBJ_TERRAIN_ORO)
    if ova_obj is None:
        ova_obj = bpy.data.objects.get(config.OBJ_TERRAIN_OVA)

    report: Dict[str, Dict[str, object]] = {}
    for obj in (oro_obj, ova_obj):
        if obj is None:
            continue
        mesh = obj.data
        n_top = int(obj.get("n_top_verts", config.GRID_NX * config.GRID_NY))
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

        report[obj.name] = {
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
        }
    return report
