"""
weather_systems.py — 3-Regime 3D Meteorological Systems, Volumetric Clouds, Precipitation Curtains,
Adiabatic Streamlines, Frontal Air-Mass Wedge, Convective Cumulonimbus Anvil, and 3D Sensor Probe
for YAGIS_FOHN_3D_TUNELI (9. Sınıf Coğrafya · 3. Ünite · COĞ.9.3.2).

Collection: `COL_Weather` (matching `main.py` PROJECT_COLLECTIONS & validate_scene).
Timeline: 240 frames @ 24 FPS with clean `CONSTANT` visibility switching across 3 regimes:
  - Regime 1 (F1–120, S1 [F25] & S2 [F85] — Orographic Precipitation & Föhn Wind):
      * `Deniz_Su_Bloku`: Translucent coastal sea block (`X in [-12, -5.0]`) conforming to coastline & seabed.
      * `Kiyi_Kasaba_Yerlesim`, `Yamac_Orman_Kumesi`, `Ic_Kasaba_Bahceler`: Coastal fishing town + harbor pier +
        fishing boats, lush windward forest clusters, interior leeward rain-shadow town & orchards.
      * `Kar_Ortusu_Yamaç`: Sculpted 25-step Shape-Keyed leeward snow-melt layer receding dramatically S1 -> S2.
      * `Bulut_Orografik`: Organic clustered cumulus/stratus cloud deck anchored at `z = z_LCL` on the windward
        slope, terminating sharply at the ridge crest ("Föhn Duvarı").
      * `Yagis_Yagmur_Perdesi` & `Yagis_Kar_Perdesi`: Diagonal translucent windward rain streaks (below freezing
        line) & delicate alpine crest snow puffs.
      * `Akis_Nemli_Yukselen` & `Akis_Fohn_Sicak`: 3D beveled adiabatic streamline ribbons/arrows (cyan-blue moist
        windward ascent, glowing warm red-orange descending leeward Föhn wind intensifying S1 -> S2).
  - Regime 2 (F121–180, S3 [F150] — Frontal / Cephe Precipitation):
      * `Cephe_Soguk_Kama` & `Cephe_Soguk_Oklar`: Advancing translucent arctic-blue cold air-mass wedge + internal
        cold-flow arrows gliding over `Terrain_Ova`.
      * `Cephe_Sicak_Akis`: Warm humid amber-orange streamlines rising up the inclined frontal boundary.
      * `Bulut_Cephe`, `Yagis_Cephe_Perdesi`, `Cephe_Hatti_Seridi`: Inclined frontal cloud bank, broad rain curtain,
        and glowing surface frontal line with meteorological cold-front triangles.
  - Regime 3 (F181–240, S4 [F220] — Convective / Yükselim "Kırkikindi" Precipitation):
      * `Termik_Yukselim_Okları`: Spiraling warm gold-orange thermal updraft columns rising from sun-baked steppe.
      * `Bulut_Kumulonimbus`: Sculpted 3D Anvil Cumulonimbus (`Cb`) cloud with flat LCL storm belly, boiling turret
        core, and fibrous anvil crown (`Z <= 4.25 BU`).
      * `Yagis_Yukselim_Perdesi` & `Simsek_Cekirdegi`: Intense central convective rain shaft + branched golden
        lightning bolt core flashing cleanly at canonical frame F220.
  - Shared Multi-Regime Instrumentation & Steppe Context:
      * `Hava_Probu`: Sleek 3D atmospheric temperature/humidity sensor probe + telemetry drop-rod positioned at key
        reading heights across S1, S2 (leeward Föhn corridor), S3 (front zone), and S4 (convective updraft edge).
      * `Ova_Kasaba_Yerlesim` (F121–240): Grounded Central Anatolian rural village framing `Terrain_Ova`.

Compatible with Blender 5.3.1 (Slotted Actions via `animdata_get_channelbag_for_assigned_slot`,
zero deprecated `action.fcurves` / `calc_normals` / `use_auto_smooth`).
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from bpy_extras import anim_utils
from mathutils import Euler, Matrix, Vector
import numpy as np

import config


COL_WEATHER_NAME = "COL_Weather"


# =============================================================================
# 1. BLENDER 5.3.1 SLOTTED-ACTION, COLLECTION, MATERIAL & GEOMETRY HELPERS
# =============================================================================

def _get_fcurves_safe(anim_data: Optional[bpy.types.AnimData]) -> List[Any]:
    """Retrieve F-curves safely in Blender 5.3.1 Slotted Actions."""
    if anim_data is None or anim_data.action is None:
        return []
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None and hasattr(cb, "fcurves"):
            return list(cb.fcurves)
    return list(getattr(anim_data.action, "fcurves", []))


def _set_fcurve_interp(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> int:
    """Enforce keyframe interpolation across Slotted-Action F-curves."""
    updated = 0
    for fc in _get_fcurves_safe(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


def _set_vis_window(
    obj: bpy.types.Object,
    start_frame: int,
    end_frame: int,
) -> None:
    """Show `obj` strictly inside `[start_frame, end_frame]` via CONSTANT keyframes."""
    s_f = int(start_frame)
    e_f = int(end_frame)
    for prop in ("hide_viewport", "hide_render"):
        if s_f > config.FRAME_START:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=config.FRAME_START)
        setattr(obj, prop, False)
        obj.keyframe_insert(data_path=prop, frame=s_f)
        if e_f < config.FRAME_END:
            setattr(obj, prop, True)
            obj.keyframe_insert(data_path=prop, frame=e_f + 1)
    _set_fcurve_interp(obj.animation_data, interpolation="CONSTANT", data_path_filter="hide_")


def _get_or_create_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    elif col.name not in bpy.context.scene.collection.children:
        try:
            bpy.context.scene.collection.children.link(col)
        except RuntimeError:
            pass
    return col


def _clear_collection(col: bpy.types.Collection) -> None:
    """Idempotently remove all objects & orphaned meshes/curves in `col`."""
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


def _link_exclusively(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        if c != col:
            c.objects.unlink(obj)
    if obj.name not in col.objects:
        col.objects.link(obj)


def _get_mat(
    key: str,
    fallback_rgba: Tuple[float, float, float, float] = (0.65, 0.72, 0.80, 1.0),
    roughness: float = 0.45,
    alpha: float = 1.0,
    emission_strength: float = 0.0,
    shadow_transparent: bool = False,
) -> bpy.types.Material:
    """Resolve canonical material from `materials.py` or build a clean Blender 5.3.1 fallback."""
    try:
        import materials as mat_mod  # type: ignore

        if hasattr(mat_mod, "get_material"):
            m = mat_mod.get_material(key)
            if m is not None:
                return m
    except Exception:
        pass

    mat_name = config.MAT_NAMES.get(key, key)
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.get(key)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(name=mat_name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (620, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 60)

    if bsdf.inputs.get("Base Color") is not None:
        bsdf.inputs["Base Color"].default_value = (
            fallback_rgba[0],
            fallback_rgba[1],
            fallback_rgba[2],
            1.0,
        )
    if bsdf.inputs.get("Roughness") is not None:
        bsdf.inputs["Roughness"].default_value = float(roughness)
    if bsdf.inputs.get("Alpha") is not None:
        bsdf.inputs["Alpha"].default_value = float(alpha)
    if emission_strength > 0.0:
        if bsdf.inputs.get("Emission Color") is not None:
            bsdf.inputs["Emission Color"].default_value = (
                fallback_rgba[0],
                fallback_rgba[1],
                fallback_rgba[2],
                1.0,
            )
        if bsdf.inputs.get("Emission Strength") is not None:
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)

    if shadow_transparent or alpha < 0.99:
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (180, -240)
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        trans.location = (180, -120)
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        mix_sh.location = (430, 0)
        nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs[0])
        nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
        nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs[0], out.inputs["Surface"])
    else:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if alpha < 0.99 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def _finalize_bmesh_object(
    name: str,
    bm: bmesh.types.BMesh,
    col: bpy.types.Collection,
    materials: Sequence[bpy.types.Material],
    cast_shadow: bool = True,
    vis_range: Optional[Tuple[int, int]] = None,
) -> bpy.types.Object:
    """Convert BMesh into a Blender 5.3.1 mesh object with recalculated normals and visibility."""
    if len(bm.faces) > 0:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    for m in materials:
        mesh.materials.append(m)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    _link_exclusively(obj, col)
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = bool(cast_shadow)
    if vis_range is not None:
        _set_vis_window(obj, vis_range[0], vis_range[1])
    return obj


# =============================================================================
# 2. PROCEDURAL 3D GEOMETRY PRIMITIVES (CLOUDS, ARROWS, STREAKS, ARCHITECTURE)
# =============================================================================

def _add_organic_cloud_puff(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    radii: Tuple[float, float, float],
    subdivisions: int = 2,
    flatten_bottom_z: Optional[float] = None,
    flatten_top_z: Optional[float] = None,
    noise_amp: float = 0.14,
    seed: int = 1,
    mat_index: int = 0,
) -> None:
    """Add a softly billowy displaced cloud lobe, optionally flattened cleanly at LCL base or anvil top."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
    verts = ret["verts"]
    cx, cy, cz = center
    rx, ry, rz = radii

    p1 = seed * 1.731
    p2 = seed * 2.917
    p3 = seed * 4.139

    touched_faces = set()
    for v in verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Multi-frequency organic cauliflower lobe displacement
        disp = 1.0 + noise_amp * (
            0.55 * math.sin(2.4 * nx + p1) * math.cos(2.3 * ny + p2)
            + 0.30 * math.sin(3.7 * nz - 2.1 * nx + p3)
            + 0.15 * math.cos(4.8 * ny + 3.2 * nz + p1)
        )
        # Gently flatten lower hemisphere to suggest buoyant cumulus base
        z_scale = rz * (0.76 if nz < 0.0 else 1.04)
        wx = cx + nx * rx * disp
        wy = cy + ny * ry * disp
        wz = cz + nz * z_scale * disp
        if flatten_bottom_z is not None and wz < flatten_bottom_z:
            wz = flatten_bottom_z + 0.12 * (wz - flatten_bottom_z)
        if flatten_top_z is not None and wz > flatten_top_z:
            wz = flatten_top_z + 0.14 * (wz - flatten_top_z)
        v.co = Vector((wx, wy, wz))
        for f in v.link_faces:
            touched_faces.add(f)

    for f in touched_faces:
        f.smooth = True
        f.material_index = mat_index


