"""
erosion_deposition.py — Dynamic Synchronized Erosion/Deposition Masks, 3D Erosion Arrows,
Point-Bar Scroll Ridges, and Stage-4 Alluvial Cutoff Plugs.

Collection: `COL_ErosionDeposition`

CRITICAL ARCHITECTURE (NO STATIC VERTEX COLORS):
Blender Shape Keys only animate vertex positions (`co`), NOT `color_attributes`.
To achieve 100% mathematically synchronized, ghost-free, zero-Z-fighting animated
cut-bank erosion, point-bar deposition, floodplain growth, and stratigraphic wall
alluvium across Frames 1–240 (100% native `.blend`, zero frame-change scripts):
  1. All 33 sequential snapshots (`u_k = k/32`, matching `SK_00`..`SK_32` on `Terrain_Block`)
     are baked as compact `FLOAT_VECTOR` point attributes (`m_rgb_00`..`m_rgb_32` and
     `m_geo_00`..`m_geo_32`).
  2. A native Geometry Nodes modifier (`GN_DynamicMasks`) evaluates AFTER Shape Keys,
     blending adjacent attribute snapshots with the EXACT same triangular weights as
     `animation_controller` (`w_k = max(0, 1 - |u_evo * 32 - k|)`), driven by a single
     keyframed `u_evo` modifier input.
  3. Only TWO evaluated attributes (`dyn_masks`, `dyn_geo`) are exposed to `Mat_Terrain`
     and `Mat_Block_Walls` — completely immune to EEVEE GPU `MAX_VERTEX_ATTRIBS` limits!
  4. Physical 3D overlays in `COL_ErosionDeposition`:
     - `Erosion_Arrow_0..3`: Crisp beveled 3D lateral erosion vector arrows tracking active
       concave outer cut banks (hidden in Stage 1, emerging in Stage 2, bold in Stages 3–4;
       central bend arrow smoothly retires to 0 as Stage-4 neck cutoff forms the oxbow lake).
     - `PointBar_Scroll_0..3`: Subtle sculptural 3D arcuate scroll-bar sand ridges on inner
       convex point bars (33 sequential Shape Keys, solidly embedded with zero Z-fighting).
     - `Alluvial_Plug_In`, `Alluvial_Plug_Out`: Solid low-profile Stage-4 alluvial cutoff
       sandbar plugs sealing the abandoned oxbow throats (33 sequential Shape Keys).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np

import animation_controller
import config
import materials


GN_MOD_NAME = "GN_DynamicMasks"
GN_TREE_NAME = "GN_DynamicMasks"

# 5 canonical meander cut-bank arrow loci:
#   0: upstream   -Y outer bank (-1.18*pi -> clear of red 'A' pin & unforeshortened in Cam_Main)
#   1: central    +Y hero bend  ( 0.00*pi -> detaches into oxbow lake in Stage 4)
#   2: downstream -Y outer bank (+0.94*pi -> crisp unforeshortened lateral vector past neck)
#   3: downstream +Y outer bank (+2.00*pi)
#   4: upstream   +Y outer bank (-2.00*pi)
BEND_PHASES: Tuple[Tuple[int, float, bool], ...] = (
    (0, -1.18 * math.pi, False),
    (1, 0.00 * math.pi, True),
    (2, +1.02 * math.pi, False),
    (3, +2.00 * math.pi, False),
    (4, -2.00 * math.pi, False),
)

# Exact bend centers for inner convex point-bar scroll ridges (psi_p = k*pi)
SCROLL_BEND_PHASES: Tuple[Tuple[int, float], ...] = (
    (0, -1.00 * math.pi),
    (1, 0.00 * math.pi),
    (2, +1.00 * math.pi),
    (3, +2.00 * math.pi),
    (4, -2.00 * math.pi),
)


# =============================================================================
# 1. COLLECTION & GEOMETRY NODE HELPERS (BLENDER 5.3.1 SAFE)
# =============================================================================

def _get_or_create_collection(name: str, scene: Optional[bpy.types.Scene] = None) -> bpy.types.Collection:
    if scene is None:
        scene = bpy.context.scene
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
    elif col.name not in scene.collection.children:
        scene.collection.children.link(col)
    return col


def _clear_collection(col: bpy.types.Collection) -> None:
    """Remove all existing objects in `col` and purge their orphaned meshes/shape keys."""
    objs = list(col.objects)
    mesh_data = []
    for obj in objs:
        if obj.type == "MESH" and obj.data is not None:
            mesh_data.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    for md in mesh_data:
        if md.users == 0:
            bpy.data.meshes.remove(md, do_unlink=True)


def _find_socket(sockets, sock_type: str, enabled_only: bool = True):
    """Locate the first socket matching `sock_type` (and enabled flag) cleanly across Blender 4.x/5.3."""
    for s in sockets:
        if s.type == sock_type and (not enabled_only or s.enabled):
            return s
    for s in sockets:
        if s.type == sock_type:
            return s
    raise RuntimeError(f"Socket of type '{sock_type}' not found in {[ (s.name, s.type, s.enabled) for s in sockets ]}")


def _gn_math(nt: bpy.types.NodeTree, op: str, a, b=None, loc: Tuple[float, float] = (0, 0)):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.location = loc
    if isinstance(a, bpy.types.NodeSocket):
        nt.links.new(a, n.inputs[0])
    else:
        n.inputs[0].default_value = float(a)
    if b is not None:
        if isinstance(b, bpy.types.NodeSocket):
            nt.links.new(b, n.inputs[1])
        else:
            n.inputs[1].default_value = float(b)
    return n.outputs[0]


def _gn_vec_scale(nt: bpy.types.NodeTree, vec_sock, scale_sock, loc: Tuple[float, float] = (0, 0)):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = "SCALE"
    n.location = loc
    vec_in = _find_socket(n.inputs, "VECTOR")
    sc_in = _find_socket(n.inputs, "VALUE")
    vec_out = _find_socket(n.outputs, "VECTOR")
    nt.links.new(vec_sock, vec_in)
    nt.links.new(scale_sock, sc_in)
    return vec_out


def _gn_vec_add(nt: bpy.types.NodeTree, vec_a, vec_b, loc: Tuple[float, float] = (0, 0)):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = "ADD"
    n.location = loc
    vec_ins = [s for s in n.inputs if s.type == "VECTOR" and s.enabled]
    nt.links.new(vec_a, vec_ins[0])
    nt.links.new(vec_b, vec_ins[1])
    return _find_socket(n.outputs, "VECTOR")


def _gn_named_vector_attr(nt: bpy.types.NodeTree, attr_name: str, loc: Tuple[float, float] = (0, 0)):
    n = nt.nodes.new("GeometryNodeInputNamedAttribute")
    n.data_type = "FLOAT_VECTOR"
    n.location = loc
    name_in = _find_socket(n.inputs, "STRING")
    name_in.default_value = attr_name
    return _find_socket(n.outputs, "VECTOR")


def _gn_store_vector_attr(
    nt: bpy.types.NodeTree,
    geom_sock,
    attr_name: str,
    val_sock,
    loc: Tuple[float, float] = (0, 0),
):
    n = nt.nodes.new("GeometryNodeStoreNamedAttribute")
    n.domain = "POINT"
    n.data_type = "FLOAT_VECTOR"
    n.location = loc
    nt.links.new(geom_sock, _find_socket(n.inputs, "GEOMETRY"))
    _find_socket(n.inputs, "STRING").default_value = attr_name
    nt.links.new(val_sock, _find_socket(n.inputs, "VECTOR"))
    return _find_socket(n.outputs, "GEOMETRY")


def _gn_pairwise_vec_sum(
    nt: bpy.types.NodeTree,
    socks: List[bpy.types.NodeSocket],
    x_start: float,
    y_base: float,
):
    """Reduce a list of VECTOR sockets via a balanced binary addition tree (depth ceil(log2(N)))."""
    cur = list(socks)
    level = 0
    while len(cur) > 1:
        nxt = []
        for i in range(0, len(cur), 2):
            if i + 1 < len(cur):
                nxt.append(
                    _gn_vec_add(
                        nt,
                        cur[i],
                        cur[i + 1],
                        loc=(x_start + level * 200.0, y_base - i * 45.0),
                    )
                )
            else:
                nxt.append(cur[i])
        cur = nxt
        level += 1
    return cur[0]


# =============================================================================
# 2. DYNAMIC 33-STEP GEOMORPHIC MASKS & GN_DynamicMasks ON Terrain_Block
# =============================================================================

def _build_gn_dynamic_masks_tree(num_steps: int) -> Tuple[bpy.types.NodeTree, bpy.types.Node]:
    """Create/rebuild `GN_DynamicMasks` GeometryNodeTree and return (node_tree, u_evo_value_node).

    Uses an internal keyframed `ShaderNodeValue` (`u_evo_val`) inside the GeometryNodeTree
    rather than `NodesModifier[socket_id]` IDProperties (which were removed in Blender 5.3).
    """
    ng = bpy.data.node_groups.get(GN_TREE_NAME)
    if ng is not None:
        if ng.animation_data is not None:
            ng.animation_data_clear()
        ng.nodes.clear()
        ng.interface.clear()
    else:
        ng = bpy.data.node_groups.new(GN_TREE_NAME, "GeometryNodeTree")

    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    g_in = ng.nodes.new("NodeGroupInput")
    g_in.location = (-1600, 0)
    g_out = ng.nodes.new("NodeGroupOutput")
    g_out.location = (2200, 0)

    u_val_node = ng.nodes.new("ShaderNodeValue")
    u_val_node.name = "u_evo_val"
    u_val_node.label = "u_evo"
    u_val_node.location = (-1600, -180)
    u_val_node.outputs[0].default_value = float(config.u_at_frame(config.FRAME_START))

    geom_in = _find_socket(g_in.outputs, "GEOMETRY")
    u_in = u_val_node.outputs[0]

    # s = u_evo * (num_steps - 1)
    s_sock = _gn_math(ng, "MULTIPLY", u_in, float(num_steps - 1), loc=(-1360, -140))

    rgb_terms: List[bpy.types.NodeSocket] = []
    geo_terms: List[bpy.types.NodeSocket] = []
    dem_terms: List[bpy.types.NodeSocket] = []

    for k in range(num_steps):
        y_row = 1200.0 - k * 165.0
        # w_k = max(0.0, 1.0 - abs(s - k))  (exact triangular tent matching animation_controller)
        diff = _gn_math(ng, "SUBTRACT", s_sock, float(k), loc=(-1120, y_row))
        adiff = _gn_math(ng, "ABSOLUTE", diff, loc=(-940, y_row))
        inv = _gn_math(ng, "SUBTRACT", 1.0, adiff, loc=(-760, y_row))
        w_k = _gn_math(ng, "MAXIMUM", inv, 0.0, loc=(-580, y_row))

        a_rgb = _gn_named_vector_attr(ng, f"m_rgb_{k:02d}", loc=(-580, y_row - 45.0))
        a_geo = _gn_named_vector_attr(ng, f"m_geo_{k:02d}", loc=(-580, y_row - 90.0))
        a_dem = _gn_named_vector_attr(ng, f"m_dem_{k:02d}", loc=(-580, y_row - 135.0))

        rgb_terms.append(_gn_vec_scale(ng, a_rgb, w_k, loc=(-320, y_row - 25.0)))
        geo_terms.append(_gn_vec_scale(ng, a_geo, w_k, loc=(-320, y_row - 75.0)))
        dem_terms.append(_gn_vec_scale(ng, a_dem, w_k, loc=(-320, y_row - 125.0)))

    sum_rgb = _gn_pairwise_vec_sum(ng, rgb_terms, x_start=40.0, y_base=1100.0)
    sum_geo = _gn_pairwise_vec_sum(ng, geo_terms, x_start=40.0, y_base=-1100.0)
    sum_dem = _gn_pairwise_vec_sum(ng, dem_terms, x_start=40.0, y_base=-3300.0)

    geom_1 = _gn_store_vector_attr(ng, geom_in, materials.ATTR_DYN_MASKS, sum_rgb, loc=(1520, 120))
    geom_2 = _gn_store_vector_attr(ng, geom_1, materials.ATTR_DYN_GEO, sum_geo, loc=(1780, 120))
    geom_3 = _gn_store_vector_attr(ng, geom_2, materials.ATTR_DYN_DEM, sum_dem, loc=(2040, 120))
    ng.links.new(geom_3, _find_socket(g_out.inputs, "GEOMETRY"))

    return ng, u_val_node


def setup_dynamic_terrain_masks(
    terrain_obj: Optional[bpy.types.Object] = None,
) -> Dict[str, object]:
    """Bake 33-step synchronized geomorphic attributes onto `Terrain_Block` and attach `GN_DynamicMasks`.

    Populates per-step `FLOAT_VECTOR` point attributes:
      - `m_rgb_00`..`m_rgb_32`: (erosion_mask, deposition_mask, floodplain_mask)
      - `m_geo_00`..`m_geo_32`: (z_bedrock_wall, wet_mask, plug_mask)
    and attaches the keyframed native Geometry Nodes modifier `GN_DynamicMasks` outputting
    `dyn_masks` and `dyn_geo` for `Mat_Terrain` and `Mat_Block_Walls`.
    """
    if terrain_obj is None:
        terrain_obj = bpy.data.objects.get(config.OBJ_TERRAIN)
    if terrain_obj is None or terrain_obj.type != "MESH":
        raise RuntimeError(f"Terrain object '{config.OBJ_TERRAIN}' not found or not a mesh.")

    mesh = terrain_obj.data
    n_verts = len(mesh.vertices)
    num_steps = int(terrain_obj.get("num_shape_steps", config.NUM_SHAPE_STEPS))

    # Remove stale attributes from previous runs (idempotent)
    stale_prefixes = (
        "m_rgb_",
        "m_geo_",
        "m_dem_",
        materials.ATTR_DYN_MASKS,
        materials.ATTR_DYN_GEO,
        materials.ATTR_DYN_DEM,
    )
    for attr_name in [a.name for a in mesh.attributes]:
        if attr_name.startswith(stale_prefixes):
            mesh.attributes.remove(mesh.attributes[attr_name])

    key_blocks = mesh.shape_keys.key_blocks if mesh.shape_keys is not None else None
    co_buf = np.empty(n_verts * 3, dtype=np.float32)

    for k in range(num_steps):
        u_k = k / float(max(num_steps - 1, 1))
        kb_name = f"SK_{k:02d}"
        if key_blocks is not None and kb_name in key_blocks:
            key_blocks[kb_name].data.foreach_get("co", co_buf)
        else:
            mesh.vertices.foreach_get("co", co_buf)

        co = co_buf.reshape((n_verts, 3))
        vx = co[:, 0].astype(np.float64)
        vy = co[:, 1].astype(np.float64)

        fld = config.evaluate_terrain_field(vx, vy, u_k)
        half_w, _, _ = config.channel_params(u_k)

        # Channel 1: (erosion_mask, deposition_mask, floodplain_mask)
        rgb_arr = np.empty((n_verts, 3), dtype=np.float32)
        rgb_arr[:, 0] = fld["erosion_mask"]
        rgb_arr[:, 1] = fld["deposition_mask"]
        rgb_arr[:, 2] = fld["floodplain_mask"]

        attr_rgb = mesh.attributes.new(name=f"m_rgb_{k:02d}", type="FLOAT_VECTOR", domain="POINT")
        attr_rgb.data.foreach_set("vector", rgb_arr.ravel())

        # Channel 2: (z_bedrock_wall, wet_mask, plug_mask)
        # Where alluvium thickness <= 0.04 (Stage 1 & uplands), shift z_bedrock_wall above surface
        # so vertical perimeter walls render pure clean bedrock with zero thin beige rim artifacts.
        alluv_thick = fld["z_terrain"] - fld["z_bedrock"]
        has_alluv = config.smootherstep(0.04, 0.12, alluv_thick)
        z_bedrock_wall = has_alluv * fld["z_bedrock"] + (1.0 - has_alluv) * (fld["z_terrain"] + 0.08)

        wet_river = (
            config.smootherstep(-0.035, 0.030, fld["z_water"] - fld["z_terrain"])
            * (1.0 - config.smootherstep(half_w * 1.10, half_w * 1.48, fld["dist_active"]))
        )
        wet_mask = np.clip(np.maximum(wet_river, fld["oxbow_mask"]), 0.0, 1.0)

        geo_arr = np.empty((n_verts, 3), dtype=np.float32)
        geo_arr[:, 0] = z_bedrock_wall
        geo_arr[:, 1] = wet_mask
        geo_arr[:, 2] = fld["plug_mask"]

        attr_geo = mesh.attributes.new(name=f"m_geo_{k:02d}", type="FLOAT_VECTOR", domain="POINT")
        attr_geo.data.foreach_set("vector", geo_arr.ravel())

        # Channel 3: (rock_slope_mask, gully_mask, terrace_mask) from physical DEM terrain field
        dem_arr = np.empty((n_verts, 3), dtype=np.float32)
        dem_arr[:, 0] = fld["rock_slope_mask"] if "rock_slope_mask" in fld else 0.0
        dem_arr[:, 1] = fld["gully_mask"] if "gully_mask" in fld else 0.0
        dem_arr[:, 2] = fld["terrace_mask"] if "terrace_mask" in fld else 0.0

        attr_dem = mesh.attributes.new(name=f"m_dem_{k:02d}", type="FLOAT_VECTOR", domain="POINT")
        attr_dem.data.foreach_set("vector", dem_arr.ravel())

    # Remove old modifier before rebuilding
    old_mod = terrain_obj.modifiers.get(GN_MOD_NAME)
    if old_mod is not None:
        terrain_obj.modifiers.remove(old_mod)

    ng, u_val_node = _build_gn_dynamic_masks_tree(num_steps)
    mod = terrain_obj.modifiers.new(name=GN_MOD_NAME, type="NODES")
    mod.node_group = ng

    # Keyframe `u_evo_val` inside GN_DynamicMasks (100% native .blend, exact S-curve sync)
    u_out_sock = u_val_node.outputs[0]
    sample_frames = animation_controller.get_timeline_sample_frames()
    for frame in sample_frames:
        u_out_sock.default_value = float(config.u_at_frame(frame))
        u_out_sock.keyframe_insert(data_path="default_value", frame=frame)

    animation_controller.set_fcurve_interpolation(ng.animation_data, interpolation="LINEAR")
    u_out_sock.default_value = float(config.u_at_frame(bpy.context.scene.frame_current))

    return {
        "terrain_obj": terrain_obj.name,
        "modifier": mod.name,
        "u_driver_node": u_val_node.name,
        "num_steps": num_steps,
        "num_verts": n_verts,
        "keyframes": len(sample_frames),
    }


# =============================================================================
# 3. 3D LATERAL EROSION VECTOR ARROWS (Erosion_Arrow_0..3)
# =============================================================================

def _create_erosion_arrow_mesh(name: str) -> bpy.types.Mesh:
    """Build a crisp, museum-grade 3D beveled vector arrow pointing along local +X.

    Unit length 1.0 BU (tail at X=0.0, tip at X=1.0), subtle raised ridge crest on top
    so grazing daylight catches clean crisp facets on both sides.
    """
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # 2D arrow contour in XY (CCW): sleek notched chevron head + tapered shaft
    outline = [
        (0.00, -0.068),
        (0.56, -0.082),
        (0.50, -0.215),
        (1.00, 0.000),
        (0.50, +0.215),
        (0.56, +0.082),
        (0.00, +0.068),
    ]
    z_bot = -0.036
    z_top = +0.036
    z_ridge = +0.062

    bot_verts = [bm.verts.new((x, y, z_bot)) for (x, y) in outline]
    top_verts = [bm.verts.new((x, y, z_top)) for (x, y) in outline]

    # Spine ridge vertices for architectural beveled top facets
    v_tail_mid = bm.verts.new((0.03, 0.0, z_ridge))
    v_neck_mid = bm.verts.new((0.58, 0.0, z_ridge))
    v_tip_top = top_verts[3]

    # Bottom flat face (reversed winding for outward -Z normal)
    bm.faces.new(list(reversed(bot_verts)))

    # Vertical side perimeter quads
    n_out = len(outline)
    for i in range(n_out):
        j = (i + 1) % n_out
        bm.faces.new((bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]))

    # Beveled faceted top faces around the raised spine
    # Shaft back cap & left/right bevel strips
    bm.faces.new((top_verts[0], v_tail_mid, top_verts[6]))
    bm.faces.new((top_verts[0], top_verts[1], v_neck_mid, v_tail_mid))
    bm.faces.new((top_verts[6], v_tail_mid, v_neck_mid, top_verts[5]))
    # Head wings & tip facets
    bm.faces.new((top_verts[1], top_verts[2], v_tip_top, v_neck_mid))
    bm.faces.new((top_verts[5], v_neck_mid, v_tip_top, top_verts[4]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Crisp flat architectural shading on beveled vector arrow facets
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()
    return mesh


def _eval_cut_bank_apex(u: float, psi_target: float, is_central_loop: bool) -> Optional[Dict[str, float]]:
    """Evaluate exact outer cut-bank crest position, outward normal, and erosion strength at `psi_target`."""
    cl = config.compute_centerline(u)
    half_w, _, _ = config.channel_params(u)
    stage_ramp = config.smootherstep_scalar(0.12, 0.62, u)
    oxbow_alpha = float(cl["oxbow_alpha"])

    psi_p = cl["psi_p"]
    idx = int(np.argmin(np.abs(psi_p - psi_target)))
    cx = float(cl["x"][idx])
    cy = float(cl["y"][idx])
    if cx < config.X_MIN + 0.9 or cx > config.X_MAX - 0.9:
        return None

    th = float(cl["theta"][idx])
    kp = float(cl["kappa"][idx])
    curv_mag = abs(math.tanh(1.65 * kp))
    if curv_mag < 0.04:
        return None

    sign_out = -1.0 if kp > 0.0 else 1.0
    nx = sign_out * (-math.sin(th))
    ny = sign_out * (math.cos(th))

    bx = cx + (half_w * 1.08) * nx
    by = cy + (half_w * 1.08) * ny
    fld = config.evaluate_terrain_field(np.array([bx]), np.array([by]), u)
    bz = float(fld["z_terrain"][0])

    active_fac = (1.0 - oxbow_alpha) if is_central_loop else 1.0
    strength = float(max(0.0, min(1.0, stage_ramp * curv_mag * active_fac)))
    return {"x": bx, "y": by, "z": bz, "nx": nx, "ny": ny, "kappa": kp, "strength": strength}


def build_erosion_arrows(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Create and animate 5 crisp 3D lateral-erosion arrows (`Erosion_Arrow_0..4`).

    Behavior across timeline:
    - Stage 1 (F1–42, u=0.00): scale = 0 (hidden; vertical incision dominates).
    - Stage 2 (F66–107): emerges to moderate scale (~0.84 BU) as lateral erosion begins.
    - Stage 3 (F131–172): full bold scale (~1.16 BU) migrating smoothly with cut banks.
    - Stage 4 (F196–240): active bends 0, 2, 3, 4 remain strong on active outer banks, while
      `Erosion_Arrow_1` (abandoned central oxbow loop) smoothly shrinks to 0 during neck cutoff.
    """
    mat_arrow = materials.get_material("erosion_arrow")
    sample_frames = animation_controller.get_timeline_sample_frames()

    arrow_objs: List[bpy.types.Object] = []

    for bend_id, psi_target, is_central_loop in BEND_PHASES:
        obj_name = f"Erosion_Arrow_{bend_id}"
        mesh = _create_erosion_arrow_mesh(f"{obj_name}_Mesh")
        mesh.materials.append(mat_arrow)

        obj = bpy.data.objects.new(obj_name, mesh)
        obj.rotation_mode = "XYZ"
        col.objects.link(obj)

        prev_yaw: Optional[float] = None
        last_pos = (0.0, 0.0, 0.5)
        last_rot = (0.0, 0.0, 0.0)

        for frame in sample_frames:
            u = config.u_at_frame(frame)
            site = _eval_cut_bank_apex(u, psi_target, is_central_loop)

            if site is None:
                sc = 0.0
                pos = last_pos
                rot = last_rot
            else:
                nx = float(site["nx"])
                ny = float(site["ny"])
                strength = float(site["strength"])

                yaw = math.atan2(ny, nx)
                if prev_yaw is not None:
                    while yaw - prev_yaw > math.pi:
                        yaw -= 2.0 * math.pi
                    while yaw - prev_yaw < -math.pi:
                        yaw += 2.0 * math.pi
                prev_yaw = yaw

                if strength <= 0.015:
                    sc = 0.0
                else:
                    vis = config.smootherstep_scalar(0.015, 0.20, strength)
                    # Mild visual-length compensation for foreground -Y arrows pointing toward Cam_Main
                    foreshort_boost = 1.14 if ny < -0.75 else 1.0
                    sc = vis * (0.72 + 0.52 * strength) * foreshort_boost

                # Span length used to guarantee collision-free terrain clearance across shaft & head wings
                span_len = max(sc, 0.65)
                tail_x = float(site["x"]) + 0.06 * nx
                tail_y = float(site["y"]) + 0.06 * ny

                # Sample terrain Z along 7 shaft points + arrowhead wing tips (+/-0.24*span_len)
                ts_shaft = np.linspace(0.0, 1.0, 7, dtype=np.float64)
                perp_x, perp_y = -ny, nx
                wing_t = np.array([0.52, 0.52], dtype=np.float64)
                wing_off = np.array([-0.24 * span_len, +0.24 * span_len], dtype=np.float64)

                sx = np.concatenate([
                    tail_x + ts_shaft * span_len * nx,
                    tail_x + wing_t * span_len * nx + wing_off * perp_x,
                ])
                sy = np.concatenate([
                    tail_y + ts_shaft * span_len * ny,
                    tail_y + wing_t * span_len * ny + wing_off * perp_y,
                ])
                ts_all = np.concatenate([ts_shaft, wing_t])

                sx = np.clip(sx, config.X_MIN + 0.08, config.X_MAX - 0.08)
                sy = np.clip(sy, config.Y_MIN + 0.08, config.Y_MAX - 0.08)
                fld = config.evaluate_terrain_field(sx, sy, u)
                zs = fld["z_terrain"]

                slope = float(zs[6] - zs[0]) / max(span_len, 0.25)
                # Keep foreground (-Y) lateral erosion arrows strictly horizontal (pitch=0) so they
                # never foreshorten down Cam_Main's +34° line of sight; gently pitch back (+Y) arrows.
                if ny < 0.0:
                    pitch = 0.0
                else:
                    pitch = -math.atan(max(-0.10, min(0.18, slope)))

                # Exact Z clearance so tail, shaft, head wings, and tip all hover >= +0.18 BU above terrain
                z_rel = -ts_all * span_len * math.sin(pitch)
                z_base = float(np.max(zs - z_rel)) + 0.18

                pos = (tail_x, tail_y, z_base)
                rot = (0.0, pitch, yaw)
                last_pos = pos
                last_rot = rot

            obj.location = pos
            obj.rotation_euler = rot
            obj.scale = (sc, sc, sc)

            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)

        animation_controller.set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR")
        arrow_objs.append(obj)

    return arrow_objs


