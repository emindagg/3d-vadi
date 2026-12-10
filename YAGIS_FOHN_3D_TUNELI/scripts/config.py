"""
config.py — Shared Wind-Tunnel DEM & Exact Atmospheric Thermodynamics Contract
for YAGIS_FOHN_3D_TUNELI (9. Sınıf Coğrafya · 3. Ünite · COĞ.9.3.2).

Pure Python + NumPy (zero bpy dependency) so Blender 5.3.1 modules, the WebGL `.vdem`
exporter, and standalone verification tests share 100% identical terrain geometry,
orographic/Föhn adiabatic thermodynamics, frontal air-mass mechanics, convective
Kırkikindi instability, and 3D atmospheric probe physics.

Shared Block Footprint:
    X in [-12.0, +12.0] (24.0 BU), Y in [-7.0, +7.0] (14.0 BU), base Z = -1.6 BU.
    Sea level Z = 0.0 BU; vertical elevation scale 1 BU_Z = 800 m (2400 m default peak = 3.0 BU).
"""

from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# 1. PROJECT DIRECTORIES, OUTPUT PATHS & TURKISH UNICODE FONTS
# =============================================================================

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
BLENDER_DIR = os.path.join(PROJECT_ROOT, "blender")
RENDERS_DIR = os.path.join(PROJECT_ROOT, "renders")
ANIMATION_DIR = os.path.join(PROJECT_ROOT, "animation")
DOCS_DIR = os.path.join(PROJECT_ROOT, "documentation")
WEB_DIR = os.path.join(PROJECT_ROOT, "web")
WEB_DATA_DIR = os.path.join(WEB_DIR, "data")

BLEND_FILE_PATH = os.path.join(BLENDER_DIR, "yagis_fohn_tuneli.blend")
MP4_OUTPUT_PATH = os.path.join(ANIMATION_DIR, "yagis_fohn_tuneli.mp4")

STAGE_RENDER_PATHS: Dict[int, str] = {
    1: os.path.join(RENDERS_DIR, "stage_01_yamac_yagisi.png"),
    2: os.path.join(RENDERS_DIR, "stage_02_fohn_ruzgari.png"),
    3: os.path.join(RENDERS_DIR, "stage_03_cephe_yagisi.png"),
    4: os.path.join(RENDERS_DIR, "stage_04_yukselim_yagisi.png"),
}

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
    """Return first existing Windows Unicode TTF font supporting Turkish characters."""
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_REGULAR_CANDIDATES
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


# =============================================================================
# 2. COLLECTIONS, CANONICAL OBJECTS, MATERIALS & STUDIO FRAMING
# =============================================================================

COL_TERRAIN = "COL_Terrain"
COL_WEATHER = "COL_Weather"
COL_PANELS = "COL_Panels"
COL_LABELS = "COL_Labels"
COL_STUDIO = "COL_Studio"

ALL_COLLECTIONS: Tuple[str, ...] = (
    COL_TERRAIN,
    COL_WEATHER,
    COL_PANELS,
    COL_LABELS,
    COL_STUDIO,
)

OBJ_TERRAIN_ORO = "Terrain_Orografik"
OBJ_TERRAIN_OVA = "Terrain_Ova"
OBJ_PANEL_ORO = "Panel_Orografik_Root"
OBJ_PANEL_CEPHE = "Panel_Cephe_Root"
OBJ_PANEL_YUKSELIM = "Panel_Yukselim_Root"
OBJ_CAM_MAIN = "Cam_Main"
OBJ_CAM_PROFILE = "Cam_Profile"

# Unified material registry aligned with @meteo (#119), @overlay (#117), and @studio (#117)
MAT_NAMES: Dict[str, str] = {
    # Terrains & walls
    "oro_terrain": "Mat_Oro_Terrain",
    "plain_terrain": "Mat_Plain_Terrain",
    "block_walls": "Mat_Block_Walls",
    # Sea & surface props
    "sea_water": "Mat_Sea_Water",
    "sea_surface": "Mat_Sea_Water",
    "sea_cutaway": "Mat_Sea_Cutaway",
    "snow_layer": "Mat_Snow_Layer",
    "town_wall": "Mat_Town_Wall",
    "town_roof": "Mat_Town_Roof",
    "pier_wood": "Mat_Pier_Wood",
    "boat_hull": "Mat_Boat_Hull",
    "forest_lush": "Mat_Forest_Lush",
    "orchard_foliage": "Mat_Orchard_Foliage",
    "tree_trunk": "Mat_Tree_Trunk",
    # Volumetric clouds & precipitation
    "cloud_volumetric": "Mat_Cloud_Volumetric",
    "cloud_light": "Mat_Cloud_Volumetric",
    "cloud_base": "Mat_Cloud_Base",
    "cloud_storm_base": "Mat_Cloud_Storm_Base",
    "rain_streak": "Mat_Rain_Streak",
    "rain_curtain": "Mat_Rain_Streak",
    "rain_heavy": "Mat_Rain_Heavy",
    "snow_puff": "Mat_Snow_Puff",
    "snow_curtain": "Mat_Snow_Puff",
    "lightning_core": "Mat_Lightning_Glow",
    # Airflow, front wedge, thermals & sensor probe
    "flow_humid_cool": "Mat_Flow_Humid_Blue",
    "flow_wet_ascent": "Mat_Flow_Humid_Blue",
    "flow_fohn_warm": "Mat_Flow_Fohn_Hot",
    "front_cold_wedge": "Mat_Cold_Wedge_Blue",
    "front_warm_flow": "Mat_Warm_Air_Amber",
    "front_line_glow": "Mat_Front_Line",
    "thermal_updraft": "Mat_Thermal_Updraft",
    "probe_metal": "Mat_Probe_Body",
    "probe_glow": "Mat_Probe_Tip",
    # Self-lit 3D profile panels & educational labels
    "panel_backing": "Mat_Panel_Backing",
    "panel_border": "Mat_Panel_Border",
    "panel_grid": "Mat_Panel_Grid",
    "panel_text": "Mat_Panel_Text",
    "panel_silhouette": "Mat_Panel_Silhouette",
    "panel_lcl_line": "Mat_Panel_LCL_Line",
    "panel_curve_cool": "Mat_Panel_Curve_Cool",
    "panel_curve_wet": "Mat_Panel_Curve_Wet",
    "panel_curve_warm": "Mat_Panel_Curve_Warm",
    "panel_cold_fill": "Mat_Panel_Cold_Fill",
    "panel_warm_fill": "Mat_Panel_Warm_Fill",
    "panel_rain_zone": "Mat_Panel_Rain_Zone",
    "label_plate": "Mat_Label_Plate",
    "label_text": "Mat_Label_Text",
    "label_leader": "Mat_Label_Leader",
    "label_anchor": "Mat_Label_Anchor",
}

CAM_MAIN_CONFIG = {
    "location": (34.5, -67.5, 48.5),
    "target": (1.8, 1.5, 1.5),
    "lens_mm": 70.0,
    "clip_start": 0.1,
    "clip_end": 240.0,
}

