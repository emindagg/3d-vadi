"""
camera_lighting.py — Static Tele-Diorama Camera Rig, Orthographic Cross-Section Camera,
3-Point Natural Daylight Studio Lighting, Neutral World Backdrop, and Blender 5.3.1
Render / Color Management / Output Configuration (Collection: COL_Studio).
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, List, Optional, Tuple

import bpy
from mathutils import Euler, Matrix, Vector

import config


# =============================================================================
# COLLECTION & ENUM SAFETY HELPERS
# =============================================================================

def _get_or_create_collection(name: str, scene: bpy.types.Scene) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
    else:
        if col.name not in scene.collection.children:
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
    """Assign the first valid enum identifier directly (works for both static & OCIO dynamic enums)."""
    for cand in candidates:
        try:
            setattr(struct, prop_name, cand)
            return str(getattr(struct, prop_name))
        except (TypeError, ValueError):
            continue
    return None


def _aim_object_at(obj: bpy.types.Object, target: Vector, up_axis: str = "Y") -> None:
    direction = (target - obj.location).normalized()
    quat = direction.to_track_quat("-Z", up_axis)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = quat.to_euler("XYZ")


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
# 1. CAMERAS (Cam_Main & Cam_CrossSection)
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

    # Explicitly keep camera static across timeline (no animation data)
    if cam_obj.animation_data is not None:
        cam_obj.animation_data_clear()

    scene.camera = cam_obj
    return cam_obj


def _resolve_panel_transform(
    panel_root: Optional[bpy.types.Object] = None,
) -> Dict[str, Any]:
    """Read CrossSection_Panel transform from live object, cross_section module, or config."""
    default = dict(config.PANEL_DEFAULT_TRANSFORM)

    # Check live CrossSection_Panel_Root object in scene first
    root_obj = panel_root or bpy.data.objects.get(config.OBJ_PANEL_ROOT)

    # Query cross_section.get_panel_transform() if available for exact dimensions
    try:
        import cross_section  # type: ignore

        if hasattr(cross_section, "get_panel_transform"):
            info = cross_section.get_panel_transform()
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


def setup_cross_section_camera(
    col: bpy.types.Collection,
    panel_root: Optional[bpy.types.Object] = None,
) -> bpy.types.Object:
    """Create orthographic secondary camera framed head-on at CrossSection_Panel."""
    _remove_existing_object(config.OBJ_CAM_SECTION)

    tf = _resolve_panel_transform(panel_root=panel_root)
    panel_loc = Vector(tf["location"])
    rot_z = float(tf.get("rot_z_rad", math.radians(tf.get("rot_z_deg", 28.0))))
    width = float(tf.get("width", config.PANEL_DEFAULT_TRANSFORM["width"]))
    height = float(tf.get("height", config.PANEL_DEFAULT_TRANSFORM["height"]))

    cos_z = math.cos(rot_z)
    sin_z = math.sin(rot_z)

    # Panel basis: local +X = right, local +Z = up, local -Y = front outward normal
    panel_right = Vector((cos_z, sin_z, 0.0)).normalized()
    panel_up = Vector((0.0, 0.0, 1.0))
    panel_front_normal = Vector((sin_z, -cos_z, 0.0)).normalized()

    # Frame both the panel body and its 'A–A' Vadi Enine Kesiti' title cleanly at 16:9
    aspect = config.RENDER_RES_X / float(config.RENDER_RES_Y)
    title_headroom = 1.25
    frame_center = panel_loc + panel_up * 0.34
    cam_distance = 18.0

    cam_data = bpy.data.cameras.new(config.OBJ_CAM_SECTION)
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.sensor_width = 36.0
    cam_data.ortho_scale = max(width * 1.18, (height + title_headroom) * aspect * 1.10)
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0

    cam_obj = bpy.data.objects.new(config.OBJ_CAM_SECTION, cam_data)
    _link_exclusively(cam_obj, col)
    cam_obj.location = frame_center + panel_front_normal * cam_distance

    # Exact orthonormal rotation matrix: Cam +X = panel_right, Cam +Y = panel_up, Cam +Z = front_normal
    rot_mat = Matrix((
        (panel_right.x, panel_up.x, panel_front_normal.x),
        (panel_right.y, panel_up.y, panel_front_normal.y),
        (panel_right.z, panel_up.z, panel_front_normal.z),
    ))
    cam_obj.rotation_mode = "XYZ"
    cam_obj.rotation_euler = rot_mat.to_euler("XYZ")
    return cam_obj


# =============================================================================
# 2. THREE-POINT NATURAL DAYLIGHT STUDIO RIG
# =============================================================================

def setup_lighting(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Create 3-point natural daylight rig tuned for crisp fluvial relief sculpting.

    Key sun comes from (+X, -Y, +Z) at ~41 deg grazing elevation across the valley so:
      - V-valley slopes, cut-bank scarps, and upland ridges have rich 3:1 tonal separation.
      - The downstream stratigraphic wall (X=+10) is cleanly illuminated relative to Y=-7.
      - CrossSection_Panel (+9.6, +10.0, +6.3) casts shadows strictly AWAY from the terrain.
    """
    lights: List[bpy.types.Object] = []

    # 1) Primary Directional Daylight Sun (Key Light)
    key_name = "Light_Key_Sun"
    _remove_existing_object(key_name)
    key_data = bpy.data.lights.new(key_name, type="SUN")
    key_data.energy = 3.0
    key_data.color = (1.0, 0.96, 0.90)  # Warm natural daylight
    key_data.angle = math.radians(4.5)  # Soft sky penumbra
    if hasattr(key_data, "use_shadow"):
        key_data.use_shadow = True

    key_obj = bpy.data.objects.new(key_name, key_data)
    _link_exclusively(key_obj, col)
    # Place sun indicator along incoming ray vector (+0.71, -0.39, +0.59) -> elev 36.2 deg
    # (sculpts dendritic gullies, ridges & terraces while casting panel shadow away from terrain)
    key_obj.location = Vector((26.4, -14.4, 22.0))
    _aim_object_at(key_obj, Vector((0.0, 0.0, 0.0)), up_axis="Y")
    lights.append(key_obj)

    # 2) Cool Sky Fill Area Light (Opposite Side, Shadowless Soft Fill)
    fill_name = "Light_Fill_Sky"
    _remove_existing_object(fill_name)
    fill_data = bpy.data.lights.new(fill_name, type="AREA")
    fill_data.shape = "RECTANGLE"
    fill_data.size = 28.0
    fill_data.size_y = 18.0
    fill_data.energy = 1750.0
    fill_data.color = (0.84, 0.91, 1.0)  # Cool sky bounce
    if hasattr(fill_data, "use_shadow"):
        fill_data.use_shadow = False

    fill_obj = bpy.data.objects.new(fill_name, fill_data)
    _link_exclusively(fill_obj, col)
    fill_obj.location = Vector((-24.0, -16.0, 22.0))
    _aim_object_at(fill_obj, Vector((0.0, 0.0, 0.5)), up_axis="Y")
    lights.append(fill_obj)

    # 3) Subtle Back-Rim / Top-Grazing Separation Light
    rim_name = "Light_Rim_Back"
    _remove_existing_object(rim_name)
    rim_data = bpy.data.lights.new(rim_name, type="AREA")
    rim_data.shape = "RECTANGLE"
    rim_data.size = 26.0
    rim_data.size_y = 10.0
    rim_data.energy = 1050.0
    rim_data.color = (0.95, 0.98, 1.0)
    if hasattr(rim_data, "use_shadow"):
        rim_data.use_shadow = False

    rim_obj = bpy.data.objects.new(rim_name, rim_data)
    _link_exclusively(rim_obj, col)
    rim_obj.location = Vector((-14.0, 24.0, 18.0))
    _aim_object_at(rim_obj, Vector((0.0, 0.0, 1.0)), up_axis="Y")
    lights.append(rim_obj)

    return lights


