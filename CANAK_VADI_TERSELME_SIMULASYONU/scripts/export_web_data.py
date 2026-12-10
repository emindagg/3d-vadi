"""
export_web_data.py — Compact Binary (.vdem) + JSON Exporter for the COĞ.11.5.5 3D WebGL Lab.

Exports:
    - CANAK_VADI_TERSELME_SIMULASYONU/web/data/sim_meta.json
    - CANAK_VADI_TERSELME_SIMULASYONU/web/data/sim_data.vdem

Uses `.vdem` extension (NEVER `.bin`) so Windows Chrome download-manager hooks never intercept
local HTTP fetch requests with HTTP 204. All binary buffers are strictly 4-byte aligned.
All coordinates are geomorphic right-handed Z-up (Three.js maps threeX=x, threeY=z, threeZ=-y).
Strictly verified for zero occurrences of forbidden `evr[iİı][ml]` strings.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Dict, List

import numpy as np

import config


WEB_NX = 225
WEB_NY = 161
TZ_PROFILE_SAMPLES = 40

META_JSON_PATH = os.path.join(config.WEB_DATA_DIR, "sim_meta.json")
DATA_VDEM_PATH = os.path.join(config.WEB_DATA_DIR, "sim_data.vdem")


def build_perimeter_ring_indices(nx: int, ny: int) -> List[int]:
    """Return CCW top-grid vertex indices around the 4 cutaway block walls."""
    ring: List[int] = []
    for ix in range(nx - 1):
        ring.append(0 * nx + ix)
    for iy in range(ny - 1):
        ring.append(iy * nx + (nx - 1))
    for ix in range(nx - 1, 0, -1):
        ring.append((ny - 1) * nx + ix)
    for iy in range(ny - 1, 0, -1):
        ring.append(iy * nx + 0)
    return ring


HOTSPOT_DEFINITIONS = [
    {
        "id": "industrial_stacks",
        "label": "Sanayi Bölgesi ve Bacalar",
        "stages": [1, 2, 3, 4],
        "primaryStage": 1,
        "shortDesc": "Çanak tabanının batısında yer alan sanayi tesisleri ve yüksek bacalar, atmosferdeki kirletici emisyonların ana kaynağıdır.",
    },
    {
        "id": "rising_plume",
        "label": "Yükselen Baca Gazları",
        "stages": [1, 4],
        "primaryStage": 1,
        "shortDesc": "Normal dikey karışım koşullarında sıcak baca gazları yükselerek dağ sırtlarını aşar ve üst rüzgârlarla dağılır.",
    },
    {
        "id": "basin_rim",
        "label": "Çanak Vadi (Kapalı Havza)",
        "stages": [1, 2, 3],
        "primaryStage": 1,
        "shortDesc": "Dört yandan yüksek dağ sırtlarıyla kuşatılmış topoğrafya, yatay hava akımlarını engelleyerek kirliliğin birikmesine zemin hazırlar.",
    },
    {
        "id": "katabatic_slope",
        "label": "Katabatik Soğuk Hava Akışı",
        "stages": [2, 3],
        "primaryStage": 2,
        "shortDesc": "Açık akşam ve gecelerde hızla soğuyan yoğun dağ yamacı havası, yerçekimi etkisiyle yan vadilerden çanak tabanına doğru akar.",
    },
    {
        "id": "inversion_lid",
        "label": "Sıcaklık Terselmesi Kapağı",
        "stages": [2, 3],
        "primaryStage": 3,
        "shortDesc": "Soğuk taban havasının üzerinde ~580 m yükseklikte oluşan daha sıcak hava katmanı, dikey yükselmeyi durduran görünmez bir tavan görevi görür.",
    },
    {
        "id": "cold_pool",
        "label": "Soğuk Hava Havuzu",
        "stages": [2, 3],
        "primaryStage": 3,
        "shortDesc": "Katabatik akışla çanak tabanında biriken yoğun ve soğuk hava (-2,5 °C), üstteki sıcak havanın altında sıkışır.",
    },
    {
        "id": "smog_pool",
        "label": "Kapanmış Kirli Hava (Smog)",
        "stages": [3],
        "primaryStage": 3,
        "shortDesc": "Terselme tavanına çarpıp yatay yayılan baca gazları, kent üzerinde yoğun PM2.5 ve kirli pus örtüsü oluşturur.",
    },
    {
        "id": "urban_city",
        "label": "Kent Yerleşimi",
        "stages": [1, 2, 3, 4],
        "primaryStage": 3,
        "shortDesc": "Sanayi bölgesine komşu çanak tabanındaki yerleşim alanı, terselme sırasında yüksek hava kirliliğine doğrudan maruz kalır.",
    },
    {
        "id": "wind_saddle",
        "label": "Doğu Rüzgâr Geçidi (Boyun)",
        "stages": [4],
        "primaryStage": 4,
        "shortDesc": "Dağ kuşağındaki alçak geçit (~500 m), kuvvetlenen vadi rüzgârlarıyla kirli havanın havza dışına tahliye edildiği doğal koridordur.",
    },
    {
        "id": "clean_air_zone",
        "label": "Rüzgârla Dağılma ve Temizlenme",
        "stages": [4],
        "primaryStage": 4,
        "shortDesc": "Güneşlenme ve artan rüzgâr hızı terselme kapağını parçalayarak hava kalitesini hızla iyileştirir.",
    },
]


def export_web_data() -> Dict[str, object]:
    """Export `sim_meta.json` and `sim_data.vdem` and assert all quality invariants."""
    t0 = time.perf_counter()
    os.makedirs(config.WEB_DATA_DIR, exist_ok=True)

    xs, ys, X, Y = config.make_basin_grid_xy(WEB_NX, WEB_NY)
    dem = config.evaluate_basin_dem(X, Y)
    ring_indices = build_perimeter_ring_indices(WEB_NX, WEB_NY)
    ring_arr = np.asarray(ring_indices, dtype=np.int64)

    z_terrain = dem["z_terrain"]
    z_bedrock = dem["z_bedrock"]

    # Quantize terrain & bedrock Z to uint16 (~2 cm precision on ~1600 m range!)
    z_min = float(np.min(z_terrain))
    z_max = float(np.max(z_terrain))
    terrain_z_u16 = np.round(
        np.clip((z_terrain - z_min) / max(z_max - z_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    b_min = float(np.min(z_bedrock))
    b_max = float(np.max(z_bedrock))
    bedrock_z_u16 = np.round(
        np.clip((z_bedrock - b_min) / max(b_max - b_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    # Primary RGBA masks: R=rock_slope, G=snow, B=forest, A=urban_floor
    masks_rgba_u8 = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    masks_rgba_u8[:, :, 0] = np.round(np.clip(dem["rock_slope_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    masks_rgba_u8[:, :, 1] = np.round(np.clip(dem["snow_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    masks_rgba_u8[:, :, 2] = np.round(np.clip(dem["forest_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    masks_rgba_u8[:, :, 3] = np.round(np.clip(dem["urban_floor_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

    # Aux RGBA masks: R=gully, G=scree, B=basin_depth, A=wind_saddle_mask
    theta_ew = np.arctan2(Y / config.BASIN_SEMI_Y, X / config.BASIN_SEMI_X)
    r_ew = np.hypot(X / config.BASIN_SEMI_X, Y / config.BASIN_SEMI_Y)
    saddle_prox = np.exp(-((theta_ew / 0.34) ** 2)) * config.smootherstep(0.95, 1.38, r_ew)

    aux_rgba_u8 = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    aux_rgba_u8[:, :, 0] = np.round(np.clip(dem["gully_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    aux_rgba_u8[:, :, 1] = np.round(np.clip(dem["scree_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    aux_rgba_u8[:, :, 2] = np.round(np.clip(dem["basin_depth_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    aux_rgba_u8[:, :, 3] = np.round(np.clip(saddle_prox, 0.0, 1.0) * 255.0).astype(np.uint8)

    # Exact float32 perimeter bedrock elevations matching perimeterRingIndices
    wall_bedrock_f32 = z_bedrock.ravel()[ring_arr].astype(np.float32)

    # Pack 4-byte aligned binary buffers into sim_data.vdem
    buffers_meta: Dict[str, Dict[str, object]] = {}
    chunks: List[bytes] = []
    offset = 0

    def _append_buffer(name: str, arr: np.ndarray, extra: Dict[str, object] | None = None) -> None:
        nonlocal offset
        arr_c = np.ascontiguousarray(arr)
        raw = arr_c.tobytes()
        pad = (4 - (len(raw) % 4)) % 4
        entry: Dict[str, object] = {
            "byteOffset": offset,
            "byteLength": len(raw),
            "dtype": str(arr_c.dtype),
            "shape": list(arr_c.shape),
        }
        if extra:
            entry.update(extra)
        buffers_meta[name] = entry
        chunks.append(raw)
        if pad:
            chunks.append(b"\x00" * pad)
        offset += len(raw) + pad

    _append_buffer("terrain_z_u16", terrain_z_u16, {"zMin": round(z_min, 6), "zMax": round(z_max, 6)})
    _append_buffer("bedrock_z_u16", bedrock_z_u16, {"zMin": round(b_min, 6), "zMax": round(b_max, 6)})
    _append_buffer("masks_rgba_u8", masks_rgba_u8, {"channels": ["rock_slope", "snow", "forest", "urban_floor"]})
    _append_buffer("aux_rgba_u8", aux_rgba_u8, {"channels": ["gully", "scree", "basin_depth", "wind_saddle"]})
    _append_buffer("wall_bedrock_f32", wall_bedrock_f32)

    with open(DATA_VDEM_PATH, "wb") as f_bin:
        for ch in chunks:
            f_bin.write(ch)

    # Clean up any legacy .bin file if present
    legacy_bin = os.path.join(config.WEB_DATA_DIR, "sim_data.bin")
    if os.path.isfile(legacy_bin):
        os.remove(legacy_bin)

    # E-W basin silhouette along Y = 0 for live 2D SVG sounding + valley profile panel
    mid_iy = WEB_NY // 2
    ew_z_m = [round(float(v * config.METERS_PER_BU_Z), 1) for v in z_terrain[mid_iy, :]]
    ew_bedr_m = [round(float(v * config.METERS_PER_BU_Z), 1) for v in z_bedrock[mid_iy, :]]

    # Precomputed 33-step atmospheric states, T-Z soundings, and dynamic hotspot coordinates
    z_sound_m = np.linspace(config.BASIN_FLOOR_M, 1500.0, TZ_PROFILE_SAMPLES, dtype=np.float64)
    atmosphere_steps = []
    hotspot_positions = []
    for k in range(config.NUM_STEPS):
        u_k = config.STEP_U_VALUES[k]
        atm = config.evaluate_atmosphere(u_k)
        t_prof = config.temperature_profile_tz(z_sound_m, u_k)
        atm["tzTempC"] = [round(float(v), 2) for v in t_prof]
        atmosphere_steps.append(atm)

        anch = config.get_feature_anchors(u_k)
        hotspot_positions.append({
            key: [round(float(pt[0]), 4), round(float(pt[1]), 4), round(float(pt[2]), 4)]
            for key, pt in anch.items()
        })

    industrial = config.get_industrial_layout()
    urban = config.get_urban_layout()
    katabatic = config.get_katabatic_paths(n_samples=18)

    meta = {
        "version": "1.0.0",
        "curriculum": "11. Sınıf Coğrafya · 5. Ünite · COĞ.11.5.5",
        "title": "Çanak Vadide Sanayi Kirliliği ve Sıcaklık Terselmesi Kapanı",
        "coordinateConvention": {
            "space": "geomorphic_right_handed_z_up",
            "threeJsMapping": "threeX = x, threeY = z, threeZ = -y",
            "horizontalScale": "1 BU = 500 m (10 km x 7 km)",
            "verticalScale": "1 BU = 350 m",
        },
        "bounds": {
            "xMin": config.X_MIN,
            "xMax": config.X_MAX,
            "yMin": config.Y_MIN,
            "yMax": config.Y_MAX,
            "blockBaseZ": config.BLOCK_BASE_Z,
            "basinFloorZ": config.BASIN_FLOOR_Z,
            "basinFloorM": config.BASIN_FLOOR_M,
            "metersPerBUXY": config.METERS_PER_BU_XY,
            "metersPerBUZ": config.METERS_PER_BU_Z,
            "basinSemiX": config.BASIN_SEMI_X,
            "basinSemiY": config.BASIN_SEMI_Y,
            "saddleTargetZ": config.SADDLE_TARGET_Z,
        },
        "grid": {
            "nx": WEB_NX,
            "ny": WEB_NY,
            "xs": [round(float(v), 5) for v in xs],
            "ys": [round(float(v), 5) for v in ys],
            "perimeterRingIndices": ring_indices,
        },
        "binaryFile": "sim_data.vdem",
        "binaryByteLength": offset,
        "buffers": buffers_meta,
        "uValues": [round(float(v), 6) for v in config.STEP_U_VALUES],
        "stageAnchors": {
            "1": round(config.STAGE_U[1], 6),
            "2": round(config.STAGE_U[2], 6),
            "3": round(config.STAGE_U[3], 6),
            "4": round(config.STAGE_U[4], 6),
        },
        "stages": config.STAGE_METADATA,
        "industrial": industrial,
        "urban": urban,
        "zoneBounds": {
            "industrial": config.INDUSTRIAL_BOUNDS,
            "park": config.PARK_BELT_BOUNDS,
            "urban": config.URBAN_BOUNDS,
        },
        "katabaticPaths": katabatic,
        "basinCrossSectionEW": {
            "y": 0.0,
            "xs": [round(float(v), 4) for v in xs],
            "zTerrainM": ew_z_m,
            "zBedrockM": ew_bedr_m,
        },
        "tzAltitudeGridM": [round(float(v), 1) for v in z_sound_m],
        "atmosphereSteps": atmosphere_steps,
        "physicsConstants": {
            "stageU": [round(config.STAGE_U[i], 6) for i in (1, 2, 3, 4)],
            "windDefaults": [14.0, 4.0, 1.5, 26.0],
            "invBases": [0.0, 0.58, 1.0, 0.05],
            "katBases": [0.0, 0.65, 0.95, 0.04],
            "zLidBasesM": [1450.0, 520.0, 580.0, 1280.0],
            "tNormFloors": [18.0, 10.62, 10.35, 14.5],
            "tActualFloors": [18.0, 4.5, -2.5, 14.5],
            "pm25Bases": [11.0, 48.0, 172.0, 18.0],
            "nightFactors": [0.0, 0.72, 1.0, 0.0],
            "windowGlows": [0.0, 0.65, 1.0, 0.0],
            "lapseRatePerM": 0.0065,
            "basinFloorM": config.BASIN_FLOOR_M,
            "aqiBands": [
                {"cLo": 0.0, "cHi": 14.5, "aLo": 0, "aHi": 50, "label": "İyi", "color": config.COLORS_HEX["aqi_good"]},
                {"cLo": 14.5, "cHi": 36.0, "aLo": 51, "aHi": 100, "label": "Orta", "color": config.COLORS_HEX["aqi_moderate"]},
                {"cLo": 36.0, "cHi": 62.0, "aLo": 101, "aHi": 150, "label": "Hassas", "color": config.COLORS_HEX["aqi_sensitive"]},
                {"cLo": 62.0, "cHi": 120.0, "aLo": 151, "aHi": 200, "label": "Sağlıksız", "color": config.COLORS_HEX["aqi_unhealthy"]},
                {"cLo": 120.0, "cHi": 200.0, "aLo": 201, "aHi": 300, "label": "Çok Sağlıksız", "color": config.COLORS_HEX["aqi_very_unhealthy"]},
                {"cLo": 200.0, "cHi": 350.0, "aLo": 301, "aHi": 500, "label": "Tehlikeli", "color": "#6B1628"},
            ],
        },
        "hotspots": {
            "definitions": HOTSPOT_DEFINITIONS,
            "positionsPerStep": hotspot_positions,
        },
        "cameraPresets": config.WEB_CAMERA_PRESETS,
        "colorsHex": config.COLORS_HEX,
    }

    meta_str = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    bad_hits = re.findall(r"evr[iİı][ml]", meta_str, flags=re.IGNORECASE)
    if bad_hits:
        raise RuntimeError(f"Forbidden terminology detected in sim_meta.json: {bad_hits}")

    with open(META_JSON_PATH, "w", encoding="utf-8") as f_json:
        f_json.write(meta_str)

    elapsed = time.perf_counter() - t0
    print(
        f"[export_web_data] Exported {WEB_NX}x{WEB_NY} bowl valley DEM + 33-step atmosphere in {elapsed:.2f}s:\n"
        f"  sim_meta.json : {os.path.getsize(META_JSON_PATH):,} bytes\n"
        f"  sim_data.vdem : {os.path.getsize(DATA_VDEM_PATH):,} bytes ({os.path.getsize(DATA_VDEM_PATH) / 1024:.1f} KB)\n"
        f"  terrain Z     : [{z_min:+.3f}, {z_max:+.3f}] BU ({z_min * config.METERS_PER_BU_Z:.0f}m .. {z_max * config.METERS_PER_BU_Z:.0f}m)"
    )
    return {
        "meta_bytes": os.path.getsize(META_JSON_PATH),
        "vdem_bytes": os.path.getsize(DATA_VDEM_PATH),
        "z_min": z_min,
        "z_max": z_max,
    }


if __name__ == "__main__":
    export_web_data()
