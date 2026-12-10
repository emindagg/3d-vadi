"""
materials.py — Blender 5.3.1 Photorealistic PBR & Animated Atmospheric Shaders
for CANAK_VADI_TERSELME_SIMULASYONU (11. Sınıf Coğrafya · 5. Ünite · COĞ.11.5.5).

Builds all 32 canonical materials in `config.MAT_NAMES` plus compatibility aliases:
- Photorealistic winter alpine bowl-valley terrain (`Mat_Basin_Terrain`) driven by
  `basin_masks` (rock_slope, snow, forest, urban_floor), `basin_aux` (gully, scree,
  basin_depth), and live `Geometry.Normal.Z` (steep crags shed snow naturally!).
- Stratified sedimentary cutaway block walls (`Mat_Basin_Walls`).
- Architectural industrial & residential city materials (`Mat_Factory_*`,
  `Mat_Smokestack_*`, `Mat_CoolingTower`, `Mat_Urban_*`) with diurnal animated warm
  amber city-window emission (`Mat_Urban_Window_Emissive`) peaking in S2–S3 dusk/dawn.
- Volumetric-look EEVEE atmospheric shaders (`Mat_Plume_Smoke`, `Mat_Basin_Smog`,
  `Mat_Inversion_Lid`, `Mat_Inversion_Rim`) animated across Frames 1–240 via Blender 5.3.1
  Slotted Actions (`anim_utils.animdata_get_channelbag_for_assigned_slot`) with
  `LightPath.IsShadowRay -> Transparent BSDF` bypass (zero harsh black shadows on city!).
- Calibrated self-lit `Mat_Profile_*` (`T–Z` atmospheric sounding panel) and `Mat_Label_*`
  materials staying crisp and legible across bright daylight (S1/S4) and dusk/dawn (S2/S3).
"""

from __future__ import annotations

from typing import Callable, Dict, Iterable, Optional, Tuple

import bpy

import config


# Exported canonical material mapping (aligned 1:1 with config.MAT_NAMES + aliases)
MATERIAL_NAMES: Dict[str, str] = dict(config.MAT_NAMES)
MATERIAL_ALIASES: Dict[str, str] = {
    "Mat_Factory": MATERIAL_NAMES["factory_concrete"],
    "Mat_City_Building": MATERIAL_NAMES["urban_building_a"],
    "Mat_Warm_Arrow": MATERIAL_NAMES["warm_lid_arrow"],
}

# Dedicated extra convenience materials requested in coordinator brief (#62)
EXTRA_MATERIAL_NAMES: Dict[str, str] = {
    "chimney_red_white": "Mat_Chimney_RedWhite",
    "cooling_tower": "Mat_CoolingTower",
}


# =============================================================================
# BLENDER 5.3.1 SAFE NODE, BLENDING & SLOTTED-ACTION ANIMATION HELPERS
# =============================================================================