def _add_streamline_arrow(
    bm: bmesh.types.BMesh,
    pts: Sequence[Vector],
    radius: float = 0.085,
    oval_aspect: float = 1.35,
    sides: int = 10,
    head_len: float = 0.52,
    head_radius_mult: float = 2.25,
    mid_arrows: Sequence[float] = (),
    mat_index: int = 0,
) -> None:
    """Sweep a smooth, twist-free 3D aerodynamic ribbon/tube with beveled arrowhead(s) along `pts`."""
    if len(pts) < 3:
        return

    pts_v = [Vector(p) for p in pts]
    n = len(pts_v)

    # Arc lengths & smooth tangents
    arc = [0.0]
    for i in range(1, n):
        arc.append(arc[-1] + (pts_v[i] - pts_v[i - 1]).length)
    total_len = max(arc[-1], 1e-5)

    tangents: List[Vector] = []
    for i in range(n):
        if i == 0:
            t = pts_v[1] - pts_v[0]
        elif i == n - 1:
            t = pts_v[-1] - pts_v[-2]
        else:
            t = pts_v[i + 1] - pts_v[i - 1]
        tangents.append(t.normalized() if t.length > 1e-7 else Vector((1.0, 0.0, 0.0)))

    # Parallel-transport orthonormal frame so ribbon never kinks or twists
    ref_up = Vector((0.0, 0.0, 1.0))
    if abs(tangents[0].dot(ref_up)) > 0.92:
        ref_up = Vector((0.0, 1.0, 0.0))
    b_prev = tangents[0].cross(ref_up).normalized()
    n_prev = b_prev.cross(tangents[0]).normalized()

    frames: List[Tuple[Vector, Vector]] = [(b_prev, n_prev)]
    for i in range(1, n):
        t = tangents[i]
        # Project previous binormal perpendicular to new tangent
        b = b_prev - t * b_prev.dot(t)
        if b.length < 1e-6:
            alt = Vector((0.0, 1.0, 0.0)) if abs(t.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            b = t.cross(alt)
        b.normalize()
        n_vec = b.cross(t).normalized()
        frames.append((b, n_vec))
        b_prev, n_prev = b, n_vec

    # Trim body slightly before final arrowhead base
    body_end_s = max(total_len * 0.25, total_len - head_len * 0.85)
    body_rings: List[List[bmesh.types.BMVert]] = []
    for i in range(n):
        if arc[i] > body_end_s and i > 1:
            break
        u = arc[i] / max(body_end_s, 1e-5)
        # Sleek tapered tail (first 14%) and crisp full body
        taper = 0.35 + 0.65 * config.smootherstep_scalar(0.0, 0.16, u)
        r_b = radius * oval_aspect * taper
        r_n = radius * 0.78 * taper
        b_vec, n_vec = frames[i]
        ring: List[bmesh.types.BMVert] = []
        for s in range(sides):
            ang = 2.0 * math.pi * (s / float(sides))
            offset = b_vec * (math.cos(ang) * r_b) + n_vec * (math.sin(ang) * r_n)
            ring.append(bm.verts.new(pts_v[i] + offset))
        body_rings.append(ring)

    # Connect rings & cap ends
    for r_i in range(len(body_rings) - 1):
        r0 = body_rings[r_i]
        r1 = body_rings[r_i + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            f = bm.faces.new((r0[s], r0[s_next], r1[s_next], r1[s]))
            f.smooth = True
            f.material_index = mat_index

    if len(body_rings) >= 2:
        f_tail = bm.faces.new(list(reversed(body_rings[0])))
        f_tail.smooth = False
        f_tail.material_index = mat_index
        f_front = bm.faces.new(body_rings[-1])
        f_front.smooth = False
        f_front.material_index = mat_index

    # Helper to stamp a crisp 3D beveled cone arrowhead at any arc fraction
    def _stamp_arrowhead(base_pt: Vector, fwd: Vector, b_vec: Vector, n_vec: Vector, scale: float = 1.0) -> None:
        h_l = head_len * scale
        r_hb = radius * head_radius_mult * oval_aspect * 0.85 * scale
        r_hn = radius * head_radius_mult * 0.75 * scale
        tip = base_pt + fwd * h_l
        back_center = base_pt - fwd * (h_l * 0.12)
        v_tip = bm.verts.new(tip)
        v_back = bm.verts.new(back_center)
        ring_h: List[bmesh.types.BMVert] = []
        for s in range(sides):
            ang = 2.0 * math.pi * (s / float(sides))
            off = b_vec * (math.cos(ang) * r_hb) + n_vec * (math.sin(ang) * r_hn)
            ring_h.append(bm.verts.new(base_pt + off))
        for s in range(sides):
            s_next = (s + 1) % sides
            f_side = bm.faces.new((ring_h[s], ring_h[s_next], v_tip))
            f_side.smooth = True
            f_side.material_index = mat_index
            f_cap = bm.faces.new((ring_h[s_next], ring_h[s], v_back))
            f_cap.smooth = False
            f_cap.material_index = mat_index

    # Final tip arrowhead
    tip_idx = max(1, len(body_rings) - 1)
    _stamp_arrowhead(pts_v[tip_idx], tangents[tip_idx], frames[tip_idx][0], frames[tip_idx][1], scale=1.0)

    # Optional intermediate directional arrowheads along long streamlines
    for frac in mid_arrows:
        target_s = total_len * float(frac)
        best_i = min(range(1, n - 1), key=lambda k: abs(arc[k] - target_s))
        _stamp_arrowhead(pts_v[best_i], tangents[best_i], frames[best_i][0], frames[best_i][1], scale=0.84)


def _add_rain_streak(
    bm: bmesh.types.BMesh,
    uv_layer: Any,
    p_top: Vector,
    p_bot: Vector,
    half_width: float = 0.024,
    mat_index: int = 0,
) -> None:
    """Add a cross-card translucent rain streak ribbon (2 crossed quads so visible from all angles)."""
    axis = p_bot - p_top
    if axis.length < 0.08:
        return
    fwd = axis.normalized()
    # Two orthogonal lateral vectors facing Cam_Main and perpendicular
    side1 = fwd.cross(Vector((0.43, -0.90, 0.0)))
    if side1.length < 1e-4:
        side1 = Vector((1.0, 0.0, 0.0))
    side1.normalize()
    side2 = fwd.cross(side1).normalized()

    for side in (side1, side2):
        off = side * half_width
        v0 = bm.verts.new(p_top - off)
        v1 = bm.verts.new(p_top + off)
        v2 = bm.verts.new(p_bot + off)
        v3 = bm.verts.new(p_bot - off)
        f = bm.faces.new((v0, v1, v2, v3))
        f.smooth = False
        f.material_index = mat_index
        uvs = ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0))
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv


def _add_box_prism(
    bm: bmesh.types.BMesh,
    center: Tuple[float, float, float],
    size: Tuple[float, float, float],
    rot_z: float = 0.0,
    mat_index: int = 0,
) -> None:
    """Add an oriented flat-shaded architectural prism."""
    cx, cy, cz = center
    sx, sy, sz = size
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    touched = {f for v in ret["verts"] for f in v.link_faces}
    for f in touched:
        f.smooth = False
        f.material_index = mat_index


def _add_pitched_house(
    bm: bmesh.types.BMesh,
    x: float,
    y: float,
    z_ground: float,
    w: float,
    d: float,
    h: float,
    rot_z: float = 0.0,
    wall_mat_idx: int = 0,
    roof_mat_idx: int = 1,
) -> None:
    """Add a grounded miniature town house with buried foundation skirt & terracotta pitched gable roof."""
    skirt = 0.14
    total_h = h + skirt
    z_mid = z_ground + 0.5 * (h - skirt)
    _add_box_prism(bm, (x, y, z_mid), (w, d, total_h), rot_z=rot_z, mat_index=wall_mat_idx)

    # Pitched triangular-prism roof with slight eaves overhang
    ew = w * 0.56
    ed = d * 0.56
    z_eave = z_ground + h - 0.01
    z_ridge = z_eave + max(0.06, min(w, d) * 0.42)
    rot_m = Matrix.Rotation(rot_z, 3, "Z")

    def _xf(lx: float, ly: float, lz: float) -> Vector:
        p = rot_m @ Vector((lx, ly, 0.0))
        return Vector((x + p.x, y + p.y, lz))

    v_fl = bm.verts.new(_xf(-ew, -ed, z_eave))
    v_fr = bm.verts.new(_xf(+ew, -ed, z_eave))
    v_bl = bm.verts.new(_xf(-ew, +ed, z_eave))
    v_br = bm.verts.new(_xf(+ew, +ed, z_eave))
    v_rl = bm.verts.new(_xf(-ew, 0.0, z_ridge))
    v_rr = bm.verts.new(_xf(+ew, 0.0, z_ridge))

    roof_faces = [
        (v_fl, v_fr, v_rr, v_rl),
        (v_br, v_bl, v_rl, v_rr),
        (v_bl, v_fl, v_rl),
        (v_fr, v_br, v_rr),
        (v_bl, v_br, v_fr, v_fl),
    ]
    for verts in roof_faces:
        f = bm.faces.new(verts)
        f.smooth = False
        f.material_index = roof_mat_idx


def _add_stylized_tree(
    bm: bmesh.types.BMesh,
    x: float,
    y: float,
    z_ground: float,
    scale: float,
    conifer: bool,
    trunk_mat_idx: int = 0,
    foliage_mat_idx: int = 1,
) -> None:
    """Add a grounded stylized conifer (Karadeniz spruce) or broadleaf orchard tree."""
    trunk_h = (0.14 if conifer else 0.11) * scale
    trunk_r = 0.024 * scale
    ret_t = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=6,
        radius1=trunk_r * 1.2,
        radius2=trunk_r * 0.85,
        depth=trunk_h + 0.06,
        matrix=Matrix.Translation((x, y, z_ground + 0.5 * trunk_h - 0.03)),
    )
    for f in {f for v in ret_t["verts"] for f in v.link_faces}:
        f.smooth = False
        f.material_index = trunk_mat_idx

    if conifer:
        # 2-tiered spruce crown
        tiers = (
            (z_ground + trunk_h + 0.08 * scale, 0.13 * scale, 0.22 * scale),
            (z_ground + trunk_h + 0.21 * scale, 0.095 * scale, 0.19 * scale),
        )
        for zc, rad, dep in tiers:
            ret_c = bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=7,
                radius1=rad,
                radius2=0.012 * scale,
                depth=dep,
                matrix=Matrix.Translation((x, y, zc)),
            )
            for f in {f for v in ret_c["verts"] for f in v.link_faces}:
                f.smooth = True
                f.material_index = foliage_mat_idx
    else:
        # Rounded orchard crown
        mat_c = (
            Matrix.Translation((x, y, z_ground + trunk_h + 0.08 * scale))
            @ Matrix.Diagonal((0.12 * scale, 0.12 * scale, 0.095 * scale, 1.0))
        )
        ret_c = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=mat_c)
        for f in {f for v in ret_c["verts"] for f in v.link_faces}:
            f.smooth = True
            f.material_index = foliage_mat_idx


# =============================================================================
# 3. REGIME 1 (F1–120): OROGRAPHIC PRECIPITATION & FÖHN WIND SYSTEM
# =============================================================================

