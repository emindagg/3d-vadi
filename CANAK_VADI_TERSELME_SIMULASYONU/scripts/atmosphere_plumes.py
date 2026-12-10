"""
atmosphere_plumes.py — Dynamic 3D Smokestack Plumes, Basin Smog Blanket, Thermal Inversion Cap,
Katabatic & Upper-Wind Arrows, and Live 3D T–Z Atmospheric Sounding Panel.

Builds and animates all meteorological & air-quality geometry inside `COL_Atmosphere`
for CANAK_VADI_TERSELME_SIMULASYONU (11. Sınıf Coğrafya · 5. Ünite · COĞ.11.5.5),
synchronized 100% natively across Frames 1–240 (24 FPS, canonical frames 25, 85, 150, 220):

1. Dynamic 3D Smokestack Plumes (`Plume_Stack_0..3`, 33 sequential Shape Keys + clean UVs):
   - S1 (Normal Gündüz): Buoyant convective rise soaring well above mountain rim.
   - S2 (Akşam / Katabatik Soğuma): Decelerates at emerging ~520 m cap and spreads horizontally.
   - S3 (Şiddetli Terselme Kapanı): Hits warm ~580 m inversion lid hard, flattening sideways
     across the entire city directly beneath `Inversion_Lid_Dome`.
   - S4 (Rüzgârla Dağılma): Sweeps downwind through & over the `+X` mountain saddle/pass.
2. Basin Smog Blanket (`Basin_Smog_Layer`, 33 sequential Shape Keys + visibility/scale sync):
   - 3 stacked softly billowing basin-conforming volumetric haze strata pooling over industry &
     city in S2–S3, completely hidden in S1 and dissipated in S4.
3. Thermal Inversion Cap (`Inversion_Lid_Dome` + `Inversion_Lid_Rim`, 33 sequential Shape Keys):
   - Terrain-contour-conforming translucent warm-amber dome spanning the bowl at `z_lid` with a
     glowing perimeter rim & delicate isotherm lattice (hidden S1, emerging S2, bold S3, lifting/fading S4).
4. Katabatic Cold-Air Arrows (`Katabatic_Arrow_0..7`) & Warm-Lid / Flushing Wind Arrows (`WarmLid_Arrow_0..5`):
   - Curved 3D beveled cyan-blue downslope arrows following all 8 radial mountain gullies (active S2–S3).
   - Warm amber-orange arrows visualizing upper dispersion (S1), warm capping air aloft (S2–S3),
     and strong 26 km/sa basin-flushing winds sweeping out the `+X` saddle (S4).
5. Live 3D `T–Z` Atmospheric Sounding & Inversion Profile Panel (`ProfileTZ_Panel_Root`):
   - Positioned at `@studio`-verified upper-right transform (`get_panel_transform()` exported for
     `camera_lighting.py` and `educational_labels.py`).
   - Features basin elevation silhouette, `0–1500 m` & `-5°C..+25°C` grid/axes, dashed normal
     lapse slope guide, animated cold-air pool & warm inversion cap bands, live 33-SK `T–Z` curve
     bending sharply rightward in S3 (`-2.5°C -> +7.8°C`), live floor/lid dot markers, and verified
     Unicode Turkish typography (`segoeuib.ttf`, zero `Bfont`).

Compatible with Blender 5.3.1 (Slotted Actions safe; zero deprecated mesh/animation APIs).
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from bpy_extras import anim_utils
import numpy as np
from mathutils import Euler, Vector

import config


# =============================================================================
# 1. SHARED PANEL TRANSFORM & T–Z DIAGRAM LAYOUT CONSTANTS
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
    """Return exact world-space framing & orthonormal basis of `ProfileTZ_Panel_Root`.

    Consumed by `camera_lighting.py` (for orthographic `Cam_ProfileTZ`) and
    `educational_labels.py` (to anchor the `Sıcaklık–Yükseklik (T–Z) Profili` title directly above).
    """
    loc = tuple(float(v) for v in PANEL_CONFIG["location"])
    rot_z_deg = float(PANEL_CONFIG["rot_z_deg"])
    rot_z_rad = float(PANEL_CONFIG["rot_z_rad"])
    width = float(PANEL_CONFIG["width"])
    height = float(PANEL_CONFIG["height"])

    # Local -Y front face normal rotated by +rot_z around +Z:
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


# T–Z panel local plot bounds (panel spans X in [-3.90, +3.90], Z in [-2.50, +2.50])
PLOT_X_MIN = -2.35
PLOT_X_MAX = +3.42
PLOT_Z_MIN = -1.32
PLOT_Z_MAX = +1.96

TEMP_MIN_C = -5.0
TEMP_MAX_C = +25.0
ALT_MIN_M = 0.0
ALT_MAX_M = 1500.0
N_TZ_SAMPLES = 65

# Distinct front-to-back local Y planes (local -Y faces Cam_Main; strictly zero Z-fighting)
Y_BACKING_FRONT = 0.000
Y_BACKING_BACK = +0.140
Y_HIDDEN_BEHIND = +0.055
Y_BASIN_SIL = -0.012
Y_COLD_POOL = -0.018
Y_INV_BAND = -0.024
Y_GRID = -0.030
Y_REF_LINE = -0.036
Y_CURVE = -0.044
Y_MARKERS = -0.050
Y_TEXT = -0.054


# =============================================================================
# 2. BLENDER 5.3.1 SLOTTED-ACTIONS, COLLECTION, FONT & MATERIAL HELPERS
# =============================================================================

def _get_action_fcurves(anim_data: Optional[bpy.types.AnimData]):
    """Retrieve F-curves safely in Blender 5.3.1 Slotted Actions (never calls removed action.fcurves)."""
    if anim_data is None or anim_data.action is None:
        return []
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None:
            return cb.fcurves
    return getattr(anim_data.action, "fcurves", [])


def _set_fcurve_interpolation(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> int:
    """Enforce keyframe interpolation on Slotted-Action F-curves."""
    updated = 0
    for fc in _get_action_fcurves(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


def _shape_key_weights_at_u(u: float, num_steps: int = config.NUM_STEPS) -> List[float]:
    """Triangular partition-of-unity weights (at most 2 adjacent non-zero keys summing to 1.0)."""
    s = max(0.0, min(1.0, float(u))) * float(num_steps - 1)
    return [max(0.0, 1.0 - abs(s - float(k))) for k in range(num_steps)]


def _animate_sequential_shape_keys(
    obj: bpy.types.Object,
    num_steps: int = config.NUM_STEPS,
    key_prefix: str = "SK_",
) -> int:
    """Drive 33 sequential Shape Keys natively across Frames 1–240 with zero Bezier ringing."""
    sk = obj.data.shape_keys
    sk.use_relative = True
    sk.animation_data_clear()

    sample_frames = config.get_timeline_sample_frames()
    boundary_frames = {config.FRAME_START, 42, 66, 107, 131, 172, 196, config.FRAME_END}
    weight_table = [_shape_key_weights_at_u(config.u_at_frame(f), num_steps) for f in sample_frames]
    n_samples = len(sample_frames)
    total_kf = 0

    for k in range(num_steps):
        kb = sk.key_blocks[f"{key_prefix}{k:02d}"]
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        for idx, frame in enumerate(sample_frames):
            w = weight_table[idx][k]
            prev_w = weight_table[idx - 1][k] if idx > 0 else 0.0
            next_w = weight_table[idx + 1][k] if idx + 1 < n_samples else 0.0
            if w > 0.0 or prev_w > 0.0 or next_w > 0.0 or frame in boundary_frames:
                kb.value = w
                kb.keyframe_insert(data_path="value", frame=frame)
                total_kf += 1

    _set_fcurve_interpolation(sk.animation_data, interpolation="LINEAR")
    return total_kf


def _get_or_create_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    elif col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    return col


def _clear_collection(col: bpy.types.Collection) -> None:
    """Idempotently remove all existing objects & orphaned data in `COL_Atmosphere`."""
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


def _disable_shadow_casting(obj: bpy.types.Object) -> None:
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False


def _assign_single_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def _load_turkish_font(bold: bool = True) -> Optional[bpy.types.VectorFont]:
    """Load verified Windows Unicode TTF font supporting Turkish characters (never Bfont)."""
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


def _get_or_create_material(
    name: str,
    rgba: Tuple[float, float, float, float],
    roughness: float = 0.55,
    alpha: float = 1.0,
    emission_rgba: Optional[Tuple[float, float, float, float]] = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Fetch final material built by `materials.py` or create a clean Blender 5.3.1 fallback."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(name=name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bc = bsdf.inputs.get("Base Color")
        if bc is not None:
            bc.default_value = rgba
        rg = bsdf.inputs.get("Roughness")
        if rg is not None:
            rg.default_value = roughness
        al = bsdf.inputs.get("Alpha")
        if al is not None:
            al.default_value = alpha
        if emission_strength > 0.0:
            ec = bsdf.inputs.get("Emission Color")
            es = bsdf.inputs.get("Emission Strength")
            if ec is not None:
                ec.default_value = emission_rgba or rgba
            if es is not None:
                es.default_value = emission_strength
    if alpha < 0.999 and hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass
    return mat


def _resolve_materials() -> Dict[str, bpy.types.Material]:
    """Resolve all 14 locked atmosphere & T–Z panel material names with PBR fallbacks."""
    m = config.MAT_NAMES
    c = config.COLORS_LINEAR
    return {
        "plume_smoke": _get_or_create_material(
            m["plume_smoke"], c["plume_smoke"], roughness=0.92, alpha=0.68
        ),
        "basin_smog": _get_or_create_material(
            m["basin_smog"], c["smog_amber"], roughness=0.95, alpha=0.42
        ),
        "inversion_lid": _get_or_create_material(
            m["inversion_lid"],
            c["inversion_lid"],
            roughness=0.25,
            alpha=0.32,
            emission_rgba=c["inversion_lid"],
            emission_strength=0.65,
        ),
        "inversion_rim": _get_or_create_material(
            m["inversion_rim"],
            c["inversion_lid"],
            roughness=0.28,
            emission_rgba=c["inversion_lid"],
            emission_strength=1.8,
        ),
        "katabatic_arrow": _get_or_create_material(
            m["katabatic_arrow"],
            c["katabatic_blue"],
            roughness=0.30,
            emission_rgba=c["katabatic_blue"],
            emission_strength=0.85,
        ),
        "warm_lid_arrow": _get_or_create_material(
            m["warm_lid_arrow"],
            c["warm_wind_orange"],
            roughness=0.30,
            emission_rgba=c["warm_wind_orange"],
            emission_strength=0.85,
        ),
        "profile_backing": _get_or_create_material(
            m["profile_backing"],
            (0.92, 0.93, 0.95, 1.0),
            roughness=0.62,
            emission_rgba=(0.92, 0.93, 0.95, 1.0),
            emission_strength=0.28,
        ),
        "profile_border": _get_or_create_material(
            m["profile_border"],
            (0.035, 0.050, 0.075, 1.0),
            roughness=0.42,
        ),
        "profile_grid": _get_or_create_material(
            m["profile_grid"],
            (0.28, 0.34, 0.42, 1.0),
            roughness=0.55,
            emission_rgba=(0.28, 0.34, 0.42, 1.0),
            emission_strength=0.14,
        ),
        "profile_text": _get_or_create_material(
            m["profile_text"],
            (0.025, 0.035, 0.055, 1.0),
            roughness=0.40,
            emission_rgba=(0.025, 0.035, 0.055, 1.0),
            emission_strength=0.06,
        ),
        "profile_basin_fill": _get_or_create_material(
            m["profile_basin_fill"],
            (0.46, 0.49, 0.52, 1.0),
            roughness=0.78,
            emission_rgba=(0.46, 0.49, 0.52, 1.0),
            emission_strength=0.12,
        ),
        "profile_cold_pool": _get_or_create_material(
            m["profile_cold_pool"],
            (0.20, 0.56, 0.88, 1.0),
            roughness=0.50,
            alpha=0.38,
            emission_rgba=(0.20, 0.56, 0.88, 1.0),
            emission_strength=0.30,
        ),
        "profile_inv_band": _get_or_create_material(
            m["profile_inv_band"],
            c["inversion_lid"],
            roughness=0.45,
            alpha=0.52,
            emission_rgba=c["inversion_lid"],
            emission_strength=0.55,
        ),
        "profile_curve": _get_or_create_material(
            m["profile_curve"],
            (0.84, 0.09, 0.06, 1.0),
            roughness=0.32,
            emission_rgba=(0.92, 0.14, 0.08, 1.0),
            emission_strength=0.85,
        ),
    }


def _find_basin_contour_radii(z_target: float, angles: np.ndarray, r_ell_cap: float = 1.26) -> np.ndarray:
    """Solve radial distance `r_ell(theta)` where basin terrain reaches `z_target` (vectorized bisection)."""
    n_ang = len(angles)
    cos_a = np.cos(angles)
    sin_a = np.sin(angles)

    lo = np.full(n_ang, 0.78, dtype=np.float64)
    hi = np.full(n_ang, 2.05, dtype=np.float64)

    for _ in range(14):
        mid = 0.5 * (lo + hi)
        px = np.clip(config.BASIN_SEMI_X * mid * cos_a, config.X_MIN + 0.15, config.X_MAX - 0.15)
        py = np.clip(config.BASIN_SEMI_Y * mid * sin_a, config.Y_MIN + 0.15, config.Y_MAX - 0.15)
        zt = config.evaluate_basin_dem(px, py)["z_terrain"]
        higher = zt >= z_target
        hi = np.where(higher, mid, hi)
        lo = np.where(higher, lo, mid)

    r_solved = 0.5 * (lo + hi)
    # Clamp cleanly across the lower +X eastern saddle so basin-interior sheets never spill off the block
    r_clamped = np.minimum(r_solved, r_ell_cap)
    # Smooth slightly across neighbors for crisp organic contour rings
    k = np.array([0.15, 0.20, 0.30, 0.20, 0.15], dtype=np.float64)
    padded = np.concatenate([r_clamped[-2:], r_clamped, r_clamped[:2]])
    return np.convolve(padded, k, mode="valid")


# =============================================================================
# 3. DYNAMIC 3D SMOKESTACK PLUMES (`Plume_Stack_0..3`)
# =============================================================================

PLUME_N_LEN = 40
PLUME_N_RAD = 16


def _build_plume_topology(n_len: int = PLUME_N_LEN, n_rad: int = PLUME_N_RAD) -> Tuple[List[Tuple[int, ...]], np.ndarray]:
    """Build closed tubular plume mesh topology (ring stations + tapered nose tip) and UV array."""
    faces: List[Tuple[int, ...]] = []
    # Bottom cap at stack mouth (reversed winding for -Z normal)
    faces.append(tuple(reversed(range(n_rad))))
    # Quad rings along plume length
    for i in range(n_len - 1):
        r0 = i * n_rad
        r1 = (i + 1) * n_rad
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            faces.append((r0 + j, r0 + jn, r1 + jn, r1 + j))
    # Tip fan to final nose vertex
    tip_idx = n_len * n_rad
    last_r = (n_len - 1) * n_rad
    for j in range(n_rad):
        jn = (j + 1) % n_rad
        faces.append((last_r + j, last_r + jn, tip_idx))

    # Vertex UVs: U around circumference [0..1], V along plume length [0..1]
    uvs = np.empty((tip_idx + 1, 2), dtype=np.float32)
    for i in range(n_len):
        v_coord = i / float(max(n_len - 1, 1))
        for j in range(n_rad):
            uvs[i * n_rad + j, 0] = j / float(n_rad)
            uvs[i * n_rad + j, 1] = v_coord
    uvs[tip_idx, 0] = 0.5
    uvs[tip_idx, 1] = 1.0
    return faces, uvs


def _eval_plume_coords(stack: Dict[str, float], u: float) -> np.ndarray:
    """Evaluate 3D vertex coordinates of a single smokestack plume at cycle parameter `u`."""
    sid = int(stack["id"])
    sx = float(stack["x"])
    sy = float(stack["y"])
    z_top = float(stack["z_top"])
    r_top = float(stack["r_top"])

    atm = config.evaluate_atmosphere(u)
    inv = float(atm["inversion_strength"])
    wind = float(atm["wind_kmh"])
    z_lid = float(atm["z_lid_bu"])

    inv_cap = config.smootherstep_scalar(0.10, 0.55, inv)
    strong_inv = config.smootherstep_scalar(0.45, 0.90, inv)
    flush_wind = config.smootherstep_scalar(15.0, 25.0, wind)

    s = np.linspace(0.0, 1.0, PLUME_N_LEN, dtype=np.float64)
    # Centerline elevation Z(s):
    #   S1: buoyant free rise soaring high above alpine rim (Z ~ 4.35-4.70 BU)
    #   S2-S3: steep chimney rise then crisp horizontal flattening strictly under `z_lid`!
    #   S4: diagonal downwind stream sweeping cleanly over the +X eastern mountain pass!
    z_peak_free = (4.62 - 0.14 * sid) - 1.48 * flush_wind
    z_pow = 0.74 + 0.18 * flush_wind
    z_free = (z_top - 0.02) + (z_peak_free - z_top) * np.power(s, z_pow)

    z_ceil = min(z_lid - 0.21, 1.44) - 0.025 * sid
    z_capped = (z_top - 0.02) + (z_ceil - z_top) * (1.0 - np.exp(-7.5 * s))
    cz = (1.0 - inv_cap) * z_free + inv_cap * z_capped

    # Longitudinal X drift (always generally eastward toward city & +X wind pass)
    dx_free = (2.85 + 0.25 * (sid % 2)) + 6.35 * flush_wind
    dx_cap = (3.75 + 0.28 * (sid % 2)) + 1.95 * strong_inv
    dx_total = (1.0 - inv_cap) * dx_free + inv_cap * dx_cap
    x_pow = (1.35 * (1.0 - flush_wind) + 0.94 * flush_wind) * (1.0 - inv_cap) + 1.02 * inv_cap
    cx = sx + dx_total * np.power(s, x_pow)

    # Transverse Y fanning (broadens across city in S3; funnels neatly through +X saddle at Y~0 in S4)
    spread_y_offsets = (+0.52, +0.16, -0.22, -0.58)
    dy_s1 = 0.18 * spread_y_offsets[sid]
    dy_s3 = 1.15 * spread_y_offsets[sid]
    # In S4 steer cleanly toward the sheltered eastern saddle centered around Y = 0
    dy_s4 = -0.68 * sy + 0.26 * spread_y_offsets[sid]
    dy_free = (1.0 - flush_wind) * dy_s1 + flush_wind * dy_s4
    dy_cap = 0.55 * dy_s1 + (0.45 + 0.55 * strong_inv) * dy_s3
    dy_total = (1.0 - inv_cap) * dy_free + inv_cap * dy_cap
    meander = (0.09 + 0.07 * inv_cap) * np.sin(5.2 * s + sid * 1.65) * config.smootherstep(0.08, 0.35, s)
    cy = sy + dy_total * np.power(s, 1.15) + meander

    # Compute local cross-section radii (anisotropic pancake flattening under inversion lid!)
    billow = 1.0 + 0.15 * np.sin(15.5 * s + sid * 2.1) * config.smootherstep(0.06, 0.28, s)
    tip_taper = 1.0 - 0.52 * config.smootherstep(0.80, 1.0, s)
    growth = np.power(s, 0.72)

    r0 = r_top * 0.88
    r_iso = r0 + (0.42 - 0.06 * flush_wind) * growth
    r_horiz_cap = r0 + (0.48 + 0.20 * strong_inv) * growth
    r_vert_cap = r0 + (0.105 + 0.025 * strong_inv) * np.power(s, 0.58)

    r_horiz = ((1.0 - inv_cap) * r_iso + inv_cap * r_horiz_cap) * billow * tip_taper
    r_vert = ((1.0 - inv_cap) * r_iso + inv_cap * r_vert_cap) * billow * tip_taper
    # Lock mouth ring tightly inside stack flue
    r_horiz[0] = r0
    r_vert[0] = r0

    # Strict terrain clearance guard along downwind plume body (zero mountain/saddle clipping!)
    cx_clamped = np.clip(cx, config.X_MIN + 0.12, config.X_MAX - 0.12)
    cy_clamped = np.clip(cy, config.Y_MIN + 0.12, config.Y_MAX - 0.12)
    z_ground = config.evaluate_basin_dem(cx_clamped, cy_clamped)["z_terrain"]
    clear_mask = s > 0.08
    cz = np.where(clear_mask, np.maximum(cz, z_ground + r_vert + 0.10), cz)

    # Orthonormal Frenet-like frames along plume centerline
    tx = np.gradient(cx)
    ty = np.gradient(cy)
    tz = np.gradient(cz)
    t_len = np.maximum(np.sqrt(tx * tx + ty * ty + tz * tz), 1e-8)
    tx /= t_len
    ty /= t_len
    tz /= t_len

    # Horizontal lateral right-vector B = normalize(T x world_Z), falling back to (0, 1, 0) when vertical
    bx = ty
    by = -tx
    bz = np.zeros_like(tx)
    b_len = np.hypot(bx, by)
    vert_mask = b_len < 0.08
    bx = np.where(vert_mask, 0.0, bx / np.maximum(b_len, 1e-8))
    by = np.where(vert_mask, 1.0, by / np.maximum(b_len, 1e-8))

    # Upward normal N = B x T (lies cleanly in vertical plane of plume)
    nx = by * tz - bz * ty
    ny = bz * tx - bx * tz
    nz = bx * ty - by * tx
    n_len = np.maximum(np.sqrt(nx * nx + ny * ny + nz * nz), 1e-8)
    nx /= n_len
    ny /= n_len
    nz /= n_len

    # Assemble all (PLUME_N_LEN * PLUME_N_RAD + 1) vertices
    ang = np.linspace(0.0, 2.0 * math.pi, PLUME_N_RAD, endpoint=False, dtype=np.float64)
    ca = np.cos(ang)[None, :]  # (1, N_RAD)
    sa = np.sin(ang)[None, :]  # (1, N_RAD)

    # Subtle asymmetric upper puffiness along circumference
    lobe = 1.0 + 0.07 * np.cos(3.0 * ang[None, :] + 7.0 * s[:, None] + sid) * config.smootherstep(0.08, 0.30, s[:, None])

    off_h = (r_horiz[:, None] * lobe) * ca
    off_v = (r_vert[:, None] * lobe) * sa

    px = cx[:, None] + off_h * bx[:, None] + off_v * nx[:, None]
    py = cy[:, None] + off_h * by[:, None] + off_v * ny[:, None]
    pz = cz[:, None] + off_h * bz[:, None] + off_v * nz[:, None]

    coords = np.empty((PLUME_N_LEN * PLUME_N_RAD + 1, 3), dtype=np.float32)
    coords[:-1, 0] = px.ravel()
    coords[:-1, 1] = py.ravel()
    coords[:-1, 2] = pz.ravel()

    # Rounded nose cap slightly ahead of final ring
    tip_ext = 0.22 * r_horiz[-1]
    coords[-1, 0] = float(cx[-1] + tip_ext * tx[-1])
    coords[-1, 1] = float(cy[-1] + tip_ext * ty[-1])
    coords[-1, 2] = float(cz[-1] + tip_ext * tz[-1])
    return coords


def build_smokestack_plumes(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build 4 synchronized 33-step Shape-Keyed 3D smokestack plumes (`Plume_Stack_0..3`)."""
    stacks = config.get_industrial_layout()["smokestacks"]
    faces, uvs = _build_plume_topology(PLUME_N_LEN, PLUME_N_RAD)
    num_steps = config.NUM_STEPS
    plume_objs: List[bpy.types.Object] = []

    for st in stacks:
        sid = int(st["id"])
        name = f"Plume_Stack_{sid}"
        co0 = _eval_plume_coords(st, 0.0)

        mesh = bpy.data.meshes.new(f"{name}_Mesh")
        mesh.from_pydata(co0.tolist(), [], faces)

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv_layer = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            f.smooth = True
            for loop in f.loops:
                vi = loop.vert.index
                loop[uv_layer].uv = (float(uvs[vi, 0]), float(uvs[vi, 1]))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        _assign_single_material(obj, mats["plume_smoke"])
        _disable_shadow_casting(obj)

        obj["num_shape_steps"] = num_steps
        obj.shape_key_add(name="Basis", from_mix=False)
        for k in range(num_steps):
            u_k = config.STEP_U_VALUES[k]
            ck = co0 if k == 0 else _eval_plume_coords(st, u_k)
            kb = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
            kb.data.foreach_set("co", ck.ravel())

        mesh.update()
        _animate_sequential_shape_keys(obj, num_steps=num_steps)
        plume_objs.append(obj)

    return plume_objs


