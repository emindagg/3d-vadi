"""
camera_lighting.py — Static 70mm Tele-Diorama Main Camera, Orthographic T-Z Profile Camera,
Diurnal 4-Stage 3-Point Atmospheric Studio Lighting, Animated Gradient World Backdrop,
and Blender 5.3.1 Render / AgX Color Management / Output Helpers (Collection: COL_Studio).

Project: CANAK_VADI_TERSELME_SIMULASYONU (11. Sınıf Coğrafya · 5. Ünite · COĞ.11.5.5).
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Tuple

import bpy
from mathutils import Matrix, Vector

import config


# =============================================================================
# COLLECTION, ENUM & BLENDER 5.3.1 SLOTTED ACTION HELPERS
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


def _link_exclusively(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for existing in list(obj.users_collection):
        if existing != col:
            existing.objects.unlink(obj)
    if obj.name not in col.objects:
        col.objects.link(obj)


def _remove_existing_object(name: str) -> None:
    obj = bpy.data.objects.get(name)
    if obj is not None:
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Camera):
                bpy.data.cameras.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)


def _set_enum_safe(struct: Any, prop_name: str, candidates: Tuple[str, ...]) -> Optional[str]:
    """Assign first accepted enum identifier directly (works for static & OCIO dynamic enums)."""
    for cand in candidates:
        try:
            setattr(struct, prop_name, cand)
            return str(getattr(struct, prop_name))
        except (TypeError, ValueError):
            continue
    return None


def _get_fcurves_safe(anim_data: Optional[bpy.types.AnimData]) -> List[Any]:
    """Retrieve F-curves compatibly with Blender 5.3.1 Slotted Actions and 4.x fallback."""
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


def _set_all_fcurves_linear(anim_data: Optional[bpy.types.AnimData]) -> None:
    for fc in _get_fcurves_safe(anim_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()


def _aim_object_at(obj: bpy.types.Object, target: Vector, up_axis: str = "Y") -> None:
    direction = (target - obj.location).normalized()
    quat = direction.to_track_quat("-Z", up_axis)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = quat.to_euler("XYZ")


def _stage_blend(u: float, vals: Tuple[float, float, float, float]) -> float:
    """Smooth C2 interpolation across the 4 diurnal stage anchors."""
    return config._piecewise_smooth_stage(u, vals)


def _stage_blend_vec(
    u: float,
    vecs: Tuple[Tuple[float, ...], Tuple[float, ...], Tuple[float, ...], Tuple[float, ...]],
) -> Tuple[float, ...]:
    n = len(vecs[0])
    return tuple(_stage_blend(u, (vecs[0][i], vecs[1][i], vecs[2][i], vecs[3][i])) for i in range(n))


# =============================================================================
# CAMERA PROJECTION & BASIS UTILITIES (SHARED WITH educational_labels.py)
# =============================================================================

def get_camera_basis(cam_obj: bpy.types.Object) -> Tuple[Vector, Vector, Vector, Vector]:
    """Return (origin, right, up, forward) unit vectors in world space for `cam_obj`."""
    mat = cam_obj.matrix_world
    origin = mat.translation.copy()
    rot = mat.to_3x3()
    right = (rot @ Vector((1.0, 0.0, 0.0))).normalized()
    up = (rot @ Vector((0.0, 1.0, 0.0))).normalized()
    forward = (rot @ Vector((0.0, 0.0, -1.0))).normalized()
    return origin, right, up, forward


def ndc_to_world(
    cam_obj: bpy.types.Object,
    nx: float,
    ny: float,
    depth: float,
    aspect: float = config.RENDER_RES_X / float(config.RENDER_RES_Y),
) -> Vector:
    """Convert normalized device coordinates nx, ny in [-1, 1] at camera depth to world 3D."""
    origin, right, up, forward = get_camera_basis(cam_obj)
    cam_data = cam_obj.data
    tan_hx = (cam_data.sensor_width * 0.5) / float(cam_data.lens)
    tan_hy = tan_hx / float(aspect)
    return (
        origin
        + forward * float(depth)
        + right * (float(nx) * float(depth) * tan_hx)
        + up * (float(ny) * float(depth) * tan_hy)
    )


def world_to_ndc(
    cam_obj: bpy.types.Object,
    world_pt: Vector,
    aspect: float = config.RENDER_RES_X / float(config.RENDER_RES_Y),
) -> Tuple[float, float, float]:
    """Project a 3D world point into camera NDC (nx, ny, depth)."""
    origin, right, up, forward = get_camera_basis(cam_obj)
    cam_data = cam_obj.data
    tan_hx = (cam_data.sensor_width * 0.5) / float(cam_data.lens)
    tan_hy = tan_hx / float(aspect)
    delta = Vector(world_pt) - origin
    depth = delta.dot(forward)
    if abs(depth) < 1e-6:
        return (0.0, 0.0, depth)
    nx = delta.dot(right) / (depth * tan_hx)
    ny = delta.dot(up) / (depth * tan_hy)
    return (nx, ny, depth)


# =============================================================================
# 1. CAMERAS (Cam_Main & Cam_ProfileTZ)
# =============================================================================

def setup_main_camera(
    col: bpy.types.Collection,
    scene: bpy.types.Scene,
) -> bpy.types.Object:
    """Create static 70 mm 3/4 tele-diorama main camera (Frames 1–240)."""
    _remove_existing_object(config.OBJ_CAM_MAIN)

    cam_data = bpy.data.cameras.new(config.OBJ_CAM_MAIN)
    cam_data.type = "PERSP"
    cam_data.lens = float(config.CAM_MAIN_CONFIG["lens_mm"])
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 36.0
    cam_data.clip_start = float(config.CAM_MAIN_CONFIG["clip_start"])
    cam_data.clip_end = float(config.CAM_MAIN_CONFIG["clip_end"])
    cam_data.dof.use_dof = False
    cam_data.show_passepartout = True
    cam_data.passepartout_alpha = 0.65

    cam_obj = bpy.data.objects.new(config.OBJ_CAM_MAIN, cam_data)
    _link_exclusively(cam_obj, col)

    cam_obj.location = Vector(config.CAM_MAIN_CONFIG["location"])
    target = Vector(config.CAM_MAIN_CONFIG["target"])
    _aim_object_at(cam_obj, target, up_axis="Y")

    if cam_obj.animation_data is not None:
        cam_obj.animation_data_clear()

    scene.camera = cam_obj
    return cam_obj


def _resolve_panel_transform(
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, Any]:
    """Read ProfileTZ_Panel_Root transform from live object, atmosphere_plumes, or config."""
    default = dict(config.PANEL_DEFAULT_TRANSFORM)
    root_obj = panel_root or bpy.data.objects.get(config.OBJ_PANEL_ROOT)

    try:
        import atmosphere_plumes  # type: ignore

        if hasattr(atmosphere_plumes, "get_panel_transform"):
            info = atmosphere_plumes.get_panel_transform()
            if isinstance(info, dict):
                default.update(info)
    except Exception:
        pass

    if root_obj is not None:
        mat = root_obj.matrix_world
        default["location"] = tuple(mat.translation)
        euler = mat.to_euler("XYZ")
        default["rot_z_rad"] = float(euler.z)
        default["rot_z_deg"] = math.degrees(float(euler.z))

    return default


def setup_profile_camera(
    col: bpy.types.Collection,
    panel_root: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    """Create orthographic secondary camera framed directly on ProfileTZ_Panel_Root."""
    _remove_existing_object(config.OBJ_CAM_PROFILE)

    tf = _resolve_panel_transform(panel_root=panel_root)
    panel_loc = Vector(tf["location"])
    rot_z = float(tf.get("rot_z_rad", math.radians(tf.get("rot_z_deg", 27.5))))
    width = float(tf.get("width", config.PANEL_DEFAULT_TRANSFORM["width"]))
    height = float(tf.get("height", config.PANEL_DEFAULT_TRANSFORM["height"]))

    cos_z = math.cos(rot_z)
    sin_z = math.sin(rot_z)

    # Panel basis: local +X = right, local +Z = up, local -Y = front outward normal
    panel_right = Vector((cos_z, sin_z, 0.0)).normalized()
    panel_up = Vector((0.0, 0.0, 1.0))
    panel_front_normal = Vector((sin_z, -cos_z, 0.0)).normalized()

    aspect = config.RENDER_RES_X / float(config.RENDER_RES_Y)
    title_headroom = 1.25
    frame_center = panel_loc + panel_up * 0.34
    # Keep orthographic camera strictly in front of the panel (3.8 BU) and well above the
    # terrain basin peaks so Terrain_Basin never occludes the standalone T-Z profile view.
    cam_distance = 3.8

    cam_data = bpy.data.cameras.new(config.OBJ_CAM_PROFILE)
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 36.0
    cam_data.ortho_scale = max(width * 1.18, (height + title_headroom) * aspect * 1.10)
    cam_data.clip_start = 0.1
    cam_data.clip_end = 18.0

    cam_obj = bpy.data.objects.new(config.OBJ_CAM_PROFILE, cam_data)
    _link_exclusively(cam_obj, col)
    cam_obj.location = frame_center + panel_front_normal * cam_distance

    # Exact right-handed orthonormal rotation: Cam +X = right, Cam +Y = up, Cam +Z = front normal
    rot_mat = Matrix((
        (panel_right.x, panel_up.x, panel_front_normal.x),
        (panel_right.y, panel_up.y, panel_front_normal.y),
        (panel_right.z, panel_up.z, panel_front_normal.z),
    ))
    cam_obj.rotation_mode = "XYZ"
    cam_obj.rotation_euler = rot_mat.to_euler("XYZ")
    return cam_obj


# =============================================================================
# 2. DIURNAL 4-STAGE 3-POINT ATMOSPHERIC STUDIO LIGHTING
# =============================================================================

def setup_lighting(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Create diurnal 3-point studio lighting synchronized across S1 (day) -> S2 (dusk) -> S3 (dawn) -> S4 (clearing).

    Horizontal key azimuth remains strictly in (+X, -Y) so ProfileTZ_Panel_Root (+11.2, +9.8, +7.6)
    casts shadows strictly away from the mountain bowl across all 240 frames.
    """
    sample_frames = config.get_timeline_sample_frames()
    lights: List[bpy.types.Object] = []

    # 1) Primary Diurnal Key Sun (grazing relief + diurnal angle/color/energy shift)
    key_name = "Light_Key_Sun"
    _remove_existing_object(key_name)
    key_data = bpy.data.lights.new(key_name, type="SUN")
    key_data.angle = math.radians(4.2)
    if hasattr(key_data, "use_shadow"):
        key_data.use_shadow = True

    key_obj = bpy.data.objects.new(key_name, key_data)
    _link_exclusively(key_obj, col)

    # S1 (13:00 Day) -> S2 (20:30 Dusk) -> S3 (06:30 Winter Dawn) -> S4 (11:30 Clearing Sun)
    sun_energies = (3.15, 1.95, 1.65, 3.35)
    sun_colors = (
        (1.00, 0.96, 0.90),  # Crisp midday daylight
        (1.00, 0.72, 0.46),  # Warm golden-amber sunset
        (0.76, 0.84, 1.00),  # Chilly winter pre-dawn pale steel-blue
        (1.00, 0.97, 0.92),  # Fresh clearing morning sun
    )
    sun_locs = (
        (26.0, -14.5, 23.2),  # ~38 deg grazing daylight
        (27.0, -15.0, 10.7),  # ~19 deg dramatic dusk shadows
        (26.5, -14.8, 13.5),  # ~24 deg crisp winter dawn sculpt
        (26.0, -14.5, 25.0),  # ~40 deg bright clearing morning
    )

    for frame in sample_frames:
        u = config.u_at_frame(frame)
        key_data.energy = _stage_blend(u, sun_energies)
        key_data.color = _stage_blend_vec(u, sun_colors)
        key_data.keyframe_insert(data_path="energy", frame=frame)
        key_data.keyframe_insert(data_path="color", frame=frame)

        key_obj.location = Vector(_stage_blend_vec(u, sun_locs))
        _aim_object_at(key_obj, Vector((0.0, 0.0, 0.5)), up_axis="Y")
        key_obj.keyframe_insert(data_path="location", frame=frame)
        key_obj.keyframe_insert(data_path="rotation_euler", frame=frame)

    _set_all_fcurves_linear(key_data.animation_data)
    _set_all_fcurves_linear(key_obj.animation_data)
    lights.append(key_obj)

    # 2) Cool Sky Fill Area Light (shadowless fill keeping shaded mountain walls legible)
    fill_name = "Light_Fill_Sky"
    _remove_existing_object(fill_name)
    fill_data = bpy.data.lights.new(fill_name, type="AREA")
    fill_data.shape = "RECTANGLE"
    fill_data.size = 30.0
    fill_data.size_y = 20.0
    if hasattr(fill_data, "use_shadow"):
        fill_data.use_shadow = False

    fill_obj = bpy.data.objects.new(fill_name, fill_data)
    _link_exclusively(fill_obj, col)
    fill_obj.location = Vector((-25.0, -17.0, 24.0))
    _aim_object_at(fill_obj, Vector((0.0, 0.0, 1.0)), up_axis="Y")

    fill_energies = (1650.0, 1450.0, 1550.0, 1750.0)
    fill_colors = (
        (0.84, 0.91, 1.00),
        (0.58, 0.72, 1.00),  # Cool twilight blue fill
        (0.64, 0.76, 0.96),  # Luminous winter dawn fill
        (0.86, 0.93, 1.00),
    )
    for frame in sample_frames:
        u = config.u_at_frame(frame)
        fill_data.energy = _stage_blend(u, fill_energies)
        fill_data.color = _stage_blend_vec(u, fill_colors)
        fill_data.keyframe_insert(data_path="energy", frame=frame)
        fill_data.keyframe_insert(data_path="color", frame=frame)

    _set_all_fcurves_linear(fill_data.animation_data)
    lights.append(fill_obj)

    # 3) Back-Rim Separation Light (separates snow-dusted northern alpine peaks cleanly)
    rim_name = "Light_Rim_Back"
    _remove_existing_object(rim_name)
    rim_data = bpy.data.lights.new(rim_name, type="AREA")
    rim_data.shape = "RECTANGLE"
    rim_data.size = 28.0
    rim_data.size_y = 12.0
    if hasattr(rim_data, "use_shadow"):
        rim_data.use_shadow = False

    rim_obj = bpy.data.objects.new(rim_name, rim_data)
    _link_exclusively(rim_obj, col)
    rim_obj.location = Vector((-14.0, 26.0, 20.0))
    _aim_object_at(rim_obj, Vector((0.0, 0.0, 1.5)), up_axis="Y")

    rim_energies = (1050.0, 900.0, 1050.0, 1100.0)
    rim_colors = (
        (0.95, 0.98, 1.00),
        (0.76, 0.84, 1.00),
        (0.82, 0.89, 1.00),
        (0.96, 0.98, 1.00),
    )
    for frame in sample_frames:
        u = config.u_at_frame(frame)
        rim_data.energy = _stage_blend(u, rim_energies)
        rim_data.color = _stage_blend_vec(u, rim_colors)
        rim_data.keyframe_insert(data_path="energy", frame=frame)
        rim_data.keyframe_insert(data_path="color", frame=frame)

    _set_all_fcurves_linear(rim_data.animation_data)
    lights.append(rim_obj)

    return lights


