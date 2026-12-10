"""Master orchestration, idempotent dual-mode scene builder, validation, and rendering pipeline
for the 3D Blue Homeland Maritime Jurisdiction & Transboundary Water Management Lab
(Mavi Vatan Deniz Yetki Alanlari ve Sinirasan Sular Laboratuvari — COG.11.3.2).

Compatible with Blender 5.3.1 (headless CLI and live Blender execution).
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
import traceback
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

PROJECT_COLLECTIONS = (
    "COL_Terrain",
    "COL_MaviVatan",
    "COL_HavzaYapi",
    "COL_Labels",
    "COL_Studio",
)

MODULE_DEPENDENCY_ORDER = (
    "config",
    "materials",
    "terrain_dual",
    "maritime_zones",
    "basin_structures",
    "camera_lighting",
    "educational_labels",
)

CANONICAL_STAGE_RENDERS = (
    (25, "stage_01_mavi_vatan_batimetri.png"),
    (85, "stage_02_mavi_vatan_yetki_katmanlari.png"),
    (150, "stage_03_sinirasan_havza_kriz.png"),
    (220, "stage_04_surdurulebilir_su_kktc.png"),
)


def reload_modules(module_names: tuple[str, ...] = MODULE_DEPENDENCY_ORDER) -> dict[str, Any]:
    """Import and explicitly reload project modules in strict dependency order."""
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
    """Remove orphaned datablocks safely in Blender 5.3.1."""
    if hasattr(bpy.data, "orphans_purge"):
        for _ in range(4):
            removed = bpy.data.orphans_purge(
                do_local_ids=True, do_linked_ids=True, do_recursive=True
            )
            if not removed:
                break
        return
    for db in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.node_groups,
        bpy.data.actions,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.fonts,
        bpy.data.images,
    ):
        for block in list(db):
            if block.users == 0:
                db.remove(block)


def clean_scene(remove_default_objects: bool = True) -> None:
    """Idempotently clean all project collections, startup defaults, and orphans."""
    scene = bpy.context.scene

    for col_name in PROJECT_COLLECTIONS:
        col = bpy.data.collections.get(col_name)
        if col is not None:
            _remove_collection_recursive(col)

    if remove_default_objects:
        for obj in list(bpy.data.objects):
            if obj.name in {"Cube", "Light", "Camera"}:
                bpy.data.objects.remove(obj, do_unlink=True)
        default_col = bpy.data.collections.get("Collection")
        if default_col is not None and len(default_col.objects) == 0 and len(default_col.children) == 0:
            try:
                bpy.data.collections.remove(default_col)
            except Exception:
                pass

    if scene.world is not None and scene.world.name.startswith("World_"):
        w = scene.world
        scene.world = None
        if w.users == 0:
            bpy.data.worlds.remove(w)

    purge_orphans()

    for col_name in PROJECT_COLLECTIONS:
        ensure_collection(col_name)


def _call_first(mod: Any, candidates: tuple[str, ...], *args: Any, **kwargs: Any) -> Any:
    """Invoke the first available exported callable on a module."""
    for fn_name in candidates:
        fn = getattr(mod, fn_name, None)
        if callable(fn):
            return fn(*args, **kwargs)
    raise AttributeError(f"Module '{mod.__name__}' exposes none of {candidates}")


def configure_preview_studio(scene: bpy.types.Scene) -> None:
    """Minimal fallback studio for early terrain/mode build checks before camera_lighting.py runs."""
    col = ensure_collection("COL_Studio")
    if bpy.data.objects.get("Cam_Main") is None:
        cam_data = bpy.data.cameras.new("Cam_Main")
        cam_data.lens = 70.0
        cam_data.clip_start = 0.1
        cam_data.clip_end = 250.0
        cam_obj = bpy.data.objects.new("Cam_Main", cam_data)
        col.objects.link(cam_obj)
        cam_obj.location = Vector((36.0, -66.0, 48.0))
        direction = Vector((2.6, 1.0, 1.0)) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_obj

    if not any(o.type == "LIGHT" for o in bpy.data.objects):
        sun_data = bpy.data.lights.new("Sun_Preview", type="SUN")
        sun_data.energy = 3.2
        sun_data.angle = math.radians(3.0)
        sun_obj = bpy.data.objects.new("Sun_Preview", sun_data)
        col.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(52.0), math.radians(15.0), math.radians(-35.0))

    scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 32
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"


def validate_scene(scene: bpy.types.Scene, max_gate: int) -> dict[str, Any]:
    """Validate dual-mode terrains, maritime & basin structures, studio camera, fonts, and frustum."""
    report: dict[str, Any] = {"ok": True, "errors": [], "checks": {}}

    # 1. Dual Terrain check
    t_checks: dict[str, Any] = {}
    for tname, vis_f, hid_f in (
        ("Terrain_MaviVatan", 25, 150),
        ("Terrain_SinirasanHavza", 150, 25),
    ):
        tobj = bpy.data.objects.get(tname)
        if tobj is None or tobj.type != "MESH":
            report["ok"] = False
            report["errors"].append(f"{tname} mesh missing")
            continue
        mesh = tobj.data
        zs = [v.co.z for v in mesh.vertices]
        top_nz = [p.normal.z for p in mesh.polygons if abs(p.normal.z) > 0.25 and p.center.z > -2.55]
        downward_top = sum(1 for nz in top_nz if nz < 0.0)
        scene.frame_set(vis_f)
        vis_ok = not tobj.hide_render
        scene.frame_set(hid_f)
        hid_ok = tobj.hide_render
        t_checks[tname] = {
            "verts": len(mesh.vertices),
            "polys": len(mesh.polygons),
            "z_bounds": [round(min(zs), 4), round(max(zs), 4)],
            "material_slots": len(mesh.materials),
            "downward_top_polys": downward_top,
            "visible_in_mode": vis_ok,
            "hidden_off_mode": hid_ok,
        }
        if downward_top > 0:
            report["ok"] = False
            report["errors"].append(f"{tname} has {downward_top} inverted top normals")
        if not vis_ok or not hid_ok:
            report["ok"] = False
            report["errors"].append(f"{tname} visibility switching failed (vis={vis_ok}, hid={hid_ok})")
    report["checks"]["terrains"] = t_checks

    # 2. Mavi Vatan Maritime Zones check
    if max_gate >= 3:
        col_mv = bpy.data.collections.get("COL_MaviVatan")
        mv_objs = list(col_mv.all_objects) if col_mv else []
        report["checks"]["mavi_vatan"] = {
            "object_count": len(mv_objs),
            "has_ocean": bpy.data.objects.get("Ocean_Water_Block") is not None,
            "has_panel_batimetri": bpy.data.objects.get("Panel_Batimetri_Root") is not None,
            "has_kita_sahanligi": bpy.data.objects.get("Zone_Kita_Sahanligi") is not None,
            "has_meb": bpy.data.objects.get("Zone_MEB") is not None,
        }
        if len(mv_objs) == 0:
            report["ok"] = False
            report["errors"].append("COL_MaviVatan is empty")

    # 3. Basin Structures & KKTC Pipeline check
    if max_gate >= 4:
        col_hv = bpy.data.collections.get("COL_HavzaYapi")
        hv_objs = list(col_hv.all_objects) if col_hv else []
        report["checks"]["havza_yapi"] = {
            "object_count": len(hv_objs),
            "has_panel_havza": bpy.data.objects.get("Panel_Havza_Root") is not None,
            "has_kktc_pipeline": any("KKTC" in o.name for o in hv_objs),
            "has_border": any("Sinir" in o.name for o in hv_objs),
        }
        if len(hv_objs) == 0:
            report["ok"] = False
            report["errors"].append("COL_HavzaYapi is empty")

    # 4. Studio, Fonts & Label Frustum check
    if max_gate >= 5:
        cam_main = bpy.data.objects.get("Cam_Main")
        if cam_main is None:
            report["ok"] = False
            report["errors"].append("Cam_Main missing")
        else:
            scene.frame_set(1)
            loc1 = cam_main.matrix_world.translation.copy()
            scene.frame_set(240)
            loc240 = cam_main.matrix_world.translation.copy()
            if (loc1 - loc240).length > 1e-5:
                report["ok"] = False
                report["errors"].append("Cam_Main moved between Frame 1 and Frame 240")

            font_objs = [o for o in bpy.data.objects if o.type == "FONT"]
            bfont_objs = [o.name for o in font_objs if o.data.font is None or o.data.font.name == "Bfont"]
            if bfont_objs:
                report["ok"] = False
                report["errors"].append(f"FONT objects using Bfont (breaks Turkish chars): {bfont_objs}")

            col_labels = bpy.data.collections.get("COL_Labels")
            label_fonts = [o for o in (col_labels.all_objects if col_labels else []) if o.type == "FONT"]
            frame_checks: dict[str, Any] = {}
            for f, _ in CANONICAL_STAGE_RENDERS:
                scene.frame_set(f)
                bpy.context.view_layer.update()
                visible = []
                clipped = []
                for obj in label_fonts:
                    if obj.hide_render or max(obj.scale) < 0.05:
                        continue
                    parent = obj.parent
                    if parent and (parent.hide_render or max(parent.scale) < 0.05):
                        continue
                    visible.append(obj.name)
                    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
                    coords = [world_to_camera_view(scene, cam_main, p) for p in corners]
                    min_x, max_x = min(c.x for c in coords), max(c.x for c in coords)
                    min_y, max_y = min(c.y for c in coords), max(c.y for c in coords)
                    if min_x < 0.01 or max_x > 0.99 or min_y < 0.01 or max_y > 0.99:
                        clipped.append({
                            "name": obj.name,
                            "ndc_x": [round(min_x, 3), round(max_x, 3)],
                            "ndc_y": [round(min_y, 3), round(max_y, 3)],
                        })
                frame_checks[str(f)] = {"visible_labels": visible, "clipped": clipped}
                if clipped:
                    report["ok"] = False
                    report["errors"].append(f"Frame {f}: Clipped labels {clipped}")

            report["checks"]["studio_labels"] = {
                "cam_main_lens": round(cam_main.data.lens, 2),
                "has_cam_profile": bpy.data.objects.get("Cam_Profile") is not None,
                "total_font_objects": len(font_objs),
                "bfont_count": len(bfont_objs),
                "frames": frame_checks,
            }

    return report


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
    """Configure Blender 5.3.1 H.264/MP4 RGB output on scene."""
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
    """Pack external resources (e.g. Turkish TTF fonts) and save the .blend file."""
    out_path = Path(filepath) if filepath else (PROJECT_ROOT / "blender" / "mavi_vatan_su_yonetimi.blend")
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
    preview_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the full idempotent dual-mode build pipeline up to `max_gate`."""
    scene = bpy.context.scene
    clean_scene(remove_default_objects=True)
    mods = reload_modules()

    cfg = mods.get("config")
    if cfg is None:
        raise RuntimeError("config.py is missing — cannot run pipeline.")

    scene.frame_start = getattr(cfg, "FRAME_START", 1)
    scene.frame_end = getattr(cfg, "FRAME_END", 240)
    scene.render.fps = getattr(cfg, "FPS", 24)

    # 1. Materials first so all geometry builders bind final PBR shaders directly
    if "materials" in mods:
        _call_first(mods["materials"], ("build_all_materials", "create_all_materials", "setup_materials"))

    # 2. Dual Terrain Blocks (Mavi Vatan F1..120 + Sinirasan Havza F121..240)
    terrain_res = None
    if max_gate >= 2 and "terrain_dual" in mods:
        terrain_res = _call_first(
            mods["terrain_dual"],
            ("build_dual_terrains", "build_terrains", "create_dual_terrains"),
        )

    # 3. Mode A: Mavi Vatan Maritime Zones, Vessels & Bathymetry Profile Panel (F1..120)
    panel_batimetri = None
    if max_gate >= 3 and "maritime_zones" in mods:
        mv_res = _call_first(
            mods["maritime_zones"],
            ("build_maritime_zones", "build_mavi_vatan", "create_maritime_zones"),
        )
        if isinstance(mv_res, dict):
            panel_batimetri = mv_res.get("panel_root")
    if panel_batimetri is None:
        panel_batimetri = bpy.data.objects.get("Panel_Batimetri_Root")

    # 4. Mode B: Transboundary Basin Dam/HES, River, Border, KKTC Pipeline & Discharge Panel (F121..240)
    panel_havza = None
    if max_gate >= 4 and "basin_structures" in mods:
        hv_res = _call_first(
            mods["basin_structures"],
            ("build_basin_structures", "build_havza_structures", "create_basin_structures"),
        )
        if isinstance(hv_res, dict):
            panel_havza = hv_res.get("panel_root")
    if panel_havza is None:
        panel_havza = bpy.data.objects.get("Panel_Havza_Root")

    panel_root = panel_batimetri or panel_havza

    # Ensure all newly created object matrix_world transforms are evaluated before studio/labels!
    bpy.context.view_layer.update()

    # 5. Studio Camera, Mediterranean Daylight Lighting & Dual-Mode Turkish Educational Labels
    if max_gate >= 5:
        cam_main = None
        if "camera_lighting" in mods:
            studio_res = _call_first(
                mods["camera_lighting"],
                ("build_studio", "setup_camera_and_lighting", "setup_studio"),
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
        if "materials" in mods:
            if hasattr(mods["materials"], "assign_dual_terrain_materials"):
                if isinstance(terrain_res, tuple) and len(terrain_res) == 2:
                    mods["materials"].assign_dual_terrain_materials(terrain_res[0], terrain_res[1])
                elif isinstance(terrain_res, dict):
                    mods["materials"].assign_dual_terrain_materials(
                        terrain_res.get("mavi_vatan"), terrain_res.get("havza")
                    )
                else:
                    mods["materials"].assign_dual_terrain_materials(
                        bpy.data.objects.get("Terrain_MaviVatan"),
                        bpy.data.objects.get("Terrain_SinirasanHavza"),
                    )
            if hasattr(mods["materials"], "assign_scene_materials"):
                mods["materials"].assign_scene_materials()
    else:
        configure_preview_studio(scene)

    report = validate_scene(scene, max_gate)
    report["max_gate"] = max_gate

    if preview_dir is not None:
        pdir = Path(preview_dir)
        pdir.mkdir(parents=True, exist_ok=True)
        previews = []
        for f, fname in CANONICAL_STAGE_RENDERS:
            out = render_still_png(scene, f, pdir / f"gate{max_gate}_{fname}", res_x=1280, res_y=720)
            previews.append(str(out))
        cam_prof = bpy.data.objects.get("Cam_Profile")
        if cam_prof is not None:
            for f in (25, 85, 150, 220):
                out = render_still_png(scene, f, pdir / f"gate{max_gate}_profile_F{f:03d}.png", res_x=960, res_y=540, camera=cam_prof)
                previews.append(str(out))
        report["previews"] = previews

    if save_blend:
        scene.frame_set(85)
        blend_path = save_packed_blend(PROJECT_ROOT / "blender" / "mavi_vatan_su_yonetimi.blend")
        report["blend_path"] = str(blend_path)

    if render_stages:
        renders_dir = PROJECT_ROOT / "renders"
        stage_files = []
        for f, fname in CANONICAL_STAGE_RENDERS:
            out = render_still_png(scene, f, renders_dir / fname, res_x=1920, res_y=1080)
            stage_files.append(str(out))
        report["stage_renders"] = stage_files

    return report


def _parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Mavi Vatan & Sinirasan Sular 3D Simulation Pipeline")
    parser.add_argument("--gate", type=int, default=6, help="Highest gate to build (2..6)")
    parser.add_argument("--save", action="store_true", help="Save packed blender/mavi_vatan_su_yonetimi.blend")
    parser.add_argument("--render-stages", action="store_true", help="Render 4 canonical 1920x1080 PNGs")
    parser.add_argument("--preview-dir", type=str, default=None, help="Optional directory for gate previews")
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli_args()
    try:
        res = build_scene(
            max_gate=args.gate,
            save_blend=args.save,
            render_stages=args.render_stages,
            preview_dir=args.preview_dir,
        )
        print("===MAVI_VATAN_MAIN_REPORT_START===")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        print("===MAVI_VATAN_MAIN_REPORT_END===")
    except Exception:
        traceback.print_exc()
        sys.exit(1)
