"""
export_web_data.py — Compact Binary + JSON Exporter for the Interactive 3D WebGL Simulation.

Evaluates the shared physical DEM geomorphology engine in `config.py` across all 33 steps
(u = k / 32, k = 0..32) and writes:
    - AKARSU_VADISI_SIMULASYONU/web/data/sim_meta.json
    - AKARSU_VADISI_SIMULASYONU/web/data/sim_data.vdem

All coordinates in both files use geomorphic right-handed Z-up units:
    X in [-10, +10] (flow -X upstream -> +X downstream)
    Y in [-7, +7]   (transverse valley width)
    Z               (elevation, block base at Z = -1.8 BU, 1 BU = 100 m)
Recommended Three.js Y-up mapping: (threeX = X, threeY = Z, threeZ = -Y).

Strictly adheres to standard Turkish geography terminology (gelişim / dönüşüm / süreç).
"""

from __future__ import annotations

import json
import math
import os
import re
import time
from typing import Dict, List, Tuple

import numpy as np

import config


# WebGL high-detail DEM grid (225 x 161 = 36,225 top verts; smooth Y-densification)
WEB_NX = 225
WEB_NY = 161

# Constant-topology water surface ribbon subdivisions
WATER_MAIN_NU = 180
WATER_CHUTE_NU = 36
WATER_OXBOW_NU = 72
WATER_NV = 9

# Flow centerline samples for 3D animated chevrons
FLOW_SAMPLES = 96

WEB_DATA_DIR = os.path.join(config.PROJECT_ROOT, "web", "data")
META_JSON_PATH = os.path.join(WEB_DATA_DIR, "sim_meta.json")
# Use .vdem (Valley DEM binary) instead of .bin so Windows download-manager browser hooks
# never intercept local HTTP fetch requests with HTTP 204 No Content.
DATA_BIN_PATH = os.path.join(WEB_DATA_DIR, "sim_data.vdem")


def make_web_grid_xy() -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (xs[WEB_NX], ys[WEB_NY], X[WEB_NY, WEB_NX], Y[WEB_NY, WEB_NX])."""
    xs = np.linspace(config.X_MIN, config.X_MAX, WEB_NX, dtype=np.float64)
    eta = np.linspace(-1.0, 1.0, WEB_NY, dtype=np.float64)
    ys = config.Y_MAX * (eta + config.Y_DENSIFY_ALPHA * (eta ** 3)) / (1.0 + config.Y_DENSIFY_ALPHA)
    X, Y = np.meshgrid(xs, ys, indexing="xy")
    return xs, ys, X, Y


def build_perimeter_ring_indices(nx: int, ny: int) -> List[int]:
    """Return CCW top-grid vertex indices around the 4 block walls (matches Blender winding)."""
    ring: List[int] = []
    # South edge (iy = 0, ix = 0..nx-2)
    for ix in range(nx - 1):
        ring.append(0 * nx + ix)
    # East / downstream edge (ix = nx-1, iy = 0..ny-2)
    for iy in range(ny - 1):
        ring.append(iy * nx + (nx - 1))
    # North edge (iy = ny-1, ix = nx-1..1)
    for ix in range(nx - 1, 0, -1):
        ring.append((ny - 1) * nx + ix)
    # West / upstream edge (ix = 0, iy = ny-1..1)
    for iy in range(ny - 1, 0, -1):
        ring.append(iy * nx + 0)
    return ring


def _clip_polyline_to_domain_x(
    x: np.ndarray, y: np.ndarray, psi: np.ndarray, x_min: float, x_max: float
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Clip a monotonic-at-ends river polyline cleanly to [x_min, x_max] with exact endpoint interp."""
    n = x.size
    # Find first and last index strictly inside [x_min, x_max]
    inside = np.where((x >= x_min) & (x <= x_max))[0]
    i0 = int(inside[0])
    i1 = int(inside[-1])

    pts_x = list(x[i0 : i1 + 1])
    pts_y = list(y[i0 : i1 + 1])
    pts_p = list(psi[i0 : i1 + 1])

    if i0 > 0 and x[i0] > x_min:
        t = (x_min - x[i0 - 1]) / max(x[i0] - x[i0 - 1], 1e-9)
        pts_x.insert(0, x_min)
        pts_y.insert(0, float(y[i0 - 1] + t * (y[i0] - y[i0 - 1])))
        pts_p.insert(0, float(psi[i0 - 1] + t * (psi[i0] - psi[i0 - 1])))
    if i1 < n - 1 and x[i1] < x_max:
        t = (x_max - x[i1]) / max(x[i1 + 1] - x[i1], 1e-9)
        pts_x.append(x_max)
        pts_y.append(float(y[i1] + t * (y[i1 + 1] - y[i1])))
        pts_p.append(float(psi[i1] + t * (psi[i1 + 1] - psi[i1])))

    return np.asarray(pts_x, dtype=np.float64), np.asarray(pts_y, dtype=np.float64), np.asarray(pts_p, dtype=np.float64)


