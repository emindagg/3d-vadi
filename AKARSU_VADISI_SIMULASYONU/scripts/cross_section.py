"""
cross_section.py — Terrain Surface A–A' Section Line & Dynamic 3D Cross-Section Profile Panel.

Creates and animates all cross-section geometry inside `COL_CrossSection`:
1. `Section_Line_AA`:
   - Crisp, raised 3D beveled crimson bar draped directly on the deforming terrain & water
     surface (`max(z_terrain, z_water_visible) + 0.024 BU`) along `X = config.X_SECTION` (`0.80`),
     spanning from `A` (`Y = -6.65`) to `A'` (`Y = +6.65`) with 33 synchronized Shape Keys
     (`SK_00`..`SK_32`) driven by `animation_controller.animate_sequential_shape_keys`.
   - Clean animated vertical end markers `Section_Marker_A` and `Section_Marker_Ap` with
     billboarded high-contrast `"A"` / `"A'"` Unicode badges tracking the lowering valley rims.
2. `CrossSection_Panel_Root` (Museum/Textbook Dynamic 3D Cross-Section Diagram):
   - Positioned at the studio-verified transform (`PANEL_CONFIG`, exposed via
     `get_panel_transform()` for `camera_lighting.py` and `educational_labels.py`):
     `loc=(9.6, 10.0, 6.3)`, `rot_z=+28.0°` (local `-Y` normal pointing directly toward `Cam_Main`),
     `width=8.6 BU`, `height=4.3 BU`.
   - Architectural backing plate + dark border frame + clean elevation grid (`-100m..300m`).
   - 33-step Shape-Keyed stratigraphic fill polygons (explicit `-Y`-facing flat quads, zero Z-fighting):
       * `CrossSection_Bedrock_Fill` (`Mat_CrossSection_Bedrock`)
       * `CrossSection_Alluvium_Fill` (`Mat_CrossSection_Alluvium`)
       * `CrossSection_Water_Fill` (`Mat_CrossSection_Water` — active river + Stage-4 oxbow lake)
       * `CrossSection_Profile_Stroke` (`Mat_CrossSection_Stroke` — uniform-thickness surface contour)
   - Crisp Unicode Turkish annotations (`A`, `A'`, `0 m..300 m`, legend: `Ana Kaya`, `Alüvyon`,
     `Akarsu / Göl`) loaded via `config.resolve_turkish_font(bold=True)` (never `Bfont`).

Compatible with Blender 5.3.1 (Slotted Actions safe; zero deprecated mesh/material calls).
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

import animation_controller
import config


# =============================================================================
# 1. SHARED PANEL TRANSFORM & DIAGRAM LAYOUT CONSTANTS
# =============================================================================

PANEL_CONFIG: Dict[str, object] = {
    "root_name": config.OBJ_PANEL_ROOT,
    "location": tuple(config.PANEL_DEFAULT_TRANSFORM["location"]),
    "rot_z_deg": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_deg"]),
    "rot_z_rad": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_rad"]),
    "width": float(config.PANEL_DEFAULT_TRANSFORM["width"]),
    "height": float(config.PANEL_DEFAULT_TRANSFORM["height"]),
}


def get_panel_transform() -> Dict[str, object]:
    """Return exact world-space framing & axis vectors of `CrossSection_Panel_Root`.

    Consumed by `camera_lighting.py` (to position orthographic `Cam_CrossSection`) and
    `educational_labels.py` (to anchor the `A–A' Vadi Enine Kesiti` header directly above).
    """
    loc = tuple(float(v) for v in PANEL_CONFIG["location"])
    rot_z_deg = float(PANEL_CONFIG["rot_z_deg"])
    rot_z_rad = float(PANEL_CONFIG["rot_z_rad"])
    width = float(PANEL_CONFIG["width"])
    height = float(PANEL_CONFIG["height"])

    # For local -Y front face normal rotated by +rot_z around +Z:
    #   R_z(theta) * (0, -1, 0) = (+sin(theta), -cos(theta), 0)
    #   R_z(theta) * (1,  0, 0) = (+cos(theta), +sin(theta), 0)
    normal = (math.sin(rot_z_rad), -math.cos(rot_z_rad), 0.0)
    right = (math.cos(rot_z_rad), math.sin(rot_z_rad), 0.0)
    up = (0.0, 0.0, 1.0)

    return {
        "root_name": str(PANEL_CONFIG["root_name"]),
        "location": loc,
        "center_world": loc,
        "rot_z_deg": rot_z_deg,
        "rot_z_rad": rot_z_rad,
        "width": width,
        "height": height,
        "normal": normal,
        "right": right,
        "up": up,
        "top_center_world": (loc[0], loc[1], loc[2] + 0.5 * height),
        "bottom_center_world": (loc[0], loc[1], loc[2] - 0.5 * height),
    }


# Terrain A–A' surface line bounds (aligned with config.get_feature_anchors section_A / section_Ap)
SECTION_Y_A = config.Y_MIN + 0.35    # -6.65 BU (front-left rim, A)
SECTION_Y_AP = config.Y_MAX - 0.35   # +6.65 BU (back-right rim, A')
N_LINE_SAMPLES = 241
LINE_HOVER_Z = 0.026
LINE_HALF_WIDTH_BOT = 0.052
LINE_HALF_WIDTH_TOP = 0.038
LINE_HEIGHT = 0.044

# Cross-section panel plot area (in local panel coordinates: X in [-4.3, +4.3], Z in [-2.15, +2.15])
N_PROF_SAMPLES = 241
PLOT_X_MIN = -3.18
PLOT_X_MAX = +3.86
PLOT_Z_MIN = -1.28
PLOT_Z_MAX = +1.84

# World elevation range mapped into the plot vertical span (~1.35x vertical exaggeration)
Z_WORLD_MIN = -1.35
Z_WORLD_MAX = +3.25

# Distinct front-to-back local Y planes (local -Y faces viewer; guarantees zero Z-fighting)
Y_BACKING_FRONT = 0.000
Y_BACKING_BACK = +0.140
Y_GRID = -0.010
Y_BEDROCK = -0.022
Y_ALLUVIUM = -0.026
Y_WATER = -0.030
Y_WATER_HIDDEN = +0.030   # Tucked safely behind solid backing face for dry columns
Y_STROKE = -0.040
Y_TEXT = -0.044


# =============================================================================
# 2. COLLECTION, FONT & MATERIAL HELPERS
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
    roughness: float = 0.72,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Return existing material from `materials.py` or build a clean PBR fallback."""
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
        if emission_strength > 0.0:
            em_col = bsdf.inputs.get("Emission Color")
            em_str = bsdf.inputs.get("Emission Strength")
            if em_col is not None:
                em_col.default_value = rgba
            if em_str is not None:
                em_str.default_value = emission_strength
    return mat


