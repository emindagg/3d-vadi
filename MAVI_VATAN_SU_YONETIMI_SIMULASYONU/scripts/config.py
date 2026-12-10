"""
config.py — Dual-Mode Shared Geomorphic, Bathymetric, Maritime-Law, and Transboundary
Water Management Contract for MAVI_VATAN_SU_YONETIMI_SIMULASYONU (11. Sınıf · 3. Ünite · COĞ.11.3.2).

Pure Python + NumPy (zero bpy dependency) so Blender 5.3.1 modules, the WebGL binary exporter,
and standalone verification tests consume 100% identical terrain, bathymetry, maritime zone,
and 4-pillar hydro-political balance mathematics.

Shared 3D Block Footprint:
    X in [-12.0, +12.0] (24.0 BU), Y in [-7.0, +7.0] (14.0 BU), base Z = -2.6 BU.
    Mode 1 (F1..120)   : Mavi Vatan Coastal Bathymetry & Maritime Jurisdiction Zones
    Mode 2 (F121..240) : Transboundary River Basin + Dam/HES + Irrigation + KKTC Subsea Pipeline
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

BLEND_FILE_PATH = os.path.join(BLENDER_DIR, "mavi_vatan_su_yonetimi.blend")
MP4_OUTPUT_PATH = os.path.join(ANIMATION_DIR, "mavi_vatan_su_yonetimi.mp4")

STAGE_RENDER_PATHS: Dict[int, str] = {
    1: os.path.join(RENDERS_DIR, "stage_01_mavi_vatan_batimetri.png"),
    2: os.path.join(RENDERS_DIR, "stage_02_mavi_vatan_yetki_katmanlari.png"),
    3: os.path.join(RENDERS_DIR, "stage_03_sinirasan_havza_kriz.png"),
    4: os.path.join(RENDERS_DIR, "stage_04_surdurulebilir_su_kktc.png"),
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
COL_MAVI_VATAN = "COL_MaviVatan"
COL_HAVZA_YAPI = "COL_HavzaYapi"
COL_LABELS = "COL_Labels"
COL_STUDIO = "COL_Studio"

ALL_COLLECTIONS: Tuple[str, ...] = (
    COL_TERRAIN,
    COL_MAVI_VATAN,
    COL_HAVZA_YAPI,
    COL_LABELS,
    COL_STUDIO,
)

OBJ_TERRAIN_MV = "Terrain_MaviVatan"
OBJ_TERRAIN_HAVZA = "Terrain_SinirasanHavza"
OBJ_PANEL_BATIMETRI = "Panel_Batimetri_Root"
OBJ_PANEL_HAVZA = "Panel_Havza_Root"
OBJ_CAM_MAIN = "Cam_Main"
OBJ_CAM_PROFILE = "Cam_Profile"

# Unified material registry aligned with @maritime (#88), @overlay (#86), and @studio (#86)
MAT_NAMES: Dict[str, str] = {
    # Dual terrains & cutaway walls
    "mv_terrain": "Mat_MV_Terrain",
    "mv_walls": "Mat_MV_Walls",
    "havza_terrain": "Mat_Havza_Terrain",
    "havza_walls": "Mat_Havza_Walls",
    # Ocean & Maritime Zones
    "ocean_water": "Mat_Ocean_Water",
    "ocean_surface": "Mat_Ocean_Surface",
    "ocean_cutaway": "Mat_Ocean_Cutaway",
    "zone_ic_sular": "Mat_Zone_IcSular",
    "baseline_ribbon": "Mat_Baseline_Ribbon",
    "zone_kara_sulari": "Mat_Zone_KaraSulari",
    "zone_airspace": "Mat_Zone_Airspace",
    "curtain_kara_sulari": "Mat_Curtain_KaraSulari",
    "zone_bitisik": "Mat_Zone_Bitisik",
    "curtain_bitisik": "Mat_Curtain_Bitisik",
    "zone_kita_sahanligi": "Mat_Zone_KitaSahanligi",
    "shelf_contour": "Mat_Shelf_Contour",
    "zone_meb": "Mat_Zone_MEB",
    "curtain_meb": "Mat_Curtain_MEB",
    # Maritime architecture & vessels
    "concrete_structure": "Mat_Concrete_Structure",
    "lighthouse_red": "Mat_Lighthouse_Red",
    "lighthouse_white": "Mat_Lighthouse_White",
    "beacon_emissive": "Mat_Beacon_Emissive",
    "wind_turbine": "Mat_Wind_Turbine",
    "marine_steel": "Mat_Marine_Steel",
    "vessel_hull": "Mat_Vessel_Hull",
    "vessel_accent": "Mat_Vessel_Accent",
    "ship_superstructure": "Mat_Ship_Superstructure",
    "helipad_green": "Mat_Helipad_Green",
    "container_orange": "Mat_Container_Orange",
    "container_teal": "Mat_Container_Teal",
    # Transboundary basin, dam/HES, irrigation, border & KKTC subsea pipeline
    "dam_concrete": "Mat_Dam_Concrete",
    "steel_tech": "Mat_Steel_Tech",
    "powerhouse_roof": "Mat_Powerhouse_Roof",
    "reservoir_water": "Mat_Reservoir_Water",
    "spillway_water": "Mat_Spillway_Water",
    "river_water": "Mat_River_Water",
    "canal_flood": "Mat_Canal_FloodWater",
    "drip_pipe": "Mat_Drip_Pipe",
    "crop_lush": "Mat_Crop_Lush",
    "crop_stressed": "Mat_Crop_Stressed",
    "wetland_water": "Mat_Wetland_Water",
    "wetland_dry": "Mat_Wetland_Dry",
    "border_line": "Mat_Border_Line",
    "border_red": "Mat_Border_Red",
    "border_white": "Mat_Border_White",
    "border_glow": "Mat_Border_Glow",
    "kktc_pipeline": "Mat_KKTC_Pipeline",
    "kktc_tether": "Mat_Pipeline_Tether",
    "kktc_flow": "Mat_KKTC_Flow",
    # 3D Profile Panels & Labels
    "panel_backing": "Mat_Panel_Backing",
    "panel_border": "Mat_Panel_Border",
    "panel_grid": "Mat_Panel_Grid",
    "panel_text": "Mat_Panel_Text",
    "panel_land": "Mat_Panel_Land",
    "panel_water": "Mat_Panel_Water",
    "panel_band_ic": "Mat_Panel_Band_IcSular",
    "panel_band_kara": "Mat_Panel_Band_KaraSulari",
    "panel_band_bitisik": "Mat_Panel_Band_Bitisik",
    "panel_band_kita": "Mat_Panel_Band_KitaSah",
    "panel_band_meb": "Mat_Panel_Band_MEB",
    "panel_band_acik": "Mat_Panel_Band_AcikDeniz",
    "panel_curve_flow": "Mat_Panel_Curve_Flow",
    "panel_warn_red": "Mat_Panel_Warn_Red",
    "panel_pillar_env": "Mat_Panel_Pillar_Env",
    "panel_pillar_eco": "Mat_Panel_Pillar_Eco",
    "panel_pillar_pol": "Mat_Panel_Pillar_Pol",
    "panel_pillar_soc": "Mat_Panel_Pillar_Soc",
    "label_plate": "Mat_Label_Plate",
    "label_text": "Mat_Label_Text",
    "label_leader": "Mat_Label_Leader",
    "label_anchor": "Mat_Label_Anchor",
}

CAM_MAIN_CONFIG = {
    "location": (34.5, -66.5, 48.0),
    "target": (1.8, 1.4, 0.8),
    "lens_mm": 70.0,
    "clip_start": 0.1,
    "clip_end": 240.0,
}

PANEL_DEFAULT_TRANSFORM = {
    "location": (12.2, 9.8, 7.0),
    "rot_z_deg": 25.7,
    "rot_z_rad": math.radians(25.7),
    "width": 8.4,
    "height": 5.2,
}

RENDER_ENGINE = "BLENDER_EEVEE"
RENDER_RES_X = 1920
RENDER_RES_Y = 1080


# =============================================================================
# 3. COORDINATE BOUNDS, GRID & TIMELINE CONTRACT
# =============================================================================

DOMAIN_LENGTH_X = 24.0
DOMAIN_WIDTH_Y = 14.0
X_MIN = -12.0
X_MAX = +12.0
Y_MIN = -7.0
Y_MAX = +7.0
BLOCK_BASE_Z = -2.6
SEA_LEVEL_Z = 0.0

# High-resolution Blender grid: 320 x 224 quads -> 321 x 225 = 72,225 top vertices
GRID_QUADS_X = 320
GRID_QUADS_Y = 224
GRID_NX = GRID_QUADS_X + 1  # 321
GRID_NY = GRID_QUADS_Y + 1  # 225

# Key X reference lines across both modes
X_BASELINE = -5.60       # Mode 1: Esas Hat (Straight Baseline)
X_SHELF_BREAK = +1.80    # Mode 1: Kıta Sahanlığı kenarı (-200 m)
X_SLOPE_FOOT = +6.00     # Mode 1: Kıta Yamacı ayağı (-2500 m)
X_DAM = -5.40            # Mode 2: Baraj & HES ekseni
X_BORDER = +2.80         # Mode 2: Uluslararası Sınır Hattı

# Animation timeline (240 frames @ 24 FPS)
# Mode 1 (Mavi Vatan): F1..120 | Mode 2 (Sınıraşan Havza & KKTC): F121..240
FPS = 24
FRAME_START = 1
FRAME_END = 240
MODE_SWITCH_FRAME = 120  # Last frame of Mode 1; Mode 2 starts cleanly at Frame 121!

CANONICAL_FRAMES: Dict[int, int] = {
    1: 25,   # Mode 1 — Mavi Vatan Batimetri & 6 NM Kara Suları
    2: 85,   # Mode 1 — Mavi Vatan 12 NM, Bitişik Bölge, Kıta Sahanlığı & MEB
    3: 150,  # Mode 2 — Sınıraşan Havza Su Krizi (Yüksek Tutma + Salma Sulama)
    4: 220,  # Mode 2 — Sürdürülebilir Damla Sulama, Dengeli Debi & KKTC Su Hattı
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
        "mode": "mavi_vatan",
        "frame": 25,
        "short": "1. Kıyı Batimetrisi (6 Mil)",
        "title": "Mavi Vatan — Kıyı Batimetrisi, İç Sular ve 6 Deniz Mili Kara Suları",
    },
    {
        "id": 2,
        "mode": "mavi_vatan",
        "frame": 85,
        "short": "2. Deniz Yetki Katmanları (12 Mil)",
        "title": "Mavi Vatan — 12 Mil Kara Suları, Kıta Sahanlığı ve 200 Mil MEB",
    },
    {
        "id": 3,
        "mode": "sinirasan",
        "frame": 150,
        "short": "3. Sınıraşan Havza Krizi",
        "title": "Sınıraşan Sular — Yüksek Tutma, Salma Sulama ve Aşağı Çığırda Su Stresi",
    },
    {
        "id": 4,
        "mode": "sinirasan",
        "frame": 220,
        "short": "4. Sürdürülebilir Yönetim & KKTC",
        "title": "Sürdürülebilir Su Yönetimi — Damla Sulama, Dengeli Debi ve KKTC Su Hattı",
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


def mode_at_frame(frame: float) -> str:
    """Return 'mavi_vatan' for F1..120 and 'sinirasan' for F121..240."""
    return "mavi_vatan" if float(frame) <= float(MODE_SWITCH_FRAME) else "sinirasan"


def territorial_nm_at_frame(frame: float) -> float:
    """Animate Territorial Sea width smoothly from 6 NM (S1: F1-45) to 12 NM (S2: F69-120)."""
    f = float(frame)
    if f <= 45.0:
        return 6.0
    if f >= 69.0:
        return 12.0
    return 6.0 + 6.0 * smootherstep_scalar(45.0, 69.0, f)


def basin_scenario_at_frame(frame: float) -> Dict[str, float | bool]:
    """Smoothly interpolate Mode 2 scenario parameters from S3 Crisis (F121-168) to S4 Sustainable (F193-240)."""
    f = float(frame)
    s = smootherstep_scalar(168.0, 193.0, f)
    return {
        "blend_sustainable": s,
        "dam_pct": 72.0 + (40.0 - 72.0) * s,
        "irrig_pct": 48.0 + (28.0 - 48.0) * s,
        "drip_mode": bool(s >= 0.5),
        "drip_blend": s,
        "climate_pct": 75.0 + (100.0 - 75.0) * s,
        "kktc_active": True,
    }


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
    # Mediterranean coastal & bathymetry
    "med_pine": "#3F5C38",
    "med_maquis": "#6C7D4C",
    "limestone_cliff": "#B7AA96",
    "coastal_sand": "#D8C398",
    "shelf_sand": "#C4B58D",
    "slope_rock": "#5B646D",
    "abyssal_silt": "#2B3848",
    "crust_wall": "#3D4148",
    "sediment_wall": "#9F8F76",
    "ocean_shallow": "#1EA7B8",
    "ocean_mid": "#0E6A96",
    "ocean_abyss": "#072A4D",
    # Maritime jurisdiction zone colors (scientifically distinct, clean atlas palette)
    "zone_ic_sular": "#14B8A6",
    "baseline_gold": "#FACC15",
    "zone_kara_sulari": "#0284C7",
    "zone_bitisik": "#06B6D4",
    "zone_kita_sahanligi": "#F59E0B",
    "zone_meb": "#2563EB",
    "zone_acik_deniz": "#1E3A5F",
    # Transboundary watershed & KKTC colors
    "alpine_snow": "#EEF3F7",
    "mountain_rock": "#6A655F",
    "plain_lush": "#598E46",
    "plain_stressed": "#B89A5D",
    "wetland_healthy": "#2E8B78",
    "wetland_dry": "#9E8D6E",
    "dam_concrete": "#B5B9BD",
    "river_turquoise": "#188FA7",
    "border_red": "#DC2626",
    "border_white": "#F8FAFC",
    "kktc_cyan": "#00D4FF",
    "kktc_steel": "#334155",
    # 4-Pillar COĞ.11.3.2 balance colors
    "pillar_eco": "#D97706",
    "pillar_env": "#16A34A",
    "pillar_pol": "#2563EB",
    "pillar_soc": "#7C3AED",
    # Studio & labels
    "world_sky": "#E2ECF4",
    "label_plate": "#14202C",
    "label_text": "#F8FAFC",
    "label_leader": "#1F2E3D",
    "label_anchor": "#F59E0B",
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
    x: np.ndarray, y: np.ndarray, octaves: int = 4, lacunarity: float = 2.05, gain: float = 0.50, seed: int = 17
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
    x: np.ndarray, y: np.ndarray, octaves: int = 5, lacunarity: float = 2.10, gain: float = 0.52, seed: int = 109
) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    weight = np.ones_like(x, dtype=np.float64)
    norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 47) - 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.60, 0.16, 1.0)
        val += amp * n
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


def _soft_ramp(x: np.ndarray, fillet: float) -> np.ndarray:
    xp = np.maximum(x, 0.0)
    return (xp * xp) / (xp + fillet)


# =============================================================================
# 6. MODE 1 — MAVI VATAN BATHYMETRY & MARITIME LAW CONTRACT
# =============================================================================

# Nonlinear visual distance mapping so 3/6/12/24/200/240 NM zones are all legible in 3D & 2D
_NM_ANCHORS = np.array([0.0, 3.0, 6.0, 12.0, 24.0, 60.0, 120.0, 200.0, 240.0], dtype=np.float64)
_X_ANCHORS = np.array([-5.60, -4.55, -3.30, -1.20, +0.85, +3.60, +6.65, +9.40, +12.00], dtype=np.float64)


def nm_to_x(nm: np.ndarray | float) -> np.ndarray | float:
    """Convert nautical miles seaward from Esas Hat (0..240 NM) to scene X coordinate."""
    scalar = np.ndim(nm) == 0
    out = np.interp(np.asarray(nm, dtype=np.float64), _NM_ANCHORS, _X_ANCHORS)
    return float(out) if scalar else out


def x_to_nm(x: np.ndarray | float) -> np.ndarray | float:
    """Convert scene X coordinate to nautical miles seaward from Esas Hat (<=0 behind baseline)."""
    scalar = np.ndim(x) == 0
    out = np.interp(np.asarray(x, dtype=np.float64), _X_ANCHORS, _NM_ANCHORS)
    out = np.where(np.asarray(x) < X_BASELINE, 0.0, out)
    return float(out) if scalar else out


def mv_z_bu_to_meters(z_bu: np.ndarray | float) -> np.ndarray | float:
    """Piecewise monotonic conversion of Mode 1 vertical BU to real elevation/depth in meters.

    +2.10 BU -> +840 m | 0.0 -> 0 m | -0.32 -> -200 m (shelf break) |
    -1.65 -> -2500 m (slope foot) | -1.95 -> -3200 m (abyssal plain).
    """
    scalar = np.ndim(z_bu) == 0
    z = np.asarray(z_bu, dtype=np.float64)
    z_kn = np.array([-2.60, -1.95, -1.65, -0.32, 0.0, +2.50], dtype=np.float64)
    m_kn = np.array([-4600.0, -3200.0, -2500.0, -200.0, 0.0, +1000.0], dtype=np.float64)
    out = np.interp(z, z_kn, m_kn)
    return float(out) if scalar else out


def mv_coastline_x(y: np.ndarray | float) -> np.ndarray | float:
    """Anatolian Mediterranean coastline X(y) featuring two rocky capes & recessed İç Sular bay."""
    scalar = np.ndim(y) == 0
    ya = np.asarray(y, dtype=np.float64)
    # Recessed coastal bay (körfez) between Y in [-2.2, +2.8] carving landward to X ~ -7.35!
    bay = 1.75 * np.exp(-(((ya - 0.30) / 1.95) ** 2))
    # Subtle natural headland curves near N (+4.4) and S (-3.6) capes touching Esas Hat at X = -5.60
    head_n = 0.14 * np.exp(-(((ya - 4.4) / 1.35) ** 2))
    head_s = 0.14 * np.exp(-(((ya + 3.6) / 1.35) ** 2))
    wiggle = 0.18 * np.sin(0.95 * ya + 0.4) + 0.09 * np.cos(2.1 * ya - 0.7)
    cx = X_BASELINE - bay + head_n + head_s + wiggle
    cx = np.minimum(cx, X_BASELINE + 0.06)
    return float(cx) if scalar else cx


_MV_DEM_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}


def evaluate_mavi_vatan_dem(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate Mode 1 Mavi Vatan coastal mountain + submarine bathymetry DEM at (X, Y).

    Returns dict:
        z_terrain       : Surface & seabed elevation (BU, SEA_LEVEL_Z = 0.0)
        z_bedrock       : Subsurface crustal bedrock elevation (BU, strictly < z_terrain)
        land_mask       : [0, 1] Dry coastal Anatolian land + coastal island
        cliff_rock_mask : [0, 1] Limestone coastal cliffs & submarine canyon rock walls
        shelf_mask      : [0, 1] Sunlit shallow continental shelf (0..-200 m)
        slope_mask      : [0, 1] Steep incised continental slope (-200..-2500 m)
        abyss_mask      : [0, 1] Deep abyssal sediment plain (-2500..-3200 m)
        ic_sular_mask   : [0, 1] Recessed coastal bay strictly behind Esas Hat (X < X_BASELINE & Z < 0)
    """
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (X.shape, round(float(X.flat[0]), 5), round(float(X.flat[-1]), 5))
        cached = _MV_DEM_CACHE.get(cache_key)
        if cached is not None:
            return cached

    qx = _fbm_2d(X * 0.24 + 1.4, Y * 0.24 - 0.8, octaves=3, seed=23)
    qy = _fbm_2d(X * 0.24 - 3.2, Y * 0.24 + 2.1, octaves=3, seed=59)
    ridged = _ridged_2d((X + 1.15 * qx) * 0.28, (Y + 1.15 * qy) * 0.28, octaves=5, seed=109)
    hills = _fbm_2d((X + 0.8 * qx) * 0.22, (Y + 0.8 * qy) * 0.22, octaves=4, seed=71)
    micro = _fbm_2d(X * 1.5, Y * 1.5, octaves=3, seed=181)

    coast_x = mv_coastline_x(Y)
    # Signed distance seaward from coastline (>0 = sea, <0 = Anatolian land)
    d_sea = X - coast_x

    # 1. Anatolian Mediterranean Taurus-style coastal mountains (d_sea < 0)
    d_land = np.maximum(-d_sea, 0.0)
    # Steep coastal rise up to +1.75..+2.10 BU (~700-840 m) with a flat harbor bench on Southern Cape
    harbor_flat = np.exp(-((((X + 6.25) / 0.85) ** 2) + (((Y + 3.55) / 0.85) ** 2)))
    land_base = 1.85 * np.tanh(0.46 * _soft_ramp(d_land, 0.16)) * (1.0 - 0.80 * harbor_flat) + 0.14 * harbor_flat
    mtn_relief = smootherstep(0.25, 1.35, land_base) * (0.58 * (ridged - 0.30) + 0.26 * hills)
    # Coastal land gullies draining into the bay
    land_gully = 0.22 * smootherstep(0.30, 1.10, land_base) * (
        np.exp(-(((Y - 1.2 - 0.22 * (X + 8.0)) / 0.72) ** 2))
        + np.exp(-(((Y + 1.4 + 0.18 * (X + 8.5)) / 0.78) ** 2))
    )
    z_land = np.maximum(land_base + mtn_relief - land_gully + 0.03 * micro * smootherstep(0.2, 0.9, land_base), 0.02)

    # 2. Submarine Bathymetry (d_sea >= 0):
    #    - Recessed İç Sular bay (X < X_BASELINE): shallow sheltered harbor depth (-0.04..-0.14 BU)
    #    - Continental Shelf (X_BASELINE -> +1.80): gentle slope 0 -> -0.32 BU (0 -> -200 m)
    #    - Continental Slope (+1.80 -> +6.00): steep incised drop -0.32 -> -1.65 BU (-200 -> -2500 m)
    #    - Continental Rise & Abyssal Plain (+6.00 -> +12.0): -1.65 -> -1.95 BU (-2500 -> -3200 m)
    # Smoothly warp the shelf break slightly in Y so it looks like a real natural continental margin!
    shelf_x_local = X_SHELF_BREAK + 0.55 * np.sin(0.45 * Y + 0.5) + 0.28 * hills
    slope_foot_local = X_SLOPE_FOOT + 0.65 * np.cos(0.38 * Y - 0.4) + 0.35 * hills

    # Gentle coastal beach drop from 0 at shoreline to shelf floor
    shore_drop = -0.14 * np.tanh(1.15 * d_sea)
    # Gentle shelf gradient across X in [X_BASELINE, shelf_x_local]
    shelf_t = np.clip((X - X_BASELINE) / np.maximum(shelf_x_local - X_BASELINE, 1.0), 0.0, 1.0)
    shelf_depth = shore_drop - 0.19 * (shelf_t ** 1.25)

    # Steep continental slope drop (-1.34 BU = -2300 m vertical drop!)
    slope_t = smootherstep(shelf_x_local - 0.35, slope_foot_local + 0.45, X)
    slope_drop = -1.33 * slope_t

    # Deep abyssal rise & plain gentle continuation (-1.65 -> -1.95 BU)
    abyss_t = smootherstep(slope_foot_local - 0.2, X_MAX, X)
    abyss_drop = -0.28 * abyss_t

    # 4 Incised Submarine Canyons carving straight down the steep continental slope!
    canyon_env = np.sin(math.pi * np.clip((X - (shelf_x_local - 0.4)) / np.maximum(slope_foot_local - shelf_x_local + 1.0, 1.0), 0.0, 1.0))
    canyon_env = np.power(np.maximum(canyon_env, 0.0), 0.75)
    canyon_carve = np.zeros_like(X, dtype=np.float64)
    for y_c, tilt_c, depth_c, w_c in (
        (+4.4, +0.18, 0.30, 0.68),
        (+1.3, -0.14, 0.34, 0.74),
        (-1.8, +0.12, 0.32, 0.72),
        (-4.7, -0.16, 0.28, 0.66),
    ):
        yc_line = y_c + tilt_c * (X - 3.8) + 0.32 * hills
        dc = np.abs(Y - yc_line)
        canyon_carve = np.maximum(canyon_carve, depth_c * canyon_env * np.power(np.clip(1.0 - dc / w_c, 0.0, 1.0), 1.5))

    # Subtle seabed shoals on shelf & gentle abyssal hills
    seabed_detail = (
        0.035 * (1.0 - slope_t) * hills * smootherstep(0.3, 1.4, d_sea)
        + 0.055 * abyss_t * (0.6 * hills + 0.4 * micro)
        + 0.040 * canyon_env * micro
    )
    z_sea_raw = shelf_depth + slope_drop + abyss_drop - canyon_carve + seabed_detail

    # Smooth shoreline transition between Anatolian land and seabed
    is_sea_blend = smootherstep(-0.22, +0.22, d_sea)
    z_terrain = (1.0 - is_sea_blend) * z_land + is_sea_blend * z_sea_raw

    # 3. Coastal Anatolian Island (Ada) on the shallow shelf around (-3.8, +2.6)
    r_isl = np.hypot((X - (-3.80)) / 0.88, (Y - (+2.60)) / 0.72)
    r_isl_w = np.maximum(r_isl + 0.14 * hills, 0.0)
    isl_profile = 0.76 * np.exp(-((r_isl_w / 0.78) ** 2.2)) * (1.0 + 0.22 * ridged)
    z_terrain = np.where(r_isl_w < 1.35, np.maximum(z_terrain, z_sea_raw + isl_profile), z_terrain)

    # Keep seabed strictly above BLOCK_BASE_Z + 0.45 for solid geological cutaway crust
    z_terrain = np.maximum(z_terrain, BLOCK_BASE_Z + 0.48)

    # 4. Subsurface Sedimentary Cover vs Crystalline/Oceanic Crust Bedrock Horizon
    # Thicker marine sediment wedge on continental shelf & abyssal rise, thinner on steep rocky slope
    sed_thick = (
        0.10 * (1.0 - is_sea_blend)
        + 0.34 * is_sea_blend * (1.0 - slope_t)
        + 0.14 * slope_t * (1.0 - abyss_t)
        + 0.26 * abyss_t
    )
    z_bedrock = np.maximum(z_terrain - sed_thick, BLOCK_BASE_Z + 0.22)
    z_bedrock = np.minimum(z_bedrock, z_terrain - 0.04)

    # 5. Surface Masks for Photorealistic Shaders & Raycast Picking
    land_mask = smootherstep(-0.02, 0.08, z_terrain)
    cliff_rock_mask = np.clip(
        np.maximum.reduce([
            0.85 * canyon_env * (canyon_carve / 0.22),
            0.70 * land_mask * smootherstep(0.45, 0.85, ridged),
            0.65 * (slope_t * (1.0 - abyss_t)) * smootherstep(0.15, 0.75, np.abs(micro) + 0.4),
        ]),
        0.0,
        1.0,
    )
    shelf_mask = np.clip((1.0 - land_mask) * (1.0 - slope_t), 0.0, 1.0)
    slope_mask = np.clip((1.0 - land_mask) * slope_t * (1.0 - 0.75 * abyss_t), 0.0, 1.0)
    abyss_mask = np.clip((1.0 - land_mask) * abyss_t, 0.0, 1.0)
    ic_sular_mask = np.clip((1.0 - land_mask) * (1.0 - smootherstep(X_BASELINE - 0.08, X_BASELINE + 0.08, X)), 0.0, 1.0)

    out = {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "land_mask": land_mask,
        "cliff_rock_mask": cliff_rock_mask,
        "shelf_mask": shelf_mask,
        "slope_mask": slope_mask,
        "abyss_mask": abyss_mask,
        "ic_sular_mask": ic_sular_mask,
    }
    if cache_key is not None:
        if len(_MV_DEM_CACHE) >= 4:
            _MV_DEM_CACHE.clear()
        _MV_DEM_CACHE[cache_key] = out
    return out