def _linear_rgba(hex_or_key: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    """Resolve either a `config.COLORS_HEX` key or raw `#RRGGBB` string to linear RGBA."""
    hx = config.COLORS_HEX[hex_or_key] if hex_or_key in config.COLORS_HEX else hex_or_key
    return config.hex_to_linear_rgba(hx, alpha=alpha)


def _get_fcurves(anim_data) -> list:
    """Return F-curves safely on Blender 5.3+ Slotted Actions (and 4.x fallback)."""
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
    """Force LINEAR interpolation across all F-curves of a shader node tree."""
    for fc in _get_fcurves(anim_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.update()


def _keyframe_value_node_timeline(
    val_node: bpy.types.Node,
    eval_fn: Callable[[float, Dict[str, object]], float],
) -> None:
    """Keyframe a `ShaderNodeValue` across all 77 timeline sample frames (LINEAR)."""
    out_sock = val_node.outputs[0]
    for frame in config.get_timeline_sample_frames():
        u = config.u_at_frame(frame)
        atm = config.evaluate_atmosphere(u)
        out_sock.default_value = float(eval_fn(u, atm))
        out_sock.keyframe_insert("default_value", frame=frame)
    out_sock.default_value = float(eval_fn(config.u_at_frame(1), config.evaluate_atmosphere(config.u_at_frame(1))))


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
    """Create or reset a material cleanly for Blender 5.3.1 EEVEE & Cycles.

    When `shadow_transparent=True`, routes `LightPath.IsShadowRay` to `Transparent BSDF`
    so translucent atmospheric layers (smog, thermal inversion lid, smoke) never cast
    dark opaque shadows onto the basin floor or city below.
    """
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
    out.location = (1220, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (660, 40)

    if shadow_transparent:
        lp = nt.nodes.new("ShaderNodeLightPath")
        lp.location = (660, -280)
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        trans.location = (660, -140)
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        mix_sh.location = (980, 0)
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
    """Blender 5.3 safe ShaderNodeMix(data_type='RGBA')."""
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
    """Blender 5.3 safe ShaderNodeMix(data_type='FLOAT')."""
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
    """Create ascending ShaderNodeMapRange (strictly from_min < from_max for EEVEE SMOOTHSTEP)."""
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
    specular: float = 0.22,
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


# =============================================================================
# 1. PHOTOREALISTIC WINTER ALPINE BOWL-VALLEY TERRAIN (Mat_Basin_Terrain)
# =============================================================================

def build_mat_basin_terrain() -> bpy.types.Material:
    """Build photorealistic Mat_Basin_Terrain consuming `basin_masks` & `basin_aux`.

    Layer stack (bottom -> top, zero artificial contour/zebra wave stripes):
      1. Warm alluvial basin floor & foothill meadow (#758A52 <-> #8E876C)
      2. Urban/industrial concrete & asphalt basin apron (`basin_masks.A`)
      3. Deep winter conifer foothills (`basin_masks.B`), darkened inside radial
         katabatic gullies (`basin_aux.X`)
      4. Mountain talus & alluvial fan scree aprons (`basin_aux.Y`)
      5. Exposed craggy grey-brown alpine rock cliffs (`basin_masks.R` + steep `Normal.Z`,
         domain-distorted crag Noise + dual-scale Voronoi fracture bump)
      6. Crisp winter snow-dusted high alpine peaks (`basin_masks.G`, shed organically off
         steep vertical rock cliffs via `Normal.Z`!)
    """
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["terrain"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-2100, 260)
    obj_vec = _get_output(tex_coord, "Object")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-2100, -140)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-1860, -140)
    nt.links.new(_get_output(geom, "Normal"), sep_n.inputs[0])
    norm_z = _get_output(sep_n, "Z")

    # Point attributes written by terrain_basin.py
    attr_masks = nt.nodes.new("ShaderNodeAttribute")
    attr_masks.attribute_name = "basin_masks"
    attr_masks.location = (-2100, -440)
    sep_col = nt.nodes.new("ShaderNodeSeparateColor")
    sep_col.mode = "RGB"
    sep_col.location = (-1860, -440)
    nt.links.new(_get_output(attr_masks, "Color"), sep_col.inputs[0])
    raw_rock = _get_output(sep_col, "Red")
    raw_snow = _get_output(sep_col, "Green")
    raw_forest = _get_output(sep_col, "Blue")
    raw_urban = _get_output(attr_masks, "Alpha")

    attr_aux = nt.nodes.new("ShaderNodeAttribute")
    attr_aux.attribute_name = "basin_aux"
    attr_aux.location = (-2100, -720)
    sep_aux = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_aux.location = (-1860, -720)
    nt.links.new(_get_output(attr_aux, ("Vector", "Color")), sep_aux.inputs[0])
    raw_gully = _get_output(sep_aux, "X")
    raw_scree = _get_output(sep_aux, "Y")

    # --- Multi-Scale Procedural Textures (Organic Alpine DEM Detail) ---
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-1620, 720)
    nt.links.new(obj_vec, noise_macro.inputs[0])
    _set_input(noise_macro, "Scale", 0.55)
    _set_input(noise_macro, "Detail", 6.0)
    _set_input(noise_macro, "Roughness", 0.62)
    macro_fac = _get_output(noise_macro, ("Fac", "Factor"))

    noise_canopy = nt.nodes.new("ShaderNodeTexNoise")
    noise_canopy.location = (-1620, 440)
    nt.links.new(obj_vec, noise_canopy.inputs[0])
    _set_input(noise_canopy, "Scale", 4.2)
    _set_input(noise_canopy, "Detail", 7.0)
    _set_input(noise_canopy, "Roughness", 0.68)
    canopy_fac = _get_output(noise_canopy, ("Fac", "Factor"))

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.location = (-1620, 160)
    nt.links.new(obj_vec, noise_fine.inputs[0])
    _set_input(noise_fine, "Scale", 18.0)
    _set_input(noise_fine, "Detail", 6.0)
    _set_input(noise_fine, "Roughness", 0.64)
    fine_fac = _get_output(noise_fine, ("Fac", "Factor"))

    noise_crag = nt.nodes.new("ShaderNodeTexNoise")
    noise_crag.location = (-1620, -1040)
    nt.links.new(obj_vec, noise_crag.inputs[0])
    _set_input(noise_crag, "Scale", 5.6)
    _set_input(noise_crag, "Detail", 8.0)
    _set_input(noise_crag, "Roughness", 0.72)
    _set_input(noise_crag, "Distortion", 1.35)
    crag_fac = _get_output(noise_crag, ("Fac", "Factor"))

    vor_rock_a = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock_a.feature = "F1"
    vor_rock_a.location = (-1620, -1300)
    nt.links.new(obj_vec, vor_rock_a.inputs[0])
    _set_input(vor_rock_a, "Scale", 15.0)
    _set_input(vor_rock_a, "Randomness", 0.92)
    vor_a = _get_output(vor_rock_a, "Distance")

    vor_rock_b = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock_b.feature = "F1"
    vor_rock_b.location = (-1620, -1520)
    nt.links.new(obj_vec, vor_rock_b.inputs[0])
    _set_input(vor_rock_b, "Scale", 42.0)
    _set_input(vor_rock_b, "Randomness", 0.95)
    vor_b = _get_output(vor_rock_b, "Distance")

    # --- Layer 1: Warm Alluvial Basin Floor & Winter Meadow ---
    _, floor_t = _mix_float(nt, 0.45, macro_fac, canopy_fac, loc=(-1280, 560))
    floor_s = _map_range(nt, floor_t, 0.25, 0.75, 0.0, 1.0, loc=(-1080, 560))
    _, col_floor = _mix_rgba(
        nt,
        floor_s,
        _linear_rgba("#6E824F"),   # cool winter-grass basin meadow
        _linear_rgba("#8D876E"),   # warm dry alluvial silt floor
        loc=(-860, 560),
    )

    # --- Layer 2: Urban & Industrial Basin Ground Apron (`urban_floor`) ---
    # Keep mottled warm suburban earth/olive-grey concrete (NOT cool blue-grey pond!) so
    # dark asphalt roads, buildings, and park trees sit naturally on an alluvial valley floor.
    urban_fac = _map_range(nt, raw_urban, 0.12, 0.90, 0.0, 0.78, clamp=True, loc=(-1280, -340))
    _, urb_grain = _mix_float(nt, 0.48, canopy_fac, vor_b, loc=(-1280, 280))
    _, col_urban_floor = _mix_rgba(
        nt,
        urb_grain,
        _linear_rgba("#646C58"),   # suburban winter-grass & earth yards
        _linear_rgba("#827F73"),   # warm dusty concrete / compacted gravel lots
        loc=(-860, 280),
    )
    _, col_step1 = _mix_rgba(nt, urban_fac, col_floor, col_urban_floor, loc=(-560, 440))

    # --- Layer 3: Deep Winter Conifer Foothills & Shaded Gullies (`forest`, `gully`) ---
    forest_fac = _map_range(nt, raw_forest, 0.08, 0.80, 0.0, 1.0, clamp=True, loc=(-1280, -520))
    gully_shade = _map_range(nt, raw_gully, 0.15, 0.85, 0.0, 0.55, clamp=True, loc=(-1280, -680))
    canopy_s = _map_range(nt, canopy_fac, 0.24, 0.76, 0.0, 1.0, loc=(-1080, 100))
    _, col_conifer_base = _mix_rgba(
        nt,
        canopy_s,
        _linear_rgba("#2B4124"),   # deep evergreen pine forest
        _linear_rgba("#4A6339"),   # sunlit winter-olive foothill canopy
        loc=(-860, 100),
    )
    _, col_conifer = _mix_rgba(
        nt,
        gully_shade,
        col_conifer_base,
        _linear_rgba("#21341D"),   # cool sheltered gully conifer shadow
        loc=(-620, 100),
    )
    _, col_step2 = _mix_rgba(nt, forest_fac, col_step1, col_conifer, loc=(-320, 340))

    # --- Layer 4: Mountain Talus & Alluvial Fan Scree Aprons (`scree`) ---
    scree_fac = _map_range(nt, raw_scree, 0.12, 0.80, 0.0, 0.82, clamp=True, loc=(-1280, -840))
    _, scree_tex = _mix_float(nt, 0.52, vor_b, fine_fac, loc=(-1080, -840))
    _, col_scree = _mix_rgba(
        nt,
        scree_tex,
        _linear_rgba("#7C705F"),   # coarse mountain talus gravel
        _linear_rgba("#A2947E"),   # sunlit dry alluvial fan apron
        loc=(-820, -840),
    )
    _, col_step3 = _mix_rgba(nt, scree_fac, col_step2, col_scree, loc=(-100, 280))

    # --- Layer 5: Exposed Craggy Alpine Rock Cliffs (`rock_slope` + live `Normal.Z`) ---
    rock_jit = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", crag_fac, 0.5, loc=(-1300, -140)), 0.12, loc=(-1100, -140))
    norm_z_jit = _math(nt, "ADD", norm_z, rock_jit, loc=(-920, -140))
    not_cliff = _map_range(nt, norm_z_jit, 0.62, 0.80, 0.0, 1.0, clamp=True, loc=(-740, -140))
    cliff_norm = _math(nt, "SUBTRACT", 1.0, not_cliff, clamp=True, loc=(-540, -140))

    rock_dem = _map_range(nt, raw_rock, 0.44, 0.84, 0.0, 0.88, clamp=True, loc=(-920, -440))
    rock_raw = _math(nt, "MAXIMUM", cliff_norm, rock_dem, clamp=True, loc=(-340, -140))
    not_urb = _math(nt, "SUBTRACT", 1.0, urban_fac, clamp=True, loc=(-540, -340))
    rock_fac = _math(nt, "MULTIPLY", rock_raw, not_urb, clamp=True, loc=(-160, -140))

    _, vor_rock_mix = _mix_float(nt, 0.44, vor_a, vor_b, loc=(-1260, -1260))
    _, rock_tex_t = _mix_float(nt, 0.56, crag_fac, vor_rock_mix, loc=(-1040, -1260))
    rock_tex_c = _map_range(nt, rock_tex_t, 0.24, 0.76, 0.0, 1.0, clamp=True, loc=(-920, -1260))
    _, col_rock_base = _mix_rgba(
        nt,
        rock_tex_c,
        _linear_rgba("#3B3733"),   # deep alpine granite shadow crags
        _linear_rgba("#7C7469"),   # weathered grey-brown mountain cliff rock
        loc=(-740, -1260),
    )
    _, col_rock = _mix_rgba(
        nt,
        _map_range(nt, fine_fac, 0.54, 0.86, 0.0, 0.38, loc=(-740, -1420)),
        col_rock_base,
        _linear_rgba("#92897D"),   # crisp sunlit limestone/granite facets
        loc=(-500, -1260),
    )
    _, col_step4 = _mix_rgba(nt, rock_fac, col_step3, col_rock, loc=(120, 220))

    # --- Layer 6: Winter Snow-Dusted Alpine Peaks (`snow`, shed off vertical cliffs!) ---
    # Snow sticks naturally to gentler upper ridges/shelves and sheds off steep dark crags
    snow_hold_slope = _map_range(nt, norm_z_jit, 0.62, 0.84, 0.05, 1.0, clamp=True, loc=(-540, -560))
    snow_noise_mod = _map_range(nt, crag_fac, 0.24, 0.76, 0.62, 1.18, clamp=True, loc=(-540, -720))
    snow_base = _map_range(nt, raw_snow, 0.08, 0.74, 0.0, 1.0, clamp=True, loc=(-540, -880))
    snow_fac = _math(
        nt,
        "MULTIPLY",
        snow_base,
        _math(nt, "MULTIPLY", snow_hold_slope, snow_noise_mod, clamp=True, loc=(-320, -640)),
        clamp=True,
        loc=(-100, -640),
    )

    _, col_snow = _mix_rgba(
        nt,
        fine_fac,
        _linear_rgba("#D6E0EB"),   # cool shaded winter alpine snow
        _linear_rgba("#F3F7FB"),   # crisp sunlit fresh peak snow
        loc=(100, -640),
    )
    _, col_final = _mix_rgba(nt, snow_fac, col_step4, col_snow, loc=(380, 180))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # --- Dynamic Calibrated Roughness & Specular ---
    _, r1 = _mix_float(nt, urban_fac, 0.80, 0.84, loc=(-80, -320))
    _, r2 = _mix_float(nt, rock_fac, r1, 0.90, loc=(100, -320))
    _, r_final = _mix_float(nt, snow_fac, r2, 0.58, loc=(320, -320))
    nt.links.new(r_final, _get_input(bsdf, "Roughness"))

    _, spec_final = _mix_float(nt, snow_fac, 0.20, 0.42, loc=(320, -460))
    nt.links.new(spec_final, _get_input(bsdf, ("Specular IOR Level", "Specular")))
    _set_input(bsdf, "Metallic", 0.0)

    # --- Multi-Scale Geological Micro-Bump (Amplified on Alpine Rock Cliffs, Soft on Snow) ---
    _, soft_h = _mix_float(nt, 0.45, fine_fac, vor_b, loc=(-80, -1040))
    _, rock_h = _mix_float(nt, 0.50, crag_fac, vor_rock_mix, loc=(-80, -1200))
    _, bump_h1 = _mix_float(nt, rock_fac, soft_h, rock_h, loc=(140, -1080))
    _, bump_h = _mix_float(nt, snow_fac, bump_h1, fine_fac, loc=(320, -1080))

    _, bstr_1 = _mix_float(nt, rock_fac, 0.13, 0.26, loc=(140, -1260))
    _, bstr_final = _mix_float(nt, snow_fac, bstr_1, 0.09, loc=(320, -1260))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (500, -760)
    nt.links.new(bstr_final, _get_input(bump, "Strength"))
    _set_input(bump, "Distance", 0.030)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 2. STRATIGRAPHIC CUTAWAY BLOCK WALLS (Mat_Basin_Walls)
