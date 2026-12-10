"""
basin_structures.py — Mode 2 (F121–240): High-Mountain Arch/Gravity Dam & HES Complex,
Animated Reservoir & Transboundary River, S3 Salma Crisis vs S4 Damla Drip Irrigation,
Downstream Wetland/Delta, 3D International Border Line, Suspended 250 m KKTC Subsea
Water Pipeline, and Live 3D Basin Discharge & 4-Pillar Balance Panel.

Collection: `COL_HavzaYapi` (hidden Frames 1–120, visible Frames 121–240 via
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
    "root_name": config.OBJ_PANEL_HAVZA,
    "location": tuple(float(v) for v in config.PANEL_DEFAULT_TRANSFORM["location"]),
    "rot_z_deg": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_deg"]),
    "rot_z_rad": float(config.PANEL_DEFAULT_TRANSFORM["rot_z_rad"]),
    "width": float(config.PANEL_DEFAULT_TRANSFORM["width"]),
    "height": float(config.PANEL_DEFAULT_TRANSFORM["height"]),
}


def get_panel_transform() -> Dict[str, Any]:
    """Return world-space framing & orthonormal basis of `Panel_Havza_Root`.

    Shares the exact same upper-right slot as `Panel_Batimetri_Root` with a
    clean CONSTANT visibility switch at Frame 120 -> 121.
    """
    loc = tuple(float(v) for v in PANEL_CONFIG["location"])
    rot_z_deg = float(PANEL_CONFIG["rot_z_deg"])
    rot_z_rad = float(PANEL_CONFIG["rot_z_rad"])
    width = float(PANEL_CONFIG["width"])
    height = float(PANEL_CONFIG["height"])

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


def _set_mode2_visibility(
    obj: bpy.types.Object,
    start_frame: int = config.MODE_SWITCH_FRAME + 1,
    end_frame: int = config.FRAME_END,
) -> None:
    """Explicit CONSTANT visibility window inside Mode 2 (hidden F1..120, visible F121..240)."""
    for prop in ("hide_viewport", "hide_render"):
        setattr(obj, prop, True)
        obj.keyframe_insert(data_path=prop, frame=config.FRAME_START)
        setattr(obj, prop, False)
        obj.keyframe_insert(data_path=prop, frame=start_frame)
        if end_frame < config.FRAME_END:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=end_frame + 1)
    _set_fcurve_interp(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")


def _animate_s3_to_s4_shapekey(obj: bpy.types.Object, sk_name: str = "SK_S4") -> None:
    """Animate shape key smoothly from S3 Crisis (0.0, F121-168) to S4 Sustainable (1.0, F193-240)."""
    sk = obj.data.shape_keys
    if sk is None or sk_name not in sk.key_blocks:
        return
    kb = sk.key_blocks[sk_name]
    sample_frames = [121, 150, 168] + list(range(170, 195, 2)) + [220, 240]
    seen = set()
    for f in sorted(sample_frames):
        if f in seen:
            continue
        seen.add(f)
        s = float(config.basin_scenario_at_frame(f)["blend_sustainable"])
        kb.value = float(np.clip(s, 0.0, 1.0))
        kb.keyframe_insert(data_path="value", frame=f)
    _set_fcurve_interp(sk.animation_data, interpolation="LINEAR")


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
    cast_shadow: bool = True,
    mode2_window: Tuple[int, int] = (config.MODE_SWITCH_FRAME + 1, config.FRAME_END),
) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for m in materials:
        mesh.materials.append(m)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    _link_to_collection(obj, col)
    obj.visible_shadow = bool(cast_shadow)
    _set_mode2_visibility(obj, start_frame=mode2_window[0], end_frame=mode2_window[1])
    return obj


def _bm_add_box(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    mat_idx: int = 0,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = False,
) -> None:
    mat_rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat_scale = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    mat_trans = Matrix.Translation(center)
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_trans @ mat_rot @ mat_scale)
    verts = set(res["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = smooth


def _bm_add_cylinder(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radius1: float,
    radius2: float,
    depth: float,
    segments: int = 14,
    mat_idx: int = 0,
    rot_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    smooth: bool = True,
) -> None:
    mat_rot = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    mat_trans = Matrix.Translation(center)
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=mat_trans @ mat_rot,
    )
    verts = set(res["verts"])
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = smooth and (len(f.verts) <= 4)


def _bm_add_segment_tube(
    bm: bmesh.types.BMesh,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    radius: float,
    segments: int = 10,
    mat_idx: int = 0,
) -> None:
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    ln = diff.length
    if ln < 1e-5:
        return
    mid = 0.5 * (v0 + v1)
    quat = diff.normalized().to_track_quat("Z", "Y")
    _bm_add_cylinder(
        bm,
        (mid.x, mid.y, mid.z),
        radius,
        radius,
        ln,
        segments=segments,
        mat_idx=mat_idx,
        rot_euler=tuple(quat.to_euler("XYZ")),
        smooth=True,
    )


def _bm_add_swept_tube(
    bm: bmesh.types.BMesh,
    pts: Sequence[Tuple[float, float, float]],
    radius: float,
    segments: int = 14,
    mat_idx: int = 0,
    cap_ends: bool = True,
) -> None:
    """Sweep a smooth continuous tubular mesh along a 3D polyline using parallel transport."""
    n = len(pts)
    if n < 2:
        return
    vecs = [Vector(p) for p in pts]
    rings: List[List[bmesh.types.BMVert]] = []

    prev_nrm = None
    for i, p in enumerate(vecs):
        if i == 0:
            tang = (vecs[1] - vecs[0]).normalized()
        elif i == n - 1:
            tang = (vecs[-1] - vecs[-2]).normalized()
        else:
            tang = (vecs[i + 1] - vecs[i - 1]).normalized()

        if prev_nrm is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            nrm = (ref - tang * ref.dot(tang)).normalized()
        else:
            nrm = (prev_nrm - tang * prev_nrm.dot(tang))
            if nrm.length < 1e-6:
                ref = Vector((0.0, 1.0, 0.0))
                nrm = (ref - tang * ref.dot(tang)).normalized()
            else:
                nrm.normalize()
        binrm = tang.cross(nrm).normalized()
        prev_nrm = nrm

        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            offset = (math.cos(ang) * nrm + math.sin(ang) * binrm) * radius
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(n - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            f = bm.faces.new((r0[s], r0[s_next], r1[s_next], r1[s]))
            f.material_index = mat_idx
            f.smooth = True

    if cap_ends:
        f_start = bm.faces.new(list(reversed(rings[0])))
        f_start.material_index = mat_idx
        f_start.smooth = False
        f_end = bm.faces.new(rings[-1])
        f_end.material_index = mat_idx
        f_end.smooth = False


def _bm_add_quad_strip_panel(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    z0: float,
    z1: float,
    y_plane: float,
    mat_idx: int = 0,
) -> None:
    v0 = bm.verts.new((x0, y_plane, z0))
    v1 = bm.verts.new((x1, y_plane, z0))
    v2 = bm.verts.new((x1, y_plane, z1))
    v3 = bm.verts.new((x0, y_plane, z1))
    f = bm.faces.new((v0, v1, v2, v3))
    f.material_index = mat_idx
    f.smooth = False


def _bm_add_polyline_ribbon_panel(
    bm: bmesh.types.BMesh,
    pts_xz: Sequence[Tuple[float, float]],
    thickness: float,
    y_plane: float,
    mat_idx: int = 0,
) -> None:
    n = len(pts_xz)
    if n < 2:
        return
    half_t = 0.5 * thickness
    lv, rv = [], []
    for i, (px, pz) in enumerate(pts_xz):
        if i == 0:
            dx, dz = pts_xz[1][0] - px, pts_xz[1][1] - pz
        elif i == n - 1:
            dx, dz = px - pts_xz[i - 1][0], pz - pts_xz[i - 1][1]
        else:
            dx, dz = pts_xz[i + 1][0] - pts_xz[i - 1][0], pts_xz[i + 1][1] - pts_xz[i - 1][1]
        ln = math.hypot(dx, dz)
        nx, nz = (0.0, 1.0) if ln < 1e-6 else (-dz / ln, dx / ln)
        lv.append(bm.verts.new((px + nx * half_t, y_plane, pz + nz * half_t)))
        rv.append(bm.verts.new((px - nx * half_t, y_plane, pz - nz * half_t)))
    for i in range(n - 1):
        try:
            f = bm.faces.new((rv[i], rv[i + 1], lv[i + 1], lv[i]))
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
    mode2_window: Tuple[int, int] = (config.MODE_SWITCH_FRAME + 1, config.FRAME_END),
) -> bpy.types.Object:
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
    obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    obj.visible_shadow = False
    _set_mode2_visibility(obj, start_frame=mode2_window[0], end_frame=mode2_window[1])
    return obj


# =============================================================================
# 3. ARCH/GRAVITY DAM, HES POWERHOUSE, SPILLWAY & ANIMATED RESERVOIR
# =============================================================================

def _dam_arch_x(dy: float) -> float:
    """Curved arch-gravity dam centerline X(dy) convex upstream (-X) against water pressure."""
    return float(config.X_DAM) - 0.38 * (1.0 - min((dy / 2.60) ** 2, 1.0))


def _build_dam_hes_and_reservoir(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build grounded curved Arch/Gravity Dam + HES Powerhouse + Pylons, Spillway & Reservoir."""
    y_dam = float(config.basin_river_y(config.X_DAM))
    z_crest = 1.66
    half_span = 2.58  # Anchors deeply into both +1.80 BU gorge rock abutments!

    mat_conc = _get_mat("dam_concrete", config.COLORS_LINEAR["dam_concrete"])
    mat_steel = _get_mat("steel_tech", config.COLORS_LINEAR["kktc_steel"])
    mat_roof = _get_mat("powerhouse_roof", (0.20, 0.28, 0.36, 1.0))
    mat_accent = _get_mat("vessel_accent", config.COLORS_LINEAR["zone_kita_sahanligi"])
    mat_res = _get_mat("reservoir_water", (0.04, 0.44, 0.56, 1.0), alpha=0.84)
    mat_spill = _get_mat("spillway_water", (0.72, 0.92, 0.98, 1.0), alpha=0.86, emission=0.35)

    # --- 1. Curved Arch/Gravity Concrete Dam & HES Powerhouse (`Baraj_HES_Kompleksi`) ---
    bm = bmesh.new()
    n_seg = 28
    dys = np.linspace(-half_span, +half_span, n_seg + 1, dtype=np.float64)

    # Build curved trapezoidal concrete dam wall from embedded base (z_bed - 0.35) to crest (1.66)
    z_base_wall = 0.05
    rings: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for dy in dys:
        yc = y_dam + float(dy)
        xc = _dam_arch_x(float(dy))
        # Upstream face almost vertical; downstream face battered outward (+X) at base
        x_up_bot = xc - 0.20
        x_up_top = xc - 0.13
        x_dn_bot = xc + 0.56
        x_dn_top = xc + 0.14
        # Slight spillway notch across center (-0.42 < dy < +0.42)
        z_top_local = z_crest - 0.06 if abs(dy) < 0.44 else z_crest

        v_ub = bm.verts.new((x_up_bot, yc, z_base_wall))
        v_db = bm.verts.new((x_dn_bot, yc, z_base_wall))
        v_dt = bm.verts.new((x_dn_top, yc, z_top_local))
        v_ut = bm.verts.new((x_up_top, yc, z_top_local))
        rings.append((v_ub, v_db, v_dt, v_ut))

    for i in range(n_seg):
        r0 = rings[i]
        r1 = rings[i + 1]
        # Upstream face (-X), Top crest (+Z), Downstream face (+X), Bottom (-Z)
        for quad in (
            (r0[0], r0[3], r1[3], r1[0]),
            (r0[3], r0[2], r1[2], r1[3]),
            (r0[2], r0[1], r1[1], r1[2]),
            (r0[1], r0[0], r1[0], r1[1]),
        ):
            f = bm.faces.new(quad)
            f.material_index = 0
            f.smooth = False

    # Cap dam abutment ends solidly inside gorge mountains
    bm.faces.new((rings[0][0], rings[0][1], rings[0][2], rings[0][3])).material_index = 0
    bm.faces.new((rings[-1][3], rings[-1][2], rings[-1][1], rings[-1][0])).material_index = 0

    # Crest road parapet walls & 4 central spillway radial gate piers + bridge beam
    for dy_p in (-0.46, -0.15, +0.15, +0.46):
        xp = _dam_arch_x(dy_p)
        _bm_add_box(bm, (xp + 0.04, y_dam + dy_p, z_crest + 0.07), (0.34, 0.085, 0.24), mat_idx=0)
    # Steel gantry hoist bridge spanning spillway gates
    _bm_add_box(bm, (_dam_arch_x(0.0) + 0.02, y_dam, z_crest + 0.17), (0.20, 1.02, 0.055), mat_idx=1)

    # Stepped concrete spillway chute apron & side training walls descending downstream (+X)
    x_sp0 = _dam_arch_x(0.0) + 0.14
    x_sp1 = x_sp0 + 0.88
    for sy in (-0.48, +0.48):
        _bm_add_box(bm, (0.5 * (x_sp0 + x_sp1), y_dam + sy, 0.82), (0.95, 0.08, 0.92), mat_idx=0, rot_euler=(0.0, 0.56, 0.0))
    # Stilling basin concrete apron floor grounded into channel bed
    _bm_add_box(bm, (x_sp1 + 0.12, y_dam, 0.24), (0.62, 1.12, 0.26), mat_idx=0)

    # 3 Inclined Brushed-Steel Penstock Conduits feeding the HES Powerhouse on the south bank!
    ph_x = float(config.X_DAM) + 0.62
    ph_y = y_dam - 0.92
    z_ph_ground = config.havza_terrain_height_at(ph_x, ph_y)
    for k, dy_off in enumerate((-0.24, 0.0, +0.24)):
        y_in = y_dam - 0.82 + dy_off
        x_in = _dam_arch_x(y_in - y_dam) + 0.18
        p_top = (x_in, y_in, 1.18)
        p_bot = (ph_x - 0.12, ph_y + dy_off * 0.90, max(z_ph_ground, 0.42) + 0.14)
        _bm_add_segment_tube(bm, p_top, p_bot, radius=0.055, segments=12, mat_idx=1)

    # Grounded HES Powerhouse Hall + Substation Transformer Bay (embedded deeply into canyon bench)
    z_ph_floor = max(z_ph_ground, 0.36)
    _bm_add_box(bm, (ph_x + 0.12, ph_y, z_ph_floor - 0.18), (0.78, 0.92, 0.44), mat_idx=0)  # Deep concrete foundation
    _bm_add_box(bm, (ph_x + 0.12, ph_y, z_ph_floor + 0.20), (0.72, 0.84, 0.38), mat_idx=0)  # Turbine hall
    _bm_add_box(bm, (ph_x + 0.12, ph_y, z_ph_floor + 0.41), (0.76, 0.88, 0.055), mat_idx=2)  # Dark slate roof
    # Outdoor HV transformer units + orange gantry crane on turbine hall
    for ty in (ph_y - 0.24, ph_y, ph_y + 0.24):
        _bm_add_box(bm, (ph_x + 0.56, ty, z_ph_floor + 0.11), (0.14, 0.14, 0.22), mat_idx=1)
    _bm_add_box(bm, (ph_x + 0.12, ph_y, z_ph_floor + 0.48), (0.58, 0.10, 0.09), mat_idx=3)

    # 2 Tapered Steel High-Voltage Transmission Pylons stepping up northern canyon slope + overhead lines
    pylon_coords = [
        (float(config.X_DAM) + 0.35, y_dam + 1.55),
        (float(config.X_DAM) + 1.55, y_dam + 2.15),
    ]
    pylon_tops: List[Tuple[float, float, float]] = []
    for px_p, py_p in pylon_coords:
        zp = config.havza_terrain_height_at(px_p, py_p)
        h_py = 0.72
        # Concrete footing + tapered steel tower + twin cross-arms
        _bm_add_box(bm, (px_p, py_p, zp - 0.04), (0.16, 0.16, 0.20), mat_idx=0)
        _bm_add_cylinder(bm, (px_p, py_p, zp + 0.5 * h_py), 0.068, 0.022, h_py, 4, mat_idx=1, smooth=False)
        _bm_add_box(bm, (px_p, py_p, zp + h_py - 0.14), (0.04, 0.42, 0.035), mat_idx=1)
        _bm_add_box(bm, (px_p, py_p, zp + h_py - 0.30), (0.04, 0.52, 0.035), mat_idx=1)
        pylon_tops.append((px_p, py_p, zp + h_py - 0.14))

    # Overhead power conductors linking powerhouse -> pylon 1 -> pylon 2
    p_sub = (ph_x + 0.50, ph_y + 0.25, z_ph_floor + 0.24)
    for dy_c in (-0.16, +0.16):
        _bm_add_segment_tube(bm, p_sub, (pylon_tops[0][0], pylon_tops[0][1] + dy_c, pylon_tops[0][2]), 0.012, 6, mat_idx=1)
        _bm_add_segment_tube(
            bm,
            (pylon_tops[0][0], pylon_tops[0][1] + dy_c, pylon_tops[0][2]),
            (pylon_tops[1][0], pylon_tops[1][1] + dy_c, pylon_tops[1][2]),
            0.012,
            6,
            mat_idx=1,
        )

    dam_obj = _finalize_bmesh_object(
        name="Baraj_HES_Kompleksi",
        bm=bm,
        col=col,
        materials=[mat_conc, mat_steel, mat_roof, mat_accent],
        cast_shadow=True,
    )

    # --- 2. Animated Foaming Spillway Sheet (`Baraj_Dolusavak_Su`: thin trickle S3 -> vigorous release S4) ---
    def _spillway_coords(half_w: float, lift: float) -> Tuple[np.ndarray, List[Tuple[int, ...]]]:
        nu, nv = 12, 8
        verts = []
        for iu in range(nu):
            t = iu / (nu - 1)
            # Smooth parabolic spillway chute from dam crest (+0.14) down to river tailrace (+1.05)
            xs_p = x_sp0 + t * 0.94
            zs_p = (z_crest - 0.10) * ((1.0 - t) ** 1.35) + 0.36 * (1.0 - (1.0 - t) ** 1.35) + lift * math.sin(math.pi * t)
            for iv in range(nv):
                s = (iv / (nv - 1)) * 2.0 - 1.0
                ys_p = y_dam + s * half_w * (1.0 + 0.18 * t)
                verts.append((xs_p, ys_p, zs_p))
        faces = []
        for iu in range(nu - 1):
            for iv in range(nv - 1):
                r0 = iu * nv
                r1 = (iu + 1) * nv
                faces.append((r0 + iv, r1 + iv, r1 + iv + 1, r0 + iv + 1))
        return np.asarray(verts, dtype=np.float32), faces

    v_sp_s3, f_sp = _spillway_coords(half_w=0.14, lift=0.01)
    v_sp_s4, _ = _spillway_coords(half_w=0.41, lift=0.065)

    mesh_sp = bpy.data.meshes.new("Baraj_Dolusavak_Su_Mesh")
    mesh_sp.from_pydata(v_sp_s3.tolist(), [], f_sp)
    mesh_sp.materials.append(mat_spill)
    mesh_sp.polygons.foreach_set("use_smooth", [True] * len(f_sp))
    mesh_sp.update()

    spill_obj = bpy.data.objects.new("Baraj_Dolusavak_Su", mesh_sp)
    _link_to_collection(spill_obj, col)
    spill_obj.visible_shadow = False
    spill_obj.shape_key_add(name="Basis", from_mix=False)
    sk_sp4 = spill_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_sp4.data.foreach_set("co", v_sp_s4.ravel())
    _animate_s3_to_s4_shapekey(spill_obj, "SK_S4")
    _set_mode2_visibility(spill_obj)

    # --- 3. Animated Mountain Reservoir Water (`Baraj_Golu_Su`: S3 High 1.52 BU -> S4 Balanced 1.28 BU) ---
    nx_r, ny_r = 44, 42
    us_r = np.linspace(0.0, 1.0, nx_r, dtype=np.float64)
    ys_r = np.linspace(y_dam - 2.65, y_dam + 2.75, ny_r, dtype=np.float64)

    # Build grid conforming cleanly up to the curved upstream face of the arch dam!
    Xr = np.empty((ny_r, nx_r), dtype=np.float64)
    Yr = np.empty((ny_r, nx_r), dtype=np.float64)
    for iy, yv in enumerate(ys_r):
        x_east_lim = _dam_arch_x(float(yv - y_dam)) - 0.12
        Xr[iy, :] = config.X_MIN + us_r * (x_east_lim - config.X_MIN)
        Yr[iy, :] = yv

    Z_terr_r = config.evaluate_basin_water_dem(Xr, Yr)["z_terrain"]
    z_res_s3 = 1.52
    z_res_s4 = 1.28

    # Keep only cells that overlap the submerged canyon basin at high water (z_terr < z_res_s3 + 0.12)
    cell_mask = np.zeros((ny_r - 1, nx_r - 1), dtype=bool)
    for iy in range(ny_r - 1):
        for ix in range(nx_r - 1):
            zmin_c = min(Z_terr_r[iy, ix], Z_terr_r[iy, ix + 1], Z_terr_r[iy + 1, ix + 1], Z_terr_r[iy + 1, ix])
            if zmin_c < z_res_s3 + 0.08:
                cell_mask[iy, ix] = True

    vert_map: Dict[Tuple[int, int], int] = {}
    v_s3_list: List[Tuple[float, float, float]] = []
    v_s4_list: List[Tuple[float, float, float]] = []
    faces_r: List[Tuple[int, ...]] = []

    def _get_rv(iy: int, ix: int) -> int:
        key = (iy, ix)
        idx = vert_map.get(key)
        if idx is None:
            idx = len(v_s3_list)
            vert_map[key] = idx
            px = float(Xr[iy, ix])
            py = float(Yr[iy, ix])
            rip = 0.004 * math.sin(2.3 * px + 1.5 * py)
            v_s3_list.append((px, py, z_res_s3 + rip))
            v_s4_list.append((px, py, z_res_s4 + rip))
        return idx

    for iy in range(ny_r - 1):
        for ix in range(nx_r - 1):
            if cell_mask[iy, ix]:
                faces_r.append((
                    _get_rv(iy, ix),
                    _get_rv(iy, ix + 1),
                    _get_rv(iy + 1, ix + 1),
                    _get_rv(iy + 1, ix),
                ))

    # Add neat west block-edge cutaway strip at X = X_MIN wherever reservoir touches west wall!
    prev_t_idx = None
    prev_b_idx = None
    for iy in range(ny_r):
        if Z_terr_r[iy, 0] < z_res_s3 - 0.02:
            t_idx = _get_rv(iy, 0)
            b_idx = len(v_s3_list)
            zb = float(Z_terr_r[iy, 0])
            v_s3_list.append((float(Xr[iy, 0]), float(Yr[iy, 0]), zb))
            v_s4_list.append((float(Xr[iy, 0]), float(Yr[iy, 0]), min(zb, z_res_s4)))
            if prev_t_idx is not None and prev_b_idx is not None:
                faces_r.append((t_idx, b_idx, prev_b_idx, prev_t_idx))
            prev_t_idx = t_idx
            prev_b_idx = b_idx
        else:
            prev_t_idx = None
            prev_b_idx = None

    mesh_res = bpy.data.meshes.new("Baraj_Golu_Su_Mesh")
    mesh_res.from_pydata(v_s3_list, [], faces_r)
    mesh_res.materials.append(mat_res)
    mesh_res.polygons.foreach_set("use_smooth", [True] * len(faces_r))
    mesh_res.update()

    res_obj = bpy.data.objects.new("Baraj_Golu_Su", mesh_res)
    _link_to_collection(res_obj, col)
    res_obj.visible_shadow = False
    res_obj.shape_key_add(name="Basis", from_mix=False)
    sk_r4 = res_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_r4.data.foreach_set("co", np.asarray(v_s4_list, dtype=np.float32).ravel())
    _animate_s3_to_s4_shapekey(res_obj, "SK_S4")
    _set_mode2_visibility(res_obj)

    return {"dam": dam_obj, "spillway": spill_obj, "reservoir": res_obj}