def build_coastal_sea_block(col: bpy.types.Collection) -> bpy.types.Object:
    """Build `Deniz_Su_Bloku`: translucent coastal sea volume conforming to coastline & seabed (`F1–120`)."""
    mat_water = _get_mat(
        "sea_water", config.hex_to_linear_rgba("#127A94", 0.72), roughness=0.08, alpha=0.72, shadow_transparent=True
    )
    mat_cutaway = _get_mat(
        "sea_cutaway", config.hex_to_linear_rgba("#0B4E6B", 0.68), roughness=0.14, alpha=0.68, shadow_transparent=True
    )

    nx, ny = 42, 56
    ys = np.linspace(config.Y_MIN, config.Y_MAX, ny, dtype=np.float64)

    # Locate exact organic shoreline X for every row so the water tucks cleanly into the beach
    x_probe = np.linspace(-6.4, -3.6, 85, dtype=np.float64)
    shore_x = np.empty(ny, dtype=np.float64)
    for iy, yv in enumerate(ys):
        zs = config.evaluate_orographic_dem(x_probe, np.full_like(x_probe, yv))["z_terrain"]
        land_idx = np.where(zs >= 0.0)[0]
        shore_x[iy] = float(x_probe[land_idx[0]]) + 0.14 if land_idx.size > 0 else (config.X_COAST + 0.14)

    us = np.linspace(0.0, 1.0, nx, dtype=np.float64)
    X_grid = config.X_MIN + us[None, :] * (shore_x[:, None] - config.X_MIN)
    Y_grid = np.repeat(ys[:, None], nx, axis=1)
    Z_bed = config.evaluate_orographic_dem(X_grid, Y_grid)["z_terrain"]

    # Gentle coastal surface swell (pinned flat along exact perimeter walls)
    edge_env = (
        config.smootherstep(0.0, 0.12, us)[None, :]
        * (1.0 - config.smootherstep(0.84, 1.0, us))[None, :]
        * config.smootherstep(0.0, 0.12, np.linspace(0.0, 1.0, ny))[:, None]
        * (1.0 - config.smootherstep(0.88, 1.0, np.linspace(0.0, 1.0, ny)))[:, None]
    )
    Z_top = (
        config.SEA_LEVEL_Z
        + 0.016 * edge_env * np.sin(2.4 * X_grid + 0.9 * Y_grid) * np.cos(1.3 * Y_grid - 0.5 * X_grid)
    )

    bm = bmesh.new()
    top_verts = [[bm.verts.new((float(X_grid[iy, ix]), float(Y_grid[iy, ix]), float(Z_top[iy, ix])))
                  for ix in range(nx)] for iy in range(ny)]

    # Top water surface (slot 0, smooth)
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((
                top_verts[iy][ix],
                top_verts[iy][ix + 1],
                top_verts[iy + 1][ix + 1],
                top_verts[iy + 1][ix],
            ))
            f.smooth = True
            f.material_index = 0

    # Vertical translucent cutaway side walls along X = X_MIN, Y = Y_MIN (hero front), Y = Y_MAX
    def _add_wall_strip(top_row: List[bmesh.types.BMVert], coords_xy: List[Tuple[float, float, float]], flip: bool) -> None:
        bot_row = [
            bm.verts.new((x_w, y_w, min(config.SEA_LEVEL_Z - 0.010, z_b + 0.002)))
            for x_w, y_w, z_b in coords_xy
        ]
        for k in range(len(top_row) - 1):
            quad = (
                (top_row[k], bot_row[k], bot_row[k + 1], top_row[k + 1])
                if not flip
                else (top_row[k + 1], bot_row[k + 1], bot_row[k], top_row[k])
            )
            f = bm.faces.new(quad)
            f.smooth = False
            f.material_index = 1

    # Front wall (Y = Y_MIN, iy = 0)
    _add_wall_strip(
        [top_verts[0][ix] for ix in range(nx)],
        [(float(X_grid[0, ix]), float(Y_grid[0, ix]), float(Z_bed[0, ix])) for ix in range(nx)],
        flip=False,
    )
    # Back wall (Y = Y_MAX, iy = ny - 1)
    _add_wall_strip(
        [top_verts[ny - 1][ix] for ix in range(nx)],
        [(float(X_grid[ny - 1, ix]), float(Y_grid[ny - 1, ix]), float(Z_bed[ny - 1, ix])) for ix in range(nx)],
        flip=True,
    )
    # Left sea edge wall (X = X_MIN, ix = 0)
    _add_wall_strip(
        [top_verts[iy][0] for iy in range(ny)],
        [(float(X_grid[iy, 0]), float(Y_grid[iy, 0]), float(Z_bed[iy, 0])) for iy in range(ny)],
        flip=True,
    )

    return _finalize_bmesh_object(
        "Deniz_Su_Bloku",
        bm,
        col,
        [mat_water, mat_cutaway],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )


def build_orographic_settlements_and_biomes(col: bpy.types.Collection) -> List[bpy.types.Object]:
    """Build coastal fishing town + pier + boats, windward lush forest, and leeward town + orchards (`F1–120`)."""
    mat_wall = _get_mat("town_wall", config.hex_to_linear_rgba("#EAE4D8"), roughness=0.68)
    mat_roof = _get_mat("town_roof", config.hex_to_linear_rgba("#B85032"), roughness=0.62)
    mat_pier = _get_mat("pier_wood", config.hex_to_linear_rgba("#7C5A3B"), roughness=0.75)
    mat_boat = _get_mat("boat_hull", config.hex_to_linear_rgba("#F1F5F9"), roughness=0.38)
    mat_trunk = _get_mat("tree_trunk", config.hex_to_linear_rgba("#5C4030"), roughness=0.82)
    mat_forest = _get_mat("forest_lush", config.hex_to_linear_rgba("#295A31"), roughness=0.72)
    mat_orchard = _get_mat("orchard_foliage", config.hex_to_linear_rgba("#6B7D44"), roughness=0.70)

    props = config.get_orographic_props()
    created: List[bpy.types.Object] = []

    # 1. Coastal fishing town + timber harbor pier + 2 moored Karadeniz fishing boats
    bm_coast = bmesh.new()
    for idx, h_spec in enumerate(props["coast_town"]):
        _add_pitched_house(
            bm_coast,
            float(h_spec["x"]),
            float(h_spec["y"]),
            float(h_spec["z"]),
            float(h_spec["w"]),
            float(h_spec["d"]),
            float(h_spec["h"]),
            rot_z=math.radians(-8.0 + idx * 5.0),
            wall_mat_idx=0,
            roof_mat_idx=1,
        )

    # Timber jetty & pilings
    pier = props["coast_pier"]
    px, py, pz = float(pier["x"]), float(pier["y"]), float(pier["z"])
    plen, pwid = float(pier["length"]), float(pier["width"])
    _add_box_prism(bm_coast, (px - 0.15, py, pz + 0.02), (plen, pwid, 0.045), mat_index=2)
    for dx_p in (-0.52, -0.22, +0.08):
        for dy_p in (-0.08, +0.08):
            _add_box_prism(bm_coast, (px + dx_p, py + dy_p, pz - 0.24), (0.04, 0.04, 0.52), mat_index=2)

    # 2 miniature coastal fishing boats floating near the harbor jetty
    for bx, by, brot in ((-6.10, -1.25, 0.28), (-5.85, -0.22, -0.34)):
        _add_box_prism(bm_coast, (bx, by, 0.03), (0.34, 0.13, 0.065), rot_z=brot, mat_index=3)
        _add_box_prism(bm_coast, (bx - 0.03, by, 0.085), (0.12, 0.09, 0.065), rot_z=brot, mat_index=1)

    created.append(
        _finalize_bmesh_object(
            "Kiyi_Kasaba_Yerlesim",
            bm_coast,
            col,
            [mat_wall, mat_roof, mat_pier, mat_boat],
            cast_shadow=True,
            vis_range=(config.FRAME_START, config.REGIME_1_END),
        )
    )

    # 2. Lush windward coastal forest clusters (dense Doğu Karadeniz temperate spruce belt!)
    bm_forest = bmesh.new()
    rng = np.random.default_rng(9321)
    cand_x = rng.uniform(-4.55, -0.65, size=480)
    cand_y = rng.uniform(-6.20, +6.20, size=480)
    dem_c = config.evaluate_orographic_dem(cand_x, cand_y)
    placed_trees = 0
    for i in range(len(cand_x)):
        if placed_trees >= 155:
            break
        if dem_c["sea_mask"][i] > 0.08:
            continue
        if dem_c["windward_forest_mask"][i] < 0.36 or dem_c["cliff_rock_mask"][i] > 0.58:
            continue
        x_t, y_t, z_t = float(cand_x[i]), float(cand_y[i]), float(dem_c["z_terrain"][i])
        if z_t < 0.08 or z_t > 2.35:
            continue
        # Keep coastal town footprint clear
        if x_t < -4.25 and -1.85 < y_t < 1.15:
            continue
        sc = float(rng.uniform(0.75, 1.32))
        _add_stylized_tree(bm_forest, x_t, y_t, z_t, sc, conifer=(i % 5 != 0), trunk_mat_idx=0, foliage_mat_idx=1)
        placed_trees += 1

    created.append(
        _finalize_bmesh_object(
            "Yamac_Orman_Kumesi",
            bm_forest,
            col,
            [mat_trunk, mat_forest],
            cast_shadow=True,
            vis_range=(config.FRAME_START, config.REGIME_1_END),
        )
    )

    # 3. Interior leeward rain-shadow town + sun-baked orchards
    bm_lee = bmesh.new()
    v_houses = props["valley_town"]
    for idx, h_spec in enumerate(v_houses):
        _add_pitched_house(
            bm_lee,
            float(h_spec["x"]),
            float(h_spec["y"]),
            float(h_spec["z"]),
            float(h_spec["w"]),
            float(h_spec["d"]),
            float(h_spec["h"]),
            rot_z=math.radians(10.0 - idx * 4.5),
            wall_mat_idx=0,
            roof_mat_idx=1,
        )

    # Organized rows of dry Anatolian valley orchards framing the interior town
    orchard_rows = [
        (6.45, -3.10, 6.45, -1.65, 5),
        (6.95, -3.10, 6.95, -1.65, 5),
        (9.55, -2.10, 9.55, +1.90, 8),
        (10.10, -2.10, 10.10, +1.90, 8),
        (6.55, +1.65, 8.95, +1.65, 6),
        (6.55, +2.25, 8.95, +2.25, 6),
    ]
    for x0, y0, x1, y1, count in orchard_rows:
        for k in range(count):
            t = k / max(1.0, float(count - 1))
            ox = x0 + t * (x1 - x0) + float(rng.uniform(-0.07, 0.07))
            oy = y0 + t * (y1 - y0) + float(rng.uniform(-0.07, 0.07))
            oz = config.oro_terrain_height_at(ox, oy)
            _add_stylized_tree(
                bm_lee, ox, oy, oz, float(rng.uniform(0.75, 1.05)), conifer=False, trunk_mat_idx=2, foliage_mat_idx=3
            )

    created.append(
        _finalize_bmesh_object(
            "Ic_Kasaba_Bahceler",
            bm_lee,
            col,
            [mat_wall, mat_roof, mat_trunk, mat_orchard],
            cast_shadow=True,
            vis_range=(config.FRAME_START, config.REGIME_1_END),
        )
    )
    return created