# =============================================================================

def build_mat_basin_walls() -> bpy.types.Material:
    """Build stratified alpine sedimentary bedrock cutaway walls (`Mat_Basin_Walls`)."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["walls"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1450, 200)
    obj_vec = _get_output(tex_coord, "Object")

    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-1220, 320)
    nt.links.new(obj_vec, sep_xyz.inputs[0])
    pos_z = _get_output(sep_xyz, "Z")

    attr_bed = nt.nodes.new("ShaderNodeAttribute")
    attr_bed.attribute_name = "z_bedrock"
    attr_bed.location = (-1450, -140)
    z_bedrock = _get_output(attr_bed, ("Factor", "Fac"))

    # Only reveal alluvial fill band where thickness > 0.06 BU (outer rims are 0.04 BU solid mountain bedrock)
    dz = _math(nt, "SUBTRACT", pos_z, z_bedrock, loc=(-960, 140))
    alluv_fac = _map_range(nt, dz, 0.065, 0.11, 0.0, 1.0, clamp=True, loc=(-700, 140))

    wave_main = nt.nodes.new("ShaderNodeTexWave")
    wave_main.wave_type = "BANDS"
    wave_main.bands_direction = "Z"
    wave_main.location = (-1160, -380)
    nt.links.new(obj_vec, wave_main.inputs[0])
    _set_input(wave_main, "Scale", 1.55)
    _set_input(wave_main, "Distortion", 1.35)
    _set_input(wave_main, "Detail", 3.0)
    bed_main = _get_output(wave_main, ("Fac", "Factor"))

    wave_fine = nt.nodes.new("ShaderNodeTexWave")
    wave_fine.wave_type = "BANDS"
    wave_fine.bands_direction = "Z"
    wave_fine.location = (-1160, -640)
    nt.links.new(obj_vec, wave_fine.inputs[0])
    _set_input(wave_fine, "Scale", 5.2)
    _set_input(wave_fine, "Distortion", 1.8)
    _set_input(wave_fine, "Detail", 2.0)
    bed_fine = _get_output(wave_fine, ("Fac", "Factor"))

    vor_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock.feature = "F1"
    vor_rock.location = (-1160, -880)
    nt.links.new(obj_vec, vor_rock.inputs[0])
    _set_input(vor_rock, "Scale", 22.0)
    rock_grain = _get_output(vor_rock, "Distance")

    _, strata_t = _mix_float(nt, 0.30, bed_main, bed_fine, loc=(-860, -480))
    _, col_bed_1 = _mix_rgba(
        nt,
        strata_t,
        _linear_rgba("#322E2A"),   # dark alpine shale
        _linear_rgba("#585147"),   # weathered grey-brown sandstone
        loc=(-600, -480),
    )
    thin_lam = _map_range(nt, bed_fine, 0.78, 0.96, 0.0, 0.40, clamp=True, loc=(-600, -680))
    _, col_bedrock = _mix_rgba(nt, thin_lam, col_bed_1, _linear_rgba("#6E665A"), loc=(-320, -480))

    _, col_final = _mix_rgba(nt, alluv_fac, col_bedrock, _linear_rgba("alluvium_wall"), loc=(120, 140))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.88)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.16)

    _, bump_h = _mix_float(nt, 0.38, strata_t, rock_grain, loc=(120, -360))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (380, -360)
    _set_input(bump, "Strength", 0.14)
    _set_input(bump, "Distance", 0.018)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 3. ARCHITECTURAL URBAN & INDUSTRIAL MATERIALS (WITH ANIMATED CITY WINDOWS)
# =============================================================================

def _build_textured_arch_mat(
    name: str,
    col_dark_hex: str,
    col_light_hex: str,
    noise_scale: float = 18.0,
    roughness: float = 0.82,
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


def build_mat_chimney_red_white() -> bpy.types.Material:
    """Procedural horizontal red-white aviation warning striped smokestack material."""
    mat, nt, bsdf, _ = _ensure_clean_material(EXTRA_MATERIAL_NAMES["chimney_red_white"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-920, 100)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.location = (-660, 100)
    nt.links.new(_get_output(tc, "Object"), wave.inputs[0])
    _set_input(wave, "Scale", 3.6)
    _set_input(wave, "Distortion", 0.0)
    stripe = _map_range(nt, _get_output(wave, ("Fac", "Factor")), 0.48, 0.52, 0.0, 1.0, clamp=True, loc=(-400, 100))

    _, col = _mix_rgba(nt, stripe, _linear_rgba("stack_white"), _linear_rgba("stack_red"), loc=(-120, 100))
    nt.links.new(col, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.68)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.28)
    return mat


def build_mat_urban_window_emissive() -> bpy.types.Material:
    """Animated diurnal city window glass: cool reflective daytime glass -> warm golden glow in S2–S3."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["urban_window"])

    v_glow = nt.nodes.new("ShaderNodeValue")
    v_glow.name = "window_glow_val"
    v_glow.label = "window_glow"
    v_glow.location = (-860, -140)
    _keyframe_value_node_timeline(v_glow, lambda _u, atm: float(atm["window_glow"]))
    _set_all_fcurves_linear(nt.animation_data)

    # Subtle per-building/per-window brightness variation using Object coordinates
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1120, 160)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.location = (-860, 160)
    nt.links.new(_get_output(tc, "Object"), vor.inputs[0])
    _set_input(vor, "Scale", 28.0)
    win_var = _map_range(nt, _get_output(vor, "Distance"), 0.0, 0.85, 0.55, 1.25, clamp=True, loc=(-620, 160))

    # Base glass transitions from crisp dark blue-grey day glass to warm amber at night/dawn
    _, col_base = _mix_rgba(
        nt,
        v_glow.outputs[0],
        _linear_rgba("#2A3B4C"),
        _linear_rgba("#FFB54C"),
        loc=(-260, 180),
    )
    nt.links.new(col_base, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.14)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.70)
    _set_input(bsdf, ("Emission Color", "Emission"), _linear_rgba("#FFAF42"))

    # Emission strength: 0.04 in S1/S4 day -> ~2.1 in S2 dusk -> ~3.4 in S3 winter dawn smog!
    glow_scaled = _math(nt, "MULTIPLY", v_glow.outputs[0], 3.3, loc=(-420, -140))
    glow_var = _math(nt, "MULTIPLY", glow_scaled, win_var, loc=(-200, -100))
    emit_str = _math(nt, "ADD", glow_var, 0.04, loc=(40, -100))
    nt.links.new(emit_str, _get_input(bsdf, "Emission Strength"))
    return mat