# =============================================================================
# 3. ANIMATED DIURNAL GRADIENT WORLD SHADER (CAMERA-RAY SPLIT)
# =============================================================================

def setup_world(scene: bpy.types.Scene) -> bpy.types.World:
    """Build diurnal atmospheric gradient World shifting cleanly across S1->S2->S3->S4.

    Target camera-ray sRGB under AgX - Medium High Contrast:
      S1 ≈ 0.85 (crisp daylight) | S2 ≈ 0.68 (luminous blue-gold dusk) |
      S3 ≈ 0.56 (luminous winter dawn mist) | S4 ≈ 0.87 (fresh clearing morning).
    """
    world_name = "World_BasinStudio"
    world = bpy.data.worlds.get(world_name)
    if world is None:
        world = bpy.data.worlds.new(world_name)
    scene.world = world

    if world.node_tree is None:
        world.use_nodes = True

    nt = world.node_tree
    nt.nodes.clear()
    if nt.animation_data is not None:
        nt.animation_data_clear()

    n_texcoord = nt.nodes.new("ShaderNodeTexCoord")
    n_texcoord.location = (-740, 0)

    n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_sep.location = (-540, 0)

    n_map = nt.nodes.new("ShaderNodeMapRange")
    n_map.location = (-340, 0)
    n_map.clamp = True
    n_map.inputs["From Min"].default_value = -0.15
    n_map.inputs["From Max"].default_value = 0.52
    n_map.inputs["To Min"].default_value = 0.0
    n_map.inputs["To Max"].default_value = 1.0

    # Blender 5.x ShaderNodeMix (RGBA): inputs[0]=Factor, inputs[6]=A (horizon), inputs[7]=B (zenith), outputs[2]=Result
    n_mix = nt.nodes.new("ShaderNodeMix")
    n_mix.data_type = "RGBA"
    n_mix.blend_type = "MIX"
    n_mix.location = (-100, 0)

    n_lightpath = nt.nodes.new("ShaderNodeLightPath")
    n_lightpath.location = (-100, 260)

    n_bg_env = nt.nodes.new("ShaderNodeBackground")
    n_bg_env.location = (150, -60)

    n_bg_cam = nt.nodes.new("ShaderNodeBackground")
    n_bg_cam.location = (150, 120)

    n_mix_shader = nt.nodes.new("ShaderNodeMixShader")
    n_mix_shader.location = (390, 40)

    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_out.location = (590, 40)

    nt.links.new(n_texcoord.outputs["Generated"], n_sep.inputs["Vector"])
    nt.links.new(n_sep.outputs["Z"], n_map.inputs["Value"])
    nt.links.new(n_map.outputs["Result"], n_mix.inputs[0])

    nt.links.new(n_mix.outputs[2], n_bg_env.inputs["Color"])
    nt.links.new(n_mix.outputs[2], n_bg_cam.inputs["Color"])
    nt.links.new(n_lightpath.outputs["Is Camera Ray"], n_mix_shader.inputs["Fac"])
    nt.links.new(n_bg_env.outputs["Background"], n_mix_shader.inputs[1])
    nt.links.new(n_bg_cam.outputs["Background"], n_mix_shader.inputs[2])
    nt.links.new(n_mix_shader.outputs["Shader"], n_out.inputs["Surface"])

    # Diurnal horizon & zenith linear RGBA palette synchronized across all 77 timeline sample frames
    horizons = (
        config.hex_to_linear_rgba("#D2E2F0"),  # S1 crisp daylight horizon
        config.hex_to_linear_rgba("#CEBFA9"),  # S2 warm golden-mist dusk horizon
        config.hex_to_linear_rgba("#AEA69C"),  # S3 subtle hazy winter-dawn inversion mist
        config.hex_to_linear_rgba("#DAE8F4"),  # S4 fresh clearing morning horizon
    )
    zeniths = (
        config.hex_to_linear_rgba("#E4EFF8"),  # S1 airy daylight zenith
        config.hex_to_linear_rgba("#98B0CC"),  # S2 dusk twilight blue
        config.hex_to_linear_rgba("#7E93AA"),  # S3 chilly luminous dawn slate-blue
        config.hex_to_linear_rgba("#EAF3FA"),  # S4 bright cleared morning sky
    )
    cam_strengths = (1.45, 1.15, 0.95, 1.52)
    env_strengths = (0.50, 0.40, 0.36, 0.54)

    for frame in config.get_timeline_sample_frames():
        u = config.u_at_frame(frame)
        n_mix.inputs[6].default_value = _stage_blend_vec(u, horizons)
        n_mix.inputs[7].default_value = _stage_blend_vec(u, zeniths)
        n_bg_cam.inputs["Strength"].default_value = _stage_blend(u, cam_strengths)
        n_bg_env.inputs["Strength"].default_value = _stage_blend(u, env_strengths)

        n_mix.inputs[6].keyframe_insert(data_path="default_value", frame=frame)
        n_mix.inputs[7].keyframe_insert(data_path="default_value", frame=frame)
        n_bg_cam.inputs["Strength"].keyframe_insert(data_path="default_value", frame=frame)
        n_bg_env.inputs["Strength"].keyframe_insert(data_path="default_value", frame=frame)

    _set_all_fcurves_linear(nt.animation_data)
    return world