# =============================================================================
# 3. NEUTRAL LIGHT STUDIO / SKY GRADIENT WORLD SHADER
# =============================================================================

def setup_world(scene: bpy.types.Scene) -> bpy.types.World:
    """Build clean neutral studio-atmosphere gradient World (#E9EEF2 / #DCE4EC)."""
    world_name = "World_FluvialStudio"
    world = bpy.data.worlds.get(world_name)
    if world is None:
        world = bpy.data.worlds.new(world_name)
    scene.world = world

    # Avoid deprecated use_nodes setter in Blender 5.3+ when node_tree already exists
    if world.node_tree is None:
        world.use_nodes = True

    nt = world.node_tree
    nt.nodes.clear()

    n_texcoord = nt.nodes.new("ShaderNodeTexCoord")
    n_texcoord.location = (-720, 0)

    n_sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    n_sep.location = (-520, 0)

    n_map = nt.nodes.new("ShaderNodeMapRange")
    n_map.location = (-320, 0)
    n_map.clamp = True
    n_map.inputs["From Min"].default_value = -0.15
    n_map.inputs["From Max"].default_value = 0.55
    n_map.inputs["To Min"].default_value = 0.0
    n_map.inputs["To Max"].default_value = 1.0

    # Blender 5.x ShaderNodeMix (RGBA): inputs[0]=Factor, inputs[6]=A, inputs[7]=B, outputs[2]=Result
    n_mix = nt.nodes.new("ShaderNodeMix")
    n_mix.data_type = "RGBA"
    n_mix.blend_type = "MIX"
    n_mix.location = (-100, 0)
    n_mix.inputs[6].default_value = config.COLORS_LINEAR["world_horizon"]
    n_mix.inputs[7].default_value = config.COLORS_LINEAR["world_bg"]

    # Separate camera ray vs diffuse bounce intensity so background stays bright & crisp
    # without washing out topographic relief shadows!
    n_lightpath = nt.nodes.new("ShaderNodeLightPath")
    n_lightpath.location = (-100, 260)

    n_bg_env = nt.nodes.new("ShaderNodeBackground")
    n_bg_env.location = (140, -60)
    n_bg_env.inputs["Strength"].default_value = 0.52

    n_bg_cam = nt.nodes.new("ShaderNodeBackground")
    n_bg_cam.location = (140, 120)
    n_bg_cam.inputs["Strength"].default_value = 1.48

    n_mix_shader = nt.nodes.new("ShaderNodeMixShader")
    n_mix_shader.location = (380, 40)

    n_out = nt.nodes.new("ShaderNodeOutputWorld")
    n_out.location = (580, 40)

    nt.links.new(n_texcoord.outputs["Generated"], n_sep.inputs["Vector"])
    nt.links.new(n_sep.outputs["Z"], n_map.inputs["Value"])
    nt.links.new(n_map.outputs["Result"], n_mix.inputs[0])

    nt.links.new(n_mix.outputs[2], n_bg_env.inputs["Color"])
    nt.links.new(n_mix.outputs[2], n_bg_cam.inputs["Color"])
    nt.links.new(n_lightpath.outputs["Is Camera Ray"], n_mix_shader.inputs["Fac"])
    nt.links.new(n_bg_env.outputs["Background"], n_mix_shader.inputs[1])
    nt.links.new(n_bg_cam.outputs["Background"], n_mix_shader.inputs[2])
    nt.links.new(n_mix_shader.outputs["Shader"], n_out.inputs["Surface"])

    return world


