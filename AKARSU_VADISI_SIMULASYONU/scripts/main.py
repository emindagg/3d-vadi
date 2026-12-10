"""Master orchestration, idempotent scene builder, gate validation, and rendering pipeline
for the 3D Fluvial Geomorphology Simulation (Akarsu Vadisi Gelişimi ve Menderes Oluşumu).

Compatible with Blender 5.3.1 (CLI headless and live Blender MCP execution).
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import sys
import traceback
from pathlib import Path
from typing import Any, Callable

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

PROJECT_COLLECTIONS = (
    "COL_Terrain",
    "COL_Water",
    "COL_ErosionDeposition",
    "COL_CrossSection",
    "COL_Labels",
    "COL_Studio",
)

MODULE_DEPENDENCY_ORDER = (
    "config",
    "animation_controller",
    "materials",
    "terrain_generator",
    "river_generator",
    "erosion_deposition",
    "cross_section",
    "camera_lighting",
    "educational_labels",
)

CANONICAL_STAGE_RENDERS = (
    (25, "stage_01_young_valley.png"),
    (85, "stage_02_lateral_erosion.png"),
    (150, "stage_03_meanders.png"),
    (220, "stage_04_floodplain.png"),
)

TRANSITION_CHECK_FRAMES = (54, 119, 184)


def reload_modules(module_names: tuple[str, ...] = MODULE_DEPENDENCY_ORDER) -> dict[str, Any]:
    """Import and explicitly reload all requested project modules in dependency order."""
    loaded: dict[str, Any] = {}
    for name in module_names:
        py_path = SCRIPTS_DIR / f"{name}.py"
        if not py_path.exists():
            continue
        if name in sys.modules:
            mod = importlib.reload(sys.modules[name])
        else:
            mod = importlib.import_module(name)
        loaded[name] = mod
    return loaded


def ensure_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    """Get or create a collection linked under scene root (or parent)."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    target_parent = parent or bpy.context.scene.collection
    if col.name not in target_parent.children:
        target_parent.children.link(col)
    return col


def _remove_collection_recursive(col: bpy.types.Collection) -> None:
    for child in list(col.children):
        _remove_collection_recursive(child)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(col)


def purge_orphans() -> None:
    """Remove all orphaned datablocks safely in Blender 5.3.1 (headless & GUI)."""
    if hasattr(bpy.data, "orphans_purge"):
        for _ in range(4):
            removed = bpy.data.orphans_purge(
                do_local_ids=True, do_linked_ids=True, do_recursive=True
            )
            if not removed:
                break
        return

    collections = (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.node_groups,
        bpy.data.actions,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.fonts,
        bpy.data.images,
    )
    for _ in range(4):
        removed_any = False
        for datablocks in collections:
            for block in list(datablocks):
                if block.users == 0:
                    datablocks.remove(block)
                    removed_any = True
        if not removed_any:
            break


def clean_scene(remove_default_objects: bool = True) -> None:
    """Idempotently remove all project collections, optional startup defaults, and orphans."""
    scene = bpy.context.scene

    for col_name in PROJECT_COLLECTIONS:
        col = bpy.data.collections.get(col_name)
        if col is not None:
            _remove_collection_recursive(col)

    if remove_default_objects:
        default_names = {"Cube", "Light", "Camera"}
        for obj in list(bpy.data.objects):
            if obj.name in default_names:
                bpy.data.objects.remove(obj, do_unlink=True)
        default_col = bpy.data.collections.get("Collection")
        if default_col is not None and len(default_col.objects) == 0 and len(default_col.children) == 0:
            try:
                bpy.data.collections.remove(default_col)
            except Exception:
                pass

    if scene.world is not None and scene.world.name.startswith("World_Akarsu"):
        w = scene.world
        scene.world = None
        if w.users == 0:
            bpy.data.worlds.remove(w)

    purge_orphans()

    for col_name in PROJECT_COLLECTIONS:
        ensure_collection(col_name)


def _call_first(mod: Any, candidates: tuple[str, ...], *args: Any, **kwargs: Any) -> Any:
    """Invoke the first available exported entrypoint on a module."""
    for fn_name in candidates:
        fn = getattr(mod, fn_name, None)
        if callable(fn):
            return fn(*args, **kwargs)
    raise AttributeError(f"Module '{mod.__name__}' exposes none of {candidates}")


