"""
config.py — Shared Coordinate, Timeline, Palette, and Fluvial Geomorphology Contract.

Pure Python + NumPy (zero bpy dependency) so every module and standalone unit test
can import and evaluate identical 3D geomorphology mathematics across all 240 frames.

Scale contract:
    Real-world slice : 2000 m (longitudinal X) x 1400 m (transverse Y)
    Blender scale    : 1 BU = 100 m -> 20.0 BU (X in [-10, +10]) x 14.0 BU (Y in [-7, +7])
    Flow direction   : Upstream (memba) X = -10.0 -> Downstream (mansap) X = +10.0
    Block base       : Z = -1.8 BU (closed watertight 3D stratigraphic block diagram)
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# 1. PROJECT DIRECTORY & OUTPUT PATHS
# =============================================================================

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
BLENDER_DIR = os.path.join(PROJECT_ROOT, "blender")
RENDERS_DIR = os.path.join(PROJECT_ROOT, "renders")
ANIMATION_DIR = os.path.join(PROJECT_ROOT, "animation")
DOCS_DIR = os.path.join(PROJECT_ROOT, "documentation")

BLEND_FILE_PATH = os.path.join(BLENDER_DIR, "akarsu_vadisi.blend")
MP4_OUTPUT_PATH = os.path.join(ANIMATION_DIR, "akarsu_vadisi.mp4")

STAGE_RENDER_PATHS: Dict[int, str] = {
    1: os.path.join(RENDERS_DIR, "stage_01_young_valley.png"),
    2: os.path.join(RENDERS_DIR, "stage_02_lateral_erosion.png"),
    3: os.path.join(RENDERS_DIR, "stage_03_meanders.png"),
    4: os.path.join(RENDERS_DIR, "stage_04_floodplain.png"),
}

# Verified Unicode Turkish TTF fonts on Windows (from Blender 5.3.1 probe)
FONT_BOLD_CANDIDATES: Tuple[str, ...] = (
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
)
FONT_REGULAR_CANDIDATES: Tuple[str, ...] = (
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
)


def resolve_turkish_font(bold: bool = True) -> Optional[str]:
    """Return the first existing Windows Unicode TTF font path supporting Turkish glyphs."""
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_REGULAR_CANDIDATES
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


# =============================================================================
# 2. COLLECTIONS, CANONICAL OBJECT & MATERIAL NAMES
# =============================================================================

COL_TERRAIN = "COL_Terrain"
COL_WATER = "COL_Water"
COL_EROSION_DEPOSITION = "COL_ErosionDeposition"
COL_CROSS_SECTION = "COL_CrossSection"
COL_LABELS = "COL_Labels"
COL_STUDIO = "COL_Studio"

ALL_COLLECTIONS: Tuple[str, ...] = (
    COL_TERRAIN,
    COL_WATER,
    COL_EROSION_DEPOSITION,
    COL_CROSS_SECTION,
    COL_LABELS,
    COL_STUDIO,
)

OBJ_TERRAIN = "Terrain_Block"
OBJ_RIVER_WATER = "River_Water"
OBJ_OXBOW_WATER = "Oxbow_Lake_Water"
OBJ_SECTION_LINE = "Section_Line_AA"
OBJ_PANEL_ROOT = "CrossSection_Panel_Root"
OBJ_CAM_MAIN = "Cam_Main"
OBJ_CAM_SECTION = "Cam_CrossSection"

MAT_NAMES: Dict[str, str] = {
    "terrain": "Mat_Terrain",
    "block_walls": "Mat_Block_Walls",
    "water": "Mat_Water",
    "oxbow_water": "Mat_Oxbow_Water",
    "flow_arrow": "Mat_Flow_Arrow",
    "erosion_arrow": "Mat_Erosion_Arrow",
    "pointbar_ridge": "Mat_PointBar_Ridge",
    "section_line": "Mat_Section_Line",
    "cs_frame": "Mat_CrossSection_Frame",
    "cs_grid": "Mat_CrossSection_Grid",
    "cs_bedrock": "Mat_CrossSection_Bedrock",
    "cs_alluvium": "Mat_CrossSection_Alluvium",
    "cs_water": "Mat_CrossSection_Water",
    "cs_stroke": "Mat_CrossSection_Stroke",
    "cs_text": "Mat_CrossSection_Text",
    "label_plate": "Mat_Label_Plate",
    "label_text": "Mat_Label_Text",
    "label_leader": "Mat_Label_Leader",
    "label_anchor": "Mat_Label_Anchor",
}

# Verified studio framing & cross-section panel transform (synchronized with studio & hydro)
CAM_MAIN_CONFIG = {
    "location": (32.0, -56.0, 44.0),
    "target": (2.4, 1.3, 1.2),
    "lens_mm": 70.0,
    "clip_start": 0.1,
    "clip_end": 200.0,
}

PANEL_DEFAULT_TRANSFORM = {
    "location": (9.6, 10.0, 6.3),
    "rot_z_deg": 28.0,
    "rot_z_rad": math.radians(28.0),
    "width": 8.6,
    "height": 4.3,
}

RENDER_ENGINE = "BLENDER_EEVEE"
RENDER_RES_X = 1920
RENDER_RES_Y = 1080


# =============================================================================
# 3. COORDINATE BOUNDS, SCALE & MESH TOPOLOGY CONTRACT
# =============================================================================

REAL_WORLD_LENGTH_M = 2000.0
REAL_WORLD_WIDTH_M = 1400.0
METERS_PER_BU = 100.0

DOMAIN_LENGTH_X = 20.0
DOMAIN_WIDTH_Y = 14.0
X_MIN = -10.0
X_MAX = 10.0
Y_MIN = -7.0
Y_MAX = 7.0
BLOCK_BASE_Z = -1.8

# Top quad grid resolution: 320 x 224 quads -> 321 x 225 = 72,225 top vertices
GRID_QUADS_X = 320
GRID_QUADS_Y = 224
GRID_NX = GRID_QUADS_X + 1  # 321
GRID_NY = GRID_QUADS_Y + 1  # 225

# Smooth analytical Y densification near valley center (|Y| < 4.5 BU)
Y_DENSIFY_ALPHA = 0.65

# Representative A-A' cross-section X coordinate:
# Slices V-valley (S1) -> widening floor (S2) -> max-curvature asymmetric meander (S3) ->
# wide floodplain with BOTH active cutoff river & detached oxbow lake (S4).
X_SECTION = 0.80


def make_terrain_grid_xy() -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (xs[NX], ys[NY], X[NY, NX], Y[NY, NX]) with smooth Y densification near valley center."""
    xs = np.linspace(X_MIN, X_MAX, GRID_NX, dtype=np.float64)
    eta = np.linspace(-1.0, 1.0, GRID_NY, dtype=np.float64)
    ys = Y_MAX * (eta + Y_DENSIFY_ALPHA * (eta ** 3)) / (1.0 + Y_DENSIFY_ALPHA)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    return xs, ys, X, Y


# =============================================================================
# 4. TIMELINE, HOLD PLATEAUS & SEQUENTIAL SHAPE KEY WEIGHTS
# =============================================================================

FPS = 24
FRAME_START = 1
FRAME_END = 240
DURATION_SECONDS = FRAME_END / FPS  # 10.0 s

# 33 sequential Shape Keys (SK_00 .. SK_32) eliminate ghost channels during morph transitions
NUM_SHAPE_STEPS = 33
SHAPE_KEY_U_VALUES: Tuple[float, ...] = tuple(k / float(NUM_SHAPE_STEPS - 1) for k in range(NUM_SHAPE_STEPS))

# Stage plateaus aligned to exact 1/32 Shape Key grid points (0/32, 11/32, 21/32, 32/32)
# so all 4 canonical render frames (F25, F85, F150, F220) evaluate with 0.0000 blending error!
STAGE_U: Dict[int, float] = {
    1: 0.0,
    2: 11.0 / 32.0,  # 0.34375 (~0.33)
    3: 21.0 / 32.0,  # 0.65625 (~0.67)
    4: 1.0,
}

CANONICAL_FRAMES: Dict[int, int] = {
    1: 25,
    2: 85,
    3: 150,
    4: 220,
}

TRANSITION_CHECK_FRAMES: Tuple[int, int, int] = (54, 119, 184)

STAGE_WINDOWS = {
    "stage_1_hold": (1, 42),
    "morph_1_to_2": (43, 65),
    "stage_2_hold": (66, 107),
    "morph_2_to_3": (108, 130),
    "stage_3_hold": (131, 172),
    "morph_3_to_4": (173, 195),
    "stage_4_hold": (196, 240),
}

LABEL_WINDOWS: Dict[int, Tuple[int, int]] = {
    1: (1, 52),
    2: (60, 115),
    3: (125, 180),
    4: (190, 240),
}