# =============================================================================
# 4. RENDER ENGINE, COLOR MANAGEMENT & OUTPUT HELPERS (BLENDER 5.3.1)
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

    # Tune Blender 5.3.1 EEVEE cleanly (all properties guarded with hasattr)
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

    # Color management: AgX + Medium High Contrast (graceful fallback)
    vs = scene.view_settings
    vt_chosen = _set_enum_safe(vs, "view_transform", ("AgX", "Filmic", "Standard"))
    look_chosen = _set_enum_safe(
        vs,
        "look",
        ("AgX - Medium High Contrast", "AgX - Base Contrast", "Medium High Contrast", "None"),
    )
    vs.exposure = 0.0
    vs.gamma = 1.0

    # Set default image output to PNG so interactive tests work cleanly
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
    """Configure scene render settings for crisp 1920x1080 8-bit RGBA PNG output (Blender 5.3.1)."""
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
    """Configure scene render settings for 24 FPS H.264/MP4 (yuv420p compatible) in Blender 5.3.1."""
    out_dir = os.path.dirname(os.path.abspath(filepath))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    img = scene.render.image_settings
    if hasattr(img, "media_type"):
        # In Blender 5.3.1, setting media_type='VIDEO' automatically activates FFMPEG output
        _set_enum_safe(img, "media_type", ("VIDEO",))
    else:
        _set_enum_safe(img, "file_format", ("FFMPEG",))

    # RGB ensures standard yuv420p H.264 encoding playable across all browsers/players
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
    """Build complete COL_Studio setup: cameras, 3-point daylight rig, world, and render config."""
    if scene is None:
        scene = bpy.context.scene

    col = _get_or_create_collection(config.COL_STUDIO, scene)
    cam_main = setup_main_camera(col, scene)
    cam_section = setup_cross_section_camera(col, panel_root=panel_root)
    lights = setup_lighting(col)
    world = setup_world(scene)
    render_info = setup_render_and_color(scene)

    return {
        "collection": col,
        "cam_main": cam_main,
        "cam_section": cam_section,
        "lights": lights,
        "world": world,
        "render_info": render_info,
    }


if __name__ == "__main__":
    result = build_studio()
    print("[camera_lighting.py] Studio built:", result["render_info"])
