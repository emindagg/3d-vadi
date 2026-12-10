"""
maritime_zones.py — Mode 1 (F1–120): Mavi Vatan Ocean Water Cutaway Volume,
3D Maritime Jurisdiction Zones & Boundary Curtains, Grounded Coastal/Offshore
Architecture & Vessels, and Live 3D Bathymetry & Maritime Rights Profile Panel.

Collection: `COL_MaviVatan` (visible Frames 1–120, hidden Frames 121–240 via
explicit CONSTANT `hide_viewport` & `hide_render` keyframes on every object).

Compatible with Blender 5.3.1 (Slotted Actions safe via
`bpy_extras.anim_utils.animdata_get_channelbag_for_assigned_slot`, zero deprecated
mesh normal APIs, Windows Unicode TTF Turkish typography, zero `Bfont`).

Project: MAVI_VATAN_SU_YONETIMI_SIMULASYONU (11. Sınıf · 3. Ünite · COĞ.11.3.2).
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from bpy_extras import anim_utils
from mathutils import Euler, Matrix, Vector
import numpy as np

import config


# =============================================================================
# 1. SHARED PANEL TRANSFORM CONTRACT (LOCKED WITH @studio #89)
# =============================================================================

PANEL_CONFIG: Dict[str, Any] = {
    "root_name": config.OBJ_PANEL_BATIMETRI,
    "location": tuple(float(v) for v in config.PANEL_DEFAULT_TRANSFORM["location"]),
    "rot_z_deg": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_deg"]),
    "rot_z_rad": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_rad"]),
    "width": float(config.PANEL_DEFAULT_TRANSFORM["width"]),
    "height": float(config.PANEL_DEFAULT_TRANSFORM["height"]),
}


def get_panel_transform() -> Dict[str, Any]:
    """Return world-space framing & orthonormal basis of `Panel_Batimetri_Root`.

    Consumed by `camera_lighting.py` (orthographic `Cam_Profile`) and
    `educational_labels.py` (panel title header alignment).
    """
    loc = tuple(float(v) for v in PANEL_CONFIG["location"])
    rot_z_deg = float(PANEL_CONFIG["rot_z_deg"])
    rot_z_rad = float(PANEL_CONFIG["rot_z_rad"])
    width = float(PANEL_CONFIG["width"])
    height = float(PANEL_CONFIG["height"])

    # Local -Y front face rotated by +rot_z around +Z faces Cam_Main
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


# =============================================================================
# 2. BLENDER 5.3.1 SLOTTED-ACTION, COLLECTION, MATERIAL & FONT HELPERS
# =============================================================================

_FONT_CACHE: Dict[bool, Optional[bpy.types.VectorFont]] = {}


def _get_fcurves_safe(anim_data: Optional[bpy.types.AnimData]) -> List[Any]:
    """Retrieve F-curves safely in Blender 5.3.1 Slotted Actions."""
    if anim_data is None or anim_data.action is None:
        return []
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None and hasattr(cb, "fcurves"):
            return list(cb.fcurves)
    return list(getattr(anim_data.action, "fcurves", []))


def _set_fcurve_interp(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> None:
    for fc in _get_fcurves_safe(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()


def _set_mode1_visibility(
    obj: bpy.types.Object,
    start_frame: int = config.FRAME_START,
    end_frame: int = config.MODE_SWITCH_FRAME,
) -> None:
    """Explicit CONSTANT visibility window inside Mode 1 (default F1..120, hidden F121..240)."""
    for prop in ("hide_viewport", "hide_render"):
        if start_frame <= config.FRAME_START:
            setattr(obj, prop, False)
            obj.keyframe_insert(data_path=prop, frame=config.FRAME_START)
        else:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=config.FRAME_START)
            setattr(obj, prop, False)
            obj.keyframe_insert(data_path=prop, frame=start_frame)
        if end_frame < config.FRAME_END:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=end_frame + 1)
    _set_fcurve_interp(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")


def _get_or_create_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    elif col.name not in bpy.context.scene.collection.children:
        try:
            bpy.context.scene.collection.children.link(col)
        except RuntimeError:
            pass
    return col


def _clear_collection(col: bpy.types.Collection) -> None:
    for obj in list(col.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)


def _link_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        if c != col:
            c.objects.unlink(obj)
    if obj.name not in col.objects:
        col.objects.link(obj)


def _load_turkish_font(bold: bool = True) -> bpy.types.VectorFont:
    cached = _FONT_CACHE.get(bold)
    if cached is not None:
        try:
            _ = cached.name
            if cached.name != "Bfont":
                return cached
        except ReferenceError:
            pass

    font_path = config.resolve_turkish_font(bold=bold)
    if not font_path:
        raise RuntimeError("No Windows Unicode TTF font found for Turkish characters.")
    font = bpy.data.fonts.load(font_path, check_existing=True)
    _FONT_CACHE[bold] = font
    return font


def _get_mat(
    key: str,
    fallback_rgba: Tuple[float, float, float, float] = (0.5, 0.6, 0.7, 1.0),
    alpha: float = 1.0,
    emission: float = 0.0,
) -> bpy.types.Material:
    """Fetch canonical material from `materials.py` or build a safe Blender 5.3.1 fallback."""
    mat_name = config.MAT_NAMES.get(key, key)
    mat = bpy.data.materials.get(mat_name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(name=mat_name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        if bsdf.inputs.get("Base Color") is not None:
            bsdf.inputs["Base Color"].default_value = (
                fallback_rgba[0],
                fallback_rgba[1],
                fallback_rgba[2],
                1.0,
            )
        if bsdf.inputs.get("Roughness") is not None:
            bsdf.inputs["Roughness"].default_value = 0.42 if alpha >= 0.99 else 0.16
        if bsdf.inputs.get("Alpha") is not None:
            bsdf.inputs["Alpha"].default_value = float(alpha)
        if emission > 0.0:
            if bsdf.inputs.get("Emission Color") is not None:
                bsdf.inputs["Emission Color"].default_value = (
                    fallback_rgba[0],
                    fallback_rgba[1],
                    fallback_rgba[2],
                    1.0,
                )
            if bsdf.inputs.get("Emission Strength") is not None:
                bsdf.inputs["Emission Strength"].default_value = float(emission)
    if alpha < 0.99 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def _finalize_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    col: bpy.types.Collection,
    materials: Sequence[bpy.types.Material],
    smooth_default: bool = True,
    cast_shadow: bool = True,
    mode1_window: Tuple[int, int] = (config.FRAME_START, config.MODE_SWITCH_FRAME),
) -> bpy.types.Object:
    """Convert BMesh to Blender 5.3.1 Mesh object with recalculated normals & visibility."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for m in materials:
        mesh.materials.append(m)

    if len(mesh.polygons) > 0 and smooth_default:
        pass  # Individual faces already carry f.smooth from bmesh
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    _link_to_collection(obj, col)
    obj.visible_shadow = bool(cast_shadow)
    _set_mode1_visibility(obj, start_frame=mode1_window[0], end_frame=mode1_window[1])
    return obj


def _bm_add_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    mat_idx: int = 0,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = False,
) -> List[bmesh.types.BMFace]:
    mat_rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat_scale = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    mat_trans = Matrix.Translation(center)
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_trans @ mat_rot @ mat_scale)
    verts = set(res["verts"])
    created_faces: List[bmesh.types.BMFace] = []
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = smooth
            created_faces.append(f)
    return created_faces


def _bm_add_cylinder(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius1: float,
    radius2: float,
    depth: float,
    segments: int = 16,
    mat_idx: int = 0,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
    cap_ends: bool = True,
) -> List[bmesh.types.BMFace]:
    mat_rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat_trans = Matrix.Translation(center)
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat_trans @ mat_rot,
    )
    verts = set(res["verts"])
    created_faces: List[bmesh.types.BMFace] = []
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            # Keep flat end caps crisp while cylinder sides stay smooth
            is_cap = len(f.verts) > 4
            f.smooth = smooth and not is_cap
            created_faces.append(f)
    return created_faces


def _bm_add_quad_strip_panel(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    y_plane: float,
    mat_idx: int = 0,
) -> bmesh.types.BMFace:
    """Create a front-facing quad on a panel (normal along local -Y)."""
    v0 = bm.verts.new((x0, y_plane, z0))
    v1 = bm.verts.new((x1, y_plane, z0))
    v2 = bm.verts.new((x1, y_plane, z1))
    v3 = bm.verts.new((x0, y_plane, z1))
    f = bm.faces.new((v0, v1, v2, v3))
    f.material_index = mat_idx
    f.smooth = False
    return f


def _bm_add_polyline_ribbon_panel(
    bm: bmesh.types.BMesh,
    pts_xz: Sequence[Tuple[float, float]],
    thickness: float,
    y_plane: float,
    mat_idx: int = 0,
) -> None:
    """Build a crisp flat ribbon polyline in panel local (X, Z) plane facing -Y."""
    n = len(pts_xz)
    if n < 2:
        return
    half_t = 0.5 * thickness
    left_v = []
    right_v = []
    for i, (px, pz) in enumerate(pts_xz):
        if i == 0:
            dx = pts_xz[1][0] - px
            dz = pts_xz[1][1] - pz
        elif i == n - 1:
            dx = px - pts_xz[i - 1][0]
            dz = pz - pts_xz[i - 1][1]
        else:
            dx = pts_xz[i + 1][0] - pts_xz[i - 1][0]
            dz = pts_xz[i + 1][1] - pts_xz[i - 1][1]
        ln = math.hypot(dx, dz)
        if ln < 1e-6:
            nx, nz = 0.0, 1.0
        else:
            nx, nz = -dz / ln, dx / ln
        left_v.append(bm.verts.new((px + nx * half_t, y_plane, pz + nz * half_t)))
        right_v.append(bm.verts.new((px - nx * half_t, y_plane, pz - nz * half_t)))
    for i in range(n - 1):
        try:
            f = bm.faces.new((right_v[i], right_v[i + 1], left_v[i + 1], left_v[i]))
            f.material_index = mat_idx
            f.smooth = False
        except ValueError:
            pass