# =============================================================================
# 4. ANIMATED ATMOSPHERIC SHADERS (PLUMES, SMOG, INVERSION LID & RIM)
# =============================================================================

def build_mat_plume_smoke() -> bpy.types.Material:
    """Soft edge-feathered animated industrial smoke plume (light grey S1/S4 -> denser warm soot S3)."""
    mat, nt, bsdf, _ = _ensure_clean_material(
        MATERIAL_NAMES["plume_smoke"],
        blended_alpha=True,
        shadow_transparent=True,
    )

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1380, 160)

    # Continuous billowing smoke drift along +Z / +X across Frames 1..240 (LINEAR)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.location = (-1140, 160)
    nt.links.new(_get_output(tc, "Object"), mp.inputs[0])
    mp.inputs["Scale"].default_value = (1.1, 1.1, 0.85)
    loc_in = mp.inputs["Location"]
    loc_in.default_value = (0.0, 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_in.keyframe_insert("default_value", index=2, frame=config.FRAME_START)
    loc_in.default_value = (-7.5, 0.0, -9.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_END)
    loc_in.keyframe_insert("default_value", index=2, frame=config.FRAME_END)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-860, 160)
    nt.links.new(mp.outputs[0], noise.inputs[0])
    _set_input(noise, "Scale", 1.9)
    _set_input(noise, "Detail", 5.0)
    _set_input(noise, "Roughness", 0.62)
    wisp = _get_output(noise, ("Fac", "Factor"))

    # Inversion strength shifts plume hue from clean light grey-white (S1/S4) to sooty warm amber-grey (S3)
    v_inv = nt.nodes.new("ShaderNodeValue")
    v_inv.name = "plume_inv_val"
    v_inv.location = (-1140, -180)
    _keyframe_value_node_timeline(v_inv, lambda _u, atm: float(atm["inversion_strength"]))
    _set_all_fcurves_linear(nt.animation_data)

    _, col_smoke = _mix_rgba(
        nt,
        v_inv.outputs[0],
        _linear_rgba("#D6DCE2"),   # clean buoyant daytime exhaust
        _linear_rgba("#9B866C"),   # trapped smoky amber-grey exhaust in S3
        loc=(-460, 220),
    )
    nt.links.new(col_smoke, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.94)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.05)

    # Subtle ambient self-illumination so plumes stay readable during S2/S3 dim dawn
    nt.links.new(col_smoke, _get_input(bsdf, ("Emission Color", "Emission")))
    _, emit_s = _mix_float(nt, v_inv.outputs[0], 0.14, 0.24, loc=(-120, 40))
    nt.links.new(emit_s, _get_input(bsdf, "Emission Strength"))

    # Soft gaseous edge feathering via LayerWeight.Facing (0 at grazing silhouette -> opaque core)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-860, -340)
    _set_input(lw, "Blend", 0.35)
    core_fac = _math(nt, "SUBTRACT", 1.0, _get_output(lw, "Facing"), clamp=True, loc=(-620, -340))
    wisp_mod = _map_range(nt, wisp, 0.24, 0.80, 0.42, 1.0, clamp=True, loc=(-620, -120))
    _, dens_scale = _mix_float(nt, v_inv.outputs[0], 0.56, 0.78, loc=(-620, -520))
    alpha_val = _math(
        nt,
        "MULTIPLY",
        _math(nt, "MULTIPLY", core_fac, wisp_mod, loc=(-340, -240)),
        dens_scale,
        clamp=True,
        loc=(-120, -240),
    )
    nt.links.new(alpha_val, _get_input(bsdf, "Alpha"))
    return mat