PANEL_DEFAULT_TRANSFORM = {
    "location": (12.4, 10.0, 7.8),
    "rot_z_deg": 25.4,
    "rot_z_rad": math.radians(25.4),
    "width": 8.4,
    "height": 5.2,
}

RENDER_ENGINE = "BLENDER_EEVEE"
RENDER_RES_X = 1920
RENDER_RES_Y = 1080


# =============================================================================
# 3. COORDINATE BOUNDS, VERTICAL SCALE & TIMELINE CONTRACT
# =============================================================================

DOMAIN_LENGTH_X = 24.0
DOMAIN_WIDTH_Y = 14.0
X_MIN = -12.0
X_MAX = +12.0
Y_MIN = -7.0
Y_MAX = +7.0
BLOCK_BASE_Z = -1.6
SEA_LEVEL_Z = 0.0

# Elevation scale: 1 BU vertical = 800 m (2400 m default peak = 3.0 BU, 3200 m = 4.0 BU)
METERS_PER_BU_Z = 800.0
VALLEY_FLOOR_M = 220.0
VALLEY_FLOOR_Z = VALLEY_FLOOR_M / METERS_PER_BU_Z  # 0.275 BU
DEFAULT_MOUNTAIN_HEIGHT_M = 2400.0
MIN_MOUNTAIN_HEIGHT_M = 800.0
MAX_MOUNTAIN_HEIGHT_M = 3200.0

X_COAST = -5.00
X_CREST = +0.20
X_VALLEY_TOE = +5.20
X_FRONT_SURFACE = +0.40  # Mode 2: Frontal surface contact line

# High-resolution Blender grid: 320 x 224 quads -> 321 x 225 = 72,225 top vertices
GRID_QUADS_X = 320
GRID_QUADS_Y = 224
GRID_NX = GRID_QUADS_X + 1
GRID_NY = GRID_QUADS_Y + 1

# Animation timeline (240 frames @ 24 FPS)
# Regime 1 (Orographic & Föhn): F1..120 | Regime 2 (Frontal): F121..180 | Regime 3 (Convective): F181..240
FPS = 24
FRAME_START = 1
FRAME_END = 240
REGIME_1_END = 120
REGIME_2_END = 180

CANONICAL_FRAMES: Dict[int, int] = {
    1: 25,   # S1: Yamaç (Orografik) Yağışı (H=2400m, T0=16°C, RH=85%)
    2: 85,   # S2: Şiddetli Föhn Rüzgârı & Kar Erimesi (H=2800m, T0=16°C, RH=88%)
    3: 150,  # S3: Cephe (Frontal) Yağışı (Soğuk 4°C vs Sıcak 22°C, RH=82%)
    4: 220,  # S4: Yükselim (Konveksiyonel / Kırkikindi) Yağışı (Zemin 34°C, RH=74%)
}

LABEL_WINDOWS: Dict[int, Tuple[int, int]] = {
    1: (1, 55),
    2: (65, 118),
    3: (125, 178),
    4: (185, 240),
}

STAGE_METADATA = [
    {
        "id": 1,
        "mode": "orografik",
        "frame": 25,
        "short": "1. Yamaç Yağışı",
        "title": "Yamaç (Orografik) Yağışı — Denizden Gelen Nemli Hava ve Yoğunlaşma",
    },
    {
        "id": 2,
        "mode": "orografik",
        "frame": 85,
        "short": "2. Föhn Rüzgârı",
        "title": "Föhn Rüzgârı (+1,0 °C/100 m) — Yağmur Gölgesi ve Kar Erimesi",
    },
    {
        "id": 3,
        "mode": "cephe",
        "frame": 150,
        "short": "3. Cephe Yağışı",
        "title": "Cephe (Frontal) Yağışı — Soğuk Kama Üzerinde Yükselen Sıcak Hava",
    },
    {
        "id": 4,
        "mode": "yukselim",
        "frame": 220,
        "short": "4. Yükselim (Kırkikindi)",
        "title": "Yükselim (Konveksiyonel) Yağışı — Termik Yükselim ve Kümülonimbus",
    },
]


