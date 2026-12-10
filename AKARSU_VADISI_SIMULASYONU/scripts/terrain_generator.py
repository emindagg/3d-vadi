"""
terrain_generator.py — Watertight 3D Stratigraphic Block Diagram & 33-Step Shape Key Generator.

Builds `Terrain_Block` inside `COL_Terrain`:
- Top surface: 320 x 224 quad grid (321 x 225 = 72,225 vertices) with smooth Y densification
  near the valley center to capture crisp cut-bank scarps and point-bar slopes.
- Closed watertight stratigraphic block walls down to Z = -1.8 BU + closed triangulated bottom
  face (zero boundary edges, zero non-manifold edges, outward normals via bmesh).
- Smooth shading on top terrain surface, flat shading on vertical stratigraphic walls & bottom,
  and native Blender 4.x/5.x sharp perimeter edges (`edge.smooth = False`) for museum-grade
  crisp geological diorama edges.
- Material slot 0: `Mat_Terrain` (top surface)
  Material slot 1: `Mat_Block_Walls` (4 vertical stratigraphic walls + bottom face)
- 33 sequential Shape Keys (`SK_00`..`SK_32` for u = k/32, k=0..32) populated via vectorized
  NumPy `foreach_set` to eliminate linear ghost-channel artifacts completely.
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

import bpy
import bmesh
import numpy as np

import config


def _get_or_create_collection(name: str) -> bpy.types.Collection:
    """Return existing collection `name` or create and link it to the active scene."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _get_or_create_placeholder_material(name: str, rgba: Tuple[float, float, float, float]) -> bpy.types.Material:
    """Return existing material `name` or a clean PBR placeholder (replaced/upgraded by materials.py)."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = None
    for node in nt.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is not None:
        base_in = bsdf.inputs.get("Base Color")
        if base_in is not None:
            base_in.default_value = rgba
        rough_in = bsdf.inputs.get("Roughness")
        if rough_in is not None:
            rough_in.default_value = 0.78
    return mat


def _build_block_topology() -> Tuple[
    np.ndarray,
    np.ndarray,
    List[Tuple[int, ...]],
    List[int],
    List[bool],
    List[Tuple[int, int]],
    int,
]:
    """Construct exact watertight 3D block diagram vertex layout and face topology.

    Vertex layout (total N = GRID_NX * GRID_NY + P + 1 = 72,225 + 1,088 + 1 = 73,314):
        [0 .. N_TOP - 1]          : Top terrain grid (iy * GRID_NX + ix), iy in [0..NY-1], ix in [0..NX-1]
        [N_TOP .. N_TOP + P - 1]  : Bottom perimeter ring at Z = BLOCK_BASE_Z matching top perimeter CCW
        [N_TOP + P]               : Bottom center vertex at (0.0, 0.0, BLOCK_BASE_Z)

    Returns:
        vx, vy       : 1D float64 arrays of length N_TOTAL (constant across all 33 shape keys)
        faces        : List of face vertex-index tuples (outward winding)
        mat_indices  : Per-face material slot index (0 = top terrain, 1 = walls & bottom)
        smooth_flags : Per-face smooth shading boolean (True = top terrain, False = walls & bottom)
        sharp_edges  : List of (v0, v1) vertex index pairs to mark sharp (`edge.smooth = False`)
        n_top        : Number of top terrain vertices (GRID_NX * GRID_NY)
    """
    nx = config.GRID_NX
    ny = config.GRID_NY
    n_top = nx * ny

    _, _, X, Y = config.make_terrain_grid_xy()
    top_x = X.ravel()
    top_y = Y.ravel()

    # Build CCW top perimeter ring indices (viewed from +Z)
    top_ring: List[int] = []
    # South edge (iy = 0, ix = 0 .. nx - 2)
    for ix in range(nx - 1):
        top_ring.append(0 * nx + ix)
    # East / downstream edge (ix = nx - 1, iy = 0 .. ny - 2)
    for iy in range(ny - 1):
        top_ring.append(iy * nx + (nx - 1))
    # North edge (iy = ny - 1, ix = nx - 1 .. 1)
    for ix in range(nx - 1, 0, -1):
        top_ring.append((ny - 1) * nx + ix)
    # West / upstream edge (ix = 0, iy = ny - 1 .. 1)
    for iy in range(ny - 1, 0, -1):
        top_ring.append(iy * nx + 0)

    p_len = len(top_ring)
    corner_ring_positions = {
        0,
        nx - 1,
        (nx - 1) + (ny - 1),
        2 * (nx - 1) + (ny - 1),
    }

    bot_ring = [n_top + p for p in range(p_len)]
    bot_center_idx = n_top + p_len
    n_total = n_top + p_len + 1

    vx = np.empty(n_total, dtype=np.float64)
    vy = np.empty(n_total, dtype=np.float64)
    vx[:n_top] = top_x
    vy[:n_top] = top_y

    top_ring_arr = np.asarray(top_ring, dtype=np.int64)
    vx[n_top : n_top + p_len] = top_x[top_ring_arr]
    vy[n_top : n_top + p_len] = top_y[top_ring_arr]
    vx[bot_center_idx] = 0.0
    vy[bot_center_idx] = 0.0

    # Faces: top surface quads (material 0, smooth) + wall quads (material 1, flat) + bottom tris (material 1, flat)
    faces: List[Tuple[int, ...]] = []
    mat_indices: List[int] = []
    smooth_flags: List[bool] = []

    # 1. Top surface quads: (v00, v01, v11, v10) -> outward +Z normal
    for iy in range(ny - 1):
        row0 = iy * nx
        row1 = (iy + 1) * nx
        for ix in range(nx - 1):
            faces.append((row0 + ix, row0 + ix + 1, row1 + ix + 1, row1 + ix))
    n_top_faces = (nx - 1) * (ny - 1)
    mat_indices.extend([0] * n_top_faces)
    smooth_flags.extend([True] * n_top_faces)

    # 2. Perimeter vertical wall quads: (top[p], bot[p], bot[p+1], top[p+1]) -> outward horizontal normal
    sharp_edges: List[Tuple[int, int]] = []
    for p in range(p_len):
        p_next = (p + 1) % p_len
        t0, t1 = top_ring[p], top_ring[p_next]
        b0, b1 = bot_ring[p], bot_ring[p_next]
        faces.append((t0, b0, b1, t1))
        # Mark crisp museum-block perimeter edges sharp
        sharp_edges.append((t0, t1))  # Top perimeter rim
        sharp_edges.append((b0, b1))  # Bottom perimeter rim
        if p in corner_ring_positions:
            sharp_edges.append((t0, b0))  # 4 vertical block corners
    mat_indices.extend([1] * p_len)
    smooth_flags.extend([False] * p_len)

    # 3. Closed bottom cap triangles: (bot[p+1], bot[p], bot_center) -> outward -Z normal
    for p in range(p_len):
        p_next = (p + 1) % p_len
        faces.append((bot_ring[p_next], bot_ring[p], bot_center_idx))
    mat_indices.extend([1] * p_len)
    smooth_flags.extend([False] * p_len)

    return vx, vy, faces, mat_indices, smooth_flags, sharp_edges, n_top


def build_terrain_block(
    collection: Optional[bpy.types.Collection] = None,
    name: str = config.OBJ_TERRAIN,
    num_steps: int = config.NUM_SHAPE_STEPS,
) -> bpy.types.Object:
    """Create watertight `Terrain_Block` mesh with 33 sequential Shape Keys (`SK_00`..`SK_32`).

    Returns the created Blender Object linked to `COL_Terrain`.
    """
    t_start = time.perf_counter()

    if collection is None:
        collection = _get_or_create_collection(config.COL_TERRAIN)

    # Remove existing object with same name for idempotent rebuilds
    old_obj = bpy.data.objects.get(name)
    if old_obj is not None:
        old_mesh = old_obj.data
        bpy.data.objects.remove(old_obj, do_unlink=True)
        if old_mesh is not None and old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    vx, vy, faces, mat_indices, smooth_flags, sharp_edges, n_top = _build_block_topology()
    n_total = vx.size

    # Evaluate Stage 1 (u = 0.0) for the initial Basis geometry
    top_x = vx[:n_top]
    top_y = vy[:n_top]
    fld0 = config.evaluate_terrain_field(top_x, top_y, 0.0)

    coords = np.empty((n_total, 3), dtype=np.float32)
    coords[:, 0] = vx.astype(np.float32)
    coords[:, 1] = vy.astype(np.float32)
    coords[:n_top, 2] = fld0["z_terrain"].astype(np.float32)
    coords[n_top:, 2] = np.float32(config.BLOCK_BASE_Z)

    # Construct mesh via bmesh for guaranteed manifold validation, outward normals, and sharp edges
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    verts_list = coords.tolist()
    mesh.from_pydata(verts_list, [], faces)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Assign per-face material slots & smooth/flat shading
    for f, m_idx, is_smooth in zip(bm.faces, mat_indices, smooth_flags):
        f.material_index = m_idx
        f.smooth = is_smooth

    # Mark perimeter rim, bottom rim, and 4 vertical block corners sharp (Blender 5.3 native sharp_edge)
    sharp_lookup = {
        (a, b) if a < b else (b, a) for a, b in sharp_edges
    }
    for e in bm.edges:
        i0 = e.verts[0].index
        i1 = e.verts[1].index
        key = (i0, i1) if i0 < i1 else (i1, i0)
        if key in sharp_lookup:
            e.smooth = False

    # Enforce outward-facing normals across closed manifold shell
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Create clean normalized top-down UVMap on all face loops
    uv_layer = bm.loops.layers.uv.new("UVMap")
    inv_lx = 1.0 / config.DOMAIN_LENGTH_X
    inv_ly = 1.0 / config.DOMAIN_WIDTH_Y
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.x - config.X_MIN) * inv_lx, (co.y - config.Y_MIN) * inv_ly)

    # Verify closed manifold watertightness
    boundary_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_manifold_edges = sum(1 for e in bm.edges if len(e.link_faces) > 2)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    if boundary_edges != 0 or non_manifold_edges != 0:
        raise RuntimeError(
            f"{name} topology is not watertight manifold: "
            f"boundary_edges={boundary_edges}, non_manifold_edges={non_manifold_edges}"
        )

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    # Assign material slots WITHOUT calling mesh.materials.clear() after bm.to_mesh()
    # (clear() resets polygon material_index to 0). Also explicitly enforce mat_indices.
    mat_terrain = _get_or_create_placeholder_material(
        config.MAT_NAMES["terrain"], config.COLORS_LINEAR["upland_green"]
    )
    mat_walls = _get_or_create_placeholder_material(
        config.MAT_NAMES["block_walls"], config.COLORS_LINEAR["bedrock_wall"]
    )
    mesh.materials.append(mat_terrain)
    mesh.materials.append(mat_walls)
    mesh.polygons.foreach_set("material_index", mat_indices)

    # Store helpful metadata custom properties for downstream modules (@overlay / @verifier)
    obj["n_top_verts"] = int(n_top)
    obj["grid_nx"] = int(config.GRID_NX)
    obj["grid_ny"] = int(config.GRID_NY)
    obj["num_shape_steps"] = int(num_steps)

    # Build Basis + 33 sequential Shape Keys (SK_00 .. SK_32) using vectorized foreach_set
    obj.shape_key_add(name="Basis", from_mix=False)
    obj.data.shape_keys.use_relative = True

    for k in range(num_steps):
        u_k = k / float(num_steps - 1)
        sk = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        sk.slider_min = 0.0
        sk.slider_max = 1.0
        sk.value = 1.0 if k == 0 else 0.0

        if k == 0:
            z_top = fld0["z_terrain"]
        else:
            fld_k = config.evaluate_terrain_field(top_x, top_y, u_k)
            z_top = fld_k["z_terrain"]

        coords[:n_top, 2] = z_top.astype(np.float32)
        coords[n_top:, 2] = np.float32(config.BLOCK_BASE_Z)
        sk.data.foreach_set("co", coords.ravel())

    mesh.update()
    elapsed = time.perf_counter() - t_start
    print(
        f"[terrain_generator] Built watertight '{name}': "
        f"{len(mesh.vertices)} verts, {len(mesh.polygons)} faces, "
        f"{num_steps} shape keys (SK_00..SK_{num_steps - 1:02d}) in {elapsed:.2f}s"
    )
    return obj


def get_terrain_metrics(terrain_obj: bpy.types.Object) -> Dict[str, object]:
    """Compute verification metrics on `Terrain_Block` at canonical & transition frames."""
    mesh = terrain_obj.data
    n_top = int(terrain_obj.get("n_top_verts", config.GRID_NX * config.GRID_NY))
    sk_blocks = mesh.shape_keys.key_blocks if mesh.shape_keys else None

    stage_stats: Dict[int, Dict[str, float]] = {}
    if sk_blocks is not None:
        num_steps = int(terrain_obj.get("num_shape_steps", config.NUM_SHAPE_STEPS))
        for stage, frame in config.CANONICAL_FRAMES.items():
            u = config.u_at_frame(frame)
            weights = config.shape_key_weights_at_u(u, num_steps=num_steps)
            z_eval = np.zeros(n_top, dtype=np.float64)
            buf = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            for k, w in enumerate(weights):
                if w > 0.0:
                    sk_blocks[f"SK_{k:02d}"].data.foreach_get("co", buf)
                    z_eval += w * buf.reshape(-1, 3)[:n_top, 2]
            stage_stats[stage] = {
                "frame": frame,
                "u": u,
                "z_min": float(np.min(z_eval)),
                "z_max": float(np.max(z_eval)),
            }

    return {
        "name": terrain_obj.name,
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "shape_keys": len(sk_blocks) if sk_blocks else 0,
        "material_slots": len(mesh.materials),
        "stage_stats": stage_stats,
    }
