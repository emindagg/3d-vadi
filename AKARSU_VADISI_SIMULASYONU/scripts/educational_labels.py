"""
educational_labels.py — Turkish Unicode 3D Educational Callout System, Leader Lines,
Anchor Dots, Cross-Section Header, and Stage Title Badges (Collection: COL_Labels).

Features:
- Loads verified Windows Unicode TTF fonts (Segoe UI Bold / Arial Bold) via bpy.data.fonts.load()
  so all Turkish glyphs (ğ, ü, ş, ı, ö, ç, İ, Ş, Ğ, –, ') render crisply with zero tofu boxes.
- Exact camera-plane-parallel billboard plates for zero keystone distortion and razor-sharp text.
- Dark slate rounded-box backing plates (#1A222B) with crisp white typography (#F8FAFC),
  3D leader curves, and terracotta anchor dots (#E05A2B) anchored to exact config.py coordinates.
- Smooth 7-frame Bezier scale-in/out stage choreography using Blender 5.3.1 Slotted Action API.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import camera_lighting
import config


# =============================================================================
# COLLECTION, MATERIAL & BLENDER 5.3.1 ANIMATION HELPERS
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
    """Remove all objects in `col` cleanly without leaving orphan mesh/curve/font data."""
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
    """Prevent floating 3D UI labels and leaders from casting shadows onto the valley terrain."""
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False


def _get_or_create_fallback_material(
    mat_name: str,
    base_rgba: Tuple[float, float, float, float],
    roughness: float = 0.45,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Return existing material created by materials.py, or build a clean 5.3.1 fallback."""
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
            config.COLORS_LINEAR["label_plate"],
            roughness=0.55,
            emission_strength=0.08,
        ),
        "text": _get_or_create_fallback_material(
            config.MAT_NAMES["label_text"],
            config.COLORS_LINEAR["label_text"],
            roughness=0.25,
            emission_strength=0.95,
        ),
        "leader": _get_or_create_fallback_material(
            config.MAT_NAMES["label_leader"],
            config.COLORS_LINEAR["label_leader"],
            roughness=0.45,
            emission_strength=0.12,
        ),
        "anchor": _get_or_create_fallback_material(
            config.MAT_NAMES["label_anchor"],
            config.COLORS_LINEAR["label_anchor"],
            roughness=0.35,
            emission_strength=0.35,
        ),
    }


def _load_turkish_font(bold: bool = True) -> Optional[bpy.types.VectorFont]:
    """Load verified Windows Unicode TTF font supporting all Turkish diacritics."""
    font_path = config.resolve_turkish_font(bold=bold)
    if not font_path:
        return None
    try:
        return bpy.data.fonts.load(font_path, check_existing=True)
    except Exception:
        return None