def smootherstep_scalar(edge0: float, edge1: float, x: float) -> float:
    """Quintic C2 S-curve (zero 1st & 2nd derivatives at endpoints)."""
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smootherstep(edge0: float, edge1: float, x: np.ndarray | float) -> np.ndarray | float:
    """Vectorized quintic C2 S-curve."""
    t = np.clip((np.asarray(x, dtype=np.float64) - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def u_at_frame(frame: float) -> float:
    """Map animation frame [1..240] to evolution parameter u in [0.0, 1.0].

    Exact schedule:
        F1–42    : u = 0.00 (Stage 1 hold)
        F43–65   : smooth Bezier-like S-curve 0.00 -> 0.33 (midpoint F54 -> u = 0.165)
        F66–107  : u = 0.33 (Stage 2 hold)
        F108–130 : smooth S-curve 0.33 -> 0.67 (midpoint F119 -> u = 0.500)
        F131–172 : u = 0.67 (Stage 3 hold)
        F173–195 : smooth S-curve 0.67 -> 1.00 (midpoint F184 -> u = 0.835)
        F196–240 : u = 1.00 (Stage 4 hold)
    """
    f = float(frame)
    if f <= 42.0:
        return STAGE_U[1]
    if f < 66.0:
        s = smootherstep_scalar(42.0, 66.0, f)
        return STAGE_U[1] + (STAGE_U[2] - STAGE_U[1]) * s
    if f <= 107.0:
        return STAGE_U[2]
    if f < 131.0:
        s = smootherstep_scalar(107.0, 131.0, f)
        return STAGE_U[2] + (STAGE_U[3] - STAGE_U[2]) * s
    if f <= 172.0:
        return STAGE_U[3]
    if f < 196.0:
        s = smootherstep_scalar(172.0, 196.0, f)
        return STAGE_U[3] + (STAGE_U[4] - STAGE_U[3]) * s
    return STAGE_U[4]


def shape_key_weights_at_u(u: float, num_steps: int = NUM_SHAPE_STEPS) -> List[float]:
    """Compute sequential triangular weights (0 -> 1 -> 0) for `num_steps` shape keys.

    At any u in [0, 1], at most two adjacent keys (k, k+1) are active and sum to 1.0.
    This guarantees zero linear ghost-channel interpolation across the entire timeline.
    """
    u_clamped = max(0.0, min(1.0, float(u)))
    pos = u_clamped * float(num_steps - 1)
    k0 = int(math.floor(pos))
    k1 = min(k0 + 1, num_steps - 1)
    frac = pos - k0
    weights = [0.0] * num_steps
    if k0 == k1:
        weights[k0] = 1.0
    else:
        weights[k0] = 1.0 - frac
        weights[k1] = frac
    return weights


def shape_key_weights_at_frame(frame: float, num_steps: int = NUM_SHAPE_STEPS) -> List[float]:
    """Convenience wrapper returning sequential triangular weights for `frame`."""
    return shape_key_weights_at_u(u_at_frame(frame), num_steps=num_steps)


# =============================================================================
# 5. SCIENTIFIC TOPOGRAPHIC COLOR PALETTE (HEX + LINEAR RGBA)
# =============================================================================

def srgb_to_linear(c: float) -> float:
    """Convert single sRGB channel [0, 1] to scene-referred linear space."""
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    """Convert '#RRGGBB' hex color to Blender linear RGBA tuple."""
    h = hex_str.lstrip("#")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), float(alpha))


COLORS_HEX: Dict[str, str] = {
    "upland_green": "#5E7A48",
    "upland_dark": "#4A6339",
    "slope_soil": "#8E7355",
    "slope_dark": "#755C42",
    "floodplain_green": "#7FA65A",
    "cut_bank_terracotta": "#C4551A",
    "cut_bank_dark": "#A63E0B",
    "point_bar_sand": "#E5C983",
    "point_bar_warm": "#D4B06A",
    "water_shallow": "#1E8298",
    "water_deep": "#0F4F66",
    "oxbow_water": "#257A82",
    "bedrock_wall": "#4A453F",
    "alluvium_wall": "#B59B72",
    "world_bg": "#E9EEF2",
    "world_horizon": "#DCE4EC",
    "erosion_arrow": "#D94A1E",
    "flow_arrow": "#D8F3FF",
    "section_line": "#D62828",
    "cs_frame": "#F4F6F8",
    "cs_grid": "#9AA5B1",
    "cs_stroke": "#1F2933",
    "label_plate": "#1A222B",
    "label_text": "#F8FAFC",
    "label_leader": "#24303C",
    "label_anchor": "#E05A2B",
}

COLORS_LINEAR: Dict[str, Tuple[float, float, float, float]] = {
    name: hex_to_linear_rgba(hx) for name, hx in COLORS_HEX.items()
}


# =============================================================================
# 6. KINOSHITA INTRINSIC-ANGLE MEANDER & STAGE-4 NECK CUTOFF KINEMATICS
# =============================================================================

# Fixed normalized phase anchors on the central +Y gooseneck loop
PSI_NECK_IN = -0.82 * math.pi
PSI_NECK_OUT = +0.82 * math.pi
PSI_PLUG_IN = -0.64 * math.pi
PSI_PLUG_OUT = +0.64 * math.pi
PSI_OXBOW_IN = -0.45 * math.pi
PSI_OXBOW_OUT = +0.45 * math.pi


def _hermite_curve_2d(
    p0: np.ndarray, t0: np.ndarray, p1: np.ndarray, t1: np.ndarray, n_pts: int = 48
) -> np.ndarray:
    """Evaluate 2D cubic Hermite spline from p0 (tangent t0) to p1 (tangent t1)."""
    tau = np.linspace(0.0, 1.0, n_pts, dtype=np.float64)
    h00 = 2.0 * tau ** 3 - 3.0 * tau ** 2 + 1.0
    h10 = tau ** 3 - 2.0 * tau ** 2 + tau
    h01 = -2.0 * tau ** 3 + 3.0 * tau ** 2
    h11 = tau ** 3 - tau ** 2
    return (
        h00[:, None] * p0[None, :]
        + h10[:, None] * t0[None, :]
        + h01[:, None] * p1[None, :]
        + h11[:, None] * t1[None, :]
    )