def _create_panel_text(
    name: str,
    text: str,
    loc_xz: Tuple[float, float],
    y_plane: float,
    size: float,
    mat: bpy.types.Material,
    parent: bpy.types.Object,
    col: bpy.types.Collection,
    bold: bool = True,
    align_x: str = "LEFT",
    align_y: str = "CENTER",
    mode1_window: Tuple[int, int] = (config.FRAME_START, config.MODE_SWITCH_FRAME),
) -> bpy.types.Object:
    """Create crisp Unicode Turkish FONT object oriented on panel local (X, Z) facing -Y."""
    curve = bpy.data.curves.new(name=f"{name}_Curve", type="FONT")
    curve.body = text
    curve.font = _load_turkish_font(bold=bold)
    curve.size = float(size)
    curve.align_x = align_x
    curve.align_y = align_y
    curve.extrude = 0.002
    curve.fill_mode = "FRONT"
    curve.materials.append(mat)

    obj = bpy.data.objects.new(name, curve)
    _link_to_collection(obj, col)
    obj.parent = parent
    obj.location = (float(loc_xz[0]), float(y_plane), float(loc_xz[1]))
    # Default FONT lies in XY facing +Z; rotate +90 deg around X -> lies in XZ facing -Y!
    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    obj.visible_shadow = False
    _set_mode1_visibility(obj, start_frame=mode1_window[0], end_frame=mode1_window[1])
    return obj


# =============================================================================
# 3. OCEAN WATER VOLUME & SIDE CUTAWAY WALLS (`Ocean_Water_Block`)
# =============================================================================

