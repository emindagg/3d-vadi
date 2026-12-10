"""
river_generator.py — Parametric Sloped Active River, Stage-4 Oxbow Lake & Flow Indicators.

Creates and animates all water bodies inside `COL_Water`:
1. `River_Water`:
   - Constant-topology 3D water ribbon built parametrically along the Kinoshita centerline
     from `config.compute_centerline(u)` with 33 sequential Shape Keys (`SK_00`..`SK_32`)
     synchronized 1:1 with `Terrain_Block` via `animation_controller.animate_sequential_shape_keys`.
   - Uses two seamless constant-topology islands to guarantee zero lateral ghost-sweeping
     across the dry meander core during Stage 3 -> Stage 4 neck cutoff:
       (a) 3-segment domain-clipped Kinoshita ribbon (`X_MIN -> PSI_NECK_IN -> PSI_NECK_OUT -> X_MAX`)
           whose abandoned loop arc (`|psi| < 0.81*pi`) smoothly sinks beneath the rising dry
           alluvial plugs during `plug_alpha: 0 -> 1`.
       (b) Cutoff chute ribbon spanning `p_in -> p_out` (with tiny tangent overlap tucked 3 mm
           beneath the main surface at junctions for zero miter gaps and zero Z-fighting),
           buried underground for `u <= 0.75` and rising smoothly during `chute_alpha: 0 -> 1`.
   - Strictly follows the sloped longitudinal water elevation `config.water_surface_z(vx, u)`
     at every vertex (never a flat plane), tucked cleanly inside the wet banks
     (`half_width * 1.06`) with `Z_water - Z_bed > 0` everywhere and zero bank overflow.
   - Smooth `UVMap` (`U = arc_length_BU` increasing downstream `+X`, `V = 0..1` bank-to-bank)
     so `Mat_Water` scrolls downstream ripples and gradients cleanly.
2. `Oxbow_Lake_Water`:
   - Dedicated constant-topology crescent ribbon spanning `psi_p in [-0.54*pi, +0.54*pi]`
     so both ends tuck smoothly beneath the Stage-4 sandy alluvial plugs (organic shorelines,
     zero square caps), with 33 synchronized Shape Keys and clean visibility emergence once
     cutoff plugs isolate the loop (`F187..240`).
3. `Flow_Arrow_00` .. `Flow_Arrow_09`:
   - Sleek low-profile streamlined chevrons gliding continuously downstream (`+X`) across all
     240 frames (including hold plateaus), routing smoothly through the cutoff chute in Stage 4
     with zero teleporting or stray motion inside the stagnant oxbow lake.

Compatible with Blender 5.3.1 (Slotted Actions safe; zero deprecated mesh/material calls).
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import animation_controller
import config


# =============================================================================
# 1. TOPOLOGY & GEOMETRY CONSTANTS
# =============================================================================

# Main Kinoshita ribbon: 3 segments stitched seamlessly at fixed neck phase anchors
N_SEG_UP = 96     # X_MIN -> PSI_NECK_IN
N_SEG_LOOP = 96   # PSI_NECK_IN -> PSI_NECK_OUT
N_SEG_DN = 96     # PSI_NECK_OUT -> X_MAX
N_MAIN_STATIONS = N_SEG_UP + N_SEG_LOOP + N_SEG_DN - 2  # 286 stations

# Cutoff chute ribbon (extended slightly at endpoints for seamless junction sealing)
N_CHUTE_STATIONS = 44

# Oxbow lake crescent ribbon (extends slightly into rising alluvial plugs at +/-0.54*pi)
N_OXBOW_STATIONS = 96
OXBOW_PSI_EXTENT = 0.54 * math.pi

# Cross-channel tessellation (9 verts = 8 quads across width for smooth curvature & UV gradient)
N_CROSS = 9

# Width embedding factors: edges tuck smoothly inside wet channel banks (zero gaps, zero overflow)
RIVER_WIDTH_FACTOR = 1.06
CHUTE_WIDTH_FACTOR = 1.02
OXBOW_WIDTH_FACTOR = 1.05

# Domain boundary X epsilon (keeps water flush just inside block diagram end walls)
DOMAIN_X_PAD = 0.002

# Flow direction chevron indicators
NUM_FLOW_ARROWS = 10
FLOW_ARROW_SPEED_BU_PER_FRAME = 0.145   # ~3.48 BU/sec calm, readable current velocity
FLOW_ARROW_HOVER_Z = 0.034              # 3.4 cm above water surface (crisp & zero Z-fighting)
FLOW_ARROW_X_MIN = config.X_MIN + 0.45
FLOW_ARROW_X_MAX = config.X_MAX - 0.45

# Frame at which Oxbow_Lake_Water unhides (while still tucked just beneath the draining loop)
OXBOW_VISIBLE_START_FRAME = 187


# =============================================================================
# 2. COLLECTION, MATERIAL & BLENDER 5.3 SAFE HELPERS
# =============================================================================

def _get_or_create_collection(name: str) -> bpy.types.Collection:
    """Return existing collection `name` or create and link it to the active scene."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _get_or_create_material(
    name: str,
    rgba: Tuple[float, float, float, float],
    roughness: float = 0.12,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Return existing material from `materials.py` or build a lightweight PBR fallback."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        base_in = bsdf.inputs.get("Base Color")
        if base_in is not None:
            base_in.default_value = rgba
        rough_in = bsdf.inputs.get("Roughness")
        if rough_in is not None:
            rough_in.default_value = roughness
        spec_in = bsdf.inputs.get("Specular IOR Level")
        if spec_in is not None:
            spec_in.default_value = 0.65
        if emission_strength > 0.0:
            em_col = bsdf.inputs.get("Emission Color")
            em_str = bsdf.inputs.get("Emission Strength")
            if em_col is not None:
                em_col.default_value = rgba
            if em_str is not None:
                em_str.default_value = emission_strength
    return mat