def resample_polyline(
    x: np.ndarray, y: np.ndarray, n_samples: int
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Uniformly resample a 2D polyline by arc length to `n_samples` points.

    Returns (rx, ry, rs, rtheta, rkappa). Ideal for constant-topology water & arrow ribbons.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    dx = np.diff(x)
    dy = np.diff(y)
    ds = np.hypot(dx, dy)
    s_orig = np.concatenate([[0.0], np.cumsum(ds)])
    total_len = float(s_orig[-1])
    if total_len < 1e-9:
        z = np.zeros(n_samples, dtype=np.float64)
        return np.full(n_samples, x[0]), np.full(n_samples, y[0]), z, z, z
    s_new = np.linspace(0.0, total_len, n_samples, dtype=np.float64)
    rx = np.interp(s_new, s_orig, x)
    ry = np.interp(s_new, s_orig, y)
    step = total_len / float(max(n_samples - 1, 1))
    tx = np.gradient(rx, step)
    ty = np.gradient(ry, step)
    rtheta = np.arctan2(ty, tx)
    rkappa = np.gradient(np.unwrap(rtheta), step)
    return rx, ry, s_new, rtheta, rkappa


@lru_cache(maxsize=128)
def _compute_centerline_cached(u_key: int, n_pts: int) -> Dict[str, np.ndarray | float | int]:
    """Cached core implementation (quantized to 1e-6 precision)."""
    u = float(u_key) * 1e-6
    u = max(0.0, min(1.0, u))

    # Meander amplitude grows monotonically 0 -> 0.88 then gently settles during final plug closure
    u_amp = u - 0.10 * smootherstep_scalar(0.80, 1.0, u)

    # Kinoshita intrinsic-angle parameters calibrated to exact target sinuosities:
    # Stage 1 (u=0.00): ~1.04 | Stage 2 (u=0.33): ~1.28 | Stage 3 (u=0.67): ~1.88 | Stage 4 (u=1.00): ~2.42
    theta0 = 0.38 + 2.18 * u_amp - 0.83 * (u_amp ** 2)
    theta3 = 0.015 + 0.195 * (u_amp ** 1.15) - 0.04 * (u_amp ** 2.2)

    # Numerically compute mean cos(theta) over one cycle so projected X-wavelength stays anchored
    psi_test = np.linspace(0.0, 2.0 * np.pi, 256, endpoint=False)
    th_test = -theta0 * np.sin(psi_test) - theta3 * (
        np.cos(3.0 * psi_test) - 0.45 * np.sin(3.0 * psi_test)
    )
    mean_cos = max(float(np.mean(np.cos(th_test))), 0.28)

    lambda_x = 8.0 - 0.72 * u_amp
    lam = lambda_x / mean_cos

    # Span enough arc length to strictly cover X in [-11.5, +11.5]
    s_half_max = max(14.8 / mean_cos, 17.5)
    s = np.linspace(-s_half_max, s_half_max, n_pts, dtype=np.float64)
    ds = float(s[1] - s[0])
    psi = (2.0 * np.pi / lam) * s

    # Central +Y gooseneck boost creates authentic Omega neck pinch on central bend
    gooseneck = 0.37 * smootherstep_scalar(0.32, 0.85, u) * np.exp(-((psi / 2.22) ** 2))
    # Smooth outer taper keeps upstream/downstream exits centered cleanly near Y ~ 0
    end_taper = 1.0 - 0.85 * smootherstep(2.10 * np.pi, 2.95 * np.pi, np.abs(psi))

    phi = -0.10 * u_amp
    psi_p = psi + phi

    theta = end_taper * (1.0 + gooseneck) * (
        -theta0 * np.sin(psi_p)
        - theta3 * (np.cos(3.0 * psi_p) - 0.45 * np.sin(3.0 * psi_p))
    )

    cos_t = np.cos(theta)
    sin_t = np.sin(theta)
    x = np.zeros(n_pts, dtype=np.float64)
    y = np.zeros(n_pts, dtype=np.float64)
    x[1:] = np.cumsum(0.5 * (cos_t[:-1] + cos_t[1:]) * ds)
    y[1:] = np.cumsum(0.5 * (sin_t[:-1] + sin_t[1:]) * ds)

    mid = n_pts // 2
    x = x - x[mid] + 0.25 * u_amp

    in_dom = (x >= X_MIN) & (x <= X_MAX)
    y = y - 0.5 * (float(np.min(y[in_dom])) + float(np.max(y[in_dom])))
    y = y + 0.15 * smootherstep_scalar(0.25, 1.0, u)

    kappa = np.gradient(theta, ds)

    # Sinuosity inside [-10, +10]
    idx_dom = np.where(in_dom)[0]
    sinuosity = float((s[idx_dom[-1]] - s[idx_dom[0]]) / max(x[idx_dom[-1]] - x[idx_dom[0]], 1e-6))

    # Fixed neck, plug, and oxbow phase indices
    idx_in = int(np.argmin(np.abs(psi_p - PSI_NECK_IN)))
    idx_out = int(np.argmin(np.abs(psi_p - PSI_NECK_OUT)))
    idx_plug_in = int(np.argmin(np.abs(psi_p - PSI_PLUG_IN)))
    idx_plug_out = int(np.argmin(np.abs(psi_p - PSI_PLUG_OUT)))
    idx_ox_in = int(np.argmin(np.abs(psi_p - PSI_OXBOW_IN)))
    idx_ox_out = int(np.argmin(np.abs(psi_p - PSI_OXBOW_OUT)))

    # Smooth gentle cutoff chute across neck (gentle tangent scale -> zero overshoot, R_min > 1.2 BU!)
    p_in = np.array([x[idx_in], y[idx_in]], dtype=np.float64)
    p_out = np.array([x[idx_out], y[idx_out]], dtype=np.float64)
    chord_len = float(np.linalg.norm(p_out - p_in))
    chord_dir = (p_out - p_in) / max(chord_len, 1e-6)
    t_in_raw = np.array([cos_t[idx_in], sin_t[idx_in]], dtype=np.float64)
    t_out_raw = np.array([cos_t[idx_out], sin_t[idx_out]], dtype=np.float64)

    t_in = 0.78 * chord_dir + 0.22 * t_in_raw
    t_in = t_in / max(float(np.linalg.norm(t_in)), 1e-6) * (0.48 * chord_len)
    t_out = 0.78 * chord_dir + 0.22 * t_out_raw
    t_out = t_out / max(float(np.linalg.norm(t_out)), 1e-6) * (0.48 * chord_len)

    chute_xy = _hermite_curve_2d(p_in, t_in, p_out, t_out, n_pts=40)
    chute_x, chute_y, chute_s, chute_theta, chute_kappa = resample_polyline(
        chute_xy[:, 0], chute_xy[:, 1], 40
    )

    # Smooth Stage 4 cutoff transition parameters
    chute_alpha = smootherstep_scalar(0.75, 0.89, u)
    plug_alpha = smootherstep_scalar(0.84, 0.96, u)
    oxbow_alpha = smootherstep_scalar(0.85, 0.96, u)

    # Build continuous domain-trimmed active centerline (switches to cutoff chute once plugs seal)
    if plug_alpha > 0.5:
        raw_ax = np.concatenate([x[:idx_in], chute_x, x[idx_out + 1 :]])
        raw_ay = np.concatenate([y[:idx_in], chute_y, y[idx_out + 1 :]])
    else:
        raw_ax = x
        raw_ay = y
    dom_pad = (raw_ax >= X_MIN - 0.5) & (raw_ax <= X_MAX + 0.5)
    act_x, act_y, act_s, act_th, act_kp = resample_polyline(raw_ax[dom_pad], raw_ay[dom_pad], 240)

    # Oxbow lake interior centerline (resampled to fixed 96 points for constant-topology oxbow mesh)
    ox_x, ox_y, ox_s, ox_th, ox_kp = resample_polyline(
        x[idx_ox_in : idx_ox_out + 1], y[idx_ox_in : idx_ox_out + 1], 96
    )

    return {
        "u": u,
        "s": s,
        "x": x,
        "y": y,
        "theta": theta,
        "kappa": kappa,
        "psi_p": psi_p,
        "sinuosity": sinuosity,
        "idx_in": idx_in,
        "idx_out": idx_out,
        "idx_plug_in": idx_plug_in,
        "idx_plug_out": idx_plug_out,
        "idx_ox_in": idx_ox_in,
        "idx_ox_out": idx_ox_out,
        "chute_x": chute_x,
        "chute_y": chute_y,
        "chute_s": chute_s,
        "chute_theta": chute_theta,
        "chute_kappa": chute_kappa,
        "active_x": act_x,
        "active_y": act_y,
        "active_s": act_s,
        "active_theta": act_th,
        "active_kappa": act_kp,
        "oxbow_x": ox_x,
        "oxbow_y": ox_y,
        "oxbow_s": ox_s,
        "oxbow_theta": ox_th,
        "oxbow_kappa": ox_kp,
        "chute_alpha": chute_alpha,
        "plug_alpha": plug_alpha,
        "oxbow_alpha": oxbow_alpha,
    }


def compute_centerline(u: float, n_pts: int = 261) -> Dict[str, np.ndarray | float | int]:
    """Compute Kinoshita intrinsic-angle meander centerline + cutoff chute + oxbow loop at `u`.

    Returns dict with keys:
        x, y, s, theta, kappa, psi_p, sinuosity,
        idx_in, idx_out, idx_plug_in, idx_plug_out, idx_ox_in, idx_ox_out,
        chute_x, chute_y, chute_s, chute_theta, chute_kappa,
        active_x, active_y, active_s, active_theta, active_kappa,
        oxbow_x, oxbow_y, oxbow_s, oxbow_theta, oxbow_kappa,
        chute_alpha, plug_alpha, oxbow_alpha.
    """
    u_clamped = max(0.0, min(1.0, float(u)))
    return _compute_centerline_cached(int(round(u_clamped * 1e6)), int(n_pts))


# =============================================================================
# 7. LONGITUDINAL PROFILE, CHANNEL GEOMETRY & FAST VECTORIZED TERRAIN FIELD
# =============================================================================

def valley_base_elevation(x: np.ndarray | float, u: float) -> np.ndarray | float:
    """Longitudinal graded valley-floor / floodplain elevation Z_base(x, u).

    Slopes naturally downstream from upstream (X=-10) to downstream (X=+10) and lowers
    toward base level with reduced gradient as fluvial evolution u advances 0 -> 1.
    """
    u = max(0.0, min(1.0, float(u)))
    scalar_in = np.ndim(x) == 0
    x_arr = np.asarray(x, dtype=np.float64)
    t = (x_arr - X_MIN) / (X_MAX - X_MIN)

    z_downstream = 0.05 - 0.15 * u
    total_drop = 1.45 - 0.97 * (u ** 0.85)  # 1.45 BU (Stage 1) -> 0.48 BU (Stage 4)
    concavity = 1.38 - 0.22 * u

    t_clamped = np.clip(t, -0.15, 1.15)
    one_minus_t = np.maximum(1.0 - t_clamped, 0.0)
    z = z_downstream + total_drop * np.power(one_minus_t, concavity)

    over = t_clamped > 1.0
    if np.any(over):
        slope_end = -total_drop * concavity * (0.05 ** (concavity - 1.0))
        z = np.where(over, z_downstream + slope_end * (t_clamped - 1.0), z)

    return float(z) if scalar_in else z


def channel_params(u: float) -> Tuple[float, float, float]:
    """Return (half_width, bankfull_depth, freeboard) in Blender Units at evolution `u`.

    - half_width     : bankfull channel half-width (0.35 BU -> 0.48 BU = 35 m -> 48 m)
    - bankfull_depth : floodplain-to-thalweg baseline incision depth (0.36 -> 0.42 BU)
    - freeboard      : vertical drop from floodplain rim to water surface (0.11 -> 0.13 BU)
    """
    u = max(0.0, min(1.0, float(u)))
    half_width = 0.35 + 0.13 * (u ** 0.8)
    bankfull_depth = 0.36 + 0.06 * u
    freeboard = 0.11 + 0.02 * u
    return half_width, bankfull_depth, freeboard


def water_surface_z(x: np.ndarray | float, u: float) -> np.ndarray | float:
    """Sloped active river water surface Z_water(x, u) strictly nested inside channel banks."""
    _, _, freeboard = channel_params(u)
    return valley_base_elevation(x, u) - freeboard


def oxbow_water_z(u: float) -> float:
    """Calm, nearly flat water surface elevation for the detached Stage 4 oxbow lake."""
    cl = compute_centerline(u)
    z_mean = float(np.mean(water_surface_z(cl["oxbow_x"], u)))
    return z_mean - 0.02


def _closest_polyline_field(
    qx: np.ndarray,
    qy: np.ndarray,
    cx: np.ndarray,
    cy: np.ndarray,
    cs: np.ndarray,
    ctheta: np.ndarray,
    ckappa: np.ndarray,
    cpsi: Optional[np.ndarray] = None,
    chunk_size: int = 4096,
) -> Dict[str, np.ndarray]:
    """Ultra-fast pure-NumPy 2-level exact point-to-polyline projection (float32 L2-cache kernel).

    Evaluates 72,225 vertices in ~45-65 ms/step while maintaining exact C1 segment-projected
    distances, signed normal offsets, and curvature even across tight Omega meander necks.
    """
    orig_shape = qx.shape
    px32 = np.ascontiguousarray(qx.ravel(), dtype=np.float32)
    py32 = np.ascontiguousarray(qy.ravel(), dtype=np.float32)
    n_q = px32.size

    cx32 = np.ascontiguousarray(cx, dtype=np.float32)
    cy32 = np.ascontiguousarray(cy, dtype=np.float32)
    cs32 = np.ascontiguousarray(cs, dtype=np.float32)
    cth32 = np.ascontiguousarray(ctheta, dtype=np.float32)
    ckp32 = np.ascontiguousarray(ckappa, dtype=np.float32)
    cpsi32 = np.ascontiguousarray(cpsi, dtype=np.float32) if cpsi is not None else None

    n_c = cx32.size
    n_seg = n_c - 1

    vx32 = cx32[1:] - cx32[:-1]
    vy32 = cy32[1:] - cy32[:-1]
    inv_seg_len2 = np.float32(1.0) / np.maximum(vx32 * vx32 + vy32 * vy32, np.float32(1e-10))

    # Coarse stride (~30-35 coarse vertices) + local window
    stride = 6 if n_c > 110 else (2 if n_c > 30 else 1)
    cx_sub = cx32[::stride]
    cy_sub = cy32[::stride]
    rad = stride // 2 + 2
    loc_off = np.arange(-rad, rad + 1, dtype=np.int32)

    out_dist = np.empty(n_q, dtype=np.float64)
    out_sdist = np.empty(n_q, dtype=np.float64)
    out_x = np.empty(n_q, dtype=np.float64)
    out_y = np.empty(n_q, dtype=np.float64)
    out_s = np.empty(n_q, dtype=np.float64)
    out_kappa = np.empty(n_q, dtype=np.float64)
    out_psi = np.empty(n_q, dtype=np.float64) if cpsi32 is not None else None

    pi32 = np.float32(np.pi)
    twopi32 = np.float32(2.0 * np.pi)

    for start in range(0, n_q, chunk_size):
        end = min(start + chunk_size, n_q)
        b_len = end - start
        bx = px32[start:end]
        by = py32[start:end]

        dx_c = bx[:, None] - cx_sub[None, :]
        dy_c = by[:, None] - cy_sub[None, :]
        d2_c = dx_c * dx_c + dy_c * dy_c

        if cx_sub.size >= 3:
            # Primary coarse candidate for all points
            top2 = np.argpartition(d2_c, 2, axis=1)[:, :2].astype(np.int32)
            # Order top2 so col 0 is closer than col 1
            d0 = d2_c[np.arange(b_len), top2[:, 0]]
            d1 = d2_c[np.arange(b_len), top2[:, 1]]
            swap = d1 < d0
            c_best = np.where(swap, top2[:, 1], top2[:, 0]) * stride
            c_sec = np.where(swap, top2[:, 0], top2[:, 1]) * stride
            d_best = np.where(swap, d1, d0)
            d_sec = np.where(swap, d0, d1)

            # Refine primary window for every point
            seg_idx = np.clip(c_best[:, None] + loc_off[None, :], 0, n_seg - 1)
            sx0 = cx32[seg_idx]
            sy0 = cy32[seg_idx]
            svx = vx32[seg_idx]
            svy = vy32[seg_idx]
            t = ((bx[:, None] - sx0) * svx + (by[:, None] - sy0) * svy) * inv_seg_len2[seg_idx]
            np.clip(t, np.float32(0.0), np.float32(1.0), out=t)
            proj_x = sx0 + t * svx
            proj_y = sy0 + t * svy
            rx = bx[:, None] - proj_x
            ry = by[:, None] - proj_y
            d2 = rx * rx + ry * ry

            best_k = np.argmin(d2, axis=1)
            row_ar = np.arange(b_len)
            best_seg = seg_idx[row_ar, best_k]
            best_t = t[row_ar, best_k]
            best_px = proj_x[row_ar, best_k]
            best_py = proj_y[row_ar, best_k]
            best_d2 = d2[row_ar, best_k]

            # Refine secondary candidate ONLY where another meander limb is genuinely close!
            ambig = np.where((d_sec < d_best * np.float32(2.6) + np.float32(0.8)) & (np.abs(c_sec - c_best) > stride))[0]
            if ambig.size > 0:
                seg2 = np.clip(c_sec[ambig, None] + loc_off[None, :], 0, n_seg - 1)
                bx2 = bx[ambig, None]
                by2 = by[ambig, None]
                sx2 = cx32[seg2]
                sy2 = cy32[seg2]
                svx2 = vx32[seg2]
                svy2 = vy32[seg2]
                t2 = ((bx2 - sx2) * svx2 + (by2 - sy2) * svy2) * inv_seg_len2[seg2]
                np.clip(t2, np.float32(0.0), np.float32(1.0), out=t2)
                px2 = sx2 + t2 * svx2
                py2 = sy2 + t2 * svy2
                d2_2 = (bx2 - px2) ** 2 + (by2 - py2) ** 2
                k2 = np.argmin(d2_2, axis=1)
                ar2 = np.arange(ambig.size)
                win_d2 = d2_2[ar2, k2]
                better = win_d2 < best_d2[ambig]
                if np.any(better):
                    upd = ambig[better]
                    ub = ar2[better]
                    best_seg[upd] = seg2[ub, k2[ub]]
                    best_t[upd] = t2[ub, k2[ub]]
                    best_px[upd] = px2[ub, k2[ub]]
                    best_py[upd] = py2[ub, k2[ub]]
                    best_d2[upd] = win_d2[better]
            best_d = np.sqrt(best_d2)
        else:
            seg_idx = np.broadcast_to(np.arange(n_seg, dtype=np.int32)[None, :], (b_len, n_seg))
            sx0 = cx32[seg_idx]
            sy0 = cy32[seg_idx]
            svx = vx32[seg_idx]
            svy = vy32[seg_idx]
            t = ((bx[:, None] - sx0) * svx + (by[:, None] - sy0) * svy) * inv_seg_len2[seg_idx]
            np.clip(t, np.float32(0.0), np.float32(1.0), out=t)
            proj_x = sx0 + t * svx
            proj_y = sy0 + t * svy
            d2 = (bx[:, None] - proj_x) ** 2 + (by[:, None] - proj_y) ** 2
            best_k = np.argmin(d2, axis=1)
            row_ar = np.arange(b_len)
            best_seg = seg_idx[row_ar, best_k]
            best_t = t[row_ar, best_k]
            best_px = proj_x[row_ar, best_k]
            best_py = proj_y[row_ar, best_k]
            best_d = np.sqrt(d2[row_ar, best_k])

        th0 = cth32[best_seg]
        th1 = cth32[best_seg + 1]
        dth = (th1 - th0 + pi32) % twopi32 - pi32
        th_interp = th0 + best_t * dth
        nx = -np.sin(th_interp)
        ny = np.cos(th_interp)
        sdist = (bx - best_px) * nx + (by - best_py) * ny

        out_dist[start:end] = best_d
        out_sdist[start:end] = sdist
        out_x[start:end] = best_px
        out_y[start:end] = best_py
        out_s[start:end] = cs32[best_seg] + best_t * (cs32[best_seg + 1] - cs32[best_seg])
        out_kappa[start:end] = ckp32[best_seg] + best_t * (ckp32[best_seg + 1] - ckp32[best_seg])
        if cpsi32 is not None:
            out_psi[start:end] = cpsi32[best_seg] + best_t * (cpsi32[best_seg + 1] - cpsi32[best_seg])

    result = {
        "dist": out_dist.reshape(orig_shape),
        "signed_dist": out_sdist.reshape(orig_shape),
        "cx": out_x.reshape(orig_shape),
        "cy": out_y.reshape(orig_shape),
        "s": out_s.reshape(orig_shape),
        "kappa": out_kappa.reshape(orig_shape),
    }
    if out_psi is not None:
        result["psi"] = out_psi.reshape(orig_shape)
    return result


def _hash2d(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    """Fast deterministic uint32 lattice hash -> float64 in [0, 1)."""
    s_term = np.uint32((seed * 1442695041) & 0xFFFFFFFF)
    with np.errstate(over="ignore"):
        n = (
            ix.astype(np.uint32) * np.uint32(374761393)
            + iy.astype(np.uint32) * np.uint32(668265263)
            + s_term
        )
        n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
        n = n ^ (n >> np.uint32(16))
    return n.astype(np.float64) * (1.0 / 4294967296.0)


def _value_noise_2d(x: np.ndarray, y: np.ndarray, seed: int = 0) -> np.ndarray:
    """Smooth C2 quintic-interpolated 2D value noise in [0, 1)."""
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)

    v00 = _hash2d(ix, iy, seed)
    v10 = _hash2d(ix + 1, iy, seed)
    v01 = _hash2d(ix, iy + 1, seed)
    v11 = _hash2d(ix + 1, iy + 1, seed)

    nx0 = v00 + ux * (v10 - v00)
    nx1 = v01 + ux * (v11 - v01)
    return nx0 + uy * (nx1 - nx0)


def _fbm_2d(
    x: np.ndarray,
    y: np.ndarray,
    octaves: int = 4,
    lacunarity: float = 2.05,
    gain: float = 0.50,
    seed: int = 11,
) -> np.ndarray:
    """Multi-octave fractional Brownian motion in [-1, +1]."""
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for o in range(octaves):
        val += amp * (2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 31) - 1.0)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


