"""
materials.py — Blender 5.3.1 Dual-Mode Photorealistic PBR & Animated Shaders
for MAVI_VATAN_SU_YONETIMI_SIMULASYONU (11. Sınıf · 3. Ünite · COĞ.11.3.2).

Builds all 70 canonical materials in `config.MAT_NAMES` plus compatibility aliases:
- Mode 1 (Mavi Vatan, F1–120):
  - `Mat_MV_Terrain`: Mediterranean pine/maquis hills, pale Taurus limestone coastal cliffs,
    sunlit carbonate continental shelf, craggy submarine canyon slope, and deep abyssal silt.
  - `Mat_MV_Walls`: Stratified marine sediment over dark oceanic/continental basement crust.
  - `Mat_Ocean_Surface`, `Mat_Ocean_Water`, `Mat_Ocean_Cutaway`: Crystal-clear translucent
    depth-absorbing ocean column with animated waves and `LightPath.IsShadowRay -> Transparent`
    so submarine bathymetry and glowing amber shelf contours stay razor-clear.
  - Distinct translucent maritime jurisdiction zones & curtains (`İç Sular`, `Esas Hat`,
    `Kara Suları`, `Hava Sahası`, `Bitişik Bölge`, `Kıta Sahanlığı`, `MEB`), plus vessels,
    offshore wind turbines, port, and lighthouse.
- Mode 2 (Sınıraşan Sular & KKTC, F121–240):
  - `Mat_Havza_Terrain`: Snow-capped headwaters, craggy canyon granite, southern Mediterranean
    coastal bay + KKTC peninsula, PLUS animated irrigation plain & downstream wetland smoothly
    shifting from S3 drought-stress (F150) to S4 lush drip-irrigated balance (F220)!
  - `Mat_Havza_Walls`, concrete dam/HES, animated downstream `Mat_River_Water`, border line,
    and glowing cyan suspended `Mat_KKTC_Pipeline` / `Mat_KKTC_Flow`.
- Self-lit high-contrast `Mat_Panel_*` (Batimetri & Havza 3D profile panels) and `Mat_Label_*`.
"""

from __future__ import annotations

from typing import Callable, Dict, Iterable, Optional, Tuple

import bpy

import config


# Canonical material map (aligned 1:1 with config.MAT_NAMES) + @maritime aliases
MATERIAL_NAMES: Dict[str, str] = dict(config.MAT_NAMES)
MATERIAL_ALIASES: Dict[str, str] = {
    "Mat_Zone_BitisikBolge": MATERIAL_NAMES["zone_bitisik"],
    "Mat_Wind_Turbine_White": MATERIAL_NAMES["wind_turbine"],
    "Mat_Ship_Hull_Navy": MATERIAL_NAMES["vessel_hull"],
    "Mat_Ship_Hull_Red": MATERIAL_NAMES["vessel_accent"],
    "Mat_Pipeline_Steel": MATERIAL_NAMES["kktc_pipeline"],
    "Mat_Flow_Marker_Cyan": MATERIAL_NAMES["kktc_flow"],
}


# =============================================================================
# BLENDER 5.3.1 SAFE NODE, BLENDING & SLOTTED-ACTION ANIMATION HELPERS
# =============================================================================