def _assign_single_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    """Assign `mat` cleanly as slot 0 on `obj.data`."""
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _remove_existing_object(name: str) -> None:
    """Idempotently remove an existing object (and orphan mesh) by exact name."""
    obj = bpy.data.objects.get(name)
    if obj is not None:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0 and isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)


# =============================================================================
# 3. PARAMETRIC CENTERLINE SAMPLING & RIBBON VERTEX EVALUATION
# =============================================================================

def _trim_polyline_to_x(
    x: np.ndarray,
    y: np.ndarray,
    psi: np.ndarray,
    x_lo: float,
    x_hi: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Clip a Kinoshita polyline cleanly to X in [x_lo, x_hi] with exact boundary crossings."""
    idx_ge = np.where(x >= x_lo)[0]
    idx_le = np.where(x <= x_hi)[0]
    i0 = int(idx_ge[0])
    i1 = int(idx_le[-1])

    pts_x = list(x[i0 : i1 + 1])
    pts_y = list(y[i0 : i1 + 1])
    pts_p = list(psi[i0 : i1 + 1])

    if i0 > 0 and x[i0] > x_lo and abs(x[i0] - x[i0 - 1]) > 1e-9:
        t = (x_lo - x[i0 - 1]) / (x[i0] - x[i0 - 1])
        pts_x.insert(0, x_lo)
        pts_y.insert(0, y[i0 - 1] + t * (y[i0] - y[i0 - 1]))
        pts_p.insert(0, psi[i0 - 1] + t * (psi[i0] - psi[i0 - 1]))

    if i1 < len(x) - 1 and x[i1] < x_hi and abs(x[i1 + 1] - x[i1]) > 1e-9:
        t = (x_hi - x[i1]) / (x[i1 + 1] - x[i1])
        pts_x.append(x_hi)
        pts_y.append(y[i1] + t * (y[i1 + 1] - y[i1]))
        pts_p.append(psi[i1] + t * (psi[i1 + 1] - psi[i1]))

    return (
        np.asarray(pts_x, dtype=np.float64),
        np.asarray(pts_y, dtype=np.float64),
        np.asarray(pts_p, dtype=np.float64),
    )


def _sample_by_psi(
    x: np.ndarray,
    y: np.ndarray,
    psi: np.ndarray,
    p0: float,
    p1: float,
    n_samples: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sample `(x, y)` uniformly along normalized meander phase `psi` from `p0` to `p1`."""
    p_grid = np.linspace(p0, p1, n_samples, dtype=np.float64)
    rx = np.interp(p_grid, psi, x)
    ry = np.interp(p_grid, psi, y)
    return rx, ry, p_grid


def _polyline_arc_and_normals(
    cx: np.ndarray,
    cy: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute cumulative arc length `s`, tangent angle `theta`, and left unit normal `(nx, ny)`."""
    ds = np.hypot(np.diff(cx), np.diff(cy))
    s = np.concatenate([[0.0], np.cumsum(ds)])
    # Protect against degenerate zero steps
    s_safe = s.copy()
    if s_safe[-1] < 1e-9:
        s_safe = np.linspace(0.0, 1.0, len(cx))
    tx = np.gradient(cx, s_safe)
    ty = np.gradient(cy, s_safe)
    t_len = np.maximum(np.hypot(tx, ty), 1e-9)
    tx /= t_len
    ty /= t_len
    theta = np.arctan2(ty, tx)
    nx = -ty
    ny = tx
    return s, theta, nx, ny


def _build_ribbon_quad_faces(
    start_vert: int,
    n_stations: int,
    n_cross: int,
) -> List[Tuple[int, int, int, int]]:
    """Build upward-facing (+Z normal) quad topology for an `(n_stations x n_cross)` ribbon.

    Cross-index `j` runs from right bank (`j=0`, offset `-w`) to left bank (`j=n_cross-1`, offset `+w`).
    Station index `i` increases downstream (`+tangent`).
    Since `tangent x left_normal = +Z`, CCW quad `(v(i,j), v(i+1,j), v(i+1,j+1), v(i,j+1))`
    has exact upward normal `(0, 0, +1)`.
    """
    faces: List[Tuple[int, int, int, int]] = []
    for i in range(n_stations - 1):
        row0 = start_vert + i * n_cross
        row1 = start_vert + (i + 1) * n_cross
        for j in range(n_cross - 1):
            faces.append((row0 + j, row1 + j, row1 + j + 1, row0 + j + 1))
    return faces


def _evaluate_river_water_coords(u: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate exact 3D vertex coordinates for `River_Water` (main ribbon + chute island) at `u`.

    Returns:
        coords   : float32 array of shape `(N_TOTAL, 3)`
        main_s   : float64 array of length `N_MAIN_STATIONS` (cumulative arc length, BU)
        chute_s  : float64 array of length `N_CHUTE_STATIONS` (cumulative arc length offset from neck_in)
    """
    cl = config.compute_centerline(u, n_pts=321)
    half_w, _, _ = config.channel_params(u)
    plug_a = float(cl["plug_alpha"])
    chute_a = float(cl["chute_alpha"])

    x_lo = config.X_MIN + DOMAIN_X_PAD
    x_hi = config.X_MAX - DOMAIN_X_PAD

    # --- Island 1: 3-segment domain-clipped Kinoshita ribbon ---
    tx, ty, tp = _trim_polyline_to_x(cl["x"], cl["y"], cl["psi_p"], x_lo, x_hi)
    ux, uy, up = _sample_by_psi(tx, ty, tp, tp[0], config.PSI_NECK_IN, N_SEG_UP)
    lx, ly, lp = _sample_by_psi(tx, ty, tp, config.PSI_NECK_IN, config.PSI_NECK_OUT, N_SEG_LOOP)
    dx, dy, dp = _sample_by_psi(tx, ty, tp, config.PSI_NECK_OUT, tp[-1], N_SEG_DN)

    mx = np.concatenate([ux[:-1], lx[:-1], dx])
    my = np.concatenate([uy[:-1], ly[:-1], dy])
    mp = np.concatenate([up[:-1], lp[:-1], dp])

    main_s, _, mnx, mny = _polyline_arc_and_normals(mx, my)

    # Smoothly align inlet/outlet cross-section normals to pure transverse (0, +1) near X_MIN/X_MAX
    # so the ribbon terminates flush against the block cut walls with zero clipped/zero-area quads.
    n_end_blend = 6
    for idx_b in range(n_end_blend):
        w_end = config.smootherstep_scalar(0.0, float(n_end_blend - 1), float(idx_b))
        # Inlet (i = idx_b)
        nx_in = w_end * mnx[idx_b]
        ny_in = w_end * mny[idx_b] + (1.0 - w_end) * 1.0
        n_len = math.hypot(nx_in, ny_in)
        mnx[idx_b] = nx_in / max(n_len, 1e-9)
        mny[idx_b] = ny_in / max(n_len, 1e-9)
        # Outlet (i = N - 1 - idx_b)
        idx_out_b = N_MAIN_STATIONS - 1 - idx_b
        nx_out = w_end * mnx[idx_out_b]
        ny_out = w_end * mny[idx_out_b] + (1.0 - w_end) * 1.0
        n_len2 = math.hypot(nx_out, ny_out)
        mnx[idx_out_b] = nx_out / max(n_len2, 1e-9)
        mny[idx_out_b] = ny_out / max(n_len2, 1e-9)

    # Smooth lateral offsets from right bank (-1) to left bank (+1)
    v_lin = np.linspace(0.0, 1.0, N_CROSS, dtype=np.float64)
    lat_t = 2.0 * v_lin - 1.0  # [-1, +1]
    w_main = half_w * RIVER_WIDTH_FACTOR

    m_vx = mx[:, None] + (w_main * lat_t[None, :]) * mnx[:, None]
    m_vy = my[:, None] + (w_main * lat_t[None, :]) * mny[:, None]

    # Enforce strict monotonic X clearance inside inlet/outlet walls (zero zero-area clipped quads)
    m_vx[0, :] = x_lo
    m_vx[-1, :] = x_hi
    for idx_b in range(1, n_end_blend):
        m_vx[idx_b, :] = np.maximum(m_vx[idx_b, :], m_vx[idx_b - 1, :] + 0.015)
        idx_out_b = N_MAIN_STATIONS - 1 - idx_b
        m_vx[idx_out_b, :] = np.minimum(m_vx[idx_out_b, :], m_vx[idx_out_b + 1, :] - 0.015)
    np.clip(m_vx, x_lo, x_hi, out=m_vx)
    np.clip(m_vy, config.Y_MIN + 0.01, config.Y_MAX - 0.01, out=m_vy)

    # Exact sloped water surface Z at each vertex's X
    m_vz = config.water_surface_z(m_vx, u)

    # During Stage 4 cutoff plugs, smoothly sink the abandoned loop arc below the oxbow bed
    # while keeping |psi| >= 0.82*pi (upstream/downstream active reaches) at full elevation.
    abs_mp = np.abs(mp)
    loop_sink_mask = 1.0 - config.smootherstep(0.72 * math.pi, 0.81 * math.pi, abs_mp)
    sink_ramp = config.smootherstep_scalar(0.18, 0.72, plug_a)
    m_vz = m_vz - (0.44 * sink_ramp) * loop_sink_mask[:, None]

    main_coords = np.stack([m_vx, m_vy, m_vz], axis=-1).reshape(-1, 3)

    # --- Island 2: Smoothly extended cutoff chute ribbon ---
    ch_x_raw = cl["chute_x"]
    ch_y_raw = cl["chute_y"]
    # Extend endpoints slightly along chute tangent to seal outer miter corner cleanly
    ext = 0.24 * half_w
    d_start = np.array([ch_x_raw[1] - ch_x_raw[0], ch_y_raw[1] - ch_y_raw[0]], dtype=np.float64)
    d_start /= max(float(np.linalg.norm(d_start)), 1e-9)
    d_end = np.array([ch_x_raw[-1] - ch_x_raw[-2], ch_y_raw[-1] - ch_y_raw[-2]], dtype=np.float64)
    d_end /= max(float(np.linalg.norm(d_end)), 1e-9)

    ch_x_ext = np.concatenate([[ch_x_raw[0] - ext * d_start[0]], ch_x_raw, [ch_x_raw[-1] + ext * d_end[0]]])
    ch_y_ext = np.concatenate([[ch_y_raw[0] - ext * d_start[1]], ch_y_raw, [ch_y_raw[-1] + ext * d_end[1]]])
    cx, cy, cs_local, _, _ = config.resample_polyline(ch_x_ext, ch_y_ext, N_CHUTE_STATIONS)
    _, _, cnx, cny = _polyline_arc_and_normals(cx, cy)

    # Taper chute width gently on the 2 overlapping end stations so junctions stay tucked inside main ribbon
    tau_ch = np.linspace(0.0, 1.0, N_CHUTE_STATIONS, dtype=np.float64)
    end_blend = config.smootherstep(0.0, 0.08, tau_ch) * config.smootherstep(0.0, 0.08, 1.0 - tau_ch)
    w_chute = half_w * CHUTE_WIDTH_FACTOR * (0.86 + 0.14 * end_blend)

    c_vx = cx[:, None] + (w_chute[:, None] * lat_t[None, :]) * cnx[:, None]
    c_vy = cy[:, None] + (w_chute[:, None] * lat_t[None, :]) * cny[:, None]
    np.clip(c_vx, x_lo, x_hi, out=c_vx)
    np.clip(c_vy, config.Y_MIN + 0.01, config.Y_MAX - 0.01, out=c_vy)

    c_vz = config.water_surface_z(c_vx, u)
    # Tuck the two overlapping junction ends 3 mm below main ribbon surface (zero Z-fighting!)
    junction_tuck = 0.003 * (1.0 - end_blend)
    # Buried -0.38 BU underground until chute carves through (u > 0.75)
    chute_rise = config.smootherstep_scalar(0.05, 0.92, chute_a)
    c_vz = c_vz - junction_tuck[:, None] - 0.38 * (1.0 - chute_rise)

    chute_coords = np.stack([c_vx, c_vy, c_vz], axis=-1).reshape(-1, 3)

    all_coords = np.vstack([main_coords, chute_coords]).astype(np.float32)
    s_at_neck_in = float(main_s[N_SEG_UP - 1])
    chute_s = s_at_neck_in + cs_local
    return all_coords, main_s, chute_s


def _evaluate_oxbow_water_coords(u: float) -> Tuple[np.ndarray, np.ndarray]:
    """Evaluate exact 3D vertex coordinates for Stage-4 `Oxbow_Lake_Water` at `u`.

    Extends along the abandoned loop over `psi_p in [-0.54*pi, +0.54*pi]` so both ends embed
    smoothly inside the rising sandy alluvial plugs (creating natural rounded crescent tips).
    """
    cl = config.compute_centerline(u, n_pts=321)
    half_w, _, _ = config.channel_params(u)
    ox_a = float(cl["oxbow_alpha"])

    ox, oy, op = _sample_by_psi(
        cl["x"], cl["y"], cl["psi_p"], -OXBOW_PSI_EXTENT, +OXBOW_PSI_EXTENT, N_OXBOW_STATIONS
    )
    ox_s, _, onx, ony = _polyline_arc_and_normals(ox, oy)

    v_lin = np.linspace(0.0, 1.0, N_CROSS, dtype=np.float64)
    lat_t = 2.0 * v_lin - 1.0

    # Gently taper width on the buried tips inside the sandy plugs (|psi| > 0.45*pi)
    abs_op = np.abs(op)
    tip_taper = 1.0 - 0.32 * config.smootherstep(0.45 * math.pi, OXBOW_PSI_EXTENT, abs_op)
    w_ox = half_w * OXBOW_WIDTH_FACTOR * tip_taper

    o_vx = ox[:, None] + (w_ox[:, None] * lat_t[None, :]) * onx[:, None]
    o_vy = oy[:, None] + (w_ox[:, None] * lat_t[None, :]) * ony[:, None]

    # Calm horizontal oxbow water level, rising cleanly from underground as oxbow_alpha ramps 0 -> 1
    z_ox = config.oxbow_water_z(u)
    # Slight downward tip tuck inside plug throats guarantees zero plug breakthrough at transitional k=29
    tip_tuck = 0.045 * config.smootherstep(0.47 * math.pi, OXBOW_PSI_EXTENT, abs_op)
    rise = config.smootherstep_scalar(0.02, 0.50, ox_a)
    o_vz = np.full_like(o_vx, z_ox) - tip_tuck[:, None] - 0.36 * (1.0 - rise)

    coords = np.stack([o_vx, o_vy, o_vz], axis=-1).reshape(-1, 3).astype(np.float32)
    return coords, ox_s


# =============================================================================
# 4. WATER MESH BUILDERS (`River_Water` & `Oxbow_Lake_Water`)
# =============================================================================

def build_river_water(collection: bpy.types.Collection) -> bpy.types.Object:
    """Build `River_Water` with constant quad topology, downstream UVs, and 33 synchronized Shape Keys."""
    name = config.OBJ_RIVER_WATER
    _remove_existing_object(name)

    n_main_verts = N_MAIN_STATIONS * N_CROSS
    n_chute_verts = N_CHUTE_STATIONS * N_CROSS
    n_total_verts = n_main_verts + n_chute_verts

    # Evaluate Stage 1 (u=0) coordinates for Basis and Stage 3 (u=0.67) arc lengths for stable UV scale
    coords0, _, _ = _evaluate_river_water_coords(0.0)
    _, ref_main_s, ref_chute_s = _evaluate_river_water_coords(config.STAGE_U[3])

    faces_main = _build_ribbon_quad_faces(0, N_MAIN_STATIONS, N_CROSS)
    faces_chute = _build_ribbon_quad_faces(n_main_verts, N_CHUTE_STATIONS, N_CROSS)
    all_faces = faces_main + faces_chute

    # Build mesh via bmesh with explicit +Z upward winding and smooth UVs (U = arc_length_BU, V = 0..1)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()

    verts = [bm.verts.new((float(coords0[idx, 0]), float(coords0[idx, 1]), float(coords0[idx, 2])))
             for idx in range(n_total_verts)]
    bm.verts.ensure_lookup_table()

    for f_idx in all_faces:
        f = bm.faces.new((verts[f_idx[0]], verts[f_idx[1]], verts[f_idx[2]], verts[f_idx[3]]))
        f.smooth = True

    bm.faces.ensure_lookup_table()
    # Verify upward (+Z) normals without letting recalc flip open sheets arbitrarily
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()

    # Assign UVMap: U = cumulative arc length (BU, increasing downstream), V = [0, 1] bank-to-bank
    uv_layer = bm.loops.layers.uv.new("UVMap")
    v_lin = np.linspace(0.0, 1.0, N_CROSS, dtype=np.float64)

    for f in bm.faces:
        for loop in f.loops:
            vi = loop.vert.index
            if vi < n_main_verts:
                st_i = vi // N_CROSS
                cr_j = vi % N_CROSS
                u_uv = float(ref_main_s[st_i])
                v_uv = float(v_lin[cr_j])
            else:
                local_vi = vi - n_main_verts
                st_i = local_vi // N_CROSS
                cr_j = local_vi % N_CROSS
                u_uv = float(ref_chute_s[st_i])
                v_uv = float(v_lin[cr_j])
            loop[uv_layer].uv = (u_uv, v_uv)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    mat_water = _get_or_create_material(
        config.MAT_NAMES["water"],
        config.COLORS_LINEAR["water_shallow"],
        roughness=0.10,
    )
    _assign_single_material(obj, mat_water)

    # Create Basis + 33 sequential Shape Keys (SK_00 .. SK_32)
    num_steps = config.NUM_SHAPE_STEPS
    obj["num_shape_steps"] = int(num_steps)
    obj.shape_key_add(name="Basis", from_mix=False)
    obj.data.shape_keys.use_relative = True

    for k in range(num_steps):
        u_k = config.SHAPE_KEY_U_VALUES[k]
        sk = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        sk.slider_min = 0.0
        sk.slider_max = 1.0
        sk.value = 1.0 if k == 0 else 0.0
        ck = coords0 if k == 0 else _evaluate_river_water_coords(u_k)[0]
        sk.data.foreach_set("co", ck.ravel())

    mesh.update()
    animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)
    return obj


def build_oxbow_lake_water(collection: bpy.types.Collection) -> bpy.types.Object:
    """Build Stage-4 `Oxbow_Lake_Water` crescent surface with 33 Shape Keys and cutoff visibility."""
    name = config.OBJ_OXBOW_WATER
    _remove_existing_object(name)

    n_total_verts = N_OXBOW_STATIONS * N_CROSS
    coords0, _ = _evaluate_oxbow_water_coords(0.0)
    _, ref_ox_s = _evaluate_oxbow_water_coords(config.STAGE_U[4])
    faces = _build_ribbon_quad_faces(0, N_OXBOW_STATIONS, N_CROSS)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()

    verts = [bm.verts.new((float(coords0[idx, 0]), float(coords0[idx, 1]), float(coords0[idx, 2])))
             for idx in range(n_total_verts)]
    bm.verts.ensure_lookup_table()

    for f_idx in faces:
        f = bm.faces.new((verts[f_idx[0]], verts[f_idx[1]], verts[f_idx[2]], verts[f_idx[3]]))
        f.smooth = True

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()

    uv_layer = bm.loops.layers.uv.new("UVMap")
    v_lin = np.linspace(0.0, 1.0, N_CROSS, dtype=np.float64)
    for f in bm.faces:
        for loop in f.loops:
            vi = loop.vert.index
            st_i = vi // N_CROSS
            cr_j = vi % N_CROSS
            loop[uv_layer].uv = (float(ref_ox_s[st_i]), float(v_lin[cr_j]))

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    mat_ox = _get_or_create_material(
        config.MAT_NAMES["oxbow_water"],
        config.COLORS_LINEAR["oxbow_water"],
        roughness=0.09,
    )
    _assign_single_material(obj, mat_ox)

    num_steps = config.NUM_SHAPE_STEPS
    obj["num_shape_steps"] = int(num_steps)
    obj.shape_key_add(name="Basis", from_mix=False)
    obj.data.shape_keys.use_relative = True

    for k in range(num_steps):
        u_k = config.SHAPE_KEY_U_VALUES[k]
        sk = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        sk.slider_min = 0.0
        sk.slider_max = 1.0
        sk.value = 1.0 if k == 0 else 0.0
        ck = coords0 if k == 0 else _evaluate_oxbow_water_coords(u_k)[0]
        sk.data.foreach_set("co", ck.ravel())

    mesh.update()
    animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)

    # Keep Oxbow_Lake_Water strictly hidden prior to neck cutoff plug formation (F1..186),
    # then unhide right as it smoothly emerges inside the isolated basin (F187..240).
    obj.scale = (1.0, 1.0, 1.0)
    vis_keys = (
        (config.FRAME_START, True),
        (OXBOW_VISIBLE_START_FRAME - 1, True),
        (OXBOW_VISIBLE_START_FRAME, False),
        (config.FRAME_END, False),
    )
    for frame, is_hidden in vis_keys:
        obj.hide_render = is_hidden
        obj.hide_viewport = is_hidden
        obj.keyframe_insert(data_path="hide_render", frame=frame)
        obj.keyframe_insert(data_path="hide_viewport", frame=frame)

    animation_controller.set_fcurve_interpolation(
        obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_"
    )
    return obj