def build_mat_basin_smog() -> bpy.types.Material:
    """Animated translucent brownish-amber trapped basin smog blanket (clear S1/S4 -> thick S3)."""
    mat, nt, bsdf, _ = _ensure_clean_material(
        MATERIAL_NAMES["basin_smog"],
        blended_alpha=True,
        shadow_transparent=True,
    )

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1360, 180)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.vector_type = "POINT"
    mp.location = (-1120, 180)
    nt.links.new(_get_output(tc, "Object"), mp.inputs[0])
    loc_in = mp.inputs["Location"]
    loc_in.default_value = (0.0, 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_in.default_value = (-3.2, 0.8, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_END)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-860, 180)
    nt.links.new(mp.outputs[0], noise.inputs[0])
    _set_input(noise, "Scale", 0.65)
    _set_input(noise, "Detail", 4.0)
    _set_input(noise, "Roughness", 0.58)
    haze_n = _get_output(noise, ("Fac", "Factor"))

    # Combine smog_density + incipient inversion haze so S2 shows emerging evening mist & S3 is unmistakable!
    v_smog = nt.nodes.new("ShaderNodeValue")
    v_smog.name = "basin_smog_val"
    v_smog.location = (-1120, -180)
    _keyframe_value_node_timeline(
        v_smog,
        lambda _u, atm: max(float(atm["smog_density"]), 0.34 * float(atm["inversion_strength"])),
    )
    _set_all_fcurves_linear(nt.animation_data)

    _, col_smog = _mix_rgba(
        nt,
        haze_n,
        _linear_rgba("#9A784B"),   # warm trapped particulate smog
        _linear_rgba("#C29D6B"),   # sunlit misty amber-grey haze top
        loc=(-460, 220),
    )
    nt.links.new(col_smog, _get_input(bsdf, "Base Color"))
    nt.links.new(col_smog, _get_input(bsdf, ("Emission Color", "Emission")))
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.04)

    emit_s = _math(nt, "MULTIPLY", v_smog.outputs[0], 0.32, loc=(-120, 40))
    nt.links.new(emit_s, _get_input(bsdf, "Emission Strength"))

    # Soft wispy alpha peaking at ~0.50 in S3 so glowing city lights remain visible right through the smog!
    haze_mod = _map_range(nt, haze_n, 0.22, 0.80, 0.68, 1.0, clamp=True, loc=(-600, -100))
    alpha_val = _math(
        nt,
        "MULTIPLY",
        _math(nt, "MULTIPLY", v_smog.outputs[0], 0.52, loc=(-360, -220)),
        haze_mod,
        clamp=True,
        loc=(-120, -220),
    )
    nt.links.new(alpha_val, _get_input(bsdf, "Alpha"))
    return mat