def build_leeward_snow_melt_layer(col: bpy.types.Collection) -> bpy.types.Object:
    """Build `Kar_Ortusu_Yamaç`: 25-step Shape-Keyed leeward snowpack receding dramatically S1 -> S2."""
    mat_snow = _get_mat("snow_layer", config.hex_to_linear_rgba("#F1F6FC"), roughness=0.38)

    nx, ny = 68, 72
    xs = np.linspace(-1.45, +4.90, nx, dtype=np.float64)
    ys = np.linspace(-6.75, +6.75, ny, dtype=np.float64)
    X, Y = np.meshgrid(xs, ys, indexing="xy")

    dem = config.evaluate_orographic_dem(X, Y, config.DEFAULT_MOUNTAIN_HEIGHT_M)
    Z_terr = dem["z_terrain"]
    ridge_norm = dem["ridge_norm"]
    cliff = dem["cliff_rock_mask"]
    is_lee = dem["is_leeward"]
    snow_pot = dem["snow_potential_mask"]

    # Organic wind-drifted snowline perturbation
    drift = 0.06 * np.sin(0.95 * Y + 0.5 * X) + 0.04 * np.cos(1.65 * Y - 0.8 * X)

    def _eval_snow_coords(melt_frac: float) -> np.ndarray:
        """Compute displaced snow shell vertex coords for melt_frac in [0 (S1 full), 1 (S2 melted)]."""
        # S1 (melt=0): thick snowpack covers crest + sweeps down mid-leeward slope (ridge_norm >= 0.30)!
        # S2 (melt=1): scorching +10°C Föhn melts leeward snow dramatically back up to ridge_norm >= 0.84!
        lee_threshold = 0.28 + 0.58 * melt_frac
        wind_threshold = 0.56 + 0.14 * melt_frac
        thresh = (1.0 - is_lee) * wind_threshold + is_lee * lee_threshold + drift

        cover = config.smootherstep(thresh - 0.07, thresh + 0.14, ridge_norm) * (1.0 - 0.45 * cliff)
        cover = np.clip(cover * (0.45 + 0.55 * np.maximum(snow_pot, is_lee * (1.0 - melt_frac))), 0.0, 1.0)
        # Keep block outer Y edges clean
        y_fade = 1.0 - config.smootherstep(6.20, 6.75, np.abs(Y))
        cover *= y_fade

        # Thick snow rises +0.068 BU proud of terrain; melted snow tucks -0.095 BU cleanly beneath rock!
        dz = -0.095 + 0.163 * cover
        coords = np.empty((nx * ny, 3), dtype=np.float32)
        coords[:, 0] = X.ravel().astype(np.float32)
        coords[:, 1] = Y.ravel().astype(np.float32)
        coords[:, 2] = (Z_terr + dz).ravel().astype(np.float32)
        return coords

    # Build base grid mesh from S1 full state
    coords_basis = _eval_snow_coords(0.0)
    faces = []
    for iy in range(ny - 1):
        r0 = iy * nx
        r1 = (iy + 1) * nx
        for ix in range(nx - 1):
            faces.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))

    mesh = bpy.data.meshes.new("Kar_Ortusu_Yamac_Mesh")
    mesh.from_pydata(coords_basis.tolist(), [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(mat_snow)
    mesh.update()

    obj = bpy.data.objects.new("Kar_Ortusu_Yamaç", mesh)
    _link_exclusively(obj, col)
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False

    # 25 sequential Shape Keys across F1..120 driven smoothly by `fohn_blend_at_frame`
    n_steps = 25
    obj.shape_key_add(name="Basis", from_mix=False)
    for k in range(n_steps):
        mf = k / float(n_steps - 1)
        kb = obj.shape_key_add(name=f"Melt_{k:02d}", from_mix=False)
        kb.data.foreach_set("co", _eval_snow_coords(mf).ravel())

    sk = obj.data.shape_keys
    sk.use_relative = True
    sample_frames = list(range(1, 45, 11)) + list(range(45, 76, 3)) + [85, 100, 120]
    sample_frames = sorted(set(sample_frames))

    for k in range(n_steps):
        kb = sk.key_blocks[f"Melt_{k:02d}"]
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        for f in sample_frames:
            s = config.fohn_blend_at_frame(f) * float(n_steps - 1)
            w = max(0.0, 1.0 - abs(s - float(k)))
            kb.value = w
            kb.keyframe_insert(data_path="value", frame=f)

    _set_fcurve_interp(sk.animation_data, interpolation="LINEAR")
    _set_vis_window(obj, config.FRAME_START, config.REGIME_1_END)
    return obj


def build_orographic_cloud_deck(col: bpy.types.Collection) -> bpy.types.Object:
    """Build `Bulut_Orografik`: sculpted cumulus/stratus deck anchored at `z_LCL`, stopping sharply at crest."""
    mat_light = _get_mat(
        "cloud_light", config.hex_to_linear_rgba("#F5F8FC", 0.90), roughness=0.88, alpha=0.90, shadow_transparent=True
    )
    mat_base = _get_mat(
        "cloud_base", config.hex_to_linear_rgba("#8A98A8", 0.92), roughness=0.92, alpha=0.92, shadow_transparent=True
    )

    phys = config.evaluate_orographic_physics()
    z_lcl_bu = float(phys["z_lcl_bu"])  # ~0.469 BU (375 m)

    bm = bmesh.new()
    rng = np.random.default_rng(4091)

    # 1. Flat-bottomed condensation stratus/cumulus base anchored at z = z_LCL on windward slope!
    #    Extends from offshore condensation onset (X ~ -4.8) across windward slope up to crest brow (X ~ +0.35),
    #    stopping abruptly on the crest ("Föhn Duvarı") so leeward sky stays crystal-clear!
    base_rows_y = np.linspace(-5.2, +5.2, 8)
    seed_id = 10
    for iy, y_c in enumerate(base_rows_y):
        # Windward condensation belt (X in [-4.5, -1.2]) sitting cleanly above slope and flat at z_LCL
        for ix, x_c in enumerate((-4.35, -3.25, -2.15, -1.10)):
            jx = x_c + float(rng.uniform(-0.28, 0.28))
            jy = y_c + float(rng.uniform(-0.32, 0.32))
            z_terr = config.oro_terrain_height_at(jx, jy)
            z_floor = max(z_lcl_bu + 0.42, z_terr + 0.65)
            rx = float(rng.uniform(0.75, 1.05))
            ry = float(rng.uniform(0.82, 1.18))
            rz = float(rng.uniform(0.36, 0.54))
            # Dark rain-bearing lower base (slot 1)
            _add_organic_cloud_puff(
                bm,
                (jx, jy, z_floor + rz * 0.45),
                (rx, ry, rz),
                subdivisions=2,
                flatten_bottom_z=z_floor,
                noise_amp=0.14,
                seed=seed_id,
                mat_index=1,
            )
            # Bright sunlit cumulus turret perched above (slot 0)
            _add_organic_cloud_puff(
                bm,
                (jx + 0.14, jy, z_floor + rz * 1.25 + 0.12 * ix),
                (rx * 0.92, ry * 0.88, rz * (1.05 + 0.18 * ix)),
                subdivisions=2,
                flatten_bottom_z=z_floor + 0.18,
                noise_amp=0.17,
                seed=seed_id + 100,
                mat_index=0,
            )
            seed_id += 1

    # 2. Dramatic billowing "Föhn Duvarı" (Crest Cap Cloud) hugging the alpine spine (X in [-0.85, +0.42])
    #    and terminating sharply right at the crest brow!
    for y_c in np.linspace(-5.4, +5.4, 11):
        crest_x_y = config.X_CREST + 0.55 * math.sin(0.42 * y_c - 0.5)
        jx = crest_x_y - float(rng.uniform(0.10, 0.48))
        jy = y_c + float(rng.uniform(-0.25, 0.25))
        z_terr = config.oro_terrain_height_at(jx, jy)
        z_cap = max(z_terr + 0.42, 2.75)
        rx = float(rng.uniform(0.68, 0.95))
        ry = float(rng.uniform(0.78, 1.08))
        rz = float(rng.uniform(0.46, 0.68))
        # Clamp right edge sharply so cloud never bleeds over the leeward rain-shadow valley
        _add_organic_cloud_puff(
            bm,
            (min(jx, crest_x_y + 0.05), jy, z_cap + 0.18),
            (rx, ry, rz),
            subdivisions=2,
            flatten_bottom_z=z_terr + 0.28,
            flatten_top_z=3.85,
            noise_amp=0.16,
            seed=seed_id + 300,
            mat_index=0,
        )
        seed_id += 1

    obj = _finalize_bmesh_object(
        "Bulut_Orografik",
        bm,
        col,
        [mat_light, mat_base],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )

    # Subtle living cumulus swell across F1..120
    for f, sc_z, dz in ((1, 0.96, 0.00), (25, 1.00, 0.02), (60, 1.03, 0.04), (85, 1.06, 0.06), (120, 1.02, 0.02)):
        obj.scale = (1.0, 1.0, sc_z)
        obj.location = (0.0, 0.0, dz)
        obj.keyframe_insert(data_path="scale", frame=f)
        obj.keyframe_insert(data_path="location", frame=f)
    _set_fcurve_interp(obj.animation_data, interpolation="LINEAR", data_path_filter="scale")
    _set_fcurve_interp(obj.animation_data, interpolation="LINEAR", data_path_filter="location")
    return obj


def build_orographic_precipitation_curtains(col: bpy.types.Collection) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Build `Yagis_Yagmur_Perdesi` (diagonal windward rain streaks) & `Yagis_Kar_Perdesi` (high-crest snow)."""
    mat_rain = _get_mat(
        "rain_curtain",
        config.hex_to_linear_rgba("#38BDF8", 0.58),
        roughness=0.18,
        alpha=0.58,
        emission_strength=0.35,
        shadow_transparent=True,
    )
    mat_snow = _get_mat(
        "snow_curtain",
        config.hex_to_linear_rgba("#F8FAFC", 0.85),
        roughness=0.65,
        alpha=0.85,
        emission_strength=0.25,
        shadow_transparent=True,
    )

    phys = config.evaluate_orographic_physics()
    z_lcl_bu = float(phys["z_lcl_bu"])
    rng = np.random.default_rng(7712)

    # 1. Diagonal falling windward rain curtain (`T > 0°C`, lower & mid windward slope X in [-4.5, -1.25])
    bm_rain = bmesh.new()
    uv_rain = bm_rain.loops.layers.uv.new("UVMap")
    for _ in range(185):
        xr = float(rng.uniform(-4.50, -1.25))
        yr = float(rng.uniform(-5.10, +5.10))
        z_ground = max(0.02, config.oro_terrain_height_at(xr, yr))
        z_cloud = max(z_lcl_bu + 0.62, z_ground + 0.78)
        # Diagonal onshore wind slant (+X drift as rain falls)
        fall_h = z_cloud - z_ground
        if fall_h < 0.25:
            continue
        slant_x = fall_h * 0.22
        p_top = Vector((xr - slant_x * 0.5, yr, z_cloud))
        p_bot = Vector((xr + slant_x * 0.5, yr, z_ground + 0.04))
        _add_rain_streak(bm_rain, uv_rain, p_top, p_bot, half_width=float(rng.uniform(0.018, 0.028)), mat_index=0)

    rain_obj = _finalize_bmesh_object(
        "Yagis_Yagmur_Perdesi",
        bm_rain,
        col,
        [mat_rain],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )

    # Gentle shimmer animation on rain curtain
    for f in range(1, 121, 12):
        phase = (f % 24) / 24.0
        rain_obj.location = (0.04 * phase, 0.0, -0.06 * phase)
        rain_obj.keyframe_insert(data_path="location", frame=f)
    _set_fcurve_interp(rain_obj.animation_data, interpolation="LINEAR", data_path_filter="location")

    # 2. High-crest snow puffs (`T <= 0°C` / alpine upper slope near crest X in [-1.55, +0.25])
    bm_snow = bmesh.new()
    for i in range(125):
        xs = float(rng.uniform(-1.55, +0.22))
        ys = float(rng.uniform(-5.10, +5.10))
        z_ground = config.oro_terrain_height_at(xs, ys)
        if z_ground < 1.35:
            continue
        z_puff = z_ground + float(rng.uniform(0.14, 0.92))
        rad = float(rng.uniform(0.045, 0.088))
        ret = bmesh.ops.create_icosphere(
            bm_snow,
            subdivisions=1,
            radius=rad,
            matrix=Matrix.Translation((xs, ys, z_puff)),
        )
        for f in {f for v in ret["verts"] for f in v.link_faces}:
            f.smooth = True
            f.material_index = 0

    snow_obj = _finalize_bmesh_object(
        "Yagis_Kar_Perdesi",
        bm_snow,
        col,
        [mat_snow],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )
    for f in range(1, 121, 15):
        phase = math.sin(f * 0.25)
        snow_obj.location = (0.03 * phase, 0.02 * phase, -0.05 * ((f % 30) / 30.0))
        snow_obj.keyframe_insert(data_path="location", frame=f)
    _set_fcurve_interp(snow_obj.animation_data, interpolation="LINEAR", data_path_filter="location")

    return rain_obj, snow_obj


def build_orographic_streamlines(col: bpy.types.Collection) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """Build `Akis_Nemli_Yukselen` (cyan windward ascent) & `Akis_Fohn_Sicak` (warm red-orange Föhn descent)."""
    mat_humid = _get_mat(
        "flow_humid_cool",
        config.hex_to_linear_rgba("#0EA5E9", 0.92),
        roughness=0.25,
        alpha=0.92,
        emission_strength=0.65,
        shadow_transparent=True,
    )
    mat_fohn = _get_mat(
        "flow_fohn_warm",
        config.hex_to_linear_rgba("#EA580C", 0.94),
        roughness=0.22,
        alpha=0.94,
        emission_strength=0.95,
        shadow_transparent=True,
    )

    # 1. Moist Coastal Ascending Streamlines (`Akis_Nemli_Yukselen`, 4 crisp parallel lanes across Y)
    bm_up = bmesh.new()
    y_lanes = (-4.55, -1.65, +1.55, +4.45)
    for lane_idx, y_l in enumerate(y_lanes):
        crest_x_l = config.X_CREST + 0.55 * math.sin(0.42 * y_l - 0.5)
        xs = np.linspace(-11.2, crest_x_l - 0.05, 34, dtype=np.float64)
        pts: List[Vector] = []
        for xv in xs:
            z_t = max(0.0, config.oro_terrain_height_at(float(xv), y_l))
            # Smooth buoyancy clearance rising gracefully over sea and up windward mountain face
            sea_lift = 0.42 + 0.14 * math.sin(0.65 * float(xv) + lane_idx)
            slope_clear = 0.46 * config.smootherstep_scalar(-5.2, -0.5, float(xv))
            zv = max(z_t + 0.36, sea_lift + 0.72 * z_t + slope_clear * 0.28)
            zv = min(zv, 3.65)
            pts.append(Vector((float(xv), y_l, float(zv))))
        _add_streamline_arrow(
            bm_up,
            pts,
            radius=0.095,
            oval_aspect=1.45,
            sides=10,
            head_len=0.58,
            head_radius_mult=2.3,
            mid_arrows=(0.30, 0.68),
            mat_index=0,
        )

    up_obj = _finalize_bmesh_object(
        "Akis_Nemli_Yukselen",
        bm_up,
        col,
        [mat_humid],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )

    # 2. Warm Descending Föhn Streamlines + Curling Valley Gust Arrows (`Akis_Fohn_Sicak`)
    bm_fohn = bmesh.new()
    for lane_idx, y_l in enumerate(y_lanes):
        crest_x_l = config.X_CREST + 0.55 * math.sin(0.42 * y_l - 0.5)
        xs = np.linspace(crest_x_l + 0.32, +11.15, 36, dtype=np.float64)
        pts = []
        for xv in xs:
            z_t = config.oro_terrain_height_at(float(xv), y_l)
            # Sweeps steeply down leeward slope, then curls gently upward into warm dry valley gusts!
            valley_curl = 0.24 * config.smootherstep_scalar(5.2, 10.8, float(xv)) * (
                0.55 + 0.45 * math.sin(0.85 * (float(xv) - 5.2) + lane_idx * 0.7)
            )
            zv = z_t + 0.38 + valley_curl
            pts.append(Vector((float(xv), y_l, float(zv))))
        _add_streamline_arrow(
            bm_fohn,
            pts,
            radius=0.105,
            oval_aspect=1.50,
            sides=10,
            head_len=0.62,
            head_radius_mult=2.35,
            mid_arrows=(0.34, 0.68),
            mat_index=0,
        )

        # Secondary curling warm gust eddy rising off the leeward valley plain (dramatic Föhn thermal visual!)
        if lane_idx in (0, 2):
            eddy_pts: List[Vector] = []
            for k in range(18):
                t = k / 17.0
                ex = 5.6 + 3.4 * t + 0.45 * math.sin(t * math.pi * 1.4)
                ey = y_l + 0.65 * math.sin(t * math.pi)
                ez = config.oro_terrain_height_at(ex, ey) + 0.34 + 0.78 * math.sin(t * math.pi * 0.85)
                eddy_pts.append(Vector((ex, ey, ez)))
            _add_streamline_arrow(
                bm_fohn,
                eddy_pts,
                radius=0.068,
                oval_aspect=1.35,
                sides=8,
                head_len=0.42,
                head_radius_mult=2.2,
                mat_index=0,
            )

    fohn_obj = _finalize_bmesh_object(
        "Akis_Fohn_Sicak",
        bm_fohn,
        col,
        [mat_fohn],
        cast_shadow=False,
        vis_range=(config.FRAME_START, config.REGIME_1_END),
    )

    # Intensify Föhn streamlines smoothly from S1 (moderate windward focus) -> S2 (vivid +10°C Föhn!)
    for f in (1, 25, 45, 60, 75, 85, 105, 120):
        b = config.fohn_blend_at_frame(f)
        sc = 0.72 + 0.34 * b
        fohn_obj.scale = (1.0, 1.0, sc)
        fohn_obj.location = (0.0, 0.0, 0.05 * b)
        fohn_obj.keyframe_insert(data_path="scale", frame=f)
        fohn_obj.keyframe_insert(data_path="location", frame=f)
    _set_fcurve_interp(fohn_obj.animation_data, interpolation="LINEAR", data_path_filter="scale")
    _set_fcurve_interp(fohn_obj.animation_data, interpolation="LINEAR", data_path_filter="location")

    return up_obj, fohn_obj


# =============================================================================
# 4. REGIME 2 (F121–180): FRONTAL / CEPHE PRECIPITATION SYSTEM
# =============================================================================

def build_plain_rural_settlement(col: bpy.types.Collection) -> bpy.types.Object:
    """Build `Ova_Kasaba_Yerlesim`: grounded Anatolian steppe village framing `Terrain_Ova` (`F121–240`)."""
    mat_wall = _get_mat("town_wall", config.hex_to_linear_rgba("#EAE4D8"), roughness=0.68)
    mat_roof = _get_mat("town_roof", config.hex_to_linear_rgba("#B85032"), roughness=0.62)
    mat_trunk = _get_mat("tree_trunk", config.hex_to_linear_rgba("#5C4030"), roughness=0.82)
    mat_orchard = _get_mat("orchard_foliage", config.hex_to_linear_rgba("#6B7D44"), roughness=0.70)

    bm = bmesh.new()
    houses = (
        (6.45, -1.65, 0.30, 0.22, 0.16, 8.0),
        (7.05, -1.35, 0.34, 0.24, 0.18, -5.0),
        (7.60, -1.80, 0.28, 0.20, 0.15, 12.0),
        (6.75, -0.75, 0.32, 0.22, 0.17, 4.0),
        (7.45, -0.60, 0.28, 0.22, 0.15, -10.0),
        (8.10, -1.10, 0.30, 0.20, 0.16, 6.0),
    )
    for hx, hy, hw, hd, hh, hdeg in houses:
        hz = config.plain_terrain_height_at(hx, hy)
        _add_pitched_house(bm, hx, hy, hz, hw, hd, hh, rot_z=math.radians(hdeg), wall_mat_idx=0, roof_mat_idx=1)

    # Sparse steppe poplar trees framing the Anatolian village
    for tx, ty in ((6.05, -1.95), (6.15, -0.45), (8.45, -1.50), (8.30, -0.40), (7.10, -2.30), (7.85, -2.25)):
        tz = config.plain_terrain_height_at(tx, ty)
        _add_stylized_tree(bm, tx, ty, tz, 0.92, conifer=False, trunk_mat_idx=2, foliage_mat_idx=3)

    return _finalize_bmesh_object(
        "Ova_Kasaba_Yerlesim",
        bm,
        col,
        [mat_wall, mat_roof, mat_trunk, mat_orchard],
        cast_shadow=True,
        vis_range=(config.REGIME_1_END + 1, config.FRAME_END),
    )


def _frontal_boundary_z(x: float, y: float, x_front: float = config.X_FRONT_SURFACE) -> float:
    """Exact inclined frontal interface height `z_front(x, y)` atop the advancing cold wedge."""
    z_ground = config.plain_terrain_height_at(x, y)
    front_curve = x_front + 0.42 * math.sin(0.45 * y + 0.2)
    d = max(0.0, front_curve - x)  # distance behind cold front nose (>= 0)
    # Realistic convex gravity-current head curving smoothly into a ~16° inclined frontal plane
    wedge_h = 2.15 * (1.0 - math.exp(-d / 5.4)) + 0.38 * math.sqrt(min(d, 1.8))
    return z_ground + wedge_h


def build_frontal_weather_system(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build Regime 2 (`F121–180`): Cold Wedge, Warm Streamlines, Frontal Cloud, Rain & Front Line."""
    mat_wedge = _get_mat(
        "front_cold_wedge",
        config.hex_to_linear_rgba("#2563EB", 0.36),
        roughness=0.18,
        alpha=0.36,
        emission_strength=0.18,
        shadow_transparent=True,
    )
    mat_cold_arrow = _get_mat(
        "flow_humid_cool",
        config.hex_to_linear_rgba("#38BDF8", 0.88),
        roughness=0.26,
        alpha=0.88,
        emission_strength=0.55,
        shadow_transparent=True,
    )
    mat_warm = _get_mat(
        "front_warm_flow",
        config.hex_to_linear_rgba("#F59E0B", 0.94),
        roughness=0.22,
        alpha=0.94,
        emission_strength=0.88,
        shadow_transparent=True,
    )
    mat_cloud_l = _get_mat(
        "cloud_light", config.hex_to_linear_rgba("#F5F8FC", 0.90), roughness=0.88, alpha=0.90, shadow_transparent=True
    )
    mat_cloud_b = _get_mat(
        "cloud_base", config.hex_to_linear_rgba("#7C8B9C", 0.92), roughness=0.92, alpha=0.92, shadow_transparent=True
    )
    mat_rain = _get_mat(
        "rain_curtain",
        config.hex_to_linear_rgba("#38BDF8", 0.58),
        roughness=0.18,
        alpha=0.58,
        emission_strength=0.35,
        shadow_transparent=True,
    )
    mat_front_line = _get_mat(
        "front_line_glow",
        config.hex_to_linear_rgba("#2563EB", 0.98),
        roughness=0.20,
        alpha=0.98,
        emission_strength=1.35,
        shadow_transparent=True,
    )

    vis_s3 = (config.REGIME_1_END + 1, config.REGIME_2_END)

    # 1. Translucent Advancing Cold Air Mass Wedge (`Cephe_Soguk_Kama`)
    nx, ny = 40, 38
    ys = np.linspace(-6.65, +6.65, ny, dtype=np.float64)
    us = np.linspace(0.0, 1.0, nx, dtype=np.float64)

    bm_w = bmesh.new()
    top_v: List[List[bmesh.types.BMVert]] = []
    bot_v: List[List[bmesh.types.BMVert]] = []

    for iy, yv in enumerate(ys):
        front_x_y = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * float(yv) + 0.2)
        t_row: List[bmesh.types.BMVert] = []
        b_row: List[bmesh.types.BMVert] = []
        for ix, uv in enumerate(us):
            xv = -11.65 + float(uv) * (front_x_y - (-11.65))
            zg = config.plain_terrain_height_at(xv, float(yv))
            zf = _frontal_boundary_z(xv, float(yv))
            # Crisp thin leading edge at uv == 1.0
            if ix == nx - 1:
                zf = zg + 0.08
            t_row.append(bm_w.verts.new((xv, float(yv), zf)))
            b_row.append(bm_w.verts.new((xv, float(yv), zg + 0.02)))
        top_v.append(t_row)
        bot_v.append(b_row)

    # Top inclined frontal surface + bottom terrain-hugging shell
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            ft = bm_w.faces.new((top_v[iy][ix], top_v[iy][ix + 1], top_v[iy + 1][ix + 1], top_v[iy + 1][ix]))
            ft.smooth = True
            ft.material_index = 0
            fb = bm_w.faces.new((bot_v[iy][ix], bot_v[iy + 1][ix], bot_v[iy + 1][ix + 1], bot_v[iy][ix + 1]))
            fb.smooth = True
            fb.material_index = 0

    # Side walls (front cutaway Y = -6.65, back Y = +6.65, rear X = -11.65, leading nose X = front_x)
    for ix in range(nx - 1):
        f_front = bm_w.faces.new((top_v[0][ix], bot_v[0][ix], bot_v[0][ix + 1], top_v[0][ix + 1]))
        f_front.smooth = False
        f_front.material_index = 0
        f_back = bm_w.faces.new((top_v[ny - 1][ix + 1], bot_v[ny - 1][ix + 1], bot_v[ny - 1][ix], top_v[ny - 1][ix]))
        f_back.smooth = False
        f_back.material_index = 0
    for iy in range(ny - 1):
        f_left = bm_w.faces.new((top_v[iy + 1][0], bot_v[iy + 1][0], bot_v[iy][0], top_v[iy][0]))
        f_left.smooth = False
        f_left.material_index = 0
        f_nose = bm_w.faces.new((top_v[iy][nx - 1], bot_v[iy][nx - 1], bot_v[iy + 1][nx - 1], top_v[iy + 1][nx - 1]))
        f_nose.smooth = False
        f_nose.material_index = 0

    wedge_obj = _finalize_bmesh_object(
        "Cephe_Soguk_Kama", bm_w, col, [mat_wedge], cast_shadow=False, vis_range=vis_s3
    )

    # Subtle internal cold-air push arrows inside the arctic wedge (`Cephe_Soguk_Oklar`)
    bm_ca = bmesh.new()
    for y_l in (-4.4, -1.5, +1.5, +4.4):
        pts_c = [
            Vector((xv, y_l, config.plain_terrain_height_at(xv, y_l) + 0.42))
            for xv in np.linspace(-10.2, -1.4, 14)
        ]
        _add_streamline_arrow(bm_ca, pts_c, radius=0.075, oval_aspect=1.35, sides=8, head_len=0.48, mat_index=0)
    cold_arrows_obj = _finalize_bmesh_object(
        "Cephe_Soguk_Oklar", bm_ca, col, [mat_cold_arrow], cast_shadow=False, vis_range=vis_s3
    )

    # 2. Rising Warm Humid Air Streamlines (`Cephe_Sicak_Akis`) gliding up the inclined frontal boundary!
    bm_warm = bmesh.new()
    for lane_idx, y_l in enumerate((-4.35, -1.45, +1.45, +4.35)):
        front_x_y = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * y_l + 0.2)
        xs_w = np.linspace(+10.8, -7.8, 34, dtype=np.float64)
        pts_w: List[Vector] = []
        for xv in xs_w:
            zg = config.plain_terrain_height_at(float(xv), y_l)
            if xv >= front_x_y:
                # Warm pre-frontal inflow sweeping westward along warm plain
                zw = zg + 0.44 + 0.08 * math.sin(0.55 * float(xv) + lane_idx)
            else:
                # Forced gliding ascent right above the inclined cold wedge interface!
                zw = _frontal_boundary_z(float(xv), y_l) + 0.34
            pts_w.append(Vector((float(xv), y_l, min(3.45, float(zw)))))
        _add_streamline_arrow(
            bm_warm,
            pts_w,
            radius=0.100,
            oval_aspect=1.45,
            sides=10,
            head_len=0.58,
            head_radius_mult=2.30,
            mid_arrows=(0.28, 0.65),
            mat_index=0,
        )

    warm_obj = _finalize_bmesh_object(
        "Cephe_Sicak_Akis", bm_warm, col, [mat_warm], cast_shadow=False, vis_range=vis_s3
    )

    # 3. Inclined Frontal Cloud Deck (`Bulut_Cephe`, nimbostratus + active front-nose cumulonimbus)
    bm_fc = bmesh.new()
    rng = np.random.default_rng(5123)
    seed_id = 500
    for y_c in np.linspace(-5.2, +5.2, 8):
        front_x_y = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * float(y_c) + 0.2)
        for ix, dx_behind in enumerate((0.15, 1.45, 2.95, 4.75, 6.80)):
            jx = front_x_y - dx_behind + float(rng.uniform(-0.32, 0.32))
            jy = float(y_c) + float(rng.uniform(-0.35, 0.35))
            z_base = _frontal_boundary_z(jx, jy) + 0.18
            rx = float(rng.uniform(0.85, 1.25))
            ry = float(rng.uniform(0.88, 1.22))
            rz = float(rng.uniform(0.40, 0.58)) if ix > 0 else float(rng.uniform(0.55, 0.78))
            # Dark rain-bearing frontal cloud underside (slot 1)
            _add_organic_cloud_puff(
                bm_fc,
                (jx, jy, z_base + rz * 0.42),
                (rx, ry, rz),
                subdivisions=2,
                flatten_bottom_z=z_base,
                noise_amp=0.15,
                seed=seed_id,
                mat_index=1,
            )
            # Sunlit sloped upper cloud bank (slot 0)
            _add_organic_cloud_puff(
                bm_fc,
                (jx - 0.15, jy, z_base + rz * 1.18),
                (rx * 0.94, ry * 0.90, rz * 1.10),
                subdivisions=2,
                flatten_bottom_z=z_base + 0.15,
                flatten_top_z=3.85,
                noise_amp=0.16,
                seed=seed_id + 200,
                mat_index=0,
            )
            seed_id += 1

    cloud_obj = _finalize_bmesh_object(
        "Bulut_Cephe", bm_fc, col, [mat_cloud_l, mat_cloud_b], cast_shadow=False, vis_range=vis_s3
    )

    # 4. Broad Frontal Rain Curtain (`Yagis_Cephe_Perdesi`) falling through the translucent cold wedge
    bm_fr = bmesh.new()
    uv_fr = bm_fr.loops.layers.uv.new("UVMap")
    for _ in range(180):
        yr = float(rng.uniform(-5.15, +5.15))
        front_x_y = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * yr + 0.2)
        # Concentrated behind active surface front (X in [front - 6.8, front + 0.15])
        xr = front_x_y - float(rng.power(0.75)) * 6.8 + 0.15
        z_ground = config.plain_terrain_height_at(xr, yr)
        z_top = _frontal_boundary_z(xr, yr) + 0.25
        if z_top - z_ground < 0.35:
            continue
        p_top = Vector((xr - 0.14, yr, z_top))
        p_bot = Vector((xr + 0.14, yr, z_ground + 0.04))
        _add_rain_streak(bm_fr, uv_fr, p_top, p_bot, half_width=float(rng.uniform(0.018, 0.028)), mat_index=0)

    rain_obj = _finalize_bmesh_object(
        "Yagis_Cephe_Perdesi", bm_fr, col, [mat_rain], cast_shadow=False, vis_range=vis_s3
    )

    # 5. Glowing Surface Frontal Boundary Line (`Cephe_Hatti_Seridi`) with synoptic cold-front triangles!
    bm_fl = bmesh.new()
    ny_line = 54
    ys_line = np.linspace(-6.60, +6.60, ny_line, dtype=np.float64)
    half_w = 0.095
    left_v: List[bmesh.types.BMVert] = []
    right_v: List[bmesh.types.BMVert] = []
    for yv in ys_line:
        fx = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * float(yv) + 0.2)
        zg = config.plain_terrain_height_at(fx, float(yv)) + 0.055
        left_v.append(bm_fl.verts.new((fx - half_w, float(yv), zg)))
        right_v.append(bm_fl.verts.new((fx + half_w, float(yv), zg)))
    for i in range(ny_line - 1):
        f = bm_fl.faces.new((left_v[i], right_v[i], right_v[i + 1], left_v[i + 1]))
        f.smooth = False
        f.material_index = 0

    # Synoptic meteorological blue triangles pointing eastward (+X) along the advancing front line
    for y_tri in np.linspace(-5.6, +5.6, 11):
        fx = config.X_FRONT_SURFACE + 0.42 * math.sin(0.45 * float(y_tri) + 0.2)
        zg = config.plain_terrain_height_at(fx + 0.22, float(y_tri)) + 0.065
        v0 = bm_fl.verts.new((fx + half_w, float(y_tri) - 0.28, zg))
        v1 = bm_fl.verts.new((fx + half_w + 0.46, float(y_tri), zg))
        v2 = bm_fl.verts.new((fx + half_w, float(y_tri) + 0.28, zg))
        ft = bm_fl.faces.new((v0, v1, v2))
        ft.smooth = False
        ft.material_index = 0

    line_obj = _finalize_bmesh_object(
        "Cephe_Hatti_Seridi", bm_fl, col, [mat_front_line], cast_shadow=False, vis_range=vis_s3
    )

    # Synchronized gentle eastward frontal advance across F121..180 (exact centered canonical alignment at F150!)
    for f, dx_adv in ((121, -0.75), (150, 0.0), (180, +0.65)):
        for m_obj in (wedge_obj, cold_arrows_obj, cloud_obj, rain_obj, line_obj):
            m_obj.location = (dx_adv, 0.0, 0.0)
            m_obj.keyframe_insert(data_path="location", frame=f)
        warm_obj.location = (dx_adv * 0.65, 0.0, 0.0)
        warm_obj.keyframe_insert(data_path="location", frame=f)

    for m_obj in (wedge_obj, cold_arrows_obj, warm_obj, cloud_obj, rain_obj, line_obj):
        _set_fcurve_interp(m_obj.animation_data, interpolation="LINEAR", data_path_filter="location")

    return {
        "cold_wedge": wedge_obj,
        "cold_arrows": cold_arrows_obj,
        "warm_flow": warm_obj,
        "frontal_cloud": cloud_obj,
        "frontal_rain": rain_obj,
        "front_line": line_obj,
    }