def _ridged_multifractal_2d(
    x: np.ndarray,
    y: np.ndarray,
    octaves: int = 5,
    lacunarity: float = 2.12,
    gain: float = 0.52,
    seed: int = 101,
) -> np.ndarray:
    """Ridged multifractal mountain relief in [0, 1] for sharp watershed divides & spurs."""
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    weight = np.ones_like(x, dtype=np.float64)
    norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 47) - 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.65, 0.15, 1.0)
        val += amp * n
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


def _seg_dist_2d(
    X: np.ndarray, Y: np.ndarray, x0: float, y0: float, x1: float, y1: float
) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized Euclidean distance and normalized parameter t in [0, 1] to a 2D segment."""
    vx = x1 - x0
    vy = y1 - y0
    l2 = max(vx * vx + vy * vy, 1e-10)
    t = np.clip(((X - x0) * vx + (Y - y0) * vy) / l2, 0.0, 1.0)
    px = x0 + t * vx
    py = y0 + t * vy
    return np.hypot(X - px, Y - py), t


# Staggered North (+Y) & South (-Y) 1st-order dendritic tributary side-valleys + 2nd-order forks.
# Acute downstream confluence angles (~65 deg) carve interlocking spurs in Stage 1 and truncated
# valley-wall facets as the floodplain widens laterally in Stages 2-4.
_DENDRITIC_TRIBUTARIES = (
    # North (+Y) mountain slope
    (-7.2, 1.15, -9.4, 7.2, 0.46, 0.94, (
        (0.42, +1.55, 7.1, 0.25, 0.56),
        (0.62, -1.25, 7.1, 0.21, 0.48),
    )),
    (-3.1, 1.25, -5.6, 7.2, 0.52, 1.04, (
        (0.38, +1.85, 7.1, 0.27, 0.60),
        (0.65, -1.10, 7.1, 0.23, 0.50),
    )),
    (+0.9, 1.30, -1.6, 7.2, 0.50, 1.00, (
        (0.40, +1.95, 7.1, 0.28, 0.62),
        (0.68, -1.35, 7.1, 0.22, 0.48),
    )),
    (+4.8, 1.25, +2.3, 7.2, 0.48, 0.96, (
        (0.36, +1.80, 7.1, 0.26, 0.58),
        (0.66, -1.20, 7.1, 0.21, 0.46),
    )),
    (+8.5, 1.20, +6.3, 7.2, 0.42, 0.86, (
        (0.45, +1.45, 7.1, 0.23, 0.50),
    )),
    # South (-Y) mountain slope (staggered in X for natural interlocking spurs)
    (-5.6, -1.20, -8.1, -7.2, 0.48, 0.96, (
        (0.40, +1.70, -7.1, 0.26, 0.58),
        (0.65, -1.20, -7.1, 0.21, 0.48),
    )),
    (-1.4, -1.25, -3.9, -7.2, 0.52, 1.04, (
        (0.38, +1.90, -7.1, 0.27, 0.60),
        (0.66, -1.30, -7.1, 0.23, 0.50),
    )),
    (+2.8, -1.25, +0.3, -7.2, 0.50, 1.00, (
        (0.42, +1.85, -7.1, 0.27, 0.58),
        (0.68, -1.15, -7.1, 0.22, 0.48),
    )),
    (+6.8, -1.20, +4.4, -7.2, 0.44, 0.90, (
        (0.40, +1.70, -7.1, 0.24, 0.54),
        (0.64, -1.10, -7.1, 0.20, 0.44),
    )),
)

_STATIC_DEM_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}


def _compute_static_dem_fields(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Compute time-invariant physical DEM relief layers at arbitrary coordinates (X, Y).

    Caches large regular grid evaluations automatically so 33-step generation pays this cost
    only once (~450 ms) while single-point / cross-section queries evaluate identically!
    """
    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (
            X.shape,
            round(float(X.flat[0]), 6),
            round(float(X.flat[-1]), 6),
            round(float(Y.flat[0]), 6),
            round(float(Y.flat[-1]), 6),
            round(float(X.flat[X.size // 2]), 6),
            round(float(Y.flat[Y.size // 2]), 6),
        )
        cached = _STATIC_DEM_CACHE.get(cache_key)
        if cached is not None:
            return cached

    # 1. Domain-warped multi-octave mountain ridges & watershed divides
    qx = _fbm_2d(X * 0.24 + 1.3, Y * 0.24 - 0.8, octaves=3, seed=17)
    qy = _fbm_2d(X * 0.24 - 4.1, Y * 0.24 + 2.6, octaves=3, seed=53)
    ridged = _ridged_multifractal_2d(
        (X + 1.35 * qx) * 0.28, (Y + 1.35 * qy) * 0.28, octaves=5, seed=101
    )
    hills = _fbm_2d((X + 0.90 * qx) * 0.20, (Y + 0.90 * qy) * 0.20, octaves=4, seed=73)
    micro_rock = _fbm_2d(X * 1.55, Y * 1.55, octaves=3, seed=199)

    # 2. Branching dendritic tributary ravines / side-gullies
    wx = 0.34 * _fbm_2d(X * 0.35 + 3.1, Y * 0.35 - 1.7, octaves=3, seed=211)
    wy = 0.24 * _fbm_2d(X * 0.35 - 2.4, Y * 0.35 + 4.3, octaves=3, seed=257)
    Xw = X + wx
    Yw = Y + wy

    gully_carve = np.zeros_like(X, dtype=np.float64)
    gully_mask = np.zeros_like(X, dtype=np.float64)
    for xm, ym, xh, yh, depth, hw, forks in _DENDRITIC_TRIBUTARIES:
        d, t = _seg_dist_2d(Xw, Yw, xm, ym, xh, yh)
        lon_env = np.power(np.sin(np.pi * np.clip(t, 0.0, 1.0)), 0.55)
        w_loc = hw * (1.12 - 0.42 * t)
        u_prof = np.clip(1.0 - d / w_loc, 0.0, 1.0)
        gully_carve = np.maximum(gully_carve, depth * lon_env * np.power(u_prof, 1.55))
        gully_mask = np.maximum(gully_mask, lon_env * np.power(u_prof, 1.25))

        for ft, fdx, fy_end, fd, fw in forks:
            fx0 = xm + ft * (xh - xm)
            fy0 = ym + ft * (yh - ym)
            df, tf = _seg_dist_2d(Xw, Yw, fx0, fy0, fx0 + fdx, fy_end)
            f_env = np.power(np.clip(tf / 0.18, 0.0, 1.0), 0.70) * (1.0 - 0.45 * tf * tf)
            fw_loc = fw * (1.05 - 0.35 * tf)
            uf = np.clip(1.0 - df / fw_loc, 0.0, 1.0)
            gully_carve = np.maximum(gully_carve, fd * f_env * np.power(uf, 1.55))
            gully_mask = np.maximum(gully_mask, 0.85 * f_env * np.power(uf, 1.25))

    # 3. Natural patchy remnant river-terrace distribution along valley flanks
    terrace_noise = 0.5 + 0.5 * _fbm_2d(X * 0.22 + 7.4, Y * 0.16 - 3.2, octaves=2, seed=313)
    terrace_presence = smootherstep(0.32, 0.70, terrace_noise)

    out = {
        "ridged": ridged,
        "hills": hills,
        "micro_rock": micro_rock,
        "gully_carve": gully_carve,
        "gully_mask": np.clip(gully_mask, 0.0, 1.0),
        "terrace_presence": terrace_presence,
    }
    if cache_key is not None:
        if len(_STATIC_DEM_CACHE) >= 8:
            _STATIC_DEM_CACHE.clear()
        _STATIC_DEM_CACHE[cache_key] = out
    return out


def _asymmetric_channel_carve(
    dist: np.ndarray,
    signed_d: np.ndarray,
    kappa: np.ndarray,
    half_width: float,
    bankfull_depth: float,
    asym_strength: float,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Curvature-driven asymmetric channel carving gated strictly by Euclidean `dist < half_width`.

    - Uses true Euclidean `dist` to gate channel interior so open-ended polylines (such as the
      Stage-4 cutoff chute) terminate cleanly with rounded caps and NEVER leak along tangent rays.
    - Outer concave bank (cut bank): steep incised scarp & shifted deep thalweg
    - Inner convex bank (point bar): gentle slip-off slope
    - Inflection / riffle (kappa ~ 0): symmetric channel cross-section
    """
    inside = dist < half_width
    # Signed Euclidean radial coordinate: exact match to signed_d along polyline interior,
    # strictly bounded by |r| = dist / half_width >= 1.0 outside rounded segment endcaps!
    r = np.where(signed_d >= 0.0, dist, -dist) / half_width
    raw_dir = -np.tanh(1.65 * kappa)
    outer_dir = raw_dir * asym_strength
    a = 0.42 * outer_dir

    t = np.clip(0.5 * (r + 1.0), 0.0, 1.0)
    p = np.log(0.5) / np.log(np.clip(0.5 + 0.5 * a, 0.15, 0.85))
    t_w = np.power(t, p)
    base_prof = np.maximum(4.0 * t_w * (1.0 - t_w), 0.0)
    prof = np.power(base_prof, 0.78)
    pool_boost = 1.0 + 0.22 * np.abs(outer_dir)
    carve = np.where(inside, bankfull_depth * pool_boost * prof, 0.0)
    return carve, raw_dir, outer_dir, r


def _soft_ramp(x: np.ndarray, fillet: float) -> np.ndarray:
    """C1-smooth zero-tangent ramp: 0 for x <= 0, x^2 / (x + fillet) for x > 0."""
    xp = np.maximum(x, 0.0)
    return (xp * xp) / (xp + fillet)


def evaluate_terrain_field(X: np.ndarray, Y: np.ndarray, u: float) -> Dict[str, np.ndarray]:
    """Evaluate complete fluvial terrain, bedrock, water, and geomorphic masks at `(X, Y, u)`.

    Vectorized over arbitrary NumPy shapes (1D arrays or 2D meshgrids).

    Returns dict:
        z_terrain          : Terrain surface elevation (BU)
        z_bedrock          : Stratigraphic bedrock/alluvium interface elevation (BU, strictly < z_terrain)
        z_water            : Sloped active river water surface elevation (BU)
        dist_active        : Unsigned distance to active river centerline (BU)
        signed_dist_active : Signed lateral distance to active river centerline (+ left/+Y, - right/-Y)
        kappa_nearest      : Signed curvature kappa at nearest active centerline point (1/BU)
        erosion_mask       : [0, 1] Outer concave cut-bank erosion zone intensity
        deposition_mask    : [0, 1] Inner convex point-bar & Stage-4 alluvial-plug deposition intensity
        floodplain_mask    : [0, 1] Alluvial floodplain floor intensity (grows Stages 2->4)
        oxbow_mask         : [0, 1] Detached Stage-4 oxbow lake basin mask
        plug_mask          : [0, 1] Stage-4 alluvial neck-plug bar mask
        in_active_channel  : bool mask where wetted active river occupies terrain depression
    """
    u = max(0.0, min(1.0, float(u)))
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cl = compute_centerline(u)
    half_w, bf_depth, freeboard = channel_params(u)

    # Restrict Kinoshita polyline to domain + margin for maximum speed
    keep = (cl["x"] >= X_MIN - 1.5) & (cl["x"] <= X_MAX + 1.5)
    idx_k = np.where(keep)[0]
    i0, i1 = int(idx_k[0]), int(idx_k[-1]) + 1

    f_full = _closest_polyline_field(
        X, Y,
        cl["x"][i0:i1], cl["y"][i0:i1], cl["s"][i0:i1],
        cl["theta"][i0:i1], cl["kappa"][i0:i1], cl["psi_p"][i0:i1],
    )

    chute_alpha = float(cl["chute_alpha"])
    plug_alpha = float(cl["plug_alpha"])
    oxbow_alpha = float(cl["oxbow_alpha"])

    if chute_alpha > 1e-4:
        f_chute = _closest_polyline_field(
            X, Y,
            cl["chute_x"], cl["chute_y"], cl["chute_s"],
            cl["chute_theta"], cl["chute_kappa"],
        )
    else:
        f_chute = None

    # 1. Longitudinal graded baseline Z_base(X, u) & cached static DEM fields
    z_base = valley_base_elevation(X, u)
    dem = _compute_static_dem_fields(X, Y)
    ridged = dem["ridged"]
    hills = dem["hills"]
    micro_rock = dem["micro_rock"]
    gully_carve_raw = dem["gully_carve"]
    gully_mask_raw = dem["gully_mask"]
    terrace_presence = dem["terrace_presence"]

    # 2. Valley widening: steep V-profile (Stage 1) -> broad flat alluvial floodplain (Stage 4)
    y_belt = 0.12 * smootherstep_scalar(0.25, 1.0, u)
    bluff_scallop = (
        (0.44 * u) * np.sin(0.48 * X + 0.5)
        + (0.24 * u) * np.cos(0.96 * X - 0.85)
        + (0.28 * u) * hills
    )
    dist_belt = np.abs(Y - y_belt - bluff_scallop)

    fp_half_w = 0.05 + 1.00 * (u ** 1.1) + 2.65 * smootherstep_scalar(0.22, 0.96, u)
    # Keep Stage 1 V-valley crisp (small fillet 0.09), while Stages 2-4 sweep smoothly into organic bluffs (0.65)
    d_outside_river = _soft_ramp(f_full["dist"] - (half_w * (1.0 + 0.55 * u)), fillet=0.09 + 0.34 * u)
    d_outside_belt = _soft_ramp(dist_belt - fp_half_w, fillet=0.65)

    w_belt = smootherstep_scalar(0.05, 0.55, u)
    d_wall = (1.0 - w_belt) * d_outside_river + w_belt * d_outside_belt
    river_clearance = smootherstep(half_w * 1.15, half_w * 2.8, f_full["dist"])
    d_wall = d_wall * (0.25 + 0.75 * river_clearance)

    max_wall_h = 2.48 - 0.64 * (u ** 0.9)
    wall_slope = 0.64 - 0.14 * u
    wall_base = max_wall_h * np.tanh((wall_slope * d_wall) / max_wall_h)

    # 2b. Natural paired/unpaired river terraces (akarsu sekileri) along valley margins in Stages 2-4
    # Strictly monotonic bench transform: flattens slope on tread (h ~ 0.56 BU) & sharpens terrace riser scarp!
    terrace_amp = 0.62 * smootherstep_scalar(0.14, 0.58, u) * terrace_presence
    dh_terr = wall_base - 0.56
    terr_gauss = np.exp(-((dh_terr / 0.24) ** 2))
    wall_elev = wall_base - terrace_amp * dh_terr * terr_gauss
    terrace_mask = np.clip(terrace_amp * 1.55 * np.exp(-((dh_terr / 0.18) ** 2)), 0.0, 1.0)
    terrace_riser_mask = np.clip(
        terrace_amp * 1.40 * np.exp(-(((wall_base - 0.30) / 0.16) ** 2)), 0.0, 1.0
    )

    # 2c. Multi-octave domain-warped mountain ridges + branching dendritic tributary side-valleys
    upland_mask = smootherstep(0.20, 1.20, wall_elev)
    mtn_relief = (0.58 - 0.14 * u) * upland_mask * (0.68 * (ridged - 0.36) + 0.44 * hills)

    # Dendritic tributary ravines carve deeply down Stage-1 V-walls (interlocking spurs) and get
    # truncated/softened at their lower ends as lateral valley widening expands the floodplain!
    gully_wall_env = smootherstep(0.18, 0.92, wall_elev) * smootherstep(half_w * 1.55, half_w * 2.9, f_full["dist"])
    gully_aging = 1.0 - 0.25 * u
    gully_depth = gully_aging * gully_wall_env * gully_carve_raw
    gully_mask = np.clip(gully_wall_env * gully_mask_raw, 0.0, 1.0)

    # Rocky cliff micro-facets & subtle horizontal sedimentary cliff ledges on steep slopes
    rock_micro = (
        (0.048 - 0.012 * u) * smootherstep(0.16, 0.75, wall_elev) * micro_rock
        + 0.018 * smootherstep(0.32, 1.10, wall_elev) * np.sin(9.2 * wall_elev + 1.8 * hills)
    )

    # Combine valley wall + mountain ridges - dendritic ravines (strictly >= 0 outside channel!)
    wall_sculpted = np.maximum(wall_elev + mtn_relief - gully_depth + rock_micro, 0.0)
    # Keep smooth zero blending right at the floodplain toe
    wall_total = wall_sculpted * smootherstep(0.005, 0.12, wall_elev)

    fp_undul = (0.020 * smootherstep_scalar(0.45, 1.0, u)) * (1.0 - upland_mask) * (
        0.65 * hills + 0.35 * micro_rock
    )

    # 3. Curvature-driven asymmetric channel carving + Stage 4 neck cutoff + alluvial plugs
    asym_strength = smootherstep_scalar(0.08, 0.62, u)
    carve_full, raw_dir_full, _, r_full = _asymmetric_channel_carve(
        f_full["dist"], f_full["signed_dist"], f_full["kappa"], half_w, bf_depth, asym_strength
    )

    psi_near = f_full["psi"]
    abs_psi = np.abs(psi_near)
    throat_mask = smootherstep(0.45 * np.pi, 0.52 * np.pi, abs_psi) * (
        1.0 - smootherstep(0.77 * np.pi, 0.86 * np.pi, abs_psi)
    )
    plug_strength = plug_alpha * throat_mask

    oxbow_core = 1.0 - smootherstep(0.42 * np.pi, 0.50 * np.pi, abs_psi)
    carve_loop_mod = carve_full * (1.0 - plug_strength) * (1.0 - 0.12 * oxbow_alpha * oxbow_core)

    if f_chute is not None:
        carve_chute_raw, _, _, _ = _asymmetric_channel_carve(
            f_chute["dist"], f_chute["signed_dist"], f_chute["kappa"],
            half_w * 0.96, bf_depth, asym_strength * 0.55
        )
        carve_chute = chute_alpha * carve_chute_raw
    else:
        carve_chute = np.zeros_like(carve_full)

    carve_total = np.maximum(carve_loop_mod, carve_chute)

    # Alluvial neck-plug bars rise cleanly above water level right at the sealed loop throats
    plug_bar_mask = plug_strength * np.exp(-((f_full["dist"] / (half_w * 1.40)) ** 2))
    plug_mound = 0.044 * plug_bar_mask

    # Crisp cut-bank terrace scarp lip & gentle point-bar scroll deposit
    outer_coord = r_full * np.sign(raw_dir_full)
    curv_mag_raw = np.abs(raw_dir_full)
    stage_ramp = smootherstep_scalar(0.10, 0.58, u)

    cutbank_lip = (
        0.058 * curv_mag_raw * stage_ramp
        * smootherstep(0.82, 1.05, outer_coord)
        * (1.0 - smootherstep(1.35, 2.35, outer_coord))
        * (1.0 - plug_strength)
    )
    pointbar_scroll = (
        0.032 * curv_mag_raw * stage_ramp
        * smootherstep(-2.45, -1.15, outer_coord)
        * (1.0 - smootherstep(-0.95, -0.55, outer_coord))
        * (1.0 - plug_strength)
    )

    # 3b. Floodplain scroll-bar ridge-and-swale micro-topography (eski menderes sirtlari / goc izleri)
    # Concentric curved sand ridges & damp swales fanning behind migrating meanders in Stages 3-4!
    fp_zone_raw = 1.0 - smootherstep(0.10, 0.78, wall_elev)
    scroll_env = (
        smootherstep_scalar(0.28, 0.88, u)
        * smootherstep(0.14, 0.55, curv_mag_raw)
        * smootherstep(-4.2, -2.0, outer_coord)
        * (1.0 - smootherstep(-1.15, -0.78, outer_coord))
        * fp_zone_raw
        * (1.0 - plug_strength)
    )
    scroll_wave = np.sin((2.0 * np.pi / 0.36) * f_full["dist"] + 0.55 * hills)
    scroll_relief = 0.025 * scroll_env * scroll_wave
    scroll_swale_wet = np.clip(np.maximum(-scroll_wave, 0.0) * scroll_env, 0.0, 1.0)
    scroll_ridge_sand = np.clip(np.maximum(scroll_wave, 0.0) * scroll_env, 0.0, 1.0)

    # 4. Synchronized Geomorphological Masks (computed ahead of micro-bank modulation)
    in_abandoned_loop = 1.0 - smootherstep(0.75 * np.pi, 0.86 * np.pi, abs_psi)
    active_bank_factor = 1.0 - 0.85 * oxbow_alpha * in_abandoned_loop

    erosion_mask = np.clip(
        stage_ramp
        * smootherstep(0.15, 0.58, curv_mag_raw)
        * smootherstep(0.48, 0.86, outer_coord)
        * (1.0 - smootherstep(1.20, 1.70, outer_coord))
        * active_bank_factor,
        0.0,
        1.0,
    )

    pointbar_mask = (
        stage_ramp
        * smootherstep(0.15, 0.55, curv_mag_raw)
        * smootherstep(-2.45, -1.45, outer_coord)
        * (1.0 - smootherstep(-0.62, -0.15, outer_coord))
        * (1.0 - 0.50 * oxbow_alpha * oxbow_core)
    )
    deposition_mask = np.clip(
        np.maximum(np.maximum(pointbar_mask, 0.95 * plug_bar_mask), 0.34 * scroll_ridge_sand),
        0.0,
        1.0,
    )

    floodplain_mask = np.clip(
        smootherstep_scalar(0.12, 0.62, u) * (1.0 - smootherstep(0.12, 0.88, wall_elev)),
        0.0,
        1.0,
    )

    oxbow_mask = np.clip(
        oxbow_alpha * oxbow_core * (1.0 - smootherstep(half_w * 0.85, half_w * 1.15, f_full["dist"])),
        0.0,
        1.0,
    )

    # Organic bank micro-undulations (gravel ripples on point bars, slumped clay facets on cut banks;
    # zero inside thalweg so water depth clearance is 100% preserved!)
    bank_micro = (
        0.015 * pointbar_mask * micro_rock
        + 0.020 * erosion_mask * micro_rock
    ) * smootherstep(half_w * 0.55, half_w * 0.92, f_full["dist"])

    # Slight damp marsh basin apron around detached Stage-4 oxbow lake
    oxbow_wetland_halo = (
        oxbow_alpha
        * oxbow_core
        * smootherstep(half_w * 0.75, half_w * 1.10, f_full["dist"])
        * (1.0 - smootherstep(half_w * 1.35, half_w * 2.10, f_full["dist"]))
    )

    z_terrain = (
        z_base + wall_total + fp_undul
        - carve_total + plug_mound + cutbank_lip + pointbar_scroll
        + scroll_relief + bank_micro - 0.016 * oxbow_wetland_halo
    )

    # 5. Stratigraphic Bedrock Horizon Z_bedrock(X, Y, u)
    # Stage 1: bedrock V-valley (minimal alluvium); Stages 2->4: thickening alluvial valley fill
    alluv_thickness_max = 0.02 + 1.02 * smootherstep_scalar(0.06, 0.92, u)
    alluv_zone = 1.0 - smootherstep(0.06, 1.10, wall_elev)
    z_bedrock_valley = z_base - alluv_thickness_max * alluv_zone + wall_total * 0.96
    z_bedrock = np.minimum(z_bedrock_valley, z_terrain - 0.02)
    z_bedrock = np.maximum(z_bedrock, BLOCK_BASE_Z + 0.30)

    # 6. Physical Wetness & Exposed Rocky Cliff Masks (for photorealistic Blender & WebGL shaders!)
    z_water = water_surface_z(X, u)
    in_loop_bool = abs_psi <= 0.84 * np.pi
    if f_chute is not None and chute_alpha > 0.5:
        dist_active = np.where(in_loop_bool & (plug_alpha > 0.5), f_chute["dist"], np.minimum(f_full["dist"], f_chute["dist"]))
        sdist_active = np.where(in_loop_bool & (plug_alpha > 0.5), f_chute["signed_dist"], f_full["signed_dist"])
        kappa_active = np.where(in_loop_bool & (plug_alpha > 0.5), f_chute["kappa"], f_full["kappa"])
    else:
        dist_active = f_full["dist"]
        sdist_active = f_full["signed_dist"]
        kappa_active = f_full["kappa"]

    in_active_channel = (carve_total > freeboard) & (oxbow_mask < 0.5)

    # Wetness: submerged bed + wet shoreline fringe + oxbow wetland rim + damp scroll swales + gully creeks
    shore_wet = 1.0 - smootherstep(half_w * 0.85, half_w * 1.38, dist_active)
    wetness_mask = np.clip(
        np.maximum.reduce([
            shore_wet,
            0.90 * oxbow_mask,
            0.78 * oxbow_wetland_halo,
            0.65 * scroll_swale_wet,
            0.55 * gully_mask,
        ]),
        0.0,
        1.0,
    )

    # Exposed rock outcrop mask: steep Stage-1 canyon walls, dendritic gully scarps, terrace risers, high crags
    v_canyon_rock = (1.0 - 0.55 * u) * smootherstep(0.18, 1.05, wall_elev) * (1.0 - smootherstep(1.65, 2.35, wall_elev))
    crag_rock = smootherstep(0.58, 0.88, ridged) * upland_mask
    rock_slope_mask = np.clip(
        np.maximum.reduce([
            0.72 * v_canyon_rock,
            0.85 * gully_mask,
            0.80 * terrace_riser_mask,
            0.75 * crag_rock,
            0.50 * erosion_mask,
        ]),
        0.0,
        1.0,
    )

    return {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "z_water": z_water,
        "dist_active": dist_active,
        "signed_dist_active": sdist_active,
        "kappa_nearest": kappa_active,
        "erosion_mask": erosion_mask,
        "deposition_mask": deposition_mask,
        "floodplain_mask": floodplain_mask,
        "oxbow_mask": oxbow_mask,
        "plug_mask": np.clip(plug_bar_mask, 0.0, 1.0),
        "wetness_mask": wetness_mask,
        "rock_slope_mask": rock_slope_mask,
        "gully_mask": gully_mask,
        "terrace_mask": terrace_mask,
        "in_active_channel": in_active_channel,
    }


# =============================================================================
# 8. LANDFORM ANCHOR COORDINATES (FOR LABELS & 3D EROSION ARROWS)
# =============================================================================

def get_cut_bank_sites(u: float) -> List[Dict[str, float]]:
    """Return prominent active concave outer-bank (cut-bank) sites for 3D erosion arrows & labels.

    Each entry contains:
        x, y, z       : 3D position on the outer cut-bank scarp rim
        nx, ny        : Outward unit normal vector pointing into the eroding bank
        strength      : [0, 1] erosion intensity at evolution u
        bend_id       : Stable integer identifier across all frames (0..3)
    """
    u = max(0.0, min(1.0, float(u)))
    cl = compute_centerline(u)
    half_w, _, _ = channel_params(u)
    stage_ramp = smootherstep_scalar(0.12, 0.62, u)
    oxbow_alpha = float(cl["oxbow_alpha"])

    # Four canonical meander bends by normalized phase psi_p:
    #   bend 0: upstream +Y bend (-2.0*pi)  -- skip if too close to edge
    #   bend 1: upstream -Y bend (-1.0*pi)  -- prominent foreground bend
    #   bend 2: central  +Y bend ( 0.0*pi)  -- hero bend (fades out once cutoff seals into oxbow!)
    #   bend 3: downstream -Y bend (+1.0*pi)-- prominent downstream bend
    #   bend 4: downstream +Y bend (+1.85*pi) -- secondary downstream cut bank facing camera!
    target_phases = [
        (0, -1.00 * math.pi, False),
        (1,  0.00 * math.pi, True),   # central loop -> becomes oxbow in Stage 4
        (2, +1.00 * math.pi, False),
        (3, +1.72 * math.pi, False),
    ]

    sites: List[Dict[str, float]] = []
    psi_p = cl["psi_p"]
    for bend_id, psi_target, is_central_loop in target_phases:
        idx = int(np.argmin(np.abs(psi_p - psi_target)))
        cx = float(cl["x"][idx])
        cy = float(cl["y"][idx])
        if cx < X_MIN + 1.0 or cx > X_MAX - 1.0:
            continue
        th = float(cl["theta"][idx])
        kp = float(cl["kappa"][idx])
        curv_mag = abs(math.tanh(1.65 * kp))
        if curv_mag < 0.05:
            continue

        # Left normal N = (-sin(th), cos(th)); outer bank direction = -sign(kappa) * N
        sign_out = -1.0 if kp > 0.0 else 1.0
        nx = sign_out * (-math.sin(th))
        ny = sign_out * (math.cos(th))

        bx = cx + (half_w * 1.08) * nx
        by = cy + (half_w * 1.08) * ny
        fld = evaluate_terrain_field(np.array([bx]), np.array([by]), u)
        bz = float(fld["z_terrain"][0])

        active_fac = (1.0 - oxbow_alpha) if is_central_loop else 1.0
        strength = float(max(0.0, min(1.0, stage_ramp * curv_mag * active_fac)))

        sites.append({
            "bend_id": bend_id,
            "x": bx,
            "y": by,
            "z": bz,
            "cx": cx,
            "cy": cy,
            "nx": nx,
            "ny": ny,
            "kappa": kp,
            "strength": strength,
        })
    return sites


def get_feature_anchors(u: float) -> Dict[str, Tuple[float, float, float]]:
    """Return accurate 3D (x, y, z) anchor points on the terrain for educational callout labels."""
    u = max(0.0, min(1.0, float(u)))
    cl = compute_centerline(u)
    half_w, _, _ = channel_params(u)
    psi_p = cl["psi_p"]

    def _surface_pt(px: float, py: float) -> Tuple[float, float, float]:
        px_c = max(X_MIN + 0.1, min(X_MAX - 0.1, float(px)))
        py_c = max(Y_MIN + 0.1, min(Y_MAX - 0.1, float(py)))
        f = evaluate_terrain_field(np.array([px_c]), np.array([py_c]), u)
        return (px_c, py_c, float(f["z_terrain"][0]))

    def _water_pt(px: float, py: float) -> Tuple[float, float, float]:
        return (float(px), float(py), float(water_surface_z(px, u)))

    # Key bend indices
    i_central = int(np.argmin(np.abs(psi_p - 0.0)))
    i_up_neg = int(np.argmin(np.abs(psi_p - (-1.0 * math.pi))))
    i_dn_neg = int(np.argmin(np.abs(psi_p - (+1.0 * math.pi))))
    i_dn_pos = int(np.argmin(np.abs(psi_p - (+1.72 * math.pi))))

    # Stage 1: V-valley wall & vertical incision bed
    v_valley_wall = _surface_pt(-3.5, 2.3)
    vertical_incision = _water_pt(-0.5, float(np.interp(-0.5, cl["x"], cl["y"])))

    # Stage 2: Lateral erosion outer bend & widening valley floor
    lat_cx, lat_cy = float(cl["x"][i_central]), float(cl["y"][i_central])
    lat_th = float(cl["theta"][i_central])
    lat_nx, lat_ny = -math.sin(lat_th), math.cos(lat_th)
    lateral_erosion = _surface_pt(lat_cx + half_w * 1.15 * lat_nx, lat_cy + half_w * 1.15 * lat_ny)
    widening_floor = _surface_pt(3.8, 0.8)

    # Stage 3: Mature meander loop, outer cut bank (+Y central facing camera), inner point bar
    meander_bend = _water_pt(float(cl["x"][i_up_neg]), float(cl["y"][i_up_neg]))
    cut_bank_s3 = _surface_pt(lat_cx + half_w * 1.10 * lat_nx, lat_cy + half_w * 1.10 * lat_ny)
    point_bar_s3 = _surface_pt(lat_cx - half_w * 1.45 * lat_nx, lat_cy - half_w * 1.45 * lat_ny)

    # Stage 4: Broad floodplain, alluvial deposition (point bar / plug), detached oxbow lake
    floodplain_pt = _surface_pt(-6.0, 2.1)
    plug_idx = int(cl["idx_plug_out"])
    alluvium_pt = _surface_pt(float(cl["x"][plug_idx]), float(cl["y"][plug_idx]))
    ox_mid = len(cl["oxbow_x"]) // 2
    oxbow_lake_pt = (float(cl["oxbow_x"][ox_mid]), float(cl["oxbow_y"][ox_mid]), oxbow_water_z(u))

    # Downstream cut bank & point bar alternatives (useful in Stage 4 after central bend cuts off)
    dn_cx, dn_cy = float(cl["x"][i_dn_neg]), float(cl["y"][i_dn_neg])
    dn_th = float(cl["theta"][i_dn_neg])
    dn_nx, dn_ny = -math.sin(dn_th), math.cos(dn_th)
    dn_point_bar = _surface_pt(dn_cx + half_w * 1.45 * dn_nx, dn_cy + half_w * 1.45 * dn_ny)

    # A-A' section endpoints
    sec_a = _surface_pt(X_SECTION, Y_MIN + 0.35)
    sec_ap = _surface_pt(X_SECTION, Y_MAX - 0.35)

    return {
        "v_valley_wall": v_valley_wall,
        "vertical_incision": vertical_incision,
        "lateral_erosion": lateral_erosion,
        "widening_floor": widening_floor,
        "meander_bend": meander_bend,
        "cut_bank": cut_bank_s3,
        "point_bar": point_bar_s3,
        "floodplain": floodplain_pt,
        "alluvium": alluvium_pt,
        "oxbow_lake": oxbow_lake_pt,
        "downstream_point_bar": dn_point_bar,
        "section_A": sec_a,
        "section_Ap": sec_ap,
    }


def compute_geomorphic_telemetry(u: float) -> Dict[str, object]:
    """Compute realistic fluvial telemetry metrics at stage parameter `u` in [0, 1].

    Uses strictly standard Turkish geomorphology terminology (gelişim / dönüşüm / süreç).
    """
    u = max(0.0, min(1.0, float(u)))
    cl = compute_centerline(u)
    half_w, _, _ = channel_params(u)

    # Effective valley-floor width (in meters, 1 BU = 100 m):
    # Stage 1: narrow V-floor (~80 m) -> Stage 4: broad alluvial floodplain (~830 m)
    fp_half_w = 0.05 + 1.00 * (u ** 1.1) + 2.65 * smootherstep_scalar(0.22, 0.96, u)
    valley_width_m = round(2.0 * (fp_half_w + half_w * (1.0 + 0.15 * u)) * METERS_PER_BU, 1)

    # Longitudinal water drop & true river-course slope (%) along active channel arc length
    z_up = float(water_surface_z(X_MIN, u))
    z_dn = float(water_surface_z(X_MAX, u))
    drop_m = max(z_up - z_dn, 0.0) * METERS_PER_BU

    in_dom = (cl["active_x"] >= X_MIN) & (cl["active_x"] <= X_MAX)
    ax = cl["active_x"][in_dom]
    ay = cl["active_y"][in_dom]
    active_arc_bu = float(np.sum(np.hypot(np.diff(ax), np.diff(ay)))) if ax.size > 1 else DOMAIN_LENGTH_X
    active_sinuosity = round(active_arc_bu / DOMAIN_LENGTH_X, 2)
    channel_slope_pct = round(100.0 * drop_m / max(active_arc_bu * METERS_PER_BU, 1.0), 2)

    # Max vertical valley relief / incision depth & alluvial fill thickness (m)
    sec_y = np.linspace(Y_MIN, Y_MAX, 161)
    sec_x = np.full_like(sec_y, X_SECTION)
    fs = evaluate_terrain_field(sec_x, sec_y, u)
    incision_depth_m = round(float(np.max(fs["z_terrain"]) - np.min(fs["z_terrain"])) * METERS_PER_BU, 1)
    alluvial_thickness_m = round(float(np.max(fs["z_terrain"] - fs["z_bedrock"])) * METERS_PER_BU, 1)

    if u < 0.18:
        stage = 1
        stage_name_tr = "1. Gençlik Aşaması (V Profilli Vadi)"
        dominant_process_tr = "Derine Aşındırma (Dikey Kazıma)"
    elif u < 0.50:
        stage = 2
        stage_name_tr = "2. Geçiş Aşaması (Yana Aşındırma)"
        dominant_process_tr = "Yana Aşındırma ve Taban Genişlemesi"
    elif u < 0.84:
        stage = 3
        stage_name_tr = "3. Olgunluk Aşaması (Menderesli Vadi)"
        dominant_process_tr = "Mendereslenme (Çarpak ve Yığınak)"
    else:
        stage = 4
        stage_name_tr = "4. İleri Gelişim (Geniş Taşkın Ovası)"
        dominant_process_tr = "Taşkın Ovası, Boyun Kopması ve Birikim"

    return {
        "u": round(u, 5),
        "stage": stage,
        "stage_name_tr": stage_name_tr,
        "sinuosity": round(float(cl["sinuosity"]), 2),
        "active_sinuosity": active_sinuosity,
        "valley_width_m": valley_width_m,
        "channel_slope_pct": channel_slope_pct,
        "incision_depth_m": incision_depth_m,
        "alluvial_thickness_m": alluvial_thickness_m,
        "dominant_process_tr": dominant_process_tr,
        "chute_alpha": round(float(cl["chute_alpha"]), 4),
        "plug_alpha": round(float(cl["plug_alpha"]), 4),
        "oxbow_alpha": round(float(cl["oxbow_alpha"]), 4),
        "oxbow_active": bool(cl["oxbow_alpha"] > 0.35),
    }


if __name__ == "__main__":
    import time

    xs, ys, X, Y = make_terrain_grid_xy()
    t0 = time.perf_counter()
    min_water_clr = 1e9
    min_bedr_clr = 1e9
    for k in range(NUM_SHAPE_STEPS):
        u_k = SHAPE_KEY_U_VALUES[k]
        fld = evaluate_terrain_field(X, Y, u_k)
        cl = compute_centerline(u_k)
        f_cl = evaluate_terrain_field(cl["active_x"], cl["active_y"], u_k)
        min_water_clr = min(min_water_clr, float(np.min(f_cl["z_water"] - f_cl["z_terrain"])))
        min_bedr_clr = min(min_bedr_clr, float(np.min(fld["z_terrain"] - fld["z_bedrock"])))
    dt = time.perf_counter() - t0
    print(f"[config.py self-test] 33 steps x {X.size} verts = {dt:.2f} s ({dt / 33 * 1000:.1f} ms/step)")
    print(f"  min(Z_water - Z_bed)       = {min_water_clr:+.4f} BU")
    print(f"  min(Z_terrain - Z_bedrock) = {min_bedr_clr:+.4f} BU")
    for st in (1, 2, 3, 4):
        f_can = CANONICAL_FRAMES[st]
        u_can = u_at_frame(f_can)
        cl = compute_centerline(u_can)
        print(f"  Stage {st} (F{f_can:3d}, u={u_can:.2f}): sinuosity={cl['sinuosity']:.2f}, chute_k_max={np.max(np.abs(cl['chute_kappa'])):.2f}")
    print(f"  Turkish font (bold)   : {resolve_turkish_font(True)}")
    print(f"  Turkish font (regular): {resolve_turkish_font(False)}")