def _assign_single_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    """Assign a single material cleanly to slot 0."""
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _disable_shadow_casting(obj: bpy.types.Object) -> None:
    """Prevent elevated diagram/UI elements from casting distracting studio shadows."""
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False


def _load_turkish_font(bold: bool = True) -> Optional[bpy.types.VectorFont]:
    """Load verified Windows Unicode TTF font for crisp Turkish glyphs (never Bfont)."""
    font_path = config.resolve_turkish_font(bold=bold)
    if not font_path:
        return None
    for existing in bpy.data.fonts:
        if existing.filepath and existing.filepath.replace("\\", "/").lower() == font_path.lower():
            return existing
    try:
        return bpy.data.fonts.load(font_path, check_existing=True)
    except Exception:
        return None


def _clear_existing_cross_section_objects(col: bpy.types.Collection) -> None:
    """Idempotently remove any prior cross-section objects inside `COL_CrossSection`."""
    for obj in list(col.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)


def _map_y_to_panel_x(y_world: np.ndarray | float) -> np.ndarray | float:
    """Map terrain transverse coordinate Y in [Y_MIN, Y_MAX] to panel local X."""
    t = (np.asarray(y_world, dtype=np.float64) - config.Y_MIN) / (config.Y_MAX - config.Y_MIN)
    out = PLOT_X_MIN + t * (PLOT_X_MAX - PLOT_X_MIN)
    return float(out) if np.ndim(y_world) == 0 else out


def _map_z_to_panel_z(z_world: np.ndarray | float) -> np.ndarray | float:
    """Map terrain elevation Z in [Z_WORLD_MIN, Z_WORLD_MAX] to panel local Z."""
    t = (np.asarray(z_world, dtype=np.float64) - Z_WORLD_MIN) / (Z_WORLD_MAX - Z_WORLD_MIN)
    t_clamped = np.clip(t, 0.0, 1.0)
    out = PLOT_Z_MIN + t_clamped * (PLOT_Z_MAX - PLOT_Z_MIN)
    return float(out) if np.ndim(z_world) == 0 else out


# =============================================================================
# 3. TERRAIN SURFACE SECTION LINE (`Section_Line_AA`) & END MARKERS (`A`, `A'`)
# =============================================================================