def _linear_rgba(hex_or_key: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    hx = config.COLORS_HEX[hex_or_key] if hex_or_key in config.COLORS_HEX else hex_or_key
    return config.hex_to_linear_rgba(hx, alpha=alpha)


def _get_fcurves(anim_data) -> list:
    if anim_data is None or anim_data.action is None:
        return []
    try:
        from bpy_extras import anim_utils

        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None:
            return list(cb.fcurves)
    except Exception:
        pass
    return list(getattr(anim_data.action, "fcurves", []))


def _set_all_fcurves_linear(anim_data) -> None:
    for fc in _get_fcurves(anim_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()


def _set_input(node, names: str | Iterable[str], value) -> bool:
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.inputs.get(nm)
        if sock is not None:
            sock.default_value = value
            return True
    return False


def _get_input(node, names: str | Iterable[str]):
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.inputs.get(nm)
        if sock is not None:
            return sock
    return None


def _get_output(node, names: str | Iterable[str]):
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.outputs.get(nm)
        if sock is not None:
            return sock
    return node.outputs[0] if len(node.outputs) > 0 else None


def _ensure_clean_material(
    name: str,
    blended_alpha: bool = False,
    shadow_transparent: bool = False,
) -> Tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.Node, bpy.types.Node]:
    """Create or reset a Blender 5.3.1 material cleanly without deprecated `use_nodes` writes."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)

    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True

    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if blended_alpha else "DITHERED"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False

    nt = mat.node_tree
    if nt.animation_data is not None:
        nt.animation_data_clear()

    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1280, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (680, 40)

    if shadow_transparent:
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (680, -280)
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        trans.location = (680, -140)
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        mix_sh.location = (1020, 0)
        nt.links.new(_get_output(lp, "Is Shadow Ray"), mix_sh.inputs[0])
        nt.links.new(_get_output(bsdf, "BSDF"), mix_sh.inputs[1])
        nt.links.new(_get_output(trans, "BSDF"), mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs[0], _get_input(out, "Surface"))
    else:
        nt.links.new(_get_output(bsdf, "BSDF"), _get_input(out, "Surface"))

    return mat, nt, bsdf, out


def _mix_rgba(
    nt: bpy.types.NodeTree,
    fac,
    col_a,
    col_b,
    loc: Tuple[float, float] = (0, 0),
    blend_type: str = "MIX",
    clamp_factor: bool = True,
):
    node = nt.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    node.clamp_factor = clamp_factor
    node.location = loc

    rgba_ins = [s for s in node.inputs if s.type == "RGBA"]
    rgba_outs = [s for s in node.outputs if s.type == "RGBA"]
    fac_in = node.inputs[0]
    in_a = rgba_ins[0] if len(rgba_ins) >= 2 else node.inputs[6]
    in_b = rgba_ins[1] if len(rgba_ins) >= 2 else node.inputs[7]
    out_res = rgba_outs[0] if rgba_outs else node.outputs[2]

    if isinstance(fac, bpy.types.NodeSocket):
        nt.links.new(fac, fac_in)
    else:
        fac_in.default_value = float(fac)
    if isinstance(col_a, bpy.types.NodeSocket):
        nt.links.new(col_a, in_a)
    else:
        in_a.default_value = col_a
    if isinstance(col_b, bpy.types.NodeSocket):
        nt.links.new(col_b, in_b)
    else:
        in_b.default_value = col_b
    return node, out_res


def _mix_float(
    nt: bpy.types.NodeTree,
    fac,
    val_a,
    val_b,
    loc: Tuple[float, float] = (0, 0),
    clamp_factor: bool = True,
):
    node = nt.nodes.new("ShaderNodeMix")
    node.data_type = "FLOAT"
    node.clamp_factor = clamp_factor
    node.location = loc

    float_ins = [s for s in node.inputs if s.type == "VALUE"]
    float_outs = [s for s in node.outputs if s.type == "VALUE"]
    fac_in = float_ins[0] if len(float_ins) >= 3 else node.inputs[0]
    in_a = float_ins[1] if len(float_ins) >= 3 else node.inputs[2]
    in_b = float_ins[2] if len(float_ins) >= 3 else node.inputs[3]
    out_res = float_outs[0] if float_outs else node.outputs[0]

    if isinstance(fac, bpy.types.NodeSocket):
        nt.links.new(fac, fac_in)
    else:
        fac_in.default_value = float(fac)
    if isinstance(val_a, bpy.types.NodeSocket):
        nt.links.new(val_a, in_a)
    else:
        in_a.default_value = float(val_a)
    if isinstance(val_b, bpy.types.NodeSocket):
        nt.links.new(val_b, in_b)
    else:
        in_b.default_value = float(val_b)
    return node, out_res


def _map_range(
    nt: bpy.types.NodeTree,
    val_sock,
    from_min: float,
    from_max: float,
    to_min: float = 0.0,
    to_max: float = 1.0,
    clamp: bool = True,
    interp: str = "SMOOTHSTEP",
    loc: Tuple[float, float] = (0, 0),
):
    """Ascending ShaderNodeMapRange (strictly from_min < from_max for EEVEE SMOOTHSTEP)."""
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = clamp
    mr.interpolation_type = interp
    mr.location = loc
    nt.links.new(val_sock, mr.inputs[0])
    mr.inputs[1].default_value = float(from_min)
    mr.inputs[2].default_value = float(from_max)
    mr.inputs[3].default_value = float(to_min)
    mr.inputs[4].default_value = float(to_max)
    return mr.outputs[0]


def _math(
    nt: bpy.types.NodeTree,
    op: str,
    a,
    b=None,
    clamp: bool = False,
    loc: Tuple[float, float] = (0, 0),
):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    m.location = loc
    if isinstance(a, bpy.types.NodeSocket):
        nt.links.new(a, m.inputs[0])
    else:
        m.inputs[0].default_value = float(a)
    if b is not None:
        if isinstance(b, bpy.types.NodeSocket):
            nt.links.new(b, m.inputs[1])
        else:
            m.inputs[1].default_value = float(b)
    return m.outputs[0]


def _make_simple_pbr(
    name: str,
    base_color_key: str,
    roughness: float = 0.78,
    specular: float = 0.24,
    metallic: float = 0.0,
    emission_color_key: Optional[str] = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    blended_alpha: bool = False,
    shadow_transparent: bool = False,
) -> bpy.types.Material:
    mat, _, bsdf, _ = _ensure_clean_material(
        name,
        blended_alpha=blended_alpha,
        shadow_transparent=shadow_transparent,
    )
    _set_input(bsdf, "Base Color", _linear_rgba(base_color_key))
    _set_input(bsdf, "Roughness", float(roughness))
    _set_input(bsdf, ("Specular IOR Level", "Specular"), float(specular))
    _set_input(bsdf, "Metallic", float(metallic))
    if alpha < 1.0:
        _set_input(bsdf, "Alpha", float(alpha))
    if emission_strength > 0.0:
        _set_input(bsdf, ("Emission Color", "Emission"), _linear_rgba(emission_color_key or base_color_key))
        _set_input(bsdf, "Emission Strength", float(emission_strength))
    return mat


def _make_textured_pbr(
    name: str,
    col_dark_hex: str,
    col_light_hex: str,
    noise_scale: float = 18.0,
    roughness: float = 0.80,
    metallic: float = 0.0,
    bump_strength: float = 0.08,
) -> bpy.types.Material:
    mat, nt, bsdf, _ = _ensure_clean_material(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-860, 100)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.location = (-600, 140)
    nt.links.new(_get_output(tc, "Object"), n.inputs[0])
    _set_input(n, "Scale", noise_scale)
    _set_input(n, "Detail", 5.0)
    _set_input(n, "Roughness", 0.62)
    nf = _get_output(n, ("Fac", "Factor"))

    _, col = _mix_rgba(nt, nf, _linear_rgba(col_dark_hex), _linear_rgba(col_light_hex), loc=(-260, 160))
    nt.links.new(col, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.25 if metallic == 0.0 else 0.55)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (220, -140)
    _set_input(bump, "Strength", bump_strength)
    _set_input(bump, "Distance", 0.012)
    nt.links.new(nf, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))
    return mat


def _make_translucent_zone_mat(
    name: str,
    color_hex: str,
    alpha: float,
    emission_strength: float = 0.35,
    fresnel_edge_boost: float = 0.35,
) -> bpy.types.Material:
    """Crisp shadow-transparent translucent maritime zone / boundary curtain material."""
    mat, nt, bsdf, _ = _ensure_clean_material(name, blended_alpha=True, shadow_transparent=True)

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-620, -120)
    _set_input(lw, "Blend", 0.28)
    edge = _map_range(nt, _get_output(lw, "Facing"), 0.0, 1.0, 1.0 - fresnel_edge_boost, 1.0, clamp=True, loc=(-360, -120))

    col_lin = _linear_rgba(color_hex)
    _set_input(bsdf, "Base Color", col_lin)
    _set_input(bsdf, ("Emission Color", "Emission"), col_lin)
    _set_input(bsdf, "Emission Strength", float(emission_strength))
    _set_input(bsdf, "Roughness", 0.22)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.30)

    a_sock = _math(nt, "MULTIPLY", edge, float(alpha), clamp=True, loc=(40, -120))
    nt.links.new(a_sock, _get_input(bsdf, "Alpha"))
    return mat


# =============================================================================
# 1. MODE 1 — MAVI VATAN COASTAL & SUBMARINE BATHYMETRY TERRAIN + WALLS
# =============================================================================

def build_mat_mv_terrain() -> bpy.types.Material:
    """Build photorealistic Mediterranean coastal + submarine bathymetry terrain (`Mat_MV_Terrain`).

    Consumes point attributes from `terrain_dual.py`:
      - `mv_masks` (FLOAT_COLOR): R=land, G=cliff_rock, B=shelf, A=slope
      - `mv_aux`   (FLOAT_VECTOR): X=abyss, Y=ic_sular, Z=depth_norm
    """
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["mv_terrain"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-2100, 260)
    obj_vec = _get_output(tc, "Object")

    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-1860, 480)
    nt.links.new(obj_vec, sep_pos.inputs[0])
    pos_z = _get_output(sep_pos, "Z")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-2100, -140)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-1860, -140)
    nt.links.new(_get_output(geom, "Normal"), sep_n.inputs[0])
    norm_z = _get_output(sep_n, "Z")

    attr_m = nt.nodes.new("ShaderNodeAttribute")
    attr_m.attribute_name = "mv_masks"
    attr_m.location = (-2100, -440)
    sep_col = nt.nodes.new("ShaderNodeSeparateColor")
    sep_col.mode = "RGB"
    sep_col.location = (-1860, -440)
    nt.links.new(_get_output(attr_m, "Color"), sep_col.inputs[0])
    raw_land = _get_output(sep_col, "Red")
    raw_cliff = _get_output(sep_col, "Green")
    raw_shelf = _get_output(sep_col, "Blue")
    raw_slope = _get_output(attr_m, "Alpha")

    attr_aux = nt.nodes.new("ShaderNodeAttribute")
    attr_aux.attribute_name = "mv_aux"
    attr_aux.location = (-2100, -720)
    sep_aux = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_aux.location = (-1860, -720)
    nt.links.new(_get_output(attr_aux, ("Vector", "Color")), sep_aux.inputs[0])
    raw_abyss = _get_output(sep_aux, "X")
    raw_depth = _get_output(sep_aux, "Z")

    # Procedural multi-scale rock/sand/foliage noise (zero artificial wave stripes!)
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.location = (-1620, 720)
    nt.links.new(obj_vec, n_macro.inputs[0])
    _set_input(n_macro, "Scale", 0.55)
    _set_input(n_macro, "Detail", 6.0)
    _set_input(n_macro, "Roughness", 0.62)
    macro_f = _get_output(n_macro, ("Fac", "Factor"))

    n_med = nt.nodes.new("ShaderNodeTexNoise")
    n_med.location = (-1620, 440)
    nt.links.new(obj_vec, n_med.inputs[0])
    _set_input(n_med, "Scale", 3.8)
    _set_input(n_med, "Detail", 7.0)
    _set_input(n_med, "Roughness", 0.68)
    med_f = _get_output(n_med, ("Fac", "Factor"))

    n_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_fine.location = (-1620, 160)
    nt.links.new(obj_vec, n_fine.inputs[0])
    _set_input(n_fine, "Scale", 18.0)
    _set_input(n_fine, "Detail", 6.0)
    _set_input(n_fine, "Roughness", 0.64)
    fine_f = _get_output(n_fine, ("Fac", "Factor"))

    n_crag = nt.nodes.new("ShaderNodeTexNoise")
    n_crag.location = (-1620, -1040)
    nt.links.new(obj_vec, n_crag.inputs[0])
    _set_input(n_crag, "Scale", 5.4)
    _set_input(n_crag, "Detail", 8.0)
    _set_input(n_crag, "Roughness", 0.72)
    _set_input(n_crag, "Distortion", 1.3)
    crag_f = _get_output(n_crag, ("Fac", "Factor"))

    vor_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock.feature = "F1"
    vor_rock.location = (-1620, -1300)
    nt.links.new(obj_vec, vor_rock.inputs[0])
    _set_input(vor_rock, "Scale", 16.0)
    _set_input(vor_rock, "Randomness", 0.92)
    vor_r = _get_output(vor_rock, "Distance")

    vor_sand = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_sand.feature = "F1"
    vor_sand.location = (-1620, -1520)
    nt.links.new(obj_vec, vor_sand.inputs[0])
    _set_input(vor_sand, "Scale", 52.0)
    _set_input(vor_sand, "Randomness", 0.95)
    vor_s = _get_output(vor_sand, "Distance")

    # --- SUBMARINE BATHYMETRY STACK (Abyss -> Canyon Slope -> Sunlit Shelf -> Coastal Beach) ---
    _, abyss_t = _mix_float(nt, 0.45, macro_f, fine_f, loc=(-1260, -860))
    _, col_abyss = _mix_rgba(
        nt,
        abyss_t,
        _linear_rgba("#223040"),   # deep abyssal silt
        _linear_rgba("#38495C"),   # lighter abyssal ooze undulations
        loc=(-980, -860),
    )

    _, slope_tex = _mix_float(nt, 0.50, crag_f, vor_r, loc=(-1260, -1120))
    _, col_sub_slope = _mix_rgba(
        nt,
        slope_tex,
        _linear_rgba("#48525C"),   # steep submarine canyon rock
        _linear_rgba("#767E86"),   # pale turbidite slope sediment
        loc=(-980, -1120),
    )

    _, shelf_tex = _mix_float(nt, 0.48, med_f, vor_s, loc=(-1260, -600))
    _, col_shelf = _mix_rgba(
        nt,
        shelf_tex,
        _linear_rgba("#B4A47D"),   # warm Mediterranean shelf sand/limestone
        _linear_rgba("#DCCAA0"),   # sunlit shallow shoal sand
        loc=(-980, -600),
    )

    slope_fac = _map_range(nt, raw_slope, 0.08, 0.78, 0.0, 1.0, clamp=True, loc=(-1260, -340))
    shelf_fac = _map_range(nt, raw_shelf, 0.08, 0.76, 0.0, 1.0, clamp=True, loc=(-1260, -480))
    abyss_fac = _map_range(nt, raw_abyss, 0.08, 0.78, 0.0, 1.0, clamp=True, loc=(-1260, -720))

    _, col_sea_1 = _mix_rgba(nt, slope_fac, col_shelf, col_sub_slope, loc=(-660, -660))
    _, col_seabed = _mix_rgba(nt, abyss_fac, col_sea_1, col_abyss, loc=(-420, -660))

    # --- MEDITERRANEAN COASTAL LAND STACK (Beach -> Pine/Maquis -> Taurus Limestone Cliffs) ---
    _, veg_t = _mix_float(nt, 0.48, macro_f, med_f, loc=(-1260, 560))
    veg_s = _map_range(nt, veg_t, 0.24, 0.76, 0.0, 1.0, loc=(-1060, 560))
    _, col_med_veg = _mix_rgba(
        nt,
        veg_s,
        _linear_rgba("#34502F"),   # dark Mediterranean pine forest
        _linear_rgba("#6E804B"),   # warm sunlit olive/maquis scrub
        loc=(-820, 560),
    )

    # Warm sandy shoreline ribbon right around Z in [0.00, 0.14]
    shore_hi = _map_range(nt, pos_z, 0.04, 0.22, 0.0, 1.0, clamp=True, loc=(-1060, 320))
    shore_fac = _math(nt, "SUBTRACT", 1.0, shore_hi, clamp=True, loc=(-860, 320))
    _, col_land_veg = _mix_rgba(nt, shore_fac, col_med_veg, _linear_rgba("#D8C49A"), loc=(-580, 460))

    # Pale Taurus Mediterranean limestone coastal cliffs (cliff_rock + steep Normal.Z)
    cliff_jit = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", crag_f, 0.5, loc=(-1300, -140)), 0.12, loc=(-1100, -140))
    nz_mod = _math(nt, "ADD", norm_z, cliff_jit, loc=(-920, -140))
    not_cliff = _map_range(nt, nz_mod, 0.64, 0.82, 0.0, 1.0, clamp=True, loc=(-720, -140))
    cliff_norm = _math(nt, "SUBTRACT", 1.0, not_cliff, clamp=True, loc=(-520, -140))
    cliff_dem = _map_range(nt, raw_cliff, 0.35, 0.78, 0.0, 0.90, clamp=True, loc=(-720, -280))
    cliff_fac = _math(nt, "MAXIMUM", cliff_norm, cliff_dem, clamp=True, loc=(-320, -140))

    _, lime_t = _mix_float(nt, 0.54, crag_f, vor_r, loc=(-820, 120))
    _, col_limestone = _mix_rgba(
        nt,
        lime_t,
        _linear_rgba("#7D7468"),   # shaded karst limestone crevices
        _linear_rgba("#C5B8A2"),   # pale sunlit Taurus limestone cliff
        loc=(-540, 120),
    )
    _, col_land = _mix_rgba(nt, cliff_fac, col_land_veg, col_limestone, loc=(-180, 320))

    # Blend submarine seabed <-> coastal Anatolian/Island land cleanly across coastline
    land_fac = _map_range(nt, raw_land, 0.15, 0.82, 0.0, 1.0, clamp=True, loc=(-360, 40))
    _, col_final = _mix_rgba(nt, land_fac, col_seabed, col_land, loc=(240, 200))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # Calibrated roughness (rock cliffs matte 0.88, shelf sand 0.74, coastal hills 0.80)
    rock_total = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", cliff_fac, land_fac, loc=(-80, -300)), slope_fac, clamp=True, loc=(120, -300))
    _, r_base = _mix_float(nt, land_fac, 0.76, 0.80, loc=(120, -140))
    _, r_final = _mix_float(nt, rock_total, r_base, 0.88, loc=(340, -140))
    nt.links.new(r_final, _get_input(bsdf, "Roughness"))
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.22)
    _set_input(bsdf, "Metallic", 0.0)

    # Multi-scale geological micro-bump (stronger on limestone cliffs & submarine canyon slopes!)
    _, soft_h = _mix_float(nt, 0.48, fine_f, vor_s, loc=(-40, -1000))
    _, rock_h = _mix_float(nt, 0.52, crag_f, vor_r, loc=(-40, -1160))
    _, bump_h = _mix_float(nt, rock_total, soft_h, rock_h, loc=(200, -1040))
    _, b_str = _mix_float(nt, rock_total, 0.12, 0.25, loc=(200, -1200))

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (440, -600)
    nt.links.new(b_str, _get_input(bump, "Strength"))
    _set_input(bump, "Distance", 0.028)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


def _build_stratified_cutaway_walls(
    name: str,
    crust_dark: str,
    crust_light: str,
    sed_dark: str,
    sed_light: str,
) -> bpy.types.Material:
    """Stratigraphic cutaway wall shader separating marine/alluvial sediment above `z_bedrock` from crust."""
    mat, nt, bsdf, _ = _ensure_clean_material(name)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1450, 200)
    obj_vec = _get_output(tc, "Object")

    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-1220, 320)
    nt.links.new(obj_vec, sep_xyz.inputs[0])
    pos_z = _get_output(sep_xyz, "Z")

    attr_bed = nt.nodes.new("ShaderNodeAttribute")
    attr_bed.attribute_name = "z_bedrock"
    attr_bed.location = (-1450, -140)
    z_bed = _get_output(attr_bed, ("Factor", "Fac"))

    dz = _math(nt, "SUBTRACT", pos_z, z_bed, loc=(-960, 140))
    sed_fac = _map_range(nt, dz, 0.045, 0.095, 0.0, 1.0, clamp=True, loc=(-700, 140))

    # Crisp dark unconformity seam along dz ~ 0.065
    seam_d = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", dz, 0.065, loc=(-700, -60)), loc=(-520, -60))
    seam_out = _map_range(nt, seam_d, 0.0, 0.036, 0.0, 1.0, clamp=True, loc=(-340, -60))
    seam_fac = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, seam_out, clamp=True, loc=(-160, -60)), 0.32, loc=(0, -60))

    wave_bed = nt.nodes.new("ShaderNodeTexWave")
    wave_bed.wave_type = "BANDS"
    wave_bed.bands_direction = "Z"
    wave_bed.location = (-1160, -380)
    nt.links.new(obj_vec, wave_bed.inputs[0])
    _set_input(wave_bed, "Scale", 1.7)
    _set_input(wave_bed, "Distortion", 1.25)
    _set_input(wave_bed, "Detail", 3.0)
    bed_f = _get_output(wave_bed, ("Fac", "Factor"))

    wave_sed = nt.nodes.new("ShaderNodeTexWave")
    wave_sed.wave_type = "BANDS"
    wave_sed.bands_direction = "Z"
    wave_sed.location = (-1160, 500)
    nt.links.new(obj_vec, wave_sed.inputs[0])
    _set_input(wave_sed, "Scale", 6.8)
    _set_input(wave_sed, "Distortion", 1.4)
    _set_input(wave_sed, "Detail", 2.5)
    sed_f = _get_output(wave_sed, ("Fac", "Factor"))

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.location = (-1160, -660)
    nt.links.new(obj_vec, vor.inputs[0])
    _set_input(vor, "Scale", 24.0)
    grain = _get_output(vor, "Distance")

    _, crust_t = _mix_float(nt, 0.30, bed_f, grain, loc=(-860, -440))
    _, col_crust = _mix_rgba(nt, crust_t, _linear_rgba(crust_dark), _linear_rgba(crust_light), loc=(-580, -440))
    _, sed_t = _mix_float(nt, 0.32, sed_f, grain, loc=(-860, 480))
    _, col_sed = _mix_rgba(nt, sed_t, _linear_rgba(sed_dark), _linear_rgba(sed_light), loc=(-580, 480))

    _, col_strat = _mix_rgba(nt, sed_fac, col_crust, col_sed, loc=(-140, 200))
    _, col_final = _mix_rgba(nt, seam_fac, col_strat, _linear_rgba("#1E2228"), loc=(180, 200))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.86)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.16)

    _, bump_h = _mix_float(nt, sed_fac, crust_t, sed_t, loc=(140, -300))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (400, -300)
    _set_input(bump, "Strength", 0.12)
    _set_input(bump, "Distance", 0.016)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))
    return mat


# =============================================================================
# 2. MODE 1 — CRYSTAL-CLEAR TRANSLUCENT OCEAN SURFACE & CUTAWAY VOLUME
# =============================================================================

def _build_ocean_surface_mat(name: str) -> bpy.types.Material:
    """Crystal-clear Fresnel Mediterranean sea surface with animated wave bump & zero black shadow."""
    mat, nt, bsdf, _ = _ensure_clean_material(name, blended_alpha=True, shadow_transparent=True)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1600, 180)
    obj_vec = _get_output(tc, "Object")

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-1360, 420)
    nt.links.new(obj_vec, sep.inputs[0])
    pos_x = _get_output(sep, "X")

    # Seaward depth color gradient: turquoise coastal shelf (-6..+2) -> deep sapphire (+2..+12)
    t_mid = _map_range(nt, pos_x, -5.6, 2.2, 0.0, 1.0, clamp=True, loc=(-1100, 480))
    t_deep = _map_range(nt, pos_x, 2.2, 10.5, 0.0, 1.0, clamp=True, loc=(-1100, 300))
    _, c1 = _mix_rgba(nt, t_mid, _linear_rgba("ocean_shallow"), _linear_rgba("ocean_mid"), loc=(-780, 440))
    _, col_water_base = _mix_rgba(nt, t_deep, c1, _linear_rgba("ocean_abyss"), loc=(-520, 400))

    # Fresnel grazing sky sheen
    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.location = (-540, 620)
    _set_input(fres, "IOR", 1.333)
    fres_f = _map_range(nt, _get_output(fres, ("Fac", "Factor")), 0.02, 0.72, 0.0, 0.55, clamp=True, loc=(-280, 620))
    _, col_final = _mix_rgba(nt, fres_f, col_water_base, _linear_rgba("#9ED8EA"), loc=(180, 320))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # Animated subtle rolling Mediterranean waves (LINEAR F1..240)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.location = (-1320, -160)
    nt.links.new(obj_vec, mp.inputs[0])
    mp.inputs["Scale"].default_value = (1.1, 1.4, 1.0)
    loc_in = mp.inputs["Location"]
    loc_in.default_value = (0.0, 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_in.default_value = (-6.0, 2.4, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_END)
    _set_all_fcurves_linear(nt.animation_data)

    n_wave = nt.nodes.new("ShaderNodeTexNoise")
    n_wave.location = (-1020, -160)
    nt.links.new(mp.outputs[0], n_wave.inputs[0])
    _set_input(n_wave, "Scale", 1.8)
    _set_input(n_wave, "Detail", 5.0)
    _set_input(n_wave, "Roughness", 0.52)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (320, -200)
    _set_input(bump, "Strength", 0.14)
    _set_input(bump, "Distance", 0.022)
    nt.links.new(_get_output(n_wave, ("Fac", "Factor")), _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    # Crystal-clear translucency: ~0.34 shallow (revealing sunlit shelf & pipeline!) -> ~0.52 deep ocean
    _, alpha_depth = _mix_float(nt, t_deep, 0.34, 0.52, loc=(-240, -40))
    alpha_fres = _math(nt, "ADD", alpha_depth, _math(nt, "MULTIPLY", fres_f, 0.20, loc=(-40, 20)), clamp=True, loc=(220, 20))
    nt.links.new(alpha_fres, _get_input(bsdf, "Alpha"))

    _set_input(bsdf, "Roughness", 0.06)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.72)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Coat Weight", 0.55)
    _set_input(bsdf, "Coat Roughness", 0.03)
    return mat


def build_mat_ocean_cutaway() -> bpy.types.Material:
    """Clean vertical depth-gradient glass ocean tank side walls (`Mat_Ocean_Cutaway`)."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["ocean_cutaway"], blended_alpha=True, shadow_transparent=True)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1180, 200)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-940, 200)
    nt.links.new(_get_output(tc, "Object"), sep.inputs[0])
    pos_z = _get_output(sep, "Z")

    # Map Z from -1.95 (deep navy) -> 0.0 (bright turquoise surface)
    shallow_t = _map_range(nt, pos_z, -1.90, -0.05, 0.0, 1.0, clamp=True, loc=(-660, 200))
    _, col_depth = _mix_rgba(nt, shallow_t, _linear_rgba("ocean_abyss"), _linear_rgba("ocean_shallow"), loc=(-320, 200))
    nt.links.new(col_depth, _get_input(bsdf, "Base Color"))
    nt.links.new(col_depth, _get_input(bsdf, ("Emission Color", "Emission")))
    _set_input(bsdf, "Emission Strength", 0.24)
    _set_input(bsdf, "Roughness", 0.14)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.55)
    _set_input(bsdf, "Alpha", 0.42)
    return mat


