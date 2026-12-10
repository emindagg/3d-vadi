"""
materials.py — Museum-Grade Procedural PBR & Atmospheric Shaders for Blender 5.3.1
Project: YAGIS_FOHN_3D_TUNELI (Yamaç–Cephe–Yükselim Yağışı & Föhn Rüzgârı 3B Tüneli · COĞ.9.3.2)

Covers 100% of `config.MAT_NAMES` (44 distinct procedural materials + full alias registry):
  - `Mat_Oro_Terrain`: Doğu Karadeniz / Kaçkar coastal rainforest, organic sandy coastline,
    craggy alpine granite cliffs (steep-slope snow shedding, zero Wave contour rings),
    rain-shadow golden-ochre leeward valley, and live animated `fohn_melt_val` receding
    leeward snow cover smoothly from S1 (F1..45) to S2 (F72..120) matching `config.fohn_blend_at_frame()`.
  - `Mat_Plain_Terrain`: Central Anatolian steppe plateau, organic agricultural patchwork,
    limestone rim hills, warm rural village apron, and S3->S4 convective afternoon warming.
  - `Mat_Block_Walls`: Stratified geological cutaway walls driven by `z_bedrock` point attribute.
  - `Mat_Sea_Water` / `Mat_Sea_Cutaway`: Shadow-transparent (`LightPath.IsShadowRay -> Transparent BSDF`)
    BLENDED coastal ocean with Fresnel sheen and onshore-scrolling wind ripples.
  - Volumetric-look Clouds (`Mat_Cloud_Volumetric`, `Mat_Cloud_Base`, `Mat_Cloud_Storm_Base`),
    Scrolling Precipitation (`Mat_Rain_Streak`, `Mat_Rain_Heavy`, `Mat_Snow_Puff`),
    Airflow Ribbons & Translucent Air Masses (`Mat_Flow_*`, `Mat_Cold_Wedge_Blue`,
    `Mat_Warm_Air_Amber`, `Mat_Thermal_Updraft`): ALL `BLENDED` + shadow-transparent so clouds,
    rain curtains, and air-mass wedges NEVER cast harsh opaque shadows onto terrain below.
  - High-emission `Mat_Lightning_Glow`, `Mat_Front_Line`, `Mat_Probe_Tip`, brushed `Mat_Probe_Body`,
    self-lit 3D profile panel materials (`Mat_Panel_*`), and daylight-calibrated Turkish
    callout label materials (`Mat_Label_*`) for `#E4EEF7` sky under `AgX - Medium High Contrast`.

Public API:
  - `MATERIAL_NAMES`, `MATERIAL_ALIASES`
  - `build_all_materials() -> Dict[str, bpy.types.Material]`
  - `get_material(name: str) -> bpy.types.Material`
  - `assign_tunnel_terrain_materials(oro_obj=None, plain_obj=None) -> None`
  - `assign_scene_materials() -> Dict[str, bpy.types.Material]`
"""

from __future__ import annotations

from typing import Callable, Dict, Iterable, Optional, Sequence, Tuple

import bpy
from bpy_extras import anim_utils

import config


# =============================================================================
# 1. CANONICAL MATERIAL REGISTRY & FRIENDLY ALIASES
# =============================================================================

MATERIAL_NAMES: Dict[str, str] = dict(config.MAT_NAMES)

# Additional friendly aliases referenced across swarm briefs (#117, #119, #120, #122)
MATERIAL_ALIASES: Dict[str, str] = {
    "cloud_dark_base": MATERIAL_NAMES["cloud_base"],
    "lightning_glow": MATERIAL_NAMES["lightning_core"],
    "flow_humid_blue": MATERIAL_NAMES["flow_humid_cool"],
    "flow_fohn_hot": MATERIAL_NAMES["flow_fohn_warm"],
    "cold_wedge_blue": MATERIAL_NAMES["front_cold_wedge"],
    "warm_air_amber": MATERIAL_NAMES["front_warm_flow"],
    "front_line": MATERIAL_NAMES["front_line_glow"],
    "probe_body": MATERIAL_NAMES["probe_metal"],
    "probe_tip": MATERIAL_NAMES["probe_glow"],
    "terrain_oro": MATERIAL_NAMES["oro_terrain"],
    "terrain_plain": MATERIAL_NAMES["plain_terrain"],
    "terrain_ova": MATERIAL_NAMES["plain_terrain"],
    "walls": MATERIAL_NAMES["block_walls"],
}


# =============================================================================
# 2. BLENDER 5.3.1 SAFE NODE, COLOR & SLOTTED-ACTION HELPERS
# =============================================================================

def _rgba(color_or_hex: str | Tuple[float, float, float, float], alpha: float = 1.0) -> Tuple[float, float, float, float]:
    """Resolve palette key, hex string, or linear RGBA tuple to linear RGBA."""
    if isinstance(color_or_hex, tuple):
        if len(color_or_hex) == 4:
            return (
                float(color_or_hex[0]),
                float(color_or_hex[1]),
                float(color_or_hex[2]),
                float(color_or_hex[3]) * float(alpha),
            )
        return (float(color_or_hex[0]), float(color_or_hex[1]), float(color_or_hex[2]), float(alpha))
    if color_or_hex in config.COLORS_LINEAR:
        r, g, b, _ = config.COLORS_LINEAR[color_or_hex]
        return (r, g, b, float(alpha))
    if color_or_hex.startswith("#"):
        return config.hex_to_linear_rgba(color_or_hex, alpha=alpha)
    return config.hex_to_linear_rgba("#88929B", alpha=alpha)


def _get_action_fcurves(anim_data: Optional[bpy.types.AnimData]):
    """Blender 5.3.1 Slotted-Action-safe F-curve accessor (never relies on removed action.fcurves)."""
    if anim_data is None or anim_data.action is None:
        return []
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if cb is not None:
            return cb.fcurves
    return getattr(anim_data.action, "fcurves", [])