def configure_basic_preview_studio(scene: bpy.types.Scene) -> None:
    """Minimal fallback camera/light for early Gates 2-4 before camera_lighting.py runs."""
    col = ensure_collection("COL_Studio")
    if bpy.data.objects.get("Cam_Main") is None:
        cam_data = bpy.data.cameras.new("Cam_Main")
        cam_data.lens = 70.0
        cam_data.clip_start = 0.1
        cam_data.clip_end = 200.0
        cam_obj = bpy.data.objects.new("Cam_Main", cam_data)
        col.objects.link(cam_obj)
        cam_obj.location = Vector((32.0, -56.0, 44.0))
        direction = Vector((2.4, 1.3, 1.2)) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_obj

    if bpy.data.objects.get("Sun_Preview") is None and not any(
        o.type == "LIGHT" for o in bpy.data.objects
    ):
        sun_data = bpy.data.lights.new("Sun_Preview", type="SUN")
        sun_data.energy = 3.2
        sun_data.angle = math.radians(3.0)
        sun_obj = bpy.data.objects.new("Sun_Preview", sun_data)
        col.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(52.0), math.radians(15.0), math.radians(-35.0))

    scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 24
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World_Preview")
    nt = scene.world.node_tree
    if nt:
        bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
        if bg:
            bg.inputs[0].default_value = (0.78, 0.82, 0.86, 1.0)
            bg.inputs[1].default_value = 0.8


def validate_gate2(scene: bpy.types.Scene) -> dict[str, Any]:
    """Validate Terrain_Block geometry, sequential Shape Keys, Z bounds, and normals."""
    metrics: dict[str, Any] = {"gate": 2, "ok": True, "errors": [], "frames": {}}
    terrain = bpy.data.objects.get("Terrain_Block")
    if terrain is None or terrain.type != "MESH":
        metrics["ok"] = False
        metrics["errors"].append("Terrain_Block mesh object missing")
        return metrics

    mesh = terrain.data
    metrics["vertex_count"] = len(mesh.vertices)
    metrics["polygon_count"] = len(mesh.polygons)
    sk = mesh.shape_keys
    metrics["shape_key_count"] = len(sk.key_blocks) if sk else 0
    if metrics["shape_key_count"] < 26:
        metrics["ok"] = False
        metrics["errors"].append(f"Too few shape keys ({metrics['shape_key_count']} < 26)")

    check_frames = (25, 54, 85, 119, 150, 184, 220)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for f in check_frames:
        scene.frame_set(f)
        depsgraph.update()
        eval_obj = terrain.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh()
        zs = [v.co.z for v in eval_mesh.vertices]
        xs = [v.co.x for v in eval_mesh.vertices]
        ys = [v.co.y for v in eval_mesh.vertices]
        # Top-surface normal check (polygons whose center z > -1.7 and not vertical wall)
        top_nz = [p.normal.z for p in eval_mesh.polygons if abs(p.normal.z) > 0.25 and p.center.z > -1.75]
        downward_top = sum(1 for nz in top_nz if nz < 0.0)
        eval_obj.to_mesh_clear()

        active_sks = []
        weight_sum = 0.0
        if sk:
            for kb in sk.key_blocks[1:]:
                if kb.value > 1e-4:
                    active_sks.append((kb.name, round(kb.value, 4)))
                    weight_sum += kb.value

        metrics["frames"][str(f)] = {
            "x_bounds": [round(min(xs), 4), round(max(xs), 4)],
            "y_bounds": [round(min(ys), 4), round(max(ys), 4)],
            "z_bounds": [round(min(zs), 4), round(max(zs), 4)],
            "downward_top_polys": downward_top,
            "active_shape_keys": active_sks,
            "sk_weight_sum": round(weight_sum, 4),
        }
        if downward_top > 0:
            metrics["ok"] = False
            metrics["errors"].append(f"Frame {f}: {downward_top} inverted top normals")
        if len(active_sks) > 2:
            metrics["ok"] = False
            metrics["errors"].append(f"Frame {f}: >2 active shape keys ({active_sks})")

    return metrics


