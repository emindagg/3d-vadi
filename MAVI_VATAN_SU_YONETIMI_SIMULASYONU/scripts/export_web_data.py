"""
export_web_data.py — Dual-Mode Binary (.vdem) + JSON Exporter for the COĞ.11.3.2 3D WebGL Lab.

Exports:
    - MAVI_VATAN_SU_YONETIMI_SIMULASYONU/web/data/sim_meta.json
    - MAVI_VATAN_SU_YONETIMI_SIMULASYONU/web/data/sim_data.vdem

Uses `.vdem` extension (NEVER `.bin`) so Windows Chrome download-manager hooks never intercept
local HTTP fetch requests with HTTP 204. All binary buffers are strictly 4-byte aligned.
All coordinates use geomorphic right-handed Z-up (Three.js maps threeX=x, threeY=z, threeZ=-y).
Verified for zero occurrences of forbidden `evr[iİı][ml]` terminology.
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

META_JSON_PATH = os.path.join(config.WEB_DATA_DIR, "sim_meta.json")
DATA_VDEM_PATH = os.path.join(config.WEB_DATA_DIR, "sim_data.vdem")


def build_perimeter_ring_indices(nx: int, ny: int) -> List[int]:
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


def _build_hotspots_meta() -> Dict[str, List[Dict[str, object]]]:
    mv_anch_6 = config.get_mavi_vatan_anchors(6.0)
    hv_anch = config.get_havza_anchors()

    mv_hotspots = [
        {
            "id": "ic_sular",
            "label": "İç Sular ve Esas Hat",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["ic_sular"]),
            "shortDesc": "Esas hattın kara tarafındaki körfez ve liman sularıdır; kara ülkesiyle eşdeğer tam egemenlik alanıdır.",
        },
        {
            "id": "kara_sulari",
            "label": "Kara Suları",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["kara_sulari"]),
            "shortDesc": "Esas hattan itibaren 3–12 deniz mili uzanan tam egemenlik kuşağıdır; yabancı gemiler yalnızca zararsız geçiş yapabilir.",
        },
        {
            "id": "bitisik_bolge",
            "label": "Bitişik Bölge (24 Mil)",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["bitisik_bolge"]),
            "shortDesc": "Kara suları dış sınırından 24 mile kadar uzanan gümrük, maliye, göç ve sağlık denetim kuşağıdır.",
        },
        {
            "id": "kita_sahanligi",
            "label": "Kıta Sahanlığı (Deniz Tabanı)",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["kita_sahanligi"]),
            "shortDesc": "Anadolu kara kütlesinin deniz altındaki doğal uzantısıdır; yalnızca deniz tabanı ve toprak altı kaynaklarında münhasır hak verir.",
        },
        {
            "id": "sondaj_gemisi",
            "label": "Sismik / Sondaj Gemisi",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["sondaj_gemisi"]),
            "shortDesc": "Kıta sahanlığı ve MEB içinde doğal gaz, petrol ve deniz tabanı araştırmaları yürüten milli gemi platformu.",
        },
        {
            "id": "meb",
            "label": "Münhasır Ekonomik Bölge (200 Mil)",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["meb"]),
            "shortDesc": "Hem su sütunundaki balıkçılık ve rüzgâr enerjisinde hem de deniz tabanındaki madenlerde kıyı devletine egemen haklar tanır.",
        },
        {
            "id": "acik_deniz",
            "label": "Açık Deniz",
            "mode": "mavi_vatan",
            "pos": list(mv_anch_6["acik_deniz"]),
            "shortDesc": "200 deniz milinin ötesinde kalan, tüm devletlerin seyrüsefer ve barışçıl kullanımına açık uluslararası deniz alanıdır.",
        },
    ]

    hv_hotspots = [
        {
            "id": "baraj_hes",
            "label": "Yukarı Çığır (Baraj ve HES)",
            "mode": "sinirasan",
            "pos": list(hv_anch["baraj_hes"]),
            "shortDesc": "Yukarı çığırda su depolayarak yenilenebilir hidroelektrik enerji (MW) üreten ve taşkın kontrolü sağlayan baraj kompleksi.",
        },
        {
            "id": "sulama_ovasi",
            "label": "Tarımsal Sulama Ovası",
            "mode": "sinirasan",
            "pos": list(hv_anch["sulama_ovasi"]),
            "shortDesc": "Salma sulamada %45 su kaybı yaşanırken, modern damla sulama %10 kayıpla aynı tarımsal verimi neredeyse yarı suyla sağlar.",
        },
        {
            "id": "sinir_hatti",
            "label": "Uluslararası Sınır Hattı",
            "mode": "sinirasan",
            "pos": list(hv_anch["sinir_hatti"]),
            "shortDesc": "Sınıraşan akarsu sınırı dik keserek komşu ülkeye geçer; hakkaniyete dayalı dengeli debi bölgesel su diplomasisinin temelidir.",
        },
        {
            "id": "asagi_cigir",
            "label": "Aşağı Çığır ve Sulak Alan",
            "mode": "sinirasan",
            "pos": list(hv_anch["asagi_cigir"]),
            "shortDesc": "Aşağı çığırdaki tarım ve delta ekosistemi sınır debisine doğrudan bağlıdır; aşırı su tutma kuraklık ve biyoçeşitlilik kaybına yol açar.",
        },
        {
            "id": "kktc_hatti",
            "label": "KKTC Deniz Altı Su Hattı (250 m)",
            "mode": "sinirasan",
            "pos": list(hv_anch["kktc_hatti"]),
            "shortDesc": "Anamur Alaköprü'den KKTC Geçitköy'e deniz yüzeyinin 250 m altında askıda uzanan boru hattıyla yılda 75 milyon m³ su taşınır.",
        },
    ]

    return {"mavi_vatan": mv_hotspots, "sinirasan": hv_hotspots}


def export_web_data() -> Dict[str, object]:
    """Export dual-mode `sim_meta.json` + `sim_data.vdem` and verify every invariant."""
    t0 = time.perf_counter()
    os.makedirs(config.WEB_DATA_DIR, exist_ok=True)

    xs, ys, X, Y = config.make_grid_xy(WEB_NX, WEB_NY)
    ring_indices = build_perimeter_ring_indices(WEB_NX, WEB_NY)
    ring_arr = np.asarray(ring_indices, dtype=np.int64)

    # --- MODE 1: Mavi Vatan Bathymetry & Coastal DEM ---
    mv = config.evaluate_mavi_vatan_dem(X, Y)
    mv_z = mv["z_terrain"]
    mv_z_min = float(np.min(mv_z))
    mv_z_max = float(np.max(mv_z))
    mv_z_u16 = np.round(
        np.clip((mv_z - mv_z_min) / max(mv_z_max - mv_z_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    mv_masks = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    mv_masks[:, :, 0] = np.round(np.clip(mv["land_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    mv_masks[:, :, 1] = np.round(np.clip(mv["cliff_rock_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    mv_masks[:, :, 2] = np.round(np.clip(mv["shelf_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    mv_masks[:, :, 3] = np.round(np.clip(mv["slope_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

    sed_norm = np.clip((mv_z - mv["z_bedrock"]) / 0.40, 0.0, 1.0)
    depth_norm = np.clip(-mv_z / 2.0, 0.0, 1.0)
    mv_aux = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    mv_aux[:, :, 0] = np.round(np.clip(mv["abyss_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    mv_aux[:, :, 1] = np.round(np.clip(mv["ic_sular_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    mv_aux[:, :, 2] = np.round(sed_norm * 255.0).astype(np.uint8)
    mv_aux[:, :, 3] = np.round(depth_norm * 255.0).astype(np.uint8)

    mv_wall_bedrock = mv["z_bedrock"].ravel()[ring_arr].astype(np.float32)

    # --- MODE 2: Transboundary River Basin & KKTC Bay DEM ---
    hv = config.evaluate_basin_water_dem(X, Y)
    hv_z = hv["z_terrain"]
    hv_z_min = float(np.min(hv_z))
    hv_z_max = float(np.max(hv_z))
    hv_z_u16 = np.round(
        np.clip((hv_z - hv_z_min) / max(hv_z_max - hv_z_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    hv_masks = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    hv_masks[:, :, 0] = np.round(np.clip(hv["snow_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_masks[:, :, 1] = np.round(np.clip(hv["rock_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_masks[:, :, 2] = np.round(np.clip(hv["plain_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_masks[:, :, 3] = np.round(np.clip(hv["wetland_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

    hv_aux = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    hv_aux[:, :, 0] = np.round(np.clip(hv["sea_bay_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_aux[:, :, 1] = np.round(np.clip(hv["kktc_land_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_aux[:, :, 2] = np.round(np.clip(hv["river_channel_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    hv_aux[:, :, 3] = np.round(np.clip((hv_z - hv["z_bedrock"]) / 0.55, 0.0, 1.0) * 255.0).astype(np.uint8)

    hv_wall_bedrock = hv["z_bedrock"].ravel()[ring_arr].astype(np.float32)

    # --- Pack 4-byte aligned binary buffers into sim_data.vdem ---
    buffers_meta: Dict[str, Dict[str, object]] = {}
    chunks: List[bytes] = []
    offset = 0

    def _append_buf(name: str, arr: np.ndarray, extra: Dict[str, object] | None = None) -> None:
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

    _append_buf("mv_z_u16", mv_z_u16, {"zMin": round(mv_z_min, 6), "zMax": round(mv_z_max, 6)})
    _append_buf("mv_masks_rgba_u8", mv_masks, {"channels": ["land", "cliff_rock", "shelf", "slope"]})
    _append_buf("mv_aux_rgba_u8", mv_aux, {"channels": ["abyss", "ic_sular", "sed_thick", "depth_norm"]})
    _append_buf("mv_wall_bedrock_f32", mv_wall_bedrock)
    _append_buf("havza_z_u16", hv_z_u16, {"zMin": round(hv_z_min, 6), "zMax": round(hv_z_max, 6)})
    _append_buf("havza_masks_rgba_u8", hv_masks, {"channels": ["snow", "rock", "plain", "wetland"]})
    _append_buf("havza_aux_rgba_u8", hv_aux, {"channels": ["sea_bay", "kktc_land", "river_channel", "alluv_thick"]})
    _append_buf("havza_wall_bedrock_f32", hv_wall_bedrock)

    with open(DATA_VDEM_PATH, "wb") as f_bin:
        for ch in chunks:
            f_bin.write(ch)

    legacy_bin = os.path.join(config.WEB_DATA_DIR, "sim_data.bin")
    if os.path.isfile(legacy_bin):
        os.remove(legacy_bin)

    # --- Bathymetry 2D cross-section profile along Y = 0.25 (slices bay -> shelf -> slope -> abyss) ---
    prof_y = np.full_like(xs, 0.25)
    mv_prof = config.evaluate_mavi_vatan_dem(xs, prof_y)
    prof_nm = config.x_to_nm(xs)
    prof_zm = config.mv_z_bu_to_meters(mv_prof["z_terrain"])
    prof_bm = config.mv_z_bu_to_meters(mv_prof["z_bedrock"])

    coast_x_arr = config.mv_coastline_x(ys)

    meta = {
        "version": "1.0.0",
        "curriculum": "11. Sınıf Coğrafya · 3. Ünite · COĞ.11.3.2",
        "title": "Mavi Vatan Deniz Yetki Alanları ve Sınıraşan Sular Laboratuvarı",
        "coordinateConvention": {
            "space": "geomorphic_right_handed_z_up",
            "threeJsMapping": "threeX = x, threeY = z, threeZ = -y",
        },
        "bounds": {
            "xMin": config.X_MIN,
            "xMax": config.X_MAX,
            "yMin": config.Y_MIN,
            "yMax": config.Y_MAX,
            "blockBaseZ": config.BLOCK_BASE_Z,
            "seaLevelZ": config.SEA_LEVEL_Z,
            "xBaseline": config.X_BASELINE,
            "xShelfBreak": config.X_SHELF_BREAK,
            "xSlopeFoot": config.X_SLOPE_FOOT,
            "xDam": config.X_DAM,
            "xBorder": config.X_BORDER,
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
        "stages": config.STAGE_METADATA,
        "maritime": {
            "nmAnchors": [float(v) for v in config._NM_ANCHORS],
            "xAnchors": [float(v) for v in config._X_ANCHORS],
            "zBuKnots": [-2.60, -1.95, -1.65, -0.32, 0.0, 2.50],
            "zMetersKnots": [-4600.0, -3200.0, -2500.0, -200.0, 0.0, 1000.0],
            "coastlineY": [round(float(v), 4) for v in ys],
            "coastlineX": [round(float(v), 4) for v in coast_x_arr],
            "bathymetryProfileEW": {
                "y": 0.25,
                "xs": [round(float(v), 4) for v in xs],
                "nm": [round(float(v), 2) for v in prof_nm],
                "zBu": [round(float(v), 4) for v in mv_prof["z_terrain"]],
                "zMeters": [round(float(v), 1) for v in prof_zm],
                "zBedrockM": [round(float(v), 1) for v in prof_bm],
            },
            "structures": config.get_mavi_vatan_structures(),
            "zonesDefault6nm": config.evaluate_maritime_zones(6.0),
            "zones12nm": config.evaluate_maritime_zones(12.0),
        },
        "basin": {
            "structures": config.get_basin_structures(),
            "scenarios": {
                "crisis": {
                    "label": "Su Krizi Senaryosu (Kurak Yıl + Salma)",
                    "params": {"damPct": 72, "irrigPct": 48, "dripMode": False, "climatePct": 70, "kktcActive": True},
                    "result": config.evaluate_water_balance(72, 48, False, 70, True),
                },
                "sustainable": {
                    "label": "Sürdürülebilir Yönetim (Normal Yıl + Damla)",
                    "params": {"damPct": 40, "irrigPct": 28, "dripMode": True, "climatePct": 100, "kktcActive": True},
                    "result": config.evaluate_water_balance(40, 28, True, 100, True),
                },
                "droughtSustainable": {
                    "label": "Kurak Yılda Dengeli Yönetim (Görev 4 Hedefi)",
                    "params": {"damPct": 42, "irrigPct": 30, "dripMode": True, "climatePct": 70, "kktcActive": True},
                    "result": config.evaluate_water_balance(42, 30, True, 70, True),
                },
            },
            "physicsConstants": {
                "baseInflowM3s": 500.0,
                "kktcSupplyMcm": 75.0,
                "kktcDrawM3s": 2.4,
                "dripLossPct": 10.0,
                "salmaLossPct": 45.0,
                "dripGrossDrawFactor": 0.52,
                "salmaGrossDrawFactor": 1.00,
                "dripReturnFrac": 0.06,
                "salmaReturnFrac": 0.14,
                "dripRootEff": 0.90,
                "salmaRootEff": 0.55,
                "xDam": config.X_DAM,
                "xBorder": config.X_BORDER,
            },
        },
        "hotspots": _build_hotspots_meta(),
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
        f"[export_web_data] Exported dual-mode {WEB_NX}x{WEB_NY} DEM + maritime/water physics in {elapsed:.2f}s:\n"
        f"  sim_meta.json : {os.path.getsize(META_JSON_PATH):,} bytes\n"
        f"  sim_data.vdem : {os.path.getsize(DATA_VDEM_PATH):,} bytes ({os.path.getsize(DATA_VDEM_PATH) / 1024:.1f} KB)\n"
        f"  MV Z          : [{mv_z_min:+.3f}, {mv_z_max:+.3f}] BU | Havza Z: [{hv_z_min:+.3f}, {hv_z_max:+.3f}] BU"
    )
    return {
        "meta_bytes": os.path.getsize(META_JSON_PATH),
        "vdem_bytes": os.path.getsize(DATA_VDEM_PATH),
    }


if __name__ == "__main__":
    export_web_data()