def _evaluate_section_line_coords(u: float) -> np.ndarray:
    """Evaluate 3D vertex coordinates for the raised 4-corner trapezoidal `Section_Line_AA` bar.

    Layout per station `i` (4 vertices: bot-left, bot-right, top-right, top-left in X-Z plane):
        0: (X_SECTION - hw_bot, y_i, z_base)
        1: (X_SECTION + hw_bot, y_i, z_base)
        2: (X_SECTION + hw_top, y_i, z_base + LINE_HEIGHT)
        3: (X_SECTION - hw_top, y_i, z_base + LINE_HEIGHT)
    """
    ys = np.linspace(SECTION_Y_A, SECTION_Y_AP, N_LINE_SAMPLES, dtype=np.float64)
    xs = np.full_like(ys, config.X_SECTION)
    fld = config.evaluate_terrain_field(xs, ys, u)
    cl = config.compute_centerline(u)
    ox_a = float(cl["oxbow_alpha"])

    z_terr = fld["z_terrain"]
    z_act_w = float(config.water_surface_z(config.X_SECTION, u))
    z_ox_w = float(config.oxbow_water_z(u))

    # Drape strictly above terrain AND above any active river / Stage-4 oxbow water surface
    z_surface = z_terr.copy()
    wet_act = fld["in_active_channel"] & (z_act_w > z_terr)
    z_surface = np.where(wet_act, np.maximum(z_surface, z_act_w), z_surface)
    if ox_a > 0.15:
        wet_ox = (fld["oxbow_mask"] > 0.20) & (z_ox_w > z_terr)
        ox_rise = config.smootherstep_scalar(0.15, 0.78, ox_a)
        z_ox_eff = z_terr + ox_rise * (z_ox_w - z_terr)
        z_surface = np.where(wet_ox, np.maximum(z_surface, z_ox_eff), z_surface)

    z_base = z_surface + LINE_HOVER_Z
    z_top = z_base + LINE_HEIGHT

    coords = np.empty((N_LINE_SAMPLES, 4, 3), dtype=np.float32)
    coords[:, 0, 0] = config.X_SECTION - LINE_HALF_WIDTH_BOT
    coords[:, 1, 0] = config.X_SECTION + LINE_HALF_WIDTH_BOT
    coords[:, 2, 0] = config.X_SECTION + LINE_HALF_WIDTH_TOP
    coords[:, 3, 0] = config.X_SECTION - LINE_HALF_WIDTH_TOP

    coords[:, :, 1] = ys[:, None].astype(np.float32)

    coords[:, 0, 2] = z_base.astype(np.float32)
    coords[:, 1, 2] = z_base.astype(np.float32)
    coords[:, 2, 2] = z_top.astype(np.float32)
    coords[:, 3, 2] = z_top.astype(np.float32)

    return coords.reshape(-1, 3)