# =============================================================================
# 4. BASIN SMOG BLANKET (`Basin_Smog_Layer`)
# =============================================================================

SMOG_LAYERS = 2
SMOG_N_RAD = 12
SMOG_N_ANG = 48


def _build_smog_topology() -> Tuple[List[Tuple[int, ...]], np.ndarray]:
    """Build 3 stacked softly billowing dome-cushion smog strata with clean radial/height UVs."""
    verts_per_layer = 1 + SMOG_N_RAD * SMOG_N_ANG
    faces: List[Tuple[int, ...]] = []
    uvs = np.empty((SMOG_LAYERS * verts_per_layer, 2), dtype=np.float32)

    for lay in range(SMOG_LAYERS):
        base = lay * verts_per_layer
        v_lay = (lay + 0.5) / float(SMOG_LAYERS)
        uvs[base, 0] = 0.0
        uvs[base, 1] = v_lay

        for j in range(SMOG_N_ANG):
            jn = (j + 1) % SMOG_N_ANG
            faces.append((base, base + 1 + j, base + 1 + jn))

        for r_i in range(SMOG_N_RAD):
            r_u = (r_i + 1) / float(SMOG_N_RAD)
            row0 = base + 1 + r_i * SMOG_N_ANG
            for j in range(SMOG_N_ANG):
                uvs[row0 + j, 0] = r_u
                uvs[row0 + j, 1] = v_lay
            if r_i + 1 < SMOG_N_RAD:
                row1 = base + 1 + (r_i + 1) * SMOG_N_ANG
                for j in range(SMOG_N_ANG):
                    jn = (j + 1) % SMOG_N_ANG
                    faces.append((row0 + j, row1 + j, row1 + jn, row0 + jn))

    return faces, uvs