# Alias requested by @maritime (#88)
evaluate_maritime_dem = evaluate_mavi_vatan_dem


def mv_terrain_height_at(x: float, y: float) -> float:
    return float(evaluate_mavi_vatan_dem(np.array([float(x)]), np.array([float(y)]))["z_terrain"][0])


def evaluate_maritime_zones(territorial_nm: float = 6.0) -> Dict[str, object]:
    """Evaluate maritime jurisdiction zone X-boundaries, semi-enclosed sea corridor metrics & rights matrix."""
    t_nm = max(3.0, min(12.0, float(territorial_nm)))
    contig_nm = min(24.0, max(t_nm + 12.0, 24.0))  # Contiguous Zone outer limit = 24 NM per UNCLOS Art. 33
    meb_nm = 200.0
    shelf_nm = 200.0

    # Semi-enclosed sea (e.g. Aegean) corridor impact model as territorial sea expands 3 -> 6 -> 12 NM:
    # 3 NM: ~26% territorial, ~74% high seas | 6 NM: ~43.5% territorial, ~56.5% high seas |
    # 12 NM: ~71.5% territorial, ~28.5% high seas (sharp narrowing of international navigation corridor!)
    frac = (t_nm - 3.0) / 9.0
    semi_enclosed_territorial_pct = round(26.0 + 45.5 * (frac ** 0.85), 1)
    semi_enclosed_high_seas_pct = round(100.0 - semi_enclosed_territorial_pct, 1)

    if t_nm <= 6.5:
        corridor_status_tr = "Dengeli Açık Deniz Koridoru (Yarı Kapalı Deniz Statüsü)"
    elif t_nm <= 9.5:
        corridor_status_tr = "Daralan Uluslararası Geçiş Koridoru"
    else:
        corridor_status_tr = "Kritik Daralma — Hakkaniyet ve Anlaşma Gerektirir"

    rights_matrix = [
        {
            "id": "ic_sular",
            "name": "İç Sular",
            "range": "Esas Hat Gerisi",
            "color": COLORS_HEX["zone_ic_sular"],
            "hava_sahasi": "Tam Egemenlik",
            "su_sutunu": "Tam Egemenlik",
            "deniz_tabani": "Tam Egemenlik",
            "serbest_gecis": "İzne Tabi (Liman/Körfez)",
            "summary": "Esas hattın kara tarafında kalan koy, körfez ve liman sularıdır; kara ülkesiyle eşdeğer tam egemenlik geçerlidir.",
        },
        {
            "id": "kara_sulari",
            "name": "Kara Suları",
            "range": f"0 – {t_nm:g} Deniz Mili",
            "color": COLORS_HEX["zone_kara_sulari"],
            "hava_sahasi": "Tam Egemenlik",
            "su_sutunu": "Tam Egemenlik",
            "deniz_tabani": "Tam Egemenlik",
            "serbest_gecis": "Zararsız Geçiş Hakkı",
            "summary": "Esas hattan itibaren en fazla 12 mile kadar ilan edilebilen tam egemenlik kuşağıdır; yarı kapalı denizlerde hakkaniyet esastır.",
        },
        {
            "id": "bitisik_bolge",
            "name": "Bitişik Bölge",
            "range": f"{t_nm:g} – 24 Deniz Mili",
            "color": COLORS_HEX["zone_bitisik"],
            "hava_sahasi": "Uluslararası",
            "su_sutunu": "Gümrük/Mali/Sağlık Denetimi",
            "deniz_tabani": "Kıta Sahanlığı Kapsamı",
            "serbest_gecis": "Serbest Seyrüsefer",
            "summary": "Kıyı devletinin gümrük, maliye, göç ve sağlık yasalarının ihlalini önlemek için denetim uyguladığı geçiş kuşağıdır.",
        },
        {
            "id": "kita_sahanligi",
            "name": "Kıta Sahanlığı",
            "range": "Deniz Tabanı (≤200 Mil)",
            "color": COLORS_HEX["zone_kita_sahanligi"],
            "hava_sahasi": "Uluslararası",
            "su_sutunu": "Kapsam Dışı (MEB/Açık Deniz)",
            "deniz_tabani": "Münhasır Maden/Hidrokarbon",
            "serbest_gecis": "Tam Serbest (Üst Su)",
            "summary": "Kara ülkesinin deniz altındaki doğal uzantısıdır. Sadece deniz tabanı ve toprak altındaki enerji/maden kaynaklarında egemen hak sağlar (ilan gerektirmez).",
        },
        {
            "id": "meb",
            "name": "Münhasır Ekonomik Bölge (MEB)",
            "range": "≤200 Deniz Mili (Su + Taban)",
            "color": COLORS_HEX["zone_meb"],
            "hava_sahasi": "Uluslararası Uçuş Serbest",
            "su_sutunu": "Balıkçılık & Deniz Enerjisi",
            "deniz_tabani": "Münhasır Kaynak & Sondaj",
            "serbest_gecis": "Serbest Seyrüsefer & Kablo",
            "summary": "Kıyı devletine hem su sütunundaki canlı kaynaklar/rüzgâr enerjisi hem de deniz tabanındaki hidrokarbon kaynakları üzerinde egemen haklar tanır (ilan gerektirir).",
        },
        {
            "id": "acik_deniz",
            "name": "Açık Deniz",
            "range": ">200 Deniz Mili",
            "color": COLORS_HEX["zone_acik_deniz"],
            "hava_sahasi": "Tüm Devletlere Serbest",
            "su_sutunu": "Ortak Kullanım / Serbest",
            "deniz_tabani": "İnsanlığın Ortak Mirası",
            "serbest_gecis": "Tam Seyrüsefer Serbestisi",
            "summary": "Hiçbir devletin egemenliğine tabi olmayan, tüm devletlerin barışçıl kullanımına açık uluslararası deniz alanıdır.",
        },
    ]

    return {
        "territorial_nm": round(t_nm, 2),
        "contiguous_nm": round(contig_nm, 1),
        "meb_nm": meb_nm,
        "shelf_nm": shelf_nm,
        "x_baseline": X_BASELINE,
        "x_territorial": round(float(nm_to_x(t_nm)), 4),
        "x_contiguous": round(float(nm_to_x(contig_nm)), 4),
        "x_shelf_break": X_SHELF_BREAK,
        "x_meb": round(float(nm_to_x(meb_nm)), 4),
        "x_max": X_MAX,
        "semi_enclosed_territorial_pct": semi_enclosed_territorial_pct,
        "semi_enclosed_high_seas_pct": semi_enclosed_high_seas_pct,
        "corridor_status_tr": corridor_status_tr,
        "rights_matrix": rights_matrix,
    }