# =============================================================================
# 5. REGIME 3 (F181–240): CONVECTIVE / YÜKSELİM ("KIRKİKİNDİ") SYSTEM
# =============================================================================

def build_convective_weather_system(col: bpy.types.Collection) -> Dict[str, bpy.types.Object]:
    """Build Regime 3 (`F181–240`): Thermal Updrafts, Anvil Cumulonimbus (`Cb`), Rain Shaft & Lightning."""
    mat_thermal = _get_mat(
        "thermal_updraft",
        config.hex_to_linear_rgba("#F97316", 0.94),
        roughness=0.22,
        alpha=0.94,
        emission_strength=1.05,
        shadow_transparent=True,
    )
    mat_cloud_l = _get_mat(
        "cloud_light", config.hex_to_linear_rgba("#F5F8FC", 0.92), roughness=0.86, alpha=0.92, shadow_transparent=True
    )
    mat_storm_b = _get_mat(
        "cloud_storm_base",
        config.hex_to_linear_rgba("#4A5568", 0.94),
        roughness=0.92,
        alpha=0.94,
        shadow_transparent=True,
    )
    mat_rain_h = _get_mat(
        "rain_heavy",
        config.hex_to_linear_rgba("#2563EB", 0.66),
        roughness=0.16,
        alpha=0.66,
        emission_strength=0.42,
        shadow_transparent=True,
    )
    mat_lightning = _get_mat(
        "lightning_core",
        config.hex_to_linear_rgba("#FDE047", 1.0),
        roughness=0.10,
        alpha=1.0,
        emission_strength=5.5,
        shadow_transparent=True,
    )

    vis_s4 = (config.REGIME_2_END + 1, config.FRAME_END)
    z_lcl_cb = 1.62  # Crisp flat condensation base of the Cumulonimbus tower

    # 1. Rising Thermal Convection Spiral/Columns (`Termik_Yukselim_Okları`)
    bm_th = bmesh.new()
    n_spirals = 6
    for k in range(n_spirals):
        base_ang = 2.0 * math.pi * (k / float(n_spirals)) + 0.35
        pts_t: List[Vector] = []
        for s_i in range(24):
            t = s_i / 23.0
            # Starts wide on sun-baked steppe, spirals inward & rises powerfully into Cb belly
            rad = 3.55 * (1.0 - 0.62 * config.smootherstep_scalar(0.0, 0.85, t))
            ang = base_ang + 1.35 * t
            xt = rad * math.cos(ang)
            yt = rad * math.sin(ang) * 0.85
            zg = config.plain_terrain_height_at(xt, yt)
            zt = (zg + 0.14) + t * (z_lcl_cb + 0.25 - (zg + 0.14))
            pts_t.append(Vector((xt, yt, zt)))
        _add_streamline_arrow(
            bm_th,
            pts_t,
            radius=0.088,
            oval_aspect=1.35,
            sides=10,
            head_len=0.52,
            head_radius_mult=2.25,
            mid_arrows=(0.45,),
            mat_index=0,
        )

    # Subtle glowing sun-heated surface convection ring radiating on the steppe plain
    for ring_r in (2.35, 3.85):
        segs = 36
        inner_v = []
        outer_v = []
        for s in range(segs):
            ang = 2.0 * math.pi * (s / float(segs))
            xi, yi = (ring_r - 0.08) * math.cos(ang), (ring_r - 0.08) * math.sin(ang) * 0.86
            xo, yo = (ring_r + 0.08) * math.cos(ang), (ring_r + 0.08) * math.sin(ang) * 0.86
            zi = config.plain_terrain_height_at(xi, yi) + 0.045
            zo = config.plain_terrain_height_at(xo, yo) + 0.045
            inner_v.append(bm_th.verts.new((xi, yi, zi)))
            outer_v.append(bm_th.verts.new((xo, yo, zo)))
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm_th.faces.new((inner_v[s], outer_v[s], outer_v[sn], inner_v[sn]))
            f.smooth = False
            f.material_index = 0

    thermal_obj = _finalize_bmesh_object(
        "Termik_Yukselim_Okları", bm_th, col, [mat_thermal], cast_shadow=False, vis_range=vis_s4
    )
    for f, sc_z in ((181, 0.72), (200, 0.96), (220, 1.04), (240, 0.98)):
        thermal_obj.scale = (1.0, 1.0, sc_z)
        thermal_obj.keyframe_insert(data_path="scale", frame=f)
    _set_fcurve_interp(thermal_obj.animation_data, interpolation="LINEAR", data_path_filter="scale")

    # 2. Towering Sculpted 3D Anvil Cumulonimbus Cloud (`Bulut_Kumulonimbus`, strictly Z <= 4.25 BU!)
    bm_cb = bmesh.new()
    rng = np.random.default_rng(8442)
    seed_id = 800

    # (a) Flat dark storm base at z_LCL (slot 1 `cloud_storm_base`)
    base_ring_pts = [(0.0, 0.0, 1.65, 1.45, 0.44)]
    for k in range(10):
        ang = 2.0 * math.pi * (k / 10.0)
        r_b = float(rng.uniform(1.55, 2.35))
        base_ring_pts.append((
            r_b * math.cos(ang),
            r_b * math.sin(ang) * 0.84,
            float(rng.uniform(0.95, 1.32)),
            float(rng.uniform(0.88, 1.20)),
            float(rng.uniform(0.36, 0.48)),
        ))
    for bx, by, rx, ry, rz in base_ring_pts:
        _add_organic_cloud_puff(
            bm_cb,
            (bx, by, z_lcl_cb + rz * 0.48),
            (rx, ry, rz),
            subdivisions=2,
            flatten_bottom_z=z_lcl_cb,
            noise_amp=0.14,
            seed=seed_id,
            mat_index=1,
        )
        seed_id += 1

    # (b) Boiling vertical cauliflower convective turret column (Z = 2.05 -> 3.55 BU, slot 0 `cloud_light`)
    for tier_z, ring_r, count_t, rad_scale in (
        (2.25, 1.45, 8, 1.05),
        (2.82, 1.25, 7, 1.00),
        (3.32, 1.15, 7, 0.96),
    ):
        # Central core puff
        _add_organic_cloud_puff(
            bm_cb,
            (0.0, 0.0, tier_z),
            (1.45 * rad_scale, 1.30 * rad_scale, 0.62 * rad_scale),
            subdivisions=2,
            noise_amp=0.16,
            seed=seed_id,
            mat_index=0,
        )
        seed_id += 1
        for k in range(count_t):
            ang = 2.0 * math.pi * (k / float(count_t)) + tier_z * 0.8
            px = ring_r * math.cos(ang) + float(rng.uniform(-0.18, 0.18))
            py = ring_r * math.sin(ang) * 0.86 + float(rng.uniform(-0.18, 0.18))
            _add_organic_cloud_puff(
                bm_cb,
                (px, py, tier_z + float(rng.uniform(-0.10, 0.12))),
                (0.92 * rad_scale, 0.86 * rad_scale, 0.56 * rad_scale),
                subdivisions=2,
                noise_amp=0.17,
                seed=seed_id,
                mat_index=0,
            )
            seed_id += 1

    # (c) Iconic Flat-Topped Fibrous Anvil Crown (`Örs`, X in [-4.2, +5.6], Z in [3.48, 4.22 BU]!)
    anvil_specs = [
        # (cx, cy, cz, rx, ry, rz)
        (+0.20, 0.00, 3.82, 2.35, 1.95, 0.44),
        (-1.85, -0.45, 3.80, 1.65, 1.45, 0.36),
        (-1.75, +0.65, 3.78, 1.55, 1.35, 0.34),
        (-3.20, 0.10, 3.76, 1.20, 1.15, 0.28),
        (+2.15, -0.55, 3.82, 1.95, 1.55, 0.38),
        (+2.25, +0.65, 3.80, 1.85, 1.45, 0.36),
        (+3.95, -0.15, 3.78, 1.65, 1.35, 0.30),
        (+4.95, +0.25, 3.76, 1.15, 1.05, 0.24),
        # Overshooting convective dome above core (stays strictly <= 4.24 BU!)
        (+0.05, 0.05, 3.96, 1.18, 1.08, 0.32),
    ]
    for cx, cy, cz, rx, ry, rz in anvil_specs:
        _add_organic_cloud_puff(
            bm_cb,
            (cx, cy, cz),
            (rx, ry, rz),
            subdivisions=2,
            flatten_bottom_z=3.42,
            flatten_top_z=4.22,
            noise_amp=0.13,
            seed=seed_id,
            mat_index=0,
        )
        seed_id += 1

    cb_obj = _finalize_bmesh_object(
        "Bulut_Kumulonimbus", bm_cb, col, [mat_cloud_l, mat_storm_b], cast_shadow=False, vis_range=vis_s4
    )
    # Convective build-up from F181 to full mature anvil at F210..240 (1.0 at canonical F220)
    for f, sc_xy, sc_z in ((181, 0.84, 0.78), (205, 1.00, 0.99), (220, 1.02, 1.00), (240, 1.00, 0.99)):
        cb_obj.scale = (sc_xy, sc_xy, sc_z)
        cb_obj.keyframe_insert(data_path="scale", frame=f)
    _set_fcurve_interp(cb_obj.animation_data, interpolation="LINEAR", data_path_filter="scale")

    # 3. Intense Central Convective Rain Shaft (`Yagis_Yukselim_Perdesi`)
    bm_cr = bmesh.new()
    uv_cr = bm_cr.loops.layers.uv.new("UVMap")
    for _ in range(195):
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = math.sqrt(float(rng.uniform(0.0, 1.0))) * 2.25
        xr = rad * math.cos(ang)
        yr = rad * math.sin(ang) * 0.86
        z_ground = config.plain_terrain_height_at(xr, yr)
        # Subtle outward downdraft flare near ground
        flare = 1.08
        p_top = Vector((xr, yr, z_lcl_cb + 0.08))
        p_bot = Vector((xr * flare, yr * flare, z_ground + 0.03))
        _add_rain_streak(bm_cr, uv_cr, p_top, p_bot, half_width=float(rng.uniform(0.020, 0.032)), mat_index=0)

    rain_cb_obj = _finalize_bmesh_object(
        "Yagis_Yukselim_Perdesi", bm_cr, col, [mat_rain_h], cast_shadow=False, vis_range=vis_s4
    )

    # 4. Subtle Branched Golden Lightning Bolt Core (`Simsek_Cekirdegi`)
    bm_lt = bmesh.new()
    z_g0 = config.plain_terrain_height_at(0.45, -0.55)
    main_bolt = [
        Vector((0.15, -0.38, 2.15)),
        Vector((0.42, -0.45, 1.82)),
        Vector((0.12, -0.52, 1.54)),
        Vector((0.56, -0.50, 1.24)),
        Vector((0.28, -0.58, 0.94)),
        Vector((0.52, -0.56, z_g0 + 0.08)),
    ]
    fork_1 = [
        Vector((0.42, -0.45, 1.82)),
        Vector((0.88, -0.35, 1.52)),
        Vector((1.05, -0.42, 1.22)),
    ]
    fork_2 = [
        Vector((0.12, -0.52, 1.54)),
        Vector((-0.36, -0.62, 1.26)),
        Vector((-0.52, -0.55, 0.96)),
    ]

    def _add_bolt_chain(chain: Sequence[Vector], rad: float) -> None:
        for i in range(len(chain) - 1):
            p0, p1 = chain[i], chain[i + 1]
            seg = p1 - p0
            L = seg.length
            if L < 1e-4:
                continue
            mid = 0.5 * (p0 + p1)
            q = seg.normalized().to_track_quat("Z", "Y")
            r_top = rad * (1.0 - 0.12 * i)
            r_bot = rad * (0.86 - 0.10 * i)
            ret = bmesh.ops.create_cone(
                bm_lt,
                cap_ends=True,
                cap_tris=False,
                segments=6,
                radius1=max(0.012, r_bot),
                radius2=max(0.015, r_top),
                depth=L + 0.03,
                matrix=Matrix.Translation(mid) @ q.to_matrix().to_4x4(),
            )
            for f in {f for v in ret["verts"] for f in v.link_faces}:
                f.smooth = False
                f.material_index = 0

    _add_bolt_chain(main_bolt, 0.044)
    _add_bolt_chain(fork_1, 0.025)
    _add_bolt_chain(fork_2, 0.024)

    lightning_obj = _finalize_bmesh_object(
        "Simsek_Cekirdegi", bm_lt, col, [mat_lightning], cast_shadow=False, vis_range=vis_s4
    )
    # Crisp bright flashes including canonical F220 (subtle core between flashes)
    flash_schedule = (
        (181, 0.0),
        (196, 0.0),
        (199, 1.0),
        (204, 1.0),
        (206, 0.25),
        (215, 0.25),
        (218, 1.05),
        (223, 1.05),
        (226, 0.25),
        (234, 0.95),
        (238, 0.95),
        (240, 0.35),
    )
    for f, sc in flash_schedule:
        lightning_obj.scale = (sc, sc, sc)
        lightning_obj.keyframe_insert(data_path="scale", frame=f)
    _set_fcurve_interp(lightning_obj.animation_data, interpolation="LINEAR", data_path_filter="scale")

    return {
        "thermals": thermal_obj,
        "cb_cloud": cb_obj,
        "convective_rain": rain_cb_obj,
        "lightning": lightning_obj,
    }