def _set_fcurve_interp(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> int:
    """Apply keyframe interpolation safely to all matching F-curves in Blender 5.3.1."""
    updated = 0
    for fc in _get_action_fcurves(anim_data):
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


def _keyframe_value_node(
    nt: bpy.types.NodeTree,
    val_node: bpy.types.ShaderNode,
    samples: Sequence[Tuple[int, float]],
    interpolation: str = "LINEAR",
) -> None:
    """Keyframe a ShaderNodeValue default_value cleanly across Blender 5.3.1 Slotted Actions."""
    out_sock = val_node.outputs[0]
    for frame, value in samples:
        out_sock.default_value = float(value)
        out_sock.keyframe_insert(data_path="default_value", frame=int(frame))
    _set_fcurve_interp(nt.animation_data, interpolation=interpolation, data_path_filter=val_node.name)


def _keyframe_mapping_location(
    nt: bpy.types.NodeTree,
    map_node: bpy.types.ShaderNode,
    axis_index: int,
    start_val: float,
    end_val: float,
    frame_start: int = config.FRAME_START,
    frame_end: int = config.FRAME_END,
) -> None:
    """Linearly scroll a ShaderNodeMapping Location channel from frame_start to frame_end."""
    loc_sock = map_node.inputs.get("Location")
    if loc_sock is None:
        return
    vec = [0.0, 0.0, 0.0]
    vec[axis_index] = float(start_val)
    loc_sock.default_value = tuple(vec)
    loc_sock.keyframe_insert(data_path="default_value", index=axis_index, frame=int(frame_start))
    vec[axis_index] = float(end_val)
    loc_sock.default_value = tuple(vec)
    loc_sock.keyframe_insert(data_path="default_value", index=axis_index, frame=int(frame_end))
    _set_fcurve_interp(nt.animation_data, interpolation="LINEAR", data_path_filter=map_node.name)


def _prepare_material(
    name: str,
    blended: bool = False,
    backface_culling: bool = False,
) -> Tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.ShaderNode, bpy.types.ShaderNode]:
    """Get or create material in-place, clear old nodes & animation, and return (mat, nt, bsdf, out)."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True

    nt = mat.node_tree
    nt.animation_data_clear()
    nt.nodes.clear()

    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED" if blended else "DITHERED"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = bool(backface_culling)

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    out_node.location = (900, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (420, 0)
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat, nt, bsdf, out_node


def _set_input(node: bpy.types.ShaderNode, input_name: str, value) -> None:
    """Safely assign a shader node input socket by name if present in Blender 5.3.1."""
    sock = node.inputs.get(input_name)
    if sock is not None:
        sock.default_value = value


def _attach_shadow_transparent(
    nt: bpy.types.NodeTree,
    bsdf: bpy.types.ShaderNode,
    out_node: bpy.types.ShaderNode,
) -> None:
    """Route `LightPath.IsShadowRay -> Transparent BSDF` so translucent sky/water NEVER casts dark shadows."""
    lp = nt.nodes.new("ShaderNodeLightPath")
    lp.location = (420, 320)

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (420, 180)
    _set_input(transp, "Color", (1.0, 1.0, 1.0, 1.0))

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    mix_sh.location = (700, 60)

    # Disconnect direct BSDF -> Output link before routing through shadow-transparent MixShader
    surf_in = out_node.inputs.get("Surface")
    if surf_in is not None:
        for lnk in list(surf_in.links):
            nt.links.remove(lnk)

    is_shadow = lp.outputs.get("Is Shadow Ray")
    nt.links.new(is_shadow, mix_sh.inputs[0])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out_node.inputs["Surface"])


def _attr_fac_output(attr_node: bpy.types.ShaderNode):
    """Blender 5.3.1 safe scalar output for ShaderNodeAttribute (`Factor` vs legacy `Fac`)."""
    return attr_node.outputs.get("Factor") or attr_node.outputs.get("Fac")


def _mix_rgba(
    nt: bpy.types.NodeTree,
    fac_sock,
    col_a,
    col_b,
    loc: Tuple[float, float] = (0, 0),
    clamp_factor: bool = True,
):
    """Create a Blender 5.3.1 RGBA ShaderNodeMix resolving inputs strictly by socket type."""
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MIX"
    mix.clamp_factor = bool(clamp_factor)
    mix.clamp_result = True
    mix.location = loc

    rgba_ins = [s for s in mix.inputs if s.type == "RGBA"]
    rgba_outs = [s for s in mix.outputs if s.type == "RGBA"]
    fac_in = mix.inputs[0]
    in_a, in_b = rgba_ins[0], rgba_ins[1]
    out_res = rgba_outs[0]

    if isinstance(fac_sock, (int, float)):
        fac_in.default_value = float(fac_sock)
    elif fac_sock is not None:
        nt.links.new(fac_sock, fac_in)

    if isinstance(col_a, (str, tuple)):
        in_a.default_value = _rgba(col_a)
    elif col_a is not None:
        nt.links.new(col_a, in_a)

    if isinstance(col_b, (str, tuple)):
        in_b.default_value = _rgba(col_b)
    elif col_b is not None:
        nt.links.new(col_b, in_b)

    return out_res


def _math_op(
    nt: bpy.types.NodeTree,
    operation: str,
    a,
    b=None,
    clamp: bool = False,
    loc: Tuple[float, float] = (0, 0),
):
    """Create a ShaderNodeMath with clean scalar/socket wiring."""
    node = nt.nodes.new("ShaderNodeMath")
    node.operation = operation
    node.use_clamp = bool(clamp)
    node.location = loc

    if isinstance(a, (int, float)):
        node.inputs[0].default_value = float(a)
    elif a is not None:
        nt.links.new(a, node.inputs[0])

    if b is not None:
        if isinstance(b, (int, float)):
            node.inputs[1].default_value = float(b)
        else:
            nt.links.new(b, node.inputs[1])

    return node.outputs["Value"]


def _map_range_asc(
    nt: bpy.types.NodeTree,
    val_sock,
    from_min: float,
    from_max: float,
    to_min: float = 0.0,
    to_max: float = 1.0,
    smoothstep: bool = True,
    loc: Tuple[float, float] = (0, 0),
):
    """Blender 5.3.1 safe MapRange enforcing strictly ascending `from_min < from_max` and `to_min < to_max`."""
    if not (from_min < from_max):
        raise ValueError(f"MapRange requires from_min < from_max, got ({from_min}, {from_max})")
    if not (to_min < to_max):
        raise ValueError(f"MapRange requires to_min < to_max, got ({to_min}, {to_max})")

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP" if smoothstep else "LINEAR"
    mr.clamp = True
    mr.location = loc
    mr.inputs["From Min"].default_value = float(from_min)
    mr.inputs["From Max"].default_value = float(from_max)
    mr.inputs["To Min"].default_value = float(to_min)
    mr.inputs["To Max"].default_value = float(to_max)
    if val_sock is not None:
        nt.links.new(val_sock, mr.inputs["Value"])
    return mr.outputs["Result"]


def _noise_3d(
    nt: bpy.types.NodeTree,
    vec_sock,
    scale: float = 6.0,
    detail: float = 6.0,
    roughness: float = 0.58,
    distortion: float = 0.0,
    loc: Tuple[float, float] = (0, 0),
):
    """Create a 3D ShaderNodeTexNoise and return its scalar Fac output."""
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.noise_dimensions = "3D"
    n.location = loc
    _set_input(n, "Scale", float(scale))
    _set_input(n, "Detail", float(detail))
    _set_input(n, "Roughness", float(roughness))
    _set_input(n, "Distortion", float(distortion))
    if vec_sock is not None:
        nt.links.new(vec_sock, n.inputs["Vector"])
    return n.outputs["Fac"]


def _voronoi_f1(
    nt: bpy.types.NodeTree,
    vec_sock,
    scale: float = 9.0,
    loc: Tuple[float, float] = (0, 0),
):
    """Create a 3D F1 Voronoi texture returning Distance."""
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.voronoi_dimensions = "3D"
    v.feature = "F1"
    v.location = loc
    _set_input(v, "Scale", float(scale))
    if vec_sock is not None:
        nt.links.new(vec_sock, v.inputs["Vector"])
    return v.outputs["Distance"]


def _add_bump(
    nt: bpy.types.NodeTree,
    bsdf: bpy.types.ShaderNode,
    height_sock,
    strength: float = 0.22,
    distance: float = 0.04,
    loc: Tuple[float, float] = (200, -280),
) -> None:
    """Wire a scalar height output into Principled BSDF Normal via ShaderNodeBump."""
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = loc
    _set_input(bump, "Strength", float(strength))
    _set_input(bump, "Distance", float(distance))
    nt.links.new(height_sock, bump.inputs["Height"])
    norm_in = bsdf.inputs.get("Normal")
    if norm_in is not None:
        nt.links.new(bump.outputs["Normal"], norm_in)


# =============================================================================
# 3. HERO TERRAIN & STRATIGRAPHIC WALL SHADERS
# =============================================================================

def build_mat_oro_terrain() -> bpy.types.Material:
    """Build `Mat_Oro_Terrain` for `Terrain_Orografik` (F1..120).

    Point attributes consumed from `terrain_tunnel.py`:
      - `oro_masks` (FLOAT_COLOR): R=sea_mask, G=windward_forest_mask, B=cliff_rock_mask, A=leeward_dry_mask
      - `oro_aux`   (FLOAT_VECTOR): X=alpine_crest_mask, Y=snow_potential_mask, Z=is_leeward

    Features:
      - Zero `ShaderNodeTexWave` on slopes (pure domain-distorted 3D Noise + Voronoi F1).
      - Organic coastal sand beach & translucent-ready seabed gradient.
      - Lush emerald Doğu Karadeniz temperate rainforest on windward slopes.
      - Craggy alpine granite cliffs that naturally shed snow on steep faces.
      - Live animated `fohn_melt_val` matching `config.fohn_blend_at_frame()` (0.0 at S1 F25 -> 1.0 at S2 F85):
        dramatically recedes leeward winter snow cover upward during Föhn descent while revealing
        damp freshly melted scree & warming the parched golden-ochre rain-shadow valley floor!
    """
    mat, nt, bsdf, _ = _prepare_material(MATERIAL_NAMES["oro_terrain"], blended=False)

    # Geometry & Coordinates
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1650, 200)
    obj_vec = tex_coord.outputs["Object"]

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1650, -120)
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-1450, -60)
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    pos_z = sep_pos.outputs["Z"]

    sep_norm = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_norm.location = (-1450, -240)
    nt.links.new(geom.outputs["Normal"], sep_norm.inputs["Vector"])
    norm_z = sep_norm.outputs["Z"]

    # Mesh Point Attributes
    attr_masks = nt.nodes.new("ShaderNodeAttribute")
    attr_masks.attribute_name = "oro_masks"
    attr_masks.location = (-1650, -500)
    sep_masks = nt.nodes.new("ShaderNodeSeparateColor")
    sep_masks.mode = "RGB"
    sep_masks.location = (-1450, -480)
    nt.links.new(attr_masks.outputs["Color"], sep_masks.inputs["Color"])
    sea_mask_raw = sep_masks.outputs["Red"]
    forest_mask = sep_masks.outputs["Green"]
    cliff_attr = sep_masks.outputs["Blue"]
    lee_dry_mask = attr_masks.outputs["Alpha"]

    attr_aux = nt.nodes.new("ShaderNodeAttribute")
    attr_aux.attribute_name = "oro_aux"
    attr_aux.location = (-1650, -760)
    sep_aux = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_aux.location = (-1450, -760)
    nt.links.new(attr_aux.outputs["Vector"], sep_aux.inputs["Vector"])
    crest_mask = sep_aux.outputs["X"]
    snow_pot_mask = sep_aux.outputs["Y"]
    is_leeward = sep_aux.outputs["Z"]

    # Animated Föhn Melt Controller (`fohn_melt_val` synced 1:1 to `config.fohn_blend_at_frame`)
    fohn_val = nt.nodes.new("ShaderNodeValue")
    fohn_val.name = "fohn_melt_val"
    fohn_val.label = "Fohn Melt Factor"
    fohn_val.location = (-1650, -1040)
    melt_frames = [1, 45, 48, 51, 54, 57, 60, 63, 66, 69, 72, 85, 120, 240]
    melt_samples = [(f, config.fohn_blend_at_frame(f)) for f in melt_frames]
    _keyframe_value_node(nt, fohn_val, melt_samples, interpolation="LINEAR")
    fohn_melt = fohn_val.outputs[0]

    # Multi-scale Procedural Noise & Voronoi (NO Wave nodes anywhere on terrain!)
    macro_noise = _noise_3d(nt, obj_vec, scale=1.45, detail=5.0, roughness=0.58, distortion=0.75, loc=(-1250, 420))
    canopy_noise = _noise_3d(nt, obj_vec, scale=14.0, detail=8.0, roughness=0.66, distortion=0.35, loc=(-1250, 200))
    crag_noise = _noise_3d(nt, obj_vec, scale=5.2, detail=10.0, roughness=0.68, distortion=1.25, loc=(-1250, -20))
    vor_rock = _voronoi_f1(nt, obj_vec, scale=8.5, loc=(-1250, -240))
    fine_grain = _noise_3d(nt, obj_vec, scale=28.0, detail=6.0, roughness=0.62, distortion=0.15, loc=(-1250, -440))
    coast_jit = _noise_3d(nt, obj_vec, scale=2.2, detail=4.0, roughness=0.55, distortion=0.40, loc=(-1250, 620))

    # 1. Windward Lush Doğu Karadeniz Rainforest Palette
    forest_deep = _mix_rgba(nt, canopy_noise, "#1E4A26", "#376E36", loc=(-900, 420))
    forest_sunlit = _mix_rgba(nt, macro_noise, forest_deep, "#4D8242", loc=(-700, 420))
    # Subalpine meadow brightening near timberline (Z ~ 1.4..2.2 BU)
    timber_fac = _map_range_asc(nt, pos_z, 1.35, 2.15, 0.0, 0.55, loc=(-900, 260))
    windward_col = _mix_rgba(nt, timber_fac, forest_sunlit, "#68824B", loc=(-500, 380))

    # 2. Leeward Rain-Shadow Dry Golden-Ochre Valley Palette (+ aerial texture & S2 Föhn parching)
    lee_mottle = _noise_3d(nt, obj_vec, scale=3.2, detail=6.0, roughness=0.62, distortion=1.35, loc=(-1080, 120))
    lee_dry_var = _mix_rgba(nt, lee_mottle, "#9F8454", "#C8AA6F", loc=(-900, 140))
    lee_scrub = _mix_rgba(nt, macro_noise, lee_dry_var, "#8A8450", loc=(-720, 140))
    lee_alluv = _mix_rgba(nt, fine_grain, lee_scrub, "#BFA36D", loc=(-560, 140))
    # Subtle Föhn warming/parching on leeward slopes & valley floor in S2
    fohn_parch_fac = _math_op(nt, "MULTIPLY", fohn_melt, _math_op(nt, "MULTIPLY", lee_dry_mask, 0.36, clamp=True), clamp=True, loc=(-700, -10))
    leeward_col = _mix_rgba(nt, fohn_parch_fac, lee_alluv, "#D4AC66", loc=(-400, 120))

    # Blend Windward vs Leeward across the mountain spine
    biome_col = _mix_rgba(nt, is_leeward, windward_col, leeward_col, loc=(-240, 240))

    # 3. Craggy Alpine Granite Cliffs & Warm Talus Slopes (elevation-weighted so lower leeward rills stay natural!)
    # Steepness = 1.0 - MapRange(Normal.Z, 0.50, 0.84, 0.0, 1.0)
    flatness = _map_range_asc(nt, norm_z, 0.50, 0.84, 0.0, 1.0, loc=(-1000, -340))
    steepness = _math_op(nt, "SUBTRACT", 1.0, flatness, clamp=True, loc=(-820, -340))
    # Attenuate low-elevation rill mask so rills blend gently into warm talus rather than harsh dark lines
    elev_rock_w = _map_range_asc(nt, pos_z, 0.45, 1.45, 0.28, 1.0, loc=(-1000, -480))
    cliff_elev = _math_op(nt, "MULTIPLY", cliff_attr, elev_rock_w, clamp=True, loc=(-820, -480))
    rock_jit = _math_op(nt, "MULTIPLY", _math_op(nt, "SUBTRACT", crag_noise, 0.5), 0.18, loc=(-820, -220))
    rock_mask_raw = _math_op(
        nt,
        "ADD",
        _math_op(nt, "MAXIMUM", cliff_elev, _math_op(nt, "MULTIPLY", steepness, 0.90, clamp=True), clamp=True),
        rock_jit,
        clamp=True,
        loc=(-640, -340),
    )
    rock_mask = _map_range_asc(nt, rock_mask_raw, 0.24, 0.78, 0.0, 1.0, loc=(-460, -340))

    # Alpine granite high up vs warmer weathered sandstone-talus on lower leeward escarpment
    granite_mid = _mix_rgba(nt, crag_noise, "#5C5955", "#817D76", loc=(-700, -140))
    granite_crag = _mix_rgba(nt, vor_rock, "#484541", granite_mid, loc=(-520, -140))
    talus_warm = _mix_rgba(nt, crag_noise, "#7D6F5A", "#9B8A6E", loc=(-520, -280))
    talus_blend = _math_op(
        nt,
        "MULTIPLY",
        is_leeward,
        _math_op(nt, "SUBTRACT", 1.0, _map_range_asc(nt, pos_z, 0.85, 1.85, 0.0, 1.0), clamp=True),
        clamp=True,
        loc=(-520, -420),
    )
    rock_crag = _mix_rgba(nt, talus_blend, granite_crag, talus_warm, loc=(-340, -180))
    land_with_rock = _mix_rgba(nt, rock_mask, biome_col, rock_crag, loc=(-120, 180))

    # 4. Coastline Pebble/Sand Beach & Submerged Seabed (narrow authentic Doğu Karadeniz shore, zero sawtooth!)
    coast_offset = _math_op(nt, "MULTIPLY", _math_op(nt, "SUBTRACT", coast_jit, 0.5), 0.14, loc=(-950, 620))
    sea_pert = _math_op(nt, "ADD", sea_mask_raw, coast_offset, clamp=True, loc=(-780, 620))
    sea_blend = _map_range_asc(nt, sea_pert, 0.38, 0.64, 0.0, 1.0, loc=(-600, 620))

    # Narrow natural coastal beach ribbon right around Z in [-0.04, +0.08]
    below_beach = _math_op(nt, "SUBTRACT", 1.0, _map_range_asc(nt, pos_z, 0.015, 0.095, 0.0, 1.0, loc=(-950, 780)), clamp=True)
    above_water = _math_op(nt, "MULTIPLY", _map_range_asc(nt, pos_z, -0.05, 0.01, 0.0, 1.0, loc=(-950, 920)), 0.88, clamp=True)
    beach_band = _math_op(
        nt,
        "MULTIPLY",
        _math_op(nt, "MULTIPLY", below_beach, above_water, clamp=True),
        _math_op(nt, "SUBTRACT", 1.0, is_leeward, clamp=True),
        clamp=True,
        loc=(-600, 820),
    )
    sand_col = _mix_rgba(nt, fine_grain, "#B8A47B", "#D1BF95", loc=(-420, 820))
    land_and_beach = _mix_rgba(nt, beach_band, land_with_rock, sand_col, loc=(40, 260))

    # Submerged seabed grading shallow sandy turquoise -> deep slate marine floor
    seabed_depth = _map_range_asc(nt, pos_z, -0.78, -0.02, 0.0, 1.0, loc=(-600, 980))
    seabed_col = _mix_rgba(nt, seabed_depth, "#1B3B4C", "#6A8D82", loc=(-400, 980))
    base_no_snow = _mix_rgba(nt, sea_blend, land_and_beach, seabed_col, loc=(160, 220))

    # 5. HERO ANIMATED SNOWPACK & FÖHN MELT RETREAT (S1 F25 Full -> S2 F85 Melted on Leeward!)
    # Generous S1 leeward mid-to-upper snowfield so the S1->S2 Föhn snow retreat is unmistakable!
    z_snow_jit = _math_op(nt, "ADD", pos_z, _math_op(nt, "MULTIPLY", _math_op(nt, "SUBTRACT", crag_noise, 0.5), 0.28), loc=(-1000, -640))
    lee_s1_apron = _math_op(
        nt,
        "MULTIPLY",
        is_leeward,
        _map_range_asc(nt, z_snow_jit, 0.92, 1.72, 0.0, 1.0, loc=(-820, -640)),
        clamp=True,
        loc=(-640, -640),
    )
    raw_snow_a = _math_op(nt, "MAXIMUM", snow_pot_mask, _math_op(nt, "MULTIPLY", lee_s1_apron, 0.95, clamp=True), clamp=True, loc=(-460, -640))
    raw_snow_s1 = _math_op(nt, "ADD", raw_snow_a, _math_op(nt, "MULTIPLY", crest_mask, 0.16, clamp=True), clamp=True, loc=(-300, -640))

    # Leeward Föhn melt cuts snow away everywhere on leeward side except highest summit cornice (Z > 2.60 BU)
    lee_melt_strength = _math_op(nt, "MULTIPLY", fohn_melt, is_leeward, clamp=True, loc=(-820, -860))
    cornice_shield = _map_range_asc(nt, pos_z, 2.55, 2.98, 0.0, 0.42, loc=(-820, -1000))
    melt_depth = _math_op(nt, "SUBTRACT", 0.98, cornice_shield, clamp=True, loc=(-640, -940))
    melt_cut = _math_op(nt, "MULTIPLY", lee_melt_strength, melt_depth, clamp=True, loc=(-460, -900))
    snow_remain = _math_op(nt, "SUBTRACT", raw_snow_s1, melt_cut, clamp=True, loc=(-280, -820))
    snow_after_melt = _map_range_asc(nt, snow_remain, 0.16, 0.44, 0.0, 1.0, loc=(-120, -820))

    # Steep vertical granite crags shed snow naturally (strictly ascending MapRange!)
    norm_jit = _math_op(nt, "ADD", norm_z, _math_op(nt, "MULTIPLY", _math_op(nt, "SUBTRACT", crag_noise, 0.5), 0.24), loc=(-460, -1100))
    cliff_hold = _map_range_asc(nt, norm_jit, 0.56, 0.80, 0.08, 1.0, loc=(-280, -1100))
    final_snow = _math_op(nt, "MULTIPLY", snow_after_melt, cliff_hold, clamp=True, loc=(40, -860))

    # Freshly melted leeward damp scree/earth zone right where snow retreated during S2
    snow_lost = _math_op(nt, "SUBTRACT", raw_snow_s1, snow_after_melt, clamp=True, loc=(-120, -620))
    melt_damp = _math_op(nt, "MULTIPLY", snow_lost, _math_op(nt, "MULTIPLY", lee_melt_strength, 0.48, clamp=True), clamp=True, loc=(40, -620))
    base_with_damp = _mix_rgba(nt, melt_damp, base_no_snow, "#5B4F43", loc=(180, -20))

    # Crisp sparkling alpine snow with cool sky-blue micro-crevices
    snow_col = _mix_rgba(nt, fine_grain, "#DDEAF5", "#F5F9FD", loc=(40, -1040))
    final_col = _mix_rgba(nt, final_snow, base_with_damp, snow_col, loc=(260, 120))
    nt.links.new(final_col, bsdf.inputs["Base Color"])

    # Physically calibrated Roughness (forest ~0.78, dry valley ~0.88, rock ~0.90, snow ~0.44, damp melt ~0.58)
    rough_land = _math_op(nt, "ADD", 0.76, _math_op(nt, "MULTIPLY", is_leeward, 0.11), clamp=True, loc=(-100, -240))
    rough_rock = _math_op(nt, "MAXIMUM", rough_land, _math_op(nt, "MULTIPLY", rock_mask, 0.90), clamp=True, loc=(40, -240))
    rough_damp = _math_op(nt, "SUBTRACT", rough_rock, _math_op(nt, "MULTIPLY", melt_damp, 0.28), clamp=True, loc=(160, -240))
    # Blend down to crisp 0.44 roughness on snowpack
    rough_snow_delta = _math_op(nt, "MULTIPLY", final_snow, 0.38, clamp=True)
    final_rough = _math_op(nt, "SUBTRACT", rough_damp, rough_snow_delta, clamp=True, loc=(260, -240))
    nt.links.new(final_rough, bsdf.inputs["Roughness"])

    # Subtle snow sparkle Coat Weight on snowpack only
    coat_snow = _math_op(nt, "MULTIPLY", final_snow, 0.16, clamp=True, loc=(260, -380))
    if bsdf.inputs.get("Coat Weight") is not None:
        nt.links.new(coat_snow, bsdf.inputs["Coat Weight"])
    _set_input(bsdf, "Specular IOR Level", 0.36)

    # Multi-scale Terrain Relief Bump (rockier on cliffs, softer on snow/beach)
    rock_bump_h = _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", crag_noise, 0.65), _math_op(nt, "MULTIPLY", vor_rock, 0.35), loc=(-120, -440))
    biome_bump_h = _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", canopy_noise, 0.55), _math_op(nt, "MULTIPLY", fine_grain, 0.45), loc=(-120, -520))
    bump_h = _math_op(
        nt,
        "ADD",
        _math_op(nt, "MULTIPLY", rock_bump_h, rock_mask),
        _math_op(nt, "MULTIPLY", biome_bump_h, _math_op(nt, "SUBTRACT", 1.0, rock_mask, clamp=True)),
        loc=(60, -460),
    )
    _add_bump(nt, bsdf, bump_h, strength=0.30, distance=0.05, loc=(240, -500))

    return mat


def build_mat_plain_terrain() -> bpy.types.Material:
    """Build `Mat_Plain_Terrain` for `Terrain_Ova` (F121..240: S3 Frontal & S4 Convective).

    Point attributes consumed from `terrain_tunnel.py`:
      - `plain_masks` (FLOAT_COLOR): R=steppe_mask, G=hill_rock_mask, B=agri_patch_mask, A=town_mask

    Features:
      - Zero `ShaderNodeTexWave` on plateau/plains.
      - Natural Anatolian steppe tapestry (organic noise-perturbed agricultural patches,
        weathered peripheral limestone hills, warm dusty-gravel rural town apron).
      - `convective_heat_val` shifts smoothly from cool rain-moistened frontal steppe (S3 F121..180)
        to warm sun-baked golden Anatolian afternoon plain (S4 F181..240).
    """
    mat, nt, bsdf, _ = _prepare_material(MATERIAL_NAMES["plain_terrain"], blended=False)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1500, 200)
    obj_vec = tex_coord.outputs["Object"]

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1500, -100)
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-1320, -40)
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    pos_x = sep_pos.outputs["X"]
    pos_y = sep_pos.outputs["Y"]

    sep_norm = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_norm.location = (-1320, -220)
    nt.links.new(geom.outputs["Normal"], sep_norm.inputs["Vector"])
    norm_z = sep_norm.outputs["Z"]

    attr_plain = nt.nodes.new("ShaderNodeAttribute")
    attr_plain.attribute_name = "plain_masks"
    attr_plain.location = (-1500, -460)
    sep_plain = nt.nodes.new("ShaderNodeSeparateColor")
    sep_plain.mode = "RGB"
    sep_plain.location = (-1320, -460)
    nt.links.new(attr_plain.outputs["Color"], sep_plain.inputs["Color"])
    steppe_mask = sep_plain.outputs["Red"]
    hill_rock_mask = sep_plain.outputs["Green"]
    agri_patch_mask = sep_plain.outputs["Blue"]
    town_mask = attr_plain.outputs["Alpha"]

    # Mode S3 (Frontal overcast, F121..180) vs Mode S4 (Sun-baked Kırkikindi afternoon, F181..240)
    heat_val = nt.nodes.new("ShaderNodeValue")
    heat_val.name = "convective_heat_val"
    heat_val.label = "Convective Surface Heating"
    heat_val.location = (-1500, -760)
    _keyframe_value_node(
        nt,
        heat_val,
        [(1, 0.0), (180, 0.0), (181, 1.0), (240, 1.0)],
        interpolation="CONSTANT",
    )
    conv_heat = heat_val.outputs[0]

    # Procedural domain-distorted steppe & limestone rock noises (ZERO Wave nodes!)
    macro_steppe = _noise_3d(nt, obj_vec, scale=1.35, detail=5.0, roughness=0.56, distortion=0.80, loc=(-1100, 380))
    patch_jit = _noise_3d(nt, obj_vec, scale=2.40, detail=4.0, roughness=0.55, distortion=0.65, loc=(-1100, 180))
    rock_noise = _noise_3d(nt, obj_vec, scale=6.20, detail=9.0, roughness=0.66, distortion=1.15, loc=(-1100, -40))
    vor_stone = _voronoi_f1(nt, obj_vec, scale=9.5, loc=(-1100, -260))
    fine_soil = _noise_3d(nt, obj_vec, scale=26.0, detail=6.0, roughness=0.60, distortion=0.12, loc=(-1100, -460))

    # Organic steppe & agricultural field tapestry (rich aerial Anatolian texture, zero checkerboard!)
    field_cells = _voronoi_f1(nt, obj_vec, scale=1.55, loc=(-1100, 560))
    agri_organic = _math_op(
        nt,
        "MULTIPLY",
        _math_op(
            nt,
            "ADD",
            _math_op(nt, "MULTIPLY", agri_patch_mask, 0.42),
            _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", patch_jit, 0.38), _math_op(nt, "MULTIPLY", field_cells, 0.20)),
            clamp=True,
        ),
        steppe_mask,
        clamp=True,
        loc=(-820, 260),
    )
    steppe_sage = _mix_rgba(nt, macro_steppe, "#6B7C45", "#939C5D", loc=(-820, 440))
    wheat_gold = _mix_rgba(nt, fine_soil, "#B3935B", "#CFAF6F", loc=(-820, 100))
    plain_s3_col = _mix_rgba(nt, agri_organic, steppe_sage, wheat_gold, loc=(-560, 260))

    # Radial afternoon sun-heating glow on central Anatolian steppe during S4 (F181..240)
    r2 = _math_op(
        nt,
        "ADD",
        _math_op(nt, "MULTIPLY", pos_x, pos_x),
        _math_op(nt, "MULTIPLY", pos_y, pos_y),
        loc=(-1040, -680),
    )
    r_dist = _math_op(nt, "SQRT", r2, loc=(-880, -680))
    center_warm_raw = _math_op(nt, "SUBTRACT", 1.0, _map_range_asc(nt, r_dist, 1.5, 9.5, 0.0, 1.0, loc=(-720, -680)), clamp=True)
    sunbaked_fac = _math_op(
        nt,
        "MULTIPLY",
        conv_heat,
        _math_op(nt, "ADD", 0.28, _math_op(nt, "MULTIPLY", center_warm_raw, 0.42), clamp=True),
        clamp=True,
        loc=(-540, -680),
    )
    plain_baked = _mix_rgba(nt, sunbaked_fac, plain_s3_col, "#D3A85A", loc=(-360, 220))

    # Peripheral weathered limestone-ochre plateau rim hills
    steep_hill = _math_op(nt, "SUBTRACT", 1.0, _map_range_asc(nt, norm_z, 0.72, 0.94, 0.0, 1.0, loc=(-820, -240)), clamp=True)
    hill_fac = _map_range_asc(
        nt,
        _math_op(nt, "MAXIMUM", hill_rock_mask, _math_op(nt, "MULTIPLY", steep_hill, 0.85, clamp=True), clamp=True),
        0.18,
        0.78,
        0.0,
        1.0,
        loc=(-560, -240),
    )
    hill_col = _mix_rgba(nt, rock_noise, "#7A7060", "#9E9079", loc=(-560, -60))
    hill_crag = _mix_rgba(nt, vor_stone, "#5C544B", hill_col, loc=(-380, -60))
    plain_with_hills = _mix_rgba(nt, hill_fac, plain_baked, hill_crag, loc=(-140, 140))

    # Subtle noise-feathered warm golden-earth rural settlement ground (NO hard circular disc!)
    town_apron_col = _mix_rgba(nt, fine_soil, "#A4926B", "#BCA97F", loc=(-140, -120))
    town_noise_mod = _map_range_asc(nt, patch_jit, 0.22, 0.78, 0.25, 0.95, loc=(-320, -240))
    town_blend = _math_op(nt, "MULTIPLY", _math_op(nt, "MULTIPLY", town_mask, town_noise_mod, clamp=True), 0.36, clamp=True, loc=(-140, -240))
    final_col = _mix_rgba(nt, town_blend, plain_with_hills, town_apron_col, loc=(120, 120))
    nt.links.new(final_col, bsdf.inputs["Base Color"])

    # Natural dry steppe roughness (slightly more matte in hot dry S4, gently damper in rainy S3)
    base_rough = _math_op(nt, "ADD", 0.80, _math_op(nt, "MULTIPLY", conv_heat, 0.09), clamp=True, loc=(120, -140))
    nt.links.new(base_rough, bsdf.inputs["Roughness"])
    _set_input(bsdf, "Specular IOR Level", 0.30)

    bump_h = _math_op(
        nt,
        "ADD",
        _math_op(nt, "MULTIPLY", rock_noise, hill_fac),
        _math_op(nt, "MULTIPLY", fine_soil, _math_op(nt, "SUBTRACT", 1.0, hill_fac, clamp=True)),
        loc=(40, -340),
    )
    _add_bump(nt, bsdf, bump_h, strength=0.22, distance=0.04, loc=(220, -340))

    return mat


def build_mat_block_walls() -> bpy.types.Material:
    """Build `Mat_Block_Walls` for slot 1 of both stratigraphic wind-tunnel blocks.

    Uses `z_bedrock` point attribute + `Position.Z` to separate the dark museum-grade
    stratified bedrock base (`#47433E`) from the warm ochre alluvial/soil upper mantle (`#A99372`).
    """
    mat, nt, bsdf, _ = _prepare_material(MATERIAL_NAMES["block_walls"], blended=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1100, 120)
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-900, 160)
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    pos_z = sep_pos.outputs["Z"]

    attr_bed = nt.nodes.new("ShaderNodeAttribute")
    attr_bed.attribute_name = "z_bedrock"
    attr_bed.location = (-1100, -120)
    z_bedrock = _attr_fac_output(attr_bed)

    # Organic horizontal sedimentary bedding using vertically compressed 3D Noise (no harsh barcode Wave!)
    strata_map = nt.nodes.new("ShaderNodeMapping")
    strata_map.location = (-900, -320)
    _set_input(strata_map, "Scale", (0.35, 0.35, 3.60))
    nt.links.new(geom.outputs["Position"], strata_map.inputs["Vector"])

    strata_noise = _noise_3d(nt, strata_map.outputs["Vector"], scale=1.5, detail=6.0, roughness=0.60, distortion=0.35, loc=(-660, -320))
    fine_stone = _noise_3d(nt, geom.outputs["Position"], scale=14.0, detail=7.0, roughness=0.62, distortion=0.15, loc=(-660, -540))

    # Height above bedrock horizon (`dz > 0` -> upper alluvial/soil mantle, `dz < 0` -> deep bedrock)
    dz = _math_op(nt, "SUBTRACT", pos_z, z_bedrock, loc=(-660, 60))
    dz_jit = _math_op(nt, "ADD", dz, _math_op(nt, "MULTIPLY", _math_op(nt, "SUBTRACT", strata_noise, 0.5), 0.06), loc=(-480, 60))
    sed_mask = _map_range_asc(nt, dz_jit, -0.04, +0.06, 0.0, 1.0, loc=(-280, 60))

    bedrock_col = _mix_rgba(nt, strata_noise, "#37332F", "#524D47", loc=(-360, -240))
    bedrock_detail = _mix_rgba(nt, fine_stone, bedrock_col, "#46413C", loc=(-160, -240))
    sediment_col = _mix_rgba(nt, fine_stone, "#8E7A5C", "#B59E7B", loc=(-160, 220))

    final_col = _mix_rgba(nt, sed_mask, bedrock_detail, sediment_col, loc=(120, 60))
    nt.links.new(final_col, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.90)
    _set_input(bsdf, "Specular IOR Level", 0.22)

    bump_h = _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", strata_noise, 0.55), _math_op(nt, "MULTIPLY", fine_stone, 0.45), loc=(20, -340))
    _add_bump(nt, bsdf, bump_h, strength=0.18, distance=0.03, loc=(220, -340))

    return mat


# =============================================================================
# 4. SEA WATER & HYDRO CUTAWAY SHADERS (SHADOW-TRANSPARENT BLENDED)
# =============================================================================

def build_mat_sea_water() -> bpy.types.Material:
    """Build `Mat_Sea_Water` (`sea_water` / `sea_surface`): translucent Fresnel Black Sea water
    with linearly animated onshore-moving wind ripples (`Mapping.Location.X` F1->F240)
    and `LightPath.IsShadowRay -> Transparent BSDF` so the seabed underneath stays sunlit.
    """
    mat, nt, bsdf, out_node = _prepare_material(MATERIAL_NAMES["sea_water"], blended=True, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1250, 220)
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-1040, 260)
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    pos_x = sep_pos.outputs["X"]

    # Shallow turquoise near coastline (X ~ -5.0) -> rich deep marine blue offshore (X ~ -12.0)
    near_coast = _map_range_asc(nt, pos_x, -11.5, -4.8, 0.0, 1.0, loc=(-820, 260))
    sea_depth_col = _mix_rgba(nt, near_coast, "sea_deep", "sea_shallow", loc=(-540, 260))

    # Grazing Fresnel reflection brightening + opacity boost
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-820, 40)
    _set_input(lw, "Blend", 0.24)
    fresnel = lw.outputs["Fresnel"]
    sea_col = _mix_rgba(nt, _math_op(nt, "MULTIPLY", fresnel, 0.45, clamp=True), sea_depth_col, "#7FD1E3", loc=(-260, 200))
    nt.links.new(sea_col, bsdf.inputs["Base Color"])

    # Alpha: clear enough near coast to read seabed (~0.70), richer offshore/grazing (~0.90)
    alpha_depth = _math_op(nt, "SUBTRACT", 0.86, _math_op(nt, "MULTIPLY", near_coast, 0.16), clamp=True, loc=(-540, 40))
    alpha_final = _math_op(nt, "ADD", alpha_depth, _math_op(nt, "MULTIPLY", fresnel, 0.12), clamp=True, loc=(-260, 40))
    nt.links.new(alpha_final, bsdf.inputs["Alpha"])

    _set_input(bsdf, "Roughness", 0.08)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Specular IOR Level", 0.62)
    _set_input(bsdf, "Coat Weight", 0.25)
    _set_input(bsdf, "Coat Roughness", 0.05)

    # Animated onshore-scrolling dual-scale wind ripples (drifting toward +X)
    wave_map = nt.nodes.new("ShaderNodeMapping")
    wave_map.name = "sea_wave_mapping"
    wave_map.location = (-1040, -240)
    _set_input(wave_map, "Scale", (1.6, 0.85, 1.0))
    nt.links.new(geom.outputs["Position"], wave_map.inputs["Vector"])
    _keyframe_mapping_location(nt, wave_map, axis_index=0, start_val=0.0, end_val=-5.2)

    rip_big = _noise_3d(nt, wave_map.outputs["Vector"], scale=5.5, detail=5.0, roughness=0.55, distortion=0.35, loc=(-760, -200))
    rip_fine = _noise_3d(nt, wave_map.outputs["Vector"], scale=18.0, detail=4.0, roughness=0.52, distortion=0.20, loc=(-760, -400))
    rip_mix = _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", rip_big, 0.65), _math_op(nt, "MULTIPLY", rip_fine, 0.35), loc=(-460, -280))
    _add_bump(nt, bsdf, rip_mix, strength=0.14, distance=0.025, loc=(120, -280))

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def build_mat_sea_cutaway() -> bpy.types.Material:
    """Build `Mat_Sea_Cutaway`: translucent aquarium-glass vertical cutaway edge of the coastal sea volume."""
    mat, nt, bsdf, out_node = _prepare_material(MATERIAL_NAMES["sea_cutaway"], blended=True, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-780, 120)
    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_pos.location = (-580, 120)
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])

    depth_fac = _map_range_asc(nt, sep_pos.outputs["Z"], -0.82, 0.02, 0.0, 1.0, loc=(-360, 120))
    col = _mix_rgba(nt, depth_fac, "#083650", "#1A7D9B", loc=(-120, 120))
    nt.links.new(col, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.10)
    _set_input(bsdf, "IOR", 1.333)
    _set_input(bsdf, "Alpha", 0.62)
    _set_input(bsdf, "Emission Color", _rgba("#146A87"))
    _set_input(bsdf, "Emission Strength", 0.14)

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


# =============================================================================
# 5. VOLUMETRIC-LOOK CLOUDS, SCROLLING PRECIPITATION & AIRFLOW SHADERS
# =============================================================================

def _build_cloud_mat(
    name: str,
    top_hex: str,
    bottom_hex: str,
    peak_alpha: float = 0.86,
    emission_strength: float = 0.22,
    drift_x: float = -3.6,
    noise_scale: float = 2.4,
) -> bpy.types.Material:
    """Build a soft, wispy, backlit cloud puff material with Facing-feathered edges,
    slowly billowing 3D noise, sunlit-top/cool-belly shading, and 100% shadow transparency.
    """
    mat, nt, bsdf, out_node = _prepare_material(name, blended=True, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1180, 220)
    sep_norm = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_norm.location = (-960, 260)
    nt.links.new(geom.outputs["Normal"], sep_norm.inputs["Vector"])

    # Sunlit crown vs cooler underside shading via Normal.Z
    top_fac = _map_range_asc(nt, sep_norm.outputs["Z"], -0.65, 0.72, 0.0, 1.0, loc=(-720, 260))

    # Drifting 3D billowing noise
    drift_map = nt.nodes.new("ShaderNodeMapping")
    drift_map.name = "cloud_drift_mapping"
    drift_map.location = (-960, -140)
    nt.links.new(geom.outputs["Position"], drift_map.inputs["Vector"])
    _keyframe_mapping_location(nt, drift_map, axis_index=0, start_val=0.0, end_val=drift_x)

    puff_noise = _noise_3d(nt, drift_map.outputs["Vector"], scale=noise_scale, detail=5.0, roughness=0.58, distortion=0.35, loc=(-720, -140))

    # Combine top shading + soft noise variation
    shade_mix = _math_op(nt, "ADD", _math_op(nt, "MULTIPLY", top_fac, 0.78), _math_op(nt, "MULTIPLY", puff_noise, 0.22), clamp=True, loc=(-460, 220))
    cloud_col = _mix_rgba(nt, shade_mix, bottom_hex, top_hex, loc=(-200, 220))
    nt.links.new(cloud_col, bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(cloud_col, bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", float(emission_strength))
    _set_input(bsdf, "Roughness", 0.94)
    _set_input(bsdf, "Specular IOR Level", 0.06)

    # Ultra-soft edge feathering via squared LayerWeight.Facing (0 at center -> 1 at grazing silhouette!)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-960, -400)
    _set_input(lw, "Blend", 0.36)
    edge_fall = _map_range_asc(nt, lw.outputs["Facing"], 0.08, 0.78, 0.0, 1.0, loc=(-720, -400))
    core_lin = _math_op(nt, "SUBTRACT", 1.0, edge_fall, clamp=True, loc=(-540, -400))
    core_density = _math_op(nt, "MULTIPLY", core_lin, core_lin, clamp=True, loc=(-380, -400))

    # Modulate feathered silhouette with billowing noise for painterly cumulus vapor edges
    wisp_mod = _map_range_asc(nt, puff_noise, 0.14, 0.84, 0.52, 1.0, loc=(-500, -200))
    alpha_raw = _math_op(nt, "MULTIPLY", core_density, wisp_mod, clamp=True, loc=(-220, -320))
    alpha_final = _math_op(nt, "MULTIPLY", alpha_raw, float(peak_alpha), clamp=True, loc=(-40, -320))
    nt.links.new(alpha_final, bsdf.inputs["Alpha"])

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def _build_precip_mat(
    name: str,
    col_a_hex: str,
    col_b_hex: str,
    scroll_z: float = 18.0,
    scale_xyz: Tuple[float, float, float] = (8.5, 8.5, 1.35),
    alpha_min: float = 0.20,
    alpha_max: float = 0.74,
    emission_strength: float = 0.58,
) -> bpy.types.Material:
    """Build animated falling rain-streak / snow-curtain material (`BLENDED` + shadow-transparent)."""
    mat, nt, bsdf, out_node = _prepare_material(name, blended=True, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1120, 100)

    scroll_map = nt.nodes.new("ShaderNodeMapping")
    scroll_map.name = "precip_scroll_mapping"
    scroll_map.location = (-900, 100)
    _set_input(scroll_map, "Scale", scale_xyz)
    nt.links.new(geom.outputs["Position"], scroll_map.inputs["Vector"])
    # Increasing Location.Z moves texture features downward (-Z) over time!
    _keyframe_mapping_location(nt, scroll_map, axis_index=2, start_val=0.0, end_val=scroll_z)

    streak_noise = _noise_3d(nt, scroll_map.outputs["Vector"], scale=2.2, detail=4.0, roughness=0.55, distortion=0.08, loc=(-640, 100))
    streak_mask = _map_range_asc(nt, streak_noise, 0.34, 0.76, float(alpha_min), float(alpha_max), loc=(-360, -80))

    # Gentle edge feathering on curtains/puffs
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-640, -280)
    _set_input(lw, "Blend", 0.30)
    edge_soft = _math_op(nt, "SUBTRACT", 1.0, _map_range_asc(nt, lw.outputs["Facing"], 0.45, 0.96, 0.0, 0.55, loc=(-400, -280)), clamp=True)
    alpha_out = _math_op(nt, "MULTIPLY", streak_mask, edge_soft, clamp=True, loc=(-120, -160))

    p_col = _mix_rgba(nt, streak_noise, col_a_hex, col_b_hex, loc=(-240, 140))
    nt.links.new(p_col, bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(p_col, bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", float(emission_strength))
    _set_input(bsdf, "Roughness", 0.35)
    nt.links.new(alpha_out, bsdf.inputs["Alpha"])

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def _build_airflow_ribbon_mat(
    name: str,
    col_base_hex: str,
    col_pulse_hex: str,
    scroll_axis: int = 0,
    scroll_end: float = -12.0,
    base_alpha: float = 0.88,
    emission_strength: float = 0.85,
) -> bpy.types.Material:
    """Build animated glowing meteorological airflow streamline/ribbon (`BLENDED` + shadow-transparent)."""
    mat, nt, bsdf, out_node = _prepare_material(name, blended=True, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1160, 120)

    flow_map = nt.nodes.new("ShaderNodeMapping")
    flow_map.name = "flow_pulse_mapping"
    flow_map.location = (-940, 120)
    scale_vec = [0.55, 0.55, 0.55]
    scale_vec[scroll_axis] = 1.45
    _set_input(flow_map, "Scale", tuple(scale_vec))
    nt.links.new(geom.outputs["Position"], flow_map.inputs["Vector"])
    _keyframe_mapping_location(nt, flow_map, axis_index=scroll_axis, start_val=0.0, end_val=scroll_end)

    # Smooth traveling pulse wave along streamline direction
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-700, 120)
    nt.links.new(flow_map.outputs["Vector"], sep.inputs["Vector"])
    coord_axis = (sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"])[scroll_axis]

    phase = _math_op(nt, "MULTIPLY", coord_axis, 3.14159, loc=(-520, 120))
    sin_v = _math_op(nt, "SINE", phase, loc=(-360, 120))
    pulse = _map_range_asc(nt, sin_v, -0.4, 1.0, 0.0, 1.0, loc=(-180, 120))

    col = _mix_rgba(nt, pulse, col_base_hex, col_pulse_hex, loc=(40, 180))
    nt.links.new(col, bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(col, bsdf.inputs["Emission Color"])

    em_mod = _math_op(nt, "ADD", float(emission_strength), _math_op(nt, "MULTIPLY", pulse, 0.45), loc=(40, -60))
    if bsdf.inputs.get("Emission Strength") is not None:
        nt.links.new(em_mod, bsdf.inputs["Emission Strength"])

    alpha_mod = _math_op(nt, "ADD", float(base_alpha) - 0.14, _math_op(nt, "MULTIPLY", pulse, 0.14), clamp=True, loc=(40, -220))
    nt.links.new(alpha_mod, bsdf.inputs["Alpha"])
    _set_input(bsdf, "Roughness", 0.28)
    _set_input(bsdf, "Specular IOR Level", 0.40)

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def _build_airmass_volume_mat(
    name: str,
    core_hex: str,
    rim_hex: str,
    alpha_core: float = 0.24,
    alpha_rim: float = 0.58,
    emission_strength: float = 0.42,
    scroll_z: float = 0.0,
) -> bpy.types.Material:
    """Build translucent crystal-clear Fresnel air-mass volume (cold arctic wedge / warm air overrun)."""
    mat, nt, bsdf, out_node = _prepare_material(name, blended=True, backface_culling=False)

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.location = (-780, 180)
    _set_input(lw, "Blend", 0.34)
    fresnel = lw.outputs["Fresnel"]

    col = _mix_rgba(nt, fresnel, core_hex, rim_hex, loc=(-240, 200))

    if abs(scroll_z) > 1e-4:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        geom.location = (-1040, -160)
        flow_map = nt.nodes.new("ShaderNodeMapping")
        flow_map.name = "flow_pulse_mapping"
        flow_map.location = (-840, -160)
        nt.links.new(geom.outputs["Position"], flow_map.inputs["Vector"])
        _keyframe_mapping_location(nt, flow_map, axis_index=2, start_val=0.0, end_val=scroll_z)
        shimmer = _noise_3d(nt, flow_map.outputs["Vector"], scale=1.8, detail=3.0, roughness=0.50, loc=(-560, -160))
        col = _mix_rgba(nt, _math_op(nt, "MULTIPLY", shimmer, 0.30, clamp=True), col, rim_hex, loc=(-20, 180))

    nt.links.new(col, bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(col, bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", float(emission_strength))
    # Matte atmospheric luminescence (no plastic specular triangles on air-mass volumes!)
    _set_input(bsdf, "Roughness", 0.72)
    _set_input(bsdf, "Specular IOR Level", 0.04)

    alpha_out = _map_range_asc(nt, fresnel, 0.0, 1.0, float(alpha_core), float(alpha_rim), smoothstep=False, loc=(-180, -100))
    nt.links.new(alpha_out, bsdf.inputs["Alpha"])

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def build_mat_lightning_glow() -> bpy.types.Material:
    """Build `Mat_Lightning_Glow`: blazing golden-white Cb electrical discharge bolt (no shadow cast)."""
    mat, nt, bsdf, out_node = _prepare_material(MATERIAL_NAMES["lightning_core"], blended=False, backface_culling=False)

    _set_input(bsdf, "Base Color", _rgba("#FEF9C3"))
    _set_input(bsdf, "Roughness", 0.15)
    _set_input(bsdf, "Emission Color", _rgba("lightning_yellow"))

    # Subtle electrical pulse across S4 (F181..240) peaking crisply at canonical F220
    pulse_val = nt.nodes.new("ShaderNodeValue")
    pulse_val.name = "lightning_pulse_val"
    pulse_val.label = "Lightning Intensity"
    pulse_val.location = (-160, -160)
    _keyframe_value_node(
        nt,
        pulse_val,
        [
            (1, 10.0),
            (180, 10.0),
            (195, 13.5),
            (205, 8.5),
            (215, 14.0),
            (220, 16.0),
            (226, 9.5),
            (234, 14.5),
            (240, 11.5),
        ],
        interpolation="LINEAR",
    )
    if bsdf.inputs.get("Emission Strength") is not None:
        nt.links.new(pulse_val.outputs[0], bsdf.inputs["Emission Strength"])

    _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


# =============================================================================
# 6. REUSABLE PBR PROP, PANEL & LABEL FACTORIES
# =============================================================================

def _make_simple_pbr(
    name: str,
    color_key: str,
    roughness: float = 0.65,
    metallic: float = 0.0,
    specular: float = 0.40,
    coat_weight: float = 0.0,
    emission_color_key: Optional[str] = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
    blended: bool = False,
    shadow_transparent: bool = False,
) -> bpy.types.Material:
    """Create a clean, museum-calibrated PBR or self-lit material."""
    mat, nt, bsdf, out_node = _prepare_material(name, blended=blended, backface_culling=False)
    base_rgba = _rgba(color_key, alpha=1.0)
    _set_input(bsdf, "Base Color", base_rgba)
    _set_input(bsdf, "Roughness", float(roughness))
    _set_input(bsdf, "Metallic", float(metallic))
    _set_input(bsdf, "Specular IOR Level", float(specular))
    _set_input(bsdf, "Coat Weight", float(coat_weight))
    _set_input(bsdf, "Alpha", float(alpha))
    if emission_strength > 0.0:
        em_rgba = _rgba(emission_color_key or color_key, alpha=1.0)
        _set_input(bsdf, "Emission Color", em_rgba)
        _set_input(bsdf, "Emission Strength", float(emission_strength))
    if shadow_transparent or blended:
        _attach_shadow_transparent(nt, bsdf, out_node)
    return mat


def _make_textured_prop_pbr(
    name: str,
    col_a_hex: str,
    col_b_hex: str,
    noise_scale: float = 14.0,
    roughness: float = 0.78,
    metallic: float = 0.0,
    coat_weight: float = 0.0,
    bump_strength: float = 0.14,
    per_object_var: bool = True,
    sunlit_crown_hex: Optional[str] = None,
) -> bpy.types.Material:
    """Create a tactile diorama prop material with procedural tonal grain & optional per-object variation."""
    mat, nt, bsdf, _ = _prepare_material(name, blended=False, backface_culling=False)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-960, 120)
    n_fac = _noise_3d(nt, geom.outputs["Position"], scale=noise_scale, detail=6.0, roughness=0.60, distortion=0.22, loc=(-720, 120))

    mix_fac = n_fac
    if per_object_var:
        obj_info = nt.nodes.new("ShaderNodeObjectInfo")
        obj_info.location = (-720, 320)
        mix_fac = _math_op(
            nt,
            "ADD",
            _math_op(nt, "MULTIPLY", n_fac, 0.55),
            _math_op(nt, "MULTIPLY", obj_info.outputs["Random"], 0.45),
            clamp=True,
            loc=(-480, 220),
        )

    col = _mix_rgba(nt, mix_fac, col_a_hex, col_b_hex, loc=(-240, 200))
    if sunlit_crown_hex is not None:
        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
        sep_n.location = (-480, -40)
        nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
        crown_fac = _map_range_asc(nt, sep_n.outputs["Z"], 0.15, 0.90, 0.0, 0.38, loc=(-260, -40))
        col = _mix_rgba(nt, crown_fac, col, sunlit_crown_hex, loc=(-20, 200))

    nt.links.new(col, bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", float(roughness))
    _set_input(bsdf, "Metallic", float(metallic))
    _set_input(bsdf, "Coat Weight", float(coat_weight))
    _set_input(bsdf, "Specular IOR Level", 0.36)

    if bump_strength > 0.0:
        _add_bump(nt, bsdf, n_fac, strength=bump_strength, distance=0.02, loc=(120, -200))

    return mat


# =============================================================================
# 7. COMPLETE 44-MATERIAL BUILDER DISPATCH TABLE
# =============================================================================

_BUILDERS: Dict[str, Callable[[], bpy.types.Material]] = {
    # --- Hero Terrains & Geological Cutaway Walls ---
    MATERIAL_NAMES["oro_terrain"]: build_mat_oro_terrain,
    MATERIAL_NAMES["plain_terrain"]: build_mat_plain_terrain,
    MATERIAL_NAMES["block_walls"]: build_mat_block_walls,
    # --- Coastal Sea & Surface Biome Props ---
    MATERIAL_NAMES["sea_water"]: build_mat_sea_water,
    MATERIAL_NAMES["sea_cutaway"]: build_mat_sea_cutaway,
    MATERIAL_NAMES["snow_layer"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["snow_layer"],
        "#DCEAF6",
        "#F6FAFE",
        noise_scale=22.0,
        roughness=0.42,
        coat_weight=0.16,
        bump_strength=0.12,
        per_object_var=False,
        sunlit_crown_hex="#FFFFFF",
    ),
    MATERIAL_NAMES["town_wall"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["town_wall"],
        "#DDD3C2",
        "#F2ECE0",
        noise_scale=24.0,
        roughness=0.82,
        bump_strength=0.10,
        per_object_var=True,
    ),
    MATERIAL_NAMES["town_roof"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["town_roof"],
        "#9B4026",
        "#C85B38",
        noise_scale=26.0,
        roughness=0.72,
        bump_strength=0.14,
        per_object_var=True,
    ),
    MATERIAL_NAMES["pier_wood"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["pier_wood"],
        "#553E2C",
        "#785B41",
        noise_scale=18.0,
        roughness=0.84,
        bump_strength=0.18,
        per_object_var=True,
    ),
    MATERIAL_NAMES["boat_hull"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["boat_hull"],
        "#1E4D72",
        "#E8EEF3",
        noise_scale=10.0,
        roughness=0.36,
        coat_weight=0.35,
        bump_strength=0.04,
        per_object_var=True,
    ),
    MATERIAL_NAMES["forest_lush"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["forest_lush"],
        "#204D28",
        "#3E753B",
        noise_scale=16.0,
        roughness=0.76,
        bump_strength=0.18,
        per_object_var=True,
        sunlit_crown_hex="#558F4B",
    ),
    MATERIAL_NAMES["orchard_foliage"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["orchard_foliage"],
        "#687E43",
        "#8D9E59",
        noise_scale=18.0,
        roughness=0.74,
        bump_strength=0.15,
        per_object_var=True,
        sunlit_crown_hex="#A5B369",
    ),
    MATERIAL_NAMES["tree_trunk"]: lambda: _make_textured_prop_pbr(
        MATERIAL_NAMES["tree_trunk"],
        "#3D2D21",
        "#5C4634",
        noise_scale=22.0,
        roughness=0.88,
        bump_strength=0.20,
        per_object_var=True,
    ),
    # --- Volumetric-Look Clouds & Animated Precipitation (ALL BLENDED + Shadow-Transparent) ---
    MATERIAL_NAMES["cloud_volumetric"]: lambda: _build_cloud_mat(
        MATERIAL_NAMES["cloud_volumetric"],
        top_hex="#F7FAFE",
        bottom_hex="#C6D4E3",
        peak_alpha=0.86,
        emission_strength=0.26,
        drift_x=-3.6,
        noise_scale=2.2,
    ),
    MATERIAL_NAMES["cloud_base"]: lambda: _build_cloud_mat(
        MATERIAL_NAMES["cloud_base"],
        top_hex="#92A1B2",
        bottom_hex="#5E6E80",
        peak_alpha=0.88,
        emission_strength=0.14,
        drift_x=-4.2,
        noise_scale=2.6,
    ),
    MATERIAL_NAMES["cloud_storm_base"]: lambda: _build_cloud_mat(
        MATERIAL_NAMES["cloud_storm_base"],
        top_hex="#59677A",
        bottom_hex="#344050",
        peak_alpha=0.91,
        emission_strength=0.10,
        drift_x=-2.8,
        noise_scale=2.8,
    ),
    MATERIAL_NAMES["rain_streak"]: lambda: _build_precip_mat(
        MATERIAL_NAMES["rain_streak"],
        col_a_hex="#0EA5E9",
        col_b_hex="#7DD3FC",
        scroll_z=18.0,
        scale_xyz=(8.5, 8.5, 1.35),
        alpha_min=0.22,
        alpha_max=0.74,
        emission_strength=0.60,
    ),
    MATERIAL_NAMES["rain_heavy"]: lambda: _build_precip_mat(
        MATERIAL_NAMES["rain_heavy"],
        col_a_hex="#0284C7",
        col_b_hex="#93E2FE",
        scroll_z=26.0,
        scale_xyz=(10.0, 10.0, 1.15),
        alpha_min=0.34,
        alpha_max=0.84,
        emission_strength=0.72,
    ),
    MATERIAL_NAMES["snow_puff"]: lambda: _build_precip_mat(
        MATERIAL_NAMES["snow_puff"],
        col_a_hex="#DBEAFE",
        col_b_hex="#FFFFFF",
        scroll_z=9.0,
        scale_xyz=(5.5, 5.5, 4.2),
        alpha_min=0.26,
        alpha_max=0.82,
        emission_strength=0.52,
    ),
    MATERIAL_NAMES["lightning_core"]: build_mat_lightning_glow,
    # --- Airflow Streamlines, Air-Mass Wedges, Thermals & 3D Probe ---
    MATERIAL_NAMES["flow_humid_cool"]: lambda: _build_airflow_ribbon_mat(
        MATERIAL_NAMES["flow_humid_cool"],
        col_base_hex="#0284C7",
        col_pulse_hex="#38BDF8",
        scroll_axis=0,
        scroll_end=-12.0,
        base_alpha=0.88,
        emission_strength=0.78,
    ),
    MATERIAL_NAMES["flow_fohn_warm"]: lambda: _build_airflow_ribbon_mat(
        MATERIAL_NAMES["flow_fohn_warm"],
        col_base_hex="#DC2626",
        col_pulse_hex="#FB923C",
        scroll_axis=0,
        scroll_end=-14.0,
        base_alpha=0.90,
        emission_strength=0.92,
    ),
    MATERIAL_NAMES["front_cold_wedge"]: lambda: _build_airmass_volume_mat(
        MATERIAL_NAMES["front_cold_wedge"],
        core_hex="#2563EB",
        rim_hex="#60A5FA",
        alpha_core=0.24,
        alpha_rim=0.58,
        emission_strength=0.38,
        scroll_z=0.0,
    ),
    MATERIAL_NAMES["front_warm_flow"]: lambda: _build_airmass_volume_mat(
        MATERIAL_NAMES["front_warm_flow"],
        core_hex="#F59E0B",
        rim_hex="#FCD34D",
        alpha_core=0.28,
        alpha_rim=0.62,
        emission_strength=0.46,
        scroll_z=-4.5,
    ),
    MATERIAL_NAMES["front_line_glow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["front_line_glow"],
        "#EF4444",
        roughness=0.28,
        specular=0.45,
        emission_color_key="#F97316",
        emission_strength=1.55,
        shadow_transparent=True,
    ),
    MATERIAL_NAMES["thermal_updraft"]: lambda: _build_airflow_ribbon_mat(
        MATERIAL_NAMES["thermal_updraft"],
        col_base_hex="#EA580C",
        col_pulse_hex="#FACC15",
        scroll_axis=2,
        scroll_end=-14.0,
        base_alpha=0.84,
        emission_strength=1.05,
    ),
    MATERIAL_NAMES["probe_metal"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["probe_metal"],
        "#DCE5EE",
        roughness=0.24,
        metallic=0.84,
        specular=0.55,
        coat_weight=0.25,
    ),
    MATERIAL_NAMES["probe_glow"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["probe_glow"],
        "#14B8A6",
        roughness=0.18,
        specular=0.45,
        emission_color_key="#2DD4BF",
        emission_strength=3.20,
        shadow_transparent=True,
    ),
    # --- Self-Lit 3D Cutaway Profile Panels (Cohesive Dark Technical Card vs #E4EEF7 Sky) ---
    MATERIAL_NAMES["panel_backing"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_backing"],
        "#121E2B",
        roughness=0.88,
        specular=0.08,
        emission_color_key="#121E2B",
        emission_strength=0.18,
    ),
    MATERIAL_NAMES["panel_border"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_border"],
        "#4B6580",
        roughness=0.44,
        metallic=0.32,
        specular=0.35,
        emission_color_key="#4B6580",
        emission_strength=0.30,
    ),
    MATERIAL_NAMES["panel_grid"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_grid"],
        "#334C66",
        roughness=0.80,
        specular=0.08,
        emission_color_key="#3C5875",
        emission_strength=0.52,
    ),
    MATERIAL_NAMES["panel_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_text"],
        "#F8FAFC",
        roughness=0.68,
        specular=0.10,
        emission_color_key="#F8FAFC",
        emission_strength=1.12,
    ),
    MATERIAL_NAMES["panel_silhouette"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_silhouette"],
        "#5D6E64",
        roughness=0.82,
        specular=0.12,
        emission_color_key="#62756A",
        emission_strength=0.34,
    ),
    MATERIAL_NAMES["panel_lcl_line"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_lcl_line"],
        "#38BDF8",
        roughness=0.35,
        specular=0.15,
        emission_color_key="#38BDF8",
        emission_strength=1.25,
    ),
    MATERIAL_NAMES["panel_curve_cool"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_curve_cool"],
        "#38BDF8",
        roughness=0.30,
        specular=0.15,
        emission_color_key="#38BDF8",
        emission_strength=1.35,
    ),
    MATERIAL_NAMES["panel_curve_wet"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_curve_wet"],
        "#10B981",
        roughness=0.30,
        specular=0.15,
        emission_color_key="#10B981",
        emission_strength=1.35,
    ),
    MATERIAL_NAMES["panel_curve_warm"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_curve_warm"],
        "#F97316",
        roughness=0.30,
        specular=0.15,
        emission_color_key="#F97316",
        emission_strength=1.45,
    ),
    MATERIAL_NAMES["panel_cold_fill"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_cold_fill"],
        "#2563EB",
        roughness=0.60,
        specular=0.10,
        emission_color_key="#3B82F6",
        emission_strength=0.58,
        alpha=0.50,
        blended=True,
        shadow_transparent=True,
    ),
    MATERIAL_NAMES["panel_warm_fill"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_warm_fill"],
        "#F59E0B",
        roughness=0.60,
        specular=0.10,
        emission_color_key="#FBBF24",
        emission_strength=0.62,
        alpha=0.50,
        blended=True,
        shadow_transparent=True,
    ),
    MATERIAL_NAMES["panel_rain_zone"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["panel_rain_zone"],
        "#0EA5E9",
        roughness=0.55,
        specular=0.10,
        emission_color_key="#38BDF8",
        emission_strength=0.55,
        alpha=0.45,
        blended=True,
        shadow_transparent=True,
    ),
    # --- Educational Callout Labels (Calibrated 1:1 with @studio #120 for #E4EEF7 Sky) ---
    MATERIAL_NAMES["label_plate"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_plate"],
        "#15202B",
        roughness=0.86,
        specular=0.08,
        emission_color_key="#15202B",
        emission_strength=0.12,
    ),
    MATERIAL_NAMES["label_text"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_text"],
        "#F8FAFC",
        roughness=0.62,
        specular=0.10,
        emission_color_key="#F8FAFC",
        emission_strength=1.00,
    ),
    MATERIAL_NAMES["label_leader"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_leader"],
        "#1B2836",
        roughness=0.68,
        specular=0.14,
        emission_color_key="#1B2836",
        emission_strength=0.12,
    ),
    MATERIAL_NAMES["label_anchor"]: lambda: _make_simple_pbr(
        MATERIAL_NAMES["label_anchor"],
        "#E66122",
        roughness=0.34,
        specular=0.35,
        emission_color_key="#E66122",
        emission_strength=0.72,
    ),
}


# =============================================================================
# 8. PUBLIC ENTRY POINTS
# =============================================================================

def build_all_materials() -> Dict[str, bpy.types.Material]:
    """Build or refresh all 44 canonical wind-tunnel materials idempotently (0 duplicates)."""
    built: Dict[str, bpy.types.Material] = {}
    for mat_name, builder in _BUILDERS.items():
        built[mat_name] = builder()
    return built


def get_material(name: str) -> bpy.types.Material:
    """Resolve any material by logical `config.MAT_NAMES` key, alias, or canonical `Mat_*` name."""
    resolved = MATERIAL_NAMES.get(name, MATERIAL_ALIASES.get(name, name))
    mat = bpy.data.materials.get(resolved)
    if mat is not None:
        return mat
    builder = _BUILDERS.get(resolved)
    if builder is not None:
        return builder()
    return _make_simple_pbr(resolved, "bedrock_wall")


def assign_tunnel_terrain_materials(
    oro_obj: Optional[bpy.types.Object] = None,
    plain_obj: Optional[bpy.types.Object] = None,
) -> None:
    """Bind top terrain (slot 0) and stratigraphic cutaway wall (slot 1) materials onto both blocks."""
    if oro_obj is None:
        oro_obj = bpy.data.objects.get(config.OBJ_TERRAIN_ORO)
    if plain_obj is None:
        plain_obj = bpy.data.objects.get(config.OBJ_TERRAIN_OVA)

    for obj, top_key in (
        (oro_obj, "oro_terrain"),
        (plain_obj, "plain_terrain"),
    ):
        if obj is None or obj.type != "MESH":
            continue
        m_top = get_material(top_key)
        m_wall = get_material("block_walls")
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
    """Build/refresh all 44 canonical materials and ensure both wind-tunnel terrains are bound."""
    mats = build_all_materials()
    assign_tunnel_terrain_materials()
    return mats


if __name__ == "__main__":
    built = assign_scene_materials()
    print(f"[materials] Built/verified {len(built)} canonical materials (config.MAT_NAMES keys={len(config.MAT_NAMES)}).")