# =============================================================================
# 4. RENDER ENGINE, AgX COLOR MANAGEMENT & OUTPUT HELPERS (BLENDER 5.3.1)
# =============================================================================

def setup_render_and_color(scene: bpy.types.Scene) -> Dict[str, Any]:
    """Configure Blender 5.3.1 EEVEE, AgX color management, 1920x1080, 24 FPS, F1-240."""
    render = scene.render
    engine_chosen = _set_enum_safe(
        render,
        "engine",
        (config.RENDER_ENGINE, "BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"),
    )

    render.resolution_x = int(config.RENDER_RES_X)
    render.resolution_y = int(config.RENDER_RES_Y)
    render.resolution_percentage = 100
    render.pixel_aspect_x = 1.0
    render.pixel_aspect_y = 1.0
    render.fps = int(config.FPS)
    render.fps_base = 1.0
    render.film_transparent = False
    render.use_motion_blur = False

    scene.frame_start = int(config.FRAME_START)
    scene.frame_end = int(config.FRAME_END)
    scene.frame_step = 1

    eevee = getattr(scene, "eevee", None)
    if eevee is not None and engine_chosen in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if hasattr(eevee, "taa_render_samples"):
            eevee.taa_render_samples = 64
        if hasattr(eevee, "taa_samples"):
            eevee.taa_samples = 16
        if hasattr(eevee, "use_shadows"):
            eevee.use_shadows = True
        if hasattr(eevee, "shadow_ray_count"):
            eevee.shadow_ray_count = 2
        if hasattr(eevee, "shadow_step_count"):
            eevee.shadow_step_count = 6
        if hasattr(eevee, "shadow_resolution_scale"):
            eevee.shadow_resolution_scale = 1.0
        if hasattr(eevee, "use_raytracing"):
            eevee.use_raytracing = True
        if hasattr(eevee, "use_fast_gi"):
            eevee.use_fast_gi = True

    vs = scene.view_settings
    vt_chosen = _set_enum_safe(vs, "view_transform", ("AgX", "Filmic", "Standard"))
    look_chosen = _set_enum_safe(
        vs,
        "look",
        ("AgX - Medium High Contrast", "AgX - Base Contrast", "Medium High Contrast", "None"),
    )
    vs.exposure = 0.0
    vs.gamma = 1.0

    configure_png_output(scene, config.STAGE_RENDER_PATHS[1])

    return {
        "engine": engine_chosen,
        "view_transform": vt_chosen,
        "look": look_chosen,
        "resolution": (render.resolution_x, render.resolution_y),
        "fps": render.fps,
        "frame_range": (scene.frame_start, scene.frame_end),
    }


