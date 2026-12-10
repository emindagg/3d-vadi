"""
config.py — Shared Topographic, Urban-Industrial, and Atmospheric Physics Contract
for CANAK_VADI_TERSELME_SIMULASYONU (11. Sınıf Coğrafya · 5. Ünite · COĞ.11.5.5).

Pure Python + NumPy (zero bpy dependency) so Blender 5.3.1 modules, WebGL data exporter,
and standalone verification tests consume identical 3D basin relief, urban/industrial
footprints, and boundary-layer temperature-inversion physics.

Scale contract:
    Horizontal domain : 20.0 BU (X in [-10, +10]) x 14.0 BU (Y in [-7, +7])
    Horizontal scale  : 1 BU = 500 m (10 km x 7 km tectonic bowl valley)
    Vertical scale    : 1 BU = 350 m (floor ~122 m [0.35 BU], peaks ~1150-1470 m [3.3-4.2 BU],
                        sheltered +X wind saddle ~510 m [1.45 BU], block base Z = -1.6 BU)
"""

from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np


# =============================================================================
# 1. PROJECT DIRECTORIES, OUTPUT PATHS & VERIFIED TURKISH FONTS
# =============================================================================

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPTS_DIR)
BLENDER_DIR = os.path.join(PROJECT_ROOT, "blender")
RENDERS_DIR = os.path.join(PROJECT_ROOT, "renders")
ANIMATION_DIR = os.path.join(PROJECT_ROOT, "animation")
DOCS_DIR = os.path.join(PROJECT_ROOT, "documentation")
WEB_DIR = os.path.join(PROJECT_ROOT, "web")
WEB_DATA_DIR = os.path.join(WEB_DIR, "data")

BLEND_FILE_PATH = os.path.join(BLENDER_DIR, "canak_vadi_terselme.blend")
MP4_OUTPUT_PATH = os.path.join(ANIMATION_DIR, "canak_vadi_terselme.mp4")