def _eval_smog_coords(u: float, angles: np.ndarray) -> np.ndarray:
    """Evaluate 3D vertex coordinates for the 2-layer volumetric `Basin_Smog_Layer` at `u`."""
    atm = config.evaluate_atmosphere(u)
    smog_raw = float(atm["smog_density"])
    inv = float(atm["inversion_strength"])
    # Match materials.py Mat_Basin_Smog envelope so S2 evening mist & S3 thick smog stay 1:1 synced
    smog = max(smog_raw, 0.34 * inv)
    z_lid = float(atm["z_lid_bu"])

    verts_per_layer = 1 + SMOG_N_RAD * SMOG_N_ANG
    coords = np.empty((SMOG_LAYERS * verts_per_layer, 3), dtype=np.float32)

    # Active smog ceiling rises smoothly from floor up beneath the warm inversion lid in S3
    z_smog_top = min(z_lid - 0.16, config.BASIN_FLOOR_Z + 0.34 + 0.86 * smog)
    r_contours = _find_basin_contour_radii(max(z_smog_top, config.BASIN_FLOOR_Z + 0.35), angles, r_ell_cap=1.14)

    cos_a = np.cos(angles)
    sin_a = np.sin(angles)
    # Shift slight center toward industrial->city axis (+0.25, 0.0)
    cx_off = 0.25 * smog
    r_fracs = np.linspace(1.0 / SMOG_N_RAD, 1.0, SMOG_N_RAD, dtype=np.float64)
    layer_h_fracs = (0.56, 1.00)

    for lay, h_fr in enumerate(layer_h_fracs):
        base = lay * verts_per_layer
        z_lay_peak = config.BASIN_FLOOR_Z + 0.14 + h_fr * max(z_smog_top - (config.BASIN_FLOOR_Z + 0.14), 0.10)

        if smog < 0.015:
            # Tuck safely underground during crystal-clear S1 / S4 (scale is also keyed to 0)
            z_center = config.BASIN_FLOOR_Z - 0.35
        else:
            z_center = z_lay_peak + 0.035 * math.sin(lay * 1.4)

        coords[base, 0] = cx_off
        coords[base, 1] = 0.0
        coords[base, 2] = z_center

        # Expand horizontal spread with smog density (starts over industry/west city in S2, fills bowl in S3)
        spread_scale = 0.62 + 0.38 * config.smootherstep_scalar(0.05, 0.85, smog)
        rad_2d = (r_fracs[:, None] * r_contours[None, :]) * spread_scale

        px = cx_off + config.BASIN_SEMI_X * rad_2d * cos_a[None, :]
        py = config.BASIN_SEMI_Y * rad_2d * sin_a[None, :]
        px = np.clip(px, config.X_MIN + 0.2, config.X_MAX - 0.2)
        py = np.clip(py, config.Y_MIN + 0.2, config.Y_MAX - 0.2)

        if smog < 0.015:
            pz = np.full_like(px, config.BASIN_FLOOR_Z - 0.35)
        else:
            # Soft dome feathering down at perimeter + gentle organic haze billows
            dome_profile = np.power(np.clip(1.0 - (r_fracs[:, None] ** 2.4), 0.0, 1.0), 0.42)
            billow = 0.045 * np.sin(3.0 * angles[None, :] + lay * 2.1 + 4.5 * r_fracs[:, None]) * (1.0 - r_fracs[:, None])
            z_raw = config.BASIN_FLOOR_Z + 0.08 + dome_profile * (z_lay_peak - (config.BASIN_FLOOR_Z + 0.08)) + billow
            # Stay strictly below inversion lid cap when inversion is active
            if inv > 0.2:
                z_raw = np.minimum(z_raw, z_lid - 0.09)
            pz = z_raw

        n_ring_verts = SMOG_N_RAD * SMOG_N_ANG
        coords[base + 1 : base + 1 + n_ring_verts, 0] = px.ravel()
        coords[base + 1 : base + 1 + n_ring_verts, 1] = py.ravel()
        coords[base + 1 : base + 1 + n_ring_verts, 2] = pz.ravel()

    return coords