def build_section_line_aa(collection: bpy.types.Collection) -> bpy.types.Object:
    """Build `Section_Line_AA` draped across terrain & water with 33 synchronized Shape Keys."""
    name = config.OBJ_SECTION_LINE
    coords0 = _evaluate_section_line_coords(0.0)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()

    verts = [bm.verts.new((float(c[0]), float(c[1]), float(c[2]))) for c in coords0]
    bm.verts.ensure_lookup_table()

    # Build closed tube walls along Y stations
    for i in range(N_LINE_SAMPLES - 1):
        b0 = i * 4
        b1 = (i + 1) * 4
        for side in range(4):
            s_next = (side + 1) % 4
            bm.faces.new((verts[b0 + side], verts[b0 + s_next], verts[b1 + s_next], verts[b1 + side]))

    # End caps at A (i=0) and A' (i=N-1)
    bm.faces.new((verts[0], verts[3], verts[2], verts[1]))
    last = (N_LINE_SAMPLES - 1) * 4
    bm.faces.new((verts[last + 0], verts[last + 1], verts[last + 2], verts[last + 3]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    mat_line = _get_or_create_material(
        config.MAT_NAMES["section_line"],
        config.COLORS_LINEAR["section_line"],
        roughness=0.35,
        emission_strength=0.18,
    )
    _assign_single_material(obj, mat_line)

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
        ck = coords0 if k == 0 else _evaluate_section_line_coords(u_k)
        sk.data.foreach_set("co", ck.ravel())

    mesh.update()
    animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)
    return obj


def _build_section_end_marker(
    collection: bpy.types.Collection,
    name: str,
    label_text: str,
    y_pos: float,
    font: Optional[bpy.types.VectorFont],
    mat_post: bpy.types.Material,
    mat_badge: bpy.types.Material,
    mat_text: bpy.types.Material,
) -> bpy.types.Object:
    """Build an animated vertical post + camera-facing circular badge (`A` / `A'`) on the rim."""
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.25
    collection.objects.link(root)

    # Vertical post mesh (planted -0.10 BU into terrain up to +0.62 BU)
    post_mesh = bpy.data.meshes.new(f"{name}_Post_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.048,
        radius2=0.042,
        depth=0.72,
    )
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, 0.0, 0.26))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(post_mesh)
    bm.free()
    post_mesh.update()

    post_obj = bpy.data.objects.new(f"{name}_Post", post_mesh)
    post_obj.parent = root
    collection.objects.link(post_obj)
    _assign_single_material(post_obj, mat_post)

    # Compute exact yaw & pitch facing Cam_Main so "A" and "A'" read razor-sharp face-on
    cam_loc = Vector(config.CAM_MAIN_CONFIG["location"])
    sample_z0 = float(
        config.evaluate_terrain_field(
            np.array([config.X_SECTION]), np.array([y_pos]), 0.5
        )["z_terrain"][0]
    )
    badge_world_approx = Vector((config.X_SECTION, y_pos, sample_z0 + 0.85))
    to_cam = (cam_loc - badge_world_approx).normalized()
    # Local +Z of FONT points out of text; align local +Z toward camera, local +Y toward world +Z
    badge_rot = to_cam.to_track_quat("Z", "Y").to_euler()

    # Circular backing badge disc facing Cam_Main
    badge_mesh = bpy.data.meshes.new(f"{name}_Badge_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=28,
        radius1=0.34,
        radius2=0.34,
        depth=0.06,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(badge_mesh)
    bm.free()
    badge_mesh.update()

    badge_obj = bpy.data.objects.new(f"{name}_Badge", badge_mesh)
    badge_obj.parent = root
    badge_obj.location = (0.0, 0.0, 0.82)
    badge_obj.rotation_euler = badge_rot
    _disable_shadow_casting(badge_obj)
    collection.objects.link(badge_obj)
    _assign_single_material(badge_obj, mat_badge)

    # Crisp 3D bold letter ("A" or "A'") mounted slightly in front of the badge (+Z local)
    txt_curve = bpy.data.curves.new(name=f"{name}_Text_Curve", type="FONT")
    txt_curve.body = label_text
    txt_curve.size = 0.44
    txt_curve.align_x = "CENTER"
    txt_curve.align_y = "CENTER"
    txt_curve.extrude = 0.012
    if font is not None:
        txt_curve.font = font
    txt_obj = bpy.data.objects.new(f"{name}_Text", txt_curve)
    txt_obj.parent = badge_obj
    txt_obj.location = (0.0, 0.0, 0.042)
    _disable_shadow_casting(txt_obj)
    collection.objects.link(txt_obj)
    _assign_single_material(txt_obj, mat_text)

    # Animate marker root Z height across the timeline so it stays firmly planted on the rim
    sample_frames = animation_controller.get_timeline_sample_frames()
    xs_arr = np.array([config.X_SECTION], dtype=np.float64)
    ys_arr = np.array([y_pos], dtype=np.float64)
    for frame in sample_frames:
        u = config.u_at_frame(frame)
        z_rim = float(config.evaluate_terrain_field(xs_arr, ys_arr, u)["z_terrain"][0])
        root.location = (config.X_SECTION, y_pos, z_rim)
        root.keyframe_insert(data_path="location", frame=frame)

    animation_controller.set_fcurve_interpolation(root.animation_data, interpolation="LINEAR")
    return root


# =============================================================================
# 4. DYNAMIC 3D CROSS-SECTION PROFILE PANEL (`CrossSection_Panel_Root`)
# =============================================================================

def _make_box_mesh(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> bpy.types.Mesh:
    """Create a clean axis-aligned rectangular solid mesh with outward normals."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    v = [
        bm.verts.new((x0, y0, z0)),
        bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)),
        bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)),
        bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x0, y1, z1)),
    ]
    bm.faces.new((v[0], v[3], v[2], v[1]))  # bottom (-Z)
    bm.faces.new((v[4], v[5], v[6], v[7]))  # top (+Z)
    bm.faces.new((v[0], v[1], v[5], v[4]))  # front (-Y)
    bm.faces.new((v[2], v[3], v[7], v[6]))  # back (+Y)
    bm.faces.new((v[0], v[4], v[7], v[3]))  # left (-X)
    bm.faces.new((v[1], v[2], v[6], v[5]))  # right (+X)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _build_panel_frame_and_grid(
    collection: bpy.types.Collection,
    root: bpy.types.Object,
    mat_frame: bpy.types.Material,
    mat_border: bpy.types.Material,
    mat_grid: bpy.types.Material,
) -> Tuple[bpy.types.Object, bpy.types.Object, bpy.types.Object]:
    """Build sleek museum backing slab, dark outer frame border, and elevation grid lines."""
    half_w = 0.5 * float(PANEL_CONFIG["width"])
    half_h = 0.5 * float(PANEL_CONFIG["height"])
    border_t = 0.11

    # 1. Backing board (front face exactly at Y = 0.000)
    backing_mesh = _make_box_mesh(
        "CrossSection_Backing_Mesh",
        -(half_w - border_t * 0.6),
        +(half_w - border_t * 0.6),
        Y_BACKING_FRONT,
        Y_BACKING_BACK,
        -(half_h - border_t * 0.6),
        +(half_h - border_t * 0.6),
    )
    backing_obj = bpy.data.objects.new("CrossSection_Backing", backing_mesh)
    backing_obj.parent = root
    _disable_shadow_casting(backing_obj)
    collection.objects.link(backing_obj)
    _assign_single_material(backing_obj, mat_frame)

    # 2. Architectural dark outer border frame (4 mitered/joined bars around perimeter)
    border_mesh = bpy.data.meshes.new("CrossSection_Border_Mesh")
    bm = bmesh.new()
    bars = [
        # Top bar
        (-half_w, +half_w, -0.032, Y_BACKING_BACK + 0.02, half_h - border_t, half_h),
        # Bottom bar
        (-half_w, +half_w, -0.032, Y_BACKING_BACK + 0.02, -half_h, -half_h + border_t),
        # Left bar
        (-half_w, -half_w + border_t, -0.032, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
        # Right bar
        (half_w - border_t, +half_w, -0.032, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
    ]
    for x0, x1, y0, y1, z0, z1 in bars:
        v = [
            bm.verts.new((x0, y0, z0)),
            bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)),
            bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)),
            bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)),
            bm.verts.new((x0, y1, z1)),
        ]
        bm.faces.new((v[0], v[3], v[2], v[1]))
        bm.faces.new((v[4], v[5], v[6], v[7]))
        bm.faces.new((v[0], v[1], v[5], v[4]))
        bm.faces.new((v[2], v[3], v[7], v[6]))
        bm.faces.new((v[0], v[4], v[7], v[3]))
        bm.faces.new((v[1], v[2], v[6], v[5]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False
    bm.to_mesh(border_mesh)
    bm.free()
    border_mesh.update()

    border_obj = bpy.data.objects.new("CrossSection_Border", border_mesh)
    border_obj.parent = root
    _disable_shadow_casting(border_obj)
    collection.objects.link(border_obj)
    _assign_single_material(border_obj, mat_border)

    # 3. Clean elevation grid lines, axis spines & ticks
    grid_mesh = bpy.data.meshes.new("CrossSection_Grid_Mesh")
    bm = bmesh.new()

    def _add_front_strip(x0: float, x1: float, z0: float, z1: float, y_plane: float = Y_GRID):
        """Add an explicit -Y-facing quad strip."""
        v0 = bm.verts.new((x0, y_plane, z0))
        v1 = bm.verts.new((x1, y_plane, z0))
        v2 = bm.verts.new((x1, y_plane, z1))
        v3 = bm.verts.new((x0, y_plane, z1))
        bm.faces.new((v0, v1, v2, v3))

    # Horizontal elevation reference lines at Z_world = -1.0, 0.0 (base level), +1.0, +2.0, +3.0
    for z_w in (-1.0, 0.0, 1.0, 2.0, 3.0):
        pz = float(_map_z_to_panel_z(z_w))
        half_th = 0.015 if abs(z_w) < 1e-6 else 0.009
        _add_front_strip(PLOT_X_MIN, PLOT_X_MAX, pz - half_th, pz + half_th, Y_GRID)
        # Left elevation tick protruding slightly left of the vertical axis
        if z_w >= 0.0:
            _add_front_strip(PLOT_X_MIN - 0.11, PLOT_X_MIN, pz - 0.014, pz + 0.014, Y_STROKE + 0.002)

    # Vertical grid guidelines every 3.5 BU across valley (quarterly markers)
    for y_w in (-3.5, 0.0, +3.5):
        px = float(_map_y_to_panel_x(y_w))
        _add_front_strip(px - 0.007, px + 0.007, PLOT_Z_MIN, PLOT_Z_MAX, Y_GRID)

    # Crisp plot axes (left vertical + bottom horizontal + right vertical border)
    _add_front_strip(PLOT_X_MIN - 0.016, PLOT_X_MIN + 0.016, PLOT_Z_MIN, PLOT_Z_MAX, Y_STROKE + 0.002)
    _add_front_strip(PLOT_X_MAX - 0.012, PLOT_X_MAX + 0.012, PLOT_Z_MIN, PLOT_Z_MAX, Y_STROKE + 0.002)
    _add_front_strip(PLOT_X_MIN - 0.016, PLOT_X_MAX + 0.012, PLOT_Z_MIN - 0.016, PLOT_Z_MIN + 0.016, Y_STROKE + 0.002)

    for f in bm.faces:
        f.smooth = False
    bm.to_mesh(grid_mesh)
    bm.free()
    grid_mesh.update()

    grid_obj = bpy.data.objects.new("CrossSection_Grid", grid_mesh)
    grid_obj.parent = root
    _disable_shadow_casting(grid_obj)
    collection.objects.link(grid_obj)
    _assign_single_material(grid_obj, mat_grid)

    return backing_obj, border_obj, grid_obj


def _build_planar_strip_mesh(
    name: str,
    init_coords: np.ndarray,
    n_cols: int,
) -> bpy.types.Mesh:
    """Build a constant-topology planar quad strip facing strictly along local `-Y`.

    Vertex layout (`2 * n_cols` vertices):
        0 .. n_cols - 1          : bottom polyline (left -> right in +X)
        n_cols .. 2 * n_cols - 1 : top polyline    (left -> right in +X)
    CCW quad `(b_i, b_{i+1}, t_{i+1}, t_i)` has cross product `(+X) x (+Z) = (0, -1, 0)` (-Y normal!).
    """
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    verts = [bm.verts.new((float(c[0]), float(c[1]), float(c[2]))) for c in init_coords]
    bm.verts.ensure_lookup_table()

    for i in range(n_cols - 1):
        b0 = verts[i]
        b1 = verts[i + 1]
        t1 = verts[n_cols + i + 1]
        t0 = verts[n_cols + i]
        f = bm.faces.new((b0, b1, t1, t0))
        f.smooth = False

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _evaluate_profile_layers(u: float, ys_prof: np.ndarray, px_prof: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate all 4 dynamic panel layers (bedrock, alluvium, water, surface stroke) at `u`."""
    xs = np.full_like(ys_prof, config.X_SECTION)
    fld = config.evaluate_terrain_field(xs, ys_prof, u)
    cl = config.compute_centerline(u)
    ox_a = float(cl["oxbow_alpha"])

    z_terr = fld["z_terrain"]
    z_bedr = fld["z_bedrock"]

    pz_min = np.full_like(px_prof, PLOT_Z_MIN)
    pz_bedr = _map_z_to_panel_z(z_bedr)
    pz_terr = _map_z_to_panel_z(z_terr)

    n = len(px_prof)

    # 1. Bedrock fill strip: [PLOT_Z_MIN .. pz_bedr] at Y_BEDROCK
    bed_coords = np.empty((2 * n, 3), dtype=np.float32)
    bed_coords[:n, 0] = px_prof
    bed_coords[n:, 0] = px_prof
    bed_coords[:, 1] = Y_BEDROCK
    bed_coords[:n, 2] = pz_min
    bed_coords[n:, 2] = np.maximum(pz_bedr, pz_min + 0.005)

    # 2. Alluvium fill strip: [pz_bedr .. pz_terr] at Y_ALLUVIUM
    alluv_coords = np.empty((2 * n, 3), dtype=np.float32)
    alluv_coords[:n, 0] = px_prof
    alluv_coords[n:, 0] = px_prof
    alluv_coords[:, 1] = Y_ALLUVIUM
    alluv_coords[:n, 2] = pz_bedr
    alluv_coords[n:, 2] = np.maximum(pz_terr, pz_bedr + 0.004)

    # 3. Water fill strip (active river channel + Stage-4 oxbow lake) at Y_WATER
    z_act_w = float(config.water_surface_z(config.X_SECTION, u))
    z_ox_w = float(config.oxbow_water_z(u))

    wet_act = fld["in_active_channel"] & (z_act_w > z_terr + 0.004)
    if ox_a > 0.15:
        ox_rise = config.smootherstep_scalar(0.15, 0.78, ox_a)
        z_ox_eff = z_terr + ox_rise * (z_ox_w - z_terr)
        wet_ox = (fld["oxbow_mask"] > 0.20) & (z_ox_eff > z_terr + 0.004)
    else:
        z_ox_eff = z_terr
        wet_ox = np.zeros(n, dtype=bool)

    wet_any = wet_act | wet_ox
    z_w_top = z_terr.copy()
    z_w_top = np.where(wet_act, np.maximum(z_w_top, z_act_w), z_w_top)
    z_w_top = np.where(wet_ox, np.maximum(z_w_top, z_ox_eff), z_w_top)
    pz_w_top = _map_z_to_panel_z(z_w_top)

    # Columns immediately adjacent to wet columns form crisp planar shoreline pinches at Y_WATER;
    # strictly dry columns (>= 2 steps from water) tuck behind the solid backing plate (Y_WATER_HIDDEN).
    near_wet = wet_any.copy()
    near_wet[:-1] |= wet_any[1:]
    near_wet[1:] |= wet_any[:-1]
    y_water_col = np.where(near_wet, Y_WATER, Y_WATER_HIDDEN)

    water_coords = np.empty((2 * n, 3), dtype=np.float32)
    water_coords[:n, 0] = px_prof
    water_coords[n:, 0] = px_prof
    water_coords[:n, 1] = y_water_col
    water_coords[n:, 1] = y_water_col
    water_coords[:n, 2] = pz_terr
    water_coords[n:, 2] = np.where(wet_any, pz_w_top, pz_terr)

    # 4. Crisp terrain surface profile contour stroke (uniform perpendicular thickness!)
    dx = np.gradient(px_prof)
    dz = np.gradient(pz_terr)
    seg_len = np.maximum(np.hypot(dx, dz), 1e-9)
    # 2D upward unit normal perpendicular to profile curve in panel (X, Z) plane
    nx_2d = -dz / seg_len
    nz_2d = dx / seg_len
    half_stroke = 0.030

    stroke_coords = np.empty((2 * n, 3), dtype=np.float32)
    stroke_coords[:n, 0] = np.clip(px_prof - half_stroke * nx_2d, PLOT_X_MIN, PLOT_X_MAX)
    stroke_coords[n:, 0] = np.clip(px_prof + half_stroke * nx_2d, PLOT_X_MIN, PLOT_X_MAX)
    stroke_coords[:, 1] = Y_STROKE
    stroke_coords[:n, 2] = np.clip(pz_terr - half_stroke * nz_2d, PLOT_Z_MIN, PLOT_Z_MAX)
    stroke_coords[n:, 2] = np.clip(pz_terr + half_stroke * nz_2d, PLOT_Z_MIN, PLOT_Z_MAX)

    return {
        "bedrock": bed_coords,
        "alluvium": alluv_coords,
        "water": water_coords,
        "stroke": stroke_coords,
    }


def _create_panel_text(
    collection: bpy.types.Collection,
    parent: bpy.types.Object,
    name: str,
    body: str,
    loc: Tuple[float, float, float],
    size: float,
    align_x: str,
    align_y: str,
    font: Optional[bpy.types.VectorFont],
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a crisp panel-plane 3D Unicode text object facing local `-Y`."""
    curve = bpy.data.curves.new(name=f"{name}_Curve", type="FONT")
    curve.body = body
    curve.size = size
    curve.align_x = align_x
    curve.align_y = align_y
    curve.extrude = 0.004
    if font is not None:
        curve.font = font
    obj = bpy.data.objects.new(name, curve)
    obj.parent = parent
    obj.location = loc
    # FONT text lies in local XY facing +Z; rotate +90° around X so text stands upright facing -Y!
    obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
    _disable_shadow_casting(obj)
    collection.objects.link(obj)
    _assign_single_material(obj, mat)
    return obj


def _build_panel_annotations_and_legend(
    collection: bpy.types.Collection,
    root: bpy.types.Object,
    font_bold: Optional[bpy.types.VectorFont],
    font_reg: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Add crisp A / A' end labels, elevation ticks, and 3-swatch Turkish legend on the panel."""
    created: List[bpy.types.Object] = []

    # Bold crimson "A" and "A'" aligned under the two ends of the cross-section plot
    created.append(
        _create_panel_text(
            collection, root, "CrossSection_Label_A", "A",
            (-3.86, Y_TEXT, -1.66), 0.52, "LEFT", "CENTER",
            font_bold, mats["section_line"],
        )
    )
    created.append(
        _create_panel_text(
            collection, root, "CrossSection_Label_Ap", "A'",
            (+3.92, Y_TEXT, -1.66), 0.52, "RIGHT", "CENTER",
            font_bold, mats["section_line"],
        )
    )

    # Left vertical axis elevation labels (1 BU = 100 m) — bold & effortlessly legible in 1080p Cam_Main
    for z_w, lbl in ((0.0, "0 m"), (1.0, "100 m"), (2.0, "200 m"), (3.0, "300 m")):
        pz = float(_map_z_to_panel_z(z_w))
        created.append(
            _create_panel_text(
                collection, root, f"CrossSection_Tick_{int(z_w * 100)}m", lbl,
                (PLOT_X_MIN - 0.14, Y_TEXT, pz), 0.30, "RIGHT", "CENTER",
                font_bold or font_reg, mats["cs_text"],
            )
        )

    # Bottom textbook legend strip: [swatch] Ana Kaya | [swatch] Alüvyon | [swatch] Akarsu / Göl
    legend_items = (
        ("Bedrock", "Ana Kaya", -3.02, mats["cs_bedrock"]),
        ("Alluvium", "Alüvyon", -0.94, mats["cs_alluvium"]),
        ("Water", "Akarsu / Göl", +1.00, mats["cs_water"]),
    )
    z_leg = -1.67
    sw_w = 0.38
    sw_h = 0.24
    for key, label_tr, x_start, sw_mat in legend_items:
        sw_mesh = _make_box_mesh(
            f"CrossSection_Swatch_{key}_Mesh",
            x_start,
            x_start + sw_w,
            Y_TEXT - 0.002,
            Y_BACKING_FRONT,
            z_leg - 0.5 * sw_h,
            z_leg + 0.5 * sw_h,
        )
        sw_obj = bpy.data.objects.new(f"CrossSection_Swatch_{key}", sw_mesh)
        sw_obj.parent = root
        _disable_shadow_casting(sw_obj)
        collection.objects.link(sw_obj)
        _assign_single_material(sw_obj, sw_mat)
        created.append(sw_obj)

        created.append(
            _create_panel_text(
                collection, root, f"CrossSection_Legend_{key}", label_tr,
                (x_start + sw_w + 0.12, Y_TEXT, z_leg), 0.36, "LEFT", "CENTER",
                font_bold, mats["cs_text"],
            )
        )

    return created


def build_cross_section_panel(
    collection: bpy.types.Collection,
    font_bold: Optional[bpy.types.VectorFont],
    font_reg: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, Dict[str, bpy.types.Object]]:
    """Build `CrossSection_Panel_Root` and all 33-step Shape-Keyed stratigraphic diagram layers."""
    tf = get_panel_transform()
    root = bpy.data.objects.new(str(tf["root_name"]), None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.5
    root.location = tuple(tf["location"])
    root.rotation_euler = Euler((0.0, 0.0, float(tf["rot_z_rad"])), "XYZ")
    collection.objects.link(root)

    # Store transform metadata directly on root for effortless inspection
    root["panel_width"] = float(tf["width"])
    root["panel_height"] = float(tf["height"])
    root["panel_rot_z_deg"] = float(tf["rot_z_deg"])

    # Static architectural frame, backing & elevation grid
    backing_obj, border_obj, grid_obj = _build_panel_frame_and_grid(
        collection, root, mats["cs_frame"], mats["cs_stroke"], mats["cs_grid"]
    )

    # Sample cross-section across full domain Y in [Y_MIN, Y_MAX]
    ys_prof = np.linspace(config.Y_MIN, config.Y_MAX, N_PROF_SAMPLES, dtype=np.float64)
    px_prof = _map_y_to_panel_x(ys_prof)

    # Precompute all 33 steps of all 4 dynamic layers
    num_steps = config.NUM_SHAPE_STEPS
    layer_steps: Dict[str, List[np.ndarray]] = {
        "bedrock": [],
        "alluvium": [],
        "water": [],
        "stroke": [],
    }
    for k in range(num_steps):
        u_k = config.SHAPE_KEY_U_VALUES[k]
        ev = _evaluate_profile_layers(u_k, ys_prof, px_prof)
        for key in layer_steps:
            layer_steps[key].append(ev[key])

    # Non-degenerate positive-height Basis for Water so every quad carries a valid -Y normal
    water_basis = layer_steps["water"][0].copy()
    water_basis[:, 1] = Y_WATER
    water_basis[N_PROF_SAMPLES:, 2] = water_basis[:N_PROF_SAMPLES, 2] + 0.005

    layer_specs = (
        ("bedrock", "CrossSection_Bedrock_Fill", mats["cs_bedrock"], layer_steps["bedrock"][0]),
        ("alluvium", "CrossSection_Alluvium_Fill", mats["cs_alluvium"], layer_steps["alluvium"][0]),
        ("water", "CrossSection_Water_Fill", mats["cs_water"], water_basis),
        ("stroke", "CrossSection_Profile_Stroke", mats["cs_stroke"], layer_steps["stroke"][0]),
    )

    layer_objs: Dict[str, bpy.types.Object] = {
        "backing": backing_obj,
        "border": border_obj,
        "grid": grid_obj,
    }

    for key, obj_name, mat, basis_coords in layer_specs:
        mesh = _build_planar_strip_mesh(f"{obj_name}_Mesh", basis_coords, N_PROF_SAMPLES)
        obj = bpy.data.objects.new(obj_name, mesh)
        obj.parent = root
        _disable_shadow_casting(obj)
        collection.objects.link(obj)
        _assign_single_material(obj, mat)

        obj["num_shape_steps"] = int(num_steps)
        obj.shape_key_add(name="Basis", from_mix=False)
        obj.data.shape_keys.use_relative = True

        for k in range(num_steps):
            sk = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
            sk.slider_min = 0.0
            sk.slider_max = 1.0
            sk.value = 1.0 if k == 0 else 0.0
            sk.data.foreach_set("co", layer_steps[key][k].ravel())

        mesh.update()
        animation_controller.animate_sequential_shape_keys(obj, num_steps=num_steps)
        layer_objs[key] = obj

    _build_panel_annotations_and_legend(collection, root, font_bold, font_reg, mats)
    return root, layer_objs


# =============================================================================
# 5. PUBLIC ENTRY POINT
# =============================================================================

def build_cross_section_system() -> Dict[str, object]:
    """Idempotently build `Section_Line_AA`, `A`/`A'` markers, and `CrossSection_Panel_Root`."""
    t0 = time.perf_counter()
    col = _get_or_create_collection(config.COL_CROSS_SECTION)
    _clear_existing_cross_section_objects(col)

    font_bold = _load_turkish_font(bold=True)
    font_reg = _load_turkish_font(bold=False)

    # Fetch materials built by materials.py or build clean scientific fallbacks
    mats = {
        "section_line": _get_or_create_material(
            config.MAT_NAMES["section_line"], config.COLORS_LINEAR["section_line"], roughness=0.35, emission_strength=0.18
        ),
        "cs_frame": _get_or_create_material(
            config.MAT_NAMES["cs_frame"], config.COLORS_LINEAR["cs_frame"], roughness=0.62
        ),
        "cs_grid": _get_or_create_material(
            config.MAT_NAMES["cs_grid"], config.COLORS_LINEAR["cs_grid"], roughness=0.55
        ),
        "cs_bedrock": _get_or_create_material(
            config.MAT_NAMES["cs_bedrock"], config.COLORS_LINEAR["bedrock_wall"], roughness=0.82
        ),
        "cs_alluvium": _get_or_create_material(
            config.MAT_NAMES["cs_alluvium"], config.COLORS_LINEAR["alluvium_wall"], roughness=0.74
        ),
        "cs_water": _get_or_create_material(
            config.MAT_NAMES["cs_water"], config.COLORS_LINEAR["water_shallow"], roughness=0.22
        ),
        "cs_stroke": _get_or_create_material(
            config.MAT_NAMES["cs_stroke"], config.COLORS_LINEAR["cs_stroke"], roughness=0.45
        ),
        "cs_text": _get_or_create_material(
            config.MAT_NAMES["cs_text"], config.COLORS_LINEAR["cs_stroke"], roughness=0.45
        ),
        "label_text": _get_or_create_material(
            config.MAT_NAMES["label_text"], config.COLORS_LINEAR["label_text"], roughness=0.35, emission_strength=0.25
        ),
    }

    # 1. Draped A–A' terrain surface section line + animated end markers A and A'
    section_line = build_section_line_aa(col)
    marker_a = _build_section_end_marker(
        col, "Section_Marker_A", "A", SECTION_Y_A,
        font_bold, mats["section_line"], mats["section_line"], mats["label_text"],
    )
    marker_ap = _build_section_end_marker(
        col, "Section_Marker_Ap", "A'", SECTION_Y_AP,
        font_bold, mats["section_line"], mats["section_line"], mats["label_text"],
    )

    # 2. Dynamic 3D Cross-Section Profile Panel at studio-verified world transform
    panel_root, panel_layers = build_cross_section_panel(col, font_bold, font_reg, mats)

    dt = time.perf_counter() - t0
    print(
        f"[cross_section] Built A-A' section system in {dt:.2f}s: "
        f"{section_line.name} ({len(section_line.data.vertices)} verts, 33 SK), "
        f"markers (A, A'), {panel_root.name} (4 animated stratigraphic layers, 33 SK) "
        f"at loc={PANEL_CONFIG['location']} rot_z={PANEL_CONFIG['rot_z_deg']} deg"
    )

    return {
        "section_line": section_line,
        "marker_a": marker_a,
        "marker_ap": marker_ap,
        "panel_root": panel_root,
        "panel_layers": panel_layers,
        "panel_transform": get_panel_transform(),
    }


# Convenience aliases for flexible pipeline invocation
build_cross_section = build_cross_section_system
create_cross_section = build_cross_section_system