def _build_ocean_water_block(col: bpy.types.Collection) -> bpy.types.Object:
    """Build translucent Mediterranean ocean surface + vertical cutaway water column walls."""
    nx, ny = 128, 84
    xs = np.linspace(-7.60, config.X_MAX, nx, dtype=np.float64)
    ys = np.linspace(config.Y_MIN, config.Y_MAX, ny, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    dem = config.evaluate_mavi_vatan_dem(X, Y)
    Z_bed = dem["z_terrain"]

    # Subtle coastal micro-ripple on water surface (zero shoreline breach)
    ripple = 0.0045 * np.sin(2.4 * X + 1.1 * Y) * np.cos(1.7 * Y - 0.8 * X)
    Z_top = np.full_like(Z_bed, config.SEA_LEVEL_Z) + ripple * np.clip(-Z_bed * 4.0, 0.0, 1.0)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Top Ocean Surface (slot 0: Mat_Ocean_Surface) covering all wet cells (tucking cleanly into coast)
    top_verts: Dict[Tuple[int, int], bmesh.types.BMVert] = {}

    def _get_top_v(iy: int, ix: int) -> bmesh.types.BMVert:
        key = (iy, ix)
        v = top_verts.get(key)
        if v is None:
            v = bm.verts.new((float(xs[ix]), float(ys[iy]), float(Z_top[iy, ix])))
            top_verts[key] = v
        return v

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            z_quad_min = min(
                Z_bed[iy, ix], Z_bed[iy, ix + 1], Z_bed[iy + 1, ix + 1], Z_bed[iy + 1, ix]
            )
            # Include cell if any corner is underwater (tucks cleanly into sloping coast/island)
            if z_quad_min < 0.015:
                v00 = _get_top_v(iy, ix)
                v10 = _get_top_v(iy, ix + 1)
                v11 = _get_top_v(iy + 1, ix + 1)
                v01 = _get_top_v(iy + 1, ix)
                f = bm.faces.new((v00, v10, v11, v01))
                f.material_index = 0
                f.smooth = True
                for loop in f.loops:
                    co = loop.vert.co
                    u = (co.x - config.X_MIN) / config.DOMAIN_LENGTH_X
                    v_uv = (co.y - config.Y_MIN) / config.DOMAIN_WIDTH_Y
                    loop[uv_layer].uv = (u, v_uv)

    # 2. Side Cutaway Water Column Walls (slot 1: Mat_Ocean_Cutaway)
    #    Explicitly construct clean front (-Y), right (+X), and back (+Y) vertical strips
    #    extending from SEA_LEVEL_Z straight down to z_seabed!
    def _add_cutaway_strip(pts_xy_top: List[Tuple[float, float, float, float]], flip: bool = False) -> None:
        # pts: (x, y, z_top, z_bot) along edge
        prev_top = None
        prev_bot = None
        for idx, (px, py, zt, zb) in enumerate(pts_xy_top):
            if zb >= zt - 0.012:
                prev_top = None
                prev_bot = None
                continue
            vt = bm.verts.new((px, py, zt))
            vb = bm.verts.new((px, py, zb))
            if prev_top is not None and prev_bot is not None:
                verts_q = (prev_top, prev_bot, vb, vt) if not flip else (vt, vb, prev_bot, prev_top)
                try:
                    f = bm.faces.new(verts_q)
                    f.material_index = 1
                    f.smooth = False
                    # UV: u along strip, v = 1 at surface -> 0 at deep seabed (-2.0 BU)
                    for loop in f.loops:
                        co = loop.vert.co
                        u = (co.x - config.X_MIN) / config.DOMAIN_LENGTH_X
                        v_depth = float(np.clip(1.0 + co.z / 2.05, 0.0, 1.0))
                        loop[uv_layer].uv = (u, v_depth)
                except ValueError:
                    pass
            prev_top = vt
            prev_bot = vb

    # Front wall (Y = Y_MIN = -7.0, X ascending -> outward normal -Y)
    front_pts = [(float(xs[ix]), float(config.Y_MIN), float(Z_top[0, ix]), float(Z_bed[0, ix])) for ix in range(nx)]
    _add_cutaway_strip(front_pts, flip=False)

    # Right wall (X = X_MAX = +12.0, Y ascending -> outward normal +X)
    right_pts = [(float(config.X_MAX), float(ys[iy]), float(Z_top[iy, -1]), float(Z_bed[iy, -1])) for iy in range(ny)]
    _add_cutaway_strip(right_pts, flip=False)

    # Back wall (Y = Y_MAX = +7.0, X descending -> outward normal +Y)
    back_pts = [
        (float(xs[ix]), float(config.Y_MAX), float(Z_top[-1, ix]), float(Z_bed[-1, ix]))
        for ix in range(nx - 1, -1, -1)
    ]
    _add_cutaway_strip(back_pts, flip=False)

    mat_surface = _get_mat("ocean_surface", config.COLORS_LINEAR["ocean_shallow"], alpha=0.36)
    mat_cutaway = _get_mat("ocean_cutaway", config.COLORS_LINEAR["ocean_mid"], alpha=0.42)

    obj = _finalize_bmesh_object(
        name="Ocean_Water_Block",
        bm=bm,
        col=col,
        materials=[mat_surface, mat_cutaway],
        cast_shadow=False,
    )
    return obj


# =============================================================================
# 4. 3D MARITIME JURISDICTION ZONES & BOUNDARY CURTAINS
# =============================================================================

def _build_esas_hat_and_ic_sular(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build straight Esas Hat (Baseline) ribbon/sheet + Zone_Ic_Sular behind it."""
    mat_base = _get_mat("baseline_ribbon", config.COLORS_LINEAR["baseline_gold"], alpha=0.95, emission=1.15)
    mat_ic = _get_mat("zone_ic_sular", config.COLORS_LINEAR["zone_ic_sular"], alpha=0.42, emission=0.20)
    mat_steel = _get_mat("marine_steel", (0.20, 0.24, 0.28, 1.0))

    # --- 1. Esas_Hat_Ribbon (straight baseline along X = X_BASELINE = -5.60 across the coastal bay) ---
    bm_b = bmesh.new()
    y_pts = np.linspace(-4.25, +4.75, 48, dtype=np.float64)
    x_arr = np.full_like(y_pts, config.X_BASELINE)
    z_bed = config.evaluate_mavi_vatan_dem(x_arr, y_pts)["z_terrain"]

    # Horizontal glowing gold ribbon at Z = +0.055 BU + vertical thin baseline curtain down to seabed
    half_w = 0.068
    z_rib = 0.055
    r_left = []
    r_right = []
    c_top = []
    c_bot = []
    for i in range(len(y_pts)):
        yi = float(y_pts[i])
        zb = float(z_bed[i])
        zt = max(z_rib, zb + 0.03)
        r_left.append(bm_b.verts.new((config.X_BASELINE - half_w, yi, zt)))
        r_right.append(bm_b.verts.new((config.X_BASELINE + half_w, yi, zt)))
        c_top.append(bm_b.verts.new((config.X_BASELINE, yi, zt)))
        c_bot.append(bm_b.verts.new((config.X_BASELINE, yi, min(zb, zt - 0.01))))

    for i in range(len(y_pts) - 1):
        f_top = bm_b.faces.new((r_left[i], r_right[i], r_right[i + 1], r_left[i + 1]))
        f_top.material_index = 0
        f_top.smooth = False
        if z_bed[i] < 0.02 or z_bed[i + 1] < 0.02:
            try:
                f_curt = bm_b.faces.new((c_top[i], c_bot[i], c_bot[i + 1], c_top[i + 1]))
                f_curt.material_index = 0
                f_curt.smooth = False
            except ValueError:
                pass

    # Two headland survey beacons marking the straight baseline anchor capes
    for y_cape in (-3.80, +4.40):
        zc = config.mv_terrain_height_at(config.X_BASELINE, y_cape)
        _bm_add_cylinder(bm_b, (config.X_BASELINE, y_cape, max(zc, 0.0) + 0.14), 0.055, 0.038, 0.30, 12, mat_idx=1)
        _bm_add_cylinder(bm_b, (config.X_BASELINE, y_cape, max(zc, 0.0) + 0.31), 0.070, 0.070, 0.08, 12, mat_idx=0)

    esas_obj = _finalize_bmesh_object(
        name="Esas_Hat_Ribbon",
        bm=bm_b,
        col=col,
        materials=[mat_base, mat_steel],
        cast_shadow=False,
    )

    # --- 2. Zone_Ic_Sular (recessed coastal bay strictly behind Esas Hat) ---
    nx, ny = 28, 48
    ys = np.linspace(-4.10, +4.55, ny, dtype=np.float64)
    xs = np.linspace(-7.50, config.X_BASELINE - 0.03, nx, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    Z_bed = config.evaluate_mavi_vatan_dem(X, Y)["z_terrain"]

    bm_ic = bmesh.new()
    v_grid: Dict[Tuple[int, int], bmesh.types.BMVert] = {}

    def _gv(iy: int, ix: int) -> bmesh.types.BMVert:
        v = v_grid.get((iy, ix))
        if v is None:
            v = bm_ic.verts.new((float(xs[ix]), float(ys[iy]), 0.028))
            v_grid[(iy, ix)] = v
        return v

    for iy in range(ny - 1):
        for ix in range(nx - 1):
            # Keep cells inside the sheltered bay behind Esas Hat where seabed is underwater
            z_avg = 0.25 * (Z_bed[iy, ix] + Z_bed[iy, ix + 1] + Z_bed[iy + 1, ix + 1] + Z_bed[iy + 1, ix])
            if z_avg < 0.005:
                f = bm_ic.faces.new((_gv(iy, ix), _gv(iy, ix + 1), _gv(iy + 1, ix + 1), _gv(iy + 1, ix)))
                f.material_index = 0
                f.smooth = True

    ic_obj = _finalize_bmesh_object(
        name="Zone_Ic_Sular",
        bm=bm_ic,
        col=col,
        materials=[mat_ic],
        cast_shadow=False,
    )
    return {"esas_hat": esas_obj, "ic_sular": ic_obj}


def _animate_territorial_shapekey(obj: bpy.types.Object, sk_name: str = "SK_12NM") -> None:
    """Drive 6 NM -> 12 NM shape key 1:1 with `config.territorial_nm_at_frame` across F1..120."""
    sk = obj.data.shape_keys
    if sk is None or sk_name not in sk.key_blocks:
        return
    kb = sk.key_blocks[sk_name]
    sample_frames = list(range(1, 46, 22)) + list(range(45, 71, 2)) + [85, 120]
    seen = set()
    for f in sorted(sample_frames):
        if f in seen:
            continue
        seen.add(f)
        nm = config.territorial_nm_at_frame(f)
        frac = (nm - 6.0) / 6.0
        kb.value = float(np.clip(frac, 0.0, 1.0))
        kb.keyframe_insert(data_path="value", frame=f)
    _set_fcurve_interp(sk.animation_data, interpolation="LINEAR")


def _build_kara_sulari_and_bitisik(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build animated Zone_Kara_Sulari (6->12 NM full column + airspace + curtain)
    and Zone_Bitisik_Bolge (outer 24 NM contiguous zone marker band + curtain).
    """
    x_base = float(config.X_BASELINE)
    x_t6 = float(config.nm_to_x(6.0))     # -3.30
    x_t12 = float(config.nm_to_x(12.0))   # -1.20
    x_c24 = float(config.nm_to_x(24.0))   # +0.85

    mat_kara = _get_mat("zone_kara_sulari", config.COLORS_LINEAR["zone_kara_sulari"], alpha=0.34, emission=0.22)
    mat_air = _get_mat("zone_airspace", (0.28, 0.72, 0.98, 1.0), alpha=0.16, emission=0.18)
    mat_curt_k = _get_mat("curtain_kara_sulari", config.COLORS_LINEAR["zone_kara_sulari"], alpha=0.58, emission=0.85)
    mat_bit = _get_mat("zone_bitisik", config.COLORS_LINEAR["zone_bitisik"], alpha=0.26, emission=0.18)
    mat_curt_b = _get_mat("curtain_bitisik", config.COLORS_LINEAR["zone_bitisik"], alpha=0.54, emission=0.75)

    # --- 1. Zone_Kara_Sulari (Top surface slab + front cutaway water-column + airspace roof + curtain) ---
    nx, ny = 24, 56
    us = np.linspace(0.0, 1.0, nx, dtype=np.float64)
    ys = np.linspace(config.Y_MIN + 0.02, config.Y_MAX - 0.02, ny, dtype=np.float64)

    def _kara_coords(x_outer: float) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int], List[bool]]:
        verts: List[Tuple[float, float, float]] = []
        faces: List[Tuple[int, ...]] = []
        mats: List[int] = []
        smooths: List[bool] = []

        xs_k = x_base + us * (x_outer - x_base)
        Xk, Yk = np.meshgrid(xs_k, ys, indexing="xy")
        Z_bed_k = config.evaluate_mavi_vatan_dem(Xk, Yk)["z_terrain"]

        # (a) Water-surface sovereignty band (Z = +0.036 BU, slot 0: Mat_Zone_KaraSulari)
        base_top = len(verts)
        for iy in range(ny):
            for ix in range(nx):
                # Tuck subtly below island crest if land pokes above water so island emerges cleanly
                verts.append((float(xs_k[ix]), float(ys[iy]), 0.036))
        for iy in range(ny - 1):
            for ix in range(nx - 1):
                r0 = base_top + iy * nx
                r1 = base_top + (iy + 1) * nx
                faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
                mats.append(0)
                smooths.append(True)

        # (b) Front cutaway full-column slab (Y = Y_MIN + 0.015, Z from +0.036 down to seabed, slot 0)
        base_cut = len(verts)
        y_front = float(config.Y_MIN + 0.015)
        for ix in range(nx):
            zb = min(float(Z_bed_k[0, ix]), 0.01)
            verts.append((float(xs_k[ix]), y_front, 0.036))
            verts.append((float(xs_k[ix]), y_front, zb))
        for ix in range(nx - 1):
            i0 = base_cut + 2 * ix
            i1 = base_cut + 2 * (ix + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(0)
            smooths.append(False)

        # (c) Airspace Sovereignty Crown hovering at Z = +0.56 BU (slot 1: Mat_Zone_Airspace)
        z_air = 0.56
        base_air = len(verts)
        ny_a = 18
        ys_a = np.linspace(config.Y_MIN + 0.08, config.Y_MAX - 0.08, ny_a, dtype=np.float64)
        for iy in range(ny_a):
            verts.append((x_base + 0.04, float(ys_a[iy]), z_air))
            verts.append((x_outer - 0.02, float(ys_a[iy]), z_air))
        for iy in range(ny_a - 1):
            i0 = base_air + 2 * iy
            i1 = base_air + 2 * (iy + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(1)
            smooths.append(False)

        # Front airspace face along Y = Y_MIN + 0.08 showing vertical airspace sovereignty volume
        base_af = len(verts)
        verts.append((x_base + 0.04, float(config.Y_MIN + 0.08), z_air))
        verts.append((x_base + 0.04, float(config.Y_MIN + 0.08), 0.036))
        verts.append((x_outer - 0.02, float(config.Y_MIN + 0.08), 0.036))
        verts.append((x_outer - 0.02, float(config.Y_MIN + 0.08), z_air))
        faces.append((base_af, base_af + 1, base_af + 2, base_af + 3))
        mats.append(1)
        smooths.append(False)

        # (d) Crisp outer boundary curtain at X = x_outer (seabed -> +0.60 BU, slot 2: Mat_Curtain_KaraSulari)
        base_curt = len(verts)
        z_curt_top = 0.60
        for iy in range(ny):
            zb = min(float(Z_bed_k[iy, -1]), 0.0)
            verts.append((x_outer, float(ys[iy]), z_curt_top))
            verts.append((x_outer, float(ys[iy]), zb))
        for iy in range(ny - 1):
            i0 = base_curt + 2 * iy
            i1 = base_curt + 2 * (iy + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(2)
            smooths.append(False)

        # Crisp top crest ribbon + waterline rail on outer boundary curtain (slot 2)
        for z_rail, hw in ((z_curt_top, 0.055), (0.045, 0.065)):
            base_r = len(verts)
            for iy in range(ny):
                verts.append((x_outer - hw, float(ys[iy]), z_rail))
                verts.append((x_outer + hw, float(ys[iy]), z_rail))
            for iy in range(ny - 1):
                i0 = base_r + 2 * iy
                i1 = base_r + 2 * (iy + 1)
                faces.append((i0, i0 + 1, i1 + 1, i1))
                mats.append(2)
                smooths.append(False)

        return np.asarray(verts, dtype=np.float32), faces, mats, smooths

    v6, faces_k, mats_k, smooths_k = _kara_coords(x_t6)
    v12, _, _, _ = _kara_coords(x_t12)

    mesh_k = bpy.data.meshes.new("Zone_Kara_Sulari_Mesh")
    mesh_k.from_pydata(v6.tolist(), [], faces_k)
    mesh_k.materials.append(mat_kara)
    mesh_k.materials.append(mat_air)
    mesh_k.materials.append(mat_curt_k)
    mesh_k.polygons.foreach_set("material_index", mats_k)
    mesh_k.polygons.foreach_set("use_smooth", smooths_k)
    mesh_k.update()

    kara_obj = bpy.data.objects.new("Zone_Kara_Sulari", mesh_k)
    _link_to_collection(kara_obj, col)
    kara_obj.visible_shadow = False
    kara_obj.shape_key_add(name="Basis", from_mix=False)
    sk_12 = kara_obj.shape_key_add(name="SK_12NM", from_mix=False)
    sk_12.data.foreach_set("co", v12.ravel())
    _animate_territorial_shapekey(kara_obj, "SK_12NM")
    _set_mode1_visibility(kara_obj)

    # --- 2. Zone_Bitisik_Bolge (Contiguous Zone: x_terr -> 24 NM [+0.85], no airspace crown!) ---
    def _bitisik_coords(x_inner: float) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int], List[bool]]:
        verts: List[Tuple[float, float, float]] = []
        faces: List[Tuple[int, ...]] = []
        mats: List[int] = []
        smooths: List[bool] = []

        nx_b = 14
        us_b = np.linspace(0.0, 1.0, nx_b, dtype=np.float64)
        xs_b = x_inner + 0.03 + us_b * (x_c24 - (x_inner + 0.03))
        Xb, Yb = np.meshgrid(xs_b, ys, indexing="xy")
        Z_bed_b = config.evaluate_mavi_vatan_dem(Xb, Yb)["z_terrain"]

        # Surface marker band (Z = +0.029 BU, slot 0: Mat_Zone_Bitisik)
        base_top = len(verts)
        for iy in range(ny):
            for ix in range(nx_b):
                verts.append((float(xs_b[ix]), float(ys[iy]), 0.029))
        for iy in range(ny - 1):
            for ix in range(nx_b - 1):
                r0 = base_top + iy * nx_b
                r1 = base_top + (iy + 1) * nx_b
                faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
                mats.append(0)
                smooths.append(True)

        # Front cutaway marker strip along Y = Y_MIN + 0.018 (upper water column only, 0 -> seabed)
        base_cut = len(verts)
        y_front = float(config.Y_MIN + 0.018)
        for ix in range(nx_b):
            zb = min(float(Z_bed_b[0, ix]), -0.02)
            verts.append((float(xs_b[ix]), y_front, 0.029))
            verts.append((float(xs_b[ix]), y_front, zb))
        for ix in range(nx_b - 1):
            i0 = base_cut + 2 * ix
            i1 = base_cut + 2 * (ix + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(0)
            smooths.append(False)

        # 24 NM Outer Boundary Curtain at X = x_c24 (seabed -> +0.30 BU, slot 1: Mat_Curtain_Bitisik)
        base_c = len(verts)
        z_c_top = 0.30
        for iy in range(ny):
            zb = min(float(Z_bed_b[iy, -1]), -0.02)
            verts.append((x_c24, float(ys[iy]), z_c_top))
            verts.append((x_c24, float(ys[iy]), zb))
        for iy in range(ny - 1):
            i0 = base_c + 2 * iy
            i1 = base_c + 2 * (iy + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(1)
            smooths.append(False)

        # Crisp top crest bar on 24 NM boundary (slot 1)
        base_r = len(verts)
        for iy in range(ny):
            verts.append((x_c24 - 0.048, float(ys[iy]), z_c_top))
            verts.append((x_c24 + 0.048, float(ys[iy]), z_c_top))
        for iy in range(ny - 1):
            i0 = base_r + 2 * iy
            i1 = base_r + 2 * (iy + 1)
            faces.append((i0, i0 + 1, i1 + 1, i1))
            mats.append(1)
            smooths.append(False)

        return np.asarray(verts, dtype=np.float32), faces, mats, smooths

    vb6, faces_b, mats_b, smooths_b = _bitisik_coords(x_t6)
    vb12, _, _, _ = _bitisik_coords(x_t12)

    mesh_b = bpy.data.meshes.new("Zone_Bitisik_Bolge_Mesh")
    mesh_b.from_pydata(vb6.tolist(), [], faces_b)
    mesh_b.materials.append(mat_bit)
    mesh_b.materials.append(mat_curt_b)
    mesh_b.polygons.foreach_set("material_index", mats_b)
    mesh_b.polygons.foreach_set("use_smooth", smooths_b)
    mesh_b.update()

    bit_obj = bpy.data.objects.new("Zone_Bitisik_Bolge", mesh_b)
    _link_to_collection(bit_obj, col)
    bit_obj.visible_shadow = False
    bit_obj.shape_key_add(name="Basis", from_mix=False)
    sk_b12 = bit_obj.shape_key_add(name="SK_12NM", from_mix=False)
    sk_b12.data.foreach_set("co", vb12.ravel())
    _animate_territorial_shapekey(bit_obj, "SK_12NM")
    _set_mode1_visibility(bit_obj)

    return {"kara_sulari": kara_obj, "bitisik_bolge": bit_obj}


def _build_kita_sahanligi_and_meb(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build Zone_Kita_Sahanligi (SEABED & SUBSURFACE STRATA ONLY in glowing amber-gold)
    and Zone_MEB (200 NM translucent sapphire water-column + crisp 200 NM outer curtain).
    """
    x_base = float(config.X_BASELINE)
    x_c24 = float(config.nm_to_x(24.0))    # +0.85
    x_meb = float(config.nm_to_x(200.0))   # +9.40

    mat_kita = _get_mat("zone_kita_sahanligi", config.COLORS_LINEAR["zone_kita_sahanligi"], alpha=0.52, emission=0.75)
    mat_contour = _get_mat("shelf_contour", (1.0, 0.72, 0.10, 1.0), alpha=0.92, emission=1.55)
    mat_meb = _get_mat("zone_meb", config.COLORS_LINEAR["zone_meb"], alpha=0.22, emission=0.16)
    mat_curt_meb = _get_mat("curtain_meb", config.COLORS_LINEAR["zone_meb"], alpha=0.66, emission=1.05)

    # --- 1. Zone_Kita_Sahanligi (Seabed + Subsurface Strata ONLY, X in [X_BASELINE, X_MEB]) ---
    nx_s, ny_s = 76, 56
    xs_s = np.linspace(x_base, x_meb, nx_s, dtype=np.float64)
    ys_s = np.linspace(config.Y_MIN + 0.02, config.Y_MAX - 0.02, ny_s, dtype=np.float64)
    Xs, Ys = np.meshgrid(xs_s, ys_s, indexing="xy")
    dem_s = config.evaluate_mavi_vatan_dem(Xs, Ys)
    Z_bed = dem_s["z_terrain"]
    Z_bedr = dem_s["z_bedrock"]

    bm_k = bmesh.new()
    v_grid: Dict[Tuple[int, int], bmesh.types.BMVert] = {}

    def _gvk(iy: int, ix: int) -> bmesh.types.BMVert:
        v = v_grid.get((iy, ix))
        if v is None:
            v = bm_k.verts.new((float(xs_s[ix]), float(ys_s[iy]), float(Z_bed[iy, ix]) + 0.032))
            v_grid[(iy, ix)] = v
        return v

    # Glowing amber-gold seabed contour layer (skipping dry land/island above -0.02 BU)
    for iy in range(ny_s - 1):
        for ix in range(nx_s - 1):
            z_max_c = max(Z_bed[iy, ix], Z_bed[iy, ix + 1], Z_bed[iy + 1, ix + 1], Z_bed[iy + 1, ix])
            if z_max_c < -0.015:
                f = bm_k.faces.new((_gvk(iy, ix), _gvk(iy, ix + 1), _gvk(iy + 1, ix + 1), _gvk(iy + 1, ix)))
                f.material_index = 0
                f.smooth = True

    # Subsurface geological crust band along the front cutaway wall (Y = Y_MIN - 0.016)
    # hugging strictly between seabed Z_bed and subsurface Z_bedrock — proves seabed+subsoil scope!
    y_front_out = float(config.Y_MIN - 0.016)
    prev_t = None
    prev_b = None
    for ix in range(nx_s):
        zt = float(Z_bed[0, ix])
        zb = float(Z_bedr[0, ix])
        if zt >= -0.01:
            prev_t = None
            prev_b = None
            continue
        vt = bm_k.verts.new((float(xs_s[ix]), y_front_out, zt + 0.015))
        vb = bm_k.verts.new((float(xs_s[ix]), y_front_out, zb - 0.02))
        if prev_t is not None and prev_b is not None:
            f = bm_k.faces.new((prev_t, prev_b, vb, vt))
            f.material_index = 0
            f.smooth = False
        prev_t = vt
        prev_b = vb

    # Crisp glowing amber bathymetric contour ribs hugging seabed at Shelf Break (-200 m),
    # Mid-Slope (~-1400 m), and 200 NM outer seabed edge (slot 1: Mat_Shelf_Contour)
    for x_rib, rib_w in ((config.X_SHELF_BREAK, 0.11), (config.X_SLOPE_FOOT, 0.10), (x_meb, 0.12)):
        left_vs = []
        right_vs = []
        for iy in range(ny_s):
            yi = float(ys_s[iy])
            # Follow natural shelf break curvature subtly on shelf break rib
            xr = x_rib
            if abs(x_rib - config.X_SHELF_BREAK) < 0.01:
                xr = x_rib + 0.45 * math.sin(0.45 * yi + 0.5)
            z_l = config.mv_terrain_height_at(xr - 0.5 * rib_w, yi) + 0.048
            z_r = config.mv_terrain_height_at(xr + 0.5 * rib_w, yi) + 0.048
            left_vs.append(bm_k.verts.new((xr - 0.5 * rib_w, yi, z_l)))
            right_vs.append(bm_k.verts.new((xr + 0.5 * rib_w, yi, z_r)))
        for iy in range(ny_s - 1):
            f = bm_k.faces.new((left_vs[iy], right_vs[iy], right_vs[iy + 1], left_vs[iy + 1]))
            f.material_index = 1
            f.smooth = True

    kita_obj = _finalize_bmesh_object(
        name="Zone_Kita_Sahanligi",
        bm=bm_k,
        col=col,
        materials=[mat_kita, mat_contour],
        cast_shadow=False,
    )

    # --- 2. Zone_MEB (Exclusive Economic Zone: translucent sapphire water-column + 200 NM curtain) ---
    nx_m, ny_m = 42, 56
    xs_m = np.linspace(x_c24 + 0.03, x_meb, nx_m, dtype=np.float64)
    ys_m = np.linspace(config.Y_MIN + 0.02, config.Y_MAX - 0.02, ny_m, dtype=np.float64)
    Xm, Ym = np.meshgrid(xs_m, ys_m, indexing="xy")
    Z_bed_m = config.evaluate_mavi_vatan_dem(Xm, Ym)["z_terrain"]

    bm_m = bmesh.new()

    # Sapphire surface band (Z = +0.024 BU, slot 0: Mat_Zone_MEB)
    v_top = [
        [bm_m.verts.new((float(xs_m[ix]), float(ys_m[iy]), 0.024)) for ix in range(nx_m)]
        for iy in range(ny_m)
    ]
    for iy in range(ny_m - 1):
        for ix in range(nx_m - 1):
            f = bm_m.faces.new((v_top[iy][ix], v_top[iy][ix + 1], v_top[iy + 1][ix + 1], v_top[iy + 1][ix]))
            f.material_index = 0
            f.smooth = True

    # Translucent sapphire front cutaway water-column face along Y = Y_MIN + 0.022 (Z: +0.024 -> seabed)
    y_front_m = float(config.Y_MIN + 0.022)
    f_top_v = [bm_m.verts.new((float(xs_m[ix]), y_front_m, 0.024)) for ix in range(nx_m)]
    f_bot_v = [bm_m.verts.new((float(xs_m[ix]), y_front_m, float(Z_bed_m[0, ix]) + 0.03)) for ix in range(nx_m)]
    for ix in range(nx_m - 1):
        f = bm_m.faces.new((f_top_v[ix], f_bot_v[ix], f_bot_v[ix + 1], f_top_v[ix + 1]))
        f.material_index = 0
        f.smooth = False

    # Bold 200 NM Outer Boundary Curtain at X = x_meb (+9.40) separating MEB from Açık Deniz (slot 1)
    z_meb_top = 0.48
    c_top_v = [bm_m.verts.new((x_meb, float(ys_m[iy]), z_meb_top)) for iy in range(ny_m)]
    c_bot_v = [bm_m.verts.new((x_meb, float(ys_m[iy]), float(Z_bed_m[iy, -1]) + 0.02)) for iy in range(ny_m)]
    for iy in range(ny_m - 1):
        f = bm_m.faces.new((c_top_v[iy], c_bot_v[iy], c_bot_v[iy + 1], c_top_v[iy + 1]))
        f.material_index = 1
        f.smooth = False

    # Crisp glowing top rail & sea-level marker rail along X = x_meb (slot 1)
    for z_rail, hw in ((z_meb_top, 0.068), (0.040, 0.075)):
        rl = [bm_m.verts.new((x_meb - hw, float(ys_m[iy]), z_rail)) for iy in range(ny_m)]
        rr = [bm_m.verts.new((x_meb + hw, float(ys_m[iy]), z_rail)) for iy in range(ny_m)]
        for iy in range(ny_m - 1):
            f = bm_m.faces.new((rl[iy], rr[iy], rr[iy + 1], rl[iy + 1]))
            f.material_index = 1
            f.smooth = False

    meb_obj = _finalize_bmesh_object(
        name="Zone_MEB",
        bm=bm_m,
        col=col,
        materials=[mat_meb, mat_curt_meb],
        cast_shadow=False,
    )

    return {"kita_sahanligi": kita_obj, "meb": meb_obj}


# =============================================================================
# 5. ARCHITECTURAL MARITIME FEATURES (GROUNDED / SEA-LEVEL EXACT)
# =============================================================================

def _build_port_lighthouse_and_island(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build grounded Anatolian coastal port pier, red-white lighthouse & coastal island details."""
    structs = config.get_mavi_vatan_structures()
    lh = structs["lighthouse"]
    pier = structs["port_pier"]
    isl = structs["island_center"]

    mat_conc = _get_mat("concrete_structure", config.COLORS_LINEAR["dam_concrete"])
    mat_red = _get_mat("lighthouse_red", config.COLORS_LINEAR["border_red"])
    mat_white = _get_mat("lighthouse_white", config.COLORS_LINEAR["border_white"])
    mat_beacon = _get_mat("beacon_emissive", (1.0, 0.85, 0.30, 1.0), emission=4.2)
    mat_steel = _get_mat("marine_steel", (0.22, 0.27, 0.33, 1.0))
    mat_accent = _get_mat("vessel_accent", config.COLORS_LINEAR["zone_kita_sahanligi"])
    mat_orange = _get_mat("container_orange", (0.85, 0.32, 0.08, 1.0))

    # --- 1. Anatolian Coastal Port Pier (`Anadolu_Liman_Iskele`) ---
    bm_p = bmesh.new()
    px, py = float(pier["x"]), float(pier["y"])
    z_deck = 0.115
    # Grounded concrete quay apron embedded solidly into coastal slope (z_bottom = -0.35 BU)
    _bm_add_box(bm_p, (px - 0.12, py, 0.5 * (z_deck - 0.35)), (0.72, 0.88, z_deck + 0.35), mat_idx=0)
    # Main T-pier finger extending seaward (+X) into the bay
    _bm_add_box(bm_p, (px + 0.52, py + 0.05, z_deck - 0.04), (0.92, 0.30, 0.085), mat_idx=0)
    # T-head mooring berth
    _bm_add_box(bm_p, (px + 0.96, py + 0.05, z_deck - 0.04), (0.24, 0.68, 0.090), mat_idx=0)
    # Pier pilings reaching straight down into the seabed
    for dx in (0.25, 0.55, 0.85, 0.96):
        for dy in (-0.11, +0.21):
            zb = config.mv_terrain_height_at(px + dx, py + dy)
            h_pile = max(z_deck - zb + 0.14, 0.22)
            _bm_add_cylinder(
                bm_p,
                (px + dx, py + dy, z_deck - 0.04 - 0.5 * h_pile),
                0.028,
                0.028,
                h_pile,
                8,
                mat_idx=1,
            )
    # Harbor warehouse + twin coastal port cranes + stacked pier containers
    _bm_add_box(bm_p, (px - 0.22, py - 0.16, z_deck + 0.11), (0.38, 0.34, 0.22), mat_idx=2)
    _bm_add_box(bm_p, (px - 0.22, py - 0.16, z_deck + 0.23), (0.41, 0.37, 0.035), mat_idx=4)
    # Coastal gantry crane on pier
    _bm_add_box(bm_p, (px + 0.50, py + 0.05, z_deck + 0.18), (0.12, 0.18, 0.34), mat_idx=3)
    _bm_add_box(bm_p, (px + 0.64, py + 0.05, z_deck + 0.34), (0.52, 0.07, 0.055), mat_idx=3)
    # Small pier containers
    _bm_add_box(bm_p, (px + 0.02, py + 0.22, z_deck + 0.055), (0.20, 0.09, 0.10), mat_idx=4)
    _bm_add_box(bm_p, (px + 0.02, py + 0.11, z_deck + 0.055), (0.20, 0.09, 0.10), mat_idx=3)

    pier_obj = _finalize_bmesh_object(
        name="Anadolu_Liman_Iskele",
        bm=bm_p,
        col=col,
        materials=[mat_conc, mat_steel, mat_white, mat_accent, mat_orange],
        cast_shadow=True,
    )

    # --- 2. Coastal Cape Lighthouse (`Deniz_Feneri`) ---
    bm_l = bmesh.new()
    lx, ly, lz = float(lh["x"]), float(lh["y"]), float(lh["z"])
    z_base = max(lz, 0.05) - 0.14
    # Octagonal stone foundation plinth embedded deeply into cape rock
    _bm_add_cylinder(bm_l, (lx, ly, z_base + 0.11), 0.145, 0.125, 0.22, 8, mat_idx=0, smooth=False)
    # 4 alternating white/red tapered tower bands
    z_cur = z_base + 0.22
    r_bot = 0.098
    r_top = 0.062
    h_tower = 0.48
    n_bands = 4
    for b in range(n_bands):
        t0 = b / n_bands
        t1 = (b + 1) / n_bands
        rb = r_bot + (r_top - r_bot) * t0
        rt = r_bot + (r_top - r_bot) * t1
        hb = h_tower / n_bands
        mat_i = 2 if (b % 2 == 0) else 1  # white, red, white, red
        _bm_add_cylinder(bm_l, (lx, ly, z_cur + 0.5 * hb), rb, rt, hb, 16, mat_idx=mat_i)
        z_cur += hb
    # Black gallery deck, glowing amber-white lantern room & conical red dome
    _bm_add_cylinder(bm_l, (lx, ly, z_cur + 0.015), 0.092, 0.092, 0.030, 16, mat_idx=3)
    _bm_add_cylinder(bm_l, (lx, ly, z_cur + 0.075), 0.058, 0.058, 0.095, 16, mat_idx=4)
    _bm_add_cylinder(bm_l, (lx, ly, z_cur + 0.155), 0.072, 0.006, 0.085, 16, mat_idx=1)

    lh_obj = _finalize_bmesh_object(
        name="Deniz_Feneri",
        bm=bm_l,
        col=col,
        materials=[mat_conc, mat_red, mat_white, mat_steel, mat_beacon],
        cast_shadow=True,
    )

    # --- 3. Coastal Anatolian Island Village & Beacon (`Ada_Kiyi_Yerlesimi`) ---
    bm_a = bmesh.new()
    ix, iy = float(isl["x"]), float(isl["y"])
    # Whitewashed Mediterranean cottages grounded solidly on the sunny SE slope of the island
    house_specs = [
        (ix + 0.18, iy - 0.18, 0.14, 0.11, 0.11, 0.25),
        (ix + 0.34, iy - 0.06, 0.12, 0.10, 0.10, -0.15),
        (ix + 0.02, iy - 0.26, 0.13, 0.10, 0.10, 0.40),
        (ix - 0.16, iy - 0.15, 0.12, 0.11, 0.10, 0.10),
    ]
    for hx, hy, sx, sy, sz, rz in house_specs:
        zh = config.mv_terrain_height_at(hx, hy)
        if zh > 0.04:
            _bm_add_box(bm_a, (hx, hy, zh + 0.5 * sz - 0.05), (sx, sy, sz + 0.10), mat_idx=0, rot_euler=(0, 0, rz))
            _bm_add_box(bm_a, (hx, hy, zh + sz + 0.015), (sx * 1.08, sy * 1.08, 0.032), mat_idx=1, rot_euler=(0, 0, rz))
    # Small white navigation beacon on the island summit
    z_top_isl = config.mv_terrain_height_at(ix, iy)
    _bm_add_cylinder(bm_a, (ix, iy, z_top_isl + 0.08), 0.042, 0.028, 0.24, 12, mat_idx=0)
    _bm_add_cylinder(bm_a, (ix, iy, z_top_isl + 0.22), 0.032, 0.032, 0.055, 12, mat_idx=2)

    ada_obj = _finalize_bmesh_object(
        name="Ada_Kiyi_Yerlesimi",
        bm=bm_a,
        col=col,
        materials=[mat_white, mat_orange, mat_beacon],
        cast_shadow=True,
    )

    return {"pier": pier_obj, "lighthouse": lh_obj, "island": ada_obj}


def _build_offshore_wind_turbines(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build 4 grounded offshore wind turbines on the shallow shelf with spinning 3-blade rotors."""
    turbines = config.get_mavi_vatan_structures()["wind_turbines"]
    mat_white = _get_mat("wind_turbine", (0.93, 0.95, 0.97, 1.0))
    mat_yellow = _get_mat("vessel_accent", config.COLORS_LINEAR["zone_kita_sahanligi"])
    mat_steel = _get_mat("marine_steel", (0.24, 0.28, 0.33, 1.0))

    created: List[bpy.types.Object] = []
    for t in turbines:
        tid = int(t["id"])
        tx, ty = float(t["x"]), float(t["y"])
        z_bed = float(t["z_seabed"])
        hub_z = float(t["hub_z"]) + 0.06
        r_rotor = float(t["rotor_radius"]) + 0.04

        # Tower + monopile foundation (embedded -0.14 BU below seabed!)
        bm_t = bmesh.new()
        z_pile_bot = z_bed - 0.14
        z_trans_top = 0.13
        h_pile = max(z_trans_top - z_pile_bot, 0.25)
        # Submerged steel monopile
        _bm_add_cylinder(bm_t, (tx, ty, z_pile_bot + 0.5 * (0.02 - z_pile_bot)), 0.046, 0.044, max(0.02 - z_pile_bot, 0.10), 12, mat_idx=2)
        # Yellow offshore transition piece + access collar above sea level
        _bm_add_cylinder(bm_t, (tx, ty, 0.075), 0.048, 0.045, 0.13, 12, mat_idx=1)
        _bm_add_cylinder(bm_t, (tx, ty, 0.135), 0.072, 0.072, 0.022, 12, mat_idx=1)
        # Tapered white tubular tower up to nacelle
        h_tower = hub_z - 0.13
        _bm_add_cylinder(bm_t, (tx, ty, 0.13 + 0.5 * h_tower), 0.042, 0.024, h_tower, 14, mat_idx=0)
        # Streamlined nacelle facing seaward (+X, slightly -Y)
        _bm_add_box(bm_t, (tx - 0.02, ty, hub_z), (0.14, 0.068, 0.068), mat_idx=0)

        tower_obj = _finalize_bmesh_object(
            name=f"Offshore_Turbin_{tid}",
            bm=bm_t,
            col=col,
            materials=[mat_white, mat_yellow, mat_steel],
            cast_shadow=True,
        )
        created.append(tower_obj)

        # Spinning 3-blade rotor centered at hub (tx + 0.065, ty, hub_z)
        bm_r = bmesh.new()
        # Nose cone along +X
        _bm_add_cylinder(bm_r, (0.025, 0.0, 0.0), 0.032, 0.008, 0.070, 12, mat_idx=0, rot_euler=(0.0, math.radians(90.0), 0.0))
        # 3 tapered airfoil blades in local YZ plane
        for b in range(3):
            ang = math.radians(b * 120.0)
            cy = math.sin(ang) * (0.52 * r_rotor)
            cz = math.cos(ang) * (0.52 * r_rotor)
            _bm_add_cylinder(
                bm_r,
                (0.0, cy, cz),
                0.024,
                0.006,
                r_rotor,
                6,
                mat_idx=0,
                rot_euler=(-ang, 0.0, 0.0),
                smooth=True,
            )

        rotor_obj = _finalize_bmesh_object(
            name=f"Offshore_Turbin_Rotor_{tid}",
            bm=bm_r,
            col=col,
            materials=[mat_white],
            cast_shadow=True,
        )
        rotor_obj.parent = tower_obj
        rotor_obj.location = (tx + 0.065, ty, hub_z)

        # Smooth continuous rotation across F1..120 (2.5 full revolutions)
        phase = math.radians(tid * 37.0)
        rotor_obj.rotation_mode = "XYZ"
        rotor_obj.rotation_euler = (phase, 0.0, 0.0)
        rotor_obj.keyframe_insert(data_path="rotation_euler", index=0, frame=config.FRAME_START)
        rotor_obj.rotation_euler = (phase + math.radians(900.0), 0.0, 0.0)
        rotor_obj.keyframe_insert(data_path="rotation_euler", index=0, frame=config.MODE_SWITCH_FRAME)
        _set_fcurve_interp(rotor_obj.animation_data, interpolation="LINEAR", data_path_filter="rotation_euler")

        created.append(rotor_obj)

    return created


def _build_offshore_vessels(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build realistic Turkish deepwater drilling ship (`Sondaj_Gemisi`) with seabed riser
    and international transit cargo freighter (`Ticaret_Gemisi`).
    """
    structs = config.get_mavi_vatan_structures()
    drill = structs["drilling_vessel"]
    cargo = structs["cargo_freighter"]

    mat_hull = _get_mat("vessel_hull", (0.62, 0.10, 0.10, 1.0))
    mat_super = _get_mat("ship_superstructure", (0.94, 0.96, 0.98, 1.0))
    mat_steel = _get_mat("marine_steel", (0.16, 0.21, 0.27, 1.0))
    mat_accent = _get_mat("vessel_accent", config.COLORS_LINEAR["zone_kita_sahanligi"])
    mat_heli = _get_mat("helipad_green", (0.12, 0.50, 0.26, 1.0))
    mat_orange = _get_mat("container_orange", (0.86, 0.34, 0.08, 1.0))
    mat_teal = _get_mat("container_teal", (0.06, 0.52, 0.56, 1.0))
    mat_red = _get_mat("lighthouse_red", config.COLORS_LINEAR["border_red"])
    mat_glow = _get_mat("shelf_contour", (1.0, 0.72, 0.12, 1.0), emission=1.4)

    # --- 1. Deepwater Drilling Vessel (`Sondaj_Gemisi`) on Continental Shelf ---
    bm_d = bmesh.new()
    L = float(drill["length"]) * 1.15   # ~1.55 BU for clear 70 mm tele readability
    B = float(drill["beam"]) * 1.15     # ~0.41 BU
    z_bed_rel = float(drill["z_seabed"]) - float(drill["z_sea"])

    # Sculpted drillship hull (length along local +X, waterline at local Z = 0)
    # Main midship hull body (draft -0.10 to freeboard +0.12)
    _bm_add_box(bm_d, (-0.06 * L, 0.0, 0.01), (0.72 * L, B, 0.22), mat_idx=0)
    # Tapered bow wedge (+X)
    bow_pts = [
        (0.30 * L, -0.50 * B, -0.09),
        (0.30 * L, +0.50 * B, -0.09),
        (0.52 * L, 0.0, -0.04),
        (0.30 * L, -0.50 * B, +0.13),
        (0.30 * L, +0.50 * B, +0.13),
        (0.55 * L, 0.0, +0.15),
    ]
    bv = [bm_d.verts.new(p) for p in bow_pts]
    for q in ((bv[0], bv[1], bv[2]), (bv[3], bv[5], bv[4]), (bv[0], bv[2], bv[5], bv[3]), (bv[1], bv[4], bv[5], bv[2]), (bv[0], bv[3], bv[4], bv[1])):
        f = bm_d.faces.new(q)
        f.material_index = 0
        f.smooth = False
    # Dark steel main working deck
    _bm_add_box(bm_d, (-0.04 * L, 0.0, 0.125), (0.68 * L, B * 0.92, 0.02), mat_idx=2)
    # Forward white 3-deck accommodation block & bridge wings
    _bm_add_box(bm_d, (0.20 * L, 0.0, 0.23), (0.22 * L, B * 0.86, 0.20), mat_idx=1)
    _bm_add_box(bm_d, (0.22 * L, 0.0, 0.34), (0.14 * L, B * 1.06, 0.07), mat_idx=1)
    # Bridge panoramic dark glass strip
    _bm_add_box(bm_d, (0.24 * L, 0.0, 0.345), (0.11 * L, B * 0.96, 0.032), mat_idx=2)
    # Circular bow helipad cantilevered forward over bow (+X)
    _bm_add_cylinder(bm_d, (0.44 * L, 0.0, 0.22), 0.155, 0.155, 0.024, 18, mat_idx=4, smooth=False)
    _bm_add_cylinder(bm_d, (0.44 * L, 0.0, 0.235), 0.125, 0.125, 0.008, 18, mat_idx=3, smooth=False)
    # Central tall pyramidal drilling derrick & red/amber crown block (iconic Fatih/Yavuz silhouette!)
    _bm_add_box(bm_d, (-0.04 * L, 0.0, 0.22), (0.18 * L, B * 0.65, 0.18), mat_idx=2)
    # 4 corner steel lattice legs converging upward to crown block at Z = +0.76 BU
    leg_bot = 0.085
    leg_top = 0.032
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx = -0.04 * L + sx * leg_bot
            by = sy * leg_bot
            tx = -0.04 * L + sx * leg_top
            ty = sy * leg_top
            mid = (0.5 * (bx + tx), 0.5 * (by + ty), 0.54)
            dx, dy, dz = tx - bx, ty - by, 0.48
            pitch = math.atan2(dx, dz)
            roll = -math.atan2(dy, dz)
            _bm_add_box(bm_d, mid, (0.022, 0.022, 0.50), mat_idx=1, rot_euler=(roll, pitch, 0.0))
    # Horizontal derrick cross-braces + vivid amber-gold crown block
    for zh, s_w in ((0.42, 0.14), (0.56, 0.11), (0.69, 0.085)):
        _bm_add_box(bm_d, (-0.04 * L, 0.0, zh), (s_w, s_w, 0.022), mat_idx=3)
    _bm_add_box(bm_d, (-0.04 * L, 0.0, 0.78), (0.075, 0.075, 0.065), mat_idx=3)
    # Aft pipe rack & twin deck cranes
    _bm_add_box(bm_d, (-0.28 * L, 0.0, 0.16), (0.20 * L, B * 0.70, 0.055), mat_idx=3)
    _bm_add_box(bm_d, (-0.18 * L, 0.36 * B, 0.28), (0.045, 0.045, 0.24), mat_idx=3)
    _bm_add_box(bm_d, (-0.28 * L, 0.36 * B, 0.39), (0.28, 0.028, 0.028), mat_idx=3, rot_euler=(0.0, -0.35, 0.0))
    # Vertical subsea marine drilling riser pipe descending straight down into the Continental Shelf seabed!
    riser_bot = z_bed_rel - 0.08
    riser_h = max(0.18 - riser_bot, 0.25)
    _bm_add_cylinder(bm_d, (-0.04 * L, 0.0, riser_bot + 0.5 * riser_h), 0.024, 0.024, riser_h, 12, mat_idx=2)
    # Glowing amber subsea BOP wellhead stack anchored right on the Continental Shelf seabed!
    _bm_add_box(bm_d, (-0.04 * L, 0.0, z_bed_rel + 0.03), (0.14, 0.14, 0.10), mat_idx=5)

    drill_obj = _finalize_bmesh_object(
        name="Sondaj_Gemisi",
        bm=bm_d,
        col=col,
        materials=[mat_hull, mat_super, mat_steel, mat_accent, mat_heli, mat_glow],
        cast_shadow=True,
    )
    drill_obj.location = (float(drill["x"]), float(drill["y"]), float(drill["z_sea"]))
    drill_obj.rotation_euler = (0.0, 0.0, math.radians(float(drill["heading_deg"])))

    # --- 2. International Transit Cargo Freighter (`Ticaret_Gemisi`) ---
    bm_c = bmesh.new()
    Lc = float(cargo["length"]) * 1.10
    Bc = float(cargo["beam"]) * 1.10

    # Dark navy-slate cargo hull
    _bm_add_box(bm_c, (-0.05 * Lc, 0.0, 0.015), (0.76 * Lc, Bc, 0.21), mat_idx=0)
    # Tapered bow (+X)
    cb_pts = [
        (0.33 * Lc, -0.50 * Bc, -0.09),
        (0.33 * Lc, +0.50 * Bc, -0.09),
        (0.53 * Lc, 0.0, -0.05),
        (0.33 * Lc, -0.50 * Bc, +0.12),
        (0.33 * Lc, +0.50 * Bc, +0.12),
        (0.56 * Lc, 0.0, +0.145),
    ]
    cbv = [bm_c.verts.new(p) for p in cb_pts]
    for q in ((cbv[0], cbv[1], cbv[2]), (cbv[3], cbv[5], cbv[4]), (cbv[0], cbv[2], cbv[5], cbv[3]), (cbv[1], cbv[4], cbv[5], cbv[2]), (cbv[0], cbv[3], cbv[4], cbv[1])):
        f = bm_c.faces.new(q)
        f.material_index = 0
        f.smooth = False
    # Red lower waterline boot stripe
    _bm_add_box(bm_c, (-0.04 * Lc, 0.0, -0.04), (0.74 * Lc, Bc * 1.01, 0.06), mat_idx=4)
    # Aft white superstructure & funnel
    _bm_add_box(bm_c, (-0.28 * Lc, 0.0, 0.23), (0.16 * Lc, Bc * 0.88, 0.22), mat_idx=1)
    _bm_add_box(bm_c, (-0.27 * Lc, 0.0, 0.355), (0.10 * Lc, Bc * 1.12, 0.06), mat_idx=1)
    _bm_add_cylinder(bm_c, (-0.34 * Lc, 0.0, 0.30), 0.042, 0.036, 0.16, 10, mat_idx=2)
    # Colorful stacked TEU shipping containers along cargo hold
    bay_xs = (-0.10 * Lc, +0.06 * Lc, +0.21 * Lc)
    bay_mats = ((2, 3, 4), (3, 5, 2), (4, 2, 3))
    for bi, bx in enumerate(bay_xs):
        for stack_idx, sy in enumerate((-0.24 * Bc, 0.0, +0.24 * Bc)):
            h_tiers = 2 if (bi == 2 and stack_idx != 1) else 3
            for tier in range(h_tiers):
                m_c = bay_mats[bi][(stack_idx + tier) % 3]
                _bm_add_box(
                    bm_c,
                    (bx, sy, 0.155 + tier * 0.062),
                    (0.135 * Lc, 0.21 * Bc, 0.056),
                    mat_idx=m_c,
                )

    cargo_obj = _finalize_bmesh_object(
        name="Ticaret_Gemisi",
        bm=bm_c,
        col=col,
        materials=[mat_steel, mat_super, mat_orange, mat_teal, mat_red, mat_accent],
        cast_shadow=True,
    )
    cx0, cy0 = float(cargo["x"]), float(cargo["y"])
    hdg = math.radians(float(cargo["heading_deg"]))
    cargo_obj.location = (cx0, cy0, float(cargo["z_sea"]))
    cargo_obj.rotation_euler = (0.0, 0.0, hdg)

    # Gentle international transit cruise forward along heading across F1..120
    cargo_obj.keyframe_insert(data_path="location", frame=config.FRAME_START)
    cargo_obj.location = (cx0 + 1.15 * math.cos(hdg), cy0 + 1.15 * math.sin(hdg), float(cargo["z_sea"]))
    cargo_obj.keyframe_insert(data_path="location", frame=config.MODE_SWITCH_FRAME)
    _set_fcurve_interp(cargo_obj.animation_data, interpolation="LINEAR", data_path_filter="location")

    return {"drilling_vessel": drill_obj, "cargo_freighter": cargo_obj}


# =============================================================================
# 6. 3D BATHYMETRY & MARITIME RIGHTS PROFILE PANEL (`Panel_Batimetri_Root`)
# =============================================================================

def _build_bathymetry_profile_panel(col: bpy.types.Collection) -> bpy.types.Object:
    """Build upper-right 3D Bathymetry & Maritime Jurisdiction Cross-Section Panel (F1–120)."""
    tf = get_panel_transform()
    W = float(tf["width"])    # 8.4 BU (local X in [-4.20, +4.20])
    H = float(tf["height"])   # 5.2 BU (local Z in [-2.60, +2.60])
    hw, hh = 0.5 * W, 0.5 * H

    root = bpy.data.objects.new(config.OBJ_PANEL_BATIMETRI, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.35
    _link_to_collection(root, col)
    root.location = tuple(tf["location"])
    root.rotation_euler = (0.0, 0.0, float(tf["rot_z_rad"]))
    root.visible_shadow = False
    _set_mode1_visibility(root)

    # Materials (self-lit high-contrast UI palette locked with @overlay #90)
    mat_back = _get_mat("panel_backing", (0.04, 0.07, 0.11, 1.0), emission=0.25)
    mat_border = _get_mat("panel_border", (0.28, 0.44, 0.62, 1.0), emission=0.45)
    mat_grid = _get_mat("panel_grid", (0.26, 0.36, 0.48, 1.0), emission=0.40)
    mat_text = _get_mat("panel_text", config.COLORS_LINEAR["label_text"], emission=1.15)
    mat_land = _get_mat("panel_land", (0.34, 0.30, 0.24, 1.0), emission=0.35)
    mat_water = _get_mat("panel_water", (0.05, 0.24, 0.40, 1.0), emission=0.42)
    mat_ic = _get_mat("panel_band_ic", config.COLORS_LINEAR["zone_ic_sular"], emission=0.85)
    mat_kara = _get_mat("panel_band_kara", config.COLORS_LINEAR["zone_kara_sulari"], emission=0.90)
    mat_bit = _get_mat("panel_band_bitisik", config.COLORS_LINEAR["zone_bitisik"], emission=0.85)
    mat_kita = _get_mat("panel_band_kita", config.COLORS_LINEAR["zone_kita_sahanligi"], emission=1.15)
    mat_meb = _get_mat("panel_band_meb", config.COLORS_LINEAR["zone_meb"], emission=0.85)
    mat_acik = _get_mat("panel_band_acik", config.COLORS_LINEAR["zone_acik_deniz"], emission=0.70)
    mat_gold = _get_mat("baseline_ribbon", config.COLORS_LINEAR["baseline_gold"], emission=1.20)

    # Plot bounds in panel local (X, Z)
    px0, px1 = -3.05, +3.90
    pz0, pz1 = -1.55, +1.45
    z_m_min, z_m_max = -3400.0, +1000.0

    def map_x(world_x: float) -> float:
        t = (world_x - config.X_MIN) / config.DOMAIN_LENGTH_X
        return px0 + t * (px1 - px0)

    def map_z_m(elev_m: float) -> float:
        t = (elev_m - z_m_min) / (z_m_max - z_m_min)
        return pz0 + float(np.clip(t, 0.0, 1.0)) * (pz1 - pz0)

    z_sea_p = map_z_m(0.0)
    z_200_p = map_z_m(-200.0)

    # Distinct front-to-back local Y planes (facing -Y, strictly zero Z-fighting)
    Y_BACK = 0.000
    Y_WATER = -0.014
    Y_BAND_BG = -0.020
    Y_LAND = -0.026
    Y_GRID = -0.032
    Y_KITA = -0.040
    Y_TOP_BAR = -0.044
    Y_TEXT = -0.056

    # --- 1. Static Backing Board, Frame, Grid, Bathymetry Profile & Seabed Kita Sahanligi ---
    bm = bmesh.new()

    # Backing box (Y in [0, +0.14])
    _bm_add_box(bm, (0.0, 0.070, 0.0), (W, 0.14, H), mat_idx=0)
    # Crisp outer perimeter border frame
    bt = 0.085
    _bm_add_box(bm, (0.0, -0.010, hh - 0.5 * bt), (W + 0.02, 0.16, bt), mat_idx=1)
    _bm_add_box(bm, (0.0, -0.010, -hh + 0.5 * bt), (W + 0.02, 0.16, bt), mat_idx=1)
    _bm_add_box(bm, (-hw + 0.5 * bt, -0.010, 0.0), (bt, 0.16, H), mat_idx=1)
    _bm_add_box(bm, (+hw - 0.5 * bt, -0.010, 0.0), (bt, 0.16, H), mat_idx=1)

    # Sample true E-W bathymetry profile at Y = 0.0 from config.py
    n_prof = 88
    xs_w = np.linspace(config.X_MIN, config.X_MAX, n_prof, dtype=np.float64)
    ys_w = np.zeros_like(xs_w)
    z_bu = config.evaluate_mavi_vatan_dem(xs_w, ys_w)["z_terrain"]
    z_m = config.mv_z_bu_to_meters(z_bu)

    prof_xz = [(map_x(float(xs_w[i])), map_z_m(float(z_m[i]))) for i in range(n_prof)]

    # Water fill between 0 m sea level and submerged seabed (slot 5: Mat_Panel_Water)
    for i in range(n_prof - 1):
        if z_m[i] < 0.0 or z_m[i + 1] < 0.0:
            x_a, z_a = prof_xz[i]
            x_b, z_b = prof_xz[i + 1]
            za_bot = min(z_a, z_sea_p)
            zb_bot = min(z_b, z_sea_p)
            v0 = bm.verts.new((x_a, Y_WATER, za_bot))
            v1 = bm.verts.new((x_b, Y_WATER, zb_bot))
            v2 = bm.verts.new((x_b, Y_WATER, z_sea_p))
            v3 = bm.verts.new((x_a, Y_WATER, z_sea_p))
            try:
                f = bm.faces.new((v0, v1, v2, v3))
                f.material_index = 5
                f.smooth = False
            except ValueError:
                pass

    # Solid land + seabed crustal polygon fill down to pz0 (slot 4: Mat_Panel_Land)
    for i in range(n_prof - 1):
        x_a, z_a = prof_xz[i]
        x_b, z_b = prof_xz[i + 1]
        v0 = bm.verts.new((x_a, Y_LAND, pz0))
        v1 = bm.verts.new((x_b, Y_LAND, pz0))
        v2 = bm.verts.new((x_b, Y_LAND, z_b))
        v3 = bm.verts.new((x_a, Y_LAND, z_a))
        try:
            f = bm.faces.new((v0, v1, v2, v3))
            f.material_index = 4
            f.smooth = False
        except ValueError:
            pass

    # Crisp surface & bathymetry outline
    _bm_add_polyline_ribbon_panel(bm, prof_xz, 0.036, Y_GRID - 0.002, mat_idx=3)

    # Horizontal depth reference grid lines (+800, 0, -200, -1500, -3200 m)
    for elev_m in (800.0, 0.0, -200.0, -1500.0, -3200.0):
        zp = map_z_m(elev_m)
        thick = 0.030 if abs(elev_m) < 1.0 else 0.016
        m_i = 5 if abs(elev_m) < 1.0 else 2
        _bm_add_quad_strip_panel(bm, px0, px1, zp - 0.5 * thick, zp + 0.5 * thick, Y_GRID, mat_idx=m_i)

    # Glowing Amber Kıta Sahanlığı seabed ribbon hugging ONLY seabed from Esas Hat -> 200 NM (slot 8)
    x_meb_w = float(config.nm_to_x(200.0))
    kita_pts = [
        (map_x(float(xs_w[i])), map_z_m(float(z_m[i])) + 0.025)
        for i in range(n_prof)
        if config.X_BASELINE <= xs_w[i] <= x_meb_w
    ]
    _bm_add_polyline_ribbon_panel(bm, kita_pts, 0.11, Y_KITA, mat_idx=8)

    # Static zone header strips: İç Sular, MEB (200 NM), Açık Deniz + vertical gold Esas Hat & 200 NM lines
    x_coast_bay = map_x(-7.25)
    x_base_p = map_x(config.X_BASELINE)
    x_c24_p = map_x(float(config.nm_to_x(24.0)))
    x_meb_p = map_x(x_meb_w)

    bar_z0, bar_z1 = +1.64, +2.06
    # İç Sular header bar (slot 6)
    _bm_add_quad_strip_panel(bm, x_coast_bay, x_base_p - 0.02, bar_z0, bar_z1, Y_TOP_BAR, mat_idx=6)
    # MEB header bar (slot 9)
    _bm_add_quad_strip_panel(bm, x_c24_p + 0.02, x_meb_p - 0.02, bar_z0, bar_z1, Y_TOP_BAR, mat_idx=9)
    # Açık Deniz header bar (slot 10)
    _bm_add_quad_strip_panel(bm, x_meb_p + 0.02, px1, bar_z0, bar_z1, Y_TOP_BAR, mat_idx=10)

    # Vertical dashed/solid boundary lines: Esas Hat (gold, slot 11), 24 NM (slot 7), 200 NM (slot 9)
    _bm_add_quad_strip_panel(bm, x_base_p - 0.022, x_base_p + 0.022, pz0, bar_z1, Y_KITA, mat_idx=11)
    _bm_add_quad_strip_panel(bm, x_c24_p - 0.016, x_c24_p + 0.016, pz0, bar_z1, Y_KITA, mat_idx=7)
    _bm_add_quad_strip_panel(bm, x_meb_p - 0.022, x_meb_p + 0.022, pz0, bar_z1, Y_KITA, mat_idx=9)

    # Bottom status pill backing strip (Z in [-2.42, -1.96])
    _bm_add_quad_strip_panel(bm, -3.95, +3.95, -2.40, -1.96, Y_BAND_BG, mat_idx=1)

    static_panel = _finalize_bmesh_object(
        name="Panel_Batimetri_Board",
        bm=bm,
        col=col,
        materials=[
            mat_back,    # 0
            mat_border,  # 1
            mat_grid,    # 2
            mat_text,    # 3
            mat_land,    # 4
            mat_water,   # 5
            mat_ic,      # 6
            mat_bit,     # 7
            mat_kita,    # 8
            mat_meb,     # 9
            mat_acik,    # 10
            mat_gold,    # 11
        ],
        cast_shadow=False,
    )
    static_panel.parent = root

    # --- 2. Animated Kara Suları (6 -> 12 NM) + Bitişik Bölge Header & Vertical Line Mesh ---
    def _anim_zone_verts(nm: float) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int]]:
        x_t_p = map_x(float(config.nm_to_x(nm)))
        verts = [
            # Quad 0: Kara Suları header bar (slot 0: mat_kara)
            (x_base_p + 0.02, Y_TOP_BAR, bar_z0),
            (x_t_p - 0.02, Y_TOP_BAR, bar_z0),
            (x_t_p - 0.02, Y_TOP_BAR, bar_z1),
            (x_base_p + 0.02, Y_TOP_BAR, bar_z1),
            # Quad 1: Kara Suları airspace indicator bar right above sea level (slot 0)
            (x_base_p + 0.02, Y_BAND_BG, z_sea_p + 0.02),
            (x_t_p - 0.02, Y_BAND_BG, z_sea_p + 0.02),
            (x_t_p - 0.02, Y_BAND_BG, z_sea_p + 0.34),
            (x_base_p + 0.02, Y_BAND_BG, z_sea_p + 0.34),
            # Quad 2: Kara Suları vertical boundary line (slot 0)
            (x_t_p - 0.024, Y_KITA - 0.004, pz0),
            (x_t_p + 0.024, Y_KITA - 0.004, pz0),
            (x_t_p + 0.024, Y_KITA - 0.004, bar_z1),
            (x_t_p - 0.024, Y_KITA - 0.004, bar_z1),
            # Quad 3: Bitişik Bölge header bar shrinking cleanly as Kara Suları widens (slot 1: mat_bit)
            (x_t_p + 0.02, Y_TOP_BAR, bar_z0),
            (x_c24_p - 0.02, Y_TOP_BAR, bar_z0),
            (x_c24_p - 0.02, Y_TOP_BAR, bar_z1),
            (x_t_p + 0.02, Y_TOP_BAR, bar_z1),
        ]
        faces = [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11), (12, 13, 14, 15)]
        mats = [0, 0, 0, 1]
        return np.asarray(verts, dtype=np.float32), faces, mats

    va6, f_az, m_az = _anim_zone_verts(6.0)
    va12, _, _ = _anim_zone_verts(12.0)

    mesh_az = bpy.data.meshes.new("Panel_Batimetri_ZonesAnim_Mesh")
    mesh_az.from_pydata(va6.tolist(), [], f_az)
    mesh_az.materials.append(mat_kara)
    mesh_az.materials.append(mat_bit)
    mesh_az.polygons.foreach_set("material_index", m_az)
    mesh_az.polygons.foreach_set("use_smooth", [False] * len(f_az))
    mesh_az.update()

    az_obj = bpy.data.objects.new("Panel_Batimetri_ZonesAnim", mesh_az)
    _link_to_collection(az_obj, col)
    az_obj.parent = root
    az_obj.visible_shadow = False
    az_obj.shape_key_add(name="Basis", from_mix=False)
    sk_az12 = az_obj.shape_key_add(name="SK_12NM", from_mix=False)
    sk_az12.data.foreach_set("co", va12.ravel())
    _animate_territorial_shapekey(az_obj, "SK_12NM")
    _set_mode1_visibility(az_obj)

    # --- 3. Verified Turkish Unicode Typography on Panel (`segoeuib.ttf`, ZERO `Bfont`) ---
    # Left elevation/depth axis ticks
    for lbl, elev_m in (("+800 m", 800.0), ("0 m", 0.0), ("-200 m", -200.0), ("-1500 m", -1500.0), ("-3200 m", -3200.0)):
        _create_panel_text(
            f"Panel_Bat_Axis_{int(elev_m)}",
            lbl,
            (px0 - 0.14, map_z_m(elev_m)),
            Y_TEXT,
            0.185,
            mat_text,
            root,
            col,
            bold=True,
            align_x="RIGHT",
        )

    # Top maritime zone header labels (cleanly centered inside each band)
    _create_panel_text("Panel_Bat_Lbl_Anadolu", "Anadolu", (-3.52, +2.24), Y_TEXT, 0.175, mat_text, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Ic", "İç Sular", (0.5 * (x_coast_bay + x_base_p), +2.24), Y_TEXT, 0.17, mat_ic, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Kara", "Kara Suları", (-0.65, +2.24), Y_TEXT, 0.18, mat_kara, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Bit", "24 Mil", (x_c24_p, +2.24), Y_TEXT, 0.175, mat_bit, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_MEB", "MEB (200 Mil)", (0.5 * (x_c24_p + x_meb_p), +2.24), Y_TEXT, 0.19, mat_meb, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Acik", "Açık", (0.5 * (x_meb_p + px1), +2.24), Y_TEXT, 0.175, mat_text, root, col, align_x="CENTER")

    # Bathymetric landform callouts inside cross-section
    _create_panel_text(
        "Panel_Bat_Lbl_KitaSah",
        "Kıta Sahanlığı (Deniz Tabanı ≤200 Mil)",
        (0.20, z_200_p - 0.42),
        Y_TEXT,
        0.195,
        mat_kita,
        root,
        col,
        align_x="CENTER",
    )
    _create_panel_text("Panel_Bat_Lbl_Yamac", "Kıta Yamacı", (map_x(3.8), map_z_m(-1350.0)), Y_TEXT, 0.17, mat_text, root, col, bold=False, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Abisal", "Abisal Düzlük", (map_x(9.2), map_z_m(-2550.0)), Y_TEXT, 0.17, mat_text, root, col, bold=False, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_Esas", "Esas Hat (0)", (x_base_p, -1.74), Y_TEXT, 0.165, mat_gold, root, col, align_x="CENTER")
    _create_panel_text("Panel_Bat_Lbl_200NM", "200 Mil", (x_meb_p, -1.74), Y_TEXT, 0.165, mat_meb, root, col, align_x="CENTER")

    # Dynamic S1 (6 NM) vs S2 (12 NM) bottom status text switching cleanly at F57 -> F58
    _create_panel_text(
        "Panel_Bat_Status_S1",
        "S1 · Kara Suları: 6 Deniz Mili · Yarı Kapalı Deniz Açık Koridor: %56,1",
        (0.0, -2.18),
        Y_TEXT,
        0.185,
        mat_text,
        root,
        col,
        bold=True,
        align_x="CENTER",
        mode1_window=(1, 57),
    )
    _create_panel_text(
        "Panel_Bat_Status_S2",
        "S2 · Kara Suları: 12 Deniz Mili · Açık Deniz Koridoru Daralması: %28,5",
        (0.0, -2.18),
        Y_TEXT,
        0.185,
        mat_kita,
        root,
        col,
        bold=True,
        align_x="CENTER",
        mode1_window=(58, config.MODE_SWITCH_FRAME),
    )

    return root


# =============================================================================
# 7. PUBLIC ENTRY POINT
# =============================================================================

def build_maritime_zones(collection: Optional[bpy.types.Collection] = None) -> Dict[str, Any]:
    """Build all Mode 1 Mavi Vatan ocean, jurisdiction, vessel & panel geometry (F1–120)."""
    t0 = time.perf_counter()
    col = collection or _get_or_create_collection(config.COL_MAVI_VATAN)
    _clear_collection(col)

    ocean = _build_ocean_water_block(col)
    esas_ic = _build_esas_hat_and_ic_sular(col)
    kara_bit = _build_kara_sulari_and_bitisik(col)
    kita_meb = _build_kita_sahanligi_and_meb(col)
    coastal = _build_port_lighthouse_and_island(col)
    turbines = _build_offshore_wind_turbines(col)
    vessels = _build_offshore_vessels(col)
    panel_root = _build_bathymetry_profile_panel(col)

    dt = time.perf_counter() - t0
    print(
        f"[maritime_zones] Built {len(col.objects)} objects in '{col.name}' "
        f"(Mode 1 F1–120, 6->12 NM animated, Panel_Batimetri_Root ready) in {dt:.2f}s"
    )
    return {
        "collection": col,
        "ocean": ocean,
        "esas_hat": esas_ic["esas_hat"],
        "ic_sular": esas_ic["ic_sular"],
        "kara_sulari": kara_bit["kara_sulari"],
        "bitisik_bolge": kara_bit["bitisik_bolge"],
        "kita_sahanligi": kita_meb["kita_sahanligi"],
        "meb": kita_meb["meb"],
        "coastal": coastal,
        "turbines": turbines,
        "vessels": vessels,
        "panel_root": panel_root,
        "panel_transform": get_panel_transform(),
    }


# Aliases supported by main.py
build_mavi_vatan = build_maritime_zones
create_maritime_zones = build_maritime_zones