def build_basin_smog_layer(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Build and animate `Basin_Smog_Layer` pooling inside the bowl during S2–S3."""
    name = config.OBJ_BASIN_SMOG
    angles = np.linspace(0.0, 2.0 * math.pi, SMOG_N_ANG, endpoint=False, dtype=np.float64)
    faces, uvs = _build_smog_topology()

    # Use S3 peak geometry as non-degenerate Basis so normals stay crisp & upward!
    co_basis = _eval_smog_coords(config.STAGE_U[3], angles)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(co_basis.tolist(), [], faces)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            vi = loop.vert.index
            loop[uv_layer].uv = (float(uvs[vi, 0]), float(uvs[vi, 1]))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    _assign_single_material(obj, mats["basin_smog"])
    _disable_shadow_casting(obj)

    num_steps = config.NUM_STEPS
    obj["num_shape_steps"] = num_steps
    obj.shape_key_add(name="Basis", from_mix=False)
    for k in range(num_steps):
        u_k = config.STEP_U_VALUES[k]
        ck = _eval_smog_coords(u_k, angles)
        kb = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        kb.data.foreach_set("co", ck.ravel())

    mesh.update()
    _animate_sequential_shape_keys(obj, num_steps=num_steps)

    # Synchronize hide_render/viewport (scale stays 1.0 when visible so geometry never shrinks toward Z=0!)
    for frame in config.get_timeline_sample_frames():
        u = config.u_at_frame(frame)
        atm = config.evaluate_atmosphere(u)
        smog_eff = max(float(atm["smog_density"]), 0.34 * float(atm["inversion_strength"]))
        is_hidden = smog_eff < 0.03
        obj.scale = (0.0, 0.0, 0.0) if is_hidden else (1.0, 1.0, 1.0)
        obj.hide_render = is_hidden
        obj.hide_viewport = is_hidden
        obj.keyframe_insert(data_path="scale", frame=frame)
        obj.keyframe_insert(data_path="hide_render", frame=frame)
        obj.keyframe_insert(data_path="hide_viewport", frame=frame)

    _set_fcurve_interpolation(obj.animation_data, interpolation="CONSTANT")
    return obj


# =============================================================================
# 5. THERMAL INVERSION CAP (`Inversion_Lid_Dome` & `Inversion_Lid_Rim`)
# =============================================================================

LID_N_RAD = 14
LID_N_ANG = 84
RIM_TUBE_SEGS = 10


def _build_lid_dome_topology() -> Tuple[List[Tuple[int, ...]], np.ndarray]:
    """Build smooth polar thermal barrier sheet topology + normalized radial/angular UVMap."""
    n_verts = 1 + LID_N_RAD * LID_N_ANG
    faces: List[Tuple[int, ...]] = []
    uvs = np.empty((n_verts, 2), dtype=np.float32)
    uvs[0] = (0.0, 0.5)

    for j in range(LID_N_ANG):
        jn = (j + 1) % LID_N_ANG
        faces.append((0, 1 + j, 1 + jn))

    for r_i in range(LID_N_RAD):
        r_u = (r_i + 1) / float(LID_N_RAD)
        row0 = 1 + r_i * LID_N_ANG
        for j in range(LID_N_ANG):
            uvs[row0 + j, 0] = r_u
            uvs[row0 + j, 1] = j / float(LID_N_ANG)
        if r_i + 1 < LID_N_RAD:
            row1 = 1 + (r_i + 1) * LID_N_ANG
            for j in range(LID_N_ANG):
                jn = (j + 1) % LID_N_ANG
                faces.append((row0 + j, row1 + j, row1 + jn, row0 + jn))
    return faces, uvs


def _eval_lid_dome_coords(u: float, angles: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
    """Evaluate `Inversion_Lid_Dome` vertices & exact perimeter contour radii at `u`."""
    atm = config.evaluate_atmosphere(u)
    inv = float(atm["inversion_strength"])
    z_lid = float(atm["z_lid_bu"])
    # Clamp visual lid height into crisp dramatic range during emerging/lifting morphs
    z_eff = min(max(z_lid, 1.44), 2.55) if inv > 0.08 else 2.65
    r_contours = _find_basin_contour_radii(min(z_eff, 1.85), angles, r_ell_cap=1.22)

    cos_a = np.cos(angles)
    sin_a = np.sin(angles)
    r_fracs = np.linspace(1.0 / LID_N_RAD, 1.0, LID_N_RAD, dtype=np.float64)

    coords = np.empty((1 + LID_N_RAD * LID_N_ANG, 3), dtype=np.float32)
    # Subtle convex thermal dome arch (+0.075 BU at center) so it catches studio highlights gracefully
    arch_amp = 0.075
    coords[0] = (0.0, 0.0, z_eff + arch_amp)

    rad_2d = r_fracs[:, None] * r_contours[None, :]
    px = config.BASIN_SEMI_X * rad_2d * cos_a[None, :]
    py = config.BASIN_SEMI_Y * rad_2d * sin_a[None, :]
    pz = np.broadcast_to(z_eff + arch_amp * (1.0 - r_fracs[:, None] ** 2), px.shape)

    coords[1:, 0] = px.ravel()
    coords[1:, 1] = py.ravel()
    coords[1:, 2] = pz.ravel()
    return coords, r_contours, z_eff


def _build_rim_rings_topology(n_rings: int = 3, n_ang: int = LID_N_ANG, segs: int = RIM_TUBE_SEGS) -> List[Tuple[int, ...]]:
    """Build closed toroidal tube topology for outer glowing rim + 2 delicate inner isotherm rings."""
    faces: List[Tuple[int, ...]] = []
    verts_per_torus = n_ang * segs
    for t_i in range(n_rings):
        base = t_i * verts_per_torus
        for i in range(n_ang):
            i_next = (i + 1) % n_ang
            r0 = base + i * segs
            r1 = base + i_next * segs
            for s in range(segs):
                s_next = (s + 1) % segs
                faces.append((r0 + s, r0 + s_next, r1 + s_next, r1 + s))
    return faces


def _eval_rim_rings_coords(r_contours: np.ndarray, z_eff: float, angles: np.ndarray) -> np.ndarray:
    """Evaluate 3D vertices for outer glowing contour rim + 2 subtle inner isotherm rings."""
    ring_specs = (
        (1.00, 0.048, 0.000),  # Outer bold contour rim right on basin-wall contact
        (0.72, 0.019, 0.036),  # Mid thermal isotherm contour ring
        (0.42, 0.017, 0.062),  # Inner thermal isotherm contour ring
    )
    cos_a = np.cos(angles)
    sin_a = np.sin(angles)
    phi = np.linspace(0.0, 2.0 * math.pi, RIM_TUBE_SEGS, endpoint=False, dtype=np.float64)
    c_phi = np.cos(phi)[None, :]
    s_phi = np.sin(phi)[None, :]

    verts_per_torus = LID_N_ANG * RIM_TUBE_SEGS
    coords = np.empty((len(ring_specs) * verts_per_torus, 3), dtype=np.float32)

    for idx, (r_mult, tube_r, z_arch) in enumerate(ring_specs):
        cx = config.BASIN_SEMI_X * (r_contours * r_mult) * cos_a
        cy = config.BASIN_SEMI_Y * (r_contours * r_mult) * sin_a
        cz = np.full_like(cx, z_eff + z_arch)

        # Outward radial horizontal direction in XY
        r_len = np.maximum(np.hypot(cx, cy), 1e-6)
        rx = cx / r_len
        ry = cy / r_len

        px = cx[:, None] + (tube_r * c_phi) * rx[:, None]
        py = cy[:, None] + (tube_r * c_phi) * ry[:, None]
        pz = cz[:, None] + (tube_r * s_phi)

        base = idx * verts_per_torus
        coords[base : base + verts_per_torus, 0] = px.ravel()
        coords[base : base + verts_per_torus, 1] = py.ravel()
        coords[base : base + verts_per_torus, 2] = pz.ravel()

    return coords


def build_inversion_lid(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Build synchronized `Inversion_Lid_Dome` & glowing contour `Inversion_Lid_Rim`."""
    angles = np.linspace(0.0, 2.0 * math.pi, LID_N_ANG, endpoint=False, dtype=np.float64)
    dome_faces, dome_uvs = _build_lid_dome_topology()
    rim_faces = _build_rim_rings_topology(n_rings=3, n_ang=LID_N_ANG, segs=RIM_TUBE_SEGS)

    num_steps = config.NUM_STEPS
    dome_steps: List[np.ndarray] = []
    rim_steps: List[np.ndarray] = []
    for k in range(num_steps):
        u_k = config.STEP_U_VALUES[k]
        d_co, r_cont, z_eff = _eval_lid_dome_coords(u_k, angles)
        dome_steps.append(d_co)
        rim_steps.append(_eval_rim_rings_coords(r_cont, z_eff, angles))

    # 1. Translucent Warm-Amber Thermal Barrier Sheet (`Inversion_Lid_Dome`)
    dome_name = config.OBJ_INVERSION_LID
    dome_mesh = bpy.data.meshes.new(f"{dome_name}_Mesh")
    dome_mesh.from_pydata(dome_steps[21].tolist(), [], dome_faces)

    bm = bmesh.new()
    bm.from_mesh(dome_mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            vi = loop.vert.index
            loop[uv_layer].uv = (float(dome_uvs[vi, 0]), float(dome_uvs[vi, 1]))
    bm.to_mesh(dome_mesh)
    bm.free()
    dome_mesh.update()

    dome_obj = bpy.data.objects.new(dome_name, dome_mesh)
    col.objects.link(dome_obj)
    _assign_single_material(dome_obj, mats["inversion_lid"])
    _disable_shadow_casting(dome_obj)

    dome_obj["num_shape_steps"] = num_steps
    dome_obj.shape_key_add(name="Basis", from_mix=False)
    for k in range(num_steps):
        kb = dome_obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        kb.data.foreach_set("co", dome_steps[k].ravel())
    dome_mesh.update()
    _animate_sequential_shape_keys(dome_obj, num_steps=num_steps)

    # 2. Glowing Perimeter Contour Rim & Isotherm Rings (`Inversion_Lid_Rim`)
    rim_name = "Inversion_Lid_Rim"
    rim_mesh = bpy.data.meshes.new(f"{rim_name}_Mesh")
    rim_mesh.from_pydata(rim_steps[21].tolist(), [], rim_faces)

    bm_r = bmesh.new()
    bm_r.from_mesh(rim_mesh)
    bmesh.ops.recalc_face_normals(bm_r, faces=bm_r.faces)
    for f in bm_r.faces:
        f.smooth = True
    bm_r.to_mesh(rim_mesh)
    bm_r.free()
    rim_mesh.update()

    rim_obj = bpy.data.objects.new(rim_name, rim_mesh)
    col.objects.link(rim_obj)
    _assign_single_material(rim_obj, mats["inversion_rim"])
    _disable_shadow_casting(rim_obj)

    rim_obj["num_shape_steps"] = num_steps
    rim_obj.shape_key_add(name="Basis", from_mix=False)
    for k in range(num_steps):
        kb = rim_obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
        kb.data.foreach_set("co", rim_steps[k].ravel())
    rim_mesh.update()
    _animate_sequential_shape_keys(rim_obj, num_steps=num_steps)

    # Synchronize render visibility across S1 (hidden) -> S2 (emerging) -> S3 (bold) -> S4 (broken).
    # Keep unit scale (1,1,1) when active so Mat_Inversion_Lid alpha fades cleanly IN PLACE at z_lid!
    sample_frames = config.get_timeline_sample_frames()
    for obj in (dome_obj, rim_obj):
        for frame in sample_frames:
            u = config.u_at_frame(frame)
            lid_vis = float(config.evaluate_atmosphere(u)["lid_visibility"])
            is_hidden = lid_vis < 0.03
            obj.scale = (0.0, 0.0, 0.0) if is_hidden else (1.0, 1.0, 1.0)
            obj.hide_render = is_hidden
            obj.hide_viewport = is_hidden
            obj.keyframe_insert(data_path="scale", frame=frame)
            obj.keyframe_insert(data_path="hide_render", frame=frame)
            obj.keyframe_insert(data_path="hide_viewport", frame=frame)
        _set_fcurve_interpolation(obj.animation_data, interpolation="CONSTANT")

    return dome_obj, rim_obj


# =============================================================================
# 6. KATABATIC COLD-AIR SLOPE ARROWS & WARM-LID / VENTILATION WIND ARROWS
# =============================================================================

def _create_curved_slope_arrow_mesh(
    name: str,
    pts_world: np.ndarray,
    origin: Vector,
) -> bpy.types.Mesh:
    """Build a curved 3D beveled ribbon-arrow draped along a downslope gully path (local to `origin`).

    Features a tapered beveled shaft following the exact mountain gully curve plus a bold notched
    chevron arrowhead pointing downslope into the basin cold pool.
    """
    pts = pts_world - np.array([origin.x, origin.y, origin.z], dtype=np.float64)
    n_pts = len(pts)

    # Cumulative arc-length fraction t in [0..1]
    diffs = np.diff(pts, axis=0)
    seg_lens = np.linalg.norm(diffs, axis=1)
    arc = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total_len = max(float(arc[-1]), 1e-6)
    ts = arc / total_len

    # Tangents, lateral horizontal normals, and upward ridge normals along curve
    tangents = np.gradient(pts, axis=0)
    t_norms = np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-8)
    tangents /= t_norms

    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    rights = np.cross(tangents, world_up[None, :])
    r_norms = np.maximum(np.linalg.norm(rights, axis=1, keepdims=True), 1e-8)
    rights /= r_norms
    ups = np.cross(rights, tangents)
    u_norms = np.maximum(np.linalg.norm(ups, axis=1, keepdims=True), 1e-8)
    ups /= u_norms

    # Shaft extends over t in [0.00 .. 0.74], bold chevron arrowhead covers [0.68 .. 1.00]
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Build curved beveled shaft using first 14 stations (indices 0..n_shaft-1)
    n_shaft = max(4, int(round(n_pts * 0.76)))
    shaft_rings: List[Tuple[bmesh.types.BMVert, ...]] = []
    # 5-vertex beveled pentagonal cross-section per station (flat underside + raised spine crest!)
    for i in range(n_shaft):
        frac = i / float(max(n_shaft - 1, 1))
        hw = 0.078 + 0.032 * frac
        hb = 0.026
        hr = 0.068
        p = pts[i]
        r = rights[i]
        u_v = ups[i]
        v_bl = bm.verts.new(tuple(p - hw * r - hb * u_v))
        v_br = bm.verts.new(tuple(p + hw * r - hb * u_v))
        v_tr = bm.verts.new(tuple(p + hw * 0.85 * r + hb * u_v))
        v_cr = bm.verts.new(tuple(p + hr * u_v))
        v_tl = bm.verts.new(tuple(p - hw * 0.85 * r + hb * u_v))
        shaft_rings.append((v_bl, v_br, v_tr, v_cr, v_tl))

    for i in range(n_shaft - 1):
        a = shaft_rings[i]
        b = shaft_rings[i + 1]
        for k in range(5):
            kn = (k + 1) % 5
            bm.faces.new((a[k], a[kn], b[kn], b[k]))
    bm.faces.new(list(reversed(shaft_rings[0])))
    bm.faces.new(list(shaft_rings[-1]))

    # Bold faceted chevron arrowhead anchored smoothly at end of shaft (`i_neck = n_shaft - 2` -> `pts[-1]`)
    i_neck = max(0, n_shaft - 2)
    p_neck = pts[i_neck]
    p_tip = pts[-1] + 0.12 * tangents[-1]
    r_h = rights[n_shaft - 1]
    u_h = ups[n_shaft - 1]
    t_h = tangents[n_shaft - 1]
    p_wing_base = p_neck - 0.14 * t_h

    hw_head = 0.285
    hb_h = 0.034
    hr_h = 0.088

    # Arrowhead vertices (notched delta chevron)
    hb_neck = bm.verts.new(tuple(p_neck - hb_h * u_h))
    hb_l = bm.verts.new(tuple(p_wing_base - hw_head * r_h - hb_h * u_h))
    hb_r = bm.verts.new(tuple(p_wing_base + hw_head * r_h - hb_h * u_h))
    hb_tip = bm.verts.new(tuple(p_tip - hb_h * u_h))

    ht_neck = bm.verts.new(tuple(p_neck + hr_h * u_h))
    ht_l = bm.verts.new(tuple(p_wing_base - hw_head * r_h + hb_h * u_h))
    ht_r = bm.verts.new(tuple(p_wing_base + hw_head * r_h + hb_h * u_h))
    ht_tip = bm.verts.new(tuple(p_tip + hb_h * u_h))

    # Bottom faces
    bm.faces.new((hb_neck, hb_tip, hb_l))
    bm.faces.new((hb_neck, hb_r, hb_tip))
    # Top faceted ridge faces
    bm.faces.new((ht_neck, ht_l, ht_tip))
    bm.faces.new((ht_neck, ht_tip, ht_r))
    # Side perimeter quads
    bm.faces.new((hb_l, hb_tip, ht_tip, ht_l))
    bm.faces.new((hb_tip, hb_r, ht_r, ht_tip))
    bm.faces.new((hb_neck, hb_l, ht_l, ht_neck))
    bm.faces.new((hb_r, hb_neck, ht_neck, ht_r))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()
    return mesh


def build_katabatic_arrows(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build and animate 8 curved cyan-blue katabatic cold-air slope arrows (`Katabatic_Arrow_0..7`)."""
    paths = config.get_katabatic_paths(n_samples=18)
    sample_frames = config.get_timeline_sample_frames()
    arrow_objs: List[bpy.types.Object] = []

    for pinfo in paths:
        pid = int(pinfo["id"])
        pts_raw = np.asarray(pinfo["points"], dtype=np.float64)
        # Use upper-to-lower gully segment [2..17] with crisp +0.09 BU extra hover above terrain
        pts = pts_raw[2:17].copy()
        pts[:, 2] += 0.09

        mid_idx = len(pts) // 2
        origin = Vector((float(pts[mid_idx, 0]), float(pts[mid_idx, 1]), float(pts[mid_idx, 2])))
        # Unit downslope tangent vector for subtle cold-drainage glide during S2-S3
        tang = Vector(tuple(pts[-1] - pts[0])).normalized()

        name = f"Katabatic_Arrow_{pid}"
        mesh = _create_curved_slope_arrow_mesh(f"{name}_Mesh", pts, origin)
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        _assign_single_material(obj, mats["katabatic_arrow"])
        _disable_shadow_casting(obj)

        for frame in sample_frames:
            u = config.u_at_frame(frame)
            kat = float(config.evaluate_atmosphere(u)["katabatic_strength"])
            vis = config.smootherstep_scalar(0.06, 0.28, kat)
            sc = vis * (0.76 + 0.28 * kat)
            # Subtle downslope drainage glide (advances slightly toward floor between S2 and S3)
            slide = 0.28 * (kat - 0.5) * vis
            obj.location = origin + tang * slide
            obj.scale = (sc, sc, sc) if vis > 0.005 else (0.0, 0.0, 0.0)
            obj.hide_render = vis < 0.01
            obj.hide_viewport = vis < 0.01

            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)
            obj.keyframe_insert(data_path="hide_render", frame=frame)
            obj.keyframe_insert(data_path="hide_viewport", frame=frame)

        _set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR", data_path_filter="location")
        _set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR", data_path_filter="scale")
        _set_fcurve_interpolation(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")
        arrow_objs.append(obj)

    return arrow_objs


def _create_straight_beveled_arrow_mesh(name: str, length: float = 1.95) -> bpy.types.Mesh:
    """Build a crisp museum-grade 3D beveled vector arrow centered at origin, pointing along local +X."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    hl = 0.5 * length
    outline = [
        (-hl, -0.075),
        (hl * 0.24, -0.095),
        (hl * 0.14, -0.275),
        (+hl, 0.000),
        (hl * 0.14, +0.275),
        (hl * 0.24, +0.095),
        (-hl, +0.075),
    ]
    zb, zt, zr = -0.036, +0.036, +0.078
    bot_v = [bm.verts.new((x, y, zb)) for (x, y) in outline]
    top_v = [bm.verts.new((x, y, zt)) for (x, y) in outline]
    v_tail_m = bm.verts.new((-hl + 0.04, 0.0, zr))
    v_neck_m = bm.verts.new((hl * 0.26, 0.0, zr))
    v_tip_t = top_v[3]

    bm.faces.new(list(reversed(bot_v)))
    n_o = len(outline)
    for i in range(n_o):
        j = (i + 1) % n_o
        bm.faces.new((bot_v[i], bot_v[j], top_v[j], top_v[i]))

    bm.faces.new((top_v[0], v_tail_m, top_v[6]))
    bm.faces.new((top_v[0], top_v[1], v_neck_m, v_tail_m))
    bm.faces.new((top_v[6], v_tail_m, v_neck_m, top_v[5]))
    bm.faces.new((top_v[1], top_v[2], v_tip_t, v_neck_m))
    bm.faces.new((top_v[5], v_neck_m, v_tip_t, top_v[4]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()
    return mesh


def build_warm_lid_and_wind_arrows(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build 6 warm-orange airflow arrows (`WarmLid_Arrow_0..5`) synced across S1–S4.

    - Arrows 0..2:
        * S1: High ambient dispersion wind aloft (`Z ~ 4.15 BU`) carrying buoyant plumes away.
        * S2–S3: Warm air layer gliding right ABOVE `Inversion_Lid_Dome` (`Z = z_lid + 0.30 BU`).
        * S4: Sweeping down through the basin to flush polluted air eastward!
    - Arrows 3..5:
        * Hidden in S1–S3 (`scale=0`); burst boldly across the eastern basin & OVER the `+X`
          wind saddle in S4 (`26 km/sa` ventilation sweep clearing the city)!
    """
    sample_frames = config.get_timeline_sample_frames()
    arrows: List[bpy.types.Object] = []

    # Primary 3 arrows (continuous multi-stage role)
    primary_specs = (
        # (id, s1_pos, s23_xy, s4_pos, s4_pitch_deg, s4_yaw_deg)
        (0, (-0.4, +1.25, 4.25), (-1.45, +1.30), (-0.8, +0.95, 1.85), -10.0, -7.0),
        (1, (+1.4, -0.10, 4.42), (+0.55, -0.05), (+1.6, +0.02, 2.05), -8.0,   0.0),
        (2, (-0.2, -1.30, 4.15), (-1.20, -1.25), (-0.6, -0.95, 1.85), -10.0, +7.0),
    )

    for aid, s1_p, s23_xy, s4_p, s4_pitch_d, s4_yaw_d in primary_specs:
        name = f"WarmLid_Arrow_{aid}"
        mesh = _create_straight_beveled_arrow_mesh(f"{name}_Mesh", length=2.05)
        obj = bpy.data.objects.new(name, mesh)
        obj.rotation_mode = "XYZ"
        col.objects.link(obj)
        _assign_single_material(obj, mats["warm_lid_arrow"])
        _disable_shadow_casting(obj)

        for frame in sample_frames:
            u = config.u_at_frame(frame)
            atm = config.evaluate_atmosphere(u)
            z_lid = min(float(atm["z_lid_bu"]), 2.25)

            # Smooth stage weights directly along timeline u
            w_s1 = 1.0 - config.smootherstep_scalar(0.02, 0.28, u)
            w_s4 = config.smootherstep_scalar(0.72, 0.96, u)
            w_s23 = max(0.0, 1.0 - w_s1 - w_s4)

            p1 = Vector(s1_p)
            p23 = Vector((s23_xy[0] + 0.55 * (u - 0.5), s23_xy[1], z_lid + 0.32))
            p4 = Vector(s4_p)
            pos = p1 * w_s1 + p23 * w_s23 + p4 * w_s4

            pitch = math.radians(s4_pitch_d) * w_s4
            yaw = math.radians(s4_yaw_d) * w_s4
            sc = 0.86 * w_s1 + (0.88 + 0.16 * float(atm["inversion_strength"])) * w_s23 + 1.08 * w_s4

            obj.location = pos
            obj.rotation_euler = (0.0, pitch, yaw)
            obj.scale = (sc, sc, sc)
            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)

        _set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR")
        arrows.append(obj)

    # Secondary 3 vigorous Stage-4 saddle-flushing ventilation arrows (+X mountain pass sweep!)
    saddle_specs = (
        # (id, x, y, z_above_terrain, pitch_deg, yaw_deg)
        (3, +4.25, +0.62, 0.78, -9.0, -8.0),
        (4, +6.35, +0.02, 0.72, +4.0,  0.0),  # directly clearing the +X wind saddle crest!
        (5, +4.35, -0.62, 0.78, -9.0, +8.0),
    )

    for aid, sx, sy, dz, p_deg, y_deg in saddle_specs:
        name = f"WarmLid_Arrow_{aid}"
        mesh = _create_straight_beveled_arrow_mesh(f"{name}_Mesh", length=2.25)
        obj = bpy.data.objects.new(name, mesh)
        obj.rotation_mode = "XYZ"
        col.objects.link(obj)
        _assign_single_material(obj, mats["warm_lid_arrow"])
        _disable_shadow_casting(obj)

        z_base = config.terrain_height_at(sx, sy) + dz
        rot = (0.0, math.radians(p_deg), math.radians(y_deg))

        for frame in sample_frames:
            u = config.u_at_frame(frame)
            w_s4 = config.smootherstep_scalar(0.72, 0.94, u)
            sc = 1.12 * w_s4
            obj.location = (sx - 0.45 * (1.0 - w_s4), sy, z_base)
            obj.rotation_euler = rot
            obj.scale = (sc, sc, sc) if w_s4 > 0.01 else (0.0, 0.0, 0.0)
            obj.hide_render = w_s4 < 0.02
            obj.hide_viewport = w_s4 < 0.02

            obj.keyframe_insert(data_path="location", frame=frame)
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            obj.keyframe_insert(data_path="scale", frame=frame)
            obj.keyframe_insert(data_path="hide_render", frame=frame)
            obj.keyframe_insert(data_path="hide_viewport", frame=frame)

        _set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR", data_path_filter="location")
        _set_fcurve_interpolation(obj.animation_data, interpolation="LINEAR", data_path_filter="scale")
        _set_fcurve_interpolation(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")
        arrows.append(obj)

    return arrows


# =============================================================================
# 7. LIVE 3D T–Z ATMOSPHERIC SOUNDING & INVERSION PANEL (`ProfileTZ_Panel_Root`)
# =============================================================================

def _map_temp_to_panel_x(t_c: np.ndarray | float) -> np.ndarray | float:
    """Map temperature T (°C) in [-5, +25] to panel local X in [PLOT_X_MIN, PLOT_X_MAX]."""
    frac = (np.asarray(t_c, dtype=np.float64) - TEMP_MIN_C) / (TEMP_MAX_C - TEMP_MIN_C)
    out = PLOT_X_MIN + np.clip(frac, 0.0, 1.0) * (PLOT_X_MAX - PLOT_X_MIN)
    return float(out) if np.ndim(t_c) == 0 else out


def _map_alt_to_panel_z(z_m: np.ndarray | float) -> np.ndarray | float:
    """Map elevation Z (m) in [0, 1500] to panel local Z in [PLOT_Z_MIN, PLOT_Z_MAX]."""
    frac = (np.asarray(z_m, dtype=np.float64) - ALT_MIN_M) / (ALT_MAX_M - ALT_MIN_M)
    out = PLOT_Z_MIN + np.clip(frac, 0.0, 1.0) * (PLOT_Z_MAX - PLOT_Z_MIN)
    return float(out) if np.ndim(z_m) == 0 else out


def _make_box_mesh(
    name: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
) -> bpy.types.Mesh:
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
    bm.faces.new((v[0], v[3], v[2], v[1]))
    bm.faces.new((v[4], v[5], v[6], v[7]))
    bm.faces.new((v[0], v[1], v[5], v[4]))
    bm.faces.new((v[2], v[3], v[7], v[6]))
    bm.faces.new((v[0], v[4], v[7], v[3]))
    bm.faces.new((v[1], v[2], v[6], v[5]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _build_planar_strip_mesh(name: str, init_coords: np.ndarray, n_cols: int) -> bpy.types.Mesh:
    """Build constant-topology -Y-facing quad strip (`2 * n_cols` verts: left/bottom then right/top)."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = [bm.verts.new((float(c[0]), float(c[1]), float(c[2]))) for c in init_coords]
    bm.verts.ensure_lookup_table()
    for i in range(n_cols - 1):
        f = bm.faces.new((verts[i], verts[i + 1], verts[n_cols + i + 1], verts[n_cols + i]))
        f.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _create_panel_text(
    col: bpy.types.Collection,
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
    """Create crisp panel-plane 3D Unicode Turkish text facing local `-Y`."""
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
    obj.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
    _disable_shadow_casting(obj)
    col.objects.link(obj)
    _assign_single_material(obj, mat)
    return obj


def _build_panel_static_structure(
    col: bpy.types.Collection,
    root: bpy.types.Object,
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build backing plate, dark architectural frame, basin valley silhouette, grid, and normal-lapse guide."""
    half_w = 0.5 * float(PANEL_CONFIG["width"])
    half_h = 0.5 * float(PANEL_CONFIG["height"])
    border_t = 0.11

    created: List[bpy.types.Object] = []

    # 1. Backing board
    backing_mesh = _make_box_mesh(
        "ProfileTZ_Backing_Mesh",
        -(half_w - border_t * 0.6),
        +(half_w - border_t * 0.6),
        Y_BACKING_FRONT,
        Y_BACKING_BACK,
        -(half_h - border_t * 0.6),
        +(half_h - border_t * 0.6),
    )
    backing_obj = bpy.data.objects.new("ProfileTZ_Backing", backing_mesh)
    backing_obj.parent = root
    _disable_shadow_casting(backing_obj)
    col.objects.link(backing_obj)
    _assign_single_material(backing_obj, mats["profile_backing"])
    created.append(backing_obj)

    # 2. Dark outer border frame (4 joined architectural perimeter bars)
    border_mesh = bpy.data.meshes.new("ProfileTZ_Border_Mesh")
    bm = bmesh.new()
    bars = [
        (-half_w, +half_w, -0.036, Y_BACKING_BACK + 0.02, half_h - border_t, half_h),
        (-half_w, +half_w, -0.036, Y_BACKING_BACK + 0.02, -half_h, -half_h + border_t),
        (-half_w, -half_w + border_t, -0.036, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
        (half_w - border_t, +half_w, -0.036, Y_BACKING_BACK + 0.02, -half_h + border_t, half_h - border_t),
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

    border_obj = bpy.data.objects.new("ProfileTZ_Border", border_mesh)
    border_obj.parent = root
    _disable_shadow_casting(border_obj)
    col.objects.link(border_obj)
    _assign_single_material(border_obj, mats["profile_border"])
    created.append(border_obj)

    # 3. Subtle 2D Tectonic Bowl-Valley Silhouette along bottom/side walls of the T–Z plot
    #    Samples true east-west basin cross-section (`Y=0`) mapped directly to ALT_MIN_M..ALT_MAX_M!
    n_sil = 96
    xs_w = np.linspace(config.X_MIN, config.X_MAX, n_sil, dtype=np.float64)
    ys_w = np.zeros_like(xs_w)
    z_m_sil = config.evaluate_basin_dem(xs_w, ys_w)["z_terrain"] * config.METERS_PER_BU_Z
    px_sil = PLOT_X_MIN + np.linspace(0.0, 1.0, n_sil) * (PLOT_X_MAX - PLOT_X_MIN)
    # Keep silhouette low-profile & atmospheric so the T–Z curve stays hero: show basin floor + rim shoulders cleanly
    pz_sil = _map_alt_to_panel_z(z_m_sil * 0.36)  # subtle foreground relief band along plot floor
    sil_coords = np.empty((2 * n_sil, 3), dtype=np.float32)
    sil_coords[:n_sil, 0] = px_sil
    sil_coords[n_sil:, 0] = px_sil
    sil_coords[:, 1] = Y_BASIN_SIL
    sil_coords[:n_sil, 2] = PLOT_Z_MIN
    sil_coords[n_sil:, 2] = np.maximum(pz_sil, PLOT_Z_MIN + 0.03)

    sil_mesh = _build_planar_strip_mesh("ProfileTZ_BasinSilhouette_Mesh", sil_coords, n_sil)
    sil_obj = bpy.data.objects.new("ProfileTZ_BasinSilhouette", sil_mesh)
    sil_obj.parent = root
    _disable_shadow_casting(sil_obj)
    col.objects.link(sil_obj)
    _assign_single_material(sil_obj, mats["profile_basin_fill"])
    created.append(sil_obj)

    # 4. Elevation & Temperature Grid Lines + Crisp Axes + Dashed Normal-Lapse Reference Slope
    grid_mesh = bpy.data.meshes.new("ProfileTZ_Grid_Mesh")
    bm_g = bmesh.new()

    def _add_quad(x0: float, x1: float, z0: float, z1: float, y_p: float = Y_GRID):
        v0 = bm_g.verts.new((x0, y_p, z0))
        v1 = bm_g.verts.new((x1, y_p, z0))
        v2 = bm_g.verts.new((x1, y_p, z1))
        v3 = bm_g.verts.new((x0, y_p, z1))
        bm_g.faces.new((v0, v1, v2, v3))

    # Horizontal altitude grid lines at 0, 500, 1000, 1500 m
    for alt_m in (0.0, 500.0, 1000.0, 1500.0):
        pz = float(_map_alt_to_panel_z(alt_m))
        ht = 0.014 if alt_m == 0.0 else 0.008
        _add_quad(PLOT_X_MIN, PLOT_X_MAX, pz - ht, pz + ht, Y_GRID)
        _add_quad(PLOT_X_MIN - 0.10, PLOT_X_MIN, pz - 0.015, pz + 0.015, Y_GRID - 0.003)

    # Vertical temperature grid lines at -5, 0, 5, 10, 15, 20, 25 °C (emphasized 0°C freezing line!)
    for t_c in (-5.0, 0.0, 5.0, 10.0, 15.0, 20.0, 25.0):
        px = float(_map_temp_to_panel_x(t_c))
        ht = 0.016 if abs(t_c) < 1e-5 else 0.008
        _add_quad(px - ht, px + ht, PLOT_Z_MIN, PLOT_Z_MAX, Y_GRID)
        _add_quad(px - 0.015, px + 0.015, PLOT_Z_MIN - 0.10, PLOT_Z_MIN, Y_GRID - 0.003)

    # Crisp plot frame axes (left, bottom, right, top)
    _add_quad(PLOT_X_MIN - 0.020, PLOT_X_MIN + 0.020, PLOT_Z_MIN, PLOT_Z_MAX, Y_GRID - 0.004)
    _add_quad(PLOT_X_MAX - 0.012, PLOT_X_MAX + 0.012, PLOT_Z_MIN, PLOT_Z_MAX, Y_GRID - 0.004)
    _add_quad(PLOT_X_MIN - 0.020, PLOT_X_MAX + 0.012, PLOT_Z_MIN - 0.020, PLOT_Z_MIN + 0.020, Y_GRID - 0.004)
    _add_quad(PLOT_X_MIN - 0.012, PLOT_X_MAX + 0.012, PLOT_Z_MAX - 0.012, PLOT_Z_MAX + 0.012, Y_GRID - 0.004)

    # Subtle dashed normal environmental lapse-rate guide (-6.5 °C/km from +18°C floor to +9.1°C)
    n_dashes = 11
    for d_i in range(n_dashes):
        za = config.BASIN_FLOOR_M + (d_i / float(n_dashes)) * (ALT_MAX_M - config.BASIN_FLOOR_M)
        zb = config.BASIN_FLOOR_M + ((d_i + 0.56) / float(n_dashes)) * (ALT_MAX_M - config.BASIN_FLOOR_M)
        ta = 18.0 - 0.0065 * (za - config.BASIN_FLOOR_M)
        tb = 18.0 - 0.0065 * (zb - config.BASIN_FLOOR_M)
        xa, za_p = float(_map_temp_to_panel_x(ta)), float(_map_alt_to_panel_z(za))
        xb, zb_p = float(_map_temp_to_panel_x(tb)), float(_map_alt_to_panel_z(zb))
        dx, dz = xb - xa, zb_p - za_p
        sl = max(math.hypot(dx, dz), 1e-6)
        nx_p, nz_p = -dz / sl * 0.014, dx / sl * 0.014
        v0 = bm_g.verts.new((xa - nx_p, Y_REF_LINE, za_p - nz_p))
        v1 = bm_g.verts.new((xb - nx_p, Y_REF_LINE, zb_p - nz_p))
        v2 = bm_g.verts.new((xb + nx_p, Y_REF_LINE, zb_p + nz_p))
        v3 = bm_g.verts.new((xa + nx_p, Y_REF_LINE, za_p + nz_p))
        bm_g.faces.new((v0, v1, v2, v3))

    for f in bm_g.faces:
        f.smooth = False
    bm_g.to_mesh(grid_mesh)
    bm_g.free()
    grid_mesh.update()

    grid_obj = bpy.data.objects.new("ProfileTZ_Grid", grid_mesh)
    grid_obj.parent = root
    _disable_shadow_casting(grid_obj)
    col.objects.link(grid_obj)
    _assign_single_material(grid_obj, mats["profile_grid"])
    created.append(grid_obj)

    return created


def _eval_tz_dynamic_layers(u: float, z_grid_m: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate 33-step coordinates for ColdPool band, Inversion Lid band, and live `T–Z` curve."""
    atm = config.evaluate_atmosphere(u)
    lid_vis = float(atm["lid_visibility"])
    z_lid_m = float(atm["z_lid_m"])

    # 1. Cold-Air Pool shaded band: [BASIN_FLOOR_M .. z_lid_m] (visible in S2-S3, tucked behind in S1/S4)
    z_floor_p = float(_map_alt_to_panel_z(config.BASIN_FLOOR_M))
    z_lid_p = float(_map_alt_to_panel_z(min(z_lid_m, 1380.0)))
    y_cold = Y_COLD_POOL if lid_vis > 0.06 else Y_HIDDEN_BEHIND
    z_cold_top = z_floor_p + max(z_lid_p - z_floor_p, 0.04) * config.smootherstep_scalar(0.05, 0.25, lid_vis)

    cold_coords = np.array([
        [PLOT_X_MIN + 0.02, y_cold, z_floor_p],
        [PLOT_X_MAX - 0.02, y_cold, z_floor_p],
        [PLOT_X_MIN + 0.02, y_cold, z_cold_top],
        [PLOT_X_MAX - 0.02, y_cold, z_cold_top],
    ], dtype=np.float32)

    # 2. Warm Inversion Lid horizontal band: [z_lid_m - 95m .. z_lid_m + 95m]
    y_inv = Y_INV_BAND if lid_vis > 0.06 else Y_HIDDEN_BEHIND
    band_half_m = 95.0 * config.smootherstep_scalar(0.05, 0.25, lid_vis)
    z_inv_lo = float(_map_alt_to_panel_z(max(config.BASIN_FLOOR_M + 20.0, z_lid_m - band_half_m)))
    z_inv_hi = float(_map_alt_to_panel_z(min(ALT_MAX_M - 20.0, z_lid_m + band_half_m)))
    if z_inv_hi <= z_inv_lo + 0.01:
        z_inv_hi = z_inv_lo + 0.01

    inv_coords = np.array([
        [PLOT_X_MIN + 0.02, y_inv, z_inv_lo],
        [PLOT_X_MAX - 0.02, y_inv, z_inv_lo],
        [PLOT_X_MIN + 0.02, y_inv, z_inv_hi],
        [PLOT_X_MAX - 0.02, y_inv, z_inv_hi],
    ], dtype=np.float32)

    # 3. Bold uniform-thickness Live `T–Z` Atmospheric Sounding Curve (`N_TZ_SAMPLES = 65`!)
    temps_c = np.asarray(config.temperature_profile_tz(z_grid_m, u), dtype=np.float64)
    px = np.asarray(_map_temp_to_panel_x(temps_c), dtype=np.float64)
    pz = np.asarray(_map_alt_to_panel_z(z_grid_m), dtype=np.float64)

    dx = np.gradient(px)
    dz = np.gradient(pz)
    seg_len = np.maximum(np.hypot(dx, dz), 1e-8)
    # Perpendicular unit normal in panel (X, Z) plane
    nx_2d = -dz / seg_len
    nz_2d = dx / seg_len
    half_stroke = 0.058

    n = len(z_grid_m)
    curve_coords = np.empty((2 * n, 3), dtype=np.float32)
    curve_coords[:n, 0] = np.clip(px - half_stroke * nx_2d, PLOT_X_MIN, PLOT_X_MAX)
    curve_coords[n:, 0] = np.clip(px + half_stroke * nx_2d, PLOT_X_MIN, PLOT_X_MAX)
    curve_coords[:, 1] = Y_CURVE
    curve_coords[:n, 2] = np.clip(pz - half_stroke * nz_2d, PLOT_Z_MIN, PLOT_Z_MAX)
    curve_coords[n:, 2] = np.clip(pz + half_stroke * nz_2d, PLOT_Z_MIN, PLOT_Z_MAX)

    return {"cold_pool": cold_coords, "inv_band": inv_coords, "curve": curve_coords}


def _create_panel_disc_marker(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    name: str,
    radius: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Create a crisp circular glowing indicator dot on the `T–Z` curve facing local `-Y`."""
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=radius,
        radius2=radius,
        depth=0.018,
    )
    bmesh.ops.rotate(
        bm,
        verts=bm.verts,
        cent=(0.0, 0.0, 0.0),
        matrix=Euler((math.radians(90.0), 0.0, 0.0), "XYZ").to_matrix(),
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    obj.parent = parent
    _disable_shadow_casting(obj)
    col.objects.link(obj)
    _assign_single_material(obj, mat)
    return obj


def _build_panel_annotations_and_legend(
    col: bpy.types.Collection,
    root: bpy.types.Object,
    font_bold: Optional[bpy.types.VectorFont],
    font_reg: Optional[bpy.types.VectorFont],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build crisp Turkish axis labels, 3-swatch legend, and dynamic stage status badge."""
    created: List[bpy.types.Object] = []
    f_primary = font_bold or font_reg

    # 1. Elevation ticks along left vertical axis (0 m, 500 m, 1000 m, 1500 m)
    for alt_m, lbl in ((0.0, "0 m"), (500.0, "500 m"), (1000.0, "1000 m"), (1500.0, "1500 m")):
        pz = float(_map_alt_to_panel_z(alt_m))
        created.append(
            _create_panel_text(
                col,
                root,
                f"ProfileTZ_TickAlt_{int(alt_m)}",
                lbl,
                (PLOT_X_MIN - 0.16, Y_TEXT, pz),
                0.27,
                "RIGHT",
                "CENTER",
                f_primary,
                mats["profile_text"],
            )
        )

    # Top-left vertical axis title inside upper panel margin
    created.append(
        _create_panel_text(
            col,
            root,
            "ProfileTZ_AxisTitle_Alt",
            "Yükseklik (m)",
            (-3.62, Y_TEXT, +2.16),
            0.25,
            "LEFT",
            "CENTER",
            f_primary,
            mats["profile_text"],
        )
    )

    # 2. Temperature ticks along bottom horizontal axis (-5° .. +25°C)
    for t_c, lbl in (
        (-5.0, "-5°"),
        (0.0, "0°"),
        (5.0, "5°"),
        (10.0, "10°"),
        (15.0, "15°"),
        (20.0, "20°"),
        (25.0, "25°C"),
    ):
        px = float(_map_temp_to_panel_x(t_c))
        created.append(
            _create_panel_text(
                col,
                root,
                f"ProfileTZ_TickTemp_{int(t_c)}",
                lbl,
                (px, Y_TEXT, PLOT_Z_MIN - 0.24),
                0.24,
                "CENTER",
                "CENTER",
                f_primary,
                mats["profile_text"],
            )
        )

    # 3. Bottom textbook 3-swatch Turkish legend strip (Z = -2.08)
    z_leg = -2.06
    sw_w = 0.28
    sw_h = 0.20
    legend_items = (
        ("Curve", "T–Z Eğrisi", -3.52, mats["profile_curve"]),
        ("InvBand", "Terselme Kapağı", -1.24, mats["profile_inv_band"]),
        ("ColdPool", "Soğuk Havuz", +1.58, mats["profile_cold_pool"]),
    )
    for key, tr_label, x_start, sw_mat in legend_items:
        sw_mesh = _make_box_mesh(
            f"ProfileTZ_Swatch_{key}_Mesh",
            x_start,
            x_start + sw_w,
            Y_TEXT - 0.002,
            Y_BACKING_FRONT,
            z_leg - 0.5 * sw_h,
            z_leg + 0.5 * sw_h,
        )
        sw_obj = bpy.data.objects.new(f"ProfileTZ_Swatch_{key}", sw_mesh)
        sw_obj.parent = root
        _disable_shadow_casting(sw_obj)
        col.objects.link(sw_obj)
        _assign_single_material(sw_obj, sw_mat)
        created.append(sw_obj)

        created.append(
            _create_panel_text(
                col,
                root,
                f"ProfileTZ_Legend_{key}",
                tr_label,
                (x_start + sw_w + 0.10, Y_TEXT, z_leg),
                0.25,
                "LEFT",
                "CENTER",
                f_primary,
                mats["profile_text"],
            )
        )

    # 4. Dynamic Stage Status Readout tucked cleanly in upper-right margin (+2.16, strictly above plot!)
    stage_badges = (
        (1, "Normal (-6,5 °C/km)", mats["profile_text"], config.LABEL_WINDOWS[1]),
        (2, "Terselme Başlangıcı (+3,7 °C)", mats["profile_curve"], config.LABEL_WINDOWS[2]),
        (3, "Şiddetli Terselme (+10,2 °C)", mats["profile_curve"], config.LABEL_WINDOWS[3]),
        (4, "Çözülme — Normal Karışım", mats["profile_text"], config.LABEL_WINDOWS[4]),
    )
    sample_frames = config.get_timeline_sample_frames()
    for st_id, text_tr, mat_b, (f_start, f_end) in stage_badges:
        b_obj = _create_panel_text(
            col,
            root,
            f"ProfileTZ_StageReadout_S{st_id}",
            text_tr,
            (+3.56, Y_TEXT, +2.16),
            0.24,
            "RIGHT",
            "CENTER",
            f_primary,
            mat_b,
        )
        for frame in sample_frames:
            active = f_start <= frame <= f_end
            sc = 1.0 if active else 0.0
            b_obj.scale = (sc, sc, sc)
            b_obj.hide_render = not active
            b_obj.hide_viewport = not active
            b_obj.keyframe_insert(data_path="scale", frame=frame)
            b_obj.keyframe_insert(data_path="hide_render", frame=frame)
            b_obj.keyframe_insert(data_path="hide_viewport", frame=frame)
        _set_fcurve_interpolation(b_obj.animation_data, interpolation="CONSTANT")
        created.append(b_obj)

    return created


def build_profile_tz_panel(
    col: bpy.types.Collection,
    mats: Dict[str, bpy.types.Material],
) -> Tuple[bpy.types.Object, Dict[str, bpy.types.Object]]:
    """Build `ProfileTZ_Panel_Root` with live 33-step Shape-Keyed `T–Z` curve & thermal bands."""
    tf = get_panel_transform()
    root = bpy.data.objects.new(str(tf["root_name"]), None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.5
    root.location = tuple(tf["location"])
    root.rotation_euler = Euler((0.0, 0.0, float(tf["rot_z_rad"])), "XYZ")
    col.objects.link(root)

    root["panel_width"] = float(tf["width"])
    root["panel_height"] = float(tf["height"])
    root["panel_rot_z_deg"] = float(tf["rot_z_deg"])

    # 1. Static frame, backing, basin silhouette & grid
    static_objs = _build_panel_static_structure(col, root, mats)

    # 2. Precompute all 33 steps of ColdPool band, Inversion Lid band, and live T–Z curve
    z_grid_m = np.linspace(config.BASIN_FLOOR_M, ALT_MAX_M, N_TZ_SAMPLES, dtype=np.float64)
    num_steps = config.NUM_STEPS
    step_data: Dict[str, List[np.ndarray]] = {"cold_pool": [], "inv_band": [], "curve": []}
    for k in range(num_steps):
        ev = _eval_tz_dynamic_layers(config.STEP_U_VALUES[k], z_grid_m)
        for key in step_data:
            step_data[key].append(ev[key])

    # Non-degenerate Basis meshes (taken from S3 index 21 where both bands are boldly active!)
    layer_specs = (
        ("cold_pool", "ProfileTZ_ColdPool_Band", mats["profile_cold_pool"], 2, step_data["cold_pool"][21]),
        ("inv_band", "ProfileTZ_Inversion_Band", mats["profile_inv_band"], 2, step_data["inv_band"][21]),
        ("curve", "ProfileTZ_Curve_Stroke", mats["profile_curve"], N_TZ_SAMPLES, step_data["curve"][21]),
    )
    layer_objs: Dict[str, bpy.types.Object] = {"static_count": len(static_objs)}

    for key, obj_name, mat, n_cols, basis_co in layer_specs:
        mesh = _build_planar_strip_mesh(f"{obj_name}_Mesh", basis_co, n_cols)
        obj = bpy.data.objects.new(obj_name, mesh)
        obj.parent = root
        _disable_shadow_casting(obj)
        col.objects.link(obj)
        _assign_single_material(obj, mat)

        obj["num_shape_steps"] = num_steps
        obj.shape_key_add(name="Basis", from_mix=False)
        for k in range(num_steps):
            kb = obj.shape_key_add(name=f"SK_{k:02d}", from_mix=False)
            kb.data.foreach_set("co", step_data[key][k].ravel())

        mesh.update()
        _animate_sequential_shape_keys(obj, num_steps=num_steps)
        layer_objs[key] = obj

    # Explicitly hide blended-alpha thermal bands during S1 & S4 (zero EEVEE alpha-sort bleed!)
    sample_frames = config.get_timeline_sample_frames()
    for band_key in ("cold_pool", "inv_band"):
        b_obj = layer_objs[band_key]
        for frame in sample_frames:
            u = config.u_at_frame(frame)
            lid_vis = float(config.evaluate_atmosphere(u)["lid_visibility"])
            b_obj.hide_render = lid_vis < 0.06
            b_obj.hide_viewport = lid_vis < 0.06
            b_obj.keyframe_insert(data_path="hide_render", frame=frame)
            b_obj.keyframe_insert(data_path="hide_viewport", frame=frame)
        _set_fcurve_interpolation(b_obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")

    # 3. Animated glowing indicator dots riding live on `T_floor` (122.5 m) & `T_lid` (inversion nose!)
    dot_floor = _create_panel_disc_marker(col, root, "ProfileTZ_Dot_Floor", 0.105, mats["profile_curve"])
    dot_lid = _create_panel_disc_marker(col, root, "ProfileTZ_Dot_Lid", 0.115, mats["warm_lid_arrow"])

    for frame in sample_frames:
        u = config.u_at_frame(frame)
        atm = config.evaluate_atmosphere(u)
        t_fl = float(config.temperature_profile_tz(config.BASIN_FLOOR_M, u))
        dot_floor.location = (
            float(_map_temp_to_panel_x(t_fl)),
            Y_MARKERS,
            float(_map_alt_to_panel_z(config.BASIN_FLOOR_M)),
        )
        dot_floor.keyframe_insert(data_path="location", frame=frame)

        lid_vis = float(atm["lid_visibility"])
        z_lm = min(float(atm["z_lid_m"]), 1380.0)
        t_lm = float(config.temperature_profile_tz(z_lm, u))
        dot_lid.location = (
            float(_map_temp_to_panel_x(t_lm)),
            Y_MARKERS,
            float(_map_alt_to_panel_z(z_lm)),
        )
        sc_l = config.smootherstep_scalar(0.08, 0.30, lid_vis)
        dot_lid.scale = (sc_l, sc_l, sc_l) if sc_l > 0.01 else (0.0, 0.0, 0.0)
        dot_lid.hide_render = sc_l < 0.02
        dot_lid.hide_viewport = sc_l < 0.02
        dot_lid.keyframe_insert(data_path="location", frame=frame)
        dot_lid.keyframe_insert(data_path="scale", frame=frame)
        dot_lid.keyframe_insert(data_path="hide_render", frame=frame)
        dot_lid.keyframe_insert(data_path="hide_viewport", frame=frame)

    _set_fcurve_interpolation(dot_floor.animation_data, interpolation="LINEAR")
    _set_fcurve_interpolation(dot_lid.animation_data, interpolation="LINEAR", data_path_filter="location")
    _set_fcurve_interpolation(dot_lid.animation_data, interpolation="LINEAR", data_path_filter="scale")
    _set_fcurve_interpolation(dot_lid.animation_data, interpolation="CONSTANT", data_path_filter="hide_")
    layer_objs["dot_floor"] = dot_floor
    layer_objs["dot_lid"] = dot_lid

    # 4. Crisp Unicode Turkish Annotations & Legend
    font_bold = _load_turkish_font(bold=True)
    font_reg = _load_turkish_font(bold=False)
    _build_panel_annotations_and_legend(col, root, font_bold, font_reg, mats)

    return root, layer_objs


# =============================================================================
# 8. PUBLIC ENTRY POINT
# =============================================================================

def build_atmosphere_system() -> Dict[str, object]:
    """Idempotently build all atmospheric plumes, smog, inversion lid, arrows & T–Z panel."""
    t0 = time.perf_counter()
    col = _get_or_create_collection(config.COL_ATMOSPHERE)
    _clear_collection(col)

    mats = _resolve_materials()

    plumes = build_smokestack_plumes(col, mats)
    smog_obj = build_basin_smog_layer(col, mats)
    lid_dome, lid_rim = build_inversion_lid(col, mats)
    katabatic = build_katabatic_arrows(col, mats)
    warm_arrows = build_warm_lid_and_wind_arrows(col, mats)
    panel_root, panel_layers = build_profile_tz_panel(col, mats)

    dt = time.perf_counter() - t0
    print(
        f"[atmosphere_plumes] Built {len(col.objects)} objects in {config.COL_ATMOSPHERE} in {dt:.2f}s: "
        f"{len(plumes)} plumes (33 SK), {smog_obj.name}, {lid_dome.name} + {lid_rim.name}, "
        f"{len(katabatic)} katabatic arrows, {len(warm_arrows)} warm/wind arrows, "
        f"{panel_root.name} at loc={PANEL_CONFIG['location']} rot_z={PANEL_CONFIG['rot_z_deg']} deg"
    )
    return {
        "collection": col.name,
        "plumes": plumes,
        "smog_layer": smog_obj,
        "inversion_lid": lid_dome,
        "inversion_rim": lid_rim,
        "katabatic_arrows": katabatic,
        "warm_arrows": warm_arrows,
        "panel_root": panel_root,
        "panel_layers": panel_layers,
        "panel_transform": get_panel_transform(),
    }


# Aliases expected by main.py
build_atmosphere_plumes = build_atmosphere_system
create_atmosphere_system = build_atmosphere_system