# =============================================================================
# 5. STREAMLINED FLOW DIRECTION CHEVRON INDICATORS (`Flow_Arrow_*`)
# =============================================================================

def _create_chevron_mesh(name: str = "Flow_Arrow_Mesh") -> bpy.types.Mesh:
    """Build a sleek, low-profile scientific streamline chevron pointing along local `+X`.

    Dimensions: length ~0.48 BU, width ~0.30 BU, height ~0.024 BU (subtle, never toy-like).
    """
    existing = bpy.data.meshes.get(name)
    if existing is not None:
        bpy.data.meshes.remove(existing)

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Sleek swept V-chevron polygon in XY (pointing +X)
    # 6 perimeter points CCW around center: tip, left wing tip, left inner notch, center notch, right inner notch, right wing tip
    outline = [
        ( 0.24,  0.00),   # 0: nose tip
        (-0.14,  0.155),  # 1: left outer wing
        (-0.22,  0.115),  # 2: left trailing corner
        (-0.01,  0.00),   # 3: inner V notch
        (-0.22, -0.115),  # 4: right trailing corner
        (-0.14, -0.155),  # 5: right outer wing
    ]
    z_bot = 0.0
    z_top = 0.018
    z_ridge = 0.026

    # Create bottom and top rings plus central spine ridge for sleek bevel highlight
    bot_v = [bm.verts.new((px, py, z_bot)) for px, py in outline]
    top_v = [bm.verts.new((px, py, z_top)) for px, py in outline]
    # Center ridge vertices slightly raised along nose-to-notch spine
    ridge_front = bm.verts.new((0.11, 0.0, z_ridge))

    # Top sleek facets (6 quads/tris around central raised spine)
    bm.faces.new((top_v[0], top_v[1], ridge_front))
    bm.faces.new((top_v[1], top_v[2], top_v[3], ridge_front))
    bm.faces.new((top_v[3], top_v[4], top_v[5], ridge_front))
    bm.faces.new((top_v[5], top_v[0], ridge_front))

    # Bottom flat underside
    bm.faces.new((bot_v[0], bot_v[5], bot_v[3], bot_v[1]))
    bm.faces.new((bot_v[1], bot_v[3], bot_v[2]))
    bm.faces.new((bot_v[3], bot_v[5], bot_v[4]))

    # Side walls around perimeter
    n_p = len(outline)
    for i in range(n_p):
        j = (i + 1) % n_p
        bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _get_flow_paths_at_u(u: float) -> Tuple[
    Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
]:
    """Return pre-cutoff full path `(fx, fy, fs, fth, fpsi)` and post-cutoff chute path `(cx, cy, cs, cth)`
    both strictly clipped to `X in [FLOW_ARROW_X_MIN, FLOW_ARROW_X_MAX]`.
    """
    cl = config.compute_centerline(u, n_pts=281)

    # Full Kinoshita path clipped cleanly inside block
    fx, fy, fp = _trim_polyline_to_x(cl["x"], cl["y"], cl["psi_p"], FLOW_ARROW_X_MIN, FLOW_ARROW_X_MAX)
    fs, fth, _, _ = _polyline_arc_and_normals(fx, fy)
    fth = np.unwrap(fth)

    # Post-cutoff continuous active path: upstream + chute + downstream
    idx_in = int(cl["idx_in"])
    idx_out = int(cl["idx_out"])
    raw_cx = np.concatenate([cl["x"][:idx_in], cl["chute_x"], cl["x"][idx_out + 1 :]])
    raw_cy = np.concatenate([cl["y"][:idx_in], cl["chute_y"], cl["y"][idx_out + 1 :]])
    # Dummy psi array just for boundary trimming helper
    raw_cp = np.linspace(-1.0, 1.0, len(raw_cx), dtype=np.float64)
    cx, cy, _ = _trim_polyline_to_x(raw_cx, raw_cy, raw_cp, FLOW_ARROW_X_MIN, FLOW_ARROW_X_MAX)
    cs, cth, _, _ = _polyline_arc_and_normals(cx, cy)
    cth = np.unwrap(cth)

    return (fx, fy, fs, fth, fp), (cx, cy, cs, cth)


