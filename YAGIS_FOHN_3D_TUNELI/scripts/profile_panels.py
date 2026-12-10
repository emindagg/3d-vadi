"""
profile_panels.py — Live 3D Adiabatic Profile, Frontal Cross-Section & Convective Sounding Panels
for YAGIS_FOHN_3D_TUNELI (9. Sınıf Coğrafya · 3. Ünite · COĞ.9.3.2).

Collection: `COL_Panels`
All three panel roots share the EXACT `@studio`-locked upper-right transform (`PANEL_DEFAULT_TRANSFORM`:
`loc=(12.4, 10.0, 7.8)`, `rot_z=+25.4 deg`, `width=8.4 BU`, `height=5.2 BU`, local `-Y` facing `Cam_Main`)
and switch cleanly via explicit `CONSTANT` `hide_viewport` & `hide_render` keyframes on every root & child:
  1. `Panel_Orografik_Root` (`F1–120`, S1 [F25] & S2 [F85]):
     - True coastal sea + mountain silhouette sampled from `config.evaluate_orographic_dem()`,
     - Dashed `z_LCL` cloud-base line + windward condensation/rain zone terminating sharply at crest,
     - Color-coded 3-segment adiabatic temperature/airflow curve: dry ascent (`−1,0 °C / 100 m`, cyan),
       saturated moist ascent (`−0,5 °C / 100 m`, emerald), and leeward Föhn warming (`+1,0 °C / 100 m`, orange),
     - Live S1 vs S2 coast-to-interior `ΔT_föhn` telemetry readout + S2 Föhn intensification glow band!
  2. `Panel_Cephe_Root` (`F121–180`, S3 [F150]):
     - Advancing arctic-blue cold wedge (`4°C`) undercutting warm humid overrun streamlines (`22°C`),
     - Glowing inclined frontal interface with synoptic triangles, dashed `z_LCL` (`450 m`), and broad
       condensation/rain zone + live `evaluate_frontal_physics()` telemetry!
  3. `Panel_Yukselim_Root` (`F181–240`, S4 [F220]):
     - Sun-baked steppe floor (`34°C`) -> vertical golden thermal updraft arrows -> dashed `LCL` ->
       sculpted Cumulonimbus (`Cb`) anvil silhouette with central rain shaft & lightning glyph,
     - Dedicated right-side vertical adiabatic cooling curve (`−1,0 °C` below `LCL`, `−0,5 °C` inside `Cb`)
       against `0–12 km` altitude ticks + live `evaluate_convective_physics()` telemetry!

Compatible with Blender 5.3.1 (Slotted Actions safe via `animdata_get_channelbag_for_assigned_slot`,
Windows Unicode TTF `segoeuib.ttf` Turkish text — ZERO `Bfont`, zero deprecated mesh/animation APIs).
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from bpy_extras import anim_utils
from mathutils import Euler, Vector
import numpy as np

import config


# =============================================================================
# 1. SHARED UPPER-RIGHT PANEL TRANSFORM CONTRACT (LOCKED WITH @studio #120)
# =============================================================================

PANEL_CONFIG: Dict[str, Any] = {
    "root_name": config.OBJ_PANEL_ORO,
    "location": tuple(float(v) for v in config.PANEL_DEFAULT_TRANSFORM["location"]),
    "rot_z_deg": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_deg"]),
    "rot_z_rad": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_rad"]),
    "width": float(config.PANEL_DEFAULT_TRANSFORM["width"]),
    "height": float(config.PANEL_DEFAULT_TRANSFORM["height"]),
}


def get_panel_transform() -> Dict[str, Any]:
    """Return exact world-space framing & orthonormal basis shared by all 3 profile panels.

    Consumed by `camera_lighting.py` (orthographic `Cam_Profile`) and `educational_labels.py`
    (switching upper-right panel header anchored cleanly above `top_center_world`).
    """
    loc = tuple(float(v) for v in PANEL_CONFIG["location"])
    rot_z_deg = float(PANEL_CONFIG["rot_z_deg"])
    rot_z_rad = float(PANEL_CONFIG["rot_z_rad"])
    width = float(PANEL_CONFIG["width"])
    height = float(PANEL_CONFIG["height"])

    # Local -Y front face rotated by +rot_z around +Z faces Cam_Main dead-on horizontally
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


# Shared plot geometry bounds inside the 8.4 x 5.2 BU frame (X in [-4.20, +4.20], Z in [-2.60, +2.60])
PLOT_X_MIN = -2.82
PLOT_X_MAX = +3.82
PLOT_Z_MIN = -1.24
PLOT_Z_MAX = +1.70

# Strictly separated local-Y front-to-back depth layers (local -Y faces camera -> ZERO Z-fighting!)
Y_BACKING_BACK = +0.140
Y_BACKING_FRONT = 0.000
Y_SILHOUETTE = -0.012
Y_ZONES = -0.020
Y_GRID = -0.028
Y_LCL_LINE = -0.036
Y_CURVES = -0.046
Y_MARKERS = -0.054
Y_TEXT = -0.062

_FONT_CACHE: Dict[bool, Optional[bpy.types.VectorFont]] = {}


# =============================================================================
# 2. BLENDER 5.3.1 SLOTTED-ACTION, COLLECTION, FONT & MATERIAL HELPERS
# =============================================================================

def _fmt_tr(val: float, decimals: int = 1, signed: bool = False) -> str:
    """Format number using Turkish comma decimal separator and proper typographic minus sign."""
    if signed:
        prefix = "+" if val > 0.0 else ("−" if val < 0.0 else "")
    else:
        prefix = "−" if val < 0.0 else ""
    body = f"{abs(val):.{decimals}f}".replace(".", ",")
    return f"{prefix}{body}"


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
    interpolation: str = "CONSTANT",
    data_path_filter: Optional[str] = None,
) -> None:
    for fc in _get_fcurves_safe(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()


def _set_vis_window(obj: bpy.types.Object, start_frame: int, end_frame: int) -> None:
    """Apply explicit CONSTANT `hide_viewport` & `hide_render` keyframes for `[start_frame, end_frame]`."""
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
    data_blocks = []
    for obj in list(col.objects):
        if obj.data is not None:
            data_blocks.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    for db in data_blocks:
        if db.users == 0:
            if isinstance(db, bpy.types.Mesh):
                bpy.data.meshes.remove(db)
            elif isinstance(db, bpy.types.Curve):
                bpy.data.curves.remove(db)


def _load_turkish_font(bold: bool = True) -> bpy.types.VectorFont:
    """Load verified Windows Unicode TTF font supporting Turkish characters (ZERO Bfont!)."""
    cached = _FONT_CACHE.get(bold)
    if cached is not None:
        try:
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
    fallback_hex: str,
    alpha: float = 1.0,
    emission_strength: float = 0.85,
) -> bpy.types.Material:
    """Fetch canonical self-lit `Mat_Panel_*` material from `materials.py` or build safe 5.3.1 fallback."""
    try:
        import materials as mat_mod  # type: ignore

        if hasattr(mat_mod, "get_material"):
            m = mat_mod.get_material(key)
            if m is not None:
                return m
    except Exception:
        pass

    mat_name = config.MAT_NAMES.get(key, key)
    mat = bpy.data.materials.get(mat_name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(name=mat_name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    rgba = config.hex_to_linear_rgba(fallback_hex, alpha=1.0)
    if bsdf.inputs.get("Base Color") is not None:
        bsdf.inputs["Base Color"].default_value = rgba
    if bsdf.inputs.get("Roughness") is not None:
        bsdf.inputs["Roughness"].default_value = 0.65
    if bsdf.inputs.get("Alpha") is not None:
        bsdf.inputs["Alpha"].default_value = float(alpha)
    if emission_strength > 0.0:
        if bsdf.inputs.get("Emission Color") is not None:
            bsdf.inputs["Emission Color"].default_value = rgba
        if bsdf.inputs.get("Emission Strength") is not None:
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if alpha < 0.99 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def _resolve_panel_materials() -> Dict[str, bpy.types.Material]:
    return {
        "backing": _get_mat("panel_backing", "#121E2B", 1.0, 0.18),
        "border": _get_mat("panel_border", "#4B6580", 1.0, 0.30),
        "grid": _get_mat("panel_grid", "#334C66", 1.0, 0.52),
        "text": _get_mat("panel_text", "#F8FAFC", 1.0, 1.12),
        "silhouette": _get_mat("panel_silhouette", "#5D6E64", 1.0, 0.34),
        "lcl": _get_mat("panel_lcl_line", "#38BDF8", 1.0, 1.25),
        "cool": _get_mat("panel_curve_cool", "#38BDF8", 1.0, 1.35),
        "wet": _get_mat("panel_curve_wet", "#10B981", 1.0, 1.35),
        "warm": _get_mat("panel_curve_warm", "#F97316", 1.0, 1.45),
        "cold_fill": _get_mat("panel_cold_fill", "#2563EB", 0.50, 0.58),
        "warm_fill": _get_mat("panel_warm_fill", "#F59E0B", 0.50, 0.62),
        "rain_zone": _get_mat("panel_rain_zone", "#0EA5E9", 0.45, 0.55),
        "front_line": _get_mat("front_line_glow", "#EF4444", 1.0, 1.50),
        "lightning": _get_mat("lightning_core", "#FDE047", 1.0, 3.80),
        "cloud": _get_mat("cloud_light", "#F4F7FB", 0.90, 0.45),
    }


# =============================================================================
# 3. 2D-IN-3D PANEL DRAWING PRIMITIVES (LOCAL X-Z PLANE FACING -Y)
# =============================================================================

def _finalize_panel_mesh(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    name: str,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    vis_range: Tuple[int, int],
) -> bpy.types.Object:
    if len(bm.faces) > 0:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.parent = parent
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    col.objects.link(obj)
    _set_vis_window(obj, vis_range[0], vis_range[1])
    return obj


def _bm_add_quad_xz(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    y: float,
) -> None:
    """Add a front-facing quad on local `y` facing `-Y`."""
    v0 = bm.verts.new((x0, y, z0))
    v1 = bm.verts.new((x1, y, z0))
    v2 = bm.verts.new((x1, y, z1))
    v3 = bm.verts.new((x0, y, z1))
    f = bm.faces.new((v0, v1, v2, v3))
    f.smooth = False


def _bm_add_box(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> None:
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
    for verts in (
        (v[0], v[3], v[2], v[1]),
        (v[4], v[5], v[6], v[7]),
        (v[0], v[1], v[5], v[4]),
        (v[2], v[3], v[7], v[6]),
        (v[0], v[4], v[7], v[3]),
        (v[1], v[2], v[6], v[5]),
    ):
        f = bm.faces.new(verts)
        f.smooth = False


def _bm_add_polyline_ribbon(
    bm: bmesh.types.BMesh,
    pts_xz: Sequence[Tuple[float, float]],
    y: float,
    half_width: float = 0.048,
    arrowhead: bool = False,
    head_len: float = 0.24,
    head_half_w: float = 0.14,
) -> None:
    """Add a crisp constant-width 2D stroke ribbon (plus optional directional arrowhead) in X-Z."""
    n = len(pts_xz)
    if n < 2:
        return

    # Trim last segment slightly if adding an arrowhead so tip sits cleanly on last point
    pts = [list(p) for p in pts_xz]
    end_dir = None
    tip_pt = (pts[-1][0], pts[-1][1])
    if arrowhead:
        dx = pts[-1][0] - pts[-2][0]
        dz = pts[-1][1] - pts[-2][1]
        seg_l = math.hypot(dx, dz)
        if seg_l > 1e-5:
            end_dir = (dx / seg_l, dz / seg_l)
            trim = min(head_len * 0.72, seg_l * 0.7)
            pts[-1] = [pts[-1][0] - end_dir[0] * trim, pts[-1][1] - end_dir[1] * trim]

    left_v: List[bmesh.types.BMVert] = []
    right_v: List[bmesh.types.BMVert] = []
    for i in range(n):
        if i == 0:
            dx, dz = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            dx, dz = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            dx, dz = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        l = max(math.hypot(dx, dz), 1e-6)
        nx, nz = -dz / l, dx / l
        px, pz = pts[i]
        left_v.append(bm.verts.new((px - nx * half_width, y, pz - nz * half_width)))
        right_v.append(bm.verts.new((px + nx * half_width, y, pz + nz * half_width)))

    for i in range(n - 1):
        f = bm.faces.new((left_v[i], right_v[i], right_v[i + 1], left_v[i + 1]))
        f.smooth = False

    if arrowhead and end_dir is not None:
        ux, uz = end_dir
        nx, nz = -uz, ux
        base_x = tip_pt[0] - ux * head_len
        base_z = tip_pt[1] - uz * head_len
        v0 = bm.verts.new((base_x - nx * head_half_w, y, base_z - nz * head_half_w))
        v1 = bm.verts.new((base_x + nx * head_half_w, y, base_z + nz * head_half_w))
        v2 = bm.verts.new((tip_pt[0], y, tip_pt[1]))
        f = bm.faces.new((v0, v1, v2))
        f.smooth = False


def _bm_add_dashed_line(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    y: float,
    n_dashes: int = 18,
    half_width: float = 0.022,
    duty: float = 0.56,
) -> None:
    x0, z0 = p0
    x1, z1 = p1
    for i in range(n_dashes):
        t0 = i / float(n_dashes)
        t1 = (i + duty) / float(n_dashes)
        pa = (x0 + t0 * (x1 - x0), z0 + t0 * (z1 - z0))
        pb = (x0 + t1 * (x1 - x0), z0 + t1 * (z1 - z0))
        _bm_add_polyline_ribbon(bm, (pa, pb), y=y, half_width=half_width)


def _bm_add_filled_strip_to_base(
    bm: bmesh.types.BMesh,
    xs: Sequence[float],
    z_bot: Sequence[float],
    z_top: Sequence[float],
    y: float,
) -> None:
    n = len(xs)
    if n < 2:
        return
    bv = [bm.verts.new((float(xs[i]), y, float(z_bot[i]))) for i in range(n)]
    tv = [bm.verts.new((float(xs[i]), y, float(z_top[i]))) for i in range(n)]
    for i in range(n - 1):
        if abs(z_top[i] - z_bot[i]) < 1e-4 and abs(z_top[i + 1] - z_bot[i + 1]) < 1e-4:
            continue
        f = bm.faces.new((bv[i], bv[i + 1], tv[i + 1], tv[i]))
        f.smooth = False


def _bm_add_polygon_xz(bm: bmesh.types.BMesh, pts_xz: Sequence[Tuple[float, float]], y: float) -> None:
    if len(pts_xz) < 3:
        return
    verts = [bm.verts.new((float(px), y, float(pz))) for px, pz in pts_xz]
    f = bm.faces.new(verts)
    f.smooth = False
    if len(verts) > 4:
        res = bmesh.ops.triangulate(bm, faces=[f])
        for tf in res.get("faces", ()):
            tf.smooth = False


def _bm_add_disc_xz(bm: bmesh.types.BMesh, cx: float, cz: float, radius: float, y: float, segs: int = 20) -> None:
    verts = [
        bm.verts.new((cx + radius * math.cos(2.0 * math.pi * k / segs), y, cz + radius * math.sin(2.0 * math.pi * k / segs)))
        for k in range(segs)
    ]
    f = bm.faces.new(verts)
    f.smooth = False


def _create_panel_text(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    name: str,
    body: str,
    loc: Tuple[float, float, float],
    size: float,
    align_x: str,
    align_y: str,
    font: bpy.types.VectorFont,
    mat: bpy.types.Material,
    vis_range: Tuple[int, int],
) -> bpy.types.Object:
    """Create crisp Turkish Unicode 3D text sitting flush on panel plane facing `-Y`."""
    curve = bpy.data.curves.new(name=f"{name}_Curve", type="FONT")
    curve.body = body
    curve.size = float(size)
    curve.align_x = align_x
    curve.align_y = align_y
    curve.extrude = 0.004
    curve.resolution_u = 6
    curve.font = font
    curve.materials.append(mat)

    obj = bpy.data.objects.new(name, curve)
    obj.parent = parent
    obj.location = loc
    obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    col.objects.link(obj)
    _set_vis_window(obj, vis_range[0], vis_range[1])
    return obj


def _build_panel_frame_and_grid(
    col: bpy.types.Collection,
    root: bpy.types.Object,
    prefix: str,
    mats: Dict[str, bpy.types.Material],
    font_bold: bpy.types.VectorFont,
    y_ticks: Sequence[Tuple[float, str]],
    x_labels: Sequence[Tuple[float, str]],
    legend_items: Sequence[Tuple[str, str, float, bpy.types.Material]],
    vis_range: Tuple[int, int],
) -> List[bpy.types.Object]:
    """Build shared dark architectural card backing, metallic bezel, plot axes, ticks & 3-swatch legend."""
    half_w = 0.5 * float(PANEL_CONFIG["width"])
    half_h = 0.5 * float(PANEL_CONFIG["height"])
    border_t = 0.11
    objs: List[bpy.types.Object] = []

    # 1. Backing card
    bm_b = bmesh.new()
    _bm_add_box(
        bm_b,
        -(half_w - border_t * 0.5),
        +(half_w - border_t * 0.5),
        Y_BACKING_FRONT,
        Y_BACKING_BACK,
        -(half_h - border_t * 0.5),
        +(half_h - border_t * 0.5),
    )
    objs.append(_finalize_panel_mesh(col, root, f"{prefix}_Backing", bm_b, mats["backing"], vis_range))

    # 2. Architectural outer border frame
    bm_f = bmesh.new()
    bars = (
        (-half_w, +half_w, -0.042, Y_BACKING_BACK + 0.02, half_h - border_t, half_h),
        (-half_w, +half_w, -0.042, Y_BACKING_BACK + 0.02, -half_h, -half_h + border_t),
        (-half_w, -half_w + border_t, -0.042, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
        (half_w - border_t, +half_w, -0.042, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
    )
    for x0, x1, y0, y1, z0, z1 in bars:
        _bm_add_box(bm_f, x0, x1, y0, y1, z0, z1)
    objs.append(_finalize_panel_mesh(col, root, f"{prefix}_Border", bm_f, mats["border"], vis_range))

    # 3. Clean plot gridlines & bounding axes
    bm_g = bmesh.new()
    # Horizontal altitude grid lines at each y-tick fraction in [0..1]
    for frac, _ in y_ticks:
        pz = PLOT_Z_MIN + float(frac) * (PLOT_Z_MAX - PLOT_Z_MIN)
        ht = 0.015 if frac <= 0.001 else 0.008
        _bm_add_quad_xz(bm_g, PLOT_X_MIN, PLOT_X_MAX, pz - ht, pz + ht, Y_GRID)
        _bm_add_quad_xz(bm_g, PLOT_X_MIN - 0.09, PLOT_X_MIN, pz - 0.014, pz + 0.014, Y_GRID - 0.002)

    # Vertical subtle gridlines (5 divisions)
    for k in range(6):
        px = PLOT_X_MIN + (k / 5.0) * (PLOT_X_MAX - PLOT_X_MIN)
        ht = 0.016 if k in (0, 5) else 0.007
        _bm_add_quad_xz(bm_g, px - ht, px + ht, PLOT_Z_MIN, PLOT_Z_MAX, Y_GRID)

    # Top & bottom plot frame edges + subtle header divider line at Z = +1.88
    _bm_add_quad_xz(bm_g, PLOT_X_MIN - 0.016, PLOT_X_MAX + 0.016, PLOT_Z_MAX - 0.012, PLOT_Z_MAX + 0.012, Y_GRID - 0.002)
    _bm_add_quad_xz(bm_g, PLOT_X_MIN - 0.016, PLOT_X_MAX + 0.016, PLOT_Z_MIN - 0.018, PLOT_Z_MIN + 0.018, Y_GRID - 0.002)
    _bm_add_quad_xz(bm_g, -3.92, +3.92, +1.88, +1.90, Y_GRID - 0.002)
    _bm_add_quad_xz(bm_g, -3.92, +3.92, -1.86, -1.84, Y_GRID - 0.002)
    objs.append(_finalize_panel_mesh(col, root, f"{prefix}_Grid", bm_g, mats["grid"], vis_range))

    # 4. Left altitude axis labels
    for idx, (frac, lbl) in enumerate(y_ticks):
        pz = PLOT_Z_MIN + float(frac) * (PLOT_Z_MAX - PLOT_Z_MIN)
        objs.append(
            _create_panel_text(
                col, root, f"{prefix}_YTick_{idx}", lbl,
                (PLOT_X_MIN - 0.16, Y_TEXT, pz), 0.23, "RIGHT", "CENTER", font_bold, mats["text"], vis_range
            )
        )

    # 5. Bottom horizontal region / axis labels
    for idx, (px, lbl) in enumerate(x_labels):
        objs.append(
            _create_panel_text(
                col, root, f"{prefix}_XLbl_{idx}", lbl,
                (float(px), Y_TEXT, -1.55), 0.225, "CENTER", "CENTER", font_bold, mats["text"], vis_range
            )
        )

    # 6. Bottom 3-swatch color legend strip (Z = -2.18)
    z_leg = -2.18
    sw_w, sw_h = 0.26, 0.17
    for key, tr_label, x_start, sw_mat in legend_items:
        bm_sw = bmesh.new()
        _bm_add_quad_xz(bm_sw, x_start, x_start + sw_w, z_leg - 0.5 * sw_h, z_leg + 0.5 * sw_h, Y_MARKERS)
        objs.append(_finalize_panel_mesh(col, root, f"{prefix}_Swatch_{key}", bm_sw, sw_mat, vis_range))
        objs.append(
            _create_panel_text(
                col, root, f"{prefix}_Legend_{key}", tr_label,
                (x_start + sw_w + 0.10, Y_TEXT, z_leg), 0.23, "LEFT", "CENTER", font_bold, mats["text"], vis_range
            )
        )

    return objs


def _create_panel_root(col: bpy.types.Collection, name: str, vis_range: Tuple[int, int]) -> bpy.types.Object:
    tf = get_panel_transform()
    root = bpy.data.objects.new(name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.5
    root.location = tuple(tf["location"])
    root.rotation_euler = Euler((0.0, 0.0, float(tf["rot_z_rad"])), "XYZ")
    root["panel_width"] = float(tf["width"])
    root["panel_height"] = float(tf["height"])
    root["panel_rot_z_deg"] = float(tf["rot_z_deg"])
    col.objects.link(root)
    _set_vis_window(root, vis_range[0], vis_range[1])
    return root


# =============================================================================
# 4. PANEL 1 (F1–120): OROGRAPHIC & FÖHN ADIABATIC PROFILE (`Panel_Orografik_Root`)
# =============================================================================

def build_orographic_panel(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
    font_bold: bpy.types.VectorFont,
) -> bpy.types.Object:
    """Build `Panel_Orografik_Root` (F1–120): Mountain silhouette, dashed LCL, adiabatic curves & ΔT_föhn."""
    vis_r1 = (config.FRAME_START, config.REGIME_1_END)
    vis_s1 = (config.FRAME_START, 60)
    vis_s2 = (61, config.REGIME_1_END)

    root = _create_panel_root(col, config.OBJ_PANEL_ORO, vis_r1)

    p_s1 = config.evaluate_orographic_physics(2400.0, 16.0, 85.0)
    p_s2 = config.evaluate_orographic_physics(2800.0, 16.0, 88.0)

    alt_max_m = 3200.0

    def _map_x(wx: float) -> float:
        u = (wx - config.X_MIN) / (config.X_MAX - config.X_MIN)
        return PLOT_X_MIN + u * (PLOT_X_MAX - PLOT_X_MIN)

    def _map_z(alt_m: float) -> float:
        v = max(0.0, min(1.0, alt_m / alt_max_m))
        return PLOT_Z_MIN + v * (PLOT_Z_MAX - PLOT_Z_MIN)

    _build_panel_frame_and_grid(
        col,
        root,
        "PanelOro",
        mats,
        font_bold,
        y_ticks=((0.0, "0 m"), (0.375, "1200 m"), (0.75, "2400 m"), (1.0, "3200 m")),
        x_labels=(
            (_map_x(-8.6), "Deniz"),
            (_map_x(-2.6), "Rüzgâr Üstü"),
            (_map_x(+0.3), "Zirve"),
            (_map_x(+7.8), "Föhn / İç Vadi"),
        ),
        legend_items=(
            ("Dry", "−1,0°C Kuru", -3.88, mats["cool"]),
            ("Wet", "−0,5°C Nemli", -1.25, mats["wet"]),
            ("Fohn", "+1,0°C Föhn", +1.48, mats["warm"]),
        ),
        vis_range=vis_r1,
    )

    # 1. Sea strip on left (`X in [-12, -5.0]`)
    bm_sea = bmesh.new()
    _bm_add_quad_xz(bm_sea, _map_x(-12.0), _map_x(-5.0), PLOT_Z_MIN, PLOT_Z_MIN + 0.16, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelOro_SeaFill", bm_sea, mats["cold_fill"], vis_r1)

    # 2. True Mountain Silhouette sampled from `config.evaluate_orographic_dem` along Y = 0!
    n_sil = 96
    xs_w = np.linspace(config.X_MIN, config.X_MAX, n_sil, dtype=np.float64)
    ys_w = np.zeros_like(xs_w)
    z_m_s1 = np.maximum(0.0, config.evaluate_orographic_dem(xs_w, ys_w, 2400.0)["z_terrain"] * config.METERS_PER_BU_Z)
    px_sil = [_map_x(float(x)) for x in xs_w]
    pz_sil = [_map_z(float(zm)) for zm in z_m_s1]

    bm_sil = bmesh.new()
    _bm_add_filled_strip_to_base(bm_sil, px_sil, [PLOT_Z_MIN] * n_sil, pz_sil, Y_SILHOUETTE)
    _finalize_panel_mesh(col, root, "PanelOro_MountainSilhouette", bm_sil, mats["silhouette"], vis_r1)

    # 3. Windward Condensation / Rain Zone shading above LCL stopping sharply at crest!
    z_lcl_m = float(p_s1["z_lcl_m"])
    z_lcl_p = _map_z(z_lcl_m)
    bm_rz = bmesh.new()
    rz_xs, rz_zb, rz_zt = [], [], []
    for xw, zm in zip(xs_w, z_m_s1):
        if -4.8 <= xw <= +0.35:
            rz_xs.append(_map_x(float(xw)))
            rz_zb.append(_map_z(float(zm)))
            # Cloud canopy ceiling smoothly arching over windward slope and stopping at crest
            cloud_top_m = max(float(zm) + 320.0, z_lcl_m + 620.0 + 1650.0 * config.smootherstep_scalar(-4.8, +0.2, float(xw)))
            rz_zt.append(_map_z(min(2960.0, cloud_top_m)))
    _bm_add_filled_strip_to_base(bm_rz, rz_xs, rz_zb, rz_zt, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelOro_RainCloudZone", bm_rz, mats["rain_zone"], vis_r1)

    # Subtle S2 Föhn warm air band highlighting the leeward descent in S2 (F61–120)!
    bm_fw = bmesh.new()
    fw_xs, fw_zb, fw_zt = [], [], []
    for xw, zm in zip(xs_w, z_m_s1):
        if +0.35 <= xw <= +11.6:
            fw_xs.append(_map_x(float(xw)))
            fw_zb.append(_map_z(float(zm)))
            fw_zt.append(_map_z(float(zm) + 520.0))
    _bm_add_filled_strip_to_base(bm_fw, fw_xs, fw_zb, fw_zt, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelOro_FohnGlowBand_S2", bm_fw, mats["warm_fill"], vis_s2)

    # 4. Dashed horizontal `z_LCL` Cloud-Base Line across plot
    bm_lcl = bmesh.new()
    _bm_add_dashed_line(bm_lcl, (PLOT_X_MIN + 0.04, z_lcl_p), (PLOT_X_MAX - 0.04, z_lcl_p), Y_LCL_LINE, n_dashes=22)
    _finalize_panel_mesh(col, root, "PanelOro_LCL_Dashed", bm_lcl, mats["lcl"], vis_r1)

    _create_panel_text(
        col, root, "PanelOro_LCL_Text", f"LCL ({int(round(z_lcl_m))} m)",
        (PLOT_X_MIN + 0.14, Y_TEXT, z_lcl_p + 0.18), 0.21, "LEFT", "CENTER", font_bold, mats["lcl"], vis_r1
    )

    # 5. Color-coded 3-segment Adiabatic Airflow / Lapse Curve riding cleanly above the mountain profile!
    #    Seg A: Dry ascent (-1.0°C / 100 m) over sea & lower windward up to LCL
    pts_dry = [
        (_map_x(-10.5), _map_z(180.0)),
        (_map_x(-6.8), _map_z(220.0)),
        (_map_x(-4.6), _map_z(340.0)),
        (_map_x(-3.5), _map_z(z_lcl_m + 180.0)),
    ]
    bm_dry = bmesh.new()
    _bm_add_polyline_ribbon(bm_dry, pts_dry, Y_CURVES, half_width=0.055, arrowhead=True, head_len=0.26, head_half_w=0.14)
    _finalize_panel_mesh(col, root, "PanelOro_Curve_DryAscent", bm_dry, mats["cool"], vis_r1)

    #    Seg B: Saturated moist ascent (-0.5°C / 100 m) from LCL up to mountain crest
    pts_wet = []
    for xw in np.linspace(-3.45, +0.15, 16):
        zm = max(z_lcl_m, float(config.oro_terrain_height_at(float(xw), 0.0, 2400.0)) * config.METERS_PER_BU_Z)
        pts_wet.append((_map_x(float(xw)), _map_z(min(2850.0, zm + 280.0))))
    bm_wet = bmesh.new()
    _bm_add_polyline_ribbon(bm_wet, pts_wet, Y_CURVES, half_width=0.058, arrowhead=True, head_len=0.26, head_half_w=0.15)
    _finalize_panel_mesh(col, root, "PanelOro_Curve_WetAscent", bm_wet, mats["wet"], vis_r1)

    #    Seg C: Leeward Föhn dry adiabatic warming (+1.0°C / 100 m) plunging into the interior valley!
    pts_fohn = []
    for xw in np.linspace(+0.45, +10.8, 22):
        zm = float(config.oro_terrain_height_at(float(xw), 0.0, 2400.0)) * config.METERS_PER_BU_Z
        pts_fohn.append((_map_x(float(xw)), _map_z(zm + 270.0)))
    bm_fohn = bmesh.new()
    _bm_add_polyline_ribbon(bm_fohn, pts_fohn, Y_CURVES, half_width=0.062, arrowhead=True, head_len=0.30, head_half_w=0.16)
    _finalize_panel_mesh(col, root, "PanelOro_Curve_FohnDescent", bm_fohn, mats["warm"], vis_r1)

    # 6. Key Telemetry Dots + Crisp In-Plot Rate Annotations
    bm_dots_cool = bmesh.new()
    _bm_add_disc_xz(bm_dots_cool, _map_x(-8.2), _map_z(210.0), 0.09, Y_MARKERS)
    _finalize_panel_mesh(col, root, "PanelOro_Dot_Coast", bm_dots_cool, mats["cool"], vis_r1)

    bm_dots_wet = bmesh.new()
    _bm_add_disc_xz(bm_dots_wet, _map_x(+0.10), _map_z(2680.0), 0.095, Y_MARKERS)
    _finalize_panel_mesh(col, root, "PanelOro_Dot_Crest", bm_dots_wet, mats["wet"], vis_r1)

    bm_dots_warm = bmesh.new()
    _bm_add_disc_xz(bm_dots_warm, _map_x(+8.6), _map_z(490.0), 0.105, Y_MARKERS)
    _finalize_panel_mesh(col, root, "PanelOro_Dot_Valley", bm_dots_warm, mats["warm"], vis_r1)

    # Crisp slope rate callouts tucked in clean open sky pockets (zero overlap!)
    _create_panel_text(
        col, root, "PanelOro_Rate_Wet", "−0,5 °C / 100 m",
        (_map_x(-5.4), Y_TEXT, _map_z(2380.0)), 0.22, "CENTER", "CENTER", font_bold, mats["wet"], vis_r1
    )
    _create_panel_text(
        col, root, "PanelOro_Rate_Fohn", "+1,0 °C / 100 m",
        (_map_x(+6.8), Y_TEXT, _map_z(2380.0)), 0.23, "CENTER", "CENTER", font_bold, mats["warm"], vis_r1
    )
    _create_panel_text(
        col, root, "PanelOro_Temp_Coast", "16,0 °C",
        (_map_x(-8.2), Y_TEXT, _map_z(540.0)), 0.21, "CENTER", "CENTER", font_bold, mats["text"], vis_r1
    )

    # S1 vs S2 live temperature & ΔT_föhn telemetry (switches cleanly at F60 -> F61!)
    _create_panel_text(
        col, root, "PanelOro_Temp_Crest_S1", f"+{_fmt_tr(float(p_s1['t_crest_c']))} °C",
        (_map_x(+0.2), Y_TEXT, _map_z(3010.0)), 0.21, "CENTER", "CENTER", font_bold, mats["text"], vis_s1
    )
    _create_panel_text(
        col, root, "PanelOro_Temp_Valley_S1", f"{_fmt_tr(float(p_s1['t_valley_c']))} °C",
        (_map_x(+8.6), Y_TEXT, _map_z(860.0)), 0.23, "CENTER", "CENTER", font_bold, mats["warm"], vis_s1
    )
    _create_panel_text(
        col, root, "PanelOro_HeaderL_S1", f"Yamaç Yağışı · LCL {int(round(float(p_s1['z_lcl_m'])))} m",
        (-3.90, Y_TEXT, +2.16), 0.235, "LEFT", "CENTER", font_bold, mats["cool"], vis_s1
    )
    _create_panel_text(
        col, root, "PanelOro_HeaderR_S1",
        f"İç Vadi {_fmt_tr(float(p_s1['t_valley_c']))}°C (ΔT {_fmt_tr(float(p_s1['fohn_delta_c']), signed=True)}°C)",
        (+3.90, Y_TEXT, +2.16), 0.235, "RIGHT", "CENTER", font_bold, mats["warm"], vis_s1
    )

    # S2 strong Föhn state (H=2800 m, RH=88% -> ΔT_föhn = +12,5°C!)
    _create_panel_text(
        col, root, "PanelOro_Temp_Crest_S2", f"{_fmt_tr(float(p_s2['t_crest_c']), signed=True)} °C",
        (_map_x(+0.2), Y_TEXT, _map_z(3010.0)), 0.21, "CENTER", "CENTER", font_bold, mats["text"], vis_s2
    )
    _create_panel_text(
        col, root, "PanelOro_Temp_Valley_S2", f"{_fmt_tr(float(p_s2['t_valley_c']))} °C",
        (_map_x(+8.6), Y_TEXT, _map_z(860.0)), 0.24, "CENTER", "CENTER", font_bold, mats["warm"], vis_s2
    )
    _create_panel_text(
        col, root, "PanelOro_HeaderL_S2", f"Şiddetli Föhn · Kar Erimesi %{int(round(float(p_s2['snow_melt_pct'])))}",
        (-3.90, Y_TEXT, +2.16), 0.235, "LEFT", "CENTER", font_bold, mats["warm"], vis_s2
    )
    _create_panel_text(
        col, root, "PanelOro_HeaderR_S2",
        f"Kıyı 16°C → Vadi {_fmt_tr(float(p_s2['t_valley_c']))}°C (ΔT {_fmt_tr(float(p_s2['fohn_delta_c']), signed=True)}°C)",
        (+3.90, Y_TEXT, +2.16), 0.225, "RIGHT", "CENTER", font_bold, mats["warm"], vis_s2
    )

    return root


# =============================================================================
# 5. PANEL 2 (F121–180): FRONTAL / CEPHE CROSS-SECTION (`Panel_Cephe_Root`)
# =============================================================================

def build_frontal_panel(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
    font_bold: bpy.types.VectorFont,
) -> bpy.types.Object:
    """Build `Panel_Cephe_Root` (F121–180): Cold wedge vs warm overrun front + condensation/rain zone."""
    vis_s3 = (config.REGIME_1_END + 1, config.REGIME_2_END)
    root = _create_panel_root(col, config.OBJ_PANEL_CEPHE, vis_s3)

    pf = config.evaluate_frontal_physics(4.0, 22.0, 82.0)
    alt_max_m = 8000.0

    def _map_z(alt_m: float) -> float:
        v = max(0.0, min(1.0, alt_m / alt_max_m))
        return PLOT_Z_MIN + v * (PLOT_Z_MAX - PLOT_Z_MIN)

    _build_panel_frame_and_grid(
        col,
        root,
        "PanelCephe",
        mats,
        font_bold,
        y_ticks=((0.0, "0 km"), (0.33, "2,5 km"), (0.67, "5,0 km"), (1.0, "8,0 km")),
        x_labels=(
            (-1.35, "Soğuk Hava (4°C)"),
            (+0.95, "Cephe Hattı"),
            (+2.80, "Sıcak Nemli (22°C)"),
        ),
        legend_items=(
            ("Cold", "Soğuk Kama", -3.88, mats["cold_fill"]),
            ("Warm", "Sıcak Yükselme", -1.20, mats["warm"]),
            ("Rain", "Cephe Yağışı", +1.68, mats["rain_zone"]),
        ),
        vis_range=vis_s3,
    )

    # Ground strip along bottom
    bm_grd = bmesh.new()
    _bm_add_quad_xz(bm_grd, PLOT_X_MIN, PLOT_X_MAX, PLOT_Z_MIN, PLOT_Z_MIN + 0.14, Y_SILHOUETTE)
    _finalize_panel_mesh(col, root, "PanelCephe_GroundStrip", bm_grd, mats["silhouette"], vis_s3)

    # 1. Cold Air Wedge Polygon (`X in [PLOT_X_MIN, +0.95]`, sloping up to `Z = +0.75` on the left!)
    z_g = PLOT_Z_MIN + 0.14
    x_nose = +0.95
    wedge_poly = [
        (PLOT_X_MIN, z_g),
        (x_nose, z_g),
        (+0.45, z_g + 0.48),
        (-0.55, z_g + 1.02),
        (-1.75, z_g + 1.48),
        (PLOT_X_MIN, z_g + 1.85),
    ]
    bm_cw = bmesh.new()
    _bm_add_polygon_xz(bm_cw, wedge_poly, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelCephe_ColdWedgeFill", bm_cw, mats["cold_fill"], vis_s3)

    # 2. Warm Pre-Frontal Overrun Sector subtle tint on the right
    warm_poly = [
        (x_nose, z_g),
        (PLOT_X_MAX, z_g),
        (PLOT_X_MAX, z_g + 1.25),
        (+1.20, z_g + 1.25),
    ]
    bm_wf = bmesh.new()
    _bm_add_polygon_xz(bm_wf, warm_poly, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelCephe_WarmSectorFill", bm_wf, mats["warm_fill"], vis_s3)

    # 3. Inclined Frontal Cloud & Rain Zone perched directly over the inclined frontal boundary!
    cloud_poly = [
        (+0.92, z_g + 0.42),
        (+0.65, z_g + 1.42),
        (-0.35, z_g + 2.20),
        (-1.65, z_g + 2.52),
        (PLOT_X_MIN + 0.08, z_g + 2.56),
        (PLOT_X_MIN + 0.08, z_g + 1.92),
        (-1.75, z_g + 1.56),
        (-0.55, z_g + 1.10),
        (+0.45, z_g + 0.56),
    ]
    bm_cld = bmesh.new()
    _bm_add_polygon_xz(bm_cld, cloud_poly, Y_ZONES - 0.002)
    _finalize_panel_mesh(col, root, "PanelCephe_CloudRainZone", bm_cld, mats["rain_zone"], vis_s3)

    # 4. Crisp Rain Streak Dashes descending from the inclined frontal cloud into the cold wedge
    bm_rd = bmesh.new()
    for rx in (-2.25, -1.65, -1.05, -0.45, +0.10, +0.55):
        z_top_r = z_g + 1.72 - 0.36 * (rx - (-2.25))
        _bm_add_dashed_line(bm_rd, (rx, z_top_r), (rx + 0.14, z_g + 0.05), Y_LCL_LINE, n_dashes=6, half_width=0.018)
    _finalize_panel_mesh(col, root, "PanelCephe_RainDashes", bm_rd, mats["cool"], vis_s3)

    # 5. Glowing Inclined Frontal Surface Line + Synoptic Triangles
    front_pts = [
        (x_nose, z_g),
        (+0.45, z_g + 0.48),
        (-0.55, z_g + 1.02),
        (-1.75, z_g + 1.48),
        (PLOT_X_MIN + 0.06, z_g + 1.85),
    ]
    bm_fl = bmesh.new()
    _bm_add_polyline_ribbon(bm_fl, front_pts, Y_CURVES, half_width=0.052)
    _finalize_panel_mesh(col, root, "PanelCephe_FrontInterface", bm_fl, mats["front_line"], vis_s3)

    # 6. Advancing Cold Air Arrow (cyan) + Rising Warm Overrun Streamlines (amber-orange)
    bm_ca = bmesh.new()
    _bm_add_polyline_ribbon(
        bm_ca,
        [(-2.45, z_g + 0.38), (-1.20, z_g + 0.38), (-0.15, z_g + 0.32)],
        Y_CURVES,
        half_width=0.055,
        arrowhead=True,
        head_len=0.28,
        head_half_w=0.15,
    )
    _finalize_panel_mesh(col, root, "PanelCephe_ColdArrow", bm_ca, mats["cool"], vis_s3)

    bm_wa = bmesh.new()
    _bm_add_polyline_ribbon(
        bm_wa,
        [
            (+3.45, z_g + 0.45),
            (+1.85, z_g + 0.48),
            (+0.85, z_g + 0.72),
            (-0.35, z_g + 1.38),
            (-1.95, z_g + 2.02),
        ],
        Y_CURVES,
        half_width=0.062,
        arrowhead=True,
        head_len=0.30,
        head_half_w=0.16,
    )
    _finalize_panel_mesh(col, root, "PanelCephe_WarmOverrunArrow", bm_wa, mats["warm"], vis_s3)

    # 7. Crisp In-Plot & Header Telemetry Typography
    _create_panel_text(
        col, root, "PanelCephe_ZoneLabel_Cloud", "Yoğunlaşma ve Bulut Kuşağı",
        (-0.85, Y_TEXT, PLOT_Z_MAX - 0.24), 0.22, "CENTER", "CENTER", font_bold, mats["text"], vis_s3
    )
    _create_panel_text(
        col, root, "PanelCephe_ZoneLabel_Cold", "Ağır Soğuk Hava",
        (-1.42, Y_TEXT, z_g + 0.76), 0.21, "CENTER", "CENTER", font_bold, mats["cool"], vis_s3
    )
    _create_panel_text(
        col, root, "PanelCephe_ZoneLabel_Warm", "Yükselen Sıcak Hava",
        (+2.40, Y_TEXT, z_g + 0.92), 0.21, "CENTER", "CENTER", font_bold, mats["warm"], vis_s3
    )

    _create_panel_text(
        col, root, "PanelCephe_HeaderL",
        f"Soğuk {int(round(float(pf['cold_c'])))}°C / Sıcak {int(round(float(pf['warm_c'])))}°C · ΔT {int(round(float(pf['delta_t_c'])))}°C",
        (-3.90, Y_TEXT, +2.16), 0.23, "LEFT", "CENTER", font_bold, mats["cool"], vis_s3
    )
    _create_panel_text(
        col, root, "PanelCephe_HeaderR",
        f"LCL {int(round(float(pf['z_lcl_m'])))} m · Yağış {_fmt_tr(float(pf['precip_mm_hr']))} mm/sa",
        (+3.90, Y_TEXT, +2.16), 0.23, "RIGHT", "CENTER", font_bold, mats["warm"], vis_s3
    )

    return root


# =============================================================================
# 6. PANEL 3 (F181–240): CONVECTIVE / YÜKSELİM PROFILE (`Panel_Yukselim_Root`)
# =============================================================================

def build_convective_panel(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
    font_bold: bpy.types.VectorFont,
) -> bpy.types.Object:
    """Build `Panel_Yukselim_Root` (F181–240): Heated steppe -> thermal updraft -> LCL -> Cb anvil & cooling curve."""
    vis_s4 = (config.REGIME_2_END + 1, config.FRAME_END)
    root = _create_panel_root(col, config.OBJ_PANEL_YUKSELIM, vis_s4)

    pc = config.evaluate_convective_physics(34.0, 74.0)
    alt_max_m = 12000.0

    def _map_z(alt_m: float) -> float:
        v = max(0.0, min(1.0, alt_m / alt_max_m))
        return PLOT_Z_MIN + v * (PLOT_Z_MAX - PLOT_Z_MIN)

    _build_panel_frame_and_grid(
        col,
        root,
        "PanelYuk",
        mats,
        font_bold,
        y_ticks=((0.0, "0 km"), (0.333, "4 km"), (0.667, "8 km"), (1.0, "12 km")),
        x_labels=(
            (-1.55, "Isınan Zemin"),
            (+0.05, "Termik & Cb Örs"),
            (+2.65, "Soğuma Eğrisi"),
        ),
        legend_items=(
            ("Therm", "Termik Yükselim", -3.88, mats["warm"]),
            ("Lapse", "−1,0°C / 100 m", -1.05, mats["cool"]),
            ("Cb", "Cb Örs & Sağanak", +1.48, mats["rain_zone"]),
        ),
        vis_range=vis_s4,
    )

    # 1. Sun-Baked Heated Steppe Floor Strip
    z_g = PLOT_Z_MIN + 0.14
    bm_st = bmesh.new()
    _bm_add_quad_xz(bm_st, PLOT_X_MIN, PLOT_X_MAX, PLOT_Z_MIN, z_g, Y_SILHOUETTE)
    _finalize_panel_mesh(col, root, "PanelYuk_SteppeFloor", bm_st, mats["silhouette"], vis_s4)

    bm_heat = bmesh.new()
    _bm_add_quad_xz(bm_heat, -2.15, +1.55, z_g, z_g + 0.18, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelYuk_GroundHeatGlow", bm_heat, mats["warm_fill"], vis_s4)

    # 2. Dashed Horizontal `LCL` Cloud-Base Line (elevated visually cleanly around ~2.6 km diagram slot)
    z_lcl_p = _map_z(2800.0)
    bm_lcl = bmesh.new()
    _bm_add_dashed_line(bm_lcl, (PLOT_X_MIN + 0.04, z_lcl_p), (PLOT_X_MAX - 0.04, z_lcl_p), Y_LCL_LINE, n_dashes=22)
    _finalize_panel_mesh(col, root, "PanelYuk_LCL_Dashed", bm_lcl, mats["lcl"], vis_s4)

    _create_panel_text(
        col, root, "PanelYuk_LCL_Text", f"LCL ({int(round(float(pc['z_lcl_m'])))} m)",
        (PLOT_X_MIN + 0.12, Y_TEXT, z_lcl_p + 0.18), 0.21, "LEFT", "CENTER", font_bold, mats["lcl"], vis_s4
    )

    # 3. Sculpted 2D Cumulonimbus (`Cb`) Anvil Silhouette centered around `X = -0.35`!
    cx_cb = -0.35
    cb_poly = [
        (cx_cb - 1.15, z_lcl_p),
        (cx_cb + 1.15, z_lcl_p),
        (cx_cb + 0.92, _map_z(5800.0)),
        (cx_cb + 0.88, _map_z(8600.0)),
        (cx_cb + 1.95, _map_z(9800.0)),
        (cx_cb + 1.85, _map_z(11100.0)),
        (cx_cb + 0.35, _map_z(11350.0)),
        (cx_cb - 0.15, _map_z(11550.0)),
        (cx_cb - 1.55, _map_z(11050.0)),
        (cx_cb - 1.65, _map_z(9900.0)),
        (cx_cb - 0.86, _map_z(8600.0)),
        (cx_cb - 0.96, _map_z(5800.0)),
    ]
    bm_cb = bmesh.new()
    _bm_add_polygon_xz(bm_cb, cb_poly, Y_ZONES)
    _finalize_panel_mesh(col, root, "PanelYuk_CbAnvilSilhouette", bm_cb, mats["rain_zone"], vis_s4)

    # Bold crisp outline around the Cb Anvil silhouette so it pops unmistakably
    bm_cbo = bmesh.new()
    _bm_add_polyline_ribbon(bm_cbo, cb_poly + [cb_poly[0]], Y_LCL_LINE, half_width=0.026)
    _finalize_panel_mesh(col, root, "PanelYuk_CbAnvilOutline", bm_cbo, mats["cloud"], vis_s4)

    # Central convective rain shaft dashes + golden lightning glyph below Cb base
    bm_rs = bmesh.new()
    for dx_r in (-0.52, -0.18, +0.18, +0.52):
        _bm_add_dashed_line(bm_rs, (cx_cb + dx_r, z_lcl_p - 0.04), (cx_cb + dx_r, z_g + 0.04), Y_LCL_LINE, n_dashes=5, half_width=0.020)
    _finalize_panel_mesh(col, root, "PanelYuk_RainShaftDashes", bm_rs, mats["cool"], vis_s4)

    bm_lt = bmesh.new()
    _bm_add_polyline_ribbon(
        bm_lt,
        [
            (cx_cb + 0.04, z_lcl_p + 0.12),
            (cx_cb + 0.18, z_lcl_p - 0.18),
            (cx_cb - 0.04, z_lcl_p - 0.24),
            (cx_cb + 0.12, z_g + 0.08),
        ],
        Y_MARKERS,
        half_width=0.032,
    )
    _finalize_panel_mesh(col, root, "PanelYuk_LightningGlyph", bm_lt, mats["lightning"], vis_s4)

    # 4. Rising Golden Thermal Updraft Columns lifting from steppe floor up through LCL into Cb core!
    bm_th = bmesh.new()
    for dx_t, x_off_bot in ((-0.88, -1.45), (+0.88, +1.35)):
        pts_up = [
            (cx_cb + x_off_bot, z_g + 0.06),
            (cx_cb + dx_t * 1.15, z_g + 0.42),
            (cx_cb + dx_t * 0.72, z_lcl_p + 0.30),
            (cx_cb + dx_t * 0.48, _map_z(7600.0)),
        ]
        _bm_add_polyline_ribbon(bm_th, pts_up, Y_CURVES, half_width=0.052, arrowhead=True, head_len=0.26, head_half_w=0.14)
    _finalize_panel_mesh(col, root, "PanelYuk_ThermalUpdraftArrows", bm_th, mats["warm"], vis_s4)

    # 5. Dedicated Right-Side Adiabatic Cooling Curve (`−1,0°C / 100 m` dry -> `−0,5°C / 100 m` moist inside Cb!)
    #    Plotted cleanly in X in [+1.75, +3.65] so students read the vertical temperature drop directly!
    bm_cool = bmesh.new()
    _bm_add_polyline_ribbon(
        bm_cool,
        [(+3.45, z_g + 0.04), (+2.95, z_lcl_p)],
        Y_CURVES,
        half_width=0.056,
        arrowhead=False,
    )
    _finalize_panel_mesh(col, root, "PanelYuk_DryCoolingSegment", bm_cool, mats["cool"], vis_s4)

    bm_wet = bmesh.new()
    _bm_add_polyline_ribbon(
        bm_wet,
        [(+2.95, z_lcl_p), (+2.38, _map_z(7200.0)), (+1.88, _map_z(11000.0))],
        Y_CURVES,
        half_width=0.056,
        arrowhead=True,
        head_len=0.25,
        head_half_w=0.14,
    )
    _finalize_panel_mesh(col, root, "PanelYuk_MoistCoolingSegment", bm_wet, mats["wet"], vis_s4)

    bm_dot_g = bmesh.new()
    _bm_add_disc_xz(bm_dot_g, +3.45, z_g + 0.06, 0.09, Y_MARKERS)
    _finalize_panel_mesh(col, root, "PanelYuk_Dot_Ground", bm_dot_g, mats["warm"], vis_s4)

    # 6. Crisp In-Plot & Header Telemetry Typography
    _create_panel_text(
        col, root, "PanelYuk_Label_Cb", "Cb Örs Bulutu",
        (cx_cb, Y_TEXT, _map_z(10150.0)), 0.225, "CENTER", "CENTER", font_bold, mats["text"], vis_s4
    )
    _create_panel_text(
        col, root, "PanelYuk_Label_DryRate", "−1,0 °C/100 m",
        (+2.82, Y_TEXT, z_g + 0.34), 0.205, "CENTER", "CENTER", font_bold, mats["cool"], vis_s4
    )
    _create_panel_text(
        col, root, "PanelYuk_Label_WetRate", "−0,5 °C/100 m",
        (+2.98, Y_TEXT, _map_z(7400.0)), 0.205, "CENTER", "CENTER", font_bold, mats["wet"], vis_s4
    )

    cb_km = float(pc["cloud_top_m"]) / 1000.0
    _create_panel_text(
        col, root, "PanelYuk_HeaderL",
        f"Zemin {int(round(float(pc['ground_c'])))}°C · Nem %{int(round(float(pc['humidity_pct'])))} · Cb {_fmt_tr(cb_km)} km",
        (-3.90, Y_TEXT, +2.16), 0.23, "LEFT", "CENTER", font_bold, mats["warm"], vis_s4
    )
    _create_panel_text(
        col, root, "PanelYuk_HeaderR",
        f"Kırkikindi: {_fmt_tr(float(pc['precip_mm_hr']))} mm/sa",
        (+3.90, Y_TEXT, +2.16), 0.235, "RIGHT", "CENTER", font_bold, mats["cool"], vis_s4
    )

    return root


# =============================================================================
# 7. PUBLIC ENTRY POINT
# =============================================================================

def build_profile_panels(collection: Optional[bpy.types.Collection] = None) -> Dict[str, Any]:
    """Idempotently build all 3 regime 3D profile panels inside `COL_Panels`."""
    t0 = time.perf_counter()
    col = collection or _get_or_create_collection(config.COL_PANELS)
    _clear_collection(col)

    mats = _resolve_panel_materials()
    font_bold = _load_turkish_font(bold=True)

    root_oro = build_orographic_panel(col, mats, font_bold)
    root_cephe = build_frontal_panel(col, mats, font_bold)
    root_yukselim = build_convective_panel(col, mats, font_bold)

    dt = time.perf_counter() - t0
    print(
        f"[profile_panels] Built {len(col.objects)} objects in {col.name} in {dt:.2f}s: "
        f"{root_oro.name} (F1–120), {root_cephe.name} (F121–180), {root_yukselim.name} (F181–240) "
        f"at loc={PANEL_CONFIG['location']} rot_z={PANEL_CONFIG['rot_z_deg']} deg"
    )
    return {
        "collection": col.name,
        "panel_root": root_oro,
        "orografik": root_oro,
        "cephe": root_cephe,
        "yukselim": root_yukselim,
        "panel_transform": get_panel_transform(),
    }


# Aliases expected by main.py
build_all_panels = build_profile_panels
create_profile_panels = build_profile_panels