# =============================================================================
# 4. ANIMATED TRANSBOUNDARY RIVER, IRRIGATION NETWORK & DOWNSTREAM WETLAND
# =============================================================================

def _build_transboundary_river_and_wetland(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build animated Sinirasan_Akarsu (S3 low-discharge crisis -> S4 wide healthy flow),
    S3 Salma vs S4 Damla irrigation plain networks, and Asagi_Cygir_SulakAlan wetland.
    """
    mat_river = _get_mat("river_water", config.COLORS_LINEAR["river_turquoise"], alpha=0.86)
    mat_canal = _get_mat("canal_flood", (0.28, 0.56, 0.58, 1.0), alpha=0.84)
    mat_drip = _get_mat("drip_pipe", (0.14, 0.17, 0.21, 1.0))
    mat_lush = _get_mat("crop_lush", config.COLORS_LINEAR["plain_lush"])
    mat_stress = _get_mat("crop_stressed", config.COLORS_LINEAR["plain_stressed"])
    mat_wet = _get_mat("wetland_water", config.COLORS_LINEAR["wetland_healthy"], alpha=0.84)
    mat_dry = _get_mat("wetland_dry", config.COLORS_LINEAR["wetland_dry"])
    mat_flow = _get_mat("kktc_flow", config.COLORS_LINEAR["kktc_cyan"], emission=2.2)
    mat_conc = _get_mat("dam_concrete", config.COLORS_LINEAR["dam_concrete"])
    mat_roof = _get_mat("powerhouse_roof", (0.18, 0.28, 0.36, 1.0))

    # --- 1. Animated Transboundary River (`Sinirasan_Akarsu`) ---
    n_long = 96
    n_cross = 9
    xs = np.linspace(config.X_DAM + 0.14, config.X_MAX, n_long, dtype=np.float64)
    yc = config.basin_river_y(xs)
    dy_dx = np.gradient(yc, xs)
    z_bed_c = config.evaluate_basin_water_dem(xs, yc)["z_terrain"]
    s_cross = np.linspace(-1.0, 1.0, n_cross, dtype=np.float64)

    def _river_verts(is_s4: bool) -> Tuple[np.ndarray, List[Tuple[int, ...]]]:
        verts: List[Tuple[float, float, float]] = []
        for i in range(n_long):
            xi = float(xs[i])
            yi = float(yc[i])
            slope = float(dy_dx[i])
            # Unit normal perpendicular to river centerline in XY
            ln = math.hypot(-slope, 1.0)
            nx_p, ny_p = -slope / ln, 1.0 / ln

            # Width & water depth profile:
            # S3 Crisis: loses massive discharge across plain (-4.0 -> +2.5), narrow trickle downstream!
            # S4 Sustainable: rich healthy wide flow across border & fanning into delta!
            if not is_s4:
                irrig_drop = config.smootherstep_scalar(-4.2, +2.4, xi)
                hw = 0.33 - 0.21 * irrig_drop
                depth_off = 0.13 - 0.082 * irrig_drop
            else:
                delta_fan = config.smootherstep_scalar(+5.8, +11.6, xi)
                hw = 0.43 - 0.04 * config.smootherstep_scalar(-3.5, +2.5, xi) + 0.12 * delta_fan
                depth_off = 0.195 - 0.020 * config.smootherstep_scalar(-3.5, +2.5, xi)

            zw = float(z_bed_c[i]) + depth_off
            for j in range(n_cross):
                s = float(s_cross[j])
                px = xi + nx_p * s * hw
                py = yi + ny_p * s * hw
                # Slight crown at center, slight tuck at banks so shorelines blend cleanly into channel slopes
                z_v = zw - 0.015 * (s * s)
                verts.append((px, py, z_v))

        faces: List[Tuple[int, ...]] = []
        for i in range(n_long - 1):
            r0 = i * n_cross
            r1 = (i + 1) * n_cross
            for j in range(n_cross - 1):
                faces.append((r0 + j, r1 + j, r1 + j + 1, r0 + j + 1))

        # East block cutaway lip at X = X_MAX down to channel bed
        base_lip = len(verts)
        last_r = (n_long - 1) * n_cross
        for j in range(n_cross):
            vx, vy, vz = verts[last_r + j]
            zb = config.havza_terrain_height_at(vx, vy)
            verts.append((vx, vy, min(zb, vz - 0.01)))
        for j in range(n_cross - 1):
            faces.append((last_r + j, base_lip + j, base_lip + j + 1, last_r + j + 1))

        return np.asarray(verts, dtype=np.float32), faces

    vr_s3, faces_riv = _river_verts(is_s4=False)
    vr_s4, _ = _river_verts(is_s4=True)

    mesh_riv = bpy.data.meshes.new("Sinirasan_Akarsu_Mesh")
    mesh_riv.from_pydata(vr_s3.tolist(), [], faces_riv)
    mesh_riv.materials.append(mat_river)
    mesh_riv.polygons.foreach_set("use_smooth", [True] * len(faces_riv))
    mesh_riv.update()

    riv_obj = bpy.data.objects.new("Sinirasan_Akarsu", mesh_riv)
    _link_to_collection(riv_obj, col)
    riv_obj.visible_shadow = False
    riv_obj.shape_key_add(name="Basis", from_mix=False)
    sk_riv4 = riv_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_riv4.data.foreach_set("co", vr_s4.ravel())
    _animate_s3_to_s4_shapekey(riv_obj, "SK_S4")
    _set_mode2_visibility(riv_obj)

    # --- 2. S3 Open Flood Irrigation (`Sulama_Salma_Kriz`, F121–180) vs S4 Drip Irrigation (`Sulama_Damla_Agi`, F181–240) ---
    # Build helper to drape rectangular agricultural parcels cleanly over terrain (+z_off)
    def _add_draped_parcel(
        bm: bmesh.types.BMesh,
        x0: float,
        x1: float,
        y0: float,
        y1: float,
        z_off: float,
        mat_idx: int,
        nx_p: int = 6,
        ny_p: int = 5,
    ) -> None:
        xs_p = np.linspace(x0, x1, nx_p, dtype=np.float64)
        ys_p = np.linspace(y0, y1, ny_p, dtype=np.float64)
        Xp, Yp = np.meshgrid(xs_p, ys_p, indexing="xy")
        Zp = config.evaluate_basin_water_dem(Xp, Yp)["z_terrain"] + z_off
        grid = [
            [bm.verts.new((float(xs_p[ix]), float(ys_p[iy]), float(Zp[iy, ix]))) for ix in range(nx_p)]
            for iy in range(ny_p)
        ]
        for iy in range(ny_p - 1):
            for ix in range(nx_p - 1):
                f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = mat_idx
                f.smooth = True

    def _add_draped_canal(
        bm: bmesh.types.BMesh,
        pts_xy: Sequence[Tuple[float, float]],
        half_w: float,
        z_off: float,
        mat_idx: int,
    ) -> None:
        n = len(pts_xy)
        lv, rv = [], []
        for i, (px, py) in enumerate(pts_xy):
            if i == 0:
                dx, dy = pts_xy[1][0] - px, pts_xy[1][1] - py
            elif i == n - 1:
                dx, dy = px - pts_xy[i - 1][0], py - pts_xy[i - 1][1]
            else:
                dx, dy = pts_xy[i + 1][0] - pts_xy[i - 1][0], pts_xy[i + 1][1] - pts_xy[i - 1][1]
            ln = math.hypot(dx, dy)
            nx_c, ny_c = (0.0, 1.0) if ln < 1e-6 else (-dy / ln, dx / ln)
            lx, ly = px + nx_c * half_w, py + ny_c * half_w
            rx, ry = px - nx_c * half_w, py - ny_c * half_w
            lv.append(bm.verts.new((lx, ly, config.havza_terrain_height_at(lx, ly) + z_off)))
            rv.append(bm.verts.new((rx, ry, config.havza_terrain_height_at(rx, ry) + z_off)))
        for i in range(n - 1):
            f = bm.faces.new((rv[i], rv[i + 1], lv[i + 1], lv[i]))
            f.material_index = mat_idx
            f.smooth = True

    # (a) S3 Open Flood / Salma Irrigation Network (F121..180)
    bm_sal = bmesh.new()
    # Parched/salinized agricultural blocks on south plain (Y in [-1.25, +0.35]) & north plain (Y in [+2.25, +3.10])
    south_parcels = [(-3.75, -2.35, -1.05, +0.15), (-2.10, -0.55, -1.15, +0.35), (-0.30, +1.85, -1.05, +0.55)]
    north_parcels = [(-2.40, -0.45, +2.20, +3.05), (-0.20, +1.95, +2.45, +3.25)]
    for x0, x1, y0, y1 in south_parcels + north_parcels:
        _add_draped_parcel(bm_sal, x0, x1, y0, y1, 0.022, mat_idx=1)

    # Wide wasteful open earthen flood canals diverting river water & flooding open furrows
    y_div = float(config.basin_river_y(-3.95))
    main_south_canal = [(-3.95, y_div - 0.10), (-3.50, +0.20), (-2.20, -0.35), (-0.40, -0.35), (+1.85, -0.25)]
    _add_draped_canal(bm_sal, main_south_canal, half_w=0.14, z_off=0.040, mat_idx=0)
    # Branching wasteful flooded open ditches & evaporative pooling patches
    for x_br in (-3.05, -1.35, +0.35, +1.35):
        _add_draped_canal(bm_sal, [(x_br, -0.35), (x_br, -1.02)], half_w=0.085, z_off=0.042, mat_idx=0)
        _add_draped_canal(bm_sal, [(x_br, -0.35), (x_br, +0.22)], half_w=0.080, z_off=0.042, mat_idx=0)
    # Flooded open north canal
    y_div_n = float(config.basin_river_y(-2.60))
    _add_draped_canal(
        bm_sal,
        [(-2.60, y_div_n + 0.10), (-2.20, +2.60), (+1.85, +2.85)],
        half_w=0.12,
        z_off=0.040,
        mat_idx=0,
    )
    # Wasteful ponded flood sheets inside fields
    for px0, px1, py0, py1 in [(-1.90, -0.80, -0.85, -0.45), (0.05, 1.25, -0.78, -0.38)]:
        _add_draped_parcel(bm_sal, px0, px1, py0, py1, 0.036, mat_idx=0, nx_p=4, ny_p=3)

    salma_obj = _finalize_bmesh_object(
        name="Sulama_Salma_Kriz",
        bm=bm_sal,
        col=col,
        materials=[mat_canal, mat_stress],
        cast_shadow=False,
        mode2_window=(config.MODE_SWITCH_FRAME + 1, 180),
    )

    # (b) S4 Pressurized Drip Irrigation Network (F181..240)
    bm_drip = bmesh.new()
    # Lush vibrant green irrigated agricultural blocks
    for x0, x1, y0, y1 in south_parcels + north_parcels:
        _add_draped_parcel(bm_drip, x0, x1, y0, y1, 0.024, mat_idx=0)

    # Compact modern filtration & drip pump station grounded beside intake (-3.80, +0.42)
    z_pump = config.havza_terrain_height_at(-3.80, +0.42)
    _bm_add_box(bm_drip, (-3.80, +0.42, z_pump + 0.06), (0.34, 0.24, 0.22), mat_idx=3)
    _bm_add_box(bm_drip, (-3.80, +0.42, z_pump + 0.18), (0.37, 0.27, 0.035), mat_idx=4)

    # Clean dark pressurized main distribution header pipe + parallel drip lateral lines + glowing cyan emitters
    header_pts = [
        (-3.80, +0.42, config.havza_terrain_height_at(-3.80, +0.42) + 0.055),
        (-3.50, -0.35, config.havza_terrain_height_at(-3.50, -0.35) + 0.050),
        (-1.40, -0.35, config.havza_terrain_height_at(-1.40, -0.35) + 0.050),
        (+1.80, -0.25, config.havza_terrain_height_at(+1.80, -0.25) + 0.050),
    ]
    _bm_add_swept_tube(bm_drip, header_pts, radius=0.036, segments=8, mat_idx=1)

    for x0, x1, y0, y1 in south_parcels + north_parcels:
        for yr in np.linspace(y0 + 0.14, y1 - 0.14, 4):
            p_a = (x0 + 0.08, float(yr), config.havza_terrain_height_at(x0 + 0.08, float(yr)) + 0.042)
            p_b = (x1 - 0.08, float(yr), config.havza_terrain_height_at(x1 - 0.08, float(yr)) + 0.042)
            _bm_add_segment_tube(bm_drip, p_a, p_b, radius=0.016, segments=6, mat_idx=1)
            # Crisp cyan drip emitter beads along each lateral
            for xe in np.linspace(x0 + 0.22, x1 - 0.22, 4):
                ze = config.havza_terrain_height_at(float(xe), float(yr)) + 0.052
                _bm_add_box(bm_drip, (float(xe), float(yr), ze), (0.045, 0.045, 0.035), mat_idx=2)

    damla_obj = _finalize_bmesh_object(
        name="Sulama_Damla_Agi",
        bm=bm_drip,
        col=col,
        materials=[mat_lush, mat_drip, mat_flow, mat_conc, mat_roof],
        cast_shadow=False,
        mode2_window=(181, config.FRAME_END),
    )

    # --- 3. Downstream Drying Basin Bed (`Asagi_Cygir_KurakYatak`) & Animated Wetland (`Asagi_Cygir_SulakAlan`) ---
    wc_x, wc_y = 8.85, 1.05

    # Parched ochre cracked wetland flats draped over outer delta depression (exposed in S3, flooded in S4)
    bm_dry = bmesh.new()
    nr, nt = 10, 32
    angs = np.linspace(0.0, 2.0 * math.pi, nt, endpoint=False)
    dry_rings = []
    for ir in range(nr):
        frac = (ir + 1) / nr
        ring = []
        for ang in angs:
            wob = 1.0 + 0.12 * math.sin(3.0 * ang + 0.5) + 0.07 * math.cos(5.0 * ang)
            px = wc_x + frac * 2.45 * wob * math.cos(ang)
            py = wc_y + frac * 1.62 * wob * math.sin(ang)
            pz = config.havza_terrain_height_at(px, py) + 0.018
            ring.append(bm_dry.verts.new((px, py, pz)))
        dry_rings.append(ring)
    v_ctr = bm_dry.verts.new((wc_x, wc_y, config.havza_terrain_height_at(wc_x, wc_y) + 0.018))
    for it in range(nt):
        it_n = (it + 1) % nt
        f = bm_dry.faces.new((v_ctr, dry_rings[0][it], dry_rings[0][it_n]))
        f.material_index = 0
        f.smooth = True
    for ir in range(nr - 1):
        for it in range(nt):
            it_n = (it + 1) % nt
            f = bm_dry.faces.new((dry_rings[ir][it], dry_rings[ir + 1][it], dry_rings[ir + 1][it_n], dry_rings[ir][it_n]))
            f.material_index = 0
            f.smooth = True

    dry_obj = _finalize_bmesh_object(
        name="Asagi_Cygir_KurakYatak",
        bm=bm_dry,
        col=col,
        materials=[mat_dry],
        cast_shadow=False,
    )

    # Animated thriving downstream wetland/delta water + lush marsh islands (`Asagi_Cygir_SulakAlan`)
    def _wetland_coords(rx: float, ry: float, z_surf: float, reed_h: float) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int]]:
        verts: List[Tuple[float, float, float]] = [(wc_x, wc_y, z_surf)]
        faces: List[Tuple[int, ...]] = []
        mats: List[int] = []
        nr_w, nt_w = 8, 32
        for ir in range(1, nr_w + 1):
            frac = ir / nr_w
            for it in range(nt_w):
                ang = 2.0 * math.pi * it / nt_w
                wob = 1.0 + 0.14 * math.sin(3.0 * ang + 0.4) + 0.08 * math.cos(5.0 * ang - 0.6)
                px = wc_x + frac * rx * wob * math.cos(ang)
                py = wc_y + frac * ry * wob * math.sin(ang)
                # Gently tuck outer edge below terrain slope at rim so shoreline looks organic
                verts.append((px, py, z_surf - 0.012 * (frac ** 2)))
        for it in range(nt_w):
            it_n = (it + 1) % nt_w
            faces.append((0, 1 + it, 1 + it_n))
            mats.append(0)
        for ir in range(nr_w - 1):
            r0 = 1 + ir * nt_w
            r1 = 1 + (ir + 1) * nt_w
            for it in range(nt_w):
                it_n = (it + 1) % nt_w
                faces.append((r0 + it, r1 + it, r1 + it_n, r0 + it_n))
                mats.append(0)

        # Lush green marsh reed islets rising out of the thriving delta in S4 (tiny/flat in S3!)
        marsh_offsets = [
            (-0.95, +0.48), (-0.42, -0.55), (+0.55, +0.52), (+1.05, -0.35),
            (+0.18, +0.72), (-1.25, -0.18), (+1.32, +0.25),
        ]
        for mx_off, my_off in marsh_offsets:
            mx = wc_x + mx_off * (rx / 2.25)
            my = wc_y + my_off * (ry / 1.48)
            r_isl = 0.24 * (rx / 2.25)
            b_idx = len(verts)
            n_m = 6
            verts.append((mx, my, z_surf + reed_h))
            for k in range(n_m):
                a = 2.0 * math.pi * k / n_m
                verts.append((mx + r_isl * math.cos(a), my + r_isl * math.sin(a), z_surf - 0.005))
            for k in range(n_m):
                kn = (k + 1) % n_m
                faces.append((b_idx, b_idx + 1 + k, b_idx + 1 + kn))
                mats.append(1)

        return np.asarray(verts, dtype=np.float32), faces, mats

    vw_s3, faces_wet, mats_wet = _wetland_coords(rx=0.52, ry=0.36, z_surf=-0.018, reed_h=0.012)
    vw_s4, _, _ = _wetland_coords(rx=2.30, ry=1.50, z_surf=+0.088, reed_h=0.145)

    mesh_wet = bpy.data.meshes.new("Asagi_Cygir_SulakAlan_Mesh")
    mesh_wet.from_pydata(vw_s3.tolist(), [], faces_wet)
    mesh_wet.materials.append(mat_wet)
    mesh_wet.materials.append(mat_lush)
    mesh_wet.polygons.foreach_set("material_index", mats_wet)
    mesh_wet.polygons.foreach_set("use_smooth", [True] * len(faces_wet))
    mesh_wet.update()

    wet_obj = bpy.data.objects.new("Asagi_Cygir_SulakAlan", mesh_wet)
    _link_to_collection(wet_obj, col)
    wet_obj.visible_shadow = False
    wet_obj.shape_key_add(name="Basis", from_mix=False)
    sk_w4 = wet_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_w4.data.foreach_set("co", vw_s4.ravel())
    _animate_s3_to_s4_shapekey(wet_obj, "SK_S4")
    _set_mode2_visibility(wet_obj)

    return {
        "river": riv_obj,
        "salma": salma_obj,
        "damla": damla_obj,
        "wetland_dry": dry_obj,
        "wetland": wet_obj,
    }


# =============================================================================
# 5. 3D ULUSLARARASI SINIR HATTI (`Sinir_Hatti`)
# =============================================================================

def _build_international_border(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build crisp alternating red-white 3D border ribbon, river-crossing markers & translucent curtain."""
    mat_red = _get_mat("border_red", config.COLORS_LINEAR["border_red"], emission=0.45)
    mat_white = _get_mat("border_white", config.COLORS_LINEAR["border_white"], emission=0.40)
    mat_glow = _get_mat("border_glow", config.COLORS_LINEAR["border_red"], alpha=0.28, emission=0.85)
    mat_steel = _get_mat("steel_tech", config.COLORS_LINEAR["kktc_steel"])

    x_bor = float(config.X_BORDER)
    y_riv_bor = float(config.basin_river_y(x_bor))

    bm = bmesh.new()
    n_seg = 30
    ys = np.linspace(-2.65, +6.92, n_seg + 1, dtype=np.float64)
    xs = np.full_like(ys, x_bor)
    zs = config.evaluate_basin_water_dem(xs, ys)["z_terrain"]

    # Crisp alternating red & white 3D terrain-hugging bars
    for i in range(n_seg):
        y0, y1 = float(ys[i]), float(ys[i + 1])
        z0 = max(float(zs[i]), 0.08) + 0.05
        z1 = max(float(zs[i + 1]), 0.08) + 0.05
        ym = 0.5 * (y0 + y1)
        zm = 0.5 * (z0 + z1)
        dy = y1 - y0
        dz = z1 - z0
        ln = math.hypot(dy, dz)
        pitch_x = math.atan2(dz, dy)
        m_i = 0 if (i % 2 == 0) else 1
        _bm_add_box(bm, (x_bor, ym, zm), (0.14, ln * 0.94, 0.075), mat_idx=m_i, rot_euler=(pitch_x, 0.0, 0.0))

    # Border boundary posts along key points + twin monument posts flanking the transboundary river crossing
    for yp in (-2.20, -0.50, y_riv_bor - 0.62, y_riv_bor + 0.62, +3.80, +5.80):
        zp = config.havza_terrain_height_at(x_bor, yp)
        _bm_add_cylinder(bm, (x_bor, yp, zp + 0.16), 0.050, 0.036, 0.42, 8, mat_idx=1, smooth=False)
        _bm_add_cylinder(bm, (x_bor, yp, zp + 0.39), 0.062, 0.062, 0.09, 8, mat_idx=0, smooth=False)

    # Overhead sleek steel border marker arch spanning cleanly above the river crossing
    z_bank_s = config.havza_terrain_height_at(x_bor, y_riv_bor - 0.62)
    z_bank_n = config.havza_terrain_height_at(x_bor, y_riv_bor + 0.62)
    z_arch = max(z_bank_s, z_bank_n) + 0.50
    _bm_add_box(bm, (x_bor, y_riv_bor, z_arch), (0.06, 1.32, 0.055), mat_idx=0)
    _bm_add_box(bm, (x_bor, y_riv_bor - 0.62, 0.5 * (z_bank_s + z_arch)), (0.06, 0.06, z_arch - z_bank_s + 0.12), mat_idx=2)
    _bm_add_box(bm, (x_bor, y_riv_bor + 0.62, 0.5 * (z_bank_n + z_arch)), (0.06, 0.06, z_arch - z_bank_n + 0.12), mat_idx=2)

    border_obj = _finalize_bmesh_object(
        name="Sinir_Hatti",
        bm=bm,
        col=col,
        materials=[mat_red, mat_white, mat_steel],
        cast_shadow=True,
    )

    # Translucent vertical border curtain (`Sinir_Hatti_Perde`) rising +0.44 BU above border ribbon
    bm_c = bmesh.new()
    v_bot = [bm_c.verts.new((x_bor, float(ys[i]), max(float(zs[i]), 0.08) + 0.05)) for i in range(n_seg + 1)]
    v_top = [bm_c.verts.new((x_bor, float(ys[i]), max(float(zs[i]), 0.08) + 0.48)) for i in range(n_seg + 1)]
    for i in range(n_seg):
        f = bm_c.faces.new((v_top[i], v_bot[i], v_bot[i + 1], v_top[i + 1]))
        f.material_index = 0
        f.smooth = False

    curtain_obj = _finalize_bmesh_object(
        name="Sinir_Hatti_Perde",
        bm=bm_c,
        col=col,
        materials=[mat_glow],
        cast_shadow=False,
    )

    return {"border": border_obj, "border_curtain": curtain_obj}


# =============================================================================
# 6. MEDITERRANEAN COASTAL BAY WATER & KKTC 250 m SUSPENDED SUBSEA PIPELINE
# =============================================================================

def _build_bay_water_and_kktc_pipeline(col: bpy.types.Collection) -> Dict[str, Any]:
    """Build crystal-clear southern Mediterranean bay cutaway water + suspended 250 m
    KKTC Subsea Water Pipeline (Alaköprü -> Seabed Tethers -> KKTC Geçitköy + Cyan Flow Markers).
    """
    mat_surf = _get_mat("ocean_surface", config.COLORS_LINEAR["ocean_shallow"], alpha=0.34)
    mat_cut = _get_mat("ocean_cutaway", config.COLORS_LINEAR["ocean_mid"], alpha=0.40)
    mat_pipe = _get_mat("kktc_pipeline", config.COLORS_LINEAR["kktc_steel"])
    mat_teth = _get_mat("kktc_tether", (0.58, 0.64, 0.72, 1.0))
    mat_flow = _get_mat("kktc_flow", config.COLORS_LINEAR["kktc_cyan"], emission=3.0)
    mat_conc = _get_mat("dam_concrete", config.COLORS_LINEAR["dam_concrete"])
    mat_buoy = _get_mat("vessel_accent", config.COLORS_LINEAR["zone_kita_sahanligi"], emission=0.35)
    mat_res = _get_mat("reservoir_water", (0.04, 0.48, 0.60, 1.0), alpha=0.88)

    # --- 1. Southern Mediterranean Coastal Bay Water Cutaway (`Havza_Akdeniz_Su`) ---
    # Strictly confined to southern coastal bay (Y in [-7.0, -2.15], X in [-5.2, +12.0])
    nx_b, ny_b = 96, 42
    xs_b = np.linspace(-5.20, config.X_MAX, nx_b, dtype=np.float64)
    ys_b = np.linspace(config.Y_MIN, -2.15, ny_b, dtype=np.float64)
    Xb, Yb = np.meshgrid(xs_b, ys_b, indexing="xy")
    Z_bed_b = config.evaluate_basin_water_dem(Xb, Yb)["z_terrain"]
    Z_top_b = np.full_like(Z_bed_b, config.SEA_LEVEL_Z) + 0.003 * np.sin(2.6 * Xb + 1.4 * Yb) * np.clip(-Z_bed_b * 4.0, 0.0, 1.0)

    bm_w = bmesh.new()
    uv_w = bm_w.loops.layers.uv.new("UVMap")
    v_top_map: Dict[Tuple[int, int], bmesh.types.BMVert] = {}

    def _gvw(iy: int, ix: int) -> bmesh.types.BMVert:
        v = v_top_map.get((iy, ix))
        if v is None:
            v = bm_w.verts.new((float(xs_b[ix]), float(ys_b[iy]), float(Z_top_b[iy, ix])))
            v_top_map[(iy, ix)] = v
        return v

    for iy in range(ny_b - 1):
        for ix in range(nx_b - 1):
            zmin_q = min(Z_bed_b[iy, ix], Z_bed_b[iy, ix + 1], Z_bed_b[iy + 1, ix + 1], Z_bed_b[iy + 1, ix])
            if zmin_q < 0.015:
                f = bm_w.faces.new((_gvw(iy, ix), _gvw(iy, ix + 1), _gvw(iy + 1, ix + 1), _gvw(iy + 1, ix)))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_w].uv = ((co.x - config.X_MIN) / config.DOMAIN_LENGTH_X, (co.y - config.Y_MIN) / config.DOMAIN_WIDTH_Y)

    # Front (-Y = -7.0) and East (+X = +12.0) cutaway water-column walls revealing 250 m suspended pipeline!
    def _add_bay_cutaway(pts: List[Tuple[float, float, float, float]]) -> None:
        pt_v = None
        pb_v = None
        for px, py, zt, zb in pts:
            if zb >= zt - 0.012:
                pt_v = None
                pb_v = None
                continue
            vt = bm_w.verts.new((px, py, zt))
            vb = bm_w.verts.new((px, py, zb))
            if pt_v is not None and pb_v is not None:
                try:
                    f = bm_w.faces.new((pt_v, pb_v, vb, vt))
                    f.material_index = 1
                    f.smooth = False
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv_w].uv = ((co.x - config.X_MIN) / config.DOMAIN_LENGTH_X, float(np.clip(1.0 + co.z / 1.1, 0.0, 1.0)))
                except ValueError:
                    pass
            pt_v = vt
            pb_v = vb

    _add_bay_cutaway([(float(xs_b[ix]), float(config.Y_MIN), float(Z_top_b[0, ix]), float(Z_bed_b[0, ix])) for ix in range(nx_b)])
    _add_bay_cutaway([(float(config.X_MAX), float(ys_b[iy]), float(Z_top_b[iy, -1]), float(Z_bed_b[iy, -1])) for iy in range(ny_b)])

    bay_water_obj = _finalize_bmesh_object(
        name="Havza_Akdeniz_Su",
        bm=bm_w,
        col=col,
        materials=[mat_surf, mat_cut],
        cast_shadow=False,
    )

    # --- 2. KKTC Subsea Suspended Water Pipeline (`KKTC_Su_Hatti`) ---
    kktc = config.get_kktc_pipeline_curve(n_pts=64)
    raw_pts = [tuple(float(c) for c in p) for p in kktc["points"]]

    # Extend cleanly from shore approach (+6.40, -5.45) onto dry KKTC Geçitköy basin (+7.20, -6.22)
    p_last = Vector(raw_pts[-1])
    p_gec = Vector((7.20, -6.22, config.havza_terrain_height_at(7.20, -6.22) + 0.06))
    ext_pts: List[Tuple[float, float, float]] = list(raw_pts)
    for k in range(1, 9):
        t = k / 8.0
        px = p_last.x + (p_gec.x - p_last.x) * t
        py = p_last.y + (p_gec.y - p_last.y) * t
        zg = config.havza_terrain_height_at(px, py)
        pz = max(p_last.z + (p_gec.z - p_last.z) * t, zg + 0.05)
        ext_pts.append((px, py, pz))

    bm_k = bmesh.new()

    # Main 250 m mid-water suspended steel/HDPE pipeline (slot 0: Mat_KKTC_Pipeline)
    _bm_add_swept_tube(bm_k, ext_pts, radius=0.072, segments=16, mat_idx=0, cap_ends=True)

    # Glowing cyan top stripe / sensor conduit running right along pipeline crown (slot 2: Mat_KKTC_Flow)
    glow_pts = [(p[0], p[1], p[2] + 0.058) for p in ext_pts]
    _bm_add_swept_tube(bm_k, glow_pts, radius=0.022, segments=8, mat_idx=2, cap_ends=True)

    # Seabed Gravity Concrete Anchors, Twin Taut V-Tether Cables & Mid-Water Buoyancy Floats
    for teth in kktc["tethers"]:
        tx, ty, tz_top = [float(v) for v in teth["top"]]
        bx, by, bz_bot = [float(v) for v in teth["bottom"]]
        # Grounded seabed concrete gravity anchor block (embedded into seabed!)
        _bm_add_box(bm_k, (bx, by, bz_bot - 0.02), (0.24, 0.24, 0.16), mat_idx=3)
        # Twin angled steel tension tethers anchoring buoyant pipeline against upward lift!
        _bm_add_segment_tube(bm_k, (bx - 0.07, by - 0.05, bz_bot + 0.04), (tx, ty, tz_top - 0.05), 0.016, 8, mat_idx=1)
        _bm_add_segment_tube(bm_k, (bx + 0.07, by + 0.05, bz_bot + 0.04), (tx, ty, tz_top - 0.05), 0.016, 8, mat_idx=1)
        # Steel pipe collar + yellow/amber mid-water buoyancy float sphere above pipe!
        _bm_add_cylinder(bm_k, (tx, ty, tz_top), 0.102, 0.102, 0.09, 12, mat_idx=1)
        _bm_add_cylinder(bm_k, (tx, ty, tz_top + 0.125), 0.085, 0.085, 0.11, 12, mat_idx=4)

    # Anatolian Alaköprü Intake Headworks & Dam Station at (-2.50, -2.55)
    ax, ay, az = [float(v) for v in kktc["intake_alakopru"]]
    _bm_add_box(bm_k, (ax - 0.10, ay + 0.12, az - 0.10), (0.58, 0.44, 0.34), mat_idx=3)  # Concrete foundation
    _bm_add_box(bm_k, (ax - 0.10, ay + 0.12, az + 0.18), (0.46, 0.34, 0.24), mat_idx=3)  # Intake pump house
    _bm_add_box(bm_k, (ax - 0.10, ay + 0.12, az + 0.32), (0.50, 0.38, 0.04), mat_idx=0)  # Slate steel roof
    # Small azure Alaköprü intake forebay basin
    _bm_add_cylinder(bm_k, (ax - 0.46, ay + 0.24, az + 0.02), 0.28, 0.28, 0.16, 16, mat_idx=3)
    _bm_add_cylinder(bm_k, (ax - 0.46, ay + 0.24, az + 0.105), 0.24, 0.24, 0.02, 16, mat_idx=5)

    # KKTC Geçitköy Receiving Reservoir & Concrete Dam Ring grounded on KKTC Peninsula (+7.25, -6.25)
    gx, gy = 7.25, -6.25
    gz = config.havza_terrain_height_at(gx, gy)
    _bm_add_cylinder(bm_k, (gx, gy, gz - 0.06), 0.62, 0.56, 0.36, 20, mat_idx=3)  # Embedded concrete basin ring
    _bm_add_cylinder(bm_k, (gx, gy, gz + 0.125), 0.48, 0.48, 0.03, 20, mat_idx=5)  # Gleaming drinking water reservoir
    # Control valve house on Geçitköy rim
    _bm_add_box(bm_k, (gx - 0.48, gy + 0.28, gz + 0.12), (0.26, 0.22, 0.22), mat_idx=3)
    _bm_add_box(bm_k, (gx - 0.48, gy + 0.28, gz + 0.24), (0.28, 0.24, 0.035), mat_idx=0)

    kktc_obj = _finalize_bmesh_object(
        name="KKTC_Su_Hatti",
        bm=bm_k,
        col=col,
        materials=[mat_pipe, mat_teth, mat_flow, mat_conc, mat_buoy, mat_res],
        cast_shadow=True,
    )

    # --- 3. Animated Glowing Cyan Flow Pulse Markers traveling Mainland -> KKTC across F121–240 ---
    # Precompute cumulative arc-length along ext_pts for constant-speed flow pulses
    pts_arr = np.asarray(ext_pts, dtype=np.float64)
    seg_lens = np.linalg.norm(np.diff(pts_arr, axis=0), axis=1)
    cum_s = np.concatenate(([0.0], np.cumsum(seg_lens)))
    total_s = float(cum_s[-1])

    def _sample_pipe(u: float) -> Tuple[Vector, Euler]:
        s = float(np.clip(u, 0.0, 1.0)) * total_s
        idx = int(np.searchsorted(cum_s, s, side="right")) - 1
        idx = max(0, min(len(ext_pts) - 2, idx))
        ds = max(cum_s[idx + 1] - cum_s[idx], 1e-6)
        a = (s - cum_s[idx]) / ds
        p0 = Vector(ext_pts[idx])
        p1 = Vector(ext_pts[idx + 1])
        pos = p0.lerp(p1, a)
        tang = (p1 - p0).normalized()
        rot = tang.to_track_quat("Z", "Y").to_euler("XYZ")
        return pos, rot

    flow_markers: List[bpy.types.Object] = []
    n_pulses = 8
    sample_frames = list(range(config.MODE_SWITCH_FRAME + 1, config.FRAME_END + 1, 6))
    if sample_frames[-1] != config.FRAME_END:
        sample_frames.append(config.FRAME_END)

    for m_idx in range(n_pulses):
        bm_f = bmesh.new()
        # Sleek glowing cyan chevron ring around the steel pipeline
        _bm_add_cylinder(bm_f, (0.0, 0.0, 0.0), 0.125, 0.095, 0.18, 12, mat_idx=0)
        pulse_obj = _finalize_bmesh_object(
            name=f"KKTC_Akis_Halkasi_{m_idx}",
            bm=bm_f,
            col=col,
            materials=[mat_flow],
            cast_shadow=False,
        )
        pulse_obj.rotation_mode = "XYZ"

        # Animate continuous flow along pipeline (2 full cycles over 120 frames, wrapping cleanly)
        phase = m_idx / float(n_pulses)
        for f in sample_frames:
            t_norm = (f - (config.MODE_SWITCH_FRAME + 1)) / 119.0
            # Keep each marker advancing smoothly along its assigned sub-segment (no wrap teleport!)
            u = (phase * 0.85 + 0.15 * t_norm) % 0.96
            pos, rot = _sample_pipe(u)
            pulse_obj.location = pos
            pulse_obj.rotation_euler = rot
            pulse_obj.keyframe_insert(data_path="location", frame=f)
            pulse_obj.keyframe_insert(data_path="rotation_euler", frame=f)

        _set_fcurve_interp(pulse_obj.animation_data, interpolation="LINEAR", data_path_filter="location")
        _set_fcurve_interp(pulse_obj.animation_data, interpolation="LINEAR", data_path_filter="rotation_euler")
        flow_markers.append(pulse_obj)

    return {
        "bay_water": bay_water_obj,
        "kktc_pipeline": kktc_obj,
        "flow_markers": flow_markers,
    }