def configure_png_output(scene: bpy.types.Scene, filepath: str) -> str:
    """Configure 1920x1080 8-bit RGBA PNG render output (Blender 5.3.1)."""
    out_dir = os.path.dirname(os.path.abspath(filepath))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    img = scene.render.image_settings
    if hasattr(img, "media_type"):
        _set_enum_safe(img, "media_type", ("IMAGE",))
    _set_enum_safe(img, "file_format", ("PNG",))
    _set_enum_safe(img, "color_mode", ("RGBA", "RGB"))
    _set_enum_safe(img, "color_depth", ("8",))
    if hasattr(img, "compression"):
        img.compression = 15

    scene.render.filepath = filepath
    return filepath


def configure_mp4_output(scene: bpy.types.Scene, filepath: str) -> str:
    """Configure 24 FPS H.264/MP4 (RGB -> yuv420p) render output (Blender 5.3.1)."""
    out_dir = os.path.dirname(os.path.abspath(filepath))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    img = scene.render.image_settings
    if hasattr(img, "media_type"):
        _set_enum_safe(img, "media_type", ("VIDEO",))
    else:
        _set_enum_safe(img, "file_format", ("FFMPEG",))

    _set_enum_safe(img, "color_mode", ("RGB",))

    ff = scene.render.ffmpeg
    _set_enum_safe(ff, "format", ("MPEG4",))
    _set_enum_safe(ff, "codec", ("H264",))
    _set_enum_safe(ff, "constant_rate_factor", ("HIGH", "PERC_LOSSLESS", "MEDIUM"))
    _set_enum_safe(ff, "ffmpeg_preset", ("GOOD", "REALTIME"))
    _set_enum_safe(ff, "audio_codec", ("NONE",))
    if hasattr(ff, "gopsize"):
        ff.gopsize = 12
    if hasattr(ff, "use_max_b_frames"):
        ff.use_max_b_frames = False

    scene.render.filepath = filepath
    return filepath


# =============================================================================
# 5. MAIN ENTRY POINT
# =============================================================================

def build_studio(
    scene: Optional[bpy.types.Scene] = None,
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, Any]:
    """Build complete COL_Studio setup: Cam_Main, Cam_ProfileTZ, diurnal lights, world, render config."""
    if scene is None:
        scene = bpy.context.scene

    col = _get_or_create_collection(config.COL_STUDIO, scene)
    cam_main = setup_main_camera(col, scene)
    cam_profile = setup_profile_camera(col, panel_root=panel_root)
    lights = setup_lighting(col)
    world = setup_world(scene)
    render_info = setup_render_and_color(scene)

    return {
        "collection": col,
        "cam_main": cam_main,
        "cam_profile": cam_profile,
        "lights": lights,
        "world": world,
        "render_info": render_info,
    }


if __name__ == "__main__":
    res = build_studio()
    print("[basin camera_lighting.py] Studio built:", res["render_info"])