def get_mavi_vatan_structures() -> Dict[str, object]:
    """Return exact grounded coordinates for coastal port, lighthouse, wind turbines, drilling ship & freighter."""
    lighthouse_xy = (-5.78, -3.55)
    pier_xy = (-5.88, -2.95)
    turbines_xy = [
        (-4.55, -2.45),
        (-4.15, -1.65),
        (-4.45, -0.75),
        (-3.85, -2.85),
    ]
    wind_turbines = []
    for idx, (tx, ty) in enumerate(turbines_xy):
        zb = mv_terrain_height_at(tx, ty)
        wind_turbines.append({
            "id": idx,
            "x": tx,
            "y": ty,
            "z_seabed": round(zb, 4),
            "z_sea": SEA_LEVEL_Z,
            "hub_z": 0.72,
            "rotor_radius": 0.34,
        })

    drilling_xy = (0.55, 0.35)
    freighter_xy = (5.80, -2.25)

    return {
        "lighthouse": {
            "x": lighthouse_xy[0],
            "y": lighthouse_xy[1],
            "z": round(mv_terrain_height_at(*lighthouse_xy), 4),
            "height": 0.46,
        },
        "port_pier": {
            "x": pier_xy[0],
            "y": pier_xy[1],
            "z": round(max(mv_terrain_height_at(*pier_xy), 0.08), 4),
            "length": 0.95,
            "width": 0.34,
        },
        "island_center": {
            "x": -3.80,
            "y": +2.60,
            "z": round(mv_terrain_height_at(-3.80, +2.60), 4),
        },
        "wind_turbines": wind_turbines,
        "drilling_vessel": {
            "x": drilling_xy[0],
            "y": drilling_xy[1],
            "z_sea": SEA_LEVEL_Z,
            "z_seabed": round(mv_terrain_height_at(*drilling_xy), 4),
            "length": 1.35,
            "beam": 0.36,
            "heading_deg": 18.0,
        },
        "cargo_freighter": {
            "x": freighter_xy[0],
            "y": freighter_xy[1],
            "z_sea": SEA_LEVEL_Z,
            "z_seabed": round(mv_terrain_height_at(*freighter_xy), 4),
            "length": 1.55,
            "beam": 0.34,
            "heading_deg": -12.0,
        },
    }


