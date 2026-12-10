"""
urban_industrial.py — 3D Organized Industrial Zone & Urban Residential Basin Settlement.

Builds all grounded architectural, infrastructure, and urban greenery geometry inside
`COL_UrbanIndustrial` for CANAK_VADI_TERSELME_SIMULASYONU (COĞ.11.5.5):
1. Organized Industrial Zone (Sanayi Bölgesi, X in [-2.85, -0.40]):
   - Grounded concrete OIZ yard apron seated solidly onto `z_terrain`.
   - 4 tall tapered industrial smokestacks (`Industrial_Smokestack_0..3`) with ICAO red/white
     aviation warning bands, recessed soot-darkened inner flues, crown collars, and heavy
     foundation plinths.
   - 2 hollow hyperbolic cooling towers (`Industrial_CoolingTower_0..1`) with true two-branch
     hyperboloid shells, rolled rims, shadowed interior throat cavities, and concrete plinths.
   - 6 sawtooth north-light factory halls (`Industrial_Factory_Halls`) with sloped corrugated
     metal roofs, glowing night-shift glazed skylight strips, and clerestory ribbons.
   - 4 cylindrical storage silos + overhead connecting pipe catwalks (`Industrial_Silos`).
2. Basin Road & Boulevard Network (`Basin_Road_Network` + `Basin_Avenue_Lights`):
   - Staggered non-Z-fighting asphalt boulevard, neighborhood streets, and industrial service road.
   - Warm glowing boulevard streetlamp luminaires intensifying during Stage 2–3 dusk/dawn.
3. Urban Residential Settlement (`Urban_City_Blocks`, X in [+0.20, +3.45]):
   - 43 deterministic mid-rise residential & civic blocks grounded solidly below `min(corner_z)`
     with varied facades (`Mat_Urban_Building_A` / `Mat_Urban_Building_B`), architectural
     parapet/penthouse rooftops (`Mat_Urban_Roof`), and multi-story window strips blending
     emissive evening/night windows (`Mat_Urban_Window_Emissive`) with unlit glazing.
4. Green Buffer Park & Urban Trees (`Urban_Park_Belt`):
   - Park lawn strips north & south of the main boulevard separating industry from city,
     populated with sculptural multi-tiered park & civic-plaza trees (`Mat_Urban_Park`).

Compatible with Blender 5.3.1 (zero deprecated mesh APIs; Slotted Actions safe).
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import config


# =============================================================================
# 1. COLLECTION & MATERIAL HELPERS (BLENDER 5.3.1 SAFE)
# =============================================================================

def _get_or_create_collection(name: str) -> bpy.types.Collection:
    """Return existing collection `name` or create and link it to the active scene."""
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    elif col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    return col


def _clear_collection(col: bpy.types.Collection) -> None:
    """Idempotently remove all objects in `col` and purge their unreferenced meshes."""
    meshes_to_check: List[bpy.types.Mesh] = []
    for obj in list(col.objects):
        if obj.type == "MESH" and obj.data is not None:
            meshes_to_check.append(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)
    for md in meshes_to_check:
        if md.users == 0:
            bpy.data.meshes.remove(md)


def _get_or_create_material(
    name: str,
    rgba: Tuple[float, float, float, float],
    roughness: float = 0.72,
    metallic: float = 0.0,
    emission_rgba: Optional[Tuple[float, float, float, float]] = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Fetch final PBR material built by `materials.py` or create a clean Blender 5.3.1 fallback."""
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
        mt = bsdf.inputs.get("Metallic")
        if mt is not None:
            mt.default_value = metallic
        if emission_strength > 0.0:
            ec = bsdf.inputs.get("Emission Color")
            es = bsdf.inputs.get("Emission Strength")
            if ec is not None:
                ec.default_value = emission_rgba or rgba
            if es is not None:
                es.default_value = emission_strength
    return mat


def _resolve_materials() -> Dict[str, bpy.types.Material]:
    """Resolve all 12 locked urban/industrial material names with safe fallbacks."""
    m = config.MAT_NAMES
    c = config.COLORS_LINEAR
    return {
        "factory_concrete": _get_or_create_material(
            m["factory_concrete"], c["factory_concrete"], roughness=0.82
        ),
        "cooling_tower": (
            bpy.data.materials.get("Mat_CoolingTower")
            or _get_or_create_material(m["factory_concrete"], c["factory_concrete"], roughness=0.82)
        ),
        "factory_roof": _get_or_create_material(
            m["factory_roof"], c["factory_roof"], roughness=0.58, metallic=0.32
        ),
        "smokestack_red": _get_or_create_material(
            m["smokestack_red"], c["stack_red"], roughness=0.52
        ),
        "smokestack_white": _get_or_create_material(
            m["smokestack_white"], c["stack_white"], roughness=0.56
        ),
        "smokestack_flue": _get_or_create_material(
            m["smokestack_flue"], (0.018, 0.017, 0.017, 1.0), roughness=0.92
        ),
        "industrial_steel": _get_or_create_material(
            m["industrial_steel"], (0.36, 0.39, 0.43, 1.0), roughness=0.40, metallic=0.65
        ),
        "road_asphalt": _get_or_create_material(
            m["road_asphalt"], c["urban_asphalt"], roughness=0.84
        ),
        "urban_building_a": _get_or_create_material(
            m["urban_building_a"], c["city_warm_a"], roughness=0.78
        ),
        "urban_building_b": _get_or_create_material(
            m["urban_building_b"], c["city_warm_b"], roughness=0.80
        ),
        "urban_roof": _get_or_create_material(
            m["urban_roof"], (0.28, 0.24, 0.22, 1.0), roughness=0.74
        ),
        "urban_window": _get_or_create_material(
            m["urban_window"],
            (0.08, 0.10, 0.13, 1.0),
            roughness=0.22,
            emission_rgba=c["window_glow"],
            emission_strength=2.2,
        ),
        "urban_park": _get_or_create_material(
            m["urban_park"], c["urban_park"], roughness=0.86
        ),
    }