def _get_fcurves_safe(anim_data: Optional[bpy.types.AnimData]) -> List[Any]:
    """Retrieve F-curves compatibly with Blender 5.3.1 Slotted Actions and Blender 4.x."""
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
    """Set F-curve keyframe interpolation and clamped Bezier handles via Blender 5.3.1 API."""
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
    """Keyframe CONSTANT hide_viewport/hide_render flags directly on an object.

    In Blender, parent hide flags do NOT cascade to children, so every renderable
    child (plate, text, accent) must receive its own visibility keyframes.
    """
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
    fade_frames: int = 7,
    target_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    child_objs: Tuple[bpy.types.Object, ...] = (),
) -> None:
    """Keyframe smooth 6-8 frame Bezier scale-in/out plus exact visibility on object & children."""
    tiny = (0.0001, 0.0001, 0.0001)
    sx, sy, sz = target_scale

    fade_in_end = min(f_start + fade_frames, f_end)
    fade_out_start = max(f_end - fade_frames, fade_in_end)
    stays_to_end = f_end >= config.FRAME_END

    # Visibility toggles on root AND every renderable child (CONSTANT interpolation)
    _animate_visibility_flags(obj, f_start, f_end)
    for child in child_objs:
        _animate_visibility_flags(child, f_start, f_end)

    # Smooth scale envelope (BEZIER with AUTO_CLAMPED handles -> zero overshoot)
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
    """Create a clean 3D rounded-rectangle backing plate in local XY (front face at Z=0)."""
    r = max(0.02, min(corner_radius, width * 0.42, height * 0.42))
    hw = width * 0.5
    hh = height * 0.5

    # Generate perimeter vertices CCW in XY plane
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

    # Deduplicate consecutive close points
    clean_pts: List[Tuple[float, float]] = []
    for p in pts_2d:
        if not clean_pts or math.hypot(p[0] - clean_pts[-1][0], p[1] - clean_pts[-1][1]) > 1e-5:
            clean_pts.append(p)
    if len(clean_pts) > 2 and math.hypot(clean_pts[0][0] - clean_pts[-1][0], clean_pts[0][1] - clean_pts[-1][1]) < 1e-5:
        clean_pts.pop()

    n = len(clean_pts)
    bm = bmesh.new()

    # Three Z rings: front face (z=0.0, inset by bevel_size), front shoulder (z=-bevel_size), back (z=-thickness)
    b_in = min(bevel_size, r * 0.45, thickness * 0.40)

    # Compute inward unit miter shift for subtle front chamfer
    front_verts = []
    mid_verts = []
    back_verts = []
    for x, y in clean_pts:
        # Radial shrink toward nearest interior box clamp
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

    # Front cap & back cap
    bm.faces.new(front_verts)
    bm.faces.new(list(reversed(back_verts)))

    # Chamfer ring & side wall ring
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([front_verts[i], mid_verts[i], mid_verts[j], front_verts[j]])
        bm.faces.new([mid_verts[i], back_verts[i], back_verts[j], mid_verts[j]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    # Keep flat crisp shading on front plate face (zero normal shading artifacts)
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
    """Create crisp 3D FONT object and return (obj, measured_width, measured_height, local_cy)."""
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

    # Evaluate exact text bounding box via depsgraph for snug plate sizing & ink centering
    bpy.context.view_layer.update()
    dims = obj.dimensions
    est_w = len(text) * size * 0.54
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
    """Create a sleek spherical anchor dot sitting cleanly on the landform surface."""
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
    bevel_radius: float = 0.032,
) -> bpy.types.Object:
    """Create a 3D leader curve rooted at `anchor_world` so scaling animates growth outward."""
    curve = bpy.data.curves.new(name=name, type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 4
    curve.bevel_depth = float(bevel_radius)
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    curve.materials.append(mat)

    spline = curve.splines.new(type="POLY")
    spline.points.add(1)  # 2 points total

    # Local coordinates relative to anchor_world so scale=0->1 grows smoothly from anchor to plate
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
    """Create complete billboarded 3D callout: CardRoot + Plate + Text + Leader + Anchor."""
    cam_rot_euler = cam_main.matrix_world.to_euler("XYZ")
    card_pos = camera_lighting.ndc_to_world(cam_main, card_nx, card_ny, card_depth)

    # 1) Root Empty aligned parallel to Cam_Main image plane (zero keystone distortion)
    root_obj = bpy.data.objects.new(f"Label_Root_{slug}", None)
    root_obj.empty_display_type = "PLAIN_AXES"
    root_obj.empty_display_size = 0.25
    root_obj.location = card_pos
    root_obj.rotation_mode = "XYZ"
    root_obj.rotation_euler = cam_rot_euler
    _link_exclusively(root_obj, col)

    # 2) Crisp white Turkish text object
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

    pad_x = 0.86
    pad_y = 0.46
    plate_w = tw + pad_x
    plate_h = max(th + pad_y, font_size * 1.55)

    # 3) Rounded dark slate backing plate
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

    # Parent plate & text cleanly to root_obj (local +Z points toward Cam_Main)
    plate_obj.parent = root_obj
    plate_obj.location = Vector((0.0, 0.0, 0.0))

    text_obj.parent = root_obj
    text_obj.location = Vector((0.0, -t_cy, 0.018))

    # 4) Exact edge attachment point on backing plate border
    cam_rot_mat = cam_main.matrix_world.to_3x3()
    if attach_side == "bottom":
        local_attach = Vector((0.0, -plate_h * 0.5, -0.025))
    elif attach_side == "left":
        local_attach = Vector((-plate_w * 0.5, 0.0, -0.025))
    elif attach_side == "right":
        local_attach = Vector((plate_w * 0.5, 0.0, -0.025))
    elif attach_side == "bottom_right":
        local_attach = Vector((plate_w * 0.30, -plate_h * 0.5, -0.025))
    else:
        local_attach = Vector((0.0, -plate_h * 0.5, -0.025))

    attach_world = card_pos + (cam_rot_mat @ local_attach)

    # Lift anchor dot slightly above surface so it sits cleanly on top without half-clipping
    anchor_lift = Vector((anchor_world.x, anchor_world.y, anchor_world.z + 0.08))
    anchor_obj = _create_anchor_sphere(
        name=f"Label_Anchor_{slug}",
        location=anchor_lift,
        radius=0.16,
        mat=mats["anchor"],
        col=col,
    )

    leader_obj = _create_leader_line(
        name=f"Label_Leader_{slug}",
        anchor_world=anchor_lift,
        attach_world=attach_world,
        mat=mats["leader"],
        col=col,
        bevel_radius=0.032,
    )

    # 5) Smooth 7-frame stage visibility choreography (including explicit child hide flags)
    _animate_stage_visibility(
        root_obj,
        f_start,
        f_end,
        fade_frames=7,
        child_objs=(plate_obj, text_obj),
    )
    _animate_stage_visibility(anchor_obj, f_start, f_end, fade_frames=7)
    _animate_stage_visibility(leader_obj, f_start, f_end, fade_frames=7)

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
    """Create subtle top-left documentary stage title badge aligned along a fixed left margin."""
    font_size = 0.58
    badge_depth = 73.5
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

    accent_w = 0.16
    pad_left = 0.62
    pad_right = 0.56
    plate_w = tw + pad_left + pad_right
    plate_h = max(th + 0.44, font_size * 1.62)

    # Compute exact NDC center so left edge of every stage badge aligns cleanly at left_ndc_x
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

    # Subtle vertical terracotta accent bar on the left side of the stage badge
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
    accent_obj.location = Vector((-plate_w * 0.5 + 0.24, 0.0, 0.015))

    text_obj.parent = root_obj
    text_obj.location = Vector((0.06, -t_cy, 0.018))

    _animate_stage_visibility(
        root_obj,
        f_start,
        f_end,
        fade_frames=6,
        child_objs=(plate_obj, accent_obj, text_obj),
    )

    return {
        "root": root_obj,
        "plate": plate_obj,
        "accent": accent_obj,
        "text": text_obj,
    }


def _create_cross_section_header(
    font: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, bpy.types.Object]:
    """Create continuous (F1–240) 'A–A' Vadi Enine Kesiti' plaque aligned atop CrossSection_Panel.

    Aligned to the panel's own plane (+X right, +Z up, -Y outward front normal) so it reads
    cleanly both in Cam_Main (screen-level +28 deg) and head-on in orthographic Cam_CrossSection!
    """
    tf = camera_lighting._resolve_panel_transform(panel_root=panel_root)
    panel_loc = Vector(tf["location"])
    rot_z = float(tf.get("rot_z_rad", math.radians(tf.get("rot_z_deg", 28.0))))
    panel_h = float(tf.get("height", config.PANEL_DEFAULT_TRANSFORM["height"]))

    cos_z = math.cos(rot_z)
    sin_z = math.sin(rot_z)
    panel_right = Vector((cos_z, sin_z, 0.0)).normalized()
    panel_up = Vector((0.0, 0.0, 1.0))
    panel_front_normal = Vector((sin_z, -cos_z, 0.0)).normalized()

    header_text = "A–A' Vadi Enine Kesiti"
    font_size = 0.56
    slug = "CrossSection_Header"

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

    plate_w = tw + 0.88
    plate_h = max(th + 0.40, font_size * 1.56)

    # Local +X = panel_right, local +Y = panel_up, local +Z = panel_front_normal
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

    # Visible continuously Frames 1–240
    root_obj.hide_viewport = False
    root_obj.hide_render = False
    root_obj.scale = (1.0, 1.0, 1.0)

    return {
        "root": root_obj,
        "plate": plate_obj,
        "text": text_obj,
    }


# =============================================================================
# LANDFORM ANCHOR HELPER
# =============================================================================

def _surface_anchor(px: float, py: float, u: float) -> Vector:
    f = config.evaluate_terrain_field(np.array([px]), np.array([py]), u)
    return Vector((float(px), float(py), float(f["z_terrain"][0])))


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def build_educational_labels(
    scene: Optional[bpy.types.Scene] = None,
    cam_main: Optional[bpy.types.Object] = None,
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, Any]:
    """Build all stage-synchronized Turkish 3D educational labels in COL_Labels."""
    if scene is None:
        scene = bpy.context.scene

    col = _get_or_create_collection(config.COL_LABELS, scene)
    _clear_collection_objects(col)

    # Ensure Cam_Main exists for exact billboard alignment and NDC placement
    if cam_main is None:
        cam_main = bpy.data.objects.get(config.OBJ_CAM_MAIN)
    if cam_main is None:
        studio = camera_lighting.build_studio(scene=scene, panel_root=panel_root)
        cam_main = studio["cam_main"]

    bpy.context.view_layer.update()

    font_bold = _load_turkish_font(bold=True)
    mats = _resolve_label_materials()

    # Exact mathematical landform anchors from config.py for each canonical stage
    a1 = config.get_feature_anchors(config.STAGE_U[1])
    a2 = config.get_feature_anchors(config.STAGE_U[2])
    a3 = config.get_feature_anchors(config.STAGE_U[3])
    a4 = config.get_feature_anchors(config.STAGE_U[4])

    # Pure lush-green alluvial floodplain anchor in Stage 4 (FP=1.00, D=0.00, E=0.00)
    floodplain_pure_s4 = _surface_anchor(-5.0, -3.0, config.STAGE_U[4])

    # Stage 4 alluvial plug deposition anchor cleanly +0.35 BU east of Section_Line_AA (X=0.80)
    # (D=0.95, PLG=1.00, dry) so neither anchor nor right-side leader touches the red section line
    alluvium_plug_s4 = _surface_anchor(1.15, -0.65, config.STAGE_U[4])

    # Stage 4 oxbow water anchor squarely inside the detached horseshoe lake (1.33 BU west of A-A')
    cl4 = config.compute_centerline(config.STAGE_U[4])
    ox_idx = int(0.38 * len(cl4["oxbow_x"]))
    oxbow_clear_s4 = Vector((
        float(cl4["oxbow_x"][ox_idx]),
        float(cl4["oxbow_y"][ox_idx]),
        float(config.oxbow_water_z(config.STAGE_U[4])),
    ))

    # Stage 3 outer cut-bank anchor (E=1.00) cleanly west of both A-A' and central erosion arrow
    cl3 = config.compute_centerline(config.STAGE_U[3])
    hw3, _, _ = config.channel_params(config.STAGE_U[3])
    cb3_idx = int(np.argmin(np.abs(cl3["psi_p"] - (-0.10 * math.pi))))
    cb3_th = float(cl3["theta"][cb3_idx])
    cb3_nx, cb3_ny = -math.sin(cb3_th), math.cos(cb3_th)
    cut_bank_clear_s3 = _surface_anchor(
        float(cl3["x"][cb3_idx]) + hw3 * 1.08 * cb3_nx,
        float(cl3["y"][cb3_idx]) + hw3 * 1.08 * cb3_ny,
        config.STAGE_U[3],
    )

    # Pre-verified zero-overlap, zero-crossing, >+0.25 BU terrain-clearance callout table:
    # (slug, turkish_text, stage_num, anchor_vec, card_nx, card_ny, card_depth, attach_side)
    callout_specs: List[Tuple[str, str, int, Vector, float, float, float, str]] = [
        # Stage 1 (F1–52): V-profile valley & vertical incision
        ("S1_V_Vadi", "V Profilli Vadi", 1, Vector(a1["v_valley_wall"]), -0.68, 0.62, 73.5, "bottom_right"),
        ("S1_Derine_Asindirma", "Derine Aşındırma", 1, Vector(a1["vertical_incision"]), -0.05, 0.64, 73.5, "bottom"),

        # Stage 2 (F60–115): Lateral erosion & widening valley floor
        ("S2_Yana_Asindirma", "Yana Aşındırma", 2, Vector(a2["lateral_erosion"]), -0.10, 0.66, 73.5, "bottom"),
        ("S2_Genisleyen_Taban", "Genişleyen Vadi Tabanı", 2, Vector(a2["widening_floor"]), 0.71, -0.06, 72.0, "left"),

        # Stage 3 (F125–180): Meander, outer cut bank erosion & inner point bar deposition
        ("S3_Menderes", "Menderes", 3, Vector(a3["meander_bend"]), -0.74, 0.44, 73.5, "bottom_right"),
        ("S3_Dis_Kiyi", "Dış Kıyı – Aşındırma", 3, cut_bank_clear_s3, -0.05, 0.66, 73.5, "bottom"),
        ("S3_Ic_Kiyi", "İç Kıyı – Birikme", 3, Vector(a3["downstream_point_bar"]), 0.71, -0.18, 71.5, "left"),

        # Stage 4 (F190–240): Floodplain, alluvial deposition & detached oxbow lake
        ("S4_Taskin_Ovasi", "Taşkın Ovası", 4, floodplain_pure_s4, -0.76, 0.34, 73.5, "bottom_right"),
        ("S4_Aluvyon_Birikimi", "Alüvyon Birikimi", 4, alluvium_plug_s4, 0.71, -0.22, 71.5, "left"),
        ("S4_Menderes_Golu", "Menderes Gölü (Kopuk Menderes)", 4, oxbow_clear_s4, -0.14, 0.66, 73.5, "bottom"),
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

    # Subtle top-left stage title badges synchronized to each stage window
    stage_titles = {
        1: "1. Aşama: Gençlik Evresi — V Profilli Vadi",
        2: "2. Aşama: Geçiş Evresi — Yana Aşındırma",
        3: "3. Aşama: Olgunluk Evresi — Menderes Oluşumu",
        4: "4. Aşama: Taşkın Ovası ve Menderes Gölü",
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

    # Continuous (F1–240) cross-section header plaque above CrossSection_Panel
    cs_header = _create_cross_section_header(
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
        "cross_section_header": cs_header,
    }


if __name__ == "__main__":
    res = build_educational_labels()
    print(
        "[educational_labels.py] Built",
        len(res["callouts"]),
        "callouts +",
        len(res["stage_badges"]),
        "stage badges + 1 cross-section header | font:",
        res["font_path"],
    )