def validate_gate3(scene: bpy.types.Scene, cfg: Any) -> dict[str, Any]:
    """Validate River_Water, Oxbow_Lake_Water, longitudinal slope, clearance, and flow arrows."""
    metrics: dict[str, Any] = {"gate": 3, "ok": True, "errors": [], "frames": {}}
    river = bpy.data.objects.get("River_Water")
    oxbow = bpy.data.objects.get("Oxbow_Lake_Water")
    if river is None:
        metrics["ok"] = False
        metrics["errors"].append("River_Water object missing")
        return metrics
    if oxbow is None:
        metrics["ok"] = False
        metrics["errors"].append("Oxbow_Lake_Water object missing")

    flow_arrows = [o for o in bpy.data.objects if o.name.startswith("Flow_Arrow")]
    metrics["flow_arrow_count"] = len(flow_arrows)
    if len(flow_arrows) == 0:
        metrics["ok"] = False
        metrics["errors"].append("No Flow_Arrow_* objects found")

    depsgraph = bpy.context.evaluated_depsgraph_get()
    for f in (25, 54, 85, 119, 150, 184, 220):
        scene.frame_set(f)
        depsgraph.update()
        eval_r = river.evaluated_get(depsgraph)
        rm = eval_r.to_mesh()
        world_m = eval_r.matrix_world
        pts = [world_m @ v.co for v in rm.vertices]
        up_zs = [p.z for p in pts if p.x < -7.0]
        dn_zs = [p.z for p in pts if p.x > 7.0]
        up_mean = sum(up_zs) / len(up_zs) if up_zs else 0.0
        dn_mean = sum(dn_zs) / len(dn_zs) if dn_zs else 0.0
        rm_len = len(rm.vertices)
        eval_r.to_mesh_clear()

        frame_info: dict[str, Any] = {
            "river_verts": rm_len,
            "z_upstream_mean": round(up_mean, 4),
            "z_downstream_mean": round(dn_mean, 4),
            "longitudinal_drop": round(up_mean - dn_mean, 4),
        }
        if up_mean <= dn_mean + 1e-4:
            metrics["ok"] = False
            metrics["errors"].append(f"Frame {f}: River_Water is flat or uphill ({up_mean:.4f} -> {dn_mean:.4f})")

        if oxbow is not None:
            frame_info["oxbow_scale_z"] = round(oxbow.scale.z, 4)
            frame_info["oxbow_hide_render"] = bool(oxbow.hide_render)
            if f in (25, 85) and (not oxbow.hide_render and max(oxbow.scale) > 0.05):
                frame_info["oxbow_note"] = "check visibility in early stage"
            if f == 220 and (oxbow.hide_render or max(oxbow.scale) < 0.5):
                metrics["ok"] = False
                metrics["errors"].append("Frame 220: Oxbow_Lake_Water is hidden or scaled down in Stage 4")

        # Mathematical Z_water - Z_bed clearance check along active centerline
        u_f = cfg.u_at_frame(f)
        cl = cfg.compute_centerline(u_f)
        ax, ay = cl["active_x"], cl["active_y"]
        in_dom = (ax >= cfg.X_MIN + 0.05) & (ax <= cfg.X_MAX - 0.05)
        fld = cfg.evaluate_terrain_field(ax[in_dom], ay[in_dom], u_f)
        zw = cfg.water_surface_z(ax[in_dom], u_f)
        min_clear = float((zw - fld["z_terrain"]).min())
        frame_info["min_water_bed_clearance"] = round(min_clear, 4)
        if min_clear <= 0.0:
            metrics["ok"] = False
            metrics["errors"].append(f"Frame {f}: water below bed (min_clear={min_clear:.4f})")

        metrics["frames"][str(f)] = frame_info

    return metrics