def build_mat_inversion_lid() -> bpy.types.Material:
    """Glowing translucent warm-amber thermal inversion ceiling ('görünmez kapak', S2–S3)."""
    mat, nt, bsdf, _ = _ensure_clean_material(
        MATERIAL_NAMES["inversion_lid"],
        blended_alpha=True,
        shadow_transparent=True,
    )

    v_lid = nt.nodes.new("ShaderNodeValue")
    v_lid.name = "inversion_lid_val"
    v_lid.location = (-960, -140)
    _keyframe_value_node_timeline(v_lid, lambda _u, atm: float(atm["lid_visibility"]))
    _set_all_fcurves_linear(nt.animation_data)

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-960, 140)
    _set_input(lw, "Blend", 0.32)
    edge_glow = _map_range(nt, _get_output(lw, "Facing"), 0.0, 1.0, 0.28, 1.0, clamp=True, loc=(-680, 140))

    _, col_lid = _mix_rgba(
        nt,
        edge_glow,
        _linear_rgba("#EA7E1E"),   # warm thermal amber interior
        _linear_rgba("#FFC14D"),   # glowing bright amber rim highlight
        loc=(-340, 180),
    )
    nt.links.new(col_lid, _get_input(bsdf, "Base Color"))
    nt.links.new(col_lid, _get_input(bsdf, ("Emission Color", "Emission")))
    _set_input(bsdf, "Roughness", 0.25)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.25)

    emit_s = _math(nt, "MULTIPLY", v_lid.outputs[0], 1.15, loc=(-80, 20))
    nt.links.new(emit_s, _get_input(bsdf, "Emission Strength"))

    # Translucent glass-like barrier: max ~0.34 alpha in S3 so city/smog below stay unmistakably clear!
    alpha_raw = _math(nt, "MULTIPLY", v_lid.outputs[0], 0.34, loc=(-360, -200))
    alpha_val = _math(nt, "MULTIPLY", alpha_raw, edge_glow, clamp=True, loc=(-80, -200))
    nt.links.new(alpha_val, _get_input(bsdf, "Alpha"))
    return mat