def _min_footprint_z(cx: float, cy: float, half_w: float, half_d: float) -> float:
    """Sample terrain Z at center + 4 corners so foundations plunge cleanly below lowest ground."""
    xs = np.array([cx, cx - half_w, cx + half_w, cx - half_w, cx + half_w], dtype=np.float64)
    ys = np.array([cy, cy - half_d, cy - half_d, cy + half_d, cy + half_d], dtype=np.float64)
    zs = config.evaluate_basin_dem(xs, ys)["z_terrain"]
    return float(np.min(zs))


def _finalize_bmesh_object(
    bm: bmesh.types.BMesh,
    name: str,
    col: bpy.types.Collection,
    mat_list: Sequence[bpy.types.Material],
) -> bpy.types.Object:
    """Convert `bm` into a linked Blender object with clean outward normals and materials."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for mat in mat_list:
        mesh.materials.append(mat)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


# =============================================================================
# 2. GEOMETRY PRIMITIVE BUILDERS (BMESH)
# =============================================================================

def _add_oriented_box(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    w: float,
    d: float,
    rot_z: float = 0.0,
    mat_idx: int = 0,
    mat_top_idx: Optional[int] = None,
) -> None:
    """Append a rotated axis-aligned rectangular prism to `bm` with optional separate roof material."""
    hw = 0.5 * w
    hd = 0.5 * d
    ca = math.cos(rot_z)
    sa = math.sin(rot_z)

    def _pt(lx: float, ly: float, z: float) -> Tuple[float, float, float]:
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z)

    v = [
        bm.verts.new(_pt(-hw, -hd, z0)),
        bm.verts.new(_pt(+hw, -hd, z0)),
        bm.verts.new(_pt(+hw, +hd, z0)),
        bm.verts.new(_pt(-hw, +hd, z0)),
        bm.verts.new(_pt(-hw, -hd, z1)),
        bm.verts.new(_pt(+hw, -hd, z1)),
        bm.verts.new(_pt(+hw, +hd, z1)),
        bm.verts.new(_pt(-hw, +hd, z1)),
    ]
    top_m = mat_idx if mat_top_idx is None else mat_top_idx
    face_specs = (
        ((v[0], v[3], v[2], v[1]), mat_idx),  # bottom (-Z)
        ((v[4], v[5], v[6], v[7]), top_m),    # top (+Z)
        ((v[0], v[1], v[5], v[4]), mat_idx),  # -Y facade
        ((v[2], v[3], v[7], v[6]), mat_idx),  # +Y facade
        ((v[0], v[4], v[7], v[3]), mat_idx),  # -X facade
        ((v[1], v[2], v[6], v[5]), mat_idx),  # +X facade
    )
    for verts_f, mi in face_specs:
        f = bm.faces.new(verts_f)
        f.material_index = mi
        f.smooth = False


def _add_lathe_rings(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    ring_specs: Sequence[Tuple[float, float]],
    band_mats: Sequence[int],
    band_smooth: Sequence[bool],
    segments: int = 28,
    cap_bottom: bool = True,
    cap_top: bool = False,
    cap_bottom_mat: int = 0,
    cap_top_mat: int = 0,
) -> None:
    """Build a revolved solid/shell from `(z, radius)` rings with per-band materials & shading."""
    angles = [2.0 * math.pi * j / float(segments) for j in range(segments)]
    cos_a = [math.cos(a) for a in angles]
    sin_a = [math.sin(a) for a in angles]

    rings: List[List[bmesh.types.BMVert]] = []
    for rz, rr in ring_specs:
        ring = [bm.verts.new((cx + rr * cos_a[j], cy + rr * sin_a[j], rz)) for j in range(segments)]
        rings.append(ring)

    for b_idx in range(len(rings) - 1):
        r0 = rings[b_idx]
        r1 = rings[b_idx + 1]
        mi = band_mats[b_idx]
        sm = band_smooth[b_idx]
        for j in range(segments):
            jn = (j + 1) % segments
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mi
            f.smooth = sm

    if cap_bottom and len(rings) > 0:
        fb = bm.faces.new(list(reversed(rings[0])))
        fb.material_index = cap_bottom_mat
        fb.smooth = False
    if cap_top and len(rings) > 0:
        ft = bm.faces.new(list(rings[-1]))
        ft.material_index = cap_top_mat
        ft.smooth = False


# =============================================================================
# 3. INDUSTRIAL ZONE BUILDERS (SMOKESTACKS, COOLING TOWERS, HALLS, SILOS)
# =============================================================================

def _build_smokestacks(
    col: bpy.types.Collection,
    layout: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build 4 tapered industrial smokestacks (`Industrial_Smokestack_0..3`) with red/white bands."""
    # Material slots: 0=concrete, 1=white, 2=red, 3=flue, 4=steel
    mat_slots = [
        mats["factory_concrete"],
        mats["smokestack_white"],
        mats["smokestack_red"],
        mats["smokestack_flue"],
        mats["industrial_steel"],
    ]
    created: List[bpy.types.Object] = []

    for st in layout["smokestacks"]:
        sid = int(st["id"])
        sx = float(st["x"])
        sy = float(st["y"])
        zg = _min_footprint_z(sx, sy, float(st["r_base"]) * 1.35, float(st["r_base"]) * 1.35)
        h = float(st["height"])
        rb = float(st["r_base"])
        rt = float(st["r_top"])
        z_top = float(st["z"]) + h

        bm = bmesh.new()

        # Octagonal concrete foundation plinth plunging -0.09 BU underground
        _add_oriented_box(
            bm,
            sx,
            sy,
            zg - 0.09,
            float(st["z"]) + 0.055 * h,
            rb * 2.55,
            rb * 2.55,
            rot_z=0.0,
            mat_idx=0,
        )

        # Tapered shaft from z_base to z_top with crisp ICAO red/white aviation bands in upper 62%
        # Band elevation fractions along stack height:
        #   [0.00 -> 0.38]: concrete shaft
        #   [0.38 -> 0.50]: red band 1
        #   [0.50 -> 0.62]: white band 1
        #   [0.62 -> 0.74]: red band 2
        #   [0.74 -> 0.86]: white band 2
        #   [0.86 -> 0.985]: red band 3
        #   [0.985 -> 1.00]: dark steel crown collar + inner recessed soot flue!
        z0 = float(st["z"])
        fracs = [0.00, 0.38, 0.50, 0.62, 0.74, 0.86, 0.985, 1.00]
        band_m = [0, 2, 1, 2, 1, 2, 4]
        band_sm = [True, True, True, True, True, True, False]

        ring_specs: List[Tuple[float, float]] = []
        for fr in fracs:
            rr = rb + (rt - rb) * fr
            if fr >= 0.985:
                rr *= 1.09  # subtle flared steel crown rim
            ring_specs.append((z0 + fr * h, rr))

        # Roll over crown rim down into dark recessed soot flue cavity
        r_inner = rt * 0.70
        ring_specs.append((z_top, r_inner))
        ring_specs.append((z_top - 0.14 * h, r_inner * 0.96))
        band_m.extend([4, 3])
        band_sm.extend([False, True])

        _add_lathe_rings(
            bm,
            sx,
            sy,
            ring_specs,
            band_m,
            band_sm,
            segments=28,
            cap_bottom=True,
            cap_top=True,
            cap_bottom_mat=0,
            cap_top_mat=3,
        )

        # Mid-upper external steel inspection balcony ring (adds crisp architectural detail)
        z_plat = z0 + 0.735 * h
        r_plat_in = rb + (rt - rb) * 0.735
        r_plat_out = r_plat_in * 1.24
        plat_rings = [
            (z_plat - 0.008, r_plat_in),
            (z_plat - 0.008, r_plat_out),
            (z_plat + 0.008, r_plat_out),
            (z_plat + 0.008, r_plat_in),
        ]
        _add_lathe_rings(
            bm,
            sx,
            sy,
            plat_rings,
            [4, 4, 4],
            [False, False, False],
            segments=24,
            cap_bottom=False,
            cap_top=False,
        )

        obj = _finalize_bmesh_object(bm, f"Industrial_Smokestack_{sid}", col, mat_slots)
        obj["stack_id"] = sid
        obj["z_top"] = z_top
        created.append(obj)

    return created