def validate_gate4(scene: bpy.types.Scene) -> dict[str, Any]:
    """Validate materials, dynamic erosion/deposition masks, erosion arrows, and A-A' cross-section."""
    metrics: dict[str, Any] = {"gate": 4, "ok": True, "errors": []}
    required_mats = (
        "Mat_Terrain",
        "Mat_Block_Walls",
        "Mat_Water",
        "Mat_Oxbow_Water",
        "Mat_Erosion_Arrow",
        "Mat_Flow_Arrow",
        "Mat_Section_Line",
    )
    missing_mats = [m for m in required_mats if m not in bpy.data.materials]
    metrics["missing_materials"] = missing_mats
    if missing_mats:
        metrics["ok"] = False
        metrics["errors"].append(f"Missing materials: {missing_mats}")

    erosion_arrows = [o for o in bpy.data.objects if o.name.startswith("Erosion_Arrow")]
    metrics["erosion_arrow_count"] = len(erosion_arrows)
    if len(erosion_arrows) == 0:
        metrics["ok"] = False
        metrics["errors"].append("No Erosion_Arrow_* objects found")

    section_line = bpy.data.objects.get("Section_Line_AA")
    panel_root = bpy.data.objects.get("CrossSection_Panel_Root") or bpy.data.objects.get("CrossSection_Panel")
    metrics["has_section_line"] = section_line is not None
    metrics["has_cross_section_panel"] = panel_root is not None
    if section_line is None:
        metrics["ok"] = False
        metrics["errors"].append("Section_Line_AA missing")
    if panel_root is None:
        metrics["ok"] = False
        metrics["errors"].append("CrossSection_Panel_Root / CrossSection_Panel missing")

    # Check erosion arrow scale evolution across stages
    arrow_scales: dict[str, float] = {}
    for f in (25, 85, 150, 220):
        scene.frame_set(f)
        max_sc = max((max(o.scale) for o in erosion_arrows), default=0.0)
        arrow_scales[str(f)] = round(max_sc, 4)
    metrics["erosion_arrow_max_scale"] = arrow_scales
    if erosion_arrows and arrow_scales["25"] > 0.05:
        metrics["errors"].append(f"Erosion arrows visible in Stage 1 (max_scale={arrow_scales['25']})")
    if erosion_arrows and arrow_scales["150"] < 0.3:
        metrics["ok"] = False
        metrics["errors"].append(f"Erosion arrows too small in Stage 3 (max_scale={arrow_scales['150']})")

    return metrics


def validate_gate5(scene: bpy.types.Scene) -> dict[str, Any]:
    """Validate Cam_Main, Cam_CrossSection, lighting, fonts, and label frustum clearance."""
    metrics: dict[str, Any] = {"gate": 5, "ok": True, "errors": [], "frames": {}}
    cam_main = bpy.data.objects.get("Cam_Main")
    cam_cs = bpy.data.objects.get("Cam_CrossSection")
    if cam_main is None:
        metrics["ok"] = False
        metrics["errors"].append("Cam_Main missing")
        return metrics
    if cam_cs is None:
        metrics["ok"] = False
        metrics["errors"].append("Cam_CrossSection missing")

    metrics["cam_main_lens"] = round(cam_main.data.lens, 2)
    metrics["cam_main_clip"] = [cam_main.data.clip_start, cam_main.data.clip_end]

    # Check Cam_Main stays static across frames 1 and 240
    scene.frame_set(1)
    loc1 = cam_main.matrix_world.translation.copy()
    scene.frame_set(240)
    loc240 = cam_main.matrix_world.translation.copy()
    if (loc1 - loc240).length > 1e-5:
        metrics["ok"] = False
        metrics["errors"].append("Cam_Main moved between Frame 1 and Frame 240")

    # Check loaded Unicode fonts (no Bfont on label text objects)
    label_col = bpy.data.collections.get("COL_Labels")
    font_objs = [o for o in (label_col.all_objects if label_col else []) if o.type == "FONT"]
    metrics["label_text_count"] = len(font_objs)
    bfont_objs = [o.name for o in font_objs if o.data.font is None or o.data.font.name == "Bfont"]
    if bfont_objs:
        metrics["ok"] = False
        metrics["errors"].append(f"Labels using default Bfont (breaks Turkish chars): {bfont_objs}")

    # Frustum bounds check for visible labels at canonical frames
    for f in (25, 85, 150, 220):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        clipped = []
        visible_labels = []
        for obj in font_objs:
            if obj.hide_render or max(obj.scale) < 0.05:
                continue
            parent = obj.parent
            if parent and (parent.hide_render or max(parent.scale) < 0.05):
                continue
            visible_labels.append(obj.name)
            corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            coords = [world_to_camera_view(scene, cam_main, p) for p in corners]
            min_x = min(c.x for c in coords)
            max_x = max(c.x for c in coords)
            min_y = min(c.y for c in coords)
            max_y = max(c.y for c in coords)
            if min_x < 0.01 or max_x > 0.99 or min_y < 0.01 or max_y > 0.99:
                clipped.append({
                    "name": obj.name,
                    "ndc_x": [round(min_x, 3), round(max_x, 3)],
                    "ndc_y": [round(min_y, 3), round(max_y, 3)],
                })
        metrics["frames"][str(f)] = {
            "visible_labels": visible_labels,
            "clipped": clipped,
        }
        if clipped:
            metrics["ok"] = False
            metrics["errors"].append(f"Frame {f}: Clipped labels {clipped}")

    return metrics