def _resample_with_psi(
    x: np.ndarray, y: np.ndarray, psi: np.ndarray, n_samples: int
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Uniformly resample (x, y, psi) by arc length to `n_samples` points."""
    ds = np.hypot(np.diff(x), np.diff(y))
    s_orig = np.concatenate([[0.0], np.cumsum(ds)])
    total = float(s_orig[-1])
    s_new = np.linspace(0.0, total, n_samples, dtype=np.float64)
    rx = np.interp(s_new, s_orig, x)
    ry = np.interp(s_new, s_orig, y)
    rpsi = np.interp(s_new, s_orig, psi)
    step = total / float(max(n_samples - 1, 1))
    rtheta = np.arctan2(np.gradient(ry, step), np.gradient(rx, step))
    return rx, ry, s_new, rtheta, rpsi


def _build_ribbon_vertices(
    rx: np.ndarray,
    ry: np.ndarray,
    rtheta: np.ndarray,
    u: float,
    half_w_scale: float,
    z_surface_fn,
    sink_offset: np.ndarray,
) -> np.ndarray:
    """Build (nu, nv, 4) float32 array of [x, y, z, water_depth] for a water surface ribbon."""
    nu = rx.size
    nv = WATER_NV
    half_w, _, _ = config.channel_params(u)
    w_span = half_w * half_w_scale

    # Bank-to-bank parameter v in [-1, +1] (v=0 -> -N right bank, v=1 -> +N left bank)
    v_lin = np.linspace(-1.0, 1.0, nv, dtype=np.float64)
    nx = -np.sin(rtheta)
    ny = np.cos(rtheta)

    # Grid of ribbon vertex coordinates (nu, nv)
    gx = rx[:, None] + (w_span * v_lin[None, :]) * nx[:, None]
    gy = ry[:, None] + (w_span * v_lin[None, :]) * ny[:, None]

    # Keep ends clipped cleanly at block X bounds so water never protrudes past stratigraphic walls
    gx = np.clip(gx, config.X_MIN, config.X_MAX)
    gy = np.clip(gy, config.Y_MIN, config.Y_MAX)

    gz_surf = z_surface_fn(gx)
    gz = gz_surf - sink_offset[:, None]

    # Evaluate true underlying terrain bed depth for physically exact Beer-Lambert water shading
    fld = config.evaluate_terrain_field(gx, gy, u)
    depth = np.maximum(gz_surf - fld["z_terrain"], 0.0)
    # Zero depth when ribbon section is tucked underground
    depth = np.where(sink_offset[:, None] > 0.15, 0.0, depth)

    out = np.empty((nu, nv, 4), dtype=np.float32)
    out[:, :, 0] = gx.astype(np.float32)
    out[:, :, 1] = gy.astype(np.float32)
    out[:, :, 2] = gz.astype(np.float32)
    out[:, :, 3] = depth.astype(np.float32)
    return out


def _build_static_ribbon_uv(nu: int, nv: int, approx_arc_len: float) -> np.ndarray:
    """Build static (nu, nv, 2) float32 UV coordinates: U = arc_length_BU, V = 0..1 bank-to-bank."""
    u_arr = np.linspace(0.0, approx_arc_len, nu, dtype=np.float32)
    v_arr = np.linspace(0.0, 1.0, nv, dtype=np.float32)
    U, V = np.meshgrid(u_arr, v_arr, indexing="ij")
    uv = np.empty((nu, nv, 2), dtype=np.float32)
    uv[:, :, 0] = U
    uv[:, :, 1] = V
    return uv


HOTSPOT_DEFINITIONS = [
    {
        "id": "v_valley_wall",
        "label": "V Profilli Vadi",
        "stages": [1],
        "primaryStage": 1,
        "shortDesc": "Derine aşındırmanın baskın olduğu gençlik aşamasında dik yamaçlı, dar tabanlı çentik vadi.",
    },
    {
        "id": "vertical_incision",
        "label": "Derine Aşındırma",
        "stages": [1],
        "primaryStage": 1,
        "shortDesc": "Yüksek yatak eğimi nedeniyle akarsuyun tabanını düşey yönde hızla kazması.",
    },
    {
        "id": "lateral_erosion",
        "label": "Yana Aşındırma",
        "stages": [2],
        "primaryStage": 2,
        "shortDesc": "Eğimin azalmasıyla akarsuyun yamaç eteklerini yanlara doğru aşındırarak salınıma başlaması.",
    },
    {
        "id": "widening_floor",
        "label": "Genişleyen Vadi Tabanı",
        "stages": [2],
        "primaryStage": 2,
        "shortDesc": "Yana aşındırma ve ilk alüvyon birikimiyle vadi tabanının düzleşip genişlemesi.",
    },
    {
        "id": "meander_bend",
        "label": "Menderes",
        "stages": [3, 4],
        "primaryStage": 3,
        "shortDesc": "Eğimin iyice azaldığı olgunluk aşamasında akarsuyun çizdiği belirgin S-biçimli büklümler.",
    },
    {
        "id": "cut_bank",
        "label": "Dış Kıyı – Aşındırma (Çarpak)",
        "stages": [3, 4],
        "primaryStage": 3,
        "shortDesc": "Akım hızının en yüksek olduğu dış bükey kıyıda oluşan dik aşındırma şevi.",
    },
    {
        "id": "point_bar",
        "label": "İç Kıyı – Birikme (Yığınak)",
        "stages": [3, 4],
        "primaryStage": 3,
        "shortDesc": "Akım hızının düştüğü iç kıyıda kum ve çakılların birikmesiyle gelişen yatık kıyı barı.",
    },
    {
        "id": "floodplain",
        "label": "Taşkın Ovası",
        "stages": [4],
        "primaryStage": 4,
        "shortDesc": "Akarsuyun yanal göçü ve taşkınlarla kalın alüvyon örtüsü oluşturduğu geniş düz vadi tabanı.",
    },
    {
        "id": "alluvium",
        "label": "Alüvyon Birikimi",
        "stages": [4],
        "primaryStage": 4,
        "shortDesc": "Taşkın ovası ve kopan menderes boynundaki tıkaçlarda biriken taşınmış kum, mil ve çakıl örtüsü.",
    },
    {
        "id": "oxbow_lake",
        "label": "Menderes Gölü (Kopuk Menderes)",
        "stages": [4],
        "primaryStage": 4,
        "shortDesc": "Boyun kopması ve alüvyon tıkaçlarıyla ana yataktan ayrılan yay biçimli durgun göl.",
    },
]


def export_web_data() -> Dict[str, object]:
    """Generate `web/data/sim_meta.json` and `web/data/sim_data.vdem` and verify all invariants."""
    t0 = time.perf_counter()
    os.makedirs(WEB_DATA_DIR, exist_ok=True)

    xs, ys, X, Y = make_web_grid_xy()
    num_steps = config.NUM_SHAPE_STEPS
    ring_indices = build_perimeter_ring_indices(WEB_NX, WEB_NY)
    ring_arr = np.asarray(ring_indices, dtype=np.int64)
    n_ring = len(ring_indices)

    # Pre-allocate per-step arrays
    z_terrain_all = np.empty((num_steps, WEB_NY, WEB_NX), dtype=np.float64)
    masks_rgba_all = np.empty((num_steps, WEB_NY, WEB_NX, 4), dtype=np.uint8)
    aux_rgba_all = np.empty((num_steps, WEB_NY, WEB_NX, 4), dtype=np.uint8)
    wall_bedrock_all = np.empty((num_steps, n_ring), dtype=np.float32)

    water_main_all = np.empty((num_steps, WATER_MAIN_NU, WATER_NV, 4), dtype=np.float32)
    water_chute_all = np.empty((num_steps, WATER_CHUTE_NU, WATER_NV, 4), dtype=np.float32)
    water_oxbow_all = np.empty((num_steps, WATER_OXBOW_NU, WATER_NV, 4), dtype=np.float32)

    telemetry_list: List[Dict[str, object]] = []
    cross_section_steps: List[Dict[str, object]] = []
    flow_centerlines: List[List[List[float]]] = []
    erosion_arrows: List[List[Dict[str, float]]] = []
    hotspot_positions: List[Dict[str, List[float]]] = []

    chute_alphas: List[float] = []
    plug_alphas: List[float] = []
    oxbow_alphas: List[float] = []

    sec_x = np.full_like(ys, config.X_SECTION)
    min_active_water_clr = 1e9
    min_oxbow_depth_s4 = 1e9

    # Static DEM helper channels (gully + terrace presence)
    static_dem = config._compute_static_dem_fields(X, Y)
    static_dem_rg = np.empty((WEB_NY, WEB_NX, 2), dtype=np.uint8)
    static_dem_rg[:, :, 0] = np.round(np.clip(static_dem["gully_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
    static_dem_rg[:, :, 1] = np.round(np.clip(static_dem["terrace_presence"], 0.0, 1.0) * 255.0).astype(np.uint8)

    for k in range(num_steps):
        u = config.SHAPE_KEY_U_VALUES[k]
        fld = config.evaluate_terrain_field(X, Y, u)
        cl = config.compute_centerline(u)

        z_terrain_all[k] = fld["z_terrain"]

        # Primary 4-channel masks: R=erosion, G=deposition, B=floodplain, A=wetness
        masks_rgba_all[k, :, :, 0] = np.round(np.clip(fld["erosion_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
        masks_rgba_all[k, :, :, 1] = np.round(np.clip(fld["deposition_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
        masks_rgba_all[k, :, :, 2] = np.round(np.clip(fld["floodplain_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
        masks_rgba_all[k, :, :, 3] = np.round(np.clip(fld["wetness_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

        # Auxiliary 4-channel masks: R=oxbow, G=plug, B=in_active_channel, A=rock_slope
        aux_rgba_all[k, :, :, 0] = np.round(np.clip(fld["oxbow_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
        aux_rgba_all[k, :, :, 1] = np.round(np.clip(fld["plug_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)
        aux_rgba_all[k, :, :, 2] = fld["in_active_channel"].astype(np.uint8) * 255
        aux_rgba_all[k, :, :, 3] = np.round(np.clip(fld["rock_slope_mask"], 0.0, 1.0) * 255.0).astype(np.uint8)

        # Exact bedrock elevation along perimeter walls
        wall_bedrock_all[k] = fld["z_bedrock"].ravel()[ring_arr].astype(np.float32)

        chute_a = float(cl["chute_alpha"])
        plug_a = float(cl["plug_alpha"])
        oxbow_a = float(cl["oxbow_alpha"])
        chute_alphas.append(round(chute_a, 4))
        plug_alphas.append(round(plug_a, 4))
        oxbow_alphas.append(round(oxbow_a, 4))

        # --- Water Ribbon A: Main Kinoshita channel ---
        cx_clip, cy_clip, cpsi_clip = _clip_polyline_to_domain_x(
            cl["x"], cl["y"], cl["psi_p"], config.X_MIN, config.X_MAX
        )
        rx_m, ry_m, _, rth_m, rpsi_m = _resample_with_psi(cx_clip, cy_clip, cpsi_clip, WATER_MAIN_NU)
        # During plug_alpha: 0 -> 1, sink abandoned loop arc cleanly inside the rising plugs & below oxbow bed!
        loop_hide = 1.0 - config.smootherstep(0.76 * math.pi, 0.85 * math.pi, np.abs(rpsi_m))
        sink_main = (0.36 * plug_a) * loop_hide
        water_main_all[k] = _build_ribbon_vertices(
            rx_m, ry_m, rth_m, u,
            half_w_scale=1.06,
            z_surface_fn=lambda gx: config.water_surface_z(gx, u),
            sink_offset=sink_main,
        )

        # --- Water Ribbon B: Stage-4 Neck Cutoff Chute ---
        rx_c, ry_c, _, rth_c, _ = config.resample_polyline(cl["chute_x"], cl["chute_y"], WATER_CHUTE_NU)
        sink_chute = np.full(WATER_CHUTE_NU, 0.38 * (1.0 - chute_a), dtype=np.float64)
        water_chute_all[k] = _build_ribbon_vertices(
            rx_c, ry_c, rth_c, u,
            half_w_scale=1.02,
            z_surface_fn=lambda gx: config.water_surface_z(gx, u),
            sink_offset=sink_chute,
        )

        # --- Water Ribbon C: Stage-4 Detached Oxbow Lake ---
        rx_o, ry_o, _, rth_o, _ = config.resample_polyline(cl["oxbow_x"], cl["oxbow_y"], WATER_OXBOW_NU)
        z_ox_const = config.oxbow_water_z(u)
        # Gently taper ends slightly inward so lake tips tuck cleanly under sandy plugs
        t_ox = np.linspace(0.0, 1.0, WATER_OXBOW_NU)
        end_drop = 0.08 * (1.0 - np.sin(math.pi * t_ox) ** 0.35)
        sink_ox = 0.38 * (1.0 - oxbow_a) + end_drop
        water_oxbow_all[k] = _build_ribbon_vertices(
            rx_o, ry_o, rth_o, u,
            half_w_scale=0.98,
            z_surface_fn=lambda gx, zc=z_ox_const: np.full_like(gx, zc, dtype=np.float64),
            sink_offset=sink_ox,
        )

        # Verify active centerline clearance & Stage 4 oxbow depth
        mid_v = WATER_NV // 2
        if plug_a < 0.5:
            min_active_water_clr = min(min_active_water_clr, float(np.min(water_main_all[k, :, mid_v, 3])))
        else:
            # Check upstream/downstream non-loop parts + chute
            non_loop = loop_hide < 0.05
            clr_m = float(np.min(water_main_all[k, non_loop, mid_v, 3]))
            clr_c = float(np.min(water_chute_all[k, :, mid_v, 3]))
            min_active_water_clr = min(min_active_water_clr, clr_m, clr_c)
        if k == num_steps - 1:
            min_oxbow_depth_s4 = float(np.min(water_oxbow_all[k, 4:-4, mid_v, 3]))

        # --- Telemetry ---
        telemetry_list.append(config.compute_geomorphic_telemetry(u))

        # --- A-A' Cross-Section Profile ---
        f_sec = config.evaluate_terrain_field(sec_x, ys, u)
        z_w_sec = float(config.water_surface_z(config.X_SECTION, u))
        wet_sec = f_sec["z_terrain"] < z_w_sec
        tr = np.diff(wet_sec.astype(int))
        starts = np.where(tr == 1)[0] + 1
        ends = np.where(tr == -1)[0]
        basins = [
            [round(float(ys[a]), 3), round(float(ys[b]), 3)]
            for a, b in zip(starts, ends)
        ]
        cross_section_steps.append({
            "zTerrain": [round(float(v), 4) for v in f_sec["z_terrain"]],
            "zBedrock": [round(float(v), 4) for v in f_sec["z_bedrock"]],
            "zWater": round(z_w_sec, 4),
            "zOxbowWater": round(z_ox_const, 4),
            "oxbowAlpha": round(oxbow_a, 4),
            "wetBasins": basins,
        })

        # --- Active Flow Centerline for 3D Chevrons (96 pts, strictly inside [-9.8, +9.8], zero in oxbow!) ---
        in_flow = (cl["active_x"] >= config.X_MIN + 0.15) & (cl["active_x"] <= config.X_MAX - 0.15)
        fx, fy, fs_arc, fth, _ = config.resample_polyline(
            cl["active_x"][in_flow], cl["active_y"][in_flow], FLOW_SAMPLES
        )
        fz = config.water_surface_z(fx, u) + 0.032
        flow_centerlines.append([
            [round(float(fx[i]), 4), round(float(fy[i]), 4), round(float(fz[i]), 4), round(float(fth[i]), 4), round(float(fs_arc[i]), 4)]
            for i in range(FLOW_SAMPLES)
        ])

        # --- Cut-Bank 3D Erosion Arrow Sites ---
        sites = config.get_cut_bank_sites(u)
        erosion_arrows.append([
            {
                "bendId": int(s["bend_id"]),
                "x": round(float(s["x"]), 4),
                "y": round(float(s["y"]), 4),
                "z": round(float(s["z"]), 4),
                "nx": round(float(s["nx"]), 4),
                "ny": round(float(s["ny"]), 4),
                "strength": round(float(s["strength"]), 4),
            }
            for s in sites
        ])

        # --- 3D Educational Hotspot Anchor Positions ---
        anch = config.get_feature_anchors(u)
        hotspot_positions.append({
            key: [round(float(pt[0]), 4), round(float(pt[1]), 4), round(float(pt[2]), 4)]
            for key, pt in anch.items()
        })

    # Verify strict geometric water-clearance invariants before writing binary
    assert min_active_water_clr > 0.14, f"Active water clearance too low: {min_active_water_clr}"
    assert min_oxbow_depth_s4 > 0.14, f"Stage 4 oxbow depth too low: {min_oxbow_depth_s4}"

    # Quantize terrain Z to uint16 over global [z_min, z_max] (~0.00009 BU = 9 mm precision!)
    z_min = float(np.min(z_terrain_all))
    z_max = float(np.max(z_terrain_all))
    z_span = max(z_max - z_min, 1e-6)
    terrain_z_u16 = np.round(
        np.clip((z_terrain_all - z_min) / z_span, 0.0, 1.0) * 65535.0
    ).astype(np.uint16)

    # Static water UVs
    uv_main = _build_static_ribbon_uv(WATER_MAIN_NU, WATER_NV, approx_arc_len=28.0)
    uv_chute = _build_static_ribbon_uv(WATER_CHUTE_NU, WATER_NV, approx_arc_len=3.2)
    uv_oxbow = _build_static_ribbon_uv(WATER_OXBOW_NU, WATER_NV, approx_arc_len=11.0)

    # Pack all buffers sequentially into sim_data.bin with strict 4-byte alignment
    buffers_meta: Dict[str, Dict[str, object]] = {}
    chunks: List[bytes] = []
    offset = 0

    def _append_buffer(name: str, arr: np.ndarray, extra: Dict[str, object] | None = None) -> None:
        nonlocal offset
        arr_le = np.ascontiguousarray(arr)
        raw = arr_le.tobytes()
        pad = (4 - (len(raw) % 4)) % 4
        entry: Dict[str, object] = {
            "byteOffset": offset,
            "byteLength": len(raw),
            "dtype": str(arr_le.dtype),
            "shape": list(arr_le.shape),
        }
        if extra:
            entry.update(extra)
        buffers_meta[name] = entry
        chunks.append(raw)
        if pad:
            chunks.append(b"\x00" * pad)
        offset += len(raw) + pad

    _append_buffer("terrain_z_u16", terrain_z_u16, {"zMin": round(z_min, 6), "zMax": round(z_max, 6)})
    _append_buffer("masks_rgba_u8", masks_rgba_all, {"channels": ["erosion", "deposition", "floodplain", "wetness"]})
    _append_buffer("aux_rgba_u8", aux_rgba_all, {"channels": ["oxbow", "plug", "in_active_channel", "rock_slope"]})
    _append_buffer("static_dem_rg_u8", static_dem_rg, {"channels": ["gully_mask", "terrace_presence"]})
    _append_buffer("wall_bedrock_f32", wall_bedrock_all)
    _append_buffer("water_main_xyzd_f32", water_main_all, {"nu": WATER_MAIN_NU, "nv": WATER_NV})
    _append_buffer("water_main_uv_f32", uv_main, {"nu": WATER_MAIN_NU, "nv": WATER_NV})
    _append_buffer("water_chute_xyzd_f32", water_chute_all, {"nu": WATER_CHUTE_NU, "nv": WATER_NV})
    _append_buffer("water_chute_uv_f32", uv_chute, {"nu": WATER_CHUTE_NU, "nv": WATER_NV})
    _append_buffer("water_oxbow_xyzd_f32", water_oxbow_all, {"nu": WATER_OXBOW_NU, "nv": WATER_NV})
    _append_buffer("water_oxbow_uv_f32", uv_oxbow, {"nu": WATER_OXBOW_NU, "nv": WATER_NV})

    with open(DATA_BIN_PATH, "wb") as f_bin:
        for ch in chunks:
            f_bin.write(ch)

    # Clean up legacy .bin file if present so dist/data/ has no redundant 13 MB copy
    legacy_bin = os.path.join(WEB_DATA_DIR, "sim_data.bin")
    if os.path.isfile(legacy_bin):
        os.remove(legacy_bin)

    # Geomorphic-space camera presets (Three.js maps (X, Y, Z) -> (X, Z, -Y))
    ox_anchor = hotspot_positions[-1]["oxbow_lake"]
    cb_anchor = hotspot_positions[21]["cut_bank"]
    pb_anchor = hotspot_positions[21]["point_bar"]
    meander_mid = [
        round(0.5 * (cb_anchor[0] + pb_anchor[0]), 3),
        round(0.5 * (cb_anchor[1] + pb_anchor[1]), 3),
        round(0.5 * (cb_anchor[2] + pb_anchor[2]), 3),
    ]

    meta = {
        "version": "2.0.0",
        "title": "Akarsu Vadisinin Gelişimi — 3B Etkileşimli Jeomorfoloji Simülasyonu",
        "coordinateConvention": {
            "space": "geomorphic_right_handed_z_up",
            "threeJsMapping": "threeX = x, threeY = z, threeZ = -y",
            "flowDirection": "-X (memba) -> +X (mansap)",
            "scale": "1 BU = 100 m (2000 m x 1400 m)",
        },
        "bounds": {
            "xMin": config.X_MIN,
            "xMax": config.X_MAX,
            "yMin": config.Y_MIN,
            "yMax": config.Y_MAX,
            "blockBaseZ": config.BLOCK_BASE_Z,
            "metersPerBU": config.METERS_PER_BU,
            "xSection": config.X_SECTION,
        },
        "grid": {
            "nx": WEB_NX,
            "ny": WEB_NY,
            "numSteps": num_steps,
            "xs": [round(float(v), 5) for v in xs],
            "ys": [round(float(v), 5) for v in ys],
            "perimeterRingIndices": ring_indices,
        },
        "uValues": [round(float(v), 6) for v in config.SHAPE_KEY_U_VALUES],
        "stageAnchors": {
            "1": round(config.STAGE_U[1], 6),
            "2": round(config.STAGE_U[2], 6),
            "3": round(config.STAGE_U[3], 6),
            "4": round(config.STAGE_U[4], 6),
        },
        "stages": [
            {"id": 1, "u": round(config.STAGE_U[1], 6), "short": "1. Gençlik", "title": "Gençlik Aşaması — V Profilli Vadi"},
            {"id": 2, "u": round(config.STAGE_U[2], 6), "short": "2. Geçiş", "title": "Geçiş Aşaması — Yana Aşındırma"},
            {"id": 3, "u": round(config.STAGE_U[3], 6), "short": "3. Olgunluk", "title": "Olgunluk Aşaması — Menderesli Vadi"},
            {"id": 4, "u": round(config.STAGE_U[4], 6), "short": "4. İleri Gelişim", "title": "İleri Gelişim — Taşkın Ovası ve Menderes Gölü"},
        ],
        "binaryFile": "sim_data.vdem",
        "binaryByteLength": offset,
        "buffers": buffers_meta,
        "water": {
            "main": {"nu": WATER_MAIN_NU, "nv": WATER_NV},
            "chute": {"nu": WATER_CHUTE_NU, "nv": WATER_NV},
            "oxbow": {"nu": WATER_OXBOW_NU, "nv": WATER_NV},
            "chuteAlpha": chute_alphas,
            "plugAlpha": plug_alphas,
            "oxbowAlpha": oxbow_alphas,
        },
        "telemetry": telemetry_list,
        "crossSectionAA": {
            "x": config.X_SECTION,
            "ys": [round(float(v), 4) for v in ys],
            "steps": cross_section_steps,
        },
        "flowCenterlines": flow_centerlines,
        "erosionArrows": erosion_arrows,
        "hotspots": {
            "definitions": HOTSPOT_DEFINITIONS,
            "positionsPerStep": hotspot_positions,
        },
        "cameraPresets": {
            "isometric": {"position": [16.8, -19.2, 13.8], "target": [0.4, 0.2, 0.3], "fov": 38},
            "top": {"position": [0.0, -0.4, 24.5], "target": [0.0, 0.0, 0.2], "fov": 38},
            "oxbow": {"position": [ox_anchor[0] + 3.2, ox_anchor[1] - 6.8, 5.2], "target": [ox_anchor[0], ox_anchor[1] - 0.6, 0.0], "fov": 36},
            "meander": {"position": [meander_mid[0] + 4.4, meander_mid[1] - 7.8, 5.4], "target": meander_mid, "fov": 36},
            "section": {"position": [22.5, -2.2, 3.2], "target": [6.0, 0.0, 0.2], "fov": 34},
        },
        "colorsHex": config.COLORS_HEX,
    }

    meta_str = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))

    # Zero-tolerance terminology check before writing!
    bad_hits = re.findall(r"evri[ml]", meta_str, flags=re.IGNORECASE)
    if bad_hits:
        raise RuntimeError(f"Forbidden terminology detected in sim_meta.json: {bad_hits}")

    with open(META_JSON_PATH, "w", encoding="utf-8") as f_json:
        f_json.write(meta_str)

    elapsed = time.perf_counter() - t0
    summary = {
        "meta_path": META_JSON_PATH,
        "meta_bytes": os.path.getsize(META_JSON_PATH),
        "bin_path": DATA_BIN_PATH,
        "bin_bytes": os.path.getsize(DATA_BIN_PATH),
        "z_min": round(z_min, 4),
        "z_max": round(z_max, 4),
        "min_active_water_clr": round(min_active_water_clr, 4),
        "min_oxbow_depth_s4": round(min_oxbow_depth_s4, 4),
        "elapsed_s": round(elapsed, 2),
    }
    print(
        f"[export_web_data] Exported {WEB_NX}x{WEB_NY} x {num_steps} steps in {elapsed:.2f}s:\n"
        f"  sim_meta.json : {summary['meta_bytes']:,} bytes\n"
        f"  sim_data.vdem : {summary['bin_bytes']:,} bytes ({summary['bin_bytes'] / (1024 * 1024):.2f} MB)\n"
        f"  terrain Z     : [{z_min:+.3f}, {z_max:+.3f}] BU\n"
        f"  min(Zw-Zbed)  : {min_active_water_clr:+.4f} BU | Stage-4 oxbow min_depth: {min_oxbow_depth_s4:+.4f} BU"
    )
    return summary


if __name__ == "__main__":
    export_web_data()