# =============================================================================
# 7. 3D BASIN DISCHARGE & 4-PILLAR BALANCE PANEL (`Panel_Havza_Root`)
# =============================================================================

def _build_basin_discharge_panel(col: bpy.types.Collection) -> bpy.types.Object:
    """Build upper-right 3D Longitudinal Discharge & 4-Pillar COĞ.11.3.2 Balance Panel (F121–240)."""
    tf = get_panel_transform()
    W = float(tf["width"])    # 8.4 BU (local X in [-4.20, +4.20])
    H = float(tf["height"])   # 5.2 BU (local Z in [-2.60, +2.60])
    hw, hh = 0.5 * W, 0.5 * H

    root = bpy.data.objects.new(config.OBJ_PANEL_HAVZA, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.35
    _link_to_collection(root, col)
    root.location = tuple(tf["location"])
    root.rotation_euler = (0.0, 0.0, float(tf["rot_z_rad"]))
    root.visible_shadow = False
    _set_mode2_visibility(root)

    # Materials (locked with @overlay #90)
    mat_back = _get_mat("panel_backing", (0.04, 0.07, 0.11, 1.0), emission=0.25)
    mat_border = _get_mat("panel_border", (0.28, 0.44, 0.62, 1.0), emission=0.45)
    mat_grid = _get_mat("panel_grid", (0.26, 0.36, 0.48, 1.0), emission=0.40)
    mat_text = _get_mat("panel_text", config.COLORS_LINEAR["label_text"], emission=1.15)
    mat_flow = _get_mat("panel_curve_flow", config.COLORS_LINEAR["kktc_cyan"], emission=1.25)
    mat_warn = _get_mat("panel_warn_red", config.COLORS_LINEAR["border_red"], emission=1.20)
    mat_eco = _get_mat("panel_pillar_eco", config.COLORS_LINEAR["pillar_eco"], emission=1.05)
    mat_env = _get_mat("panel_pillar_env", config.COLORS_LINEAR["pillar_env"], emission=1.05)
    mat_pol = _get_mat("panel_pillar_pol", config.COLORS_LINEAR["pillar_pol"], emission=1.05)
    mat_soc = _get_mat("panel_pillar_soc", config.COLORS_LINEAR["pillar_soc"], emission=1.05)
    mat_water = _get_mat("panel_water", (0.05, 0.24, 0.40, 1.0), emission=0.42)

    # Exact S3 (F150) & S4 (F220) hydro-political data from config.py
    sc_s3 = config.basin_scenario_at_frame(150)
    sc_s4 = config.basin_scenario_at_frame(220)
    wb_s3 = config.evaluate_water_balance(
        dam_pct=float(sc_s3["dam_pct"]),
        irrig_pct=float(sc_s3["irrig_pct"]),
        drip_mode=bool(sc_s3["drip_mode"]),
        climate_pct=float(sc_s3["climate_pct"]),
        kktc_active=True,
    )
    wb_s4 = config.evaluate_water_balance(
        dam_pct=float(sc_s4["dam_pct"]),
        irrig_pct=float(sc_s4["irrig_pct"]),
        drip_mode=bool(sc_s4["drip_mode"]),
        climate_pct=float(sc_s4["climate_pct"]),
        kktc_active=True,
    )

    # Distinct front-to-back local Y planes (strictly zero Z-fighting)
    Y_AREA = -0.016
    Y_TRACK = -0.022
    Y_GRID = -0.028
    Y_WARN = -0.036
    Y_CURVE = -0.044
    Y_TEXT = -0.056

    # Top discharge chart plot bounds: X in [-2.95, +3.85], Z in [+0.28, +2.02]
    px0, px1 = -2.95, +3.85
    pz0, pz1 = +0.28, +2.02
    q_min, q_max = 0.0, 560.0

    def map_qx(idx: int, n_pts: int) -> float:
        return px0 + (idx / float(max(n_pts - 1, 1))) * (px1 - px0)

    def map_qz(q_val: float) -> float:
        t = float(np.clip((q_val - q_min) / (q_max - q_min), 0.0, 1.0))
        return pz0 + t * (pz1 - pz0)

    # --- 1. Static Backing Board, Frame, Grid, Ecological Min Line & Bar Tracks ---
    bm = bmesh.new()
    _bm_add_box(bm, (0.0, 0.070, 0.0), (W, 0.14, H), mat_idx=0)
    bt = 0.085
    _bm_add_box(bm, (0.0, -0.010, hh - 0.5 * bt), (W + 0.02, 0.16, bt), mat_idx=1)
    _bm_add_box(bm, (0.0, -0.010, -hh + 0.5 * bt), (W + 0.02, 0.16, bt), mat_idx=1)
    _bm_add_box(bm, (-hw + 0.5 * bt, -0.010, 0.0), (bt, 0.16, H), mat_idx=1)
    _bm_add_box(bm, (+hw - 0.5 * bt, -0.010, 0.0), (bt, 0.16, H), mat_idx=1)

    # Discharge gridlines (0, 200, 400, 550 m3/s)
    for qg in (0.0, 200.0, 400.0, 550.0):
        zg = map_qz(qg)
        _bm_add_quad_strip_panel(bm, px0, px1, zg - 0.008, zg + 0.008, Y_GRID, mat_idx=2)

    # Vertical station guide lines (Yukarı, Baraj, Sulama, Sınır, Aşağı)
    for st_idx in (0, 3, 5, 7, 9):
        xg = map_qx(st_idx, 10)
        _bm_add_quad_strip_panel(bm, xg - 0.008, xg + 0.008, pz0, pz1, Y_GRID, mat_idx=2)

    # Dashed red Ecological Minimum Threshold line at Q = 150 m3/s (slot 4: mat_warn)
    z_ecol = map_qz(150.0)
    for k in range(18):
        if k % 2 == 0:
            dx0 = px0 + (k / 18.0) * (px1 - px0)
            dx1 = px0 + ((k + 0.72) / 18.0) * (px1 - px0)
            _bm_add_quad_strip_panel(bm, dx0, dx1, z_ecol - 0.014, z_ecol + 0.014, Y_WARN, mat_idx=4)

    # Divider line between Discharge Chart and 4-Pillar Balance Bars
    _bm_add_quad_strip_panel(bm, -3.92, +3.92, -0.20, -0.17, Y_GRID, mat_idx=1)

    # 4-Pillar Horizontal Progress Bar Background Tracks (2x2 clean grid: Eco/Env left, Pol/Soc right!)
    bar_specs = [
        # (name, x_bar0, x_bar1, z_center, s3_val, s4_val, mat_slot_anim)
        ("Ekonomik (HES & Tarım)", -3.80, -0.25, -0.78, float(wb_s3["economic_score"]), float(wb_s4["economic_score"]), 0),
        ("Çevresel (Sulak Alan)", -3.80, -0.25, -1.52, float(wb_s3["environmental_score"]), float(wb_s4["environmental_score"]), 1),
        ("Politik (Su Diplomasisi)", +0.25, +3.80, -0.78, float(wb_s3["political_score"]), float(wb_s4["political_score"]), 2),
        ("Sosyokültürel (KKTC)", +0.25, +3.80, -1.52, float(wb_s3["sociocultural_score"]), float(wb_s4["sociocultural_score"]), 3),
    ]
    bar_h = 0.24
    for _, bx0, bx1, bzc, _, _, _ in bar_specs:
        _bm_add_quad_strip_panel(bm, bx0, bx1, bzc - 0.5 * bar_h, bzc + 0.5 * bar_h, Y_TRACK, mat_idx=2)

    # Bottom status banner strip
    _bm_add_quad_strip_panel(bm, -3.95, +3.95, -2.42, -1.96, Y_TRACK, mat_idx=1)

    static_board = _finalize_bmesh_object(
        name="Panel_Havza_Board",
        bm=bm,
        col=col,
        materials=[mat_back, mat_border, mat_grid, mat_text, mat_warn],
        cast_shadow=False,
    )
    static_board.parent = root

    # --- 2. Animated Longitudinal Discharge Curve + Area Fill (`Panel_Havza_CurveAnim`) ---
    prof_s3 = wb_s3["discharge_profile"]
    prof_s4 = wb_s4["discharge_profile"]
    n_dp = len(prof_s3)

    def _discharge_curve_verts(prof: List[Dict[str, Any]]) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int]]:
        verts: List[Tuple[float, float, float]] = []
        faces: List[Tuple[int, ...]] = []
        mats: List[int] = []

        # (a) Shaded area fill beneath discharge curve (slot 0: mat_water)
        base_a = len(verts)
        for i, pt in enumerate(prof):
            px = map_qx(i, n_dp)
            pz = map_qz(float(pt["q"]))
            verts.append((px, Y_AREA, pz0))
            verts.append((px, Y_AREA, pz))
        for i in range(n_dp - 1):
            i0 = base_a + 2 * i
            i1 = base_a + 2 * (i + 1)
            faces.append((i0, i1, i1 + 1, i0 + 1))
            mats.append(0)

        # (b) Bold glowing cyan discharge curve ribbon (slot 1: mat_flow)
        base_c = len(verts)
        thick = 0.044
        for i, pt in enumerate(prof):
            px = map_qx(i, n_dp)
            pz = map_qz(float(pt["q"]))
            verts.append((px, Y_CURVE, pz - thick))
            verts.append((px, Y_CURVE, pz + thick))
        for i in range(n_dp - 1):
            i0 = base_c + 2 * i
            i1 = base_c + 2 * (i + 1)
            faces.append((i0, i1, i1 + 1, i0 + 1))
            mats.append(1)

        # (c) Highlight marker square at International Border (index 7, slot 2: mat_warn)
        b_dot = len(verts)
        bx = map_qx(7, n_dp)
        bz = map_qz(float(prof[7]["q"]))
        r_d = 0.085
        verts.extend([
            (bx - r_d, Y_CURVE - 0.004, bz - r_d),
            (bx + r_d, Y_CURVE - 0.004, bz - r_d),
            (bx + r_d, Y_CURVE - 0.004, bz + r_d),
            (bx - r_d, Y_CURVE - 0.004, bz + r_d),
        ])
        faces.append((b_dot, b_dot + 1, b_dot + 2, b_dot + 3))
        mats.append(2)

        return np.asarray(verts, dtype=np.float32), faces, mats

    vc_s3, faces_c, mats_c = _discharge_curve_verts(prof_s3)
    vc_s4, _, _ = _discharge_curve_verts(prof_s4)

    mesh_c = bpy.data.meshes.new("Panel_Havza_CurveAnim_Mesh")
    mesh_c.from_pydata(vc_s3.tolist(), [], faces_c)
    mesh_c.materials.append(mat_water)
    mesh_c.materials.append(mat_flow)
    mesh_c.materials.append(mat_warn)
    mesh_c.polygons.foreach_set("material_index", mats_c)
    mesh_c.polygons.foreach_set("use_smooth", [False] * len(faces_c))
    mesh_c.update()

    curve_obj = bpy.data.objects.new("Panel_Havza_CurveAnim", mesh_c)
    _link_to_collection(curve_obj, col)
    curve_obj.parent = root
    curve_obj.visible_shadow = False
    curve_obj.shape_key_add(name="Basis", from_mix=False)
    sk_c4 = curve_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_c4.data.foreach_set("co", vc_s4.ravel())
    _animate_s3_to_s4_shapekey(curve_obj, "SK_S4")
    _set_mode2_visibility(curve_obj)

    # --- 3. Animated 4-Pillar Balance Bars (`Panel_Havza_BarsAnim`) ---
    def _bars_verts(use_s4: bool) -> Tuple[np.ndarray, List[Tuple[int, ...]], List[int]]:
        verts: List[Tuple[float, float, float]] = []
        faces: List[Tuple[int, ...]] = []
        mats: List[int] = []
        for _, bx0, bx1, bzc, v3, v4, m_idx in bar_specs:
            val = v4 if use_s4 else v3
            frac = max(0.05, min(1.0, val / 100.0))
            x_end = bx0 + frac * (bx1 - bx0)
            b0 = len(verts)
            verts.extend([
                (bx0, Y_CURVE, bzc - 0.48 * bar_h),
                (x_end, Y_CURVE, bzc - 0.48 * bar_h),
                (x_end, Y_CURVE, bzc + 0.48 * bar_h),
                (bx0, Y_CURVE, bzc + 0.48 * bar_h),
            ])
            faces.append((b0, b0 + 1, b0 + 2, b0 + 3))
            mats.append(m_idx)
        return np.asarray(verts, dtype=np.float32), faces, mats

    vb_s3, faces_b, mats_b = _bars_verts(use_s4=False)
    vb_s4, _, _ = _bars_verts(use_s4=True)

    mesh_b = bpy.data.meshes.new("Panel_Havza_BarsAnim_Mesh")
    mesh_b.from_pydata(vb_s3.tolist(), [], faces_b)
    mesh_b.materials.append(mat_eco)
    mesh_b.materials.append(mat_env)
    mesh_b.materials.append(mat_pol)
    mesh_b.materials.append(mat_soc)
    mesh_b.polygons.foreach_set("material_index", mats_b)
    mesh_b.polygons.foreach_set("use_smooth", [False] * len(faces_b))
    mesh_b.update()

    bars_obj = bpy.data.objects.new("Panel_Havza_BarsAnim", mesh_b)
    _link_to_collection(bars_obj, col)
    bars_obj.parent = root
    bars_obj.visible_shadow = False
    bars_obj.shape_key_add(name="Basis", from_mix=False)
    sk_b4 = bars_obj.shape_key_add(name="SK_S4", from_mix=False)
    sk_b4.data.foreach_set("co", vb_s4.ravel())
    _animate_s3_to_s4_shapekey(bars_obj, "SK_S4")
    _set_mode2_visibility(bars_obj)

    # --- 4. Verified Unicode Turkish Typography on Havza Panel (`segoeuib.ttf`, ZERO `Bfont`) ---
    # Chart Header & Y-axis discharge ticks
    _create_panel_text(
        "Panel_Havza_Title_Debi",
        "Boyuna Havza Debi Profili (m³/s)",
        (-3.82, +2.26),
        Y_TEXT,
        0.19,
        mat_flow,
        root,
        col,
        align_x="LEFT",
    )
    _create_panel_text(
        "Panel_Havza_EcolMin",
        "Ekolojik Min. (150)",
        (px1, z_ecol + 0.14),
        Y_TEXT,
        0.155,
        mat_warn,
        root,
        col,
        align_x="RIGHT",
    )
    for lbl, qg in (("550", 550.0), ("400", 400.0), ("200", 200.0), ("0", 0.0)):
        _create_panel_text(
            f"Panel_Havza_YTick_{lbl}",
            lbl,
            (px0 - 0.14, map_qz(qg)),
            Y_TEXT,
            0.175,
            mat_text,
            root,
            col,
            align_x="RIGHT",
        )

    # 5 longitudinal X-axis stations cleanly spaced below discharge chart
    for st_lbl, st_idx, st_align in (
        ("Yukarı Çığır", 0, "LEFT"),
        ("Baraj", 3, "CENTER"),
        ("Sulama", 5, "CENTER"),
        ("Sınır", 7, "CENTER"),
        ("Aşağı Çığır", 9, "RIGHT"),
    ):
        ax_m = mat_warn if st_idx == 7 else mat_text
        _create_panel_text(
            f"Panel_Havza_XSt_{st_idx}",
            st_lbl,
            (map_qx(st_idx, 10), +0.04),
            Y_TEXT,
            0.165,
            ax_m,
            root,
            col,
            align_x=st_align,
        )

    # 4-Pillar Labels & Dynamic S3 vs S4 Numeric Percentages
    pillar_mats = [mat_eco, mat_env, mat_pol, mat_soc]
    for p_idx, (p_lbl, bx0, bx1, bzc, v3, v4, _) in enumerate(bar_specs):
        _create_panel_text(
            f"Panel_Havza_PillarLbl_{p_idx}",
            p_lbl,
            (bx0, bzc + 0.25),
            Y_TEXT,
            0.165,
            pillar_mats[p_idx],
            root,
            col,
            align_x="LEFT",
        )
        _create_panel_text(
            f"Panel_Havza_PillarValS3_{p_idx}",
            f"%{v3:.0f}",
            (bx1, bzc + 0.25),
            Y_TEXT,
            0.17,
            mat_warn if v3 < 45.0 else mat_text,
            root,
            col,
            align_x="RIGHT",
            mode2_window=(config.MODE_SWITCH_FRAME + 1, 180),
        )
        _create_panel_text(
            f"Panel_Havza_PillarValS4_{p_idx}",
            f"%{v4:.0f}",
            (bx1, bzc + 0.25),
            Y_TEXT,
            0.17,
            mat_env,
            root,
            col,
            align_x="RIGHT",
            mode2_window=(181, config.FRAME_END),
        )

    # Switching Bottom Status Banner (S3 Crisis F121..180 vs S4 Sustainable F181..240)
    _create_panel_text(
        "Panel_Havza_Status_S3",
        f"S3 · Salma Sulama (%45 Kayıp) · Sınır Debi: {wb_s3['border_discharge_m3s']:.0f} m³/s · Yüksek Gerilim",
        (0.0, -2.19),
        Y_TEXT,
        0.175,
        mat_warn,
        root,
        col,
        align_x="CENTER",
        mode2_window=(config.MODE_SWITCH_FRAME + 1, 180),
    )
    _create_panel_text(
        "Panel_Havza_Status_S4",
        f"S4 · Damla Sulama (%10 Kayıp) · Sınır Debi: {wb_s4['border_discharge_m3s']:.0f} m³/s · İş Birliği",
        (0.0, -2.19),
        Y_TEXT,
        0.175,
        mat_env,
        root,
        col,
        align_x="CENTER",
        mode2_window=(181, config.FRAME_END),
    )

    return root