# =============================================================================
# 3. MODE 2 — TRANSBOUNDARY WATERSHED TERRAIN (ANIMATED S3 CRISIS -> S4 DRIP!)
# =============================================================================

def build_mat_havza_terrain() -> bpy.types.Material:
    """Build photorealistic Mode 2 watershed terrain (`Mat_Havza_Terrain`) with S3->S4 animation.

    Consumes point attributes from `terrain_dual.py`:
      - `havza_masks` (FLOAT_COLOR): R=snow, G=rock, B=plain, A=wetland
      - `havza_aux`   (FLOAT_VECTOR): X=sea_bay, Y=kktc_land, Z=river_channel
    Animates `plain` (drought ochre S3 -> lush drip-irrigated green S4) and `wetland`
    (parched dry marsh S3 -> vibrant blue-green thriving wetland S4) natively across F121–240!
    """
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["havza_terrain"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-2150, 260)
    obj_vec = _get_output(tc, "Object")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-2150, -140)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-1900, -140)
    nt.links.new(_get_output(geom, "Normal"), sep_n.inputs[0])
    norm_z = _get_output(sep_n, "Z")

    attr_m = nt.nodes.new("ShaderNodeAttribute")
    attr_m.attribute_name = "havza_masks"
    attr_m.location = (-2150, -440)
    sep_col = nt.nodes.new("ShaderNodeSeparateColor")
    sep_col.mode = "RGB"
    sep_col.location = (-1900, -440)
    nt.links.new(_get_output(attr_m, "Color"), sep_col.inputs[0])
    raw_snow = _get_output(sep_col, "Red")
    raw_rock = _get_output(sep_col, "Green")
    raw_plain = _get_output(sep_col, "Blue")
    raw_wetland = _get_output(attr_m, "Alpha")

    attr_aux = nt.nodes.new("ShaderNodeAttribute")
    attr_aux.attribute_name = "havza_aux"
    attr_aux.location = (-2150, -720)
    sep_aux = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_aux.location = (-1900, -720)
    nt.links.new(_get_output(attr_aux, ("Vector", "Color")), sep_aux.inputs[0])
    raw_sea_bay = _get_output(sep_aux, "X")
    raw_kktc = _get_output(sep_aux, "Y")
    raw_river_ch = _get_output(sep_aux, "Z")

    # Keyframed S3 Crisis (0.0, F121..168) -> S4 Sustainable Drip (1.0, F193..240)
    v_sust = nt.nodes.new("ShaderNodeValue")
    v_sust.name = "havza_sustain_val"
    v_sust.label = "blend_sustainable"
    v_sust.location = (-1900, -1000)
    s_sock = v_sust.outputs[0]
    sample_f = [1, 120, 121, 168] + list(range(169, 193)) + [193, 240]
    for fr in sample_f:
        sc_data = config.basin_scenario_at_frame(fr)
        s_sock.default_value = float(sc_data["blend_sustainable"])
        s_sock.keyframe_insert("default_value", frame=fr)
    s_sock.default_value = 0.0
    _set_all_fcurves_linear(nt.animation_data)

    # Multi-scale organic DEM noise (zero stripes)
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.location = (-1640, 720)
    nt.links.new(obj_vec, n_macro.inputs[0])
    _set_input(n_macro, "Scale", 0.60)
    _set_input(n_macro, "Detail", 6.0)
    _set_input(n_macro, "Roughness", 0.62)
    macro_f = _get_output(n_macro, ("Fac", "Factor"))

    n_med = nt.nodes.new("ShaderNodeTexNoise")
    n_med.location = (-1640, 440)
    nt.links.new(obj_vec, n_med.inputs[0])
    _set_input(n_med, "Scale", 4.0)
    _set_input(n_med, "Detail", 7.0)
    _set_input(n_med, "Roughness", 0.66)
    med_f = _get_output(n_med, ("Fac", "Factor"))

    n_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_fine.location = (-1640, 160)
    nt.links.new(obj_vec, n_fine.inputs[0])
    _set_input(n_fine, "Scale", 18.0)
    _set_input(n_fine, "Detail", 6.0)
    _set_input(n_fine, "Roughness", 0.64)
    fine_f = _get_output(n_fine, ("Fac", "Factor"))

    n_crag = nt.nodes.new("ShaderNodeTexNoise")
    n_crag.location = (-1640, -1120)
    nt.links.new(obj_vec, n_crag.inputs[0])
    _set_input(n_crag, "Scale", 5.5)
    _set_input(n_crag, "Detail", 8.0)
    _set_input(n_crag, "Roughness", 0.72)
    _set_input(n_crag, "Distortion", 1.3)
    crag_f = _get_output(n_crag, ("Fac", "Factor"))

    vor_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock.feature = "F1"
    vor_rock.location = (-1640, -1380)
    nt.links.new(obj_vec, vor_rock.inputs[0])
    _set_input(vor_rock, "Scale", 16.0)
    _set_input(vor_rock, "Randomness", 0.92)
    vor_r = _get_output(vor_rock, "Distance")

    # --- Layer 1: Foothill Conifer & Anatolian Steppe-Forest Base ---
    _, base_t = _mix_float(nt, 0.45, macro_f, med_f, loc=(-1280, 620))
    _, col_hills = _mix_rgba(
        nt,
        _map_range(nt, base_t, 0.25, 0.75, 0.0, 1.0, loc=(-1080, 620)),
        _linear_rgba("#38542E"),   # mountain forest green
        _linear_rgba("#6E8149"),   # Anatolian foothill grassland
        loc=(-840, 620),
    )

    # --- Layer 2: Exposed Alpine Canyon Rock (`rock_mask` + steep `Normal.Z`) ---
    r_jit = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", crag_f, 0.5, loc=(-1300, -140)), 0.12, loc=(-1100, -140))
    nz_mod = _math(nt, "ADD", norm_z, r_jit, loc=(-920, -140))
    not_cliff = _map_range(nt, nz_mod, 0.62, 0.80, 0.0, 1.0, clamp=True, loc=(-720, -140))
    cliff_norm = _math(nt, "SUBTRACT", 1.0, not_cliff, clamp=True, loc=(-520, -140))
    rock_dem = _map_range(nt, raw_rock, 0.38, 0.82, 0.0, 0.90, clamp=True, loc=(-720, -300))
    rock_fac = _math(nt, "MAXIMUM", cliff_norm, rock_dem, clamp=True, loc=(-320, -140))

    _, rock_tex = _mix_float(nt, 0.52, crag_f, vor_r, loc=(-840, -1240))
    _, col_rock = _mix_rgba(
        nt,
        rock_tex,
        _linear_rgba("#44403B"),
        _linear_rgba("#7C756A"),
        loc=(-560, -1240),
    )
    _, col_s1 = _mix_rgba(nt, rock_fac, col_hills, col_rock, loc=(-240, 420))

    # --- Layer 3: Animated Agricultural Irrigation Plain (S3 Drought Ochre -> S4 Lush Green) ---
    plain_fac = _map_range(nt, raw_plain, 0.10, 0.80, 0.0, 1.0, clamp=True, loc=(-1280, -480))
    _, col_plain_dry = _mix_rgba(nt, med_f, _linear_rgba("#9E824B"), _linear_rgba("#C5AA6E"), loc=(-960, 260))
    _, col_plain_lush = _mix_rgba(nt, med_f, _linear_rgba("#487C39"), _linear_rgba("#6BA353"), loc=(-960, 60))
    _, col_plain = _mix_rgba(nt, s_sock, col_plain_dry, col_plain_lush, loc=(-640, 180))
    _, col_s2 = _mix_rgba(nt, plain_fac, col_s1, col_plain, loc=(-60, 340))

    # --- Layer 4: Animated Downstream Transboundary Wetland (S3 Parched -> S4 Thriving) ---
    wet_fac = _map_range(nt, raw_wetland, 0.10, 0.78, 0.0, 1.0, clamp=True, loc=(-1280, -640))
    _, col_wet_dry = _mix_rgba(nt, fine_f, _linear_rgba("#8A7B5F"), _linear_rgba("#B0A082"), loc=(-960, -340))
    _, col_wet_ok = _mix_rgba(nt, fine_f, _linear_rgba("#247463"), _linear_rgba("#4C9B76"), loc=(-960, -540))
    _, col_wet = _mix_rgba(nt, s_sock, col_wet_dry, col_wet_ok, loc=(-640, -440))
    _, col_s3 = _mix_rgba(nt, wet_fac, col_s2, col_wet, loc=(100, 260))

    # --- Layer 5: Southern Mediterranean Coastal Bay Seabed & KKTC Peninsula ---
    bay_jit = _math(nt, "ADD", raw_sea_bay, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", med_f, 0.5, loc=(-1460, -800)), 0.14, loc=(-1360, -800)), loc=(-1280, -800))
    bay_fac = _map_range(nt, bay_jit, 0.18, 0.86, 0.0, 1.0, clamp=True, loc=(-1100, -800))
    kktc_fac = _map_range(nt, raw_kktc, 0.12, 0.80, 0.0, 1.0, clamp=True, loc=(-1280, -940))
    _, col_bay_bed = _mix_rgba(nt, macro_f, _linear_rgba("#384D61"), _linear_rgba("#9B8F78"), loc=(-640, -760))
    _, col_kktc = _mix_rgba(nt, med_f, _linear_rgba("#6E7D4C"), _linear_rgba("#B9A788"), loc=(-640, -940))
    _, col_s4 = _mix_rgba(nt, bay_fac, col_s3, col_bay_bed, loc=(240, 200))
    _, col_s5 = _mix_rgba(nt, kktc_fac, col_s4, col_kktc, loc=(360, 160))

    # --- Layer 6: Snow-Capped Headwater Peaks (`snow_mask`, shed off steep cliffs!) ---
    snow_hold = _map_range(nt, nz_mod, 0.60, 0.82, 0.08, 1.0, clamp=True, loc=(-320, -440))
    snow_fac = _math(
        nt,
        "MULTIPLY",
        _map_range(nt, raw_snow, 0.08, 0.72, 0.0, 1.0, clamp=True, loc=(-320, -600)),
        snow_hold,
        clamp=True,
        loc=(-80, -520),
    )
    _, col_snow = _mix_rgba(nt, fine_f, _linear_rgba("#D8E2EC"), _linear_rgba("#F4F8FC"), loc=(140, -520))
    _, col_s6 = _mix_rgba(nt, snow_fac, col_s5, col_snow, loc=(480, 140))

    # Subtle wet dark river channel bed underneath the active transboundary river
    rch_fac = _map_range(nt, raw_river_ch, 0.15, 0.85, 0.0, 0.45, clamp=True, loc=(140, -740))
    _, col_final = _mix_rgba(nt, rch_fac, col_s6, _linear_rgba("#322C24"), loc=(580, 120))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    _, r1 = _mix_float(nt, rock_fac, 0.78, 0.89, loc=(220, -180))
    _, r_final = _mix_float(nt, snow_fac, r1, 0.58, loc=(440, -180))
    nt.links.new(r_final, _get_input(bsdf, "Roughness"))
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.22)
    _set_input(bsdf, "Metallic", 0.0)

    _, bump_h = _mix_float(nt, rock_fac, fine_f, rock_tex, loc=(240, -960))
    _, b_str = _mix_float(nt, rock_fac, 0.12, 0.24, loc=(240, -1120))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (480, -600)
    nt.links.new(b_str, _get_input(bump, "Strength"))
    _set_input(bump, "Distance", 0.026)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))
    return mat