def render_still_png(
    scene: bpy.types.Scene,
    frame: int,
    filepath: str | Path,
    res_x: int = 1920,
    res_y: int = 1080,
    camera: bpy.types.Object | None = None,
) -> Path:
    """Render a single frame to PNG cleanly in Blender 5.3.1."""
    out_path = Path(filepath).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prev_cam = scene.camera
    if camera is not None:
        scene.camera = camera
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = str(out_path)
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    scene.camera = prev_cam
    return out_path


def configure_mp4_settings(scene: bpy.types.Scene, filepath: str | Path) -> Path:
    """Configure Blender 5.3.1 H.264/MP4 output on scene."""
    out_path = Path(filepath).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    scene.frame_start = 1
    scene.frame_end = 240
    scene.render.fps = 24
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "VIDEO"
    else:
        scene.render.image_settings.file_format = "FFMPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(out_path)
    return out_path


def save_packed_blend(filepath: str | Path | None = None) -> Path:
    """Pack external resources (e.g. TTF fonts) and save the .blend file."""
    out_path = Path(filepath) if filepath else (PROJECT_ROOT / "blender" / "akarsu_vadisi.blend")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        bpy.ops.file.pack_all()
    except Exception as ex:
        print(f"[main] pack_all warning: {ex}")
    bpy.ops.wm.save_as_mainfile(filepath=str(out_path))
    return out_path