def build_flow_arrows(collection: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build and animate sleek floating downstream chevrons (`Flow_Arrow_00`..`09`) across F1..240.

    Uses normalized arc-length phase accumulation (`t = (idx/N + phase) % 1.0`) so all 10 chevrons
    stay evenly distributed from upstream (`X = -9.5`) to downstream (`X = +9.5`) across all 4
    stages, while smoothly fading out loop-trapped chevrons during Stage 3 -> 4 cutoff (`F185..191`)
    and easing upstream/downstream chevrons onto uniform post-cutoff spacing with zero teleporting.
    """
    # Remove any old flow arrows idempotently
    for obj in list(bpy.data.objects):
        if obj.name.startswith("Flow_Arrow_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    chevron_mesh = _create_chevron_mesh("Flow_Arrow_Mesh")
    mat_arrow = _get_or_create_material(
        config.MAT_NAMES["flow_arrow"],
        config.COLORS_LINEAR["flow_arrow"],
        roughness=0.28,
        emission_strength=0.22,
    )
    chevron_mesh.materials.clear()
    chevron_mesh.materials.append(mat_arrow)

    # Precompute flow paths across frames 1..240 (caching unique quantized u values -> fast!)
    path_cache: Dict[int, tuple] = {}

    def _paths_for_frame(frame: int):
        u = config.u_at_frame(frame)
        key = int(round(u * 1e5))
        if key not in path_cache:
            cl = config.compute_centerline(u, n_pts=281)
            full_p, cut_p = _get_flow_paths_at_u(u)
            path_cache[key] = (u, float(cl["chute_alpha"]), float(cl["plug_alpha"]), full_p, cut_p)
        return path_cache[key]

    # Precompute smooth monotonic normalized phase across Frames 1..240
    # Cutoff switch frame: F185 (first frame where chute_alpha >= 0.70)
    f_switch = 185
    phase_by_frame: Dict[int, float] = {}
    phase_acc = 0.0
    for frame in range(config.FRAME_START, config.FRAME_END + 1):
        _, _, _, full_p, cut_p = _paths_for_frame(frame)
        active_len = float(cut_p[2][-1]) if frame >= f_switch else float(full_p[2][-1])
        if frame > config.FRAME_START:
            phase_acc += FLOW_ARROW_SPEED_BU_PER_FRAME / max(active_len, 1.0)
        phase_by_frame[frame] = phase_acc

    # Classify each chevron right before cutoff (at frame f_switch - 1 = F184)
    _, _, _, full_sw, cut_sw = _paths_for_frame(f_switch - 1)
    fx_sw, _, fs_sw, _, fp_sw = full_sw
    _, _, cs_sw, _ = cut_sw
    full_len_sw = float(fs_sw[-1])
    cut_len_sw = float(cs_sw[-1])
    s_neck_in_sw = float(np.interp(config.PSI_NECK_IN, fp_sw, fs_sw))
    s_neck_out_sw = float(np.interp(config.PSI_NECK_OUT, fp_sw, fs_sw))

    arrows: List[bpy.types.Object] = []
    arrow_meta: List[Dict[str, float | bool | Optional[float]]] = []
    for idx in range(NUM_FLOW_ARROWS):
        obj = bpy.data.objects.new(f"Flow_Arrow_{idx:02d}", chevron_mesh)
        if hasattr(obj, "visible_shadow"):
            obj.visible_shadow = False
        collection.objects.link(obj)
        arrows.append(obj)

        t_sw = (idx / float(NUM_FLOW_ARROWS) + phase_by_frame[f_switch - 1]) % 1.0
        s_sw = t_sw * full_len_sw
        psi_sw = float(np.interp(s_sw, fs_sw, fp_sw))

        if abs(psi_sw) < 0.81 * math.pi:
            # Caught inside the abandoning meander loop -> fade out gently then re-enter on uniform cut slot
            in_loop_at_cutoff = True
            delta_t = 0.0
        else:
            in_loop_at_cutoff = False
            if s_sw <= s_neck_in_sw:
                t_equiv = min(0.999, s_sw / max(cut_len_sw, 1.0))
            else:
                dist_end = max(0.0, full_len_sw - s_sw)
                t_equiv = max(0.0, (cut_len_sw - dist_end) / max(cut_len_sw, 1.0))
            # Shortest signed modular offset from target uniform slot on cut_p
            delta_t = ((t_equiv - t_sw + 0.5) % 1.0) - 0.5

        arrow_meta.append({
            "in_loop_at_cutoff": in_loop_at_cutoff,
            "delta_t": delta_t,
            "prev_t": None,
            "prev_yaw": None,
        })

    for frame in range(config.FRAME_START, config.FRAME_END + 1):
        u, _, _, full_p, cut_p = _paths_for_frame(frame)
        fx, fy, fs, fth, _ = full_p
        cx, cy, cs, cth = cut_p
        full_len = float(fs[-1])
        cut_len = float(cs[-1])
        phase = phase_by_frame[frame]

        for idx, obj in enumerate(arrows):
            st = arrow_meta[idx]
            t_unif = (idx / float(NUM_FLOW_ARROWS) + phase) % 1.0
            in_loop = bool(st["in_loop_at_cutoff"])
            delta_t = float(st["delta_t"])

            cutoff_fade = 1.0
            if frame < f_switch:
                use_cut = False
                t_cur = t_unif
            elif in_loop:
                if frame <= f_switch + 2:
                    # F185..187: drift inside closing loop while fading out cleanly to 0
                    use_cut = False
                    t_cur = t_unif
                    cutoff_fade = 1.0 - config.smootherstep_scalar(float(f_switch - 0.5), float(f_switch + 2.0), float(frame))
                elif frame == f_switch + 3:
                    # F188: invisible handoff onto uniform post-cutoff slot
                    use_cut = True
                    t_cur = t_unif
                    cutoff_fade = 0.0
                    st["prev_yaw"] = None
                else:
                    # F189..240: fade back in smoothly on uniform post-cutoff river
                    use_cut = True
                    t_cur = t_unif
                    cutoff_fade = config.smootherstep_scalar(float(f_switch + 3.0), float(f_switch + 6.5), float(frame))
            else:
                # Upstream/downstream chevrons relax smoothly onto exact uniform post-cutoff spacing
                use_cut = True
                rem = 1.0 - config.smootherstep_scalar(float(f_switch - 1), float(f_switch + 16), float(frame))
                t_cur = (t_unif + delta_t * rem) % 1.0

            cur_len = cut_len if use_cut else full_len
            s_cur = t_cur * cur_len

            # Detect clean downstream->upstream wrap
            prev_t = st["prev_t"]
            wrapped = (prev_t is not None) and (t_cur < float(prev_t) - 0.5)
            if wrapped:
                st["prev_yaw"] = None
            st["prev_t"] = t_cur

            if use_cut:
                px = float(np.interp(s_cur, cs, cx))
                py = float(np.interp(s_cur, cs, cy))
                yaw = float(np.interp(s_cur, cs, cth))
            else:
                px = float(np.interp(s_cur, fs, fx))
                py = float(np.interp(s_cur, fs, fy))
                yaw = float(np.interp(s_cur, fs, fth))

            # Unwrap yaw smoothly relative to previous frame to avoid 360-degree spins
            prev_yaw = st["prev_yaw"]
            if prev_yaw is not None:
                dyaw = (yaw - float(prev_yaw) + math.pi) % (2.0 * math.pi) - math.pi
                yaw = float(prev_yaw) + dyaw
            st["prev_yaw"] = yaw

            # Compute water surface elevation + gentle longitudinal slope pitch along heading
            pz = float(config.water_surface_z(px, u)) + FLOW_ARROW_HOVER_Z
            dx_step = 0.08 * math.cos(yaw)
            z_ahead = float(config.water_surface_z(px + dx_step, u))
            z_behind = float(config.water_surface_z(px - dx_step, u))
            dz_ds = (z_ahead - z_behind) / 0.16
            pitch_y = -math.atan2(dz_ds, 1.0)

            # Smooth scale envelope at upstream entry and downstream exit (zero pop-in / zero wrap flash)
            edge_fade_in = config.smootherstep_scalar(0.0, 1.35, s_cur)
            edge_fade_out = config.smootherstep_scalar(0.0, 1.35, max(0.0, cur_len - s_cur))
            sc = edge_fade_in * edge_fade_out * cutoff_fade
            if wrapped:
                sc = 0.0

            obj.location = (px, py, pz)
            obj.rotation_mode = "XYZ"
            obj.rotation_euler = (0.0, pitch_y, yaw)
            obj.scale = (sc, sc, sc)

            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)

    # Enforce LINEAR interpolation across dense per-frame samples (prevents Bezier wrap overshoot)
    for obj in arrows:
        animation_controller.set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR")

    return arrows


# =============================================================================
# 6. SELF-VERIFICATION & PUBLIC ENTRY POINT
# =============================================================================

def verify_water_clearances() -> Dict[str, float]:
    """Mathematically verify water surface slope, active clearance, bank containment, and oxbow depth."""
    min_active_clr = 1e9
    max_dry_edge = -1e9
    min_slope_drop = 1e9

    for u in config.SHAPE_KEY_U_VALUES:
        coords, _, _ = _evaluate_river_water_coords(u)
        cl = config.compute_centerline(u, n_pts=321)
        plug_a = float(cl["plug_alpha"])

        main_pts = coords[: N_MAIN_STATIONS * N_CROSS].reshape(N_MAIN_STATIONS, N_CROSS, 3)
        mid_j = N_CROSS // 2

        # Longitudinal slope check (upstream X < -7 vs downstream X > +7)
        cx_all = main_pts[:, mid_j, 0]
        cz_all = main_pts[:, mid_j, 2]
        up_z = float(np.mean(cz_all[cx_all < -7.0]))
        dn_z = float(np.mean(cz_all[cx_all > 7.0]))
        min_slope_drop = min(min_slope_drop, up_z - dn_z)

        # Active centerline clearance (exclude abandoned loop once plugs close)
        if plug_a < 0.15:
            act_mask = np.ones(N_MAIN_STATIONS, dtype=bool)
        else:
            act_mask = np.zeros(N_MAIN_STATIONS, dtype=bool)
            act_mask[: N_SEG_UP] = True
            act_mask[N_SEG_UP + N_SEG_LOOP - 2 :] = True

        fc = config.evaluate_terrain_field(cx_all[act_mask], main_pts[act_mask, mid_j, 1], u)
        min_active_clr = min(min_active_clr, float(np.min(cz_all[act_mask] - fc["z_terrain"])))

        # Side edge dry-bank containment
        for edge_j in (0, N_CROSS - 1):
            ex = main_pts[:, edge_j, 0]
            ey = main_pts[:, edge_j, 1]
            ez = main_pts[:, edge_j, 2]
            fe = config.evaluate_terrain_field(ex, ey, u)
            dry = (~fe["in_active_channel"]) & (fe["oxbow_mask"] < 0.2)
            if np.any(dry):
                max_dry_edge = max(max_dry_edge, float(np.max(ez[dry] - fe["z_terrain"][dry])))

    # Stage 4 oxbow basin clearance & tip burial
    ox_coords, _ = _evaluate_oxbow_water_coords(1.0)
    ox_pts = ox_coords.reshape(N_OXBOW_STATIONS, N_CROSS, 3)
    mid_j = N_CROSS // 2
    fox = config.evaluate_terrain_field(ox_pts[:, mid_j, 0], ox_pts[:, mid_j, 1], 1.0)
    ox_diff = ox_pts[:, mid_j, 2] - fox["z_terrain"]
    # Interior basin stations (~middle 70%)
    ox_basin_min = float(np.min(ox_diff[14:-14]))
    ox_tip_max = float(max(ox_diff[0], ox_diff[-1]))

    return {
        "min_active_center_clearance_bu": round(min_active_clr, 4),
        "max_dry_bank_edge_bu": round(max_dry_edge, 4),
        "min_longitudinal_drop_bu": round(min_slope_drop, 4),
        "stage4_oxbow_basin_min_depth_bu": round(ox_basin_min, 4),
        "stage4_oxbow_tip_burial_bu": round(ox_tip_max, 4),
    }


def build_river_system() -> Dict[str, object]:
    """Idempotently build `River_Water`, `Oxbow_Lake_Water`, and `Flow_Arrow_*` inside `COL_Water`."""
    t0 = time.perf_counter()
    col = _get_or_create_collection(config.COL_WATER)

    river_obj = build_river_water(col)
    oxbow_obj = build_oxbow_lake_water(col)
    flow_arrows = build_flow_arrows(col)
    checks = verify_water_clearances()

    dt = time.perf_counter() - t0
    print(
        f"[river_generator] Built water system in {dt:.2f}s: "
        f"{river_obj.name} ({len(river_obj.data.vertices)} verts, 33 SK), "
        f"{oxbow_obj.name} ({len(oxbow_obj.data.vertices)} verts, 33 SK), "
        f"{len(flow_arrows)} flow chevrons | checks={checks}"
    )

    return {
        "river": river_obj,
        "oxbow": oxbow_obj,
        "flow_arrows": flow_arrows,
        "checks": checks,
    }


# Convenience aliases for flexible pipeline invocation
generate_river_system = build_river_system
create_river_system = build_river_system
build_river = build_river_system