def smootherstep_scalar(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smootherstep(edge0: float, edge1: float, x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip((np.asarray(x, dtype=np.float64) - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def make_grid_xy(nx: int = GRID_NX, ny: int = GRID_NY) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    xs = np.linspace(X_MIN, X_MAX, nx, dtype=np.float64)
    ys = np.linspace(Y_MIN, Y_MAX, ny, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    return xs, ys, X, Y


def regime_at_frame(frame: float) -> str:
    f = float(frame)
    if f <= float(REGIME_1_END):
        return "orografik"
    if f <= float(REGIME_2_END):
        return "cephe"
    return "yukselim"


def fohn_blend_at_frame(frame: float) -> float:
    """Smooth 0 -> 1 blend between S1 (moderate orographic focus) and S2 (intense Föhn & snow-melt)."""
    return smootherstep_scalar(45.0, 72.0, float(frame))


# =============================================================================
# 4. COLOR PALETTE (HEX + LINEAR RGBA)
# =============================================================================

def srgb_to_linear(c: float) -> float:
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    return (
        srgb_to_linear(int(h[0:2], 16) / 255.0),
        srgb_to_linear(int(h[2:4], 16) / 255.0),
        srgb_to_linear(int(h[4:6], 16) / 255.0),
        float(alpha),
    )


COLORS_HEX: Dict[str, str] = {
    "sea_shallow": "#1A8DA3",
    "sea_deep": "#0B4666",
    "coastal_sand": "#D6C39A",
    "windward_forest": "#2D5E34",
    "windward_lush": "#487E45",
    "alpine_granite": "#6C6A67",
    "alpine_snow": "#F0F5FA",
    "leeward_ochre": "#B89A63",
    "leeward_dry": "#9F8454",
    "steppe_gold": "#C5A869",
    "steppe_green": "#7D8B52",
    "bedrock_wall": "#47433E",
    "sediment_wall": "#A99372",
    "cloud_bright": "#F4F7FB",
    "cloud_shadow": "#7D8A99",
    "cloud_storm": "#485463",
    "rain_blue": "#38BDF8",
    "snow_white": "#F8FAFC",
    "humid_cyan": "#0EA5E9",
    "fohn_orange": "#EA580C",
    "fohn_red": "#DC2626",
    "cold_arctic": "#2563EB",
    "warm_amber": "#F59E0B",
    "thermal_gold": "#F97316",
    "lightning_yellow": "#FDE047",
    "world_sky": "#E4EEF7",
    "label_plate": "#14202C",
    "label_text": "#F8FAFC",
    "label_leader": "#1D2C3A",
    "label_anchor": "#EA580C",
}

COLORS_LINEAR: Dict[str, Tuple[float, float, float, float]] = {
    k: hex_to_linear_rgba(v) for k, v in COLORS_HEX.items()
}


# =============================================================================
# 5. DETERMINISTIC PURE-NUMPY NOISE PRIMITIVES
# =============================================================================

def _hash2d(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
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
    return (v00 + ux * (v10 - v00)) + uy * ((v01 + ux * (v11 - v01)) - (v00 + ux * (v10 - v00)))


def _fbm_2d(
    x: np.ndarray, y: np.ndarray, octaves: int = 4, lacunarity: float = 2.05, gain: float = 0.50, seed: int = 23
) -> np.ndarray:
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


def _ridged_2d(
    x: np.ndarray, y: np.ndarray, octaves: int = 5, lacunarity: float = 2.12, gain: float = 0.52, seed: int = 113
) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    weight = np.ones_like(x, dtype=np.float64)
    norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 47) - 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.62, 0.16, 1.0)
        val += amp * n
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


# =============================================================================
# 6. TERRAIN MODE A — COASTAL MOUNTAIN & RAIN-SHADOW VALLEY (LIVE SCALABLE DEM)
# =============================================================================

_ORO_BASE_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}
_ORO_CREST_BASE_Z = 0.145  # z_base value at the mountain spine X ~ +0.20


def _evaluate_orographic_base_components(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Compute height-independent base seabed/valley `z_base` and unit-normalized ridge `ridge_norm` [0, 1].

    This exact decomposition allows WebGL to scale mountain summit height `800..3200 m` LIVE at 60 FPS
    via `z = z_base + (H_m / 800.0 - z_base_crest) * ridge_norm` with pinned coastline & valley towns!
    """
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (X.shape, round(float(X.flat[0]), 5), round(float(X.flat[-1]), 5))
        cached = _ORO_BASE_CACHE.get(cache_key)
        if cached is not None:
            return cached

    qx = _fbm_2d(X * 0.24 + 1.2, Y * 0.24 - 0.9, octaves=3, seed=31)
    qy = _fbm_2d(X * 0.24 - 2.9, Y * 0.24 + 1.8, octaves=3, seed=67)
    ridged = _ridged_2d((X + 1.15 * qx) * 0.30, (Y + 1.15 * qy) * 0.30, octaves=5, seed=113)
    hills = _fbm_2d((X + 0.80 * qx) * 0.22, (Y + 0.80 * qy) * 0.22, octaves=4, seed=79)
    micro = _fbm_2d(X * 1.50, Y * 1.50, octaves=3, seed=197)

    # Natural organic coastline curving gently around X_COAST = -5.0
    coast_x = X_COAST + 0.48 * np.sin(0.55 * Y + 0.4) + 0.24 * hills
    d_land = X - coast_x  # < 0 sea, > 0 land

    # 1. Invariant base surface Z_base(X, Y):
    #    - Coastal seabed X < coast_x dropping smoothly to -0.75 BU
    #    - Flat coastal fishing town bench near X in [-5.0, -4.1]
    #    - Gentle ramp across mountain footprint up to interior leeward valley floor (Z = 0.275 BU = 220 m!)
    z_seabed = -0.76 * np.tanh(0.45 * np.maximum(-d_land, 0.0)) + 0.03 * hills * smootherstep(0.5, 2.5, -d_land)
    # Interior valley floor at +0.275 BU (220 m) with subtle dry alluvial hills far east (X > 10.6)
    valley_pad = np.exp(-((((X - 8.4) / 2.2) ** 2) + ((Y / 2.6) ** 2)))
    valley_base = VALLEY_FLOOR_Z * smootherstep(-0.2, 5.2, d_land)
    valley_undul = (
        0.045 * smootherstep(5.0, 9.5, X) * (1.0 - 0.85 * valley_pad) * hills
        + 0.16 * smootherstep(10.2, 12.0, X) * (0.5 + 0.5 * ridged)
    )
    sea_to_land = smootherstep(-0.28, +0.28, d_land)
    z_base = (1.0 - sea_to_land) * z_seabed + sea_to_land * (valley_base + valley_undul)

    # 2. Unit-normalized Doğu Karadeniz / Kaçkar asymmetric mountain ridge field `ridge_norm` in [0, 1]
    #    Crest spine meanders organically around X_CREST = +0.20!
    crest_x = X_CREST + 0.55 * np.sin(0.42 * Y - 0.5) + 0.40 * hills
    dx_crest = X - crest_x
    # Asymmetric profile: broad windward coastal ascent (sigma=2.75), slightly steeper leeward escarpment (sigma=2.25)
    sigma_x = np.where(dx_crest < 0.0, 2.75, 2.25)
    # Crisp alpine spine silhouette
    gauss_ridge = np.exp(-((np.abs(dx_crest) / sigma_x) ** 1.85))
    # Strictly zero in sea (d_land <= 0.35) and strictly zero on interior leeward valley plain (X >= 5.65)!
    foot_mask = smootherstep(0.25, 1.35, d_land) * (1.0 - smootherstep(4.25, 5.65, X))

    # Multi-octave craggy alpine peaks + deeply incised windward humid valleys draining to sea!
    windward_gullies = np.zeros_like(X, dtype=np.float64)
    for y_g, tilt_g, depth_g, w_g in (
        (+4.4, +0.16, 0.22, 0.88),
        (+1.3, -0.14, 0.24, 0.92),
        (-1.8, +0.15, 0.23, 0.90),
        (-4.6, -0.14, 0.20, 0.84),
    ):
        yg_line = y_g + tilt_g * (X + 2.2) + 0.35 * hills
        dg = np.abs(Y - yg_line)
        # Deepest mid-windward slope, tapering gently before crest so skyline stays continuous!
        g_env = smootherstep(-4.6, -2.5, X) * (1.0 - smootherstep(-0.6, +0.5, X))
        windward_gullies = np.maximum(
            windward_gullies, depth_g * g_env * np.power(np.clip(1.0 - dg / w_g, 0.0, 1.0), 1.5)
        )

    # Secondary leeward erosion rills on the dry rain-shadow escarpment
    leeward_rills = np.zeros_like(X, dtype=np.float64)
    for y_r, depth_r in ((+3.4, 0.14), (-0.4, 0.16), (-3.8, 0.14)):
        dr = np.abs(Y - (y_r + 0.28 * hills))
        r_env = smootherstep(0.6, 2.0, X) * (1.0 - smootherstep(4.0, 5.2, X))
        leeward_rills = np.maximum(
            leeward_rills, depth_r * r_env * np.power(np.clip(1.0 - dr / 0.78, 0.0, 1.0), 1.5)
        )

    # Combine spine + alpine ridged multifractal peaks - gullies
    # Guarantee a dramatic hero peak near Y ~ 0..+2 reaches exact 1.0 while keeping full range undulating
    y_hero_mod = 0.86 + 0.16 * np.cos(0.42 * Y - 0.35)
    raw_ridge = (
        foot_mask
        * gauss_ridge
        * y_hero_mod
        * (0.76 + 0.36 * ridged + 0.12 * hills + 0.03 * micro)
        - foot_mask * (windward_gullies + leeward_rills)
    )
    raw_ridge = np.maximum(raw_ridge, 0.0)

    # Normalize against canonical peak factor (~0.985) so H=2400m -> 2400m & H=3200m -> 3200m accurately
    ridge_norm = np.clip(raw_ridge / 0.985, 0.0, 1.0)

    # Masks (height-independent / smoothly tied to windward vs leeward geography!)
    sea_mask = np.clip(1.0 - sea_to_land, 0.0, 1.0)
    is_windward = 1.0 - smootherstep(-0.35, +0.55, dx_crest)
    is_leeward = smootherstep(-0.25, +0.65, dx_crest)

    windward_forest_mask = np.clip(
        sea_to_land * is_windward * smootherstep(0.05, 0.25, d_land) * (1.0 - smootherstep(0.66, 0.90, ridge_norm)),
        0.0,
        1.0,
    )
    cliff_rock_mask = np.clip(
        np.maximum.reduce([
            0.82 * smootherstep(0.35, 0.80, ridge_norm) * (0.55 + 0.45 * ridged),
            0.90 * (windward_gullies / 0.18),
            0.75 * (leeward_rills / 0.14),
        ]) * sea_to_land,
        0.0,
        1.0,
    )
    alpine_crest_mask = np.clip(smootherstep(0.62, 0.92, ridge_norm), 0.0, 1.0)
    leeward_dry_mask = np.clip(sea_to_land * is_leeward * (1.0 - smootherstep(0.60, 0.86, ridge_norm)), 0.0, 1.0)
    # Snow potential: covers high alpine crest & upper leeward snowfield (melts dynamically with Föhn!)
    snow_potential_mask = np.clip(
        smootherstep(0.48 - 0.10 * is_leeward + 0.08 * hills, 0.78, ridge_norm) * (1.0 - 0.25 * cliff_rock_mask),
        0.0,
        1.0,
    )

    out = {
        "z_base": z_base,
        "ridge_norm": ridge_norm,
        "sea_mask": sea_mask,
        "windward_forest_mask": windward_forest_mask,
        "cliff_rock_mask": cliff_rock_mask,
        "alpine_crest_mask": alpine_crest_mask,
        "leeward_dry_mask": leeward_dry_mask,
        "snow_potential_mask": snow_potential_mask,
        "is_leeward": is_leeward,
    }
    if cache_key is not None:
        if len(_ORO_BASE_CACHE) >= 4:
            _ORO_BASE_CACHE.clear()
        _ORO_BASE_CACHE[cache_key] = out
    return out


def evaluate_orographic_dem(
    X: np.ndarray, Y: np.ndarray, mountain_height_m: float = DEFAULT_MOUNTAIN_HEIGHT_M
) -> Dict[str, np.ndarray]:
    """Evaluate Mode A Coastal Mountain & Rain-Shadow Valley DEM at arbitrary `mountain_height_m` [800..3200 m]."""
    h_m = max(MIN_MOUNTAIN_HEIGHT_M, min(MAX_MOUNTAIN_HEIGHT_M, float(mountain_height_m)))
    comp = _evaluate_orographic_base_components(X, Y)
    ridge_scale_bu = (h_m / METERS_PER_BU_Z) - _ORO_CREST_BASE_Z
    z_terrain = comp["z_base"] + ridge_scale_bu * comp["ridge_norm"]

    # Stratigraphic bedrock horizon (sediment cover on seabed & interior valley, exposed rock in mountains)
    sed_thick = (
        0.24 * comp["sea_mask"]
        + 0.36 * comp["leeward_dry_mask"] * (1.0 - comp["ridge_norm"])
        + 0.06 * (1.0 - comp["sea_mask"])
    )
    z_bedrock = np.maximum(z_terrain - sed_thick, BLOCK_BASE_Z + 0.25)
    z_bedrock = np.minimum(z_bedrock, z_terrain - 0.04)

    return {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "z_base": comp["z_base"],
        "ridge_norm": comp["ridge_norm"],
        "sea_mask": comp["sea_mask"],
        "windward_forest_mask": comp["windward_forest_mask"],
        "cliff_rock_mask": comp["cliff_rock_mask"],
        "alpine_crest_mask": comp["alpine_crest_mask"],
        "leeward_dry_mask": comp["leeward_dry_mask"],
        "snow_potential_mask": comp["snow_potential_mask"],
        "is_leeward": comp["is_leeward"],
    }


def oro_terrain_height_at(x: float, y: float, mountain_height_m: float = DEFAULT_MOUNTAIN_HEIGHT_M) -> float:
    return float(
        evaluate_orographic_dem(np.array([float(x)]), np.array([float(y)]), mountain_height_m)["z_terrain"][0]
    )


# =============================================================================
# 7. TERRAIN MODE B — CONTINENTAL STEPPE / FRONTAL PLAIN (MODES 2 & 3)
# =============================================================================

_PLAIN_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}


def evaluate_plain_dem(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate Mode B Central Anatolian Steppe Plateau & Frontal Plain DEM at (X, Y)."""
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (X.shape, round(float(X.flat[0]), 5), round(float(X.flat[-1]), 5))
        cached = _PLAIN_CACHE.get(cache_key)
        if cached is not None:
            return cached

    hills = _fbm_2d(X * 0.22 + 1.7, Y * 0.22 - 2.3, octaves=4, seed=157)
    ridged = _ridged_2d(X * 0.26 - 1.1, Y * 0.26 + 0.8, octaves=4, seed=211)
    micro = _fbm_2d(X * 1.35, Y * 1.35, octaves=3, seed=277)

    # Gentle peripheral plateau hills framing the wide central steppe plain
    north_rim = smootherstep(4.2, 6.8, Y)
    far_x_rim = smootherstep(9.2, 11.8, np.abs(X))
    rim_env = np.clip(np.maximum(north_rim, 0.75 * far_x_rim), 0.0, 1.0)

    # Central town pad kept flat around (0.0, 0.0)
    town_pad = np.exp(-(((X / 1.8) ** 2) + ((Y / 1.4) ** 2)))
    base_plain = 0.38 + 0.055 * (1.0 - 0.85 * town_pad) * hills + 0.014 * micro * (1.0 - town_pad)
    rim_hills = rim_env * (0.42 * (0.45 + 0.55 * ridged) + 0.14 * np.maximum(hills, 0.0))

    z_terrain = np.maximum(base_plain + rim_hills, 0.28)
    z_bedrock = np.maximum(z_terrain - (0.34 * (1.0 - 0.65 * rim_env) + 0.08), BLOCK_BASE_Z + 0.30)

    hill_rock_mask = np.clip(rim_env * (0.55 + 0.45 * ridged), 0.0, 1.0)
    steppe_mask = np.clip(1.0 - 0.85 * hill_rock_mask, 0.0, 1.0)
    # Agricultural patchwork checkerboard modulated smoothly on the steppe plain
    agri_patch = np.clip(
        steppe_mask * (0.5 + 0.5 * np.sin(0.85 * X + 0.3 * hills) * np.cos(0.95 * Y - 0.3 * hills)),
        0.0,
        1.0,
    )
    town_mask = np.clip(smootherstep(0.35, 0.78, town_pad), 0.0, 1.0)

    out = {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "steppe_mask": steppe_mask,
        "hill_rock_mask": hill_rock_mask,
        "agri_patch_mask": agri_patch,
        "town_mask": town_mask,
    }
    if cache_key is not None:
        if len(_PLAIN_CACHE) >= 4:
            _PLAIN_CACHE.clear()
        _PLAIN_CACHE[cache_key] = out
    return out


def plain_terrain_height_at(x: float, y: float) -> float:
    return float(evaluate_plain_dem(np.array([float(x)]), np.array([float(y)]))["z_terrain"][0])


# =============================================================================
# 8. EXACT ATMOSPHERIC THERMODYNAMICS (1:1 SHARED WITH WEBGL JS!)
# =============================================================================

DALR_PER_M = 0.010   # Dry Adiabatic Lapse Rate: 1.0 °C / 100 m
SALR_PER_M = 0.005   # Saturated/Moist Adiabatic Lapse Rate: 0.5 °C / 100 m


def _magnus_es(temp_c: float) -> float:
    """Saturation vapor pressure (hPa) via Tetens/Magnus formula."""
    return 6.1094 * math.exp((17.625 * temp_c) / (243.04 + temp_c))


def evaluate_orographic_physics(
    mountain_height_m: float = DEFAULT_MOUNTAIN_HEIGHT_M,
    sea_temp_c: float = 16.0,
    humidity_pct: float = 85.0,
) -> Dict[str, object]:
    """Exact adiabatic orographic precipitation & Föhn wind thermodynamics.

    Verified canonical anchor (H=2400 m, T0=16°C, RH=85%):
        T_dew=13.0°C, z_LCL=375 m, T_crest=+2.1°C, T_valley=+23.9°C,
        fohn_delta_c=+10.1°C, RH_valley=24%, snow_melt_pct=~88%.
    """
    h_m = max(MIN_MOUNTAIN_HEIGHT_M, min(MAX_MOUNTAIN_HEIGHT_M, float(mountain_height_m)))
    t0 = max(4.0, min(30.0, float(sea_temp_c)))
    rh0 = max(35.0, min(100.0, float(humidity_pct)))

    t_dew = t0 - (100.0 - rh0) / 5.0
    z_lcl_m = max(120.0, 125.0 * (t0 - t_dew))
    t_lcl_c = t0 - DALR_PER_M * z_lcl_m

    # Ascent to crest H
    if h_m <= z_lcl_m:
        t_crest_c = t0 - DALR_PER_M * h_m
        cloud_thick_m = 0.0
        has_cloud = False
    else:
        t_crest_c = t_lcl_c - SALR_PER_M * (h_m - z_lcl_m)
        cloud_thick_m = h_m - z_lcl_m
        has_cloud = True

    # Freezing line altitude on windward slope (where T(z) = 0 °C)
    if t0 <= 0.0:
        z_freeze_m = 0.0
    elif t_lcl_c <= 0.0:
        z_freeze_m = t0 / DALR_PER_M
    else:
        z_freeze_m = z_lcl_m + (t_lcl_c / SALR_PER_M)

    # Leeward Föhn dry-adiabatic descent (+1.0 °C / 100 m) from H down to interior valley floor (220 m)
    t_valley_c = t_crest_c + DALR_PER_M * (h_m - VALLEY_FLOOR_M)
    t_coast_at_valley_m = t0 - DALR_PER_M * VALLEY_FLOOR_M
    fohn_delta_c = max(0.0, t_valley_c - t_coast_at_valley_m)

    # Leeward relative humidity via Magnus saturation vapor pressure ratio
    t_dew_lee = t_crest_c if has_cloud else (t_dew - 0.002 * h_m)
    rh_valley_pct = max(8.0, min(98.0, 100.0 * (_magnus_es(t_dew_lee) / max(_magnus_es(t_valley_c), 1e-6))))

    # Windward precipitation rate (mm/sa) & snow fraction
    precip_mm_hr = round(0.016 * cloud_thick_m * ((rh0 / 85.0) ** 1.15), 1) if has_cloud else 0.0
    has_snow_precip = bool(has_cloud and h_m > z_freeze_m + 60.0)

    # Dynamic leeward snow-melt percentage driven by Föhn warming & positive valley temperature
    snow_melt_pct = round(
        100.0 * smootherstep_scalar(0.6, 12.6, fohn_delta_c) * smootherstep_scalar(0.0, 10.0, t_valley_c),
        1,
    )

    if fohn_delta_c >= 7.5:
        fohn_status_tr = "Şiddetli Föhn Etkisi (Hızlı Kar Erimesi)"
    elif fohn_delta_c >= 3.5:
        fohn_status_tr = "Belirgin Föhn Isınması"
    elif has_cloud:
        fohn_status_tr = "Hafif Yamaç Yağışı"
    else:
        fohn_status_tr = "Bulut Oluşumu Yok (Kuru Akış)"

    return {
        "mountain_height_m": round(h_m, 1),
        "sea_temp_c": round(t0, 1),
        "humidity_pct": round(rh0, 1),
        "dew_point_c": round(t_dew, 1),
        "z_lcl_m": round(z_lcl_m, 1),
        "z_lcl_bu": round(z_lcl_m / METERS_PER_BU_Z, 4),
        "t_lcl_c": round(t_lcl_c, 1),
        "z_freeze_m": round(z_freeze_m, 1),
        "z_freeze_bu": round(z_freeze_m / METERS_PER_BU_Z, 4),
        "t_crest_c": round(t_crest_c, 1),
        "t_valley_c": round(t_valley_c, 1),
        "t_coast_220m_c": round(t_coast_at_valley_m, 1),
        "fohn_delta_c": round(fohn_delta_c, 1),
        "rh_valley_pct": round(rh_valley_pct, 1),
        "cloud_thick_m": round(cloud_thick_m, 1),
        "has_cloud": has_cloud,
        "has_snow_precip": has_snow_precip,
        "precip_mm_hr": precip_mm_hr,
        "snow_melt_pct": snow_melt_pct,
        "fohn_status_tr": fohn_status_tr,
    }


def sample_orographic_probe(
    probe_x: float,
    mountain_height_m: float = DEFAULT_MOUNTAIN_HEIGHT_M,
    sea_temp_c: float = 16.0,
    humidity_pct: float = 85.0,
) -> Dict[str, object]:
    """Evaluate exact 3D atmospheric sensor probe reading along transect Y = 0 at `probe_x` in [-10.5, +10.5]."""
    px = max(-10.5, min(+10.5, float(probe_x)))
    phys = evaluate_orographic_physics(mountain_height_m, sea_temp_c, humidity_pct)
    h_m = float(phys["mountain_height_m"])
    t0 = float(phys["sea_temp_c"])
    rh0 = float(phys["humidity_pct"])
    z_lcl_m = float(phys["z_lcl_m"])
    t_lcl_c = float(phys["t_lcl_c"])
    t_crest_c = float(phys["t_crest_c"])
    z_freeze_m = float(phys["z_freeze_m"])

    # Exact terrain elevation along central wind-tunnel transect (Y = 0)
    z_terr_bu = max(0.0, oro_terrain_height_at(px, 0.0, h_m))
    z_terr_m = z_terr_bu * METERS_PER_BU_Z
    # Probe floats cleanly ~160 m above terrain/sea along the airflow streamline
    z_probe_m = min(h_m + 140.0, max(120.0, z_terr_m + 150.0))
    z_probe_bu = z_probe_m / METERS_PER_BU_Z

    # Crest X at Y = 0
    crest_x_0 = X_CREST + 0.55 * math.sin(-0.5)  # ~ -0.06
    is_lee = px > crest_x_0 + 0.18

    if px < X_COAST - 0.1:
        temp_c = t0 - DALR_PER_M * min(z_probe_m, 140.0) * 0.4
        rh_pct = rh0
        in_cloud = False
        precip_type = "Yok"
        zone_id = "deniz_nemli"
        zone_label = "Deniz Üzeri Nemli Hava"
    elif not is_lee:
        # Windward ascent
        if z_probe_m <= z_lcl_m:
            temp_c = t0 - DALR_PER_M * z_probe_m
            frac = z_probe_m / max(z_lcl_m, 1.0)
            rh_pct = rh0 + (100.0 - rh0) * frac
            in_cloud = False
            precip_type = "Yok"
            zone_id = "ruzgar_ustu_kuru"
            zone_label = "Kuru Adyabatik Yükselme (−1,0 °C/100 m)"
        else:
            temp_c = t_lcl_c - SALR_PER_M * (z_probe_m - z_lcl_m)
            rh_pct = 100.0
            in_cloud = True
            if z_probe_m >= z_freeze_m:
                precip_type = "Kar"
                zone_id = "yamac_kar"
                zone_label = "Yoğunlaşma Kuşağı — Kar Yağışı"
            else:
                precip_type = "Yağmur"
                zone_id = "yamac_yagis"
                zone_label = "Yoğunlaşma & Yamaç Yağışı (−0,5 °C/100 m)"
    else:
        # Leeward dry adiabatic Föhn descent!
        z_eff_m = min(h_m, max(VALLEY_FLOOR_M, z_terr_m))
        temp_c = t_crest_c + DALR_PER_M * (h_m - z_eff_m)
        t_dew_lee = t_crest_c if phys["has_cloud"] else (float(phys["dew_point_c"]) - 0.002 * h_m)
        rh_pct = max(8.0, min(98.0, 100.0 * (_magnus_es(t_dew_lee) / max(_magnus_es(temp_c), 1e-6))))
        in_cloud = False
        precip_type = "Yok (Yağmur Gölgesi)"
        if px < X_VALLEY_TOE:
            zone_id = "fohn_alcalma"
            zone_label = "Föhn Rüzgârı (+1,0 °C/100 m Alçalma)"
        else:
            zone_id = "yagmur_golgesi"
            zone_label = "Yağmur Gölgesi (Sıcak & Kuru İç Vadi)"

    return {
        "x": round(px, 3),
        "zTerrainBu": round(z_terr_bu, 4),
        "zTerrainM": round(z_terr_m, 1),
        "zProbeBu": round(z_probe_bu, 4),
        "zProbeM": round(z_probe_m, 1),
        "tempC": round(temp_c, 1),
        "rhPct": round(rh_pct, 1),
        "dewPointC": round(float(phys["dew_point_c"]), 1),
        "inCloud": in_cloud,
        "precipType": precip_type,
        "zoneId": zone_id,
        "zoneLabelTr": zone_label,
    }


def evaluate_frontal_physics(
    cold_c: float = 4.0,
    warm_c: float = 22.0,
    rh_pct: float = 82.0,
) -> Dict[str, object]:
    """Frontal (Cephe) precipitation physics: cold arctic wedge lifting warm humid air mass."""
    tc = max(-8.0, min(14.0, float(cold_c)))
    tw = max(tc + 4.0, min(32.0, float(warm_c)))
    rh = max(45.0, min(100.0, float(rh_pct)))

    delta_t = tw - tc
    t_dew = tw - (100.0 - rh) / 5.0
    z_lcl_m = max(240.0, 125.0 * (tw - t_dew))
    cloud_top_m = min(9800.0, z_lcl_m + 1800.0 + 230.0 * delta_t * (rh / 80.0))
    precip_mm_hr = round(max(0.0, 0.92 * delta_t * (max(0.0, rh - 42.0) / 40.0) ** 1.15), 1)
    front_slope_deg = round(12.0 + 0.45 * min(delta_t, 24.0), 1)

    return {
        "cold_c": round(tc, 1),
        "warm_c": round(tw, 1),
        "delta_t_c": round(delta_t, 1),
        "humidity_pct": round(rh, 1),
        "dew_point_c": round(t_dew, 1),
        "z_lcl_m": round(z_lcl_m, 1),
        "z_lcl_bu": round(min(2.4, z_lcl_m / 650.0 + 0.45), 4),
        "cloud_top_m": round(cloud_top_m, 1),
        "cloud_top_bu": round(min(3.85, 1.85 + (cloud_top_m / 9800.0) * 1.95), 4),
        "front_x": X_FRONT_SURFACE,
        "front_slope_deg": front_slope_deg,
        "precip_mm_hr": precip_mm_hr,
        "status_tr": "Kuvvetli Cephe Yağışı" if precip_mm_hr >= 14.0 else "Hafif-Orta Cephe Yağışı",
    }


def evaluate_convective_physics(
    ground_c: float = 34.0,
    rh_pct: float = 74.0,
) -> Dict[str, object]:
    """Convective (Yükselim / Kırkikindi) thermodynamics: heated steppe -> thermal updraft -> Cb anvil."""
    tg = max(18.0, min(42.0, float(ground_c)))
    rh = max(35.0, min(95.0, float(rh_pct)))

    t_dew = tg - (100.0 - rh) / 5.0
    z_lcl_m = max(350.0, 125.0 * (tg - t_dew))
    # Buoyancy / CAPE intensity index [0..1]
    heat_idx = smootherstep_scalar(22.0, 38.0, tg)
    moist_idx = smootherstep_scalar(42.0, 82.0, rh)
    instab = heat_idx * (0.35 + 0.65 * moist_idx)

    cape_jkg = round(120.0 + 2650.0 * (instab ** 1.25), 0)
    updraft_ms = round(2.5 + 23.5 * (instab ** 1.1), 1)
    cloud_top_m = round(2800.0 + 9000.0 * (instab ** 0.92), 0)
    # Calibrated so Görev 4 (ground >= 32°C, RH >= 70%) cleanly exceeds 25 mm/sa!
    precip_mm_hr = round(1.5 + 48.0 * (instab ** 1.30), 1)
    lightning_pct = round(100.0 * smootherstep_scalar(0.32, 0.85, instab), 1)

    return {
        "ground_c": round(tg, 1),
        "humidity_pct": round(rh, 1),
        "dew_point_c": round(t_dew, 1),
        "z_lcl_m": round(z_lcl_m, 1),
        "z_lcl_bu": round(min(2.1, 0.85 + (z_lcl_m / 2400.0) * 1.15), 4),
        "cloud_top_m": cloud_top_m,
        "cloud_top_bu": round(1.85 + (cloud_top_m / 11800.0) * 2.35, 4),
        "instability": round(instab, 4),
        "cape_jkg": cape_jkg,
        "updraft_ms": updraft_ms,
        "precip_mm_hr": precip_mm_hr,
        "lightning_pct": lightning_pct,
        "status_tr": (
            "Şiddetli Kırkikindi Sağanağı (Cb)"
            if precip_mm_hr >= 25.0
            else ("Gelişen Kümülüs Bulutu" if precip_mm_hr >= 10.0 else "Zayıf Termik Hareket")
        ),
    }


def sample_frontal_probe(
    probe_x: float, cold_c: float = 4.0, warm_c: float = 22.0, rh_pct: float = 82.0
) -> Dict[str, object]:
    """Sample 3D probe along the Frontal (Cephe) plain transect Y = 0."""
    px = max(-10.5, min(+10.5, float(probe_x)))
    pf = evaluate_frontal_physics(cold_c, warm_c, rh_pct)
    z_terr_bu = plain_terrain_height_at(px, 0.0)
    z_terr_m = z_terr_bu * METERS_PER_BU_Z

    # Inclined front boundary: cold wedge occupies X < X_FRONT_SURFACE near ground; warm air rises over it
    if px < X_FRONT_SURFACE - 1.2:
        # Cold wedge sector (behind cold front / beneath frontal cloud deck)
        z_probe_bu = z_terr_bu + 0.35
        temp_c = float(pf["cold_c"]) + 1.5 * smootherstep_scalar(-8.0, X_FRONT_SURFACE - 1.2, px)
        rh_val = min(98.0, float(pf["humidity_pct"]) + 10.0)
        in_cloud = px > -6.5
        precip = "Yağmur" if px > -5.5 else "Yok"
        zone_id = "soguk_kama"
        zone_label = "Soğuk Hava Kütlesi (Alt Kama)"
    elif px <= X_FRONT_SURFACE + 1.8:
        # Active frontal uplift zone!
        z_probe_bu = float(pf["z_lcl_bu"]) + 0.35
        temp_c = 0.5 * (float(pf["cold_c"]) + float(pf["warm_c"])) - 2.0
        rh_val = 100.0
        in_cloud = True
        precip = "Yağmur"
        zone_id = "cephe_hatti"
        zone_label = "Cephe Yüzeyi — Yoğunlaşma ve Yağış"
    else:
        # Warm humid pre-frontal sector
        z_probe_bu = z_terr_bu + 0.38
        temp_c = float(pf["warm_c"]) - 0.8
        rh_val = float(pf["humidity_pct"])
        in_cloud = False
        precip = "Yok"
        zone_id = "sicak_akis"
        zone_label = "Sıcak ve Nemli Hava Kütlesi"

    return {
        "x": round(px, 3),
        "zTerrainBu": round(z_terr_bu, 4),
        "zTerrainM": round(z_terr_m, 1),
        "zProbeBu": round(z_probe_bu, 4),
        "zProbeM": round(z_probe_bu * METERS_PER_BU_Z, 1),
        "tempC": round(temp_c, 1),
        "rhPct": round(rh_val, 1),
        "dewPointC": round(float(pf["dew_point_c"]), 1),
        "inCloud": in_cloud,
        "precipType": precip,
        "zoneId": zone_id,
        "zoneLabelTr": zone_label,
    }


def sample_convective_probe(
    probe_x: float, ground_c: float = 34.0, rh_pct: float = 74.0
) -> Dict[str, object]:
    """Sample 3D probe along the Convective (Yükselim / Kırkikindi) steppe transect Y = 0."""
    px = max(-10.5, min(+10.5, float(probe_x)))
    pc = evaluate_convective_physics(ground_c, rh_pct)
    z_terr_bu = plain_terrain_height_at(px, 0.0)
    z_terr_m = z_terr_bu * METERS_PER_BU_Z

    r_core = abs(px)
    if r_core < 2.4:
        # Directly inside the convective thermal core / Cb rain shaft!
        z_probe_bu = float(pc["z_lcl_bu"]) + 0.45 * (1.0 - r_core / 2.4)
        temp_c = float(pc["ground_c"]) - DALR_PER_M * min(float(pc["z_lcl_m"]), 1400.0)
        rh_val = 100.0 if pc["precip_mm_hr"] >= 10.0 else min(98.0, float(pc["humidity_pct"]) + 18.0)
        in_cloud = bool(pc["precip_mm_hr"] >= 10.0)
        precip = "Sağanak Yağmur" if pc["precip_mm_hr"] >= 15.0 else "Hafif Yağmur"
        zone_id = "kirkikindi_yagisi"
        zone_label = "Termik Yükselim ve Kırkikindi Çekirdeği"
    elif r_core < 5.5:
        z_probe_bu = z_terr_bu + 0.55
        temp_c = float(pc["ground_c"]) - 2.2
        rh_val = min(92.0, float(pc["humidity_pct"]) + 6.0)
        in_cloud = False
        precip = "Yok"
        zone_id = "termik_yukselim"
        zone_label = "Isınan Zemin ve Termik Akım Kuşağı"
    else:
        z_probe_bu = z_terr_bu + 0.35
        temp_c = float(pc["ground_c"]) - 1.2
        rh_val = float(pc["humidity_pct"])
        in_cloud = False
        precip = "Yok"
        zone_id = "isinan_zemin"
        zone_label = "Güneşle Isınan Step Ovası"

    return {
        "x": round(px, 3),
        "zTerrainBu": round(z_terr_bu, 4),
        "zTerrainM": round(z_terr_m, 1),
        "zProbeBu": round(z_probe_bu, 4),
        "zProbeM": round(z_probe_bu * METERS_PER_BU_Z, 1),
        "tempC": round(temp_c, 1),
        "rhPct": round(rh_val, 1),
        "dewPointC": round(float(pc["dew_point_c"]), 1),
        "inCloud": in_cloud,
        "precipType": precip,
        "zoneId": zone_id,
        "zoneLabelTr": zone_label,
    }


# =============================================================================
# 9. GROUNDED SCENE PROPS, HOTSPOTS & CAMERA PRESETS
# =============================================================================

def get_orographic_props() -> Dict[str, object]:
    """Deterministic coastal fishing town & leeward interior valley town/orchards (pinned on R_norm=0 pads!)."""
    coast_town = [
        {"x": -4.62, "y": -1.40, "z": round(max(0.04, oro_terrain_height_at(-4.62, -1.40)), 4), "w": 0.24, "d": 0.18, "h": 0.14},
        {"x": -4.55, "y": -0.95, "z": round(max(0.04, oro_terrain_height_at(-4.55, -0.95)), 4), "w": 0.22, "d": 0.16, "h": 0.12},
        {"x": -4.68, "y": -0.45, "z": round(max(0.04, oro_terrain_height_at(-4.68, -0.45)), 4), "w": 0.26, "d": 0.20, "h": 0.15},
        {"x": -4.58, "y": +0.15, "z": round(max(0.04, oro_terrain_height_at(-4.58, +0.15)), 4), "w": 0.22, "d": 0.18, "h": 0.13},
        {"x": -4.66, "y": +0.75, "z": round(max(0.04, oro_terrain_height_at(-4.66, +0.75)), 4), "w": 0.25, "d": 0.18, "h": 0.14},
    ]
    valley_town = [
        {"x": 7.60, "y": -1.10, "z": round(oro_terrain_height_at(7.60, -1.10), 4), "w": 0.28, "d": 0.22, "h": 0.16},
        {"x": 8.15, "y": -0.85, "z": round(oro_terrain_height_at(8.15, -0.85), 4), "w": 0.32, "d": 0.24, "h": 0.18},
        {"x": 8.70, "y": -0.60, "z": round(oro_terrain_height_at(8.70, -0.60), 4), "w": 0.26, "d": 0.20, "h": 0.15},
        {"x": 7.85, "y": +0.15, "z": round(oro_terrain_height_at(7.85, +0.15), 4), "w": 0.30, "d": 0.22, "h": 0.17},
        {"x": 8.45, "y": +0.40, "z": round(oro_terrain_height_at(8.45, +0.40), 4), "w": 0.34, "d": 0.26, "h": 0.19},
        {"x": 9.10, "y": +0.10, "z": round(oro_terrain_height_at(9.10, +0.10), 4), "w": 0.26, "d": 0.20, "h": 0.14},
        {"x": 8.20, "y": +1.10, "z": round(oro_terrain_height_at(8.20, +1.10), 4), "w": 0.28, "d": 0.20, "h": 0.15},
    ]
    return {
        "coast_pier": {"x": -5.15, "y": -0.80, "z": 0.06, "length": 0.90, "width": 0.22},
        "coast_town": coast_town,
        "valley_town": valley_town,
    }


WEB_CAMERA_PRESETS = {
    "orografik": {
        "isometric": {"position": [16.5, -22.5, 14.8], "target": [0.4, 0.0, 1.3], "fov": 38},
        "tunnel_side": {"position": [0.2, -23.5, 4.2], "target": [0.2, 0.0, 1.5], "fov": 35},
        "windward_rain": {"position": [-11.5, -13.5, 7.6], "target": [-2.8, 0.0, 1.4], "fov": 36},
        "fohn_leeward": {"position": [13.5, -12.5, 7.2], "target": [4.2, 0.0, 1.1], "fov": 36},
        "top": {"position": [0.0, -0.5, 27.0], "target": [0.0, 0.0, 0.8], "fov": 38},
    },
    "cephe": {
        "isometric": {"position": [15.5, -22.0, 13.8], "target": [0.0, 0.0, 1.4], "fov": 38},
        "front_side": {"position": [0.0, -22.5, 4.4], "target": [-0.5, 0.0, 1.6], "fov": 35},
        "wedge_closeup": {"position": [6.5, -12.5, 5.2], "target": [-0.2, 0.0, 1.2], "fov": 35},
        "top": {"position": [0.0, -0.5, 26.5], "target": [0.0, 0.0, 0.8], "fov": 38},
    },
    "yukselim": {
        "isometric": {"position": [16.2, -22.5, 14.2], "target": [0.0, 0.0, 1.7], "fov": 38},
        "anvil_side": {"position": [0.0, -23.5, 5.2], "target": [0.0, 0.0, 2.0], "fov": 36},
        "thermal_base": {"position": [7.5, -11.5, 4.0], "target": [0.0, 0.0, 1.2], "fov": 36},
        "top": {"position": [0.0, -0.5, 27.5], "target": [0.0, 0.0, 1.0], "fov": 38},
    },
}


if __name__ == "__main__":
    import time

    xs, ys, X, Y = make_grid_xy()
    t0 = time.perf_counter()
    oro = evaluate_orographic_dem(X, Y, 2400.0)
    pln = evaluate_plain_dem(X, Y)
    dt = time.perf_counter() - t0
    print(f"[meteo config.py self-test] Both 321x225 DEMs built in {dt * 1000:.1f} ms")
    print(f"  Oro (2400 m) Z=[{oro['z_terrain'].min():+.3f}, {oro['z_terrain'].max():+.3f}] BU ({oro['z_terrain'].max() * METERS_PER_BU_Z:.0f} m)")
    oro32 = evaluate_orographic_dem(X, Y, 3200.0)
    oro08 = evaluate_orographic_dem(X, Y, 800.0)
    print(f"  Oro scale check: 800m -> {oro08['z_terrain'].max()*METERS_PER_BU_Z:.0f}m | 3200m -> {oro32['z_terrain'].max()*METERS_PER_BU_Z:.0f}m")
    print(f"  Plain Z=[{pln['z_terrain'].min():+.3f}, {pln['z_terrain'].max():+.3f}] BU")

    p_def = evaluate_orographic_physics(2400.0, 16.0, 85.0)
    print(
        f"  Oro Default (2400m,16C,85%): LCL={p_def['z_lcl_m']}m, T_crest={p_def['t_crest_c']}C, "
        f"T_valley={p_def['t_valley_c']}C, dT_fohn=+{p_def['fohn_delta_c']}C, RH_val={p_def['rh_valley_pct']}%, "
        f"precip={p_def['precip_mm_hr']}mm/sa, melt={p_def['snow_melt_pct']}%"
    )
    p_g2 = evaluate_orographic_physics(2200.0, 16.0, 80.0)
    print(f"  Gorev 2 (2200m,16C,80%): dT_fohn=+{p_g2['fohn_delta_c']}C (MUST >= 6.0), melt={p_g2['snow_melt_pct']}%")
    for px in (-8.0, -2.8, 0.0, 2.8, 8.0):
        pr = sample_orographic_probe(px, 2400.0, 16.0, 85.0)
        print(f"    Probe x={px:+5.1f}: z={pr['zProbeM']:6.1f}m | T={pr['tempC']:+5.1f}C | RH={pr['rhPct']:5.1f}% | {pr['zoneLabelTr']}")
    pf = evaluate_frontal_physics(4.0, 22.0, 82.0)
    print(f"  Frontal (4C vs 22C, 82%): LCL={pf['z_lcl_m']}m, top={pf['cloud_top_m']}m, precip={pf['precip_mm_hr']}mm/sa")
    pc = evaluate_convective_physics(32.0, 70.0)
    pc2 = evaluate_convective_physics(34.0, 74.0)
    print(f"  Convective (32C,70%): precip={pc['precip_mm_hr']}mm/sa (MUST >= 25), Cb={pc['cloud_top_m']}m")
    print(f"  Convective (34C,74%): precip={pc2['precip_mm_hr']}mm/sa, Cb={pc2['cloud_top_m']}m, lightning={pc2['lightning_pct']}%")