def build_scene(
    max_gate: int = 6,
    save_blend: bool = False,
    render_stages: bool = False,
    render_mp4: bool = False,
    preview_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the full idempotent build pipeline up to `max_gate` and return validation metrics."""
    scene = bpy.context.scene
    report: dict[str, Any] = {"max_gate": max_gate, "gates": {}}

    clean_scene(remove_default_objects=True)
    mods = reload_modules()
    cfg = mods.get("config")
    if cfg is None:
        raise RuntimeError("config.py is missing — cannot run pipeline.")

    scene.frame_start = getattr(cfg, "FRAME_START", 1)
    scene.frame_end = getattr(cfg, "FRAME_END", 240)
    scene.render.fps = getattr(cfg, "FPS", 24)

    # Gate 4 materials can be created early if available so geometry generators bind them directly
    if max_gate >= 4 and "materials" in mods:
        _call_first(mods["materials"], ("build_all_materials", "create_all_materials", "setup_materials"))

    # Gate 2: Terrain + Sequential Shape Key Animation
    terrain_obj = None
    if max_gate >= 2:
        if "terrain_generator" not in mods or "animation_controller" not in mods:
            raise RuntimeError("Gate 2 requires terrain_generator.py and animation_controller.py")
        terrain_obj = _call_first(
            mods["terrain_generator"],
            ("build_terrain_block", "create_terrain_block", "generate_terrain", "build_terrain"),
        )
        _call_first(
            mods["animation_controller"],
            ("setup_terrain_animation", "animate_terrain", "setup_scene_animation"),
            terrain_obj,
        )
        report["gates"]["gate2"] = validate_gate2(scene)

    # Gate 3: Active River + Stage 4 Oxbow Lake + Flow Indicators
    if max_gate >= 3:
        if "river_generator" not in mods:
            raise RuntimeError("Gate 3 requires river_generator.py")
        _call_first(
            mods["river_generator"],
            ("build_river_system", "generate_river_system", "create_river_system", "build_river"),
        )
        report["gates"]["gate3"] = validate_gate3(scene, cfg)

    # Gate 4: Dynamic Erosion/Deposition + Cross-Section + Materials binding
    panel_root = None
    if max_gate >= 4:
        if "erosion_deposition" in mods:
            _call_first(
                mods["erosion_deposition"],
                ("build_erosion_deposition", "setup_erosion_deposition", "generate_erosion_deposition"),
                terrain_obj,
            )
        if "cross_section" in mods:
            cs_res = _call_first(
                mods["cross_section"],
                ("build_cross_section_system", "build_cross_section", "create_cross_section"),
            )
            if isinstance(cs_res, dict):
                panel_root = cs_res.get("panel_root")
        if panel_root is None:
            panel_root = bpy.data.objects.get("CrossSection_Panel_Root")
        if "materials" in mods and terrain_obj is not None:
            if hasattr(mods["materials"], "assign_terrain_materials"):
                mods["materials"].assign_terrain_materials(terrain_obj)
        report["gates"]["gate4"] = validate_gate4(scene)

    # Gate 5: Camera, 3-Point Daylight Studio Lighting, and Turkish Educational Labels
    if max_gate >= 5:
        cam_main = None
        if "camera_lighting" in mods:
            studio_res = _call_first(
                mods["camera_lighting"],
                ("build_studio", "setup_camera_and_lighting", "setup_studio", "create_camera_lighting"),
                scene,
                panel_root=panel_root,
            )
            if isinstance(studio_res, dict):
                cam_main = studio_res.get("cam_main")
        if cam_main is None:
            cam_main = bpy.data.objects.get("Cam_Main")
        if "educational_labels" in mods:
            _call_first(
                mods["educational_labels"],
                ("build_educational_labels", "create_educational_labels", "setup_labels"),
                scene,
                cam_main=cam_main,
                panel_root=panel_root,
            )
        if "materials" in mods and hasattr(mods["materials"], "assign_scene_materials"):
            mods["materials"].assign_scene_materials()
        report["gates"]["gate5"] = validate_gate5(scene)
    else:
        configure_basic_preview_studio(scene)

    # Optional milestone preview renders
    if preview_dir is not None:
        pdir = Path(preview_dir)
        pdir.mkdir(parents=True, exist_ok=True)
        rendered_previews = []
        for f, fname in CANONICAL_STAGE_RENDERS:
            out = render_still_png(scene, f, pdir / f"gate{max_gate}_{fname}", res_x=1280, res_y=720)
            rendered_previews.append(str(out))
        if max_gate >= 4:
            for tf in TRANSITION_CHECK_FRAMES:
                out = render_still_png(scene, tf, pdir / f"gate{max_gate}_transition_F{tf:03d}.png", res_x=960, res_y=540)
                rendered_previews.append(str(out))
            cam_cs = bpy.data.objects.get("Cam_CrossSection")
            if cam_cs is not None:
                for cf in (25, 150, 220):
                    out = render_still_png(scene, cf, pdir / f"gate{max_gate}_cross_section_F{cf:03d}.png", res_x=1280, res_y=720, camera=cam_cs)
                    rendered_previews.append(str(out))
        report["previews"] = rendered_previews

    # Gate 6: Final .blend + 1920x1080 PNG renders + optional MP4
    if save_blend:
        configure_mp4_settings(scene, PROJECT_ROOT / "animation" / "akarsu_vadisi.mp4")
        scene.frame_set(150)
        blend_path = save_packed_blend(PROJECT_ROOT / "blender" / "akarsu_vadisi.blend")
        report["blend_path"] = str(blend_path)

    if render_stages:
        renders_dir = PROJECT_ROOT / "renders"
        stage_files = []
        for f, fname in CANONICAL_STAGE_RENDERS:
            out = render_still_png(scene, f, renders_dir / fname, res_x=1920, res_y=1080)
            stage_files.append(str(out))
        report["stage_renders"] = stage_files
        # Restore MP4 output config after PNG renders if blend saved
        configure_mp4_settings(scene, PROJECT_ROOT / "animation" / "akarsu_vadisi.mp4")

    if render_mp4:
        mp4_path = configure_mp4_settings(scene, PROJECT_ROOT / "animation" / "akarsu_vadisi.mp4")
        bpy.ops.render.render(animation=True)
        report["mp4_path"] = str(mp4_path)

    return report


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Akarsu Vadisi 3D Simulation Pipeline")
    parser.add_argument("--gate", type=int, default=6, help="Highest gate to build (2..6)")
    parser.add_argument("--save", action="store_true", help="Save packed blender/akarsu_vadisi.blend")
    parser.add_argument("--render-stages", action="store_true", help="Render 4 canonical 1920x1080 PNGs")
    parser.add_argument("--render-mp4", action="store_true", help="Render 240-frame MP4 animation")
    parser.add_argument("--preview-dir", type=str, default=None, help="Optional directory for 720p gate previews")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli_args()
    try:
        res = build_scene(
            max_gate=args.gate,
            save_blend=args.save,
            render_stages=args.render_stages,
            render_mp4=args.render_mp4,
            preview_dir=args.preview_dir,
        )
        print("===MAIN_PIPELINE_REPORT_START===")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        print("===MAIN_PIPELINE_REPORT_END===")
    except Exception:
        traceback.print_exc()
        sys.exit(1)