def _build_flowing_freshwater_mat(
    name: str,
    col_shallow: str,
    col_deep: str,
    scroll_speed: float = -16.0,
    bump_strength: float = 0.18,
    alpha: float = 0.88,
    blended: bool = False,
) -> bpy.types.Material:
    """Animated Fresnel turquoise river/reservoir/spillway water material."""
    mat, nt, bsdf, _ = _ensure_clean_material(name, blended_alpha=blended, shadow_transparent=blended)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1420, 120)
    obj_vec = _get_output(tc, "Object")

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.location = (-1160, -100)
    nt.links.new(obj_vec, mp.inputs[0])
    mp.inputs["Scale"].default_value = (1.1, 2.2, 1.0)
    loc_in = mp.inputs["Location"]
    loc_in.default_value = (0.0, 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_in.default_value = (float(scroll_speed), 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_END)
    _set_all_fcurves_linear(nt.animation_data)

    n = nt.nodes.new("ShaderNodeTexNoise")
    n.location = (-860, -100)
    nt.links.new(mp.outputs[0], n.inputs[0])
    _set_input(n, "Scale", 2.8)
    _set_input(n, "Detail", 5.0)
    _set_input(n, "Roughness", 0.55)
    nf = _get_output(n, ("Fac", "Factor"))

    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.location = (-560, 340)
    _set_input(fres, "IOR", 1.333)
    fres_f = _map_range(nt, _get_output(fres, ("Fac", "Factor")), 0.02, 0.72, 0.0, 0.45, clamp=True, loc=(-300, 340))

    _, c_mid = _mix_rgba(nt, nf, _linear_rgba(col_deep), _linear_rgba(col_shallow), loc=(-320, 140))
    _, col_final = _mix_rgba(nt, fres_f, c_mid, _linear_rgba("#92D3E4"), loc=(160, 200))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    _set_input(bsdf, "Roughness", 0.08)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.70)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Coat Weight", 0.50)
    _set_input(bsdf, "Coat Roughness", 0.04)
    if blended and alpha < 1.0:
        _set_input(bsdf, "Alpha", float(alpha))

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (320, -160)
    _set_input(bump, "Strength", float(bump_strength))
    _set_input(bump, "Distance", 0.022)
    nt.links.new(nf, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))
    return mat


