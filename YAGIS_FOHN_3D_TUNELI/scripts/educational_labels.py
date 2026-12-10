"""
educational_labels.py — 3-Regime Turkish Unicode 3D Educational Callouts, Leader Lines,
Anchor Dots, Switching Profile Headers, and Stage Banners (Collection: COL_Labels).

Project: YAGIS_FOHN_3D_TUNELI (9. Sınıf Coğrafya · 3. Ünite · COĞ.9.3.2).
Regime 1 (F1–120): Yamaç (Orografik) Yağışı & Föhn Rüzgârı
Regime 2 (F121–180): Cephe (Frontal) Yağışı
Regime 3 (F181–240): Yükselim (Konveksiyonel / Kırkikindi) Yağışı
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Matrix, Vector

import camera_lighting
import config


# =============================================================================
# COLLECTION, MATERIAL & BLENDER 5.3.1 SLOTTED ACTION HELPERS
# =============================================================================

def _get_or_create_collection(name: str, scene: bpy.types.Scene) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
    elif col.name not in scene.collection.children:
        try:
            scene.collection.children.link(col)
        except RuntimeError:
            pass
    return col


def _clear_collection_objects(col: bpy.types.Collection) -> None:
    objs = list(col.objects)
    for obj in objs:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)


def _link_exclusively(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for existing in list(obj.users_collection):
        if existing != col:
            existing.objects.unlink(obj)
    if obj.name not in col.objects:
        col.objects.link(obj)


def _disable_shadow_casting(obj: bpy.types.Object) -> None:
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False


def _get_or_create_fallback_material(
    mat_name: str,
    base_rgba: Tuple[float, float, float, float],
    roughness: float = 0.45,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(mat_name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(mat_name)
    if mat.node_tree is None:
        mat.use_nodes = True

    nt = mat.node_tree
    bsdf = None
    for node in nt.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is None:
        nt.nodes.clear()
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if bsdf.inputs.get("Base Color") is not None:
        bsdf.inputs["Base Color"].default_value = base_rgba
    if bsdf.inputs.get("Roughness") is not None:
        bsdf.inputs["Roughness"].default_value = roughness
    if bsdf.inputs.get("Specular IOR Level") is not None:
        bsdf.inputs["Specular IOR Level"].default_value = 0.20
    if emission_strength > 0.0:
        if bsdf.inputs.get("Emission Color") is not None:
            bsdf.inputs["Emission Color"].default_value = base_rgba
        if bsdf.inputs.get("Emission Strength") is not None:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _resolve_label_materials() -> Dict[str, bpy.types.Material]:
    return {
        "plate": _get_or_create_fallback_material(
            config.MAT_NAMES["label_plate"],
            config.hex_to_linear_rgba("#15202B"),
            roughness=0.52,
            emission_strength=0.06,
        ),
        "text": _get_or_create_fallback_material(
            config.MAT_NAMES["label_text"],
            config.hex_to_linear_rgba("#F8FAFC"),
            roughness=0.25,
            emission_strength=1.00,
        ),
        "leader": _get_or_create_fallback_material(
            config.MAT_NAMES["label_leader"],
            config.hex_to_linear_rgba("#1B2836"),
            roughness=0.45,
            emission_strength=0.10,
        ),
        "anchor": _get_or_create_fallback_material(
            config.MAT_NAMES["label_anchor"],
            config.hex_to_linear_rgba("#E66122"),
            roughness=0.32,
            emission_strength=0.45,
        ),
    }


def _load_turkish_font(bold: bool = True) -> Optional[bpy.types.VectorFont]:
    font_path = config.resolve_turkish_font(bold=bold)
    if not font_path:
        return None
    try:
        return bpy.data.fonts.load(font_path, check_existing=True)
    except Exception:
        return None


def _get_fcurves_safe(anim_data: Optional[bpy.types.AnimData]) -> List[Any]:
    if anim_data is None or anim_data.action is None:
        return []
    try:
        from bpy_extras import anim_utils

        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None and hasattr(cb, "fcurves"):
            return list(cb.fcurves)
    except Exception:
        pass
    if hasattr(anim_data.action, "fcurves"):
        return list(anim_data.action.fcurves)
    return []


def _apply_fcurve_interpolation(
    obj: bpy.types.Object,
    path_interp_map: Dict[str, str],
) -> None:
    for fc in _get_fcurves_safe(obj.animation_data):
        interp = path_interp_map.get(fc.data_path)
        if interp is None:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
        fc.update()


def _animate_visibility_flags(
    obj: bpy.types.Object,
    f_start: int,
    f_end: int,
) -> None:
    """Keyframe CONSTANT hide_viewport/hide_render flags directly on object & every child."""
    stays_to_end = f_end >= config.FRAME_END

    if f_start > config.FRAME_START:
        obj.hide_viewport = True
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_viewport", frame=config.FRAME_START)
        obj.keyframe_insert(data_path="hide_render", frame=config.FRAME_START)
        obj.keyframe_insert(data_path="hide_viewport", frame=f_start - 1)
        obj.keyframe_insert(data_path="hide_render", frame=f_start - 1)

    obj.hide_viewport = False
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_viewport", frame=f_start)
    obj.keyframe_insert(data_path="hide_render", frame=f_start)

    if not stays_to_end:
        obj.hide_viewport = True
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_viewport", frame=f_end + 1)
        obj.keyframe_insert(data_path="hide_render", frame=f_end + 1)

    _apply_fcurve_interpolation(
        obj,
        {
            "hide_viewport": "CONSTANT",
            "hide_render": "CONSTANT",
        },
    )


def _animate_stage_visibility(
    obj: bpy.types.Object,
    f_start: int,
    f_end: int,
    fade_frames: int = 6,
    target_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    child_objs: Tuple[bpy.types.Object, ...] = (),
) -> None:
    """Keyframe smooth Bezier scale-in/out + explicit CONSTANT child visibility flags."""
    tiny = (0.0001, 0.0001, 0.0001)
    sx, sy, sz = target_scale

    fade_in_end = min(f_start + fade_frames, f_end)
    fade_out_start = max(f_end - fade_frames, fade_in_end)
    stays_to_end = f_end >= config.FRAME_END

    _animate_visibility_flags(obj, f_start, f_end)
    for child in child_objs:
        _animate_visibility_flags(child, f_start, f_end)

    obj.scale = tiny
    obj.keyframe_insert(data_path="scale", frame=f_start)

    obj.scale = (sx, sy, sz)
    obj.keyframe_insert(data_path="scale", frame=fade_in_end)

    if stays_to_end:
        obj.scale = (sx, sy, sz)
        obj.keyframe_insert(data_path="scale", frame=config.FRAME_END)
    else:
        obj.scale = (sx, sy, sz)
        obj.keyframe_insert(data_path="scale", frame=fade_out_start)

        obj.scale = tiny
        obj.keyframe_insert(data_path="scale", frame=f_end)

    _apply_fcurve_interpolation(obj, {"scale": "BEZIER"})


# =============================================================================
# GEOMETRY BUILDERS (ROUNDED PLATE, TEXT, LEADER CURVE, ANCHOR DOT)
# =============================================================================

def _create_rounded_plate_mesh(
    name: str,
    width: float,
    height: float,
    thickness: float = 0.055,
    corner_radius: float = 0.16,
    corner_segs: int = 6,
    bevel_size: float = 0.018,
) -> bpy.types.Mesh:
    r = max(0.02, min(corner_radius, width * 0.42, height * 0.42))
    hw = width * 0.5
    hh = height * 0.5

    corners = [
        (hw - r, hh - r, 0.0, math.pi * 0.5),
        (-hw + r, hh - r, math.pi * 0.5, math.pi),
        (-hw + r, -hh + r, math.pi, math.pi * 1.5),
        (hw - r, -hh + r, math.pi * 1.5, math.pi * 2.0),
    ]
    pts_2d: List[Tuple[float, float]] = []
    for cx, cy, a0, a1 in corners:
        for i in range(corner_segs + 1):
            ang = a0 + (a1 - a0) * (i / float(corner_segs))
            pts_2d.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

    clean_pts: List[Tuple[float, float]] = []
    for p in pts_2d:
        if not clean_pts or math.hypot(p[0] - clean_pts[-1][0], p[1] - clean_pts[-1][1]) > 1e-5:
            clean_pts.append(p)
    if len(clean_pts) > 2 and math.hypot(clean_pts[0][0] - clean_pts[-1][0], clean_pts[0][1] - clean_pts[-1][1]) < 1e-5:
        clean_pts.pop()

    n = len(clean_pts)
    bm = bmesh.new()
    b_in = min(bevel_size, r * 0.45, thickness * 0.40)

    front_verts = []
    mid_verts = []
    back_verts = []
    for x, y in clean_pts:
        ix = max(-hw + r, min(hw - r, x))
        iy = max(-hh + r, min(hh - r, y))
        dx, dy = x - ix, y - iy
        dl = math.hypot(dx, dy)
        if dl > 1e-6:
            fx = x - (dx / dl) * b_in
            fy = y - (dy / dl) * b_in
        else:
            sx = 1.0 if x >= 0 else -1.0
            sy = 1.0 if y >= 0 else -1.0
            fx = x - (sx * b_in if abs(x) > hw - 1e-3 else 0.0)
            fy = y - (sy * b_in if abs(y) > hh - 1e-3 else 0.0)
        front_verts.append(bm.verts.new((fx, fy, 0.0)))
        mid_verts.append(bm.verts.new((x, y, -b_in)))
        back_verts.append(bm.verts.new((x, y, -thickness)))

    bm.verts.ensure_lookup_table()
    bm.faces.new(front_verts)
    bm.faces.new(list(reversed(back_verts)))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([front_verts[i], mid_verts[i], mid_verts[j], front_verts[j]])
        bm.faces.new([mid_verts[i], back_verts[i], back_verts[j], mid_verts[j]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()
    return mesh


def _create_text_object(
    name: str,
    text: str,
    font: Optional[bpy.types.VectorFont],
    size: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    align_x: str = "CENTER",
    extrude: float = 0.010,
) -> Tuple[bpy.types.Object, float, float, float]:
    """Create crisp Turkish 3D FONT object and return (obj, meas_w, meas_h, local_cy)."""
    curve = bpy.data.curves.new(name=name, type="FONT")
    curve.body = text
    curve.size = float(size)
    curve.align_x = align_x
    curve.align_y = "CENTER"
    curve.extrude = float(extrude)
    curve.bevel_depth = 0.002
    curve.bevel_resolution = 1
    curve.resolution_u = 8
    curve.space_character = 1.02
    if font is not None:
        curve.font = font
    curve.materials.append(mat)

    obj = bpy.data.objects.new(name, curve)
    _link_exclusively(obj, col)
    _disable_shadow_casting(obj)

    bpy.context.view_layer.update()
    dims = obj.dimensions
    est_w = len(text) * size * 0.52
    est_h = size * 0.92
    meas_w = float(dims.x) if dims.x > size * 0.35 else est_w
    meas_h = float(dims.y) if dims.y > size * 0.25 else est_h
    bb = [Vector(c) for c in obj.bound_box]
    local_cy = 0.5 * (min(v.y for v in bb) + max(v.y for v in bb)) if dims.y > 1e-4 else 0.0
    return obj, meas_w, meas_h, local_cy


def _create_anchor_sphere(
    name: str,
    location: Vector,
    radius: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=radius)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location.copy()
    _link_exclusively(obj, col)
    _disable_shadow_casting(obj)
    return obj


def _create_leader_line(
    name: str,
    anchor_world: Vector,
    attach_world: Vector,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    bevel_radius: float = 0.034,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name=name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 4
    curve.bevel_depth = float(bevel_radius)
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    curve.materials.append(mat)

    spline = curve.splines.new(type="POLY")
    spline.points.add(1)

    delta = attach_world - anchor_world
    spline.points[0].co = (0.0, 0.0, 0.0, 1.0)
    spline.points[1].co = (delta.x, delta.y, delta.z, 1.0)

    obj = bpy.data.objects.new(name, curve)
    obj.location = anchor_world.copy()
    _link_exclusively(obj, col)
    _disable_shadow_casting(obj)
    return obj


def _create_billboard_callout(
    slug: str,
    text: str,
    anchor_world: Vector,
    card_nx: float,
    card_ny: float,
    card_depth: float,
    attach_side: str,
    cam_main: bpy.types.Object,
    font: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    f_start: int,
    f_end: int,
    font_size: float = 0.64,
) -> Dict[str, bpy.types.Object]:
    """Create camera-parallel 3D callout: CardRoot + Plate + Text + Leader + Anchor."""
    cam_rot_euler = cam_main.matrix_world.to_euler("XYZ")
    card_pos = camera_lighting.ndc_to_world(cam_main, card_nx, card_ny, card_depth)

    root_obj = bpy.data.objects.new(f"Label_Root_{slug}", None)
    root_obj.empty_display_type = "PLAIN_AXES"
    root_obj.empty_display_size = 0.25
    root_obj.location = card_pos
    root_obj.rotation_mode = "XYZ"
    root_obj.rotation_euler = cam_rot_euler
    _link_exclusively(root_obj, col)

    text_obj, tw, th, t_cy = _create_text_object(
        name=f"Label_Text_{slug}",
        text=text,
        font=font,
        size=font_size,
        mat=mats["text"],
        col=col,
        align_x="CENTER",
        extrude=0.010,
    )

    pad_x = 0.88
    pad_y = 0.44
    plate_w = tw + pad_x
    plate_h = max(th + pad_y, font_size * 1.55)

    plate_mesh = _create_rounded_plate_mesh(
        name=f"Label_PlateMesh_{slug}",
        width=plate_w,
        height=plate_h,
        thickness=0.055,
        corner_radius=0.18,
    )
    plate_mesh.materials.append(mats["plate"])
    plate_obj = bpy.data.objects.new(f"Label_Plate_{slug}", plate_mesh)
    _link_exclusively(plate_obj, col)
    _disable_shadow_casting(plate_obj)

    plate_obj.parent = root_obj
    plate_obj.location = Vector((0.0, 0.0, 0.0))

    text_obj.parent = root_obj
    text_obj.location = Vector((0.0, -t_cy, 0.018))

    cam_rot_mat = cam_main.matrix_world.to_3x3()
    if attach_side == "bottom":
        local_attach = Vector((0.0, -plate_h * 0.5, -0.025))
    elif attach_side == "top":
        local_attach = Vector((0.0, plate_h * 0.5, -0.025))
    elif attach_side == "top_right":
        local_attach = Vector((plate_w * 0.30, plate_h * 0.5, -0.025))
    elif attach_side == "left":
        local_attach = Vector((-plate_w * 0.5, 0.0, -0.025))
    elif attach_side == "right":
        local_attach = Vector((plate_w * 0.5, 0.0, -0.025))
    elif attach_side == "bottom_right":
        local_attach = Vector((plate_w * 0.30, -plate_h * 0.5, -0.025))
    else:
        local_attach = Vector((0.0, -plate_h * 0.5, -0.025))

    attach_world = card_pos + (cam_rot_mat @ local_attach)

    anchor_lift = Vector((anchor_world.x, anchor_world.y, anchor_world.z + 0.08))
    anchor_obj = _create_anchor_sphere(
        name=f"Label_Anchor_{slug}",
        location=anchor_lift,
        radius=0.17,
        mat=mats["anchor"],
        col=col,
    )

    leader_obj = _create_leader_line(
        name=f"Label_Leader_{slug}",
        anchor_world=anchor_lift,
        attach_world=attach_world,
        mat=mats["leader"],
        col=col,
        bevel_radius=0.034,
    )

    _animate_stage_visibility(
        root_obj,
        f_start,
        f_end,
        fade_frames=6,
        child_objs=(plate_obj, text_obj),
    )
    _animate_stage_visibility(anchor_obj, f_start, f_end, fade_frames=6)
    _animate_stage_visibility(leader_obj, f_start, f_end, fade_frames=6)

    return {
        "root": root_obj,
        "plate": plate_obj,
        "text": text_obj,
        "leader": leader_obj,
        "anchor": anchor_obj,
    }


def _create_stage_title_badge(
    stage_idx: int,
    title_text: str,
    cam_main: bpy.types.Object,
    font: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    f_start: int,
    f_end: int,
) -> Dict[str, bpy.types.Object]:
    """Create top-left stage title banner aligned consistently to left margin X_left=-0.92."""
    font_size = 0.62
    badge_depth = 83.0
    left_ndc_x = -0.92
    center_ndc_y = 0.865

    slug = f"StageBadge_{stage_idx:02d}"
    text_obj, tw, th, t_cy = _create_text_object(
        name=f"Label_Text_{slug}",
        text=title_text,
        font=font,
        size=font_size,
        mat=mats["text"],
        col=col,
        align_x="CENTER",
        extrude=0.010,
    )

    accent_w = 0.17
    pad_left = 0.64
    pad_right = 0.58
    plate_w = tw + pad_left + pad_right
    plate_h = max(th + 0.44, font_size * 1.62)

    cam_data = cam_main.data
    tan_hx = (cam_data.sensor_width * 0.5) / float(cam_data.lens)
    half_w_ndc = (plate_w * 0.5) / (badge_depth * tan_hx)
    center_ndc_x = left_ndc_x + half_w_ndc

    badge_pos = camera_lighting.ndc_to_world(cam_main, center_ndc_x, center_ndc_y, badge_depth)
    cam_rot_euler = cam_main.matrix_world.to_euler("XYZ")

    root_obj = bpy.data.objects.new(f"Label_Root_{slug}", None)
    root_obj.empty_display_type = "PLAIN_AXES"
    root_obj.empty_display_size = 0.25
    root_obj.location = badge_pos
    root_obj.rotation_mode = "XYZ"
    root_obj.rotation_euler = cam_rot_euler
    _link_exclusively(root_obj, col)

    plate_mesh = _create_rounded_plate_mesh(
        name=f"Label_PlateMesh_{slug}",
        width=plate_w,
        height=plate_h,
        thickness=0.055,
        corner_radius=0.16,
    )
    plate_mesh.materials.append(mats["plate"])
    plate_obj = bpy.data.objects.new(f"Label_Plate_{slug}", plate_mesh)
    _link_exclusively(plate_obj, col)
    _disable_shadow_casting(plate_obj)
    plate_obj.parent = root_obj

    accent_mesh = _create_rounded_plate_mesh(
        name=f"Label_AccentMesh_{slug}",
        width=accent_w,
        height=plate_h * 0.66,
        thickness=0.025,
        corner_radius=0.05,
        bevel_size=0.008,
    )
    accent_mesh.materials.append(mats["anchor"])
    accent_obj = bpy.data.objects.new(f"Label_Accent_{slug}", accent_mesh)
    _link_exclusively(accent_obj, col)
    _disable_shadow_casting(accent_obj)
    accent_obj.parent = root_obj
    accent_obj.location = Vector((-plate_w * 0.5 + 0.25, 0.0, 0.015))

    text_obj.parent = root_obj
    text_obj.location = Vector((0.06, -t_cy, 0.018))

    _animate_stage_visibility(
        root_obj,
        f_start,
        f_end,
        fade_frames=5,
        child_objs=(plate_obj, accent_obj, text_obj),
    )

    return {
        "root": root_obj,
        "plate": plate_obj,
        "accent": accent_obj,
        "text": text_obj,
    }


def _create_panel_header(
    slug: str,
    header_text: str,
    f_start: int,
    f_end: int,
    font: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, bpy.types.Object]:
    """Create regime-switched upper-right profile plaque aligned atop the shared panel slot."""
    tf = camera_lighting._resolve_panel_transform(panel_root=panel_root)
    panel_loc = Vector(tf["location"])
    rot_z = float(tf.get("rot_z_rad", math.radians(tf.get("rot_z_deg", 25.4))))
    panel_h = float(tf.get("height", config.PANEL_DEFAULT_TRANSFORM["height"]))

    cos_z = math.cos(rot_z)
    sin_z = math.sin(rot_z)
    panel_right = Vector((cos_z, sin_z, 0.0)).normalized()
    panel_up = Vector((0.0, 0.0, 1.0))
    panel_front_normal = Vector((sin_z, -cos_z, 0.0)).normalized()

    font_size = 0.50
    text_obj, tw, th, t_cy = _create_text_object(
        name=f"Label_Text_{slug}",
        text=header_text,
        font=font,
        size=font_size,
        mat=mats["text"],
        col=col,
        align_x="CENTER",
        extrude=0.010,
    )

    plate_w = tw + 0.86
    plate_h = max(th + 0.38, font_size * 1.56)

    rot_mat = Matrix((
        (panel_right.x, panel_up.x, panel_front_normal.x),
        (panel_right.y, panel_up.y, panel_front_normal.y),
        (panel_right.z, panel_up.z, panel_front_normal.z),
    ))
    header_pos = panel_loc + panel_up * (panel_h * 0.5 + plate_h * 0.5 + 0.16) + panel_front_normal * 0.03

    root_obj = bpy.data.objects.new(f"Label_Root_{slug}", None)
    root_obj.empty_display_type = "PLAIN_AXES"
    root_obj.empty_display_size = 0.25
    root_obj.location = header_pos
    root_obj.rotation_mode = "XYZ"
    root_obj.rotation_euler = rot_mat.to_euler("XYZ")
    _link_exclusively(root_obj, col)

    plate_mesh = _create_rounded_plate_mesh(
        name=f"Label_PlateMesh_{slug}",
        width=plate_w,
        height=plate_h,
        thickness=0.055,
        corner_radius=0.16,
    )
    plate_mesh.materials.append(mats["plate"])
    plate_obj = bpy.data.objects.new(f"Label_Plate_{slug}", plate_mesh)
    _link_exclusively(plate_obj, col)
    _disable_shadow_casting(plate_obj)
    plate_obj.parent = root_obj

    text_obj.parent = root_obj
    text_obj.location = Vector((0.0, -t_cy, 0.018))

    root_obj.scale = (1.0, 1.0, 1.0)
    _animate_visibility_flags(root_obj, f_start, f_end)
    _animate_visibility_flags(plate_obj, f_start, f_end)
    _animate_visibility_flags(text_obj, f_start, f_end)

    return {
        "root": root_obj,
        "plate": plate_obj,
        "text": text_obj,
    }


def _oro_vec(x: float, y: float, dz: float = 0.15) -> Vector:
    return Vector((x, y, config.oro_terrain_height_at(x, y, config.DEFAULT_MOUNTAIN_HEIGHT_M) + dz))


def _pln_vec(x: float, y: float, dz: float = 0.15) -> Vector:
    return Vector((x, y, config.plain_terrain_height_at(x, y) + dz))


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def build_educational_labels(
    scene: Optional[bpy.types.Scene] = None,
    cam_main: Optional[bpy.types.Object] = None,
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, Any]:
    """Build all 16 stage-synchronized Turkish callouts, 4 banners & 3 switching panel headers."""
    if scene is None:
        scene = bpy.context.scene

    col = _get_or_create_collection(config.COL_LABELS, scene)
    _clear_collection_objects(col)

    if cam_main is None:
        cam_main = bpy.data.objects.get(config.OBJ_CAM_MAIN)
    if cam_main is None:
        studio = camera_lighting.build_studio(scene=scene, panel_root=panel_root)
        cam_main = studio["cam_main"]

    bpy.context.view_layer.update()

    font_bold = _load_turkish_font(bold=True)
    mats = _resolve_label_materials()

    p_oro = config.evaluate_orographic_physics(config.DEFAULT_MOUNTAIN_HEIGHT_M, 16.0, 85.0)
    z_lcl = float(p_oro["z_lcl_bu"])
    p_fr = config.evaluate_frontal_physics(4.0, 22.0, 82.0)
    p_cv = config.evaluate_convective_physics(34.0, 74.0)

    # Anchor S2 3D Sensor Probe label dynamically to live Hava_Probu object if present at F85
    probe_anchor = _oro_vec(5.4, -0.2, 0.85)
    probe_obj = bpy.data.objects.get("Hava_Probu")
    if probe_obj is not None:
        prev_frame = scene.frame_current
        scene.frame_set(config.CANONICAL_FRAMES[2])
        bpy.context.view_layer.update()
        loc = probe_obj.matrix_world.translation
        if config.X_MIN <= loc.x <= config.X_MAX and config.Y_MIN <= loc.y <= config.Y_MAX:
            probe_anchor = loc.copy()
        scene.frame_set(prev_frame)
        bpy.context.view_layer.update()

    # Exact 16-label zero-overlap, zero-crossing, positive-terrain-clearance layout:
    callout_specs: List[Tuple[str, str, int, Vector, float, float, float, str]] = [
        # Stage 1 (F1–55): Orographic Precipitation
        ("S1_Deniz_Nem", "Denizden Gelen Nemli Hava", 1, Vector((-8.2, -1.2, 0.55)), -0.69, -0.52, 74.0, "top_right"),
        ("S1_LCL", "Yoğunlaşma Seviyesi (LCL)", 1, Vector((-3.8, +0.2, max(z_lcl + 0.35, 1.05))), -0.69, 0.58, 83.0, "bottom_right"),
        ("S1_Yamac_Yagisi", "Yamaç (Orografik) Yağışı", 1, _oro_vec(-1.8, -0.6, 0.75), 0.68, -0.18, 80.0, "left"),
        ("S1_Nemli_Soguma", "Soğuma (−0,5 °C / 100 m)", 1, _oro_vec(-0.8, +0.8, 0.65), -0.02, 0.68, 83.0, "bottom"),

        # Stage 2 (F65–118): Föhn Wind, Snow Melt, Rain Shadow & 3D Probe
        ("S2_Kar_Erimesi", "Eriyen Kar Örtüsü", 2, _oro_vec(1.7, +1.8, 0.20), -0.68, 0.58, 83.0, "bottom_right"),
        ("S2_Fohn_Ruzgari", "Föhn Rüzgârı (+1,0 °C / 100 m)", 2, _oro_vec(3.2, +0.4, 0.70), -0.02, 0.68, 83.0, "bottom"),
        ("S2_Hava_Probu", "3B Sıcaklık & Nem Probu", 2, probe_anchor, 0.69, 0.06, 80.5, "left"),
        ("S2_Yagmur_Golgesi", "Yağmur Gölgesi (Kuru İç Vadi)", 2, _oro_vec(8.2, -0.4, 0.25), 0.67, -0.38, 78.5, "left"),

        # Stage 3 (F125–178): Frontal (Cephe) Precipitation
        ("S3_Soguk_Kama", "Soğuk Hava Kütlesi (Kama)", 3, _pln_vec(-5.0, -0.6, 0.85), -0.69, 0.56, 83.0, "bottom_right"),
        ("S3_Cephe_Bulut", "Cephe Yüzeyi & Bulut Kuşağı", 3, Vector((-0.8, +0.8, float(p_fr["cloud_top_bu"]) * 0.78)), -0.02, 0.68, 83.0, "bottom"),
        ("S3_Cephe_Yagisi", "Cephe (Frontal) Yağışı", 3, _pln_vec(-1.4, -1.2, 0.70), 0.69, -0.44, 77.5, "left"),
        ("S3_Sicak_Hava", "Yükselen Sıcak Nemli Hava", 3, _pln_vec(4.8, +0.2, 0.95), 0.68, 0.04, 80.5, "left"),

        # Stage 4 (F185–240): Convective (Yükselim / Kırkikindi) Precipitation
        ("S4_Isinan_Zemin", "Güneşle Isınan Zemin", 4, _pln_vec(-5.5, -1.2, 0.20), -0.71, -0.48, 74.5, "top_right"),
        ("S4_Cb_Bulutu", "Kümülonimbus (Cb) Örs Bulutu", 4, Vector((0.0, +0.4, float(p_cv["cloud_top_bu"]) * 0.92)), -0.04, 0.68, 83.0, "bottom"),
        ("S4_Termik_Yukselim", "Dikey Termik Yükselim", 4, _pln_vec(-2.0, +0.5, 1.05), -0.69, 0.56, 83.0, "bottom_right"),
        ("S4_Kirkikindi", "Yükselim (Kırkikindi) Yağışı", 4, _pln_vec(1.2, -0.6, 0.85), 0.68, -0.20, 79.0, "left"),
    ]

    created_callouts: Dict[str, Dict[str, bpy.types.Object]] = {}
    for slug, text, stage_num, anchor_vec, cnx, cny, cdepth, side in callout_specs:
        f_start, f_end = config.LABEL_WINDOWS[stage_num]
        created_callouts[slug] = _create_billboard_callout(
            slug=slug,
            text=text,
            anchor_world=anchor_vec,
            card_nx=cnx,
            card_ny=cny,
            card_depth=cdepth,
            attach_side=side,
            cam_main=cam_main,
            font=font_bold,
            mats=mats,
            col=col,
            f_start=f_start,
            f_end=f_end,
            font_size=0.64,
        )

    stage_titles = {
        1: "1. Aşama: Yamaç (Orografik) Yağışı",
        2: "2. Aşama: Föhn Rüzgârı & Kar Erimesi",
        3: "3. Aşama: Cephe (Frontal) Yağışı",
        4: "4. Aşama: Yükselim (Kırkikindi) Yağışı",
    }
    created_badges: Dict[int, Dict[str, bpy.types.Object]] = {}
    for stage_num, title_text in stage_titles.items():
        f_start, f_end = config.LABEL_WINDOWS[stage_num]
        created_badges[stage_num] = _create_stage_title_badge(
            stage_idx=stage_num,
            title_text=title_text,
            cam_main=cam_main,
            font=font_bold,
            mats=mats,
            col=col,
            f_start=f_start,
            f_end=f_end,
        )

    # 3 Switching upper-right profile headers synchronized cleanly at F120->121 and F180->181
    header_oro = _create_panel_header(
        slug="PanelHeader_Orografik",
        header_text="Adyabatik Sıcaklık & Föhn Profili",
        f_start=config.FRAME_START,
        f_end=config.REGIME_1_END,
        font=font_bold,
        mats=mats,
        col=col,
        panel_root=panel_root,
    )
    header_cephe = _create_panel_header(
        slug="PanelHeader_Cephe",
        header_text="Cephe Kesiti",
        f_start=config.REGIME_1_END + 1,
        f_end=config.REGIME_2_END,
        font=font_bold,
        mats=mats,
        col=col,
        panel_root=panel_root,
    )
    header_yukselim = _create_panel_header(
        slug="PanelHeader_Yukselim",
        header_text="Konveksiyonel Yükselim Profili",
        f_start=config.REGIME_2_END + 1,
        f_end=config.FRAME_END,
        font=font_bold,
        mats=mats,
        col=col,
        panel_root=panel_root,
    )

    return {
        "collection": col,
        "font_path": font_bold.filepath if font_bold is not None else None,
        "callouts": created_callouts,
        "stage_badges": created_badges,
        "panel_headers": {
            "orografik": header_oro,
            "cephe": header_cephe,
            "yukselim": header_yukselim,
        },
    }


if __name__ == "__main__":
    res = build_educational_labels()
    print(
        "[yagis_fohn educational_labels.py] Built",
        len(res["callouts"]),
        "callouts +",
        len(res["stage_badges"]),
        "stage badges + 3 regime panel headers | font:",
        res["font_path"],
    )