def build_mat_inversion_rim() -> bpy.types.Material:
    """Crisp glowing amber contour perimeter outlining the thermal inversion cap at ~580 m."""
    mat, nt, bsdf, _ = _ensure_clean_material(
        MATERIAL_NAMES["inversion_rim"],
        blended_alpha=True,
        shadow_transparent=True,
    )

    v_lid = nt.nodes.new("ShaderNodeValue")
    v_lid.name = "inversion_rim_val"
    v_lid.location = (-740, -120)
    _keyframe_value_node_timeline(v_lid, lambda _u, atm: float(atm["lid_visibility"]))
    _set_all_fcurves_linear(nt.animation_data)

    _set_input(bsdf, "Base Color", _linear_rgba("#FFB028"))
    _set_input(bsdf, ("Emission Color", "Emission"), _linear_rgba("#FFB838"))
    _set_input(bsdf, "Roughness", 0.30)

    emit_s = _math(nt, "MULTIPLY", v_lid.outputs[0], 2.2, loc=(-260, -40))
    nt.links.new(emit_s, _get_input(bsdf, "Emission Strength"))
    alpha_val = _map_range(nt, v_lid.outputs[0], 0.02, 0.35, 0.0, 0.92, clamp=True, loc=(-260, -200))
    nt.links.new(alpha_val, _get_input(bsdf, "Alpha"))
    return mat


# =============================================================================
# 5. PUBLIC BUILDER & ACCESSOR API (ALL 32 CANONICAL + ALIASES)
# =============================================================================