def build_mat_border_line() -> bpy.types.Material:
    """Procedural high-contrast red-white striped international border ribbon (`Mat_Border_Line`)."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["border_line"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-920, 100)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.location = (-660, 100)
    nt.links.new(_get_output(tc, "Object"), wave.inputs[0])
    _set_input(wave, "Scale", 1.8)
    _set_input(wave, "Distortion", 0.0)
    s = _map_range(nt, _get_output(wave, ("Fac", "Factor")), 0.48, 0.52, 0.0, 1.0, clamp=True, loc=(-400, 100))

    _, col = _mix_rgba(nt, s, _linear_rgba("border_white"), _linear_rgba("border_red"), loc=(-100, 100))
    nt.links.new(col, _get_input(bsdf, "Base Color"))
    nt.links.new(col, _get_input(bsdf, ("Emission Color", "Emission")))
    _set_input(bsdf, "Emission Strength", 0.45)
    _set_input(bsdf, "Roughness", 0.40)
    return mat


# =============================================================================
# 4. COMPLETE 70-MATERIAL REGISTRY & PUBLIC API
# =============================================================================

_BUILDERS: Dict[str, Callable[[], bpy.types.Material]] = {
    # Dual terrains & stratigraphic walls
    MATERIAL_NAMES["mv_terrain"]: build_mat_mv_terrain,
    MATERIAL_NAMES["mv_walls"]: lambda: _build_stratified_cutaway_walls(
        MATERIAL_NAMES["mv_walls"], "#2E333B", "#525861", "#8B7D67", "#B5A58A"
    ),
    MATERIAL_NAMES["havza_terrain"]: build_mat_havza_terrain,
    MATERIAL_NAMES["havza_walls"]: lambda: _build_stratified_cutaway_walls(
        MATERIAL_NAMES["havza_walls"], "#322E2A", "#585148", "#9E845C", "#C8B189"
    ),
    # Ocean & Maritime Jurisdiction Zones (all translucent layers shadow-transparent!)
    MATERIAL_NAMES["ocean_water"]: lambda: _build_ocean_surface_mat(MATERIAL_NAMES["ocean_water"]),
    MATERIAL_NAMES["ocean_surface"]: lambda: _build_ocean_surface_mat(MATERIAL_NAMES["ocean_surface"]),
    MATERIAL_NAMES["ocean_cutaway"]: build_mat_ocean_cutaway,
    MATERIAL_NAMES["zone_ic_sular"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_ic_sular"], "zone_ic_sular", alpha=0.28, emission_strength=0.35
    ),
    MATERIAL_NAMES["baseline_ribbon"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["baseline_ribbon"], "baseline_gold", roughness=0.30, emission_strength=1.35
    ),
    MATERIAL_NAMES["zone_kara_sulari"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_kara_sulari"], "zone_kara_sulari", alpha=0.22, emission_strength=0.35
    ),
    MATERIAL_NAMES["zone_airspace"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_airspace"], "#38BDF8", alpha=0.11, emission_strength=0.30, fresnel_edge_boost=0.50
    ),
    MATERIAL_NAMES["curtain_kara_sulari"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["curtain_kara_sulari"], "#38BDF8", alpha=0.45, emission_strength=0.85, fresnel_edge_boost=0.20
    ),
    MATERIAL_NAMES["zone_bitisik"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_bitisik"], "zone_bitisik", alpha=0.18, emission_strength=0.32
    ),
    MATERIAL_NAMES["curtain_bitisik"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["curtain_bitisik"], "#22D3EE", alpha=0.38, emission_strength=0.75, fresnel_edge_boost=0.20
    ),
    MATERIAL_NAMES["zone_kita_sahanligi"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_kita_sahanligi"], "zone_kita_sahanligi", alpha=0.44, emission_strength=0.88, fresnel_edge_boost=0.30
    ),
    MATERIAL_NAMES["shelf_contour"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["shelf_contour"], "#FBBF24", roughness=0.28, emission_strength=1.60
    ),
    MATERIAL_NAMES["zone_meb"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["zone_meb"], "zone_meb", alpha=0.15, emission_strength=0.30
    ),
    MATERIAL_NAMES["curtain_meb"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["curtain_meb"], "#3B82F6", alpha=0.44, emission_strength=0.95, fresnel_edge_boost=0.20
    ),
    # Maritime architecture, port, lighthouse, turbines & vessels
    MATERIAL_NAMES["concrete_structure"]: lambda: _make_textured_pbr(
        MATERIAL_NAMES["concrete_structure"], "#989B9F", "#B6BAC0", noise_scale=22.0, roughness=0.82
    ),
    MATERIAL_NAMES["lighthouse_red"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["lighthouse_red"], "#C92A2A", roughness=0.52, emission_strength=0.06
    ),
    MATERIAL_NAMES["lighthouse_white"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["lighthouse_white"], "#F1F5F9", roughness=0.58, emission_strength=0.05
    ),
    MATERIAL_NAMES["beacon_emissive"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["beacon_emissive"], "#FEF08A", roughness=0.20, emission_color_key="#FDE047", emission_strength=3.2
    ),
    MATERIAL_NAMES["wind_turbine"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["wind_turbine"], "#F4F6F9", roughness=0.38, specular=0.45, emission_strength=0.08
    ),
    MATERIAL_NAMES["marine_steel"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["marine_steel"], "#475569", roughness=0.42, metallic=0.68
    ),
    MATERIAL_NAMES["vessel_hull"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["vessel_hull"], "#1E3A5F", roughness=0.42, specular=0.45, metallic=0.15
    ),
    MATERIAL_NAMES["vessel_accent"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["vessel_accent"], "#C93326", roughness=0.45, specular=0.40, emission_strength=0.08
    ),
    MATERIAL_NAMES["ship_superstructure"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["ship_superstructure"], "#EEF2F6", roughness=0.50, specular=0.35
    ),
    MATERIAL_NAMES["helipad_green"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["helipad_green"], "#15803D", roughness=0.65, emission_strength=0.10
    ),
    MATERIAL_NAMES["container_orange"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["container_orange"], "#EA580C", roughness=0.58
    ),
    MATERIAL_NAMES["container_teal"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["container_teal"], "#0F766E", roughness=0.58
    ),
    # Mode 2: Dam/HES, river, irrigation, border & KKTC subsea suspended pipeline
    MATERIAL_NAMES["dam_concrete"]: lambda: _make_textured_pbr(
        MATERIAL_NAMES["dam_concrete"], "#9FA4AA", "#C0C4C9", noise_scale=18.0, roughness=0.80, bump_strength=0.09
    ),
    MATERIAL_NAMES["steel_tech"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["steel_tech"], "#475569", roughness=0.38, metallic=0.72
    ),
    MATERIAL_NAMES["powerhouse_roof"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["powerhouse_roof"], "#475569", roughness=0.50, metallic=0.35
    ),
    MATERIAL_NAMES["reservoir_water"]: lambda: _build_flowing_freshwater_mat(
        MATERIAL_NAMES["reservoir_water"], "#1B8DA6", "#0A4C66", scroll_speed=-3.5, bump_strength=0.10
    ),
    MATERIAL_NAMES["spillway_water"]: lambda: _build_flowing_freshwater_mat(
        MATERIAL_NAMES["spillway_water"], "#A5E8F5", "#3EB4CC", scroll_speed=-24.0, bump_strength=0.22
    ),
    MATERIAL_NAMES["river_water"]: lambda: _build_flowing_freshwater_mat(
        MATERIAL_NAMES["river_water"], "#209BB4", "#0C5773", scroll_speed=-18.0, bump_strength=0.18
    ),
    MATERIAL_NAMES["canal_flood"]: lambda: _build_flowing_freshwater_mat(
        MATERIAL_NAMES["canal_flood"], "#38A3B8", "#186D82", scroll_speed=-10.0, bump_strength=0.12
    ),
    MATERIAL_NAMES["drip_pipe"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["drip_pipe"], "#1E293B", roughness=0.45, specular=0.40
    ),
    MATERIAL_NAMES["crop_lush"]: lambda: _make_textured_pbr(
        MATERIAL_NAMES["crop_lush"], "#3D7A31", "#64A34C", noise_scale=28.0, roughness=0.78, bump_strength=0.11
    ),
    MATERIAL_NAMES["crop_stressed"]: lambda: _make_textured_pbr(
        MATERIAL_NAMES["crop_stressed"], "#A6874B", "#CCB174", noise_scale=28.0, roughness=0.84, bump_strength=0.10
    ),
    MATERIAL_NAMES["wetland_water"]: lambda: _build_flowing_freshwater_mat(
        MATERIAL_NAMES["wetland_water"], "#2A9086", "#165E5E", scroll_speed=-2.5, bump_strength=0.07, alpha=0.82, blended=True
    ),
    MATERIAL_NAMES["wetland_dry"]: lambda: _make_textured_pbr(
        MATERIAL_NAMES["wetland_dry"], "#8C7D60", "#B2A184", noise_scale=24.0, roughness=0.88, bump_strength=0.12
    ),
    MATERIAL_NAMES["border_line"]: build_mat_border_line,
    MATERIAL_NAMES["border_red"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["border_red"], "border_red", roughness=0.38, emission_strength=0.55
    ),
    MATERIAL_NAMES["border_white"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["border_white"], "border_white", roughness=0.45, emission_strength=0.45
    ),
    MATERIAL_NAMES["border_glow"]: lambda: _make_translucent_zone_mat(
        MATERIAL_NAMES["border_glow"], "#EF4444", alpha=0.38, emission_strength=1.10, fresnel_edge_boost=0.25
    ),
    MATERIAL_NAMES["kktc_pipeline"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["kktc_pipeline"], "#2D4258", roughness=0.36, metallic=0.72, emission_color_key="#0EA5E9", emission_strength=0.35
    ),
    MATERIAL_NAMES["kktc_tether"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["kktc_tether"], "#64748B", roughness=0.48, metallic=0.60, emission_color_key="#94A3B8", emission_strength=0.18
    ),
    MATERIAL_NAMES["kktc_flow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["kktc_flow"], "kktc_cyan", roughness=0.22, emission_color_key="kktc_cyan", emission_strength=1.90
    ),
    # 3D Profile Panels (Self-lit high-contrast museum textbook UI)
    MATERIAL_NAMES["panel_backing"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_backing"], "#F5F7FA", roughness=0.92, specular=0.08, emission_color_key="#F5F7FA", emission_strength=0.40
    ),
    MATERIAL_NAMES["panel_border"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_border"], "#162230", roughness=0.80, specular=0.12, emission_strength=0.08
    ),
    MATERIAL_NAMES["panel_grid"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_grid"], "#94A3B8", roughness=0.82, emission_strength=0.30
    ),
    MATERIAL_NAMES["panel_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_text"], "#0F1B29", roughness=0.74, specular=0.10, emission_strength=0.06
    ),
    MATERIAL_NAMES["panel_land"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_land"], "#6D655A", roughness=0.86, emission_strength=0.22
    ),
    MATERIAL_NAMES["panel_water"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_water"], "#0E6A96", roughness=0.45, emission_strength=0.32
    ),
    MATERIAL_NAMES["panel_band_ic"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_ic"], "zone_ic_sular", roughness=0.55, emission_strength=0.45
    ),
    MATERIAL_NAMES["panel_band_kara"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_kara"], "zone_kara_sulari", roughness=0.55, emission_strength=0.45
    ),
    MATERIAL_NAMES["panel_band_bitisik"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_bitisik"], "zone_bitisik", roughness=0.55, emission_strength=0.45
    ),
    MATERIAL_NAMES["panel_band_kita"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_kita"], "zone_kita_sahanligi", roughness=0.55, emission_strength=0.50
    ),
    MATERIAL_NAMES["panel_band_meb"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_meb"], "zone_meb", roughness=0.55, emission_strength=0.45
    ),
    MATERIAL_NAMES["panel_band_acik"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_band_acik"], "zone_acik_deniz", roughness=0.60, emission_strength=0.35
    ),
    MATERIAL_NAMES["panel_curve_flow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_curve_flow"], "#0284C7", roughness=0.32, emission_strength=0.75
    ),
    MATERIAL_NAMES["panel_warn_red"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_warn_red"], "#DC2626", roughness=0.35, emission_strength=0.75
    ),
    MATERIAL_NAMES["panel_pillar_env"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_pillar_env"], "pillar_env", roughness=0.45, emission_strength=0.48
    ),
    MATERIAL_NAMES["panel_pillar_eco"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_pillar_eco"], "pillar_eco", roughness=0.45, emission_strength=0.48
    ),
    MATERIAL_NAMES["panel_pillar_pol"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_pillar_pol"], "pillar_pol", roughness=0.45, emission_strength=0.48
    ),
    MATERIAL_NAMES["panel_pillar_soc"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_pillar_soc"], "pillar_soc", roughness=0.45, emission_strength=0.48
    ),
    # Educational Callout Labels (calibrated with @studio #89 Mediterranean daylight #E2ECF4)
    MATERIAL_NAMES["label_plate"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_plate"], "#15202B", roughness=0.90, specular=0.08, emission_strength=0.06
    ),
    MATERIAL_NAMES["label_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_text"], "#F8FAFC", roughness=0.60, specular=0.10, emission_color_key="#F8FAFC", emission_strength=1.00
    ),
    MATERIAL_NAMES["label_leader"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_leader"], "#1B2836", roughness=0.68, specular=0.15, emission_strength=0.04
    ),
    MATERIAL_NAMES["label_anchor"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_anchor"], "#E66122", roughness=0.35, specular=0.35, emission_color_key="#E66122", emission_strength=0.45
    ),
}


def build_all_materials() -> Dict[str, bpy.types.Material]:
    """Build or refresh all 70 canonical materials in `config.MAT_NAMES` (idempotent, 0 duplicates)."""
    built: Dict[str, bpy.types.Material] = {}
    for mat_name, builder in _BUILDERS.items():
        built[mat_name] = builder()
    return built


def get_material(name: str) -> bpy.types.Material:
    """Fetch any canonical material by exact Blender name, alias, or `config.MAT_NAMES` key."""
    resolved = MATERIAL_NAMES.get(name, MATERIAL_ALIASES.get(name, name))
    mat = bpy.data.materials.get(resolved)
    if mat is not None:
        return mat
    builder = _BUILDERS.get(resolved)
    if builder is not None:
        return builder()
    return _make_simple_pbr(resolved, "dam_concrete")


def assign_dual_terrain_materials(
    mv_obj: Optional[bpy.types.Object] = None,
    havza_obj: Optional[bpy.types.Object] = None,
) -> None:
    """Bind terrain & stratigraphic cutaway wall materials onto both dual-mode blocks."""
    if mv_obj is None:
        mv_obj = bpy.data.objects.get(config.OBJ_TERRAIN_MV)
    if havza_obj is None:
        havza_obj = bpy.data.objects.get(config.OBJ_TERRAIN_HAVZA)

    for obj, top_key, wall_key in (
        (mv_obj, "mv_terrain", "mv_walls"),
        (havza_obj, "havza_terrain", "havza_walls"),
    ):
        if obj is None or obj.type != "MESH":
            continue
        m_top = get_material(top_key)
        m_wall = get_material(wall_key)
        mats = obj.data.materials
        if len(mats) == 0:
            mats.append(m_top)
            mats.append(m_wall)
        elif len(mats) == 1:
            mats[0] = m_top
            mats.append(m_wall)
        else:
            mats[0] = m_top
            mats[1] = m_wall
            for idx in range(2, len(mats)):
                mats[idx] = m_wall


def assign_scene_materials() -> Dict[str, bpy.types.Material]:
    """Build all 70 materials and bind slots onto both dual-mode terrains if present."""
    mats = build_all_materials()
    assign_dual_terrain_materials()
    return mats