# =============================================================================
# 6. SHARED 3D ATMOSPHERIC SENSOR PROBE (`Hava_Probu`, ALL 3 REGIMES)
# =============================================================================

def build_atmospheric_sensor_probe(col: bpy.types.Collection) -> bpy.types.Object:
    """Build `Hava_Probu`: sleek 3D atmospheric temperature/humidity sensor probe + ground reference mast."""
    mat_metal = _get_mat("probe_metal", config.hex_to_linear_rgba("#334155"), roughness=0.28)
    mat_glow = _get_mat(
        "probe_glow",
        config.hex_to_linear_rgba("#38BDF8"),
        roughness=0.14,
        emission_strength=2.2,
    )

    bm = bmesh.new()

    # Vertical telemetry laser/drop rod extending from local z = 0 (sensor center) down to local z = -0.82
    ret_rod = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=10,
        radius1=0.018,
        radius2=0.018,
        depth=0.86,
        matrix=Matrix.Translation((0.0, 0.0, -0.43)),
    )
    for f in {f for v in ret_rod["verts"] for f in v.link_faces}:
        f.smooth = True
        f.material_index = 0

    # Ground anchor base disc at local z = -0.80
    ret_base = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.12,
        radius2=0.09,
        depth=0.035,
        matrix=Matrix.Translation((0.0, 0.0, -0.78)),
    )
    for f in {f for v in ret_base["verts"] for f in v.link_faces}:
        f.smooth = True
        f.material_index = 1

    # Main cylindrical Stevenson-screen sensor housing around local z = 0
    ret_body = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.135,
        radius2=0.135,
        depth=0.28,
        matrix=Matrix.Translation((0.0, 0.0, 0.0)),
    )
    for f in {f for v in ret_body["verts"] for f in v.link_faces}:
        f.smooth = True
        f.material_index = 0

    # Louver radiation-shield rings + glowing telemetry collar
    for z_ring, r_ring, m_idx in ((-0.08, 0.175, 0), (0.00, 0.185, 1), (+0.08, 0.175, 0)):
        ret_r = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=18,
            radius1=r_ring,
            radius2=r_ring,
            depth=0.034,
            matrix=Matrix.Translation((0.0, 0.0, z_ring)),
        )
        for f in {f for v in ret_r["verts"] for f in v.link_faces}:
            f.smooth = True
            f.material_index = m_idx

    # Top glowing sensor beacon dome + miniature 3-arm anemometer
    ret_dome = bmesh.ops.create_icosphere(
        bm, subdivisions=2, radius=0.095, matrix=Matrix.Translation((0.0, 0.0, +0.18))
    )
    for f in {f for v in ret_dome["verts"] for f in v.link_faces}:
        f.smooth = True
        f.material_index = 1

    for k in range(3):
        ang = 2.0 * math.pi * (k / 3.0)
        cx, cy = 0.16 * math.cos(ang), 0.16 * math.sin(ang)
        _add_box_prism(bm, (0.5 * cx, 0.5 * cy, +0.26), (0.20, 0.02, 0.02), rot_z=ang, mat_index=0)
        ret_cup = bmesh.ops.create_icosphere(
            bm, subdivisions=1, radius=0.038, matrix=Matrix.Translation((cx, cy, +0.26))
        )
        for f in {f for v in ret_cup["verts"] for f in v.link_faces}:
            f.smooth = True
            f.material_index = 0

    probe_obj = _finalize_bmesh_object(
        "Hava_Probu", bm, col, [mat_metal, mat_glow], cast_shadow=True, vis_range=None
    )

    # Keyframe probe at scientifically meaningful reading stations across all 4 stages!
    # S1 (F1–52): Windward slope condensation zone (-2.55, -2.35)
    # S2 (F72–120, canonical F85): Warm leeward Föhn corridor (+5.35, -0.35) — 1:1 aligned with S2_Hava_Probu label!
    # S3 (F121–180, canonical F150): Active frontal zone (+1.10, -2.65)
    # S4 (F181–240, canonical F220): Convective thermal rim (+3.15, -2.45)
    z_s1 = config.oro_terrain_height_at(-2.55, -2.35) + 0.78
    z_mid = config.oro_terrain_height_at(+0.20, -1.20) + 0.85
    z_s2 = config.oro_terrain_height_at(+5.35, -0.35) + 0.78
    z_s3 = config.plain_terrain_height_at(+1.10, -2.65) + 0.78
    z_s4 = config.plain_terrain_height_at(+3.15, -2.45) + 0.78

    keyframes_loc = (
        (1, (-2.55, -2.35, z_s1)),
        (50, (-2.55, -2.35, z_s1)),
        (62, (+0.20, -1.20, z_mid)),
        (74, (+5.35, -0.35, z_s2)),
        (120, (+5.35, -0.35, z_s2)),
        (121, (+1.10, -2.65, z_s3)),
        (180, (+1.10, -2.65, z_s3)),
        (181, (+3.15, -2.45, z_s4)),
        (240, (+3.15, -2.45, z_s4)),
    )
    for f, loc in keyframes_loc:
        probe_obj.location = loc
        probe_obj.keyframe_insert(data_path="location", frame=f)

    # Set LINEAR across smooth glide F1..120, CONSTANT jump at regime switches F120->121 and F180->181!
    for fc in _get_fcurves_safe(probe_obj.animation_data):
        for kp in fc.keyframe_points:
            frame_i = int(round(kp.co.x))
            kp.interpolation = "CONSTANT" if frame_i in (120, 180) else "LINEAR"
        fc.update()

    return probe_obj


