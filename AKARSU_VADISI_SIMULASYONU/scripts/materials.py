"""
materials.py — Blender 5.3.1 Photorealistic DEM PBR Materials & Animated Shaders.

Builds natural, high-realism physical-geography PBR materials for the
Fluvial Valley Development & Meander Simulation (AKARSU_VADISI_SIMULASYONU).

Key Blender 5.3.1 compatibility guarantees:
- All shader nodes are looked up by `node.type` (never localized UI names).
- `Principled BSDF` sockets are accessed safely via `inputs.get(...)`.
- `Material.node_tree` is reused without triggering deprecated `use_nodes` writes.
- `ShaderNodeMix` sockets are resolved by socket type / verified indices.
- `ShaderNodeAttribute` checks `"Vector"`, `"Color"`, `"Factor"` / `"Fac"`.
- `ShaderNodeMapRange(SMOOTHSTEP)` strictly enforces `from_min < from_max` and `to_min < to_max`.
- Slotted Actions F-curves are retrieved via
  `bpy_extras.anim_utils.animdata_get_channelbag_for_assigned_slot`.

Dynamic synchronized attributes consumed (populated by `erosion_deposition.py` via
native `GN_DynamicMasks` Geometry Nodes modifier on `Terrain_Block`):
- `dyn_masks` (FLOAT_VECTOR): X=erosion_mask, Y=deposition_mask, Z=floodplain_mask
- `dyn_geo`   (FLOAT_VECTOR): X=z_bedrock_wall, Y=wet_mask, Z=plug_mask
- `dyn_dem`   (FLOAT_VECTOR): X=rock_slope_mask, Y=gully_mask, Z=terrace_mask
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Tuple

import bpy

import config


# Exported canonical material mapping (aligned with config.MAT_NAMES)
MATERIAL_NAMES: Dict[str, str] = dict(config.MAT_NAMES)

# Dynamic mesh attribute names written by GN_DynamicMasks (erosion_deposition.py)
ATTR_DYN_MASKS = "dyn_masks"
ATTR_DYN_GEO = "dyn_geo"
ATTR_DYN_DEM = "dyn_dem"


# =============================================================================
# BLENDER 5.3.1 SAFE NODE & ANIMATION HELPERS
# =============================================================================

def _linear_rgba(hex_or_key: str, alpha: float = 1.0) -> Tuple[float, float, float, float]:
    """Resolve either a `config.COLORS_HEX` key or a raw `#RRGGBB` string to linear RGBA."""
    if hex_or_key in config.COLORS_HEX:
        hx = config.COLORS_HEX[hex_or_key]
    else:
        hx = hex_or_key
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
    """Force LINEAR interpolation on all keyframes of a node tree / object action."""
    for fc in _get_fcurves(anim_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def _set_input(node, names: str | Iterable[str], value) -> bool:
    """Safely set a shader node input socket by name (tries candidate names in order)."""
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.inputs.get(nm)
        if sock is not None:
            sock.default_value = value
            return True
    return False


def _get_input(node, names: str | Iterable[str]):
    """Safely fetch a shader node input socket by candidate names."""
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.inputs.get(nm)
        if sock is not None:
            return sock
    return None


def _get_output(node, names: str | Iterable[str]):
    """Safely fetch a shader node output socket by candidate names."""
    if isinstance(names, str):
        names = (names,)
    for nm in names:
        sock = node.outputs.get(nm)
        if sock is not None:
            return sock
    return node.outputs[0] if len(node.outputs) > 0 else None


def _ensure_clean_material(name: str) -> Tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.Node, bpy.types.Node]:
    """Create or reset a material cleanly, returning (mat, node_tree, bsdf, output)."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)

    # Avoid deprecated `use_nodes = True` write if node_tree already exists in Blender 5.3
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True

    nt = mat.node_tree
    # Clear stale animation data on the shader tree so rebuilds are 100% idempotent
    if nt.animation_data is not None:
        nt.animation_data_clear()

    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1100, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (760, 0)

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
    clamp_result: bool = False,
):
    """Create a Blender 4.x/5.3 safe ShaderNodeMix(data_type='RGBA') and return (node, result_socket)."""
    node = nt.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    node.clamp_factor = clamp_factor
    node.clamp_result = clamp_result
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
    """Create a Blender 4.x/5.3 safe ShaderNodeMix(data_type='FLOAT') and return (node, result_socket)."""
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
    """Create a ShaderNodeMapRange node (callers enforce ascending ranges for SMOOTHSTEP)."""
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
    """Create a ShaderNodeMath node and return its Value output socket."""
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
    roughness: float = 0.75,
    specular: float = 0.25,
    metallic: float = 0.0,
    emission_color_key: Optional[str] = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create a clean calibrated matte/scientific Principled BSDF material."""
    mat, _, bsdf, _ = _ensure_clean_material(name)
    _set_input(bsdf, "Base Color", _linear_rgba(base_color_key))
    _set_input(bsdf, "Roughness", float(roughness))
    _set_input(bsdf, ("Specular IOR Level", "Specular"), float(specular))
    _set_input(bsdf, "Metallic", float(metallic))
    if emission_strength > 0.0:
        ec = _linear_rgba(emission_color_key or base_color_key)
        _set_input(bsdf, ("Emission Color", "Emission"), ec)
        _set_input(bsdf, "Emission Strength", float(emission_strength))
    return mat


# =============================================================================
# 1. PHOTOREALISTIC TERRAIN SURFACE MATERIAL (Mat_Terrain)
# =============================================================================

def build_mat_terrain() -> bpy.types.Material:
    """Build photorealistic DEM-grade Mat_Terrain with synchronized dynamic masks.

    Layer stack (bottom -> top):
      1. Varied upland biome vegetation: deep conifer-forest green (#364E2A) in moist
         flanks & dendritic ravines (`dyn_dem.Y`), mid alpine olive (#54713F), sunlit
         drier golden-olive ridge grass (#6F7E48) on high crests, and subtle warm-olive
         river terrace benches (`dyn_dem.Z`).
      2. Two-tier slope geology driven by deformed `Geometry.Normal.Z` + `dyn_dem.X`:
         - Moderate slopes: colluvial mountain soil/scree (#65523D <-> #877054)
         - Steep V-valley cliffs & dendritic gullies: weathered grey-brown rock outcrops
           (#4B4640 <-> #766F65 with pale mineral strata & angular Voronoi fracture bump)
      3. Organic alluvial floodplain meadow (`dyn_masks.Z`): lush meadow green with
         sinuous paleochannel moisture swales & sunlit scroll-bar streaks (#5C8441 <-> #8DB366).
      4. Point bars & Stage-4 alluvial cutoff plugs (`dyn_masks.Y`, `dyn_geo.Z`):
         fine Voronoi pebble/gravel margin grading into buff river sand (#B89B6B -> #E5CA86).
      5. Slumped iron-rich clay/earth outer cut-bank scarps (`dyn_masks.X`):
         stratified dark undercut clay (#7E3211) to warm terracotta earth (#B54B1A).
      6. Wet dark alluvial silt/pebble waterline margin (`dyn_geo.Y`): low roughness damp edge.
      7. Feature-calibrated roughness & rock-amplified multi-scale geological bump.
    """
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["terrain"])

    # --- Coordinates & Deformed Surface Normals ---
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-2050, 260)
    obj_vec = _get_output(tex_coord, "Object")

    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-1820, 480)
    nt.links.new(obj_vec, sep_pos.inputs[0])
    pos_z = _get_output(sep_pos, "Z")

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-2050, -140)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-1820, -140)
    nt.links.new(_get_output(geom, "Normal"), sep_n.inputs[0])
    norm_z = _get_output(sep_n, "Z")

    # --- Dynamic Synchronized Attributes from GN_DynamicMasks ---
    attr_masks = nt.nodes.new("ShaderNodeAttribute")
    attr_masks.attribute_name = ATTR_DYN_MASKS
    attr_masks.location = (-2050, -420)
    sep_masks = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_masks.location = (-1820, -420)
    nt.links.new(_get_output(attr_masks, ("Vector", "Color")), sep_masks.inputs[0])
    raw_erosion = _get_output(sep_masks, "X")
    raw_deposition = _get_output(sep_masks, "Y")
    raw_floodplain = _get_output(sep_masks, "Z")

    attr_geo = nt.nodes.new("ShaderNodeAttribute")
    attr_geo.attribute_name = ATTR_DYN_GEO
    attr_geo.location = (-2050, -680)
    sep_geo = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_geo.location = (-1820, -680)
    nt.links.new(_get_output(attr_geo, ("Vector", "Color")), sep_geo.inputs[0])
    raw_wet = _get_output(sep_geo, "Y")
    raw_plug = _get_output(sep_geo, "Z")

    attr_dem = nt.nodes.new("ShaderNodeAttribute")
    attr_dem.attribute_name = ATTR_DYN_DEM
    attr_dem.location = (-2050, -940)
    sep_dem = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_dem.location = (-1820, -940)
    nt.links.new(_get_output(attr_dem, ("Vector", "Color")), sep_dem.inputs[0])
    raw_rock_dem = _get_output(sep_dem, "X")
    raw_gully = _get_output(sep_dem, "Y")
    raw_terrace = _get_output(sep_dem, "Z")

    # --- Multi-Scale Procedural Textures (Aerial DEM Micro-Detail) ---
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-1600, 700)
    nt.links.new(obj_vec, noise_macro.inputs[0])
    _set_input(noise_macro, "Scale", 0.48)
    _set_input(noise_macro, "Detail", 6.0)
    _set_input(noise_macro, "Roughness", 0.62)
    macro_fac = _get_output(noise_macro, ("Fac", "Factor"))

    noise_canopy = nt.nodes.new("ShaderNodeTexNoise")
    noise_canopy.location = (-1600, 440)
    nt.links.new(obj_vec, noise_canopy.inputs[0])
    _set_input(noise_canopy, "Scale", 3.6)
    _set_input(noise_canopy, "Detail", 7.0)
    _set_input(noise_canopy, "Roughness", 0.68)
    canopy_fac = _get_output(noise_canopy, ("Fac", "Factor"))

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.location = (-1600, 180)
    nt.links.new(obj_vec, noise_fine.inputs[0])
    _set_input(noise_fine, "Scale", 16.0)
    _set_input(noise_fine, "Detail", 6.0)
    _set_input(noise_fine, "Roughness", 0.64)
    fine_fac = _get_output(noise_fine, ("Fac", "Factor"))

    vor_rock = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock.feature = "F1"
    vor_rock.location = (-1600, -1080)
    nt.links.new(obj_vec, vor_rock.inputs[0])
    _set_input(vor_rock, "Scale", 16.5)
    _set_input(vor_rock, "Randomness", 0.90)
    rock_vor = _get_output(vor_rock, "Distance")

    vor_pebble = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_pebble.feature = "F1"
    vor_pebble.location = (-1600, -1320)
    nt.links.new(obj_vec, vor_pebble.inputs[0])
    _set_input(vor_pebble, "Scale", 62.0)
    _set_input(vor_pebble, "Randomness", 0.95)
    pebble_vor = _get_output(vor_pebble, "Distance")

    vor_rock_fine = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_rock_fine.feature = "F1"
    vor_rock_fine.location = (-1600, -1560)
    nt.links.new(obj_vec, vor_rock_fine.inputs[0])
    _set_input(vor_rock_fine, "Scale", 36.0)
    _set_input(vor_rock_fine, "Randomness", 0.94)
    rock_vor_fine = _get_output(vor_rock_fine, "Distance")

    noise_rock_crag = nt.nodes.new("ShaderNodeTexNoise")
    noise_rock_crag.location = (-1600, -1780)
    nt.links.new(obj_vec, noise_rock_crag.inputs[0])
    _set_input(noise_rock_crag, "Scale", 5.8)
    _set_input(noise_rock_crag, "Detail", 8.0)
    _set_input(noise_rock_crag, "Roughness", 0.72)
    _set_input(noise_rock_crag, "Distortion", 1.4)
    rock_crag_fac = _get_output(noise_rock_crag, ("Fac", "Factor"))

    # --- Layer 1: Varied Forest / Dry-Ridge / Ravine / Terrace Vegetation ---
    _, veg_mix_raw = _mix_float(nt, 0.45, macro_fac, canopy_fac, loc=(-1300, 620))
    veg_t = _map_range(nt, veg_mix_raw, 0.28, 0.74, 0.0, 1.0, loc=(-1100, 620))
    _, col_forest = _mix_rgba(
        nt,
        veg_t,
        _linear_rgba("#38502C"),   # deep conifer-olive forest shade
        _linear_rgba("#587542"),   # natural temperate upland olive
        loc=(-880, 620),
    )

    # High sunlit dry mountain ridges lift subtly toward drier golden-olive grass
    elev_dry = _map_range(nt, pos_z, 1.55, 3.25, 0.0, 0.58, clamp=True, loc=(-1300, 820))
    dry_patch = _math(nt, "MULTIPLY", elev_dry, _map_range(nt, macro_fac, 0.32, 0.72, 0.25, 1.0, loc=(-1100, 820)), loc=(-900, 820))
    _, col_upland_ridge = _mix_rgba(
        nt,
        dry_patch,
        col_forest,
        _linear_rgba("#72804A"),   # drier sunlit ridge grass/scrub
        loc=(-660, 680),
    )

    # Moist sheltered dendritic gullies deepen foliage richness
    gully_veg_fac = _map_range(nt, raw_gully, 0.12, 0.85, 0.0, 0.55, clamp=True, loc=(-1300, -880))
    _, col_upland_gully = _mix_rgba(
        nt,
        gully_veg_fac,
        col_upland_ridge,
        _linear_rgba("#2D4424"),   # deep moist ravine conifer/moss
        loc=(-460, 660),
    )

    # River terrace treads get subtle sunlit meadow-olive differentiation
    terrace_fac = _map_range(nt, raw_terrace, 0.12, 0.80, 0.0, 0.45, clamp=True, loc=(-1300, -1000))
    _, col_upland = _mix_rgba(
        nt,
        terrace_fac,
        col_upland_gully,
        _linear_rgba("#6E8D4F"),   # sunlit river terrace grass bench
        loc=(-260, 640),
    )

    # --- Layer 2: Two-Tier Colluvial Soil & Weathered Grey-Brown Rock Outcrops ---
    # Perturb Normal.Z slightly with organic noise so soil/rock lines break up naturally
    slope_jit = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", canopy_fac, 0.5, loc=(-1340, -140)), 0.10, loc=(-1140, -140))
    norm_z_mod = _math(nt, "ADD", norm_z, slope_jit, loc=(-960, -140))

    # Tier 2a: Colluvial mountain soil / scree (Normal.Z ~ 0.91 -> 0.76)
    flat_soil = _map_range(nt, norm_z_mod, 0.76, 0.92, 0.0, 1.0, clamp=True, loc=(-760, -140))
    soil_slope_fac = _math(nt, "SUBTRACT", 1.0, flat_soil, clamp=True, loc=(-560, -140))

    soil_t = _map_range(nt, fine_fac, 0.28, 0.74, 0.0, 1.0, loc=(-1080, 220))
    _, col_soil = _mix_rgba(
        nt,
        soil_t,
        _linear_rgba("#65523C"),   # dark colluvial earth
        _linear_rgba("#8A7255"),   # warm dry scree soil
        loc=(-840, 220),
    )
    _, col_step_soil = _mix_rgba(nt, soil_slope_fac, col_upland, col_soil, loc=(-60, 440))

    # Tier 2b: Weathered Grey-Brown Rock Outcrops on steep V-slopes & dendritic gully walls
    # Combine steep live Normal.Z (<0.81) with physical DEM `rock_slope_mask` (organic crag noise, zero contour rings)
    rock_jit = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", rock_crag_fac, 0.5, loc=(-1340, -280)), 0.14, loc=(-1140, -280))
    norm_z_rock = _math(nt, "ADD", norm_z, rock_jit, loc=(-960, -280))
    not_cliff = _map_range(nt, norm_z_rock, 0.64, 0.81, 0.0, 1.0, clamp=True, loc=(-760, -280))
    cliff_from_norm = _math(nt, "SUBTRACT", 1.0, not_cliff, clamp=True, loc=(-560, -280))

    rock_from_dem = _map_range(nt, raw_rock_dem, 0.48, 0.82, 0.0, 0.80, clamp=True, loc=(-960, -820))
    rock_raw = _math(nt, "MAXIMUM", cliff_from_norm, rock_from_dem, clamp=True, loc=(-380, -280))

    # Suppress upland bedrock outcrop color inside the flat alluvial floodplain
    fp_fac = _map_range(nt, raw_floodplain, 0.04, 0.86, 0.0, 1.0, clamp=True, loc=(-960, -440))
    not_fp = _math(nt, "SUBTRACT", 1.0, fp_fac, clamp=True, loc=(-560, -440))
    rock_fac = _math(nt, "MULTIPLY", rock_raw, not_fp, clamp=True, loc=(-200, -280))

    _, rock_vor_mix = _mix_float(nt, 0.45, rock_vor, rock_vor_fine, loc=(-1280, -1180))
    _, rock_tex_t = _mix_float(nt, 0.52, rock_crag_fac, rock_vor_mix, loc=(-1060, -1180))
    _, col_rock_base = _mix_rgba(
        nt,
        rock_tex_t,
        _linear_rgba("#4A453F"),   # dark weathered granite/shale outcrop
        _linear_rgba("#766E63"),   # pale grey-brown weathered limestone face
        loc=(-820, -1180),
    )
    _, col_rock = _mix_rgba(
        nt,
        _map_range(nt, fine_fac, 0.55, 0.88, 0.0, 0.35, loc=(-820, -1340)),
        col_rock_base,
        _linear_rgba("#8C8376"),   # crisp mineral edge highlights on cliff ridges
        loc=(-560, -1180),
    )
    _, col_step1 = _mix_rgba(nt, rock_fac, col_step_soil, col_rock, loc=(110, 380))

    # --- Layer 3: Organic Floodplain Meadow (`dyn_masks.Z`, pure multi-scale natural pasture noise) ---
    noise_meadow = nt.nodes.new("ShaderNodeTexNoise")
    noise_meadow.location = (-1320, 40)
    nt.links.new(obj_vec, noise_meadow.inputs[0])
    _set_input(noise_meadow, "Scale", 1.15)
    _set_input(noise_meadow, "Detail", 6.0)
    _set_input(noise_meadow, "Roughness", 0.62)
    _set_input(noise_meadow, "Distortion", 0.55)
    meadow_fac = _get_output(noise_meadow, ("Fac", "Factor"))

    _, fp_var_t = _mix_float(nt, 0.42, meadow_fac, canopy_fac, loc=(-1040, 40))
    fp_var_s = _map_range(nt, fp_var_t, 0.28, 0.74, 0.0, 1.0, loc=(-840, 40))
    _, col_fp_mid = _mix_rgba(
        nt,
        fp_var_s,
        _linear_rgba("#608643"),   # moist floodplain pasture swale
        _linear_rgba("#80A75A"),   # fertile alluvial meadow green
        loc=(-620, 40),
    )
    _, col_fp = _mix_rgba(
        nt,
        _map_range(nt, macro_fac, 0.52, 0.84, 0.0, 0.30, loc=(-620, -100)),
        col_fp_mid,
        _linear_rgba("#8EB167"),   # subtle sunlit drier pasture patch
        loc=(-380, 40),
    )
    _, col_step2 = _mix_rgba(nt, fp_fac, col_step1, col_fp, loc=(240, 320))

    # --- Layer 4: Gravel-to-Buff Sand Point Bars & Stage-4 Cutoff Plugs (`dyn_masks.Y`, `dyn_geo.Z`) ---
    dep_fac = _map_range(nt, raw_deposition, 0.04, 0.78, 0.0, 1.0, clamp=True, loc=(-960, -560))

    # Fine Voronoi gravel/sand speckle blended with organic sediment patch variation
    _, sand_grain_t = _mix_float(nt, 0.52, pebble_vor, fine_fac, loc=(-1060, -1420))
    _, sand_tex_t = _mix_float(nt, 0.35, meadow_fac, sand_grain_t, loc=(-840, -1420))
    _, col_sand_gravel = _mix_rgba(
        nt,
        sand_tex_t,
        _linear_rgba("#BFA26E"),   # river pebble & coarse sand bar margin
        _linear_rgba("#E6CB88"),   # warm sunlit buff point-bar sand
        loc=(-580, -1420),
    )
    # Crisp bright sand-bar contrast on Stage-4 alluvial cutoff plugs
    plug_boost = _map_range(nt, raw_plug, 0.15, 0.85, 0.0, 0.38, clamp=True, loc=(-840, -1580))
    _, col_sand = _mix_rgba(
        nt,
        plug_boost,
        col_sand_gravel,
        _linear_rgba("#F0DBA2"),
        loc=(-320, -1420),
    )
    _, col_step3 = _mix_rgba(nt, dep_fac, col_step2, col_sand, loc=(370, 260))

    # --- Layer 5: Slumped Iron-Rich Clay / Earth Outer Cut-Bank Scarps (`dyn_masks.X`) ---
    ero_fac = _map_range(nt, raw_erosion, 0.04, 0.74, 0.0, 1.0, clamp=True, loc=(-960, -680))
    _, scarp_tex_t = _mix_float(nt, 0.45, rock_crag_fac, fine_fac, loc=(-620, -1660))
    _, col_cutbank = _mix_rgba(
        nt,
        scarp_tex_t,
        _linear_rgba("#803312"),   # dark freshly undercut iron-rich clay
        _linear_rgba("#B64B1A"),   # sunlit eroded terracotta bank soil
        loc=(-340, -1660),
    )
    _, col_step4 = _mix_rgba(nt, ero_fac, col_step3, col_cutbank, loc=(490, 200))

    # --- Layer 6: Damp Dark Alluvial Silt/Pebble Waterline Margin (`dyn_geo.Y`) ---
    wet_fac = _map_range(nt, raw_wet, 0.08, 0.88, 0.0, 0.50, clamp=True, loc=(-320, -1820))
    _, col_final = _mix_rgba(
        nt,
        wet_fac,
        col_step4,
        _linear_rgba("#352E24"),   # wet alluvial silt & dark river pebbles
        loc=(610, 160),
    )
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # --- Dynamic Feature-Calibrated Roughness & Specular ---
    _, r1 = _mix_float(nt, soil_slope_fac, 0.80, 0.86, loc=(-40, -160))
    _, r2 = _mix_float(nt, rock_fac, r1, 0.90, loc=(110, -160))
    _, r3 = _mix_float(nt, fp_fac, r2, 0.74, loc=(240, -160))
    _, r4 = _mix_float(nt, dep_fac, r3, 0.68, loc=(370, -160))
    _, r5 = _mix_float(nt, ero_fac, r4, 0.78, loc=(490, -160))
    _, r_final = _mix_float(nt, wet_fac, r5, 0.30, loc=(610, -160))
    nt.links.new(r_final, _get_input(bsdf, "Roughness"))

    # Slightly higher specular right on damp waterline, matte natural earth elsewhere
    _, spec_final = _mix_float(nt, wet_fac, 0.22, 0.48, loc=(610, -300))
    nt.links.new(spec_final, _get_input(bsdf, ("Specular IOR Level", "Specular")))
    _set_input(bsdf, "Metallic", 0.0)

    # --- Multi-Scale Geological Micro-Bump (Amplified on Rocky Cliffs & Gravel Bars) ---
    _, soft_h = _mix_float(nt, 0.42, fine_fac, pebble_vor, loc=(120, -520))
    _, rock_h = _mix_float(nt, 0.50, rock_crag_fac, rock_vor_mix, loc=(120, -680))
    _, bump_h = _mix_float(nt, rock_fac, soft_h, rock_h, loc=(320, -560))

    # Boost bump strength dynamically on rocky outcrops & steep gullies for tactile DEM facets
    _, bump_str = _mix_float(nt, rock_fac, 0.12, 0.25, loc=(320, -740))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (540, -560)
    nt.links.new(bump_str, _get_input(bump, "Strength"))
    _set_input(bump, "Distance", 0.030)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 2. STRATIGRAPHIC BLOCK WALLS MATERIAL (Mat_Block_Walls)
# =============================================================================

def build_mat_block_walls() -> bpy.types.Material:
    """Build realistic geological cutaway Mat_Block_Walls (layered bedrock + alluvial fill)."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["block_walls"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1450, 200)
    obj_vec = _get_output(tex_coord, "Object")

    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_xyz.location = (-1220, 320)
    nt.links.new(obj_vec, sep_xyz.inputs[0])
    pos_z = _get_output(sep_xyz, "Z")

    attr_geo = nt.nodes.new("ShaderNodeAttribute")
    attr_geo.attribute_name = ATTR_DYN_GEO
    attr_geo.location = (-1450, -140)
    sep_geo = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_geo.location = (-1220, -140)
    nt.links.new(_get_output(attr_geo, ("Vector", "Color")), sep_geo.inputs[0])
    z_bedrock = _get_output(sep_geo, "X")

    # dz = Z - z_bedrock_wall (> 0 inside alluvial valley fill, <= 0 inside bedrock)
    dz = _math(nt, "SUBTRACT", pos_z, z_bedrock, loc=(-960, 140))

    # Crisp stratigraphic transition factor (0 = bedrock, 1 = alluvial valley fill)
    alluv_fac = _map_range(nt, dz, 0.004, 0.030, 0.0, 1.0, clamp=True, loc=(-700, 140))

    # Crisp dark unconformity contact seam at dz ~ 0.014 (strict ascending SMOOTHSTEP)
    seam_dist = _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", dz, 0.014, loc=(-700, -60)), loc=(-520, -60))
    seam_out = _map_range(nt, seam_dist, 0.0, 0.032, 0.0, 1.0, clamp=True, loc=(-340, -60))
    seam_fac = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, seam_out, clamp=True, loc=(-160, -60)), 0.34, loc=(0, -60))

    # --- Multi-Band Sedimentary Bedrock Texture (Shale / Sandstone / Pale Siltstone) ---
    wave_bed_main = nt.nodes.new("ShaderNodeTexWave")
    wave_bed_main.wave_type = "BANDS"
    wave_bed_main.bands_direction = "Z"
    wave_bed_main.location = (-1160, -400)
    nt.links.new(obj_vec, wave_bed_main.inputs[0])
    _set_input(wave_bed_main, "Scale", 1.65)
    _set_input(wave_bed_main, "Distortion", 1.15)
    _set_input(wave_bed_main, "Detail", 3.0)
    bed_main = _get_output(wave_bed_main, ("Fac", "Factor"))

    wave_bed_fine = nt.nodes.new("ShaderNodeTexWave")
    wave_bed_fine.wave_type = "BANDS"
    wave_bed_fine.bands_direction = "Z"
    wave_bed_fine.location = (-1160, -660)
    nt.links.new(obj_vec, wave_bed_fine.inputs[0])
    _set_input(wave_bed_fine, "Scale", 5.8)
    _set_input(wave_bed_fine, "Distortion", 1.6)
    _set_input(wave_bed_fine, "Detail", 2.0)
    bed_fine = _get_output(wave_bed_fine, ("Fac", "Factor"))

    vor_wall = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_wall.feature = "F1"
    vor_wall.location = (-1160, -900)
    nt.links.new(obj_vec, vor_wall.inputs[0])
    _set_input(vor_wall, "Scale", 22.0)
    wall_grain = _get_output(vor_wall, "Distance")

    _, bed_strata_t = _mix_float(nt, 0.30, bed_main, bed_fine, loc=(-880, -480))
    _, col_bed_1 = _mix_rgba(
        nt,
        bed_strata_t,
        _linear_rgba("#34302B"),   # dark shale bed
        _linear_rgba("#5A5349"),   # weathered grey-brown sandstone bed
        loc=(-620, -480),
    )
    thin_band = _map_range(nt, bed_fine, 0.78, 0.96, 0.0, 0.42, clamp=True, loc=(-620, -680))
    _, col_bedrock = _mix_rgba(
        nt,
        thin_band,
        col_bed_1,
        _linear_rgba("#6E665A"),   # fine pale siltstone laminae
        loc=(-340, -480),
    )

    # --- Graded Sandy-Gravel Alluvial Valley Fill Texture (#B59B72) ---
    wave_alluv = nt.nodes.new("ShaderNodeTexWave")
    wave_alluv.wave_type = "BANDS"
    wave_alluv.bands_direction = "Z"
    wave_alluv.location = (-1160, 520)
    nt.links.new(obj_vec, wave_alluv.inputs[0])
    _set_input(wave_alluv, "Scale", 8.2)
    _set_input(wave_alluv, "Distortion", 1.7)
    _set_input(wave_alluv, "Detail", 3.0)
    alluv_bands = _get_output(wave_alluv, ("Fac", "Factor"))

    vor_alluv = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_alluv.feature = "F1"
    vor_alluv.location = (-1160, 740)
    nt.links.new(obj_vec, vor_alluv.inputs[0])
    _set_input(vor_alluv, "Scale", 48.0)
    alluv_pebble = _get_output(vor_alluv, "Distance")

    _, alluv_mix_t = _mix_float(nt, 0.35, alluv_bands, alluv_pebble, loc=(-860, 540))
    _, col_alluv = _mix_rgba(
        nt,
        alluv_mix_t,
        _linear_rgba("#9E835A"),   # coarse gravelly basal alluvium
        _linear_rgba("#CCB48C"),   # sandy-silt upper alluvial laminae
        loc=(-580, 540),
    )

    # Combine Bedrock + Alluvium + Unconformity Contact Seam
    _, col_strat = _mix_rgba(nt, alluv_fac, col_bedrock, col_alluv, loc=(-120, 220))
    _, col_final = _mix_rgba(nt, seam_fac, col_strat, _linear_rgba("#24201C"), loc=(180, 220))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    _, rough_final = _mix_float(nt, alluv_fac, 0.88, 0.80, loc=(180, -40))
    nt.links.new(rough_final, _get_input(bsdf, "Roughness"))
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.16)
    _set_input(bsdf, "Metallic", 0.0)

    # Fine geological wall micro-bump (bedding planes + rock/pebble grain)
    _, bed_bump_h = _mix_float(nt, 0.40, bed_strata_t, wall_grain, loc=(20, -340))
    _, bump_h = _mix_float(nt, alluv_fac, bed_bump_h, alluv_mix_t, loc=(240, -340))
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (480, -340)
    _set_input(bump, "Strength", 0.13)
    _set_input(bump, "Distance", 0.018)
    nt.links.new(bump_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 3. ACTIVE RIVER WATER MATERIAL (Mat_Water) — FRESNEL SPECULAR & FLOWING RIPPLES
# =============================================================================

def build_mat_water() -> bpy.types.Material:
    """Build realistic Fresnel specular Mat_Water with depth absorption & 3-layer flowing ripples.

    Expects `River_Water` UVMap (`@hydro` convention):
        U = arc length in BU (0 upstream -> L downstream; scrolling -U moves ripples +X)
        V = 0..1 bank-to-bank (0.5 = deep centerline, 0/1 = shallow channel banks)
    """
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["water"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1750, 120)
    uv_sock = _get_output(tex_coord, "UV")

    # --- Beer-Lambert Style Bathymetry Color Gradient from UV.V ---
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_uv.location = (-1520, 420)
    nt.links.new(uv_sock, sep_uv.inputs[0])
    v_coord = _get_output(sep_uv, "Y")

    v_centered = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", v_coord, 2.0, loc=(-1300, 420)), 1.0, loc=(-1120, 420))
    bank_dist = _math(nt, "ABSOLUTE", v_centered, loc=(-940, 420))
    bank_sq = _math(nt, "MULTIPLY", bank_dist, bank_dist, loc=(-760, 420))
    center_depth = _math(nt, "SUBTRACT", 1.0, bank_sq, clamp=True, loc=(-580, 420))

    _, col_water_base = _mix_rgba(
        nt,
        center_depth,
        _linear_rgba("#238B9E"),   # clear turquoise shallow riffle margin
        _linear_rgba("#0A4157"),   # deep rich river teal-blue thalweg
        loc=(-320, 420),
    )

    # --- 3-Layer Animated Downstream Scrolling Ripples (LINEAR Frames 1..240) ---
    # Layer 1: Elongated streamwise current filaments (-19.0 U)
    map_a = nt.nodes.new("ShaderNodeMapping")
    map_a.vector_type = "POINT"
    map_a.location = (-1460, -40)
    nt.links.new(uv_sock, map_a.inputs[0])
    map_a.inputs["Scale"].default_value = (0.75, 4.4, 1.0)
    loc_a = map_a.inputs["Location"]
    loc_a.default_value = (0.0, 0.0, 0.0)
    loc_a.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_a.default_value = (-19.0, 0.0, 0.0)
    loc_a.keyframe_insert("default_value", index=0, frame=config.FRAME_END)

    noise_flow = nt.nodes.new("ShaderNodeTexNoise")
    noise_flow.location = (-1180, -40)
    nt.links.new(map_a.outputs[0], noise_flow.inputs[0])
    _set_input(noise_flow, "Scale", 2.4)
    _set_input(noise_flow, "Detail", 5.5)
    _set_input(noise_flow, "Roughness", 0.56)
    flow_a = _get_output(noise_flow, ("Fac", "Factor"))

    # Layer 2: Transverse interference waves (-13.0 U)
    map_b = nt.nodes.new("ShaderNodeMapping")
    map_b.vector_type = "POINT"
    map_b.location = (-1460, -340)
    nt.links.new(uv_sock, map_b.inputs[0])
    map_b.inputs["Scale"].default_value = (1.15, 2.4, 1.0)
    loc_b = map_b.inputs["Location"]
    loc_b.default_value = (0.0, 0.0, 0.0)
    loc_b.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_b.default_value = (-13.0, 0.4, 0.0)
    loc_b.keyframe_insert("default_value", index=0, frame=config.FRAME_END)

    wave_flow = nt.nodes.new("ShaderNodeTexWave")
    wave_flow.wave_type = "BANDS"
    wave_flow.bands_direction = "X"
    wave_flow.location = (-1180, -340)
    nt.links.new(map_b.outputs[0], wave_flow.inputs[0])
    _set_input(wave_flow, "Scale", 2.3)
    _set_input(wave_flow, "Distortion", 4.6)
    _set_input(wave_flow, "Detail", 3.0)
    flow_b = _get_output(wave_flow, ("Fac", "Factor"))

    # Layer 3: High-frequency capillary micro-glint sparkle (-26.0 U)
    map_c = nt.nodes.new("ShaderNodeMapping")
    map_c.vector_type = "POINT"
    map_c.location = (-1460, -640)
    nt.links.new(uv_sock, map_c.inputs[0])
    map_c.inputs["Scale"].default_value = (1.5, 3.2, 1.0)
    loc_c = map_c.inputs["Location"]
    loc_c.default_value = (0.0, 0.0, 0.0)
    loc_c.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_c.default_value = (-26.0, -0.3, 0.0)
    loc_c.keyframe_insert("default_value", index=0, frame=config.FRAME_END)

    noise_glint = nt.nodes.new("ShaderNodeTexNoise")
    noise_glint.location = (-1180, -640)
    nt.links.new(map_c.outputs[0], noise_glint.inputs[0])
    _set_input(noise_glint, "Scale", 9.5)
    _set_input(noise_glint, "Detail", 4.0)
    _set_input(noise_glint, "Roughness", 0.52)
    flow_c = _get_output(noise_glint, ("Fac", "Factor"))

    # Enforce LINEAR constant-velocity flow across all 240 frames (including hold plateaus)
    _set_all_fcurves_linear(nt.animation_data)

    # Combine macro ripples + capillary sparkle
    _, ripple_ab = _mix_float(nt, 0.36, flow_a, flow_b, loc=(-880, -180))
    _, ripple_h = _mix_float(nt, 0.24, ripple_ab, flow_c, loc=(-640, -240))

    # Subtle bright current-crest shimmer / fine aerated streaks
    shimmer_fac = _map_range(nt, ripple_ab, 0.52, 0.88, 0.0, 0.24, clamp=True, loc=(-560, 120))
    _, col_shimmer = _mix_rgba(
        nt,
        shimmer_fac,
        col_water_base,
        _linear_rgba("#64C0D2"),
        loc=(-100, 220),
    )

    # True physical Fresnel (IOR 1.333) sky-reflection lift
    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.location = (-440, 620)
    _set_input(fres, "IOR", 1.333)
    fres_fac = _map_range(nt, _get_output(fres, ("Fac", "Factor")), 0.02, 0.72, 0.0, 0.56, clamp=True, loc=(-180, 620))
    _, col_final = _mix_rgba(
        nt,
        fres_fac,
        col_shimmer,
        _linear_rgba("#9BD0E0"),   # crisp natural sky reflection tint
        loc=(240, 280),
    )
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # Glossy realistic specular water surface
    _set_input(bsdf, "Roughness", 0.065)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.72)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Coat Weight", 0.60)
    _set_input(bsdf, "Coat Roughness", 0.03)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (360, -220)
    _set_input(bump, "Strength", 0.24)
    _set_input(bump, "Distance", 0.026)
    nt.links.new(ripple_h, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 4. STAGNANT OXBOW LAKE WATER MATERIAL (Mat_Oxbow_Water)
# =============================================================================

def build_mat_oxbow_water() -> bpy.types.Material:
    """Build Mat_Oxbow_Water — glassy tranquil emerald-teal stagnant lake with shore clarity."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["oxbow_water"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1350, 140)
    uv_sock = _get_output(tex_coord, "UV")

    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_uv.location = (-1120, 340)
    nt.links.new(uv_sock, sep_uv.inputs[0])
    v_coord = _get_output(sep_uv, "Y")

    v_cent = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", v_coord, 2.0, loc=(-900, 340)), 1.0, loc=(-720, 340))
    b_dist = _math(nt, "ABSOLUTE", v_cent, loc=(-540, 340))
    c_depth = _math(nt, "SUBTRACT", 1.0, _math(nt, "MULTIPLY", b_dist, b_dist, loc=(-360, 340)), clamp=True, loc=(-180, 340))

    # Deeper tranquil emerald-teal contrasting cleanly with the brighter flowing river
    _, col_ox_base = _mix_rgba(
        nt,
        c_depth,
        _linear_rgba("#2E8B8A"),   # shallow shore clarity
        _linear_rgba("#124B52"),   # deep still oxbow basin
        loc=(40, 320),
    )

    fres = nt.nodes.new("ShaderNodeFresnel")
    fres.location = (-220, 560)
    _set_input(fres, "IOR", 1.333)
    fres_fac = _map_range(nt, _get_output(fres, ("Fac", "Factor")), 0.02, 0.72, 0.0, 0.50, clamp=True, loc=(20, 560))
    _, col_final = _mix_rgba(nt, fres_fac, col_ox_base, _linear_rgba("#96CBD0"), loc=(280, 320))
    nt.links.new(col_final, _get_input(bsdf, "Base Color"))

    # Very subtle gentle ambient breeze shimmer (clearly calmer than active river)
    map_calm = nt.nodes.new("ShaderNodeMapping")
    map_calm.vector_type = "POINT"
    map_calm.location = (-1080, -180)
    nt.links.new(uv_sock, map_calm.inputs[0])
    map_calm.inputs["Scale"].default_value = (1.6, 2.2, 1.0)
    loc_in = map_calm.inputs["Location"]
    loc_in.default_value = (0.0, 0.0, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_START)
    loc_in.default_value = (-1.8, 0.7, 0.0)
    loc_in.keyframe_insert("default_value", index=0, frame=config.FRAME_END)
    _set_all_fcurves_linear(nt.animation_data)

    noise_calm = nt.nodes.new("ShaderNodeTexNoise")
    noise_calm.location = (-780, -180)
    nt.links.new(map_calm.outputs[0], noise_calm.inputs[0])
    _set_input(noise_calm, "Scale", 3.6)
    _set_input(noise_calm, "Detail", 4.0)
    _set_input(noise_calm, "Roughness", 0.48)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (280, -180)
    _set_input(bump, "Strength", 0.042)
    _set_input(bump, "Distance", 0.015)
    nt.links.new(_get_output(noise_calm, ("Fac", "Factor")), _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    _set_input(bsdf, "Roughness", 0.055)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.72)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Coat Weight", 0.65)
    _set_input(bsdf, "Coat Roughness", 0.025)

    return mat


# =============================================================================
# 5. POINT-BAR SCROLL RIDGE & ALLUVIAL PLUG MATERIAL (Mat_PointBar_Ridge)
# =============================================================================

def build_mat_pointbar_ridge() -> bpy.types.Material:
    """Build Mat_PointBar_Ridge with matching fine gravel/sand grain for 3D scroll bars & plugs."""
    mat, nt, bsdf, _ = _ensure_clean_material(MATERIAL_NAMES["pointbar_ridge"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1080, 100)
    obj_vec = _get_output(tex_coord, "Object")

    noise_sand = nt.nodes.new("ShaderNodeTexNoise")
    noise_sand.location = (-800, 220)
    nt.links.new(obj_vec, noise_sand.inputs[0])
    _set_input(noise_sand, "Scale", 22.0)
    _set_input(noise_sand, "Detail", 5.5)
    _set_input(noise_sand, "Roughness", 0.62)
    sand_fac = _get_output(noise_sand, ("Fac", "Factor"))

    vor_peb = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_peb.feature = "F1"
    vor_peb.location = (-800, -60)
    nt.links.new(obj_vec, vor_peb.inputs[0])
    _set_input(vor_peb, "Scale", 62.0)
    _set_input(vor_peb, "Randomness", 0.95)
    peb_fac = _get_output(vor_peb, "Distance")

    _, grain_t = _mix_float(nt, 0.48, sand_fac, peb_fac, loc=(-520, 140))
    _, col_sand = _mix_rgba(
        nt,
        grain_t,
        _linear_rgba("#C2A46D"),
        _linear_rgba("#E7CC8A"),
        loc=(-260, 180),
    )
    nt.links.new(col_sand, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", 0.68)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.24)
    _set_input(bsdf, "Metallic", 0.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (240, -140)
    _set_input(bump, "Strength", 0.13)
    _set_input(bump, "Distance", 0.016)
    nt.links.new(grain_t, _get_input(bump, "Height"))
    nt.links.new(_get_output(bump, "Normal"), _get_input(bsdf, "Normal"))

    return mat


# =============================================================================
# 6. CROSS-SECTION DIAGRAM MATERIALS (Mat_CrossSection_*)
# =============================================================================

def _build_cs_stratified_mat(
    name: str,
    col_dark_hex: str,
    col_light_hex: str,
    wave_scale: float,
    roughness: float,
    emission_strength: float,
) -> bpy.types.Material:
    """Clean textbook cross-section material with subtle geological strata bands."""
    mat, nt, bsdf, _ = _ensure_clean_material(name)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-950, 120)
    obj_vec = _get_output(tex_coord, "Object")

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.location = (-680, 120)
    nt.links.new(obj_vec, wave.inputs[0])
    _set_input(wave, "Scale", wave_scale)
    _set_input(wave, "Distortion", 0.8)
    _set_input(wave, "Detail", 2.0)

    _, col = _mix_rgba(
        nt,
        _get_output(wave, ("Fac", "Factor")),
        _linear_rgba(col_dark_hex),
        _linear_rgba(col_light_hex),
        loc=(-300, 120),
    )
    nt.links.new(col, _get_input(bsdf, "Base Color"))
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, ("Specular IOR Level", "Specular"), 0.15)
    if emission_strength > 0.0:
        nt.links.new(col, _get_input(bsdf, ("Emission Color", "Emission")))
        _set_input(bsdf, "Emission Strength", emission_strength)
    return mat


# =============================================================================
# 7. PUBLIC BUILDER & ACCESSOR API
# =============================================================================

_BUILDERS = {
    MATERIAL_NAMES["terrain"]: build_mat_terrain,
    MATERIAL_NAMES["block_walls"]: build_mat_block_walls,
    MATERIAL_NAMES["water"]: build_mat_water,
    MATERIAL_NAMES["oxbow_water"]: build_mat_oxbow_water,
    MATERIAL_NAMES["pointbar_ridge"]: build_mat_pointbar_ridge,
    MATERIAL_NAMES["erosion_arrow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["erosion_arrow"],
        "erosion_arrow",
        roughness=0.35,
        specular=0.38,
        emission_color_key="#E85626",
        emission_strength=0.38,
    ),
    MATERIAL_NAMES["flow_arrow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["flow_arrow"],
        "flow_arrow",
        roughness=0.25,
        specular=0.45,
        emission_color_key="flow_arrow",
        emission_strength=0.55,
    ),
    MATERIAL_NAMES["section_line"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["section_line"],
        "section_line",
        roughness=0.35,
        specular=0.30,
        emission_color_key="section_line",
        emission_strength=0.35,
    ),
    MATERIAL_NAMES["cs_frame"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["cs_frame"],
        "cs_frame",
        roughness=0.90,
        specular=0.10,
        emission_color_key="cs_frame",
        emission_strength=0.18,
    ),
    MATERIAL_NAMES["cs_grid"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["cs_grid"],
        "cs_grid",
        roughness=0.80,
        specular=0.12,
        emission_color_key="cs_grid",
        emission_strength=0.10,
    ),
    MATERIAL_NAMES["cs_bedrock"]: lambda: _build_cs_stratified_mat(
        MATERIAL_NAMES["cs_bedrock"],
        "#3F3B36",
        "#554F48",
        wave_scale=4.5,
        roughness=0.88,
        emission_strength=0.08,
    ),
    MATERIAL_NAMES["cs_alluvium"]: lambda: _build_cs_stratified_mat(
        MATERIAL_NAMES["cs_alluvium"],
        "#A78D65",
        "#C7AF87",
        wave_scale=9.0,
        roughness=0.80,
        emission_strength=0.12,
    ),
    MATERIAL_NAMES["cs_water"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["cs_water"],
        "water_shallow",
        roughness=0.28,
        specular=0.45,
        emission_color_key="water_shallow",
        emission_strength=0.18,
    ),
    MATERIAL_NAMES["cs_stroke"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["cs_stroke"],
        "cs_stroke",
        roughness=0.72,
        specular=0.14,
    ),
    MATERIAL_NAMES["cs_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["cs_text"],
        "cs_stroke",
        roughness=0.72,
        specular=0.14,
    ),
    MATERIAL_NAMES["label_plate"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_plate"],
        "label_plate",
        roughness=0.90,
        specular=0.08,
    ),
    MATERIAL_NAMES["label_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_text"],
        "label_text",
        roughness=0.60,
        specular=0.10,
        emission_color_key="label_text",
        emission_strength=0.88,
    ),
    MATERIAL_NAMES["label_leader"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_leader"],
        "label_leader",
        roughness=0.65,
        specular=0.18,
    ),
    MATERIAL_NAMES["label_anchor"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_anchor"],
        "label_anchor",
        roughness=0.35,
        specular=0.35,
        emission_color_key="label_anchor",
        emission_strength=0.35,
    ),
}


def build_all_materials() -> Dict[str, bpy.types.Material]:
    """Create or refresh all canonical project materials and return dict keyed by material name."""
    built: Dict[str, bpy.types.Material] = {}
    for mat_name, builder in _BUILDERS.items():
        built[mat_name] = builder()
    return built


def get_material(name: str) -> bpy.types.Material:
    """Fetch a canonical material by exact Blender name or config.MAT_NAMES logical key."""
    resolved = MATERIAL_NAMES.get(name, name)
    mat = bpy.data.materials.get(resolved)
    if mat is not None:
        return mat
    builder = _BUILDERS.get(resolved)
    if builder is not None:
        return builder()
    return _make_simple_pbr(resolved, "slope_soil")


def assign_terrain_materials(terrain_obj: Optional[bpy.types.Object] = None) -> None:
    """Ensure Terrain_Block has Mat_Terrain in slot 0 and Mat_Block_Walls in slot 1."""
    if terrain_obj is None:
        terrain_obj = bpy.data.objects.get(config.OBJ_TERRAIN)
    if terrain_obj is None or terrain_obj.type != "MESH":
        return

    mat_terrain = get_material("terrain")
    mat_walls = get_material("block_walls")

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
    """Build all materials and bind Mat_Terrain / Mat_Block_Walls onto Terrain_Block if present."""
    mats = build_all_materials()
    assign_terrain_materials()
    return mats