STAGE_RENDER_PATHS: Dict[int, str] = {
    1: os.path.join(RENDERS_DIR, "stage_01_normal_day.png"),
    2: os.path.join(RENDERS_DIR, "stage_02_katabatic_cooling.png"),
    3: os.path.join(RENDERS_DIR, "stage_03_inversion_trap.png"),
    4: os.path.join(RENDERS_DIR, "stage_04_dispersion.png"),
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
    """Return the first existing Windows Unicode TTF font supporting Turkish characters."""
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_REGULAR_CANDIDATES
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


# =============================================================================
# 2. COLLECTIONS, CANONICAL OBJECTS, MATERIALS & STUDIO FRAMING
# =============================================================================

COL_TERRAIN = "COL_Terrain"
COL_URBAN_INDUSTRIAL = "COL_UrbanIndustrial"
COL_ATMOSPHERE = "COL_Atmosphere"
COL_LABELS = "COL_Labels"
COL_STUDIO = "COL_Studio"

ALL_COLLECTIONS: Tuple[str, ...] = (
    COL_TERRAIN,
    COL_URBAN_INDUSTRIAL,
    COL_ATMOSPHERE,
    COL_LABELS,
    COL_STUDIO,
)

OBJ_TERRAIN = "Terrain_Basin"
OBJ_PANEL_ROOT = "ProfileTZ_Panel_Root"
OBJ_CAM_MAIN = "Cam_Main"
OBJ_CAM_PROFILE = "Cam_ProfileTZ"
OBJ_BASIN_SMOG = "Basin_Smog_Layer"
OBJ_INVERSION_LID = "Inversion_Lid_Dome"

MAT_NAMES: Dict[str, str] = {
    "terrain": "Mat_Basin_Terrain",
    "walls": "Mat_Basin_Walls",
    "factory_concrete": "Mat_Factory_Concrete",
    "factory_roof": "Mat_Factory_Roof",
    "smokestack_red": "Mat_Smokestack_Red",
    "smokestack_white": "Mat_Smokestack_White",
    "smokestack_flue": "Mat_Smokestack_Flue",
    "industrial_steel": "Mat_Industrial_Steel",
    "road_asphalt": "Mat_Road_Asphalt",
    "urban_building_a": "Mat_Urban_Building_A",
    "urban_building_b": "Mat_Urban_Building_B",
    "urban_roof": "Mat_Urban_Roof",
    "urban_window": "Mat_Urban_Window_Emissive",
    "urban_park": "Mat_Urban_Park",
    "plume_smoke": "Mat_Plume_Smoke",
    "basin_smog": "Mat_Basin_Smog",
    "inversion_lid": "Mat_Inversion_Lid",
    "inversion_rim": "Mat_Inversion_Rim",
    "katabatic_arrow": "Mat_Katabatic_Arrow",
    "warm_lid_arrow": "Mat_WarmLid_Arrow",
    "profile_backing": "Mat_Profile_Backing",
    "profile_border": "Mat_Profile_Border",
    "profile_grid": "Mat_Profile_Grid",
    "profile_text": "Mat_Profile_Text",
    "profile_basin_fill": "Mat_Profile_BasinFill",
    "profile_cold_pool": "Mat_Profile_ColdPool",
    "profile_inv_band": "Mat_Profile_InvBand",
    "profile_curve": "Mat_Profile_Curve",
    "label_plate": "Mat_Label_Plate",
    "label_text": "Mat_Label_Text",
    "label_leader": "Mat_Label_Leader",
    "label_anchor": "Mat_Label_Anchor",
}

CAM_MAIN_CONFIG = {
    "location": (34.0, -60.0, 46.5),
    "target": (2.4, 1.2, 1.9),
    "lens_mm": 70.0,
    "clip_start": 0.1,
    "clip_end": 220.0,
}

PANEL_DEFAULT_TRANSFORM = {
    "location": (11.2, 9.8, 7.6),
    "rot_z_deg": 27.5,
    "rot_z_rad": math.radians(27.5),
    "width": 7.8,
    "height": 5.0,
}

RENDER_ENGINE = "BLENDER_EEVEE"
RENDER_RES_X = 1920
RENDER_RES_Y = 1080


# =============================================================================
# 3. COORDINATE BOUNDS, SCALE & MESH TOPOLOGY CONTRACT
# =============================================================================

DOMAIN_LENGTH_X = 20.0
DOMAIN_WIDTH_Y = 14.0
X_MIN = -10.0
X_MAX = 10.0
Y_MIN = -7.0
Y_MAX = 7.0
BLOCK_BASE_Z = -1.6

METERS_PER_BU_XY = 500.0  # 20 BU x 14 BU = 10 km x 7 km tectonic bowl valley
METERS_PER_BU_Z = 350.0   # 1 BU vertical = 350 m elevation

BASIN_FLOOR_Z = 0.35                         # ~122.5 m elevation
BASIN_FLOOR_M = BASIN_FLOOR_Z * METERS_PER_BU_Z  # 122.5 m
RIM_PEAK_TARGET_M = 1450.0
SADDLE_TARGET_Z = 1.45                       # ~507.5 m sheltered +X wind pass

# Basin floor elliptical core semi-axes (flat urban/industrial basin interior ~7.8 x 5.0 BU)
BASIN_SEMI_X = 4.05
BASIN_SEMI_Y = 2.65

# High-resolution Blender grid: 320 x 224 quads -> 321 x 225 = 72,225 top vertices
GRID_QUADS_X = 320
GRID_QUADS_Y = 224
GRID_NX = GRID_QUADS_X + 1  # 321
GRID_NY = GRID_QUADS_Y + 1  # 225


def bu_to_meters_z(z_bu: np.ndarray | float) -> np.ndarray | float:
    """Convert Blender vertical BU coordinate to elevation in meters."""
    return np.asarray(z_bu) * METERS_PER_BU_Z if np.ndim(z_bu) > 0 else float(z_bu) * METERS_PER_BU_Z


def meters_to_bu_z(z_m: np.ndarray | float) -> np.ndarray | float:
    """Convert elevation in meters to Blender vertical BU coordinate."""
    return np.asarray(z_m) / METERS_PER_BU_Z if np.ndim(z_m) > 0 else float(z_m) / METERS_PER_BU_Z


def make_basin_grid_xy(nx: int = GRID_NX, ny: int = GRID_NY) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return uniform (xs[nx], ys[ny], X[ny, nx], Y[ny, nx]) across X in [-10, 10], Y in [-7, 7]."""
    xs = np.linspace(X_MIN, X_MAX, nx, dtype=np.float64)
    ys = np.linspace(Y_MIN, Y_MAX, ny, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    return xs, ys, X, Y


# =============================================================================
# 4. TIMELINE, 4 DIURNAL-INVERSION STAGES & SMOOTH S-CURVE HELPERS
# =============================================================================

FPS = 24
FRAME_START = 1
FRAME_END = 240
NUM_STEPS = 33
STEP_U_VALUES: Tuple[float, ...] = tuple(k / float(NUM_STEPS - 1) for k in range(NUM_STEPS))

# Canonical stage anchors aligned exactly to 1/32 step grid (0, 11, 21, 32)
STAGE_U: Dict[int, float] = {
    1: 0.0,            # 13:00 Normal Gündüz
    2: 11.0 / 32.0,    # 20:30 Akşam Soğuması & Katabatik Akış (~0.34375)
    3: 21.0 / 32.0,    # 06:30 Şiddetli Sıcaklık Terselmesi Kapanı (~0.65625)
    4: 1.0,            # 11:30 Rüzgâr & Güneşle Çözülme / Dağılma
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

STAGE_METADATA = [
    {
        "id": 1,
        "u": round(STAGE_U[1], 6),
        "clock": "13:00",
        "short": "1. Normal Gündüz",
        "title": "Normal Gündüz — Dikey Karışım ve Yükselen Gazlar",
        "summary": "Güneş yer yüzeyini ısıtır; hava yükseldikçe normal oranda (-6,5 °C/km) soğur. Baca gazları serbestçe yükselip dağ sırtlarını aşarak dağılır.",
    },
    {
        "id": 2,
        "u": round(STAGE_U[2], 6),
        "clock": "20:30",
        "short": "2. Katabatik Soğuma",
        "title": "Akşam Soğuması — Katabatik Akış ve Terselme Başlangıcı",
        "summary": "Açık gökyüzünde ışıma kaybıyla soğuyan yoğun dağ yamacı havası (katabatik rüzgâr) çanak tabanına çöker; baca dumanı alçalarak yatay yayılmaya başlar.",
    },
    {
        "id": 3,
        "u": round(STAGE_U[3], 6),
        "clock": "06:30",
        "short": "3. Terselme Kapanı",
        "title": "Şiddetli Sıcaklık Terselmesi — Görünmez Kapak ve Smog",
        "summary": "Çanak tabanında biriken soğuk hava (-2,5 °C) üzerine ~580 m yükseklikte sıcak hava tabakası (+7,8 °C) kapan oluşturur. Sanayi dumanı kente hapsolur.",
    },
    {
        "id": 4,
        "u": round(STAGE_U[4], 6),
        "clock": "11:30",
        "short": "4. Rüzgârla Dağılma",
        "title": "Güneşlenme ve Rüzgârla Çözülme — Hava Kalitesi İyileşmesi",
        "summary": "Güneşin zemini ısıtması ve kuvvetlenen vadi rüzgârı (26 km/sa) terselme kapağını parçalar; kirli hava doğu geçidinden dışarı sürüklenerek temizlenir.",
    },
]


def smootherstep_scalar(edge0: float, edge1: float, x: float) -> float:
    """Quintic C2 smoothstep for scalar values."""
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smootherstep(edge0: float, edge1: float, x: np.ndarray | float) -> np.ndarray | float:
    """Vectorized quintic C2 smoothstep."""
    t = np.clip((np.asarray(x, dtype=np.float64) - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def u_at_frame(frame: float) -> float:
    """Map animation frame [1..240] to cycle parameter u in [0.0, 1.0]."""
    f = float(frame)
    if f <= 42.0:
        return STAGE_U[1]
    if f < 66.0:
        return STAGE_U[1] + (STAGE_U[2] - STAGE_U[1]) * smootherstep_scalar(42.0, 66.0, f)
    if f <= 107.0:
        return STAGE_U[2]
    if f < 131.0:
        return STAGE_U[2] + (STAGE_U[3] - STAGE_U[2]) * smootherstep_scalar(107.0, 131.0, f)
    if f <= 172.0:
        return STAGE_U[3]
    if f < 196.0:
        return STAGE_U[3] + (STAGE_U[4] - STAGE_U[3]) * smootherstep_scalar(172.0, 196.0, f)
    return STAGE_U[4]


def get_timeline_sample_frames() -> List[int]:
    """Return 77 keyframe indices covering all hold plateaus & every transition frame."""
    frames = {FRAME_START, 42, 66, 107, 131, 172, 196, FRAME_END}
    frames.update(range(43, 66))
    frames.update(range(108, 131))
    frames.update(range(173, 196))
    return sorted(frames)


# =============================================================================
# 5. COLOR PALETTE (HEX + LINEAR RGBA)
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
    "snow_peak": "#EEF2F6",
    "alpine_rock": "#6C6760",
    "alpine_rock_dark": "#47433E",
    "conifer_forest": "#3B5232",
    "foothill_meadow": "#6F834F",
    "scree_gravel": "#978A76",
    "basin_floor": "#8B8A76",
    "urban_asphalt": "#4E535B",
    "urban_park": "#5B7D48",
    "bedrock_wall": "#48433D",
    "alluvium_wall": "#B09670",
    "factory_concrete": "#9DA2A8",
    "factory_roof": "#5C6670",
    "stack_red": "#C93326",
    "stack_white": "#E9ECEF",
    "city_warm_a": "#C8BFB3",
    "city_warm_b": "#ABA59C",
    "window_glow": "#FFB44C",
    "plume_smoke": "#9D968B",
    "smog_amber": "#B5854B",
    "inversion_lid": "#F59E2D",
    "katabatic_blue": "#38BDF8",
    "warm_wind_orange": "#FB923C",
    "aqi_good": "#2E9E5B",
    "aqi_moderate": "#C9A227",
    "aqi_sensitive": "#DF7A20",
    "aqi_unhealthy": "#CC3B2B",
    "aqi_very_unhealthy": "#8A2B6F",
    "label_plate": "#16202A",
    "label_text": "#F8FAFC",
    "label_leader": "#CBD5E1",
    "label_anchor": "#F59E2D",
}

COLORS_LINEAR: Dict[str, Tuple[float, float, float, float]] = {
    k: hex_to_linear_rgba(v) for k, v in COLORS_HEX.items()
}


# =============================================================================
# 6. PHOTOREALISTIC TECTONIC BOWL VALLEY DEM ENGINE (PURE NUMPY)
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
    x: np.ndarray, y: np.ndarray, octaves: int = 4, lacunarity: float = 2.06, gain: float = 0.50, seed: int = 19
) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for o in range(octaves):
        val += amp * (2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 37) - 1.0)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


def _ridged_multifractal_2d(
    x: np.ndarray, y: np.ndarray, octaves: int = 5, lacunarity: float = 2.12, gain: float = 0.52, seed: int = 131
) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    weight = np.ones_like(x, dtype=np.float64)
    norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * _value_noise_2d(x * freq, y * freq, seed + o * 53) - 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.65, 0.16, 1.0)
        val += amp * n
        norm += amp
        freq *= lacunarity
        amp *= gain
    return val / norm


def _seg_dist_2d(
    X: np.ndarray, Y: np.ndarray, x0: float, y0: float, x1: float, y1: float
) -> Tuple[np.ndarray, np.ndarray]:
    vx = x1 - x0
    vy = y1 - y0
    l2 = max(vx * vx + vy * vy, 1e-10)
    t = np.clip(((X - x0) * vx + (Y - y0) * vy) / l2, 0.0, 1.0)
    return np.hypot(X - (x0 + t * vx), Y - (y0 + t * vy)), t


def _soft_ramp(x: np.ndarray, fillet: float) -> np.ndarray:
    xp = np.maximum(x, 0.0)
    return (xp * xp) / (xp + fillet)


# 8 Radial alpine drainage valleys / katabatic gullies around the 360° mountain rim
# Each entry: (angle_deg, r_inner, r_outer, depth, half_width, [(fork_t, d_angle_deg, f_depth, f_w), ...])
_RADIAL_GULLIES = (
    (112.0, 1.02, 2.55, 0.62, 0.92, [(0.45, +22.0, 0.30, 0.52), (0.62, -19.0, 0.25, 0.45)]),
    (74.0,  1.02, 2.55, 0.64, 0.95, [(0.42, -21.0, 0.30, 0.52), (0.65, +20.0, 0.26, 0.46)]),
    (38.0,  1.04, 2.45, 0.52, 0.85, [(0.48, +18.0, 0.24, 0.46)]),
    (152.0, 1.04, 2.50, 0.60, 0.92, [(0.42, -22.0, 0.28, 0.50), (0.64, +18.0, 0.24, 0.44)]),
    (194.0, 1.05, 2.45, 0.56, 0.88, [(0.46, +21.0, 0.26, 0.48)]),
    (234.0, 1.04, 2.50, 0.54, 0.86, [(0.44, -20.0, 0.25, 0.46), (0.66, +18.0, 0.22, 0.42)]),
    (276.0, 1.04, 2.50, 0.48, 0.82, [(0.48, +20.0, 0.22, 0.44)]),
    (322.0, 1.05, 2.40, 0.42, 0.78, [(0.50, -18.0, 0.20, 0.40)]),
)


_BASIN_DEM_CACHE: Dict[Tuple, Dict[str, np.ndarray]] = {}


def evaluate_basin_dem(X: np.ndarray, Y: np.ndarray) -> Dict[str, np.ndarray]:
    """Evaluate photorealistic tectonic bowl valley DEM and biome/geology masks at (X, Y).

    Returns dict:
        z_terrain        : Surface elevation in BU (floor ~0.35 BU, rim ~3.2-4.2 BU, +X saddle ~1.45 BU)
        z_bedrock        : Stratigraphic bedrock elevation in BU (strictly < z_terrain, > BLOCK_BASE_Z + 0.3)
        rock_slope_mask  : [0, 1] Steep alpine cliff faces, gully rock walls, high rocky ridges
        snow_mask        : [0, 1] Winter alpine snow cover above ~1150 m (Z > 3.15 BU)
        forest_mask      : [0, 1] Subalpine & foothill conifer forest belt
        urban_floor_mask : [0, 1] Flat alluvial basin floor / urban & industrial basin plain
        gully_mask       : [0, 1] Radial mountain drainage canyons (katabatic wind conduits)
        scree_mask       : [0, 1] Talus & alluvial fan gravel aprons along mountain-floor toe
        basin_depth_mask : [0, 1] Bowl confinement factor (1.0 on floor, 0.0 on/above ridges)
    """
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)

    cache_key: Optional[Tuple] = None
    if X.size >= 2000:
        cache_key = (
            X.shape,
            round(float(X.flat[0]), 6),
            round(float(X.flat[-1]), 6),
            round(float(Y.flat[0]), 6),
            round(float(Y.flat[-1]), 6),
        )
        cached = _BASIN_DEM_CACHE.get(cache_key)
        if cached is not None:
            return cached

    # 1. Domain-warped elliptical bowl radial coordinate r_bowl
    # Zero warp strictly inside the flat urban/industrial core so building pads stay perfectly flat!
    r_raw = np.hypot(X / BASIN_SEMI_X, Y / BASIN_SEMI_Y)
    warp_env = smootherstep(0.82, 1.32, r_raw)
    wx = 0.55 * warp_env * _fbm_2d(X * 0.22 + 2.1, Y * 0.22 - 1.4, octaves=3, seed=29)
    wy = 0.45 * warp_env * _fbm_2d(X * 0.22 - 3.7, Y * 0.22 + 2.8, octaves=3, seed=61)
    Xw = X + wx
    Yw = Y + wy

    r_bowl = np.hypot(Xw / BASIN_SEMI_X, Yw / BASIN_SEMI_Y)
    theta = np.arctan2(Yw / BASIN_SEMI_Y, Xw / BASIN_SEMI_X)  # [-pi, +pi], 0 = +X east pass

    # 2. Azimuthal mountain rim height:
    #    - Towering alpine massif on North (+Y) & West (-X) backdrop: 3.6 - 4.15 BU (1260 - 1450 m)
    #    - Strong South-West ridge: 3.1 - 3.5 BU
    #    - Slightly lower South-East foreground shoulder (2.35 - 2.75 BU, still >> 1.66 BU lid!) for unobstructed 3/4 Cam_Main sightline
    #    - Sheltered U-shaped +X wind pass / saddle centered at theta = 0° (Z ~ 1.45 BU = ~508 m!)
    sin_t = np.sin(theta)
    cos_t = np.cos(theta)
    rim_target = (
        3.22
        + 0.48 * sin_t               # taller North (+Y) alpine wall (~3.70 BU), slightly gentler South (-Y) (~2.74 BU)
        - 0.24 * cos_t               # taller West (-X) massif (~3.46 BU), slightly lower East (+X)
        + 0.16 * np.cos(2.0 * theta - 0.6)
    )

    # Sheltered +X wind pass / saddle centered at angle = 0 (east rim, Y ~ 0)
    # Angular half-width ~20 deg; drops eastern ridge smoothly down to ~1.46 BU (~510 m)
    ang_pass = np.arctan2(np.sin(theta), np.cos(theta))
    saddle_mask = np.exp(-((ang_pass / 0.34) ** 2)) * smootherstep(0.95, 1.35, r_bowl)
    # Effective ridge amplitude above BASIN_FLOOR_Z
    ridge_amp = np.maximum(rim_target - BASIN_FLOOR_Z, 1.0)
    saddle_target_amp = (SADDLE_TARGET_Z + 0.14) - BASIN_FLOOR_Z  # crest reaches ~1.46 BU (~510 m)
    ridge_amp = ridge_amp * (1.0 - saddle_mask) + saddle_target_amp * saddle_mask

    # 3. Concave alluvial apron -> steep alpine walls -> broad alpine massif shoulder
    d_rim = _soft_ramp(r_bowl - 0.88, fillet=0.22)
    # Steepness around bowl margin: reaches ~92% of ridge height cleanly inside block bounds
    slope_profile = np.tanh(1.68 * d_rim)
    wall_base = ridge_amp * slope_profile

    # 4. Multi-octave domain-warped alpine peaks & craggy mountain ridges
    qx = _fbm_2d(X * 0.25 + 1.1, Y * 0.25 - 0.9, octaves=3, seed=41)
    qy = _fbm_2d(X * 0.25 - 3.3, Y * 0.25 + 2.2, octaves=3, seed=83)
    ridged = _ridged_multifractal_2d(
        (X + 1.25 * qx) * 0.30, (Y + 1.25 * qy) * 0.30, octaves=5, seed=131
    )
    hills = _fbm_2d((X + 0.85 * qx) * 0.22, (Y + 0.85 * qy) * 0.22, octaves=4, seed=97)
    micro_rock = _fbm_2d(X * 1.65, Y * 1.65, octaves=3, seed=223)

    # Suppress wild peaks inside the sheltered +X saddle so the wind pass stays cleanly legible
    mtn_mask = smootherstep(0.32, 1.45, wall_base) * (1.0 - 0.72 * saddle_mask)
    alpine_peaks = mtn_mask * (0.88 * (ridged - 0.32) + 0.36 * hills)

    # 5. Radial dendritic mountain gullies (carving katabatic cold-air drainage conduits!)
    gully_carve = np.zeros_like(X, dtype=np.float64)
    gully_mask_raw = np.zeros_like(X, dtype=np.float64)
    for ang_deg, r_in, r_out, depth, hw, forks in _RADIAL_GULLIES:
        ang = math.radians(ang_deg)
        x0 = BASIN_SEMI_X * r_in * math.cos(ang)
        y0 = BASIN_SEMI_Y * r_in * math.sin(ang)
        x1 = BASIN_SEMI_X * r_out * math.cos(ang)
        y1 = BASIN_SEMI_Y * r_out * math.sin(ang)
        dg, tg = _seg_dist_2d(Xw, Yw, x0, y0, x1, y1)
        lon_env = np.power(np.sin(math.pi * np.clip(tg, 0.0, 1.0)), 0.52)
        w_loc = hw * (1.08 - 0.36 * tg)
        prof = np.clip(1.0 - dg / w_loc, 0.0, 1.0)
        gully_carve = np.maximum(gully_carve, depth * lon_env * np.power(prof, 1.55))
        gully_mask_raw = np.maximum(gully_mask_raw, lon_env * np.power(prof, 1.25))

        for ft, d_ang_deg, fd, fw in forks:
            fx0 = x0 + ft * (x1 - x0)
            fy0 = y0 + ft * (y1 - y0)
            fang = math.radians(ang_deg + d_ang_deg)
            fx1 = fx0 + 3.4 * math.cos(fang)
            fy1 = fy0 + 2.6 * math.sin(fang)
            df, tf = _seg_dist_2d(Xw, Yw, fx0, fy0, fx1, fy1)
            f_env = np.power(np.clip(tf / 0.16, 0.0, 1.0), 0.7) * (1.0 - 0.35 * tf * tf)
            uf = np.clip(1.0 - df / (fw * (1.05 - 0.30 * tf)), 0.0, 1.0)
            gully_carve = np.maximum(gully_carve, fd * f_env * np.power(uf, 1.55))
            gully_mask_raw = np.maximum(gully_mask_raw, 0.85 * f_env * np.power(uf, 1.25))

    gully_env = smootherstep(0.28, 1.10, wall_base) * (1.0 - 0.85 * saddle_mask)
    gully_total = gully_env * gully_carve
    gully_mask = np.clip(gully_env * gully_mask_raw, 0.0, 1.0)

    # 6. Fine rock strata ledges & subtle basin-floor micro-undulation (zero inside urban/industrial pad!)
    rock_detail = (
        0.055 * smootherstep(0.35, 1.20, wall_base) * micro_rock
        + 0.022 * smootherstep(0.55, 1.60, wall_base) * np.sin(8.5 * wall_base + 1.5 * hills)
    )
    # Keep urban/industrial pad (X in [-3.1, +3.7], Y in [-2.0, +2.0]) strictly flat at BASIN_FLOOR_Z!
    pad_dist = np.maximum(np.abs(X - 0.3) - 3.35, np.abs(Y) - 1.95)
    pad_free = smootherstep(0.0, 0.65, pad_dist)
    floor_undul = 0.018 * (1.0 - smootherstep(0.85, 1.15, r_bowl)) * pad_free * hills

    wall_total = np.maximum(wall_base + alpine_peaks - gully_total + rock_detail, 0.0)
    wall_total = wall_total * smootherstep(0.005, 0.10, wall_base)

    z_terrain = BASIN_FLOOR_Z + wall_total + floor_undul
    # Gently clamp highest alpine crests to <= 4.25 BU (~1485 m) so studio framing stays balanced
    z_terrain = np.where(z_terrain > 3.95, 3.95 + 0.30 * np.tanh((z_terrain - 3.95) / 0.30), z_terrain)

    # 7. Stratigraphic Bedrock Horizon Z_bedrock(X, Y):
    #    Deep ~0.58 BU (~200 m) alluvial/lacustrine sedimentary fill inside the tectonic bowl,
    #    pinching out smoothly against exposed alpine bedrock mountain slopes!
    alluv_zone = 1.0 - smootherstep(0.12, 1.25, wall_base)
    z_bedrock = z_terrain - (0.04 + 0.56 * alluv_zone)
    z_bedrock = np.minimum(z_bedrock, z_terrain - 0.03)
    z_bedrock = np.maximum(z_bedrock, BLOCK_BASE_Z + 0.32)

    # 8. Photorealistic Biome & Geological Masks
    # Approximate local slope magnitude analytically from radial steepness + ridge cragginess
    radial_steep = smootherstep(0.18, 1.15, wall_base) * (1.0 - smootherstep(2.45, 3.60, wall_base))
    crag_rock = smootherstep(0.50, 0.84, ridged) * smootherstep(0.50, 1.80, wall_base)
    rock_slope_mask = np.clip(
        np.maximum.reduce([
            0.78 * radial_steep * (0.65 + 0.35 * np.abs(micro_rock)),
            0.90 * gully_mask,
            0.85 * crag_rock,
        ]),
        0.0,
        1.0,
    )

    # Winter snow-line above ~1100 m (Z ~ 3.10 BU), creeping slightly lower on north-facing shady ridges
    snow_line_z = 3.12 - 0.18 * np.maximum(sin_t, 0.0) + 0.16 * hills - 0.12 * ridged
    snow_raw = smootherstep(snow_line_z - 0.25, snow_line_z + 0.35, z_terrain)
    # Dark bare cliffs poke slightly through thin snow on sheerest rock ribs
    snow_mask = np.clip(snow_raw * (1.0 - 0.32 * crag_rock), 0.0, 1.0)

    # Scree / alluvial fan gravel apron around mountain-floor transition
    scree_mask = np.clip(
        smootherstep(0.84, 1.04, r_bowl) * (1.0 - smootherstep(1.16, 1.50, r_bowl)) * (0.7 + 0.3 * np.abs(hills)),
        0.0,
        1.0,
    )

    # Flat alluvial basin floor / urban plain
    urban_floor_mask = np.clip(1.0 - smootherstep(0.88, 1.08, r_bowl), 0.0, 1.0)

    # Dark subalpine conifer forest belt on lower-to-mid mountain slopes (between floor apron & tree line ~1100 m)
    forest_band = smootherstep(0.52, 1.05, z_terrain) * (1.0 - smootherstep(2.65, 3.25, z_terrain))
    forest_mask = np.clip(
        forest_band * (1.0 - 0.58 * rock_slope_mask) * (1.0 - 0.85 * snow_mask) * (1.0 - urban_floor_mask),
        0.0,
        1.0,
    )

    # Basin confinement depth (1.0 on floor, decays smoothly above inversion cap height 1.75 BU)
    basin_depth_mask = np.clip(1.0 - smootherstep(0.42, 1.85, z_terrain), 0.0, 1.0)

    out = {
        "z_terrain": z_terrain,
        "z_bedrock": z_bedrock,
        "rock_slope_mask": rock_slope_mask,
        "snow_mask": snow_mask,
        "forest_mask": forest_mask,
        "urban_floor_mask": urban_floor_mask,
        "gully_mask": gully_mask,
        "scree_mask": scree_mask,
        "basin_depth_mask": basin_depth_mask,
    }
    if cache_key is not None:
        if len(_BASIN_DEM_CACHE) >= 6:
            _BASIN_DEM_CACHE.clear()
        _BASIN_DEM_CACHE[cache_key] = out
    return out


def terrain_height_at(x: float, y: float) -> float:
    """Exact scalar terrain elevation Z (BU) at world coordinate (x, y)."""
    res = evaluate_basin_dem(np.array([float(x)]), np.array([float(y)]))
    return float(res["z_terrain"][0])


# =============================================================================
# 7. DETERMINISTIC INDUSTRIAL ZONE, URBAN CITY & KATABATIC WIND TRAJECTORIES
# =============================================================================

INDUSTRIAL_BOUNDS = {"x_min": -2.85, "x_max": -0.40, "y_min": -1.25, "y_max": +1.25}
PARK_BELT_BOUNDS = {"x_min": -0.40, "x_max": +0.20, "y_min": -1.65, "y_max": +1.65}
URBAN_BOUNDS = {"x_min": +0.20, "x_max": +3.45, "y_min": -1.75, "y_max": +1.75}


def get_industrial_layout() -> Dict[str, List[Dict[str, float]]]:
    """Return exact grounded coordinates for smokestacks, cooling towers, factory halls, and silos."""
    stacks_raw = [
        # (id, x, y, height, r_base, r_top)
        (0, -2.18, +0.62, 0.58, 0.075, 0.042),
        (1, -1.58, +0.24, 0.52, 0.068, 0.038),
        (2, -2.22, -0.34, 0.55, 0.072, 0.040),
        (3, -1.16, -0.58, 0.48, 0.064, 0.036),
    ]
    smokestacks = []
    for sid, sx, sy, h, rb, rt in stacks_raw:
        zg = terrain_height_at(sx, sy)
        smokestacks.append({
            "id": sid,
            "x": sx,
            "y": sy,
            "z": round(zg, 4),
            "z_top": round(zg + h, 4),
            "height": h,
            "r_base": rb,
            "r_top": rt,
        })

    cooling_raw = [
        (0, -2.58, +0.16, 0.42, 0.17, 0.108, 0.132),
        (1, -2.52, -0.78, 0.38, 0.15, 0.096, 0.118),
    ]
    cooling_towers = []
    for cid, cx, cy, h, rb, rw, rt in cooling_raw:
        zg = terrain_height_at(cx, cy)
        cooling_towers.append({
            "id": cid,
            "x": cx,
            "y": cy,
            "z": round(zg, 4),
            "height": h,
            "r_base": rb,
            "r_waist": rw,
            "r_top": rt,
        })

    halls_raw = [
        # (x, y, w, d, h, sawtooth_bays)
        (-1.82, +0.74, 0.82, 0.44, 0.18, 4),
        (-1.05, +0.72, 0.58, 0.40, 0.16, 3),
        (-1.72, -0.14, 0.74, 0.38, 0.17, 3),
        (-0.96, +0.16, 0.52, 0.34, 0.15, 2),
        (-1.82, -0.82, 0.76, 0.42, 0.17, 4),
        (-0.92, -0.86, 0.56, 0.38, 0.15, 3),
    ]
    factory_halls = []
    for idx, (hx, hy, hw, hd, hh, bays) in enumerate(halls_raw):
        zg = terrain_height_at(hx, hy)
        factory_halls.append({
            "id": idx,
            "x": hx,
            "y": hy,
            "z": round(zg, 4),
            "w": hw,
            "d": hd,
            "h": hh,
            "bays": bays,
        })

    silos_raw = [
        (-1.26, +0.52, 0.085, 0.24),
        (-1.08, +0.52, 0.085, 0.24),
        (-1.42, -0.58, 0.090, 0.26),
        (-1.42, -0.80, 0.080, 0.22),
    ]
    silos = []
    for idx, (sx, sy, sr, sh) in enumerate(silos_raw):
        zg = terrain_height_at(sx, sy)
        silos.append({"id": idx, "x": sx, "y": sy, "z": round(zg, 4), "radius": sr, "height": sh})

    return {
        "smokestacks": smokestacks,
        "cooling_towers": cooling_towers,
        "factory_halls": factory_halls,
        "silos": silos,
    }


def get_urban_layout() -> Dict[str, List[Dict[str, float]]]:
    """Return deterministic grounded residential/civic blocks, road segments, and park trees."""
    rng = np.random.default_rng(202605)

    # Clean road network on the flat basin floor
    roads = [
        # Main east-west boulevard connecting industrial zone -> park -> city center -> east edge
        {"name": "main_avenue", "x": 0.35, "y": 0.00, "w": 6.60, "d": 0.20, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        # Cross streets in urban zone
        {"name": "ave_west", "x": 0.55, "y": 0.00, "w": 0.14, "d": 3.15, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        {"name": "ave_mid", "x": 1.65, "y": 0.00, "w": 0.15, "d": 3.25, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        {"name": "ave_east", "x": 2.75, "y": 0.00, "w": 0.13, "d": 2.75, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        # North & south neighborhood collectors
        {"name": "street_north", "x": 1.75, "y": +0.88, "w": 2.85, "d": 0.12, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        {"name": "street_south", "x": 1.75, "y": -0.88, "w": 2.85, "d": 0.12, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
        # Industrial service road
        {"name": "ind_road", "x": -1.42, "y": 0.00, "w": 0.13, "d": 2.25, "z": round(BASIN_FLOOR_Z + 0.006, 4)},
    ]

    # Deterministic mid-rise urban blocks placed cleanly inside city block quadrants (zero road overlap!)
    # Cell centers arranged across X columns and Y rows avoiding main_avenue (|Y| < 0.18) and cross-streets
    x_cols = [0.28, 0.85, 1.24, 1.98, 2.38, 3.04]
    y_rows = [-1.42, -1.16, -0.56, -0.32, +0.32, +0.56, +1.16, +1.42]

    buildings: List[Dict[str, float]] = []
    bid = 0
    for ix, bx0 in enumerate(x_cols):
        for iy, by0 in enumerate(y_rows):
            # Clip cleanly inside elliptical basin floor margin
            r_ell = math.hypot((bx0 - 0.15) / (BASIN_SEMI_X * 0.86), by0 / (BASIN_SEMI_Y * 0.74))
            if r_ell > 1.0:
                continue
            # Leave a tiny civic plaza right at city center
            if abs(bx0 - 1.24) < 0.15 and abs(by0 - 0.32) < 0.15:
                continue

            jx = float(rng.uniform(-0.05, 0.05))
            jy = float(rng.uniform(-0.04, 0.04))
            bx = round(bx0 + jx, 4)
            by = round(by0 + jy, 4)
            zg = terrain_height_at(bx, by)

            # Taller mid-rise blocks near city center (1.5, 0.0), lower residential toward foothills
            dist_core = math.hypot(bx - 1.55, by)
            core_fac = max(0.0, 1.0 - dist_core / 2.45)
            h = round(float(0.11 + 0.19 * core_fac + rng.uniform(0.0, 0.07)), 4)
            w = round(float(rng.uniform(0.17, 0.27)), 4)
            d = round(float(rng.uniform(0.14, 0.21)), 4)
            rot_z = round(float(rng.uniform(-0.06, 0.06)), 4)
            style = int((ix + iy) % 2)
            lit_ratio = round(float(rng.uniform(0.55, 1.0)), 3)

            buildings.append({
                "id": bid,
                "x": bx,
                "y": by,
                "z": round(zg, 4),
                "w": w,
                "d": d,
                "h": h,
                "rot_z": rot_z,
                "style": style,
                "lit_ratio": lit_ratio,
            })
            bid += 1

    # Green buffer park strip trees between industrial zone & residential city (X in [-0.36, +0.12])
    trees: List[Dict[str, float]] = []
    for tid in range(28):
        tx = round(float(rng.uniform(-0.34, +0.12)), 4)
        ty = round(float(rng.uniform(-1.45, +1.45)), 4)
        if abs(ty) < 0.16:  # clear of main avenue
            continue
        zg = terrain_height_at(tx, ty)
        trees.append({
            "id": tid,
            "x": tx,
            "y": ty,
            "z": round(zg, 4),
            "scale": round(float(rng.uniform(0.075, 0.125)), 4),
        })

    return {"roads": roads, "buildings": buildings, "trees": trees}


def get_katabatic_paths(n_samples: int = 18) -> List[Dict[str, object]]:
    """Return 8 downslope katabatic cold-air drainage paths flowing down the 8 radial mountain gullies."""
    paths: List[Dict[str, object]] = []
    for pid, (ang_deg, r_in, r_out, _, _, _) in enumerate(_RADIAL_GULLIES):
        ang = math.radians(ang_deg)
        # Flow moves DOWNSLOPE from upper gully (r ~ 1.90) down into basin cold pool (r ~ 0.92)
        rs = np.linspace(1.92, 0.92, n_samples, dtype=np.float64)
        xs = BASIN_SEMI_X * rs * math.cos(ang)
        ys = BASIN_SEMI_Y * rs * math.sin(ang)
        xs = np.clip(xs, X_MIN + 0.4, X_MAX - 0.4)
        ys = np.clip(ys, Y_MIN + 0.4, Y_MAX - 0.4)
        dem = evaluate_basin_dem(xs, ys)
        zs = dem["z_terrain"] + 0.24  # floating cleanly above gully terrain
        pts = [[round(float(xs[i]), 4), round(float(ys[i]), 4), round(float(zs[i]), 4)] for i in range(n_samples)]
        paths.append({
            "id": pid,
            "angle_deg": ang_deg,
            "points": pts,
        })
    return paths


# =============================================================================
# 8. METEOROLOGICAL, TEMPERATURE-INVERSION & AIR-QUALITY PHYSICS
# =============================================================================

def _piecewise_smooth_stage(u: float, vals: Tuple[float, float, float, float]) -> float:
    """Smooth C2 monotonic interpolation across the 4 canonical stage anchor values."""
    u = max(0.0, min(1.0, float(u)))
    u1, u2, u3, u4 = STAGE_U[1], STAGE_U[2], STAGE_U[3], STAGE_U[4]
    v1, v2, v3, v4 = vals
    if u <= u2:
        return v1 + (v2 - v1) * smootherstep_scalar(u1, u2, u)
    if u <= u3:
        return v2 + (v3 - v2) * smootherstep_scalar(u2, u3, u)
    return v3 + (v4 - v3) * smootherstep_scalar(u3, u4, u)


def pm25_to_aqi(pm25: float) -> Tuple[int, str, str]:
    """Convert PM2.5 (µg/m³) to Turkish Air Quality Index (HKİ / AQI), category label, and hex color.

    Calibrated monotonically to match standard health bands and exact COĞ.11.5.5 anchor targets:
        PM2.5=11 -> AQI ~38 (İyi) | PM2.5=48 -> AQI ~124 (Hassas) |
        PM2.5=172 -> AQI ~272 (Çok Sağlıksız) | PM2.5=18 -> AQI ~54 (Orta)
    """
    c = max(0.0, float(pm25))
    # Piecewise linear breakpoints: (c_lo, c_hi, aqi_lo, aqi_hi, label_tr, hex_color)
    bands = (
        (0.0,   14.5,   0,  50,  "İyi",            COLORS_HEX["aqi_good"]),
        (14.5,  36.0,  51, 100,  "Orta",           COLORS_HEX["aqi_moderate"]),
        (36.0,  62.0, 101, 150,  "Hassas",         COLORS_HEX["aqi_sensitive"]),
        (62.0, 120.0, 151, 200,  "Sağlıksız",      COLORS_HEX["aqi_unhealthy"]),
        (120.0, 200.0, 201, 300, "Çok Sağlıksız",  COLORS_HEX["aqi_very_unhealthy"]),
        (200.0, 350.0, 301, 500, "Tehlikeli",      "#6B1628"),
    )
    for c_lo, c_hi, a_lo, a_hi, label, hx in bands:
        if c <= c_hi:
            t = (c - c_lo) / max(c_hi - c_lo, 1e-6)
            return int(round(a_lo + t * (a_hi - a_lo))), label, hx
    return 500, "Tehlikeli", "#6B1628"


def evaluate_atmosphere(
    u: float,
    wind_kmh: Optional[float] = None,
    filter_pct: float = 0.0,
) -> Dict[str, object]:
    """Evaluate coupled meteorological, inversion-lid, and air-quality state at (u, wind_kmh, filter_pct).

    Canonical stage behavior (at default wind, filter_pct=0):
        S1 (u=0.00000, 13:00): floor +18.0°C, 580m +15.0°C, wind 14 km/sa, inv 0.00, PM2.5 ~11, AQI ~38 (İyi)
        S2 (u=0.34375, 20:30): floor +4.5°C,  520m +8.2°C,  wind  4 km/sa, inv 0.58, PM2.5 ~48, AQI ~124 (Hassas)
        S3 (u=0.65625, 06:30): floor -2.5°C,  580m +7.8°C,  wind 1.5 km/sa, inv 1.00, PM2.5 ~172, AQI ~272 (Çok Sağlıksız)
        S4 (u=1.00000, 11:30): floor +14.5°C, 580m +11.5°C, wind 26 km/sa, inv 0.05, PM2.5 ~18, AQI ~54 (Orta)
    """
    u = max(0.0, min(1.0, float(u)))
    filt = max(0.0, min(85.0, float(filter_pct)))

    wind_default = _piecewise_smooth_stage(u, (14.0, 4.0, 1.5, 26.0))
    wind_eff = wind_default if wind_kmh is None else max(0.0, min(35.0, float(wind_kmh)))

    inv_base = _piecewise_smooth_stage(u, (0.00, 0.58, 1.00, 0.05))
    kat_base = _piecewise_smooth_stage(u, (0.00, 0.65, 0.95, 0.04))
    z_lid_base_m = _piecewise_smooth_stage(u, (1450.0, 520.0, 580.0, 1280.0))

    # Mechanical wind-mixing erosion of the inversion cap when student raises wind above calm (~6 km/sa)
    # Only deviates from baseline when wind_kmh is overridden away from wind_default!
    wind_mix_default = smootherstep_scalar(5.0, 26.0, wind_default)
    wind_mix_eff = smootherstep_scalar(5.0, 26.0, wind_eff)
    # Additional mixing beyond baseline (or extra stagnation if wind lowered below default)
    if wind_eff >= wind_default:
        mix_delta = (wind_mix_eff - wind_mix_default) / max(1.0 - wind_mix_default, 1e-4)
        inv_strength = inv_base * (1.0 - 0.90 * mix_delta)
        katabatic_strength = kat_base * (1.0 - 0.85 * mix_delta)
    else:
        stagnation_boost = smootherstep_scalar(wind_default, 0.0, wind_eff)
        # During night/dawn (inv_base > 0.2), calming the wind intensifies inversion slightly
        inv_strength = min(1.0, inv_base + 0.18 * stagnation_boost * smootherstep_scalar(0.15, 0.65, inv_base))
        katabatic_strength = min(1.0, kat_base + 0.12 * stagnation_boost * smootherstep_scalar(0.15, 0.65, kat_base))

    # Effective lid height lifts smoothly as wind erodes the inversion cap
    lid_break = 1.0 - (inv_strength / max(inv_base, 1e-4)) if inv_base > 0.05 else 0.0
    z_lid_m = z_lid_base_m + (1420.0 - z_lid_base_m) * max(0.0, min(1.0, lid_break))
    z_lid_bu = z_lid_m / METERS_PER_BU_Z

    # Plume ceiling altitude in BU: buoyant free rise above rim in S1/S4, clamped cleanly at z_lid_bu in S2/S3!
    plume_free_z = 5.15 - 0.55 * smootherstep_scalar(10.0, 32.0, wind_eff)
    plume_cap_z = plume_free_z * (1.0 - smootherstep_scalar(0.12, 0.55, inv_strength)) + (
        z_lid_bu * smootherstep_scalar(0.12, 0.55, inv_strength)
    )

    # Temperature sounding parameters at floor (122.5 m), lid altitude, and mountain rim (1450 m)
    t_floor_base = _piecewise_smooth_stage(u, (18.0, 4.5, -2.5, 14.5))
    # Normal environmental surface temperature (what floor would be without cold-pool inversion)
    t_floor_norm = _piecewise_smooth_stage(u, (18.0, 10.62, 10.35, 14.5))
    # Radiative surface cooling deficit scales directly with effective inversion strength!
    cool_deficit_base = max(t_floor_norm - t_floor_base, 0.0)
    inv_ratio = (inv_strength / max(inv_base, 1e-4)) if inv_base > 0.05 else 0.0
    t_floor_c = t_floor_norm - cool_deficit_base * inv_ratio

    # Evaluate exact T at z_lid_m (or 580 m reference when no lid) and rim (1450 m)
    z_ref_m = z_lid_m if inv_strength > 0.20 else 580.0
    t_lid_c = float(temperature_profile_tz(z_ref_m, u, wind_kmh=wind_eff))
    t_rim_c = float(temperature_profile_tz(1450.0, u, wind_kmh=wind_eff))
    delta_t_c = t_lid_c - t_floor_c

    # PM2.5 & AQI physical dispersion + industrial filter model
    # Baseline PM2.5 across stages at default wind, 0% filter: 11 -> 48 -> 172 -> 18 µg/m³
    pm25_stage_base = _piecewise_smooth_stage(u, (11.0, 48.0, 172.0, 18.0))
    # Wind ventilation flushing multiplier (relative to default wind at stage u)
    vent_default = 1.0 + (wind_default / 5.5) ** 1.35
    vent_eff = 1.0 + (wind_eff / 5.5) ** 1.35
    # Cap-trapping amplification scales with inv_strength
    trap_default = 1.0 + 2.8 * (inv_base ** 1.25)
    trap_eff = 1.0 + 2.8 * (inv_strength ** 1.25)
    pm25_unfiltered = pm25_stage_base * (vent_default / vent_eff) * (trap_eff / trap_default)

    # Industrial stack filter + clean-energy transition removes up to ~86% of total basin load at 85% slider
    # so EITHER strong filter (~85%) OR strong wind (>=18 km/sa) OR a combined approach lowers S3 AQI < 80!
    emission_factor = max(0.12, 1.0 - 0.86 * (filt / 85.0))
    pm25 = max(5.0, pm25_unfiltered * emission_factor)

    aqi, aqi_label_tr, aqi_color_hex = pm25_to_aqi(pm25)

    # Visual smog density & inversion lid visibility for 3D Blender & WebGL engines
    smog_density = max(0.0, min(1.0, smootherstep_scalar(18.0, 165.0, pm25)))
    lid_visibility = max(0.0, min(1.0, smootherstep_scalar(0.12, 0.85, inv_strength)))

    # Diurnal mood & lighting telemetry (0 = bright day, 1 = dusk/winter dawn)
    night_factor = _piecewise_smooth_stage(u, (0.0, 0.72, 1.0, 0.0))
    window_glow = _piecewise_smooth_stage(u, (0.0, 0.65, 1.0, 0.0))

    if u < 0.18:
        stage = 1
        clock_str = "13:00"
    elif u < 0.50:
        stage = 2
        clock_str = "20:30"
    elif u < 0.84:
        stage = 3
        clock_str = "06:30"
    else:
        stage = 4
        clock_str = "11:30"

    if inv_strength >= 0.72:
        inv_status_tr = "Şiddetli Terselme Kapanı"
    elif inv_strength >= 0.28:
        inv_status_tr = "Terselme Başlangıcı"
    else:
        inv_status_tr = "Normal Dikey Karışım"

    return {
        "u": round(u, 5),
        "stage": stage,
        "clock": clock_str,
        "wind_default_kmh": round(wind_default, 1),
        "wind_kmh": round(wind_eff, 1),
        "filter_pct": round(filt, 1),
        "inversion_strength": round(inv_strength, 4),
        "katabatic_strength": round(katabatic_strength, 4),
        "z_lid_m": round(z_lid_m, 1),
        "z_lid_bu": round(z_lid_bu, 4),
        "plume_cap_z_bu": round(plume_cap_z, 4),
        "t_floor_c": round(t_floor_c, 1),
        "t_lid_c": round(t_lid_c, 1),
        "t_rim_c": round(t_rim_c, 1),
        "delta_t_c": round(delta_t_c, 1),
        "pm25": round(pm25, 1),
        "aqi": aqi,
        "aqi_label_tr": aqi_label_tr,
        "aqi_color_hex": aqi_color_hex,
        "inversion_status_tr": inv_status_tr,
        "smog_density": round(smog_density, 4),
        "lid_visibility": round(lid_visibility, 4),
        "night_factor": round(night_factor, 4),
        "window_glow": round(window_glow, 4),
    }


def temperature_profile_tz(
    z_meters: np.ndarray | float,
    u: float,
    wind_kmh: Optional[float] = None,
) -> np.ndarray | float:
    """Evaluate continuous atmospheric temperature sounding T(z) in °C for z in [120..1500 m].

    Produces:
    - S1 (13:00): normal environmental lapse rate -6.5°C/km (+18.0°C floor -> +9.4°C at 1450 m)
    - S2 (20:30): incipient surface inversion (+4.5°C floor -> +8.2°C at 520 m -> +2.1°C rim)
    - S3 (06:30): pronounced rightward inversion bend (-2.5°C floor -> +7.8°C at 580 m -> +1.2°C rim)
    - S4 (11:30): cleared normal profile (+14.5°C floor -> +5.9°C rim)
    Smoothly relaxes toward normal lapse rate when student increases `wind_kmh`!
    """
    u = max(0.0, min(1.0, float(u)))
    scalar_in = np.ndim(z_meters) == 0
    z = np.asarray(z_meters, dtype=np.float64)

    wind_default = _piecewise_smooth_stage(u, (14.0, 4.0, 1.5, 26.0))
    wind_eff = wind_default if wind_kmh is None else max(0.0, min(35.0, float(wind_kmh)))

    inv_base = _piecewise_smooth_stage(u, (0.00, 0.58, 1.00, 0.05))
    z_lid_base_m = _piecewise_smooth_stage(u, (1450.0, 520.0, 580.0, 1280.0))

    wind_mix_default = smootherstep_scalar(5.0, 26.0, wind_default)
    wind_mix_eff = smootherstep_scalar(5.0, 26.0, wind_eff)
    if wind_eff >= wind_default:
        mix_delta = (wind_mix_eff - wind_mix_default) / max(1.0 - wind_mix_default, 1e-4)
        inv_strength = inv_base * (1.0 - 0.90 * mix_delta)
    else:
        stag = smootherstep_scalar(wind_default, 0.0, wind_eff)
        inv_strength = min(1.0, inv_base + 0.18 * stag * smootherstep_scalar(0.15, 0.65, inv_base))

    inv_ratio = (inv_strength / max(inv_base, 1e-4)) if inv_base > 0.05 else 0.0
    lid_break = max(0.0, min(1.0, 1.0 - inv_ratio)) if inv_base > 0.05 else 0.0
    z_lid_m = z_lid_base_m + (1420.0 - z_lid_base_m) * lid_break

    # Upper free-atmosphere environmental lapse profile (-6.5 °C / 1000 m) anchored to exact rim & lid temps
    # S1: +18.0 at 122.5m -> +9.37 at 1450m
    # S2: +8.2 at 520m -> +2.15 at 1450m (norm floor = +10.62)
    # S3: +7.8 at 580m -> +1.25 at 1450m (norm floor = +10.35; surface cold pool cools to -2.5°C!)
    # S4: +14.5 at 122.5m -> +5.87 at 1450m
    t_norm_floor = _piecewise_smooth_stage(u, (18.0, 10.62, 10.35, 14.5))
    t_actual_floor_base = _piecewise_smooth_stage(u, (18.0, 4.5, -2.5, 14.5))
    lapse_rate = 0.0065  # °C per meter (standard environmental lapse rate)
    t_normal = t_norm_floor - lapse_rate * (z - BASIN_FLOOR_M)

    # Cold-air pool cooling deficit inside z <= z_lid_m (zero above z_lid_m, max at basin floor!)
    # Shape: smooth S-decay from 1.0 at BASIN_FLOOR_M to 0.0 at z_lid_m (produces textbook sharp warm nose at z_lid_m!)
    cool_amp = max(t_norm_floor - t_actual_floor_base, 0.0) * inv_ratio
    span = max(z_lid_m - BASIN_FLOOR_M, 120.0)
    zeta = np.clip((z - BASIN_FLOOR_M) / span, 0.0, 1.0)
    # Smooth concave cold-pool curve: (1 - zeta)^1.45 -> rises warmly toward lid peak, crisp knee right at z_lid_m!
    cold_pool_cool = cool_amp * np.power(1.0 - zeta, 1.45)

    # Subtle +0.35°C subsidence warm nose right at the inversion cap peak when strongly inverted
    warm_nose = (0.35 * (inv_strength ** 1.5)) * np.exp(-(((z - z_lid_m) / 95.0) ** 2))

    t_out = t_normal - cold_pool_cool + warm_nose
    return float(t_out) if scalar_in else t_out


# =============================================================================
# 9. 3D FEATURE ANCHORS & CAMERA PRESETS (BLENDER LABELS & WEBGL HOTSPOTS)
# =============================================================================

def get_feature_anchors(u: float = 0.65625) -> Dict[str, Tuple[float, float, float]]:
    """Return exact 3D geomorphic (x, y, z) anchor coordinates for labels & WebGL hotspots."""
    atm = evaluate_atmosphere(u)
    z_lid = float(atm["z_lid_bu"])
    plume_z = min(float(atm["plume_cap_z_bu"]), 3.45)

    def _ground(px: float, py: float, dz: float = 0.0) -> Tuple[float, float, float]:
        return (round(px, 4), round(py, 4), round(terrain_height_at(px, py) + dz, 4))

    return {
        "industrial_stacks": (-1.85, +0.42, round(BASIN_FLOOR_Z + 0.56, 4)),
        "rising_plume": (-1.20, +0.25, round(max(BASIN_FLOOR_Z + 1.15, plume_z * 0.72), 4)),
        "basin_rim": _ground(-6.8, +4.9, 0.05),
        "katabatic_slope": _ground(-4.2, +3.55, 0.25),
        "inversion_lid": (0.25, +0.15, round(min(z_lid, 2.35), 4)),
        "cold_pool": (0.65, -0.75, round(BASIN_FLOOR_Z + 0.32, 4)),
        "smog_pool": (1.55, +0.10, round(BASIN_FLOOR_Z + 0.82, 4)),
        "urban_city": (1.85, -0.55, round(BASIN_FLOOR_Z + 0.28, 4)),
        "wind_saddle": _ground(+6.4, +0.05, 0.35),
        "clean_air_zone": (+4.6, +0.15, round(BASIN_FLOOR_Z + 1.10, 4)),
    }


WEB_CAMERA_PRESETS = {
    "isometric": {"position": [16.5, -19.8, 14.2], "target": [0.2, 0.1, 1.15], "fov": 38},
    "industry": {"position": [2.2, -5.8, 3.35], "target": [-1.75, 0.05, 0.95], "fov": 36},
    "inversion_side": {"position": [15.2, -3.4, 3.05], "target": [0.2, 0.1, 1.25], "fov": 35},
    "top": {"position": [0.0, -0.5, 25.5], "target": [0.0, 0.0, 0.6], "fov": 38},
    "city": {"position": [6.8, -5.6, 3.55], "target": [1.55, -0.05, 0.72], "fov": 36},
}


if __name__ == "__main__":
    import time

    xs, ys, X, Y = make_basin_grid_xy()
    t0 = time.perf_counter()
    dem = evaluate_basin_dem(X, Y)
    dt = time.perf_counter() - t0
    print(f"[basin config.py self-test] DEM {GRID_NX}x{GRID_NY} built in {dt * 1000:.1f} ms")
    print(
        f"  Z_terrain=[{dem['z_terrain'].min():+.3f}, {dem['z_terrain'].max():+.3f}] BU "
        f"({bu_to_meters_z(dem['z_terrain'].min()):.0f}m .. {bu_to_meters_z(dem['z_terrain'].max()):.0f}m)"
    )
    print(f"  +X wind saddle Z(+6.8, 0.0) = {terrain_height_at(6.8, 0.0):.3f} BU ({bu_to_meters_z(terrain_height_at(6.8, 0.0)):.0f} m)")
    print(f"  Basin floor Z(0, 0)         = {terrain_height_at(0.0, 0.0):.3f} BU ({bu_to_meters_z(terrain_height_at(0.0, 0.0)):.0f} m)")
    print(f"  North massif Z(0, +5.8)     = {terrain_height_at(0.0, 5.8):.3f} BU ({bu_to_meters_z(terrain_height_at(0.0, 5.8)):.0f} m)")
    ind = get_industrial_layout()
    urb = get_urban_layout()
    kat = get_katabatic_paths()
    print(f"  Industrial: {len(ind['smokestacks'])} stacks, {len(ind['cooling_towers'])} cooling towers, {len(ind['factory_halls'])} halls, {len(ind['silos'])} silos")
    print(f"  Urban     : {len(urb['buildings'])} buildings, {len(urb['roads'])} roads, {len(urb['trees'])} park trees | {len(kat)} katabatic paths")
    for st in (1, 2, 3, 4):
        a = evaluate_atmosphere(STAGE_U[st])
        print(
            f"  Stage {st} ({a['clock']}): T_floor={a['t_floor_c']:+5.1f}C, T_lid({a['z_lid_m']:4.0f}m)={a['t_lid_c']:+5.1f}C "
            f"(dT={a['delta_t_c']:+5.1f}C), T_rim={a['t_rim_c']:+4.1f}C | wind={a['wind_kmh']:4.1f} | "
            f"PM2.5={a['pm25']:5.1f} | AQI={a['aqi']:3d} ({a['aqi_label_tr']})"
        )
    # Test Stage 3 mitigation responses
    for w_test, f_test in [(1.5, 85.0), (22.0, 0.0), (12.0, 55.0)]:
        am = evaluate_atmosphere(STAGE_U[3], wind_kmh=w_test, filter_pct=f_test)
        print(f"  S3 mitigation (wind={w_test:4.1f}, filter={f_test:4.0f}%): PM2.5={am['pm25']:5.1f}, AQI={am['aqi']:3d} ({am['aqi_label_tr']}), inv={am['inversion_strength']:.2f}")