# =============================================================================
# 7. PUBLIC ENTRY POINT
# =============================================================================

def build_weather_systems(collection: Optional[bpy.types.Collection] = None) -> Dict[str, Any]:
    """Idempotently build all 3-regime 3D meteorological systems inside `COL_Weather`."""
    t0 = time.perf_counter()
    col = collection or _get_or_create_collection(COL_WEATHER_NAME)
    _clear_collection(col)

    # Regime 1 (F1–120): Orographic & Föhn
    sea_obj = build_coastal_sea_block(col)
    settlements = build_orographic_settlements_and_biomes(col)
    snow_layer = build_leeward_snow_melt_layer(col)
    oro_cloud = build_orographic_cloud_deck(col)
    oro_rain, oro_snow = build_orographic_precipitation_curtains(col)
    oro_up, oro_fohn = build_orographic_streamlines(col)

    # Regime 2 & 3 shared steppe village + Regime 2 Frontal (F121–180)
    plain_town = build_plain_rural_settlement(col)
    frontal_objs = build_frontal_weather_system(col)

    # Regime 3 Convective "Kırkikindi" (F181–240)
    conv_objs = build_convective_weather_system(col)

    # Shared 3D Atmospheric Sensor Probe (F1–240)
    probe_obj = build_atmospheric_sensor_probe(col)

    dt = time.perf_counter() - t0
    print(
        f"[weather_systems] Built {len(col.objects)} objects in {col.name} in {dt:.2f}s: "
        f"{sea_obj.name}, {snow_layer.name}, {oro_cloud.name}, {frontal_objs['cold_wedge'].name}, "
        f"{conv_objs['cb_cloud'].name}, {probe_obj.name}"
    )
    return {
        "collection": col.name,
        "sea": sea_obj,
        "settlements": settlements,
        "plain_town": plain_town,
        "snow_layer": snow_layer,
        "orographic_cloud": oro_cloud,
        "orographic_rain": oro_rain,
        "orographic_snow": oro_snow,
        "flow_humid": oro_up,
        "flow_fohn": oro_fohn,
        "frontal": frontal_objs,
        "convective": conv_objs,
        "probe": probe_obj,
    }


# Aliases expected by main.py
build_all_weather = build_weather_systems
create_weather_systems = build_weather_systems