# =============================================================================
# 8. PUBLIC ENTRY POINT
# =============================================================================

def build_basin_structures(collection: Optional[bpy.types.Collection] = None) -> Dict[str, Any]:
    """Build all Mode 2 Transboundary Basin, Dam/HES, Irrigation, Border, KKTC & Panel geometry (F121–240)."""
    t0 = time.perf_counter()
    col = collection or _get_or_create_collection(config.COL_HAVZA_YAPI)
    _clear_collection(col)

    dam_res = _build_dam_hes_and_reservoir(col)
    riv_wet = _build_transboundary_river_and_wetland(col)
    border = _build_international_border(col)
    kktc = _build_bay_water_and_kktc_pipeline(col)
    panel_root = _build_basin_discharge_panel(col)

    dt = time.perf_counter() - t0
    print(
        f"[basin_structures] Built {len(col.objects)} objects in '{col.name}' "
        f"(Mode 2 F121–240, S3 Crisis -> S4 Sustainable + KKTC 250 m Pipeline, Panel_Havza_Root ready) in {dt:.2f}s"
    )
    return {
        "collection": col,
        "dam": dam_res["dam"],
        "spillway": dam_res["spillway"],
        "reservoir": dam_res["reservoir"],
        "river": riv_wet["river"],
        "salma_irrigation": riv_wet["salma"],
        "damla_irrigation": riv_wet["damla"],
        "wetland_dry": riv_wet["wetland_dry"],
        "wetland": riv_wet["wetland"],
        "border": border["border"],
        "border_curtain": border["border_curtain"],
        "bay_water": kktc["bay_water"],
        "kktc_pipeline": kktc["kktc_pipeline"],
        "kktc_flow_markers": kktc["flow_markers"],
        "panel_root": panel_root,
        "panel_transform": get_panel_transform(),
    }


# Aliases supported by main.py
build_havza_structures = build_basin_structures
create_basin_structures = build_basin_structures