_BUILDERS: Dict[str, Callable[[], bpy.types.Material]] = {
    MATERIAL_NAMES["terrain"]: build_mat_basin_terrain,
    MATERIAL_NAMES["walls"]: build_mat_basin_walls,
    MATERIAL_NAMES["factory_concrete"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["factory_concrete"], "#8D9094", "#ACB0B4", noise_scale=20.0, roughness=0.82, bump_strength=0.08
    ),
    EXTRA_MATERIAL_NAMES["cooling_tower"]: lambda: _build_textured_arch_mat(
        EXTRA_MATERIAL_NAMES["cooling_tower"], "#95928B", "#B5B1A8", noise_scale=16.0, roughness=0.84, bump_strength=0.09
    ),
    EXTRA_MATERIAL_NAMES["chimney_red_white"]: build_mat_chimney_red_white,
    MATERIAL_NAMES["factory_roof"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["factory_roof"], "#4C555E", "#69737D", noise_scale=24.0, roughness=0.52, metallic=0.35, bump_strength=0.06
    ),
    MATERIAL_NAMES["smokestack_red"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["smokestack_red"], "stack_red", roughness=0.62, specular=0.30, emission_strength=0.06
    ),
    MATERIAL_NAMES["smokestack_white"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["smokestack_white"], "stack_white", roughness=0.68, specular=0.25, emission_strength=0.05
    ),
    MATERIAL_NAMES["smokestack_flue"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["smokestack_flue"], "#1A1918", roughness=0.92, specular=0.08
    ),
    MATERIAL_NAMES["industrial_steel"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["industrial_steel"], "#444C56", roughness=0.45, specular=0.50, metallic=0.65
    ),
    MATERIAL_NAMES["road_asphalt"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["road_asphalt"], "#2A2E34", "#3B4047", noise_scale=42.0, roughness=0.86, bump_strength=0.07
    ),
    MATERIAL_NAMES["urban_building_a"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["urban_building_a"], "#B9B0A3", "#D2C9BC", noise_scale=22.0, roughness=0.80, bump_strength=0.06
    ),
    MATERIAL_NAMES["urban_building_b"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["urban_building_b"], "#969EA6", "#B2BAC2", noise_scale=22.0, roughness=0.78, bump_strength=0.06
    ),
    MATERIAL_NAMES["urban_roof"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["urban_roof"], "#635A52", roughness=0.84, specular=0.18
    ),
    MATERIAL_NAMES["urban_window"]: build_mat_urban_window_emissive,
    MATERIAL_NAMES["urban_park"]: lambda: _build_textured_arch_mat(
        MATERIAL_NAMES["urban_park"], "#35512B", "#527340", noise_scale=18.0, roughness=0.82, bump_strength=0.10
    ),
    MATERIAL_NAMES["plume_smoke"]: build_mat_plume_smoke,
    MATERIAL_NAMES["basin_smog"]: build_mat_basin_smog,
    MATERIAL_NAMES["inversion_lid"]: build_mat_inversion_lid,
    MATERIAL_NAMES["inversion_rim"]: build_mat_inversion_rim,
    MATERIAL_NAMES["katabatic_arrow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["katabatic_arrow"],
        "katabatic_blue",
        roughness=0.28,
        specular=0.42,
        emission_color_key="#38BDF8",
        emission_strength=0.62,
    ),
    MATERIAL_NAMES["warm_lid_arrow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["warm_lid_arrow"],
        "warm_wind_orange",
        roughness=0.30,
        specular=0.40,
        emission_color_key="#FB923C",
        emission_strength=0.60,
    ),
    # 3D T-Z Atmospheric Sounding Profile Panel (calibrated emission stays crisp at dusk/dawn S2-S3!)
    MATERIAL_NAMES["profile_backing"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_backing"],
        "#F4F6F9",
        roughness=0.92,
        specular=0.08,
        emission_color_key="#F4F6F9",
        emission_strength=0.58,
    ),
    MATERIAL_NAMES["profile_border"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_border"],
        "#182330",
        roughness=0.80,
        specular=0.12,
        emission_color_key="#182330",
        emission_strength=0.10,
    ),
    MATERIAL_NAMES["profile_grid"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_grid"],
        "#94A3B8",
        roughness=0.82,
        specular=0.10,
        emission_color_key="#94A3B8",
        emission_strength=0.42,
    ),
    MATERIAL_NAMES["profile_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_text"],
        "#111B27",
        roughness=0.75,
        specular=0.10,
        emission_color_key="#111B27",
        emission_strength=0.08,
    ),
    MATERIAL_NAMES["profile_basin_fill"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_basin_fill"],
        "#4E4942",
        roughness=0.88,
        specular=0.10,
        emission_color_key="#4E4942",
        emission_strength=0.28,
    ),
    MATERIAL_NAMES["profile_cold_pool"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_cold_pool"],
        "#7BC8F6",
        roughness=0.60,
        specular=0.15,
        emission_color_key="#7BC8F6",
        emission_strength=0.52,
        alpha=0.52,
        blended_alpha=True,
        shadow_transparent=True,
    ),
    MATERIAL_NAMES["profile_inv_band"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_inv_band"],
        "#F59E2D",
        roughness=0.55,
        specular=0.15,
        emission_color_key="#F59E2D",
        emission_strength=0.65,
        alpha=0.44,
        blended_alpha=True,
        shadow_transparent=True,
    ),
    MATERIAL_NAMES["profile_curve"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["profile_curve"],
        "#DC2626",
        roughness=0.35,
        specular=0.25,
        emission_color_key="#EF3333",
        emission_strength=0.85,
    ),
    # Educational Callout Labels (calibrated with @studio #67 sky luminances 0.56..0.87)
    MATERIAL_NAMES["label_plate"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_plate"],
        "#151E2A",
        roughness=0.90,
        specular=0.08,
        emission_color_key="#151E2A",
        emission_strength=0.06,
    ),
    MATERIAL_NAMES["label_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_text"],
        "#F8FAFC",
        roughness=0.60,
        specular=0.10,
        emission_color_key="#F8FAFC",
        emission_strength=1.00,
    ),
    MATERIAL_NAMES["label_leader"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_leader"],
        "#18222F",
        roughness=0.68,
        specular=0.15,
        emission_color_key="#18222F",
        emission_strength=0.05,
    ),
    MATERIAL_NAMES["label_anchor"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_anchor"],
        "#E86426",
        roughness=0.35,
        specular=0.35,
        emission_color_key="#E86426",
        emission_strength=0.45,
    ),
}


def build_all_materials() -> Dict[str, bpy.types.Material]:
    """Create or refresh all canonical basin simulation materials (idempotent, 0 duplicates)."""
    built: Dict[str, bpy.types.Material] = {}
    for mat_name, builder in _BUILDERS.items():
        built[mat_name] = builder()
    return built


def get_material(name: str) -> bpy.types.Material:
    """Fetch any canonical material by exact Blender name, alias, or `config.MAT_NAMES` key."""
    resolved = MATERIAL_NAMES.get(name, EXTRA_MATERIAL_NAMES.get(name, MATERIAL_ALIASES.get(name, name)))
    mat = bpy.data.materials.get(resolved)
    if mat is not None:
        return mat
    builder = _BUILDERS.get(resolved)
    if builder is not None:
        return builder()
    return _make_simple_pbr(resolved, "factory_concrete")


def assign_basin_materials(terrain_obj: Optional[bpy.types.Object] = None) -> None:
    """Bind `Mat_Basin_Terrain` (slot 0) and `Mat_Basin_Walls` (slot 1) onto `Terrain_Basin`."""
    if terrain_obj is None:
        terrain_obj = bpy.data.objects.get(config.OBJ_TERRAIN)
    if terrain_obj is None or terrain_obj.type != "MESH":
        return

    mat_terrain = get_material("terrain")
    mat_walls = get_material("walls")
    mats = terrain_obj.data.materials
    if len(mats) == 0:
        mats.append(mat_terrain)
        mats.append(mat_walls)
    elif len(mats) == 1:
        mats[0] = mat_terrain
        mats.append(mat_walls)
    else:
        mats[0] = mat_terrain
        mats[1] = mat_walls
        for idx in range(2, len(mats)):
            mats[idx] = mat_walls


def assign_scene_materials() -> Dict[str, bpy.types.Material]:
    """Build all basin materials and bind terrain/wall slots onto `Terrain_Basin` if present."""
    mats = build_all_materials()
    assign_basin_materials()
    return mats