def _build_cooling_towers(
    col: bpy.types.Collection,
    layout: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build 2 hollow hyperbolic cooling towers (`Industrial_CoolingTower_0..1`)."""
    # Material slots: 0=cooling_tower concrete, 1=flue (dark inner cavity), 2=steel (stiffening ring)
    mat_slots = [mats["cooling_tower"], mats["smokestack_flue"], mats["industrial_steel"]]
    created: List[bpy.types.Object] = []

    for ct in layout["cooling_towers"]:
        cid = int(ct["id"])
        cx = float(ct["x"])
        cy = float(ct["y"])
        z0 = float(ct["z"])
        zg = _min_footprint_z(cx, cy, float(ct["r_base"]) * 1.15, float(ct["r_base"]) * 1.15)
        h = float(ct["height"])
        rb = float(ct["r_base"])
        rw = float(ct["r_waist"])
        rt = float(ct["r_top"])

        # Exact smooth two-branch hyperboloid profile with waist at t_w = 0.72
        t_w = 0.72
        a_lo = math.sqrt(max(rb * rb - rw * rw, 1e-6)) / t_w
        a_hi = math.sqrt(max(rt * rt - rw * rw, 1e-6)) / (1.0 - t_w)

        def _r_hyp(t: float) -> float:
            if t <= t_w:
                d = a_lo * (t_w - t)
            else:
                d = a_hi * (t - t_w)
            return math.sqrt(rw * rw + d * d)

        bm = bmesh.new()

        # Grounded circular concrete foundation basin plunging -0.09 BU underground
        base_rings = [
            (zg - 0.09, rb * 1.08),
            (z0 + 0.025, rb * 1.08),
            (z0 + 0.032, rb * 1.00),
        ]
        _add_lathe_rings(
            bm,
            cx,
            cy,
            base_rings,
            [0, 0],
            [True, False],
            segments=32,
            cap_bottom=True,
            cap_top=False,
            cap_bottom_mat=0,
        )

        # Hyperboloid outer shell (16 smooth rings) + rolled cornice lip + shadowed inner throat
        n_outer = 16
        ts = np.linspace(0.05, 1.0, n_outer)
        ring_specs: List[Tuple[float, float]] = [(z0 + 0.025, rb * 1.01)]
        band_m: List[int] = []
        band_sm: List[bool] = []

        for t_val in ts:
            ring_specs.append((z0 + float(t_val) * h, _r_hyp(float(t_val))))
            band_m.append(0)
            band_sm.append(True)

        # Rolled top concrete stiffening cornice & inner hyperboloid cavity down to 0.35*h
        wall_t = 0.014
        ring_specs.append((z0 + h + 0.006, rt + 0.008))
        band_m.append(2)
        band_sm.append(False)

        ring_specs.append((z0 + h + 0.006, rt - wall_t))
        band_m.append(2)
        band_sm.append(False)

        for t_in in (0.90, 0.72, 0.50, 0.32):
            ring_specs.append((z0 + t_in * h, max(_r_hyp(t_in) - wall_t * 1.15, 0.03)))
            band_m.append(1)
            band_sm.append(True)

        _add_lathe_rings(
            bm,
            cx,
            cy,
            ring_specs,
            band_m,
            band_sm,
            segments=32,
            cap_bottom=False,
            cap_top=True,
            cap_top_mat=1,
        )

        # Subtle concrete radial intake columns around lower air-intake ring (6 pillars)
        n_cols = 8
        for k in range(n_cols):
            ang = 2.0 * math.pi * k / float(n_cols)
            px = cx + (rb * 0.99) * math.cos(ang)
            py = cy + (rb * 0.99) * math.sin(ang)
            _add_oriented_box(
                bm,
                px,
                py,
                z0 + 0.015,
                z0 + 0.085 * h,
                0.018,
                0.018,
                rot_z=ang,
                mat_idx=2,
            )

        obj = _finalize_bmesh_object(bm, f"Industrial_CoolingTower_{cid}", col, mat_slots)
        created.append(obj)

    return created


def _build_factory_halls_and_silos(
    col: bpy.types.Collection,
    layout: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build OIZ concrete pad, 6 sawtooth factory halls, and 4 storage silos with overhead pipes."""
    # Slots: 0=concrete, 1=factory_roof, 2=urban_window (glowing night-shift skylights), 3=steel
    mat_slots = [
        mats["factory_concrete"],
        mats["factory_roof"],
        mats["urban_window"],
        mats["industrial_steel"],
    ]

    # 1. Sawtooth Factory Halls + OIZ Ground Pad
    bm_halls = bmesh.new()

    # Grounded concrete industrial yard pad spanning OIZ
    ib = config.INDUSTRIAL_BOUNDS
    pad_cx = 0.5 * (ib["x_min"] + ib["x_max"])
    pad_cy = 0.5 * (ib["y_min"] + ib["y_max"])
    pad_w = (ib["x_max"] - ib["x_min"]) - 0.06
    pad_d = (ib["y_max"] - ib["y_min"]) - 0.08
    z_pad_min = _min_footprint_z(pad_cx, pad_cy, 0.5 * pad_w, 0.5 * pad_d)
    _add_oriented_box(
        bm_halls,
        pad_cx,
        pad_cy,
        z_pad_min - 0.06,
        config.BASIN_FLOOR_Z + 0.004,
        pad_w,
        pad_d,
        rot_z=0.0,
        mat_idx=0,
    )

    for hall in layout["factory_halls"]:
        hx = float(hall["x"])
        hy = float(hall["y"])
        hw = float(hall["w"])
        hd = float(hall["d"])
        hh = float(hall["h"])
        bays = max(int(hall["bays"]), 2)
        z0 = float(hall["z"])
        z_min = _min_footprint_z(hx, hy, 0.5 * hw, 0.5 * hd)

        z_eave = z0 + 0.68 * hh
        z_peak = z0 + hh

        # Main rectangular concrete hall body grounded -0.08 BU underground
        _add_oriented_box(bm_halls, hx, hy, z_min - 0.08, z_eave, hw, hd, rot_z=0.0, mat_idx=0)

        # Asymmetric sawtooth north-light roof bays along X
        bay_w = hw / float(bays)
        x_start = hx - 0.5 * hw
        y0 = hy - 0.5 * hd
        y1 = hy + 0.5 * hd

        for b in range(bays):
            bx0 = x_start + b * bay_w
            bx_ridge = bx0 + 0.22 * bay_w   # steep glazed skylight face on -X/+Y side
            bx1 = bx0 + bay_w               # long sloped metal roof back

            # 6 vertices forming triangular sawtooth prism
            p0 = bm_halls.verts.new((bx0, y0, z_eave))
            p1 = bm_halls.verts.new((bx1, y0, z_eave))
            p2 = bm_halls.verts.new((bx_ridge, y0, z_peak))
            p3 = bm_halls.verts.new((bx0, y1, z_eave))
            p4 = bm_halls.verts.new((bx1, y1, z_eave))
            p5 = bm_halls.verts.new((bx_ridge, y1, z_peak))

            # Steep glazed skylight face (glows warmly in S2-S3 night shift!)
            f_sky = bm_halls.faces.new((p0, p2, p5, p3))
            f_sky.material_index = 2
            f_sky.smooth = False

            # Long sloped metal roof deck
            f_roof = bm_halls.faces.new((p2, p1, p4, p5))
            f_roof.material_index = 1
            f_roof.smooth = False

            # End gable triangles (concrete)
            f_g0 = bm_halls.faces.new((p0, p1, p2))
            f_g0.material_index = 0
            f_g0.smooth = False
            f_g1 = bm_halls.faces.new((p3, p5, p4))
            f_g1.material_index = 0
            f_g1.smooth = False

        # Crisp clerestory industrial window ribbons proud by +0.004 BU on front (-Y) and back (+Y) walls
        win_z0 = z0 + 0.36 * hh
        win_z1 = z0 + 0.54 * hh
        _add_oriented_box(
            bm_halls,
            hx,
            hy,
            win_z0,
            win_z1,
            hw * 0.88,
            hd + 0.008,
            rot_z=0.0,
            mat_idx=2,
        )

        # Roof steel exhaust vent unit on first bay
        _add_oriented_box(
            bm_halls,
            x_start + 0.62 * bay_w,
            hy,
            z_eave,
            z_peak + 0.018,
            0.045,
            0.045,
            rot_z=0.0,
            mat_idx=3,
        )

    halls_obj = _finalize_bmesh_object(bm_halls, "Industrial_Factory_Halls", col, mat_slots)

    # 2. Cylindrical Storage Silos + Overhead Pipe Bridges
    bm_silos = bmesh.new()
    silos = layout["silos"]
    for silo in silos:
        sx = float(silo["x"])
        sy = float(silo["y"])
        sr = float(silo["radius"])
        sh = float(silo["height"])
        z0 = float(silo["z"])
        z_min = _min_footprint_z(sx, sy, sr, sr)

        silo_rings = [
            (z_min - 0.08, sr * 1.06),
            (z0 + 0.018, sr * 1.06),
            (z0 + 0.022, sr),
            (z0 + 0.88 * sh, sr),
            (z0 + 0.90 * sh, sr * 1.05),
            (z0 + sh, sr * 0.25),
        ]
        _add_lathe_rings(
            bm_silos,
            sx,
            sy,
            silo_rings,
            [0, 0, 3, 1, 1],
            [True, False, True, False, True],
            segments=22,
            cap_bottom=True,
            cap_top=True,
            cap_bottom_mat=0,
            cap_top_mat=1,
        )

    # Connect silo pairs (0-1 and 2-3) with sleek elevated steel conveyor/pipe beams
    for ia, ib_idx in ((0, 1), (2, 3)):
        if ia < len(silos) and ib_idx < len(silos):
            sa, sb = silos[ia], silos[ib_idx]
            ax, ay = float(sa["x"]), float(sa["y"])
            bx, by = float(sb["x"]), float(sb["y"])
            dist = math.hypot(bx - ax, by - ay)
            ang = math.atan2(by - ay, bx - ax)
            z_pipe = min(float(sa["z"]) + float(sa["height"]), float(sb["z"]) + float(sb["height"])) - 0.032
            _add_oriented_box(
                bm_silos,
                0.5 * (ax + bx),
                0.5 * (ay + by),
                z_pipe - 0.014,
                z_pipe + 0.014,
                dist,
                0.024,
                rot_z=ang,
                mat_idx=3,
            )

    silos_obj = _finalize_bmesh_object(bm_silos, "Industrial_Silos", col, mat_slots)
    return [halls_obj, silos_obj]


# =============================================================================
# 4. ROAD NETWORK, URBAN RESIDENTIAL BLOCKS & GREEN BUFFER PARK
# =============================================================================

def _build_roads_and_lights(
    col: bpy.types.Collection,
    urban: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> List[bpy.types.Object]:
    """Build non-Z-fighting basin road network and glowing main-avenue streetlamps."""
    bm_roads = bmesh.new()
    for idx, rd in enumerate(urban["roads"]):
        rx = float(rd["x"])
        ry = float(rd["y"])
        rw = float(rd["w"])
        rd_d = float(rd["d"])
        z_top = float(rd["z"])
        # Stagger top elevation by +0.0012 BU for main_avenue so road intersections never Z-fight
        if rd["name"] == "main_avenue":
            z_top += 0.0020
        elif rd["name"].startswith("ave_"):
            z_top += 0.0010
        z_min = _min_footprint_z(rx, ry, 0.5 * rw, 0.5 * rd_d)
        _add_oriented_box(bm_roads, rx, ry, z_min - 0.05, z_top, rw, rd_d, rot_z=0.0, mat_idx=0)

    roads_obj = _finalize_bmesh_object(bm_roads, "Basin_Road_Network", col, [mats["road_asphalt"]])

    # Crisp streetlamp bollards + glowing warm heads along main_avenue & central cross avenue
    bm_lights = bmesh.new()
    lamp_positions: List[Tuple[float, float]] = []
    for lx in np.linspace(-2.35, 3.25, 19):
        lamp_positions.append((float(lx), +0.115))
        lamp_positions.append((float(lx), -0.115))
    for ly in (-1.35, -0.88, -0.45, +0.45, +0.88, +1.35):
        lamp_positions.append((1.65 + 0.088, float(ly)))
        lamp_positions.append((1.65 - 0.088, float(ly)))

    for lx, ly in lamp_positions:
        zg = config.terrain_height_at(lx, ly)
        # Slender steel post
        _add_oriented_box(bm_lights, lx, ly, zg - 0.02, zg + 0.042, 0.009, 0.009, rot_z=0.0, mat_idx=0)
        # Warm glowing luminaire head (Mat_Urban_Window_Emissive intensifies in S2-S3 dusk/dawn!)
        _add_oriented_box(bm_lights, lx, ly, zg + 0.042, zg + 0.056, 0.020, 0.020, rot_z=0.0, mat_idx=1)

    lights_obj = _finalize_bmesh_object(
        bm_lights,
        "Basin_Avenue_Lights",
        col,
        [mats["industrial_steel"], mats["urban_window"]],
    )
    if hasattr(lights_obj, "visible_shadow"):
        lights_obj.visible_shadow = False

    return [roads_obj, lights_obj]


def _build_urban_buildings(
    col: bpy.types.Collection,
    urban: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Build 43 varied mid-rise residential blocks with roof cores & warm dusk/night windows."""
    # Slots: 0=building_a, 1=building_b, 2=urban_roof, 3=urban_window (lit), 4=factory_roof (dark glass)
    mat_slots = [
        mats["urban_building_a"],
        mats["urban_building_b"],
        mats["urban_roof"],
        mats["urban_window"],
        mats["factory_roof"],
    ]
    bm = bmesh.new()
    rng = np.random.default_rng(115501)

    for bld in urban["buildings"]:
        bx = float(bld["x"])
        by = float(bld["y"])
        bw = float(bld["w"])
        bd = float(bld["d"])
        bh = float(bld["h"])
        rot_z = float(bld["rot_z"])
        style = int(bld["style"])
        lit_ratio = float(bld["lit_ratio"])
        z0 = float(bld["z"])
        z_min = _min_footprint_z(bx, by, 0.5 * bw, 0.5 * bd)

        wall_mat = 0 if style == 0 else 1

        # 1. Main residential building shaft grounded -0.08 BU below lowest corner terrain
        _add_oriented_box(
            bm,
            bx,
            by,
            z_min - 0.08,
            z0 + bh,
            bw,
            bd,
            rot_z=rot_z,
            mat_idx=wall_mat,
            mat_top_idx=2,
        )

        # 2. Roof parapet crown + subtle offset mechanical/elevator penthouse (varied skyline!)
        parapet_h = 0.012
        _add_oriented_box(
            bm,
            bx,
            by,
            z0 + bh,
            z0 + bh + parapet_h,
            bw * 1.02,
            bd * 1.02,
            rot_z=rot_z,
            mat_idx=2,
        )
        if bh >= 0.16:
            ph_w = bw * float(rng.uniform(0.36, 0.52))
            ph_d = bd * float(rng.uniform(0.36, 0.52))
            ph_h = float(rng.uniform(0.020, 0.036))
            off_x = float(rng.uniform(-0.14, 0.14)) * bw
            off_y = float(rng.uniform(-0.14, 0.14)) * bd
            ca, sa = math.cos(rot_z), math.sin(rot_z)
            px = bx + off_x * ca - off_y * sa
            py = by + off_x * sa + off_y * ca
            _add_oriented_box(
                bm,
                px,
                py,
                z0 + bh + parapet_h - 0.002,
                z0 + bh + parapet_h + ph_h,
                ph_w,
                ph_d,
                rot_z=rot_z,
                mat_idx=wall_mat,
                mat_top_idx=2,
            )

        # 3. Multi-floor architectural window bands (proud by +0.004 BU to prevent Z-fighting)
        #    Deterministic mix of glowing evening windows (slot 3) & dark glazing (slot 4)
        n_floors = max(2, min(6, int(round(bh / 0.048))))
        floor_h = (bh * 0.78) / float(n_floors)
        z_floor_start = z0 + bh * 0.14
        win_h = floor_h * 0.50

        n_bays_x = 3 if bw >= 0.21 else 2
        n_bays_y = 2
        bay_w = (bw * 0.80) / float(n_bays_x)
        bay_d = (bd * 0.78) / float(n_bays_y)
        ca, sa = math.cos(rot_z), math.sin(rot_z)

        for fl in range(n_floors):
            wz0 = z_floor_start + fl * floor_h
            wz1 = wz0 + win_h

            # Front (-Y) and Back (+Y) facade windows
            for side_y in (-1.0, +1.0):
                ly = side_y * (0.5 * bd + 0.003)
                for b_i in range(n_bays_x):
                    lx = -0.40 * bw + (b_i + 0.5) * bay_w
                    is_lit = float(rng.random()) < lit_ratio
                    wx = bx + lx * ca - ly * sa
                    wy = by + lx * sa + ly * ca
                    _add_oriented_box(
                        bm,
                        wx,
                        wy,
                        wz0,
                        wz1,
                        bay_w * 0.72,
                        0.008,
                        rot_z=rot_z,
                        mat_idx=3 if is_lit else 4,
                    )

            # Left (-X) and Right (+X) facade windows
            for side_x in (-1.0, +1.0):
                lx = side_x * (0.5 * bw + 0.003)
                for b_j in range(n_bays_y):
                    ly = -0.39 * bd + (b_j + 0.5) * bay_d
                    is_lit = float(rng.random()) < lit_ratio
                    wx = bx + lx * ca - ly * sa
                    wy = by + lx * sa + ly * ca
                    _add_oriented_box(
                        bm,
                        wx,
                        wy,
                        wz0,
                        wz1,
                        0.008,
                        bay_d * 0.68,
                        rot_z=rot_z,
                        mat_idx=3 if is_lit else 4,
                    )

    obj = _finalize_bmesh_object(bm, "Urban_City_Blocks", col, mat_slots)
    obj["building_count"] = len(urban["buildings"])
    return obj


def _add_layered_tree(
    bm: bmesh.types.BMesh,
    tx: float,
    ty: float,
    z0: float,
    scale: float,
    is_conifer: bool,
    trunk_mat: int = 0,
    canopy_mat: int = 1,
) -> None:
    """Append a grounded sculptural park tree (trunk + layered canopy) to `bm`."""
    # Slender dark trunk plunged -0.05 BU underground
    trunk_r = scale * 0.14
    trunk_h = scale * 0.62
    _add_lathe_rings(
        bm,
        tx,
        ty,
        [(z0 - 0.05, trunk_r * 1.15), (z0 + trunk_h, trunk_r * 0.85)],
        [trunk_mat],
        [False],
        segments=6,
        cap_bottom=True,
        cap_top=True,
        cap_bottom_mat=trunk_mat,
        cap_top_mat=trunk_mat,
    )

    if is_conifer:
        # Two-tiered alpine conifer crown
        for tier, (z_off, r_b, h_t) in enumerate(
            ((0.36, 0.72, 0.92), (0.85, 0.52, 0.78))
        ):
            zt0 = z0 + z_off * scale
            zt1 = zt0 + h_t * scale
            _add_lathe_rings(
                bm,
                tx,
                ty,
                [(zt0, r_b * scale), (zt1, 0.012 * scale)],
                [canopy_mat],
                [False],
                segments=7,
                cap_bottom=True,
                cap_top=True,
                cap_bottom_mat=canopy_mat,
                cap_top_mat=canopy_mat,
            )
    else:
        # Sculpted faceted deciduous park crown (octahedral/rounded silhouette)
        r_c = scale * 0.68
        zc = z0 + scale * 0.95
        crown_rings = [
            (zc - 0.45 * r_c, 0.30 * r_c),
            (zc - 0.12 * r_c, 0.95 * r_c),
            (zc + 0.28 * r_c, 0.86 * r_c),
            (zc + 0.68 * r_c, 0.36 * r_c),
        ]
        _add_lathe_rings(
            bm,
            tx,
            ty,
            crown_rings,
            [canopy_mat, canopy_mat, canopy_mat],
            [True, True, True],
            segments=8,
            cap_bottom=True,
            cap_top=True,
            cap_bottom_mat=canopy_mat,
            cap_top_mat=canopy_mat,
        )


def _build_urban_park_belt(
    col: bpy.types.Collection,
    urban: Dict[str, List[Dict[str, float]]],
    mats: Dict[str, bpy.types.Material],
) -> bpy.types.Object:
    """Build green buffer park lawns & trees separating industrial zone from residential city."""
    # Slots: 0=dark bark/trunk (urban_roof), 1=urban_park foliage & lawn
    mat_slots = [mats["urban_roof"], mats["urban_park"]]
    bm = bmesh.new()

    pb = config.PARK_BELT_BOUNDS
    px_c = 0.5 * (pb["x_min"] + pb["x_max"])
    pw = (pb["x_max"] - pb["x_min"]) - 0.04

    # North & South green park buffer strips split cleanly around main_avenue (|Y| <= 0.13)
    for y_lo, y_hi in ((+0.14, pb["y_max"] - 0.08), (pb["y_min"] + 0.08, -0.14)):
        cy = 0.5 * (y_lo + y_hi)
        pd = y_hi - y_lo
        z_min = _min_footprint_z(px_c, cy, 0.5 * pw, 0.5 * pd)
        _add_oriented_box(
            bm,
            px_c,
            cy,
            z_min - 0.05,
            config.BASIN_FLOOR_Z + 0.005,
            pw,
            pd,
            rot_z=0.0,
            mat_idx=1,
        )

    # Small civic park square at city center (1.24, +0.32) where config leaves an open plaza
    z_plaza = _min_footprint_z(1.24, 0.32, 0.14, 0.11)
    _add_oriented_box(
        bm,
        1.24,
        0.32,
        z_plaza - 0.05,
        config.BASIN_FLOOR_Z + 0.005,
        0.26,
        0.20,
        rot_z=0.0,
        mat_idx=1,
    )

    # Buffer belt trees from config.get_urban_layout()
    for idx, tr in enumerate(urban["trees"]):
        tx = float(tr["x"])
        ty = float(tr["y"])
        zg = float(tr["z"])
        sc = float(tr["scale"])
        _add_layered_tree(bm, tx, ty, zg, sc, is_conifer=(idx % 3 != 0), trunk_mat=0, canopy_mat=1)

    # Civic plaza accent trees
    plaza_trees = ((1.16, 0.35, 0.092), (1.31, 0.36, 0.085), (1.24, 0.27, 0.088))
    for i_p, (tx, ty, sc) in enumerate(plaza_trees):
        _add_layered_tree(
            bm,
            tx,
            ty,
            config.terrain_height_at(tx, ty),
            sc,
            is_conifer=(i_p == 1),
            trunk_mat=0,
            canopy_mat=1,
        )

    obj = _finalize_bmesh_object(bm, "Urban_Park_Belt", col, mat_slots)
    obj["tree_count"] = len(urban["trees"]) + len(plaza_trees)
    return obj


# =============================================================================
# 5. PUBLIC ENTRY POINT
# =============================================================================

def build_urban_industrial() -> Dict[str, object]:
    """Idempotently build the full Organized Industrial Zone & Urban Settlement in `COL_UrbanIndustrial`."""
    t0 = time.perf_counter()
    col = _get_or_create_collection(config.COL_URBAN_INDUSTRIAL)
    _clear_collection(col)

    mats = _resolve_materials()
    ind_layout = config.get_industrial_layout()
    urb_layout = config.get_urban_layout()

    stacks = _build_smokestacks(col, ind_layout, mats)
    towers = _build_cooling_towers(col, ind_layout, mats)
    halls_silos = _build_factory_halls_and_silos(col, ind_layout, mats)
    roads_lights = _build_roads_and_lights(col, urb_layout, mats)
    city_obj = _build_urban_buildings(col, urb_layout, mats)
    park_obj = _build_urban_park_belt(col, urb_layout, mats)

    all_objs = stacks + towers + halls_silos + roads_lights + [city_obj, park_obj]
    total_verts = sum(len(o.data.vertices) for o in all_objs if o.type == "MESH")
    total_faces = sum(len(o.data.polygons) for o in all_objs if o.type == "MESH")
    dt = time.perf_counter() - t0

    print(
        f"[urban_industrial] Built {len(all_objs)} objects in {config.COL_URBAN_INDUSTRIAL} "
        f"({total_verts} verts, {total_faces} faces; 4 stacks, 2 cooling towers, 6 sawtooth halls, "
        f"4 silos, {len(urb_layout['buildings'])} city blocks, {park_obj['tree_count']} trees) in {dt:.2f}s"
    )
    return {
        "collection": col.name,
        "smokestacks": stacks,
        "cooling_towers": towers,
        "factory_halls": halls_silos[0],
        "silos": halls_silos[1],
        "roads": roads_lights[0],
        "lights": roads_lights[1],
        "city_blocks": city_obj,
        "park_belt": park_obj,
        "object_count": len(all_objs),
    }


# Aliases expected by main.py
create_urban_industrial = build_urban_industrial
build_urban_and_industrial = build_urban_industrial