# =============================================================================
# 4. SCULPTURAL 3D POINT-BAR SCROLL RIDGES & STAGE-4 ALLUVIAL CUTOFF PLUGS
# =============================================================================

def _build_arc_ridge_topology(
    n_rings: int,
    n_len: int,
    n_prof: int,
) -> Tuple[List[Tuple[int, ...]], int]:
    """Return quad/tri face indices for `n_rings` closed solid rounded-arch scroll ridges."""
    faces: List[Tuple[int, ...]] = []
    verts_per_ring = n_len * n_prof
    for r in range(n_rings):
        base = r * verts_per_ring
        for i in range(n_len - 1):
            row0 = base + i * n_prof
            row1 = base + (i + 1) * n_prof
            for j in range(n_prof):
                jn = (j + 1) % n_prof
                faces.append((row0 + j, row1 + j, row1 + jn, row0 + jn))
        # End caps
        cap0 = tuple(base + j for j in reversed(range(n_prof)))
        cap1 = tuple(base + (n_len - 1) * n_prof + j for j in range(n_prof))
        faces.append(cap0)
        faces.append(cap1)
    return faces, n_rings * verts_per_ring


def _eval_pointbar_scroll_coords(
    psi_center: float,
    u: float,
    ring_mults: Sequence[float] = (1.22, 1.72),
    n_len: int = 21,
    n_prof: int = 6,
) -> np.ndarray:
    """Evaluate 3D vertex coordinates for 2 concentric solid inner-bank scroll-bar ridges at `u`.

    Guaranteed zero Z-fighting and zero water piercing:
    - Ridge bottom plunges -0.10 BU inside terrain.
    - Ridge crest emerges gently (+0.026 BU) strictly where terrain is dry (`z_t > z_w + 0.04`)
      and `deposition_mask` is active; otherwise sinks cleanly -0.18 BU underground.
    """
    cl = config.compute_centerline(u)
    half_w, _, _ = config.channel_params(u)
    psi_p = cl["psi_p"]
    stage_ramp = config.smootherstep_scalar(0.14, 0.62, u)

    psis = np.linspace(psi_center - 0.34 * math.pi, psi_center + 0.34 * math.pi, n_len, dtype=np.float64)
    cx = np.interp(psis, psi_p, cl["x"])
    cy = np.interp(psis, psi_p, cl["y"])
    th = np.interp(psis, psi_p, np.unwrap(cl["theta"]))
    kp = np.interp(psis, psi_p, cl["kappa"])

    # Inner convex bank direction = +sign(kappa) * left_normal
    sign_in = 1.0 if float(kp[n_len // 2]) > 0.0 else -1.0
    nx = sign_in * (-np.sin(th))
    ny = sign_in * (np.cos(th))

    # Longitudinal smooth crescent envelope (0 at tips -> 1 at bend apex)
    t_len = np.linspace(0.0, 1.0, n_len, dtype=np.float64)
    env_len = np.sin(np.pi * t_len) ** 1.25

    # Closed rounded-arch profile: local lateral offset [-1..+1] and height factor (bottom=-1, crest=+1)
    # 6 profile points around perimeter (CCW looking along +arc):
    prof_lat = np.array([-1.0, -0.58, 0.0, +0.58, +1.0, 0.0], dtype=np.float64)
    prof_up = np.array([-0.55, +0.62, +1.0, +0.62, -0.55, -1.0], dtype=np.float64)
    ridge_hw = 0.165 * (0.85 + 0.25 * u)

    n_rings = len(ring_mults)
    coords = np.empty((n_rings * n_len * n_prof, 3), dtype=np.float32)

    out_idx = 0
    for r_i, mult in enumerate(ring_mults):
        # Centerline of this scroll rib
        rx = np.clip(cx + mult * half_w * nx, config.X_MIN + 0.12, config.X_MAX - 0.12)
        ry = np.clip(cy + mult * half_w * ny, config.Y_MIN + 0.12, config.Y_MAX - 0.12)

        # Build all (n_len, n_prof) XY positions first so we can query exact terrain Z in 1 vectorized call
        px = np.clip(rx[:, None] + (ridge_hw * prof_lat[None, :]) * nx[:, None], config.X_MIN + 0.08, config.X_MAX - 0.08)
        py = np.clip(ry[:, None] + (ridge_hw * prof_lat[None, :]) * ny[:, None], config.Y_MIN + 0.08, config.Y_MAX - 0.08)

        fld = config.evaluate_terrain_field(px, py, u)
        zt = fld["z_terrain"]
        zw = fld["z_water"]
        dep = fld["deposition_mask"]

        # Dry & deposition-gated exposure factor (0 on Stage 1 or if cutoff chute slices this bar!)
        dry_gate = config.smootherstep(0.035, 0.095, zt - zw)
        dep_gate = config.smootherstep(0.15, 0.55, dep)
        ring_gain = 1.0 if r_i == 0 else 0.80
        expose = stage_ramp * ring_gain * env_len[:, None] * dry_gate * dep_gate

        # Exposed crest rises +0.022 BU proud of sandbar; bottom & unexposed segments dive safely below terrain
        crest_h = 0.022 * expose
        base_drop = -0.10 - 0.14 * (1.0 - expose)
        pz = np.where(
            prof_up[None, :] > 0.0,
            zt + base_drop * (1.0 - expose) + crest_h * prof_up[None, :],
            zt + base_drop + 0.02 * prof_up[None, :],
        )
        # Hard safety guard: never poke above water where wet!
        pz = np.where(zt < zw + 0.03, np.minimum(pz, zt - 0.12), pz)

        n_chunk = n_len * n_prof
        coords[out_idx : out_idx + n_chunk, 0] = px.ravel()
        coords[out_idx : out_idx + n_chunk, 1] = py.ravel()
        coords[out_idx : out_idx + n_chunk, 2] = pz.ravel()
        out_idx += n_chunk

    return coords


def build_pointbar_scroll_ridges(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build 4 synchronized 3D point-bar scroll-bar ridge objects (`PointBar_Scroll_0..3`)."""
    mat_sand = materials.get_material("pointbar_ridge")
    num_steps = config.NUM_SHAPE_STEPS
    n_rings, n_len, n_prof = 2, 21, 6
    faces, _ = _build_arc_ridge_topology(n_rings, n_len, n_prof)

    objs: List[bpy.types.Object] = []
    for bend_id, psi_center in SCROLL_BEND_PHASES:
        obj_name = f"PointBar_Scroll_{bend_id}"
        mesh = bpy.data.meshes.new(f"{obj_name}_Mesh")
        co0 = _eval_pointbar_scroll_coords(psi_center, 0.0, n_len=n_len, n_prof=n_prof)
        mesh.from_pydata(co0.tolist(), [], faces)

        # Ensure clean outward normals via bmesh (Blender 5.3 safe, no calc_normals)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()

        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.materials.append(mat_sand)
        mesh.update()

        obj = bpy.data.objects.new(obj_name, mesh)
        col.objects.link(obj)

        obj.shape_key_add(name="Basis", from_mix=False)
        for k in range(num_steps):
            u_k = config.SHAPE_KEY_U_VALUES[k]
            co_k = _eval_pointbar_scroll_coords(psi_center, u_k, n_len=n_len, n_prof=n_prof)
            kb = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
            kb.data.foreach_set("co", co_k.ravel())

        obj["num_shape_steps"] = num_steps
        animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)
        objs.append(obj)

    return objs


def _build_mound_topology(n_rad: int, n_ang: int) -> Tuple[List[Tuple[int, ...]], np.ndarray, np.ndarray]:
    """Return closed low-profile sandbar dome mesh topology (top dome + flat embedded underside)."""
    # Rings r=0 (apex center) + rings 1..n_rad on top, plus bottom ring n_rad and bottom center
    rs = np.linspace(0.0, 1.0, n_rad + 1, dtype=np.float64)
    ang = np.linspace(0.0, 2.0 * math.pi, n_ang, endpoint=False, dtype=np.float64)

    # Vertex layout:
    #   0                       : top center
    #   1 .. n_rad*n_ang        : top rings (r = 1..n_rad)
    #   1 + n_rad*n_ang         : bottom center
    uv_r = [0.0]
    uv_a = [0.0]
    for r_i in range(1, n_rad + 1):
        for a_val in ang:
            uv_r.append(float(rs[r_i]))
            uv_a.append(float(a_val))
    uv_r.append(0.0)
    uv_a.append(0.0)

    faces: List[Tuple[int, ...]] = []
    # Top center fan
    for j in range(n_ang):
        jn = (j + 1) % n_ang
        faces.append((0, 1 + j, 1 + jn))
    # Top concentric quads
    for r_i in range(1, n_rad):
        row0 = 1 + (r_i - 1) * n_ang
        row1 = 1 + r_i * n_ang
        for j in range(n_ang):
            jn = (j + 1) % n_ang
            faces.append((row0 + j, row1 + j, row1 + jn, row0 + jn))
    # Bottom cap closing outer rim to bottom center
    bot_center = 1 + n_rad * n_ang
    outer_row = 1 + (n_rad - 1) * n_ang
    for j in range(n_ang):
        jn = (j + 1) % n_ang
        faces.append((bot_center, outer_row + jn, outer_row + j))

    return faces, np.array(uv_r, dtype=np.float64), np.array(uv_a, dtype=np.float64)


def _eval_alluvial_plug_coords(
    is_outlet: bool,
    u: float,
    uv_r: np.ndarray,
    uv_a: np.ndarray,
) -> np.ndarray:
    """Evaluate 3D vertex positions for a Stage-4 alluvial cutoff plug sandbar mound."""
    cl = config.compute_centerline(u)
    half_w, _, _ = config.channel_params(u)
    plug_alpha = float(cl["plug_alpha"])

    pidx = int(cl["idx_plug_out"] if is_outlet else cl["idx_plug_in"])
    cx = float(cl["x"][pidx])
    cy = float(cl["y"][pidx])
    th = float(cl["theta"][pidx])

    tx, ty = math.cos(th), math.sin(th)
    nx, ny = -ty, tx

    # Elongated slightly along the plugged throat axis to visually seal the abandoned channel
    rad_along = half_w * 1.35
    rad_across = half_w * 1.05
    local_u = uv_r * np.cos(uv_a) * rad_along
    local_v = uv_r * np.sin(uv_a) * rad_across

    px = np.clip(cx + local_u * tx + local_v * nx, config.X_MIN + 0.08, config.X_MAX - 0.08)
    py = np.clip(cy + local_u * ty + local_v * ny, config.Y_MIN + 0.08, config.Y_MAX - 0.08)

    fld = config.evaluate_terrain_field(px, py, u)
    zt = fld["z_terrain"]
    zw = fld["z_water"]

    # Broad gentle sandbar crown: +0.024 BU across sealed throat tapering smoothly underground at perimeter
    dome = np.cos(0.5 * math.pi * uv_r) ** 1.15
    dry_gate = config.smootherstep(0.03, 0.10, zt - zw)
    expose = plug_alpha * dry_gate

    pz = zt - 0.36 * (1.0 - expose) + expose * (-0.045 + 0.069 * dome)
    # Bottom center vertex (last index) stays anchored below surface
    pz[-1] = float(zt[-1]) - 0.36
    # Never poke above water if still open channel (Stages 1–3)
    if plug_alpha < 0.05:
        pz = np.minimum(pz, zt - 0.30)

    coords = np.column_stack((px, py, pz)).astype(np.float32)
    return coords


def build_alluvial_cutoff_plugs(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build Stage-4 alluvial cutoff plug sandbar objects (`Alluvial_Plug_In`, `Alluvial_Plug_Out`)."""
    mat_sand = materials.get_material("pointbar_ridge")
    num_steps = config.NUM_SHAPE_STEPS
    faces, uv_r, uv_a = _build_mound_topology(n_rad=5, n_ang=18)

    objs: List[bpy.types.Object] = []
    for name, is_outlet in (("Alluvial_Plug_In", False), ("Alluvial_Plug_Out", True)):
        mesh = bpy.data.meshes.new(f"{name}_Mesh")
        co0 = _eval_alluvial_plug_coords(is_outlet, 0.0, uv_r, uv_a)
        mesh.from_pydata(co0.tolist(), [], faces)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()

        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.materials.append(mat_sand)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)

        obj.shape_key_add(name="Basis", from_mix=False)
        for k in range(num_steps):
            u_k = config.SHAPE_KEY_U_VALUES[k]
            co_k = _eval_alluvial_plug_coords(is_outlet, u_k, uv_r, uv_a)
            kb = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
            kb.data.foreach_set("co", co_k.ravel())

        obj["num_shape_steps"] = num_steps
        animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)
        objs.append(obj)

    return objs


# =============================================================================
# 5. MAIN ENTRY POINT & VERIFICATION HELPER
# =============================================================================

def build_erosion_deposition(
    terrain_obj: Optional[bpy.types.Object] = None,
    collection: Optional[bpy.types.Collection] = None,
) -> Dict[str, object]:
    """Build all dynamic erosion/deposition masks, materials, 3D arrows, scroll ridges, and plugs.

    Idempotent: clears `COL_ErosionDeposition`, rebuilds `materials`, updates `Terrain_Block`
    dynamic attributes + `GN_DynamicMasks` modifier, and populates all 3D visual overlays.
    """
    col = collection or _get_or_create_collection(config.COL_EROSION_DEPOSITION)
    _clear_collection(col)

    # Ensure all canonical PBR materials exist and bind Terrain_Block slots
    mats = materials.assign_scene_materials()

    mask_info = setup_dynamic_terrain_masks(terrain_obj=terrain_obj)
    arrows = build_erosion_arrows(col)
    scrolls = build_pointbar_scroll_ridges(col)
    plugs = build_alluvial_cutoff_plugs(col)

    print(
        f"[erosion_deposition] Ready: {len(mats)} materials, GN_DynamicMasks "
        f"({mask_info['num_steps']} steps, {mask_info['keyframes']} keys), "
        f"{len(arrows)} erosion arrows, {len(scrolls)} point-bar scroll sets, {len(plugs)} alluvial plugs."
    )
    return {
        "collection": col.name,
        "materials_count": len(mats),
        "dynamic_masks": mask_info,
        "erosion_arrows": [o.name for o in arrows],
        "pointbar_scrolls": [o.name for o in scrolls],
        "alluvial_plugs": [o.name for o in plugs],
    }


def verify_dynamic_masks(
    terrain_obj: Optional[bpy.types.Object] = None,
    scene: Optional[bpy.types.Scene] = None,
    frames: Optional[Sequence[int]] = None,
) -> List[Dict[str, object]]:
    """Evaluate the depsgraph across canonical + transition frames and assert dynamic sync invariants."""
    if scene is None:
        scene = bpy.context.scene
    if terrain_obj is None:
        terrain_obj = bpy.data.objects.get(config.OBJ_TERRAIN)
    if terrain_obj is None:
        raise RuntimeError(f"Terrain object '{config.OBJ_TERRAIN}' not found.")
    if frames is None:
        frames = sorted(set(config.CANONICAL_FRAMES.values()) | set(config.TRANSITION_CHECK_FRAMES))

    orig_frame = scene.frame_current
    report: List[Dict[str, object]] = []

    try:
        for f in frames:
            scene.frame_set(int(f))
            depsgraph = bpy.context.evaluated_depsgraph_get()
            eval_obj = terrain_obj.evaluated_get(depsgraph)
            eval_mesh = eval_obj.to_mesh()
            try:
                attr_m = eval_mesh.attributes.get(materials.ATTR_DYN_MASKS)
                attr_g = eval_mesh.attributes.get(materials.ATTR_DYN_GEO)
                assert attr_m is not None, f"Missing evaluated attribute '{materials.ATTR_DYN_MASKS}' at F{f}"
                assert attr_g is not None, f"Missing evaluated attribute '{materials.ATTR_DYN_GEO}' at F{f}"

                n_v = len(eval_mesh.vertices)
                m_buf = np.empty(n_v * 3, dtype=np.float32)
                g_buf = np.empty(n_v * 3, dtype=np.float32)
                attr_m.data.foreach_get("vector", m_buf)
                attr_g.data.foreach_get("vector", g_buf)
                m_xyz = m_buf.reshape((n_v, 3))
                g_xyz = g_buf.reshape((n_v, 3))

                arrow_scales = {}
                for b_id, _, _ in BEND_PHASES:
                    ao = bpy.data.objects.get(f"Erosion_Arrow_{b_id}")
                    if ao is not None:
                        arrow_scales[b_id] = round(float(ao.scale[0]), 3)

                entry = {
                    "frame": int(f),
                    "u": round(config.u_at_frame(f), 4),
                    "erosion_max": round(float(m_xyz[:, 0].max()), 4),
                    "deposition_max": round(float(m_xyz[:, 1].max()), 4),
                    "floodplain_max": round(float(m_xyz[:, 2].max()), 4),
                    "plug_max": round(float(g_xyz[:, 2].max()), 4),
                    "z_bed_min": round(float(g_xyz[:, 0].min()), 3),
                    "z_bed_max": round(float(g_xyz[:, 0].max()), 3),
                    "arrow_scales": arrow_scales,
                }
                report.append(entry)

                # Hard scientific assertions
                if f == config.CANONICAL_FRAMES[1]:
                    assert entry["erosion_max"] < 1e-4, f"Stage 1 must have 0 erosion mask, got {entry['erosion_max']}"
                    assert entry["deposition_max"] < 1e-4, f"Stage 1 must have 0 deposition mask, got {entry['deposition_max']}"
                    assert entry["floodplain_max"] < 1e-4, f"Stage 1 must have 0 floodplain mask, got {entry['floodplain_max']}"
                    assert all(sc == 0.0 for sc in arrow_scales.values()), f"Stage 1 arrows must be hidden: {arrow_scales}"
                elif f == config.CANONICAL_FRAMES[3]:
                    assert entry["erosion_max"] > 0.90, f"Stage 3 erosion mask too weak: {entry['erosion_max']}"
                    assert entry["deposition_max"] > 0.90, f"Stage 3 deposition mask too weak: {entry['deposition_max']}"
                    assert arrow_scales.get(1, 0.0) > 0.85, f"Stage 3 central cut-bank arrow missing: {arrow_scales}"
                elif f == config.CANONICAL_FRAMES[4]:
                    assert entry["plug_max"] > 0.90, f"Stage 4 alluvial plug mask missing: {entry['plug_max']}"
                    assert arrow_scales.get(1, 1.0) == 0.0, f"Stage 4 cutoff bend arrow must retire to 0: {arrow_scales}"
                    assert arrow_scales.get(2, 0.0) > 0.80, f"Stage 4 active bend arrow missing: {arrow_scales}"
            finally:
                eval_obj.to_mesh_clear()
    finally:
        scene.frame_set(orig_frame)

    return report