# =============================================================================
# 7. MODE 2 — TRANSBOUNDARY RIVER BASIN, KKTC SUBSEA PIPELINE & 4-PILLAR BALANCE
# =============================================================================

def basin_river_y(x: np.ndarray | float) -> np.ndarray | float:
    """Smooth centerline Y(x) of the main transboundary river across X in [-12, +12]."""
    scalar = np.ndim(x) == 0
    xa = np.asarray(x, dtype=np.float64)
    yr = 1.25 + 0.62 * np.sin(0.28 * (xa + 2.2)) - 0.12 * (xa / 12.0)
    return float(yr) if scalar else yr


def basin_river_water_z(x: np.ndarray | float) -> np.ndarray | float:
    """Longitudinal sloped water surface elevation Z(x) downstream of X_DAM = -5.4."""
    scalar = np.ndim(x) == 0
    xa = np.asarray(x, dtype=np.float64)
    t = np.clip((xa - X_DAM) / (X_MAX - X_DAM), 0.0, 1.0)
    # Drops cleanly from +0.52 BU below dam tailrace -> +0.26 BU at border -> +0.06 BU at downstream delta
    zw = 0.52 - 0.46 * (t ** 0.88)
    return float(zw) if scalar else zw


_HAVZA_DEM_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}


def evaluate_basin_water_dem(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate Mode 2 Transboundary River Basin + Southern Mediterranean Bay & KKTC Peninsula DEM.

    Returns dict:
        z_terrain          : Surface & coastal seabed elevation (BU)
        z_bedrock          : Subsurface bedrock elevation (BU)
        snow_mask          : [0, 1] High-mountain headwater snow peaks
        rock_mask          : [0, 1] Gorge cliffs & mountain bedrock slopes
        plain_mask         : [0, 1] Middle-reach alluvial irrigation plain (X in [-5.1, +2.6])
        wetland_mask       : [0, 1] Downstream transboundary delta/wetland (X in [+5.5, +11.6])
        sea_bay_mask       : [0, 1] Southern Mediterranean bay where KKTC subsea pipeline runs
        kktc_land_mask     : [0, 1] KKTC coastal peninsula & Geçitköy basin
        river_channel_mask : [0, 1] Active transboundary river channel bed
    """
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (X.shape, round(float(X.flat[0]), 5), round(float(X.flat[-1]), 5))
        cached = _HAVZA_DEM_CACHE.get(cache_key)
        if cached is not None:
            return cached

    qx = _fbm_2d(X * 0.24 + 0.9, Y * 0.24 - 1.5, octaves=3, seed=37)
    qy = _fbm_2d(X * 0.24 - 2.7, Y * 0.24 + 3.1, octaves=3, seed=79)
    ridged = _ridged_2d((X + 1.10 * qx) * 0.28, (Y + 1.10 * qy) * 0.28, octaves=5, seed=149)
    hills = _fbm_2d((X + 0.80 * qx) * 0.22, (Y + 0.80 * qy) * 0.22, octaves=4, seed=103)
    micro = _fbm_2d(X * 1.55, Y * 1.55, octaves=3, seed=227)

    # 1. Longitudinal watershed valley floor sloping from upper mountains (-X) to downstream delta (+X)
    y_riv = basin_river_y(X)
    d_riv = np.abs(Y - y_riv)

    t_down = np.clip((X - X_MIN) / DOMAIN_LENGTH_X, 0.0, 1.0)
    # Upper basin behind dam sits around +0.72..+1.15 BU (reservoir basin!), dropping sharply across dam gorge
    # to +0.58 BU irrigation plain -> +0.34 BU border -> +0.16 BU downstream delta wetland!
    dam_step = 1.0 - smootherstep(X_DAM - 0.35, X_DAM + 0.35, X)
    valley_base = 0.62 - 0.48 * (t_down ** 0.90) + 0.36 * dam_step

    # 2. Valley width: narrow rocky gorge at dam (X ~ -5.4), wide reservoir bowl behind dam (-10..-6),
    #    broad alluvial irrigation plain (-4.8..+2.6), wide downstream floodplain/wetland (+2.8..+12.0)
    gorge_pinch = np.exp(-(((X - X_DAM) / 1.15) ** 2))
    res_bowl = np.exp(-(((X - (-8.2)) / 2.2) ** 2))
    valley_half_w = (
        0.55
        + 1.35 * res_bowl
        + 2.35 * smootherstep(X_DAM + 0.4, X_DAM + 2.8, X)
        + 0.75 * smootherstep(X_BORDER, X_BORDER + 4.0, X)
        - 1.15 * gorge_pinch * smootherstep(-6.8, -4.5, X)
    )
    valley_half_w = np.maximum(valley_half_w, 0.55)

    # Surrounding mountain massif height: tall snow-capped headwaters in West/North (+2.85 BU),
    # rolling foothills along North margin downstream (+1.35 BU)
    mtn_max_h = 2.25 * (1.0 - 0.52 * smootherstep(-6.5, +6.5, X)) + 0.65 * smootherstep(-1.0, +4.5, Y)
    d_wall = _soft_ramp(d_riv - valley_half_w, fillet=0.45)
    wall_elev = mtn_max_h * np.tanh((0.72 * d_wall) / np.maximum(mtn_max_h, 0.5))

    upland_mask = smootherstep(0.25, 1.15, wall_elev)
    mtn_relief = upland_mask * (0.62 * (ridged - 0.30) + 0.30 * hills) + 0.035 * micro * upland_mask

    # Carve crisp transboundary river channel downstream of dam + submerged reservoir thalweg upstream
    chan_hw = 0.44 + 0.16 * smootherstep(X_BORDER, X_MAX, X)
    chan_prof = np.power(np.clip(1.0 - (d_riv / chan_hw) ** 2, 0.0, 1.0), 0.85)
    # Deeper gorge bed behind dam so reservoir holds rich water volume!
    chan_depth = 0.24 + 0.18 * res_bowl + 0.08 * gorge_pinch
    chan_carve = chan_depth * chan_prof

    # Downstream delta/wetland shallow depression around X in [+6.2, +11.4], Y in [-0.8, +3.0]
    r_wet = np.hypot((X - 8.8) / 2.8, (Y - 1.05) / 1.85)
    wetland_zone = 1.0 - smootherstep(0.65, 1.25, r_wet)
    wetland_dep = 0.08 * wetland_zone * (0.7 + 0.3 * hills)

    z_watershed = valley_base + wall_elev + mtn_relief - chan_carve - wetland_dep

    # 3. Southern Mediterranean Coastal Bay & KKTC Peninsula (Y < -2.4, X > -4.2)
    # Smooth coastal line along Y_coast(X) ~ -2.65 separating Anatolian plain from Mediterranean Sea
    y_coast = -2.65 - 0.28 * np.sin(0.45 * X + 0.6) + 0.16 * hills
    # Keep western corner (X < -4.2) as Anatolian coastal mountains descending cleanly into sea
    bay_east_mask = smootherstep(-5.2, -2.8, X)
    d_into_sea = np.maximum(y_coast - Y, 0.0) * bay_east_mask

    # Seabed drops smoothly from shoreline to -0.95 BU (~-500 m strait depth) across the KKTC crossing!
    z_bay_seabed = -0.96 * np.tanh(0.88 * _soft_ramp(d_into_sea, 0.18)) + 0.04 * hills * smootherstep(0.3, 1.5, d_into_sea)

    sea_blend = smootherstep(0.0, 0.55, d_into_sea)
    z_terrain = (1.0 - sea_blend) * z_watershed + sea_blend * z_bay_seabed

    # 4. KKTC Coastal Peninsula (Beşparmak Ridge + Geçitköy Reservoir Basin) at X in [+4.0, +10.8], Y in [-7.0, -4.4]
    r_kktc = np.hypot((X - 7.3) / 3.15, (Y - (-6.25)) / 1.75)
    r_kktc_w = np.maximum(r_kktc + 0.12 * hills, 0.0)
    kktc_raw = 1.15 * np.exp(-((r_kktc_w / 0.88) ** 2.4)) * (0.85 + 0.25 * ridged)
    # Carve neat Geçitköy receiving reservoir hollow at (+6.4, -5.45)
    r_gec = np.hypot((X - 6.40) / 0.58, (Y - (-5.45)) / 0.42)
    gec_bowl = 0.22 * (1.0 - smootherstep(0.45, 1.05, r_gec))
    z_kktc = z_bay_seabed + kktc_raw - gec_bowl
    kktc_blend = smootherstep(0.55, 0.95, 1.0 - r_kktc_w / 1.35)
    z_terrain = np.where(r_kktc_w < 1.45, np.maximum(z_terrain, z_kktc), z_terrain)

    # Keep strictly above BLOCK_BASE_Z + 0.45 and gently cap highest alpine peaks <= +3.05 BU for clean studio framing
    z_terrain = np.maximum(z_terrain, BLOCK_BASE_Z + 0.48)
    z_terrain = np.where(z_terrain > 2.75, 2.75 + 0.30 * np.tanh((z_terrain - 2.75) / 0.30), z_terrain)

    # 5. Subsurface Bedrock Horizon (alluvial fill under irrigation plain & delta, exposed rock in mountains)
    plain_region = (
        smootherstep(X_DAM + 0.15, X_DAM + 1.0, X)
        * (1.0 - smootherstep(X_BORDER - 0.15, X_BORDER + 0.35, X))
        * (1.0 - smootherstep(0.10, 0.72, wall_elev))
        * (1.0 - sea_blend)
    )
    alluv_fill = 0.08 + 0.45 * np.maximum(plain_region, wetland_zone * (1.0 - sea_blend))
    z_bedrock = np.maximum(z_terrain - alluv_fill, BLOCK_BASE_Z + 0.22)
    z_bedrock = np.minimum(z_bedrock, z_terrain - 0.04)

    # 6. Surface Biome & Feature Masks
    snow_mask = np.clip(smootherstep(2.15 + 0.15 * hills, 2.68, z_terrain) * (1.0 - sea_blend), 0.0, 1.0)
    rock_mask = np.clip(
        np.maximum(
            0.78 * upland_mask * (0.55 + 0.45 * ridged),
            0.90 * gorge_pinch * upland_mask,
        ) * (1.0 - 0.55 * snow_mask),
        0.0,
        1.0,
    )
    sea_bay_mask = np.clip(smootherstep(0.02, -0.06, z_terrain), 0.0, 1.0)
    kktc_land_mask = np.clip(smootherstep(0.0, 0.12, z_terrain) * (1.0 - smootherstep(0.85, 1.25, r_kktc_w)), 0.0, 1.0)
    river_channel_mask = np.clip((1.0 - smootherstep(chan_hw * 0.75, chan_hw * 1.05, d_riv)) * (1.0 - sea_blend), 0.0, 1.0)

    out = {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "snow_mask": snow_mask,
        "rock_mask": rock_mask,
        "plain_mask": np.clip(plain_region, 0.0, 1.0),
        "wetland_mask": np.clip(wetland_zone * (1.0 - sea_blend), 0.0, 1.0),
        "sea_bay_mask": sea_bay_mask,
        "kktc_land_mask": kktc_land_mask,
        "river_channel_mask": river_channel_mask,
    }
    if cache_key is not None:
        if len(_HAVZA_DEM_CACHE) >= 4:
            _HAVZA_DEM_CACHE.clear()
        _HAVZA_DEM_CACHE[cache_key] = out
    return out


# Alias requested by @maritime (#88)
evaluate_basin_dem = evaluate_basin_water_dem


def havza_terrain_height_at(x: float, y: float) -> float:
    return float(evaluate_basin_water_dem(np.array([float(x)]), np.array([float(y)]))["z_terrain"][0])


def get_kktc_pipeline_curve(n_pts: int = 64) -> Dict[str, object]:
    """Return exact 3D suspended subsea KKTC Water Pipeline coordinates & seabed tension tethers.

    Runs from Anatolian Alaköprü intake (-2.50, -2.55) -> descends underwater -> suspended mid-water
    at Z = -0.45 BU (~250 m depth!) across the Mediterranean strait with 8 vertical seabed anchor
    tethers -> climbs onto KKTC coast -> Geçitköy receiving reservoir (+6.40, -5.45).
    """
    p_start = np.array([-2.50, -2.55], dtype=np.float64)
    p_end = np.array([+6.40, -5.45], dtype=np.float64)

    ts = np.linspace(0.0, 1.0, n_pts, dtype=np.float64)
    # Gentle smooth S-arc across the bay
    xs = p_start[0] + (p_end[0] - p_start[0]) * ts
    ys = p_start[1] + (p_end[1] - p_start[1]) * ts - 0.52 * np.sin(math.pi * ts)

    dem_p = evaluate_basin_water_dem(xs, ys)
    z_ground = dem_p["z_terrain"]

    # Suspended mid-water target Z = -0.45 BU (~250 m subsea) wherever seabed is deeper than -0.58 BU!
    subsea_env = smootherstep(0.11, 0.24, ts) * (1.0 - smootherstep(0.68, 0.84, ts))
    z_pipe_raw = (1.0 - subsea_env) * (z_ground + 0.04) + subsea_env * (-0.45)
    # Guarantee pipeline stays at least +0.04 BU above seabed everywhere and strictly underwater in mid-bay!
    z_pipe = np.maximum(z_pipe_raw, z_ground + 0.04)

    # 8 seabed tension tether anchors evenly spaced across the suspended mid-water bay span
    tether_indices = np.linspace(int(n_pts * 0.22), int(n_pts * 0.66), 8, dtype=int)
    tethers = []
    for idx in tether_indices:
        if z_pipe[idx] < -0.15 and z_ground[idx] < z_pipe[idx] - 0.12:
            tethers.append({
                "top": [round(float(xs[idx]), 4), round(float(ys[idx]), 4), round(float(z_pipe[idx]), 4)],
                "bottom": [round(float(xs[idx]), 4), round(float(ys[idx]), 4), round(float(z_ground[idx]), 4)],
            })

    points = [
        [round(float(xs[i]), 4), round(float(ys[i]), 4), round(float(z_pipe[i]), 4)]
        for i in range(n_pts)
    ]
    return {
        "intake_alakopru": [round(float(xs[0]), 4), round(float(ys[0]), 4), round(float(z_ground[0]), 4)],
        "reservoir_gecitkoy": [round(float(xs[-1]), 4), round(float(ys[-1]), 4), round(float(z_ground[-1]), 4)],
        "suspended_depth_m": 250.0,
        "suspended_z_bu": -0.45,
        "points": points,
        "tethers": tethers,
    }


def get_basin_structures() -> Dict[str, object]:
    """Return exact grounded coordinates for Dam/HES, river centerline, border line, plain & KKTC."""
    y_dam = float(basin_river_y(X_DAM))
    z_dam_bed = havza_terrain_height_at(X_DAM, y_dam)
    # Sample river centerline downstream of dam for constant-topology river ribbon
    rx = np.linspace(X_DAM + 0.15, X_MAX, 80, dtype=np.float64)
    ry = basin_river_y(rx)
    rz = basin_river_water_z(rx)
    river_pts = [[round(float(rx[i]), 4), round(float(ry[i]), 4), round(float(rz[i]), 4)] for i in range(rx.size)]

    # International border line draped across terrain from Y = +6.8 down to Mediterranean coast Y = -2.65
    by = np.linspace(-2.65, +6.85, 48, dtype=np.float64)
    bx = np.full_like(by, X_BORDER)
    bz = evaluate_basin_water_dem(bx, by)["z_terrain"] + 0.04
    border_pts = [[round(float(bx[i]), 4), round(float(by[i]), 4), round(float(bz[i]), 4)] for i in range(by.size)]

    return {
        "dam": {
            "x": X_DAM,
            "y": round(y_dam, 4),
            "z_bed": round(z_dam_bed, 4),
            "crest_z": 1.68,
            "span_y": 2.45,
            "reservoir_z_min": 1.18,
            "reservoir_z_max": 1.56,
        },
        "river_centerline": river_pts,
        "border_line": border_pts,
        "irrigation_plain": {
            "x_min": -4.6,
            "x_max": +2.3,
            "y_min": -1.5,
            "y_max": +3.2,
            "z_avg": round(havza_terrain_height_at(-1.2, 0.2), 4),
        },
        "wetland_center": {
            "x": +8.8,
            "y": +1.05,
            "z": round(havza_terrain_height_at(8.8, 1.05), 4),
        },
        "kktc_pipeline": get_kktc_pipeline_curve(n_pts=64),
    }


def evaluate_water_balance(
    dam_pct: float = 40.0,
    irrig_pct: float = 28.0,
    drip_mode: bool = True,
    climate_pct: float = 100.0,
    kktc_active: bool = True,
) -> Dict[str, object]:
    """Exact 4-Pillar COĞ.11.3.2 Transboundary Hydro-Political Water Balance Engine.

    Inputs:
        dam_pct     : Dam storage / HES retention setting [10..80 %]
        irrig_pct   : Agricultural irrigation withdrawal target [5..60 %]
        drip_mode   : False = Salma Sulama (%45 loss) | True = Damla Sulama (%10 loss)
        climate_pct : Annual precipitation / snowmelt inflow multiplier [65..130 %]
        kktc_active : Whether KKTC Subsea Water Transfer (75 million m³/yr) is active

    Key verified scenarios:
        - Crisis (drought 70%, dam=72%, irrig=48%, Salma): env < 40, pol < 40 -> Yüksek Gerilim
        - Sustainable Drought (70%, dam=42%, irrig=30%, Damla, KKTC): eco >= 78, env >= 76, pol >= 80!
    """
    dam = max(10.0, min(80.0, float(dam_pct)))
    irr = max(5.0, min(60.0, float(irrig_pct)))
    clim = max(65.0, min(130.0, float(climate_pct)))
    drip = bool(drip_mode)
    kktc = bool(kktc_active)

    # 1. Hydrological Mass Balance (m³/s)
    inflow_m3s = 500.0 * (clim / 100.0)
    reservoir_level_pct = max(15.0, min(98.0, 24.0 + 0.88 * dam * (0.65 + 0.35 * clim / 100.0)))

    # Storage holdback + reservoir evaporation fraction (increases nonlinearly at excessive retention!)
    hold_frac = 0.04 + 0.28 * ((dam - 10.0) / 70.0) ** 1.25
    dam_release_m3s = inflow_m3s * (1.0 - hold_frac)

    # Irrigation efficiency & withdrawal
    water_loss_pct = 10.0 if drip else 45.0
    # Drip achieves full crop hydration with 45% less gross river diversion than open flood irrigation!
    gross_draw_factor = 0.52 if drip else 1.00
    irrig_diversion_m3s = dam_release_m3s * gross_draw_factor * (irr / 100.0)
    return_flow_m3s = irrig_diversion_m3s * (0.06 if drip else 0.14)
    evap_loss_m3s = irrig_diversion_m3s * (water_loss_pct / 100.0)

    # Coastal KKTC transfer (75 million m³/year ≈ 2.38 m³/s from Mediterranean coastal branch)
    kktc_supply_mcm = 75.0 if kktc else 0.0
    kktc_draw_m3s = 2.4 if kktc else 0.0

    # Transboundary border discharge (m³/s) entering downstream country
    border_discharge_m3s = max(25.0, dam_release_m3s - irrig_diversion_m3s + return_flow_m3s)

    # 2. Energy & Agriculture Outputs
    # HES output (MW): rises quickly up to ~45% dam retention, gently saturates
    hes_mw = round(140.0 + 620.0 * ((dam / 80.0) ** 0.65) * ((clim / 100.0) ** 0.55), 1)

    # Effective crop water reaching roots relative to optimal irrigation demand (~26% effective)
    eff_crop_ratio = (irr / 100.0) * (0.90 if drip else 0.55)
    # Optimal crop yield peaks cleanly around eff_crop_ratio >= 0.24 (e.g. irr=27% in Drip or irr=44% in Salma!)
    agri_yield_raw = 100.0 * (1.0 - math.exp(-eff_crop_ratio / 0.115))
    # Salma over-irrigation slightly degrades yield via soil salinization
    salinity_pen = 7.0 * max(0.0, (irr - 35.0) / 25.0) if not drip else 0.0
    agri_yield_pct = max(18.0, min(99.0, agri_yield_raw * (0.86 + 0.14 * min(clim / 100.0, 1.15)) - salinity_pen))

    # Downstream wetland health (ecological minimum ~140 m³/s, thriving >= 290 m³/s)
    wetland_health_pct = max(
        10.0,
        min(97.0, 15.0 + 82.0 * smootherstep_scalar(95.0, 310.0, border_discharge_m3s)),
    )

    # 3. Four-Pillar COĞ.11.3.2 Scores (0..100)
    # (a) Economic: HES energy + agricultural productivity + low water waste
    hes_score = min(97.0, 32.0 + 65.0 * smootherstep_scalar(180.0, 620.0, hes_mw))
    waste_bonus = 5.0 if drip else -8.0
    economic_score = max(10.0, min(97.0, 0.44 * hes_score + 0.56 * agri_yield_pct + waste_bonus))

    # (b) Environmental: downstream wetland hydration + low salinization/runoff
    env_tech_adj = 6.0 if drip else -14.0
    environmental_score = max(8.0, min(97.0, wetland_health_pct + env_tech_adj))

    # (c) Political (Transboundary Water Diplomacy): absolute flow + fair share of inflow
    flow_share = border_discharge_m3s / max(inflow_m3s, 1.0)
    pol_flow = 96.0 * smootherstep_scalar(95.0, 290.0, border_discharge_m3s)
    pol_share = 96.0 * smootherstep_scalar(0.32, 0.72, flow_share)
    political_score = max(
        8.0,
        min(97.0, 0.56 * pol_flow + 0.44 * pol_share + (4.0 if kktc else 0.0)),
    )

    # (d) Sociocultural: food/energy security + regional drinking water welfare (KKTC + basin towns)
    sociocultural_score = max(
        15.0,
        min(
            97.0,
            0.34 * agri_yield_pct
            + 0.30 * environmental_score
            + 0.22 * political_score
            + (13.0 if kktc else 2.0),
        ),
    )

    if political_score >= 72.0 and environmental_score >= 68.0:
        diplomacy_status_tr = "Sürdürülebilir İş Birliği"
        diplomacy_color_hex = "#16A34A"
    elif political_score >= 48.0 and environmental_score >= 45.0:
        diplomacy_status_tr = "Hassas Denge"
        diplomacy_color_hex = "#D97706"
    else:
        diplomacy_status_tr = "Yüksek Gerilim (Su Krizi)"
        diplomacy_color_hex = "#DC2626"

    # 10-point longitudinal discharge profile Q(x) across the watershed (Yukarı -> Baraj -> Sulama -> Sınır -> Aşağı)
    q_up = inflow_m3s
    q_dam = dam_release_m3s
    q_mid_irrig = max(25.0, dam_release_m3s - 0.55 * irrig_diversion_m3s)
    q_border = border_discharge_m3s
    q_delta = max(20.0, border_discharge_m3s * 0.94)
    discharge_profile = [
        {"label": "Yukarı Çığır", "x": -10.5, "q": round(q_up, 1)},
        {"label": "Kaynak", "x": -8.2, "q": round(q_up * 1.02, 1)},
        {"label": "Baraj Gölü", "x": -6.2, "q": round(q_up, 1)},
        {"label": "Baraj & HES", "x": X_DAM, "q": round(q_dam, 1)},
        {"label": "Sulama Baş.", "x": -3.2, "q": round(q_dam * 0.96, 1)},
        {"label": "Orta Ova", "x": -0.6, "q": round(q_mid_irrig, 1)},
        {"label": "Ova Çıkışı", "x": +1.6, "q": round(q_border * 1.02, 1)},
        {"label": "Sınır Hattı", "x": X_BORDER, "q": round(q_border, 1)},
        {"label": "Aşağı Çığır", "x": +6.5, "q": round(q_border * 0.97, 1)},
        {"label": "Delta / Sulak", "x": +10.5, "q": round(q_delta, 1)},
    ]

    return {
        "dam_pct": round(dam, 1),
        "irrig_pct": round(irr, 1),
        "drip_mode": drip,
        "irrig_method_tr": "Damla Sulama (%10 Kayıp)" if drip else "Salma Sulama (%45 Kayıp)",
        "climate_pct": round(clim, 1),
        "kktc_active": kktc,
        "inflow_m3s": round(inflow_m3s, 1),
        "dam_release_m3s": round(dam_release_m3s, 1),
        "irrig_diversion_m3s": round(irrig_diversion_m3s, 1),
        "evap_loss_m3s": round(evap_loss_m3s, 1),
        "reservoir_level_pct": round(reservoir_level_pct, 1),
        "hes_mw": hes_mw,
        "agri_yield_pct": round(agri_yield_pct, 1),
        "water_loss_pct": water_loss_pct,
        "border_discharge_m3s": round(border_discharge_m3s, 1),
        "wetland_health_pct": round(wetland_health_pct, 1),
        "kktc_supply_mcm": kktc_supply_mcm,
        "economic_score": round(economic_score, 1),
        "environmental_score": round(environmental_score, 1),
        "political_score": round(political_score, 1),
        "sociocultural_score": round(sociocultural_score, 1),
        "diplomacy_status_tr": diplomacy_status_tr,
        "diplomacy_color_hex": diplomacy_color_hex,
        "discharge_profile": discharge_profile,
    }


# =============================================================================
# 8. 3D HOTSPOT ANCHORS & 10 CAMERA PRESETS (5 PER MODE)
# =============================================================================

def get_mavi_vatan_anchors(territorial_nm: float = 6.0) -> Dict[str, Tuple[float, float, float]]:
    """Exact 3D geomorphic (x, y, z) anchor coordinates for Mode 1 Mavi Vatan labels & hotspots."""
    z_info = evaluate_maritime_zones(territorial_nm)
    x_kara = 0.5 * (X_BASELINE + float(z_info["x_territorial"]))
    x_bit = 0.5 * (float(z_info["x_territorial"]) + float(z_info["x_contiguous"]))
    return {
        "ic_sular": (-6.35, +0.35, 0.05),
        "esas_hat": (X_BASELINE, -0.80, 0.08),
        "kara_sulari": (round(x_kara, 3), -1.30, 0.14),
        "bitisik_bolge": (round(x_bit, 3), +2.20, 0.08),
        "kita_sahanligi": (-0.60, +0.20, round(mv_terrain_height_at(-0.60, +0.20) + 0.08, 4)),
        "sondaj_gemisi": (0.55, +0.35, 0.52),
        "kita_yamaci": (+3.90, +1.10, round(mv_terrain_height_at(+3.90, +1.10) + 0.12, 4)),
        "meb": (+5.40, +2.60, 0.12),
        "acik_deniz": (+10.65, -0.80, 0.10),
        "ada": (-3.80, +2.60, round(mv_terrain_height_at(-3.80, +2.60) + 0.12, 4)),
    }


def get_havza_anchors() -> Dict[str, Tuple[float, float, float]]:
    """Exact 3D geomorphic (x, y, z) anchor coordinates for Mode 2 Sınıraşan Havza labels & hotspots."""
    y_dam = float(basin_river_y(X_DAM))
    y_bor = float(basin_river_y(X_BORDER))
    kktc = get_kktc_pipeline_curve(n_pts=32)
    mid_p = kktc["points"][len(kktc["points"]) // 2]
    return {
        "baraj_hes": (X_DAM, round(y_dam, 3), 1.65),
        "baraj_golu": (-7.80, round(float(basin_river_y(-7.80)), 3), 1.42),
        "sulama_ovasi": (-1.30, -0.35, round(havza_terrain_height_at(-1.30, -0.35) + 0.12, 4)),
        "sinir_hatti": (X_BORDER, round(y_bor + 1.50, 3), round(havza_terrain_height_at(X_BORDER, y_bor + 1.50) + 0.25, 4)),
        "asagi_cigir": (+8.60, +1.10, round(havza_terrain_height_at(+8.60, +1.10) + 0.15, 4)),
        "kktc_hatti": (mid_p[0], mid_p[1], mid_p[2]),
        "kktc_gecitkoy": (+6.40, -5.45, round(havza_terrain_height_at(+6.40, -5.45) + 0.18, 4)),
        "alakopru": (-2.50, -2.55, round(havza_terrain_height_at(-2.50, -2.55) + 0.18, 4)),
    }


WEB_CAMERA_PRESETS = {
    "mavi_vatan": {
        "isometric": {"position": [16.5, -21.5, 14.5], "target": [0.8, 0.0, -0.2], "fov": 38},
        "shelf_cutaway": {"position": [3.5, -18.5, 4.2], "target": [1.8, -1.5, -0.75], "fov": 36},
        "territorial_top": {"position": [-1.2, -0.5, 26.5], "target": [-0.5, 0.0, 0.0], "fov": 38},
        "drilling_vessel": {"position": [5.2, -6.4, 3.8], "target": [0.2, 0.2, -0.1], "fov": 34},
        "island_corridor": {"position": [2.8, -8.8, 7.6], "target": [-3.6, 1.2, 0.1], "fov": 36},
    },
    "sinirasan": {
        "isometric": {"position": [16.8, -21.2, 14.8], "target": [0.4, -0.4, 0.45], "fov": 38},
        "dam_hes": {"position": [-0.8, -6.8, 5.2], "target": [-5.6, 1.1, 1.15], "fov": 35},
        "border_downstream": {"position": [11.2, -10.5, 7.2], "target": [5.2, 1.0, 0.25], "fov": 36},
        "kktc_pipeline": {"position": [2.2, -14.8, 4.6], "target": [1.8, -4.3, -0.25], "fov": 35},
        "basin_top": {"position": [0.0, -0.6, 26.8], "target": [0.0, -0.3, 0.3], "fov": 38},
    },
}


if __name__ == "__main__":
    import time

    xs, ys, X, Y = make_grid_xy()
    t0 = time.perf_counter()
    mv = evaluate_mavi_vatan_dem(X, Y)
    hv = evaluate_basin_water_dem(X, Y)
    dt = time.perf_counter() - t0
    print(f"[mavi_vatan config.py self-test] Both 321x225 DEMs built in {dt * 1000:.1f} ms")
    print(f"  Mode 1 MV    Z=[{mv['z_terrain'].min():+.3f}, {mv['z_terrain'].max():+.3f}] BU "
          f"({mv_z_bu_to_meters(mv['z_terrain'].min()):.0f}m .. {mv_z_bu_to_meters(mv['z_terrain'].max()):.0f}m)")
    print(f"  Mode 2 Havza Z=[{hv['z_terrain'].min():+.3f}, {hv['z_terrain'].max():+.3f}] BU")
    for nm in (3.0, 6.0, 12.0):
        z = evaluate_maritime_zones(nm)
        print(f"  Maritime {nm:4.1f} NM -> x={z['x_territorial']:+.2f}, semi_enclosed: terr={z['semi_enclosed_territorial_pct']}%, high_seas={z['semi_enclosed_high_seas_pct']}%")
    # Verify Mode 2 crisis vs Görev 4 drought sustainable balance
    crisis = evaluate_water_balance(dam_pct=72, irrig_pct=48, drip_mode=False, climate_pct=70, kktc_active=True)
    sust_drought = evaluate_water_balance(dam_pct=42, irrig_pct=30, drip_mode=True, climate_pct=70, kktc_active=True)
    sust_normal = evaluate_water_balance(dam_pct=40, irrig_pct=28, drip_mode=True, climate_pct=100, kktc_active=True)
    for tag, wb in [("Drought Crisis", crisis), ("Drought Drip (Gorev 4)", sust_drought), ("Normal Drip (S4)", sust_normal)]:
        print(
            f"  {tag:22s}: Q_bor={wb['border_discharge_m3s']:5.1f} m3/s | HES={wb['hes_mw']:5.1f} MW | "
            f"Eco={wb['economic_score']:4.1f}, Env={wb['environmental_score']:4.1f}, "
            f"Pol={wb['political_score']:4.1f}, Soc={wb['sociocultural_score']:4.1f} -> {wb['diplomacy_status_tr']}"
        )
    kktc = get_kktc_pipeline_curve()
    print(f"  KKTC Pipeline: {len(kktc['points'])} pts, {len(kktc['tethers'])} seabed tethers, mid_z={kktc['points'][32][2]:+.3f} BU")
