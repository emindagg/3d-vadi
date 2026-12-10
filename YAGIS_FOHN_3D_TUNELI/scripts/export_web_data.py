"""
export_web_data.py — Binary (.vdem) + JSON Exporter for the COĞ.9.3.2 3D Wind Tunnel Lab.

Exports:
    - YAGIS_FOHN_3D_TUNELI/web/data/sim_meta.json
    - YAGIS_FOHN_3D_TUNELI/web/data/sim_data.vdem

Uses `.vdem` extension (NEVER `.bin`) for Windows Chrome compatibility, strict 4-byte buffer
alignment, and live-scalable `oro_base_z_u16` + `oro_ridge_norm_u16` heightfield decomposition
so WebGL morphs mountain height (800..3200 m) at 60 FPS with pinned coast & valley towns!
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


def _build_hotspots() -> Dict[str, List[Dict[str, object]]]:
    """Build 3-mode educational hotspot lists aligned 1:1 with web-3d/web-ui canonical IDs."""
    return {
        "orografik": [
            {
                "id": "deniz_nem",
                "label": "Denizden Gelen Nemli Hava",
                "mode": "orografik",
                "pos": [-8.2, 0.0, 0.35],
                "shortDesc": "Deniz yüzeyinden buharlaşma ile nem kazanan hava kütlesi kıyıya doğru hareket eder.",
            },
            {
                "id": "yamac_lcl",
                "label": "Yoğunlaşma Seviyesi (LCL)",
                "mode": "orografik",
                "pos": [-3.4, 0.0, round(config.oro_terrain_height_at(-3.4, 0.0) + 0.32, 3)],
                "shortDesc": "Kuru adyabatik (−1,0 °C/100 m) soğuyan havanın bağıl nemi %100'e ulaştığı ve bulut tabanının oluştuğu yüksekliktir.",
            },
            {
                "id": "orografik_bulut",
                "label": "Yamaç (Orografik) Yağışı",
                "mode": "orografik",
                "pos": [-1.8, 0.2, round(config.oro_terrain_height_at(-1.8, 0.2) + 0.65, 3)],
                "shortDesc": "LCL üzerinde nemli adyabatik (−0,5 °C/100 m) soğumayla gizli ısı açığa çıkar; dağın denize bakan yamacına bol yağış düşer.",
            },
            {
                "id": "fohn_yamac",
                "label": "Föhn Rüzgârı (+1,0 °C/100 m)",
                "mode": "orografik",
                "pos": [2.8, 0.0, round(config.oro_terrain_height_at(2.8, 0.0) + 0.55, 3)],
                "shortDesc": "Nemini rüzgâr üstünde bırakan hava, arka yamaçta kuru adyabatik olarak her 100 m'de +1,0 °C ısınarak hızla alçalır.",
            },
            {
                "id": "kar_erimesi",
                "label": "Eriyen Kar Örtüsü",
                "mode": "orografik",
                "pos": [1.5, 1.8, round(config.oro_terrain_height_at(1.5, 1.8) + 0.15, 3)],
                "shortDesc": "Sıcak ve kuru Föhn rüzgârı arka yamaçtaki kar örtüsünü hızla eriterek ani taşkın ve çığ riskini artırabilir.",
            },
            {
                "id": "yagmur_golgesi",
                "label": "Yağmur Gölgesi (Kuru İç Vadi)",
                "mode": "orografik",
                "pos": [8.2, 0.0, round(config.oro_terrain_height_at(8.2, 0.0) + 0.22, 3)],
                "shortDesc": "Dağ sırasının gerisinde kalan iç vadi, alçalan sıcak Föhn havası nedeniyle kurak ve çok düşük bağıl nemli kalır.",
            },
        ],
        "cephe": [
            {
                "id": "soguk_kama",
                "label": "Soğuk Hava Kütlesi (Kama)",
                "mode": "cephe",
                "pos": [-5.2, 0.0, 0.95],
                "shortDesc": "Yoğunluğu fazla olan soğuk hava zemine yapışarak kama biçiminde ilerler ve sıcak havayı yukarı doğru iter.",
            },
            {
                "id": "cephe_hatti",
                "label": "Cephe Yüzeyi ve Hattı",
                "mode": "cephe",
                "pos": [0.4, 0.0, 1.25],
                "shortDesc": "Farklı sıcaklık ve nemdeki hava kütlelerinin karşılaştığı eğimli temas düzlemidir; orta kuşak cephe yağışları burada doğar.",
            },
            {
                "id": "cephe_bulutu",
                "label": "Cephe Bulutu ve Yağışı",
                "mode": "cephe",
                "pos": [-2.2, 0.2, 2.35],
                "shortDesc": "Soğuk kama boyunca yükselen sıcak nemli hava soğuyup yoğunlaşır; geniş alana yayılan düzenli cephe yağışı oluşur.",
            },
            {
                "id": "sicak_akis",
                "label": "Yükselen Sıcak Nemli Hava",
                "mode": "cephe",
                "pos": [5.5, 0.0, 1.15],
                "shortDesc": "Hafif ve nemli sıcak hava kütlesi yoğun soğuk havanın üzerinden kayarak yükselir.",
            },
        ],
        "yukselim": [
            {
                "id": "isinan_zemin",
                "label": "Güneşle Isınan Step Ovası",
                "mode": "yukselim",
                "pos": [5.2, 0.0, round(config.plain_terrain_height_at(5.2, 0.0) + 0.14, 3)],
                "shortDesc": "İlkbahar ve yaz öğleden sonralarında (İç Anadolu) hızla ısınan kara zemini temas ettiği havayı genleştirir.",
            },
            {
                "id": "termik_yukselim",
                "label": "Dikey Termik Yükselim",
                "mode": "yukselim",
                "pos": [0.0, 0.0, 1.25],
                "shortDesc": "Isınıp hafifleyen hava sütunu dikey olarak hızla yükselir ve kuru adyabatik (−1,0 °C/100 m) biçimde soğur.",
            },
            {
                "id": "cb_ors_bulutu",
                "label": "Kümülonimbus (Cb) Örs Bulutu",
                "mode": "yukselim",
                "pos": [0.0, 0.0, 3.45],
                "shortDesc": "Güçlü dikey hava akımlarıyla 10–12 km yüksekliğe tırmanan, üstü örs biçimli fırtına ve şimşek bulutudur.",
            },
            {
                "id": "kirkikindi_yagisi",
                "label": "Yükselim (Kırkikindi) Yağışı",
                "mode": "yukselim",
                "pos": [0.0, -1.6, 1.85],
                "shortDesc": "Anadolu'da özellikle ikindi saatlerinde kısa süreli fakat şiddetli sağanak ve gök gürültüsüyle düşen konveksiyonel yağıştır.",
            },
        ],
    }


def export_web_data() -> Dict[str, object]:
    """Export 3-regime `sim_meta.json` + `sim_data.vdem` and verify every invariant."""
    t0 = time.perf_counter()
    os.makedirs(config.WEB_DATA_DIR, exist_ok=True)

    xs, ys, X, Y = config.make_grid_xy(WEB_NX, WEB_NY)
    ring_indices = build_perimeter_ring_indices(WEB_NX, WEB_NY)
    ring_arr = np.asarray(ring_indices, dtype=np.int64)

    # --- TERRAIN A: Orographic Live-Scalable Decomposition ---
    oro = config.evaluate_orographic_dem(X, Y, mountain_height_m=config.DEFAULT_MOUNTAIN_HEIGHT_M)
    z_base = oro["z_base"]
    zb_min = float(np.min(z_base))
    zb_max = float(np.max(z_base))
    oro_base_z_u16 = np.round(
        np.clip((z_base - zb_min) / max(zb_max - zb_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    ridge_norm = oro["ridge_norm"]
    oro_ridge_norm_u16 = np.round(np.clip(ridge_norm, 0.0, 1.0) * 65535.0).astype(np.uint16)

    oro_masks = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    oro_masks[:, :, 0] = np.round(np.clip(oro["sea_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_masks[:, :, 1] = np.round(np.clip(oro["windward_forest_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_masks[:, :, 2] = np.round(np.clip(oro["cliff_rock_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_masks[:, :, 3] = np.round(np.clip(oro["leeward_dry_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

    sed_thick_oro = np.clip((oro["z_terrain"] - oro["z_bedrock"]) / 0.50, 0.0, 1.0)
    oro_aux = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    oro_aux[:, :, 0] = np.round(np.clip(oro["alpine_crest_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_aux[:, :, 1] = np.round(np.clip(oro["snow_potential_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_aux[:, :, 2] = np.round(np.clip(oro["is_leeward"], 0.0, 1.0) * 255.0).astype(np.uint8)
    oro_aux[:, :, 3] = np.round(sed_thick_oro * 255.0).astype(np.uint8)

    # Store perimeter sediment cover thickness (z_terrain - z_bedrock) so cutaway wall bedrock
    # moves smoothly in sync with live 60 FPS mountain height scaling!
    oro_wall_sed_thick_f32 = (oro["z_terrain"] - oro["z_bedrock"]).ravel()[ring_arr].astype(np.float32)

    # --- TERRAIN B: Steppe / Frontal Plain ---
    pln = config.evaluate_plain_dem(X, Y)
    pz = pln["z_terrain"]
    pz_min = float(np.min(pz))
    pz_max = float(np.max(pz))
    plain_z_u16 = np.round(
        np.clip((pz - pz_min) / max(pz_max - pz_min, 1e-6), 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    plain_masks = np.empty((WEB_NY, WEB_NX, 4), dtype=np.uint8)
    plain_masks[:, :, 0] = np.round(np.clip(pln["steppe_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    plain_masks[:, :, 1] = np.round(np.clip(pln["hill_rock_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    plain_masks[:, :, 2] = np.round(np.clip(pln["agri_patch_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    plain_masks[:, :, 3] = np.round(np.clip(pln["town_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

    plain_wall_bedrock_f32 = pln["z_bedrock"].ravel()[ring_arr].astype(np.float32)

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

    _append_buf("oro_base_z_u16", oro_base_z_u16, {"zMin": round(zb_min, 6), "zMax": round(zb_max, 6)})
    _append_buf("oro_ridge_norm_u16", oro_ridge_norm_u16, {"rMin": 0.0, "rMax": 1.0})
    _append_buf("oro_masks_rgba_u8", oro_masks, {"channels": ["sea", "windward_forest", "cliff_rock", "leeward_dry"]})
    _append_buf("oro_aux_rgba_u8", oro_aux, {"channels": ["alpine_crest", "snow_potential", "is_leeward", "sed_thick"]})
    _append_buf("oro_wall_sed_thick_f32", oro_wall_sed_thick_f32)
    _append_buf("plain_z_u16", plain_z_u16, {"zMin": round(pz_min, 6), "zMax": round(pz_max, 6)})
    _append_buf("plain_masks_rgba_u8", plain_masks, {"channels": ["steppe", "hill_rock", "agri_patch", "town"]})
    _append_buf("plain_wall_bedrock_f32", plain_wall_bedrock_f32)

    with open(DATA_VDEM_PATH, "wb") as f_bin:
        for ch in chunks:
            f_bin.write(ch)

    legacy_bin = os.path.join(config.WEB_DATA_DIR, "sim_data.bin")
    if os.path.isfile(legacy_bin):
        os.remove(legacy_bin)

    # Central Y=0 transect arrays for instant 60 FPS live 2D SVG silhouette & exact JS probe height!
    mid_iy = WEB_NY // 2
    oro_transect_base = [round(float(v), 4) for v in z_base[mid_iy, :]]
    oro_transect_ridge = [round(float(v), 4) for v in ridge_norm[mid_iy, :]]
    plain_transect_z = [round(float(v), 4) for v in pz[mid_iy, :]]

    meta = {
        "version": "1.0.0",
        "curriculum": "9. Sınıf Coğrafya · 3. Ünite · COĞ.9.3.2",
        "title": "Yamaç–Cephe–Yükselim Yağışı ve Föhn Rüzgârı 3B Tüneli",
        "coordinateConvention": {
            "space": "geomorphic_right_handed_z_up",
            "threeJsMapping": "threeX = x, threeY = z, threeZ = -y",
            "verticalScale": "1 BU_Z = 800 m",
        },
        "bounds": {
            "xMin": config.X_MIN,
            "xMax": config.X_MAX,
            "yMin": config.Y_MIN,
            "yMax": config.Y_MAX,
            "blockBaseZ": config.BLOCK_BASE_Z,
            "seaLevelZ": config.SEA_LEVEL_Z,
            "metersPerBUZ": config.METERS_PER_BU_Z,
            "valleyFloorM": config.VALLEY_FLOOR_M,
            "valleyFloorZ": config.VALLEY_FLOOR_Z,
            "xCoast": config.X_COAST,
            "xCrest": config.X_CREST,
            "xValleyToe": config.X_VALLEY_TOE,
            "xFrontSurface": config.X_FRONT_SURFACE,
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
        "orographic": {
            "crestBaseZ": config._ORO_CREST_BASE_Z,
            "defaultParams": {"mountainHeightM": 2400.0, "seaTempC": 16.0, "humidityPct": 85.0},
            "defaultPhysics": config.evaluate_orographic_physics(2400.0, 16.0, 85.0),
            "fohnExtremePhysics": config.evaluate_orographic_physics(2800.0, 16.0, 88.0),
            "transectY0": {
                "xs": [round(float(v), 4) for v in xs],
                "zBaseBu": oro_transect_base,
                "ridgeNorm": oro_transect_ridge,
            },
            "props": config.get_orographic_props(),
        },
        "frontal": {
            "defaultParams": {"coldTempC": 4.0, "warmTempC": 22.0, "humidityPct": 82.0},
            "defaultPhysics": config.evaluate_frontal_physics(4.0, 22.0, 82.0),
            "frontX": config.X_FRONT_SURFACE,
        },
        "convective": {
            "defaultParams": {"groundTempC": 34.0, "humidityPct": 74.0},
            "defaultPhysics": config.evaluate_convective_physics(34.0, 74.0),
            "transectY0": {
                "xs": [round(float(v), 4) for v in xs],
                "zBu": plain_transect_z,
            },
        },
        "physicsConstants": {
            "dalrPerM": config.DALR_PER_M,
            "salrPerM": config.SALR_PER_M,
            "metersPerBUZ": config.METERS_PER_BU_Z,
            "valleyFloorM": config.VALLEY_FLOOR_M,
            "crestBaseZ": config._ORO_CREST_BASE_Z,
            "minMountainM": config.MIN_MOUNTAIN_HEIGHT_M,
            "maxMountainM": config.MAX_MOUNTAIN_HEIGHT_M,
            "xCoast": config.X_COAST,
            "xCrest": config.X_CREST,
            "xCrestAtY0": round(config.X_CREST + 0.55 * float(np.sin(-0.5)), 4),
            "xValleyToe": config.X_VALLEY_TOE,
            "xFrontSurface": config.X_FRONT_SURFACE,
        },
        "hotspots": _build_hotspots(),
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
        f"[export_web_data] Exported 3-regime {WEB_NX}x{WEB_NY} wind-tunnel DEM + thermodynamics in {elapsed:.2f}s:\n"
        f"  sim_meta.json : {os.path.getsize(META_JSON_PATH):,} bytes\n"
        f"  sim_data.vdem : {os.path.getsize(DATA_VDEM_PATH):,} bytes ({os.path.getsize(DATA_VDEM_PATH) / 1024:.1f} KB)\n"
        f"  Oro Z (2400m) : [{oro['z_terrain'].min():+.3f}, {oro['z_terrain'].max():+.3f}] BU | Plain Z: [{pz_min:+.3f}, {pz_max:+.3f}] BU"
    )
    return {
        "meta_bytes": os.path.getsize(META_JSON_PATH),
        "vdem_bytes": os.path.getsize(DATA_VDEM_PATH),
    }


if __name__ == "__main__":
    export_web_data()
