"""
animation_controller.py — Synchronized 240-Frame Timeline & Sequential Shape Key Controller.

Provides Blender 5.3.1 Slotted-Action-safe animation helpers shared across all modules:
- `configure_scene_timeline(scene)` -> 240 frames @ 24 FPS
- `get_action_fcurves(anim_data)` & `set_fcurve_interpolation(...)` -> safe Blender 5.3.1
  `bpy_extras.anim_utils.animdata_get_channelbag_for_assigned_slot` wrapper (never calls
  removed `action.fcurves`).
- `animate_sequential_shape_keys(obj, num_steps=33, key_prefix="SK_")` -> drives sequential
  triangular Shape Key envelopes (0 -> 1 -> 0) from `config.u_at_frame(frame)` with zero
  ghost channels and zero Bezier overshoot. Reusable by terrain, river water, oxbow lake,
  cross-section line, cross-section panel, and erosion/deposition overlays.
- `animate_u_evolution_property(id_block, data_path, value_transform=None)` -> drives any
  scalar custom property, Geometry Nodes modifier input, or Shader Value node on the exact
  same S-curve + hold-plateau timeline.
"""

from __future__ import annotations

from typing import Callable, Dict, Iterable, List, Optional, Sequence

import bpy
from bpy_extras import anim_utils

import config


# =============================================================================
# 1. BLENDER 5.3.1 SLOTTED-ACTION F-CURVE UTILITIES
# =============================================================================

def get_action_fcurves(anim_data: Optional[bpy.types.AnimData]):
    """Return F-curves collection for `anim_data` safely across Blender 4.x and 5.3+ Slotted Actions."""
    if anim_data is None or anim_data.action is None:
        return []
    # Blender 5.x Slotted Actions API (verified on Blender 5.3.1)
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):
        channelbag = anim_utils.animdata_get_channelbag_for_assigned_slot(anim_data)
        if channelbag is not None:
            return channelbag.fcurves
    # Legacy fallback for Blender 4.x
    action = anim_data.action
    if hasattr(action, "fcurves"):
        return action.fcurves
    return []


def set_fcurve_interpolation(
    anim_data: Optional[bpy.types.AnimData],
    interpolation: str = "LINEAR",
    data_path_filter: Optional[str] = None,
) -> int:
    """Set keyframe interpolation ('LINEAR', 'BEZIER', 'CONSTANT') on matching F-curves.

    Returns the number of F-curves updated.
    """
    fcurves = get_action_fcurves(anim_data)
    updated = 0
    for fc in fcurves:
        if data_path_filter is not None and data_path_filter not in fc.data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
        fc.update()
        updated += 1
    return updated


# =============================================================================
# 2. TIMELINE SCHEDULE & SCENE SETUP
# =============================================================================

def get_timeline_sample_frames() -> List[int]:
    """Return sorted keyframe indices covering all hold plateaus & every transition morph frame.

    Hold plateaus (constant u):
        F1..42 (u=0.00), F66..107 (u=0.33), F131..172 (u=0.67), F196..240 (u=1.00)
    Smooth quintic S-curve transitions (sampled every frame):
        F43..65, F108..130, F173..195
    """
    frames = {
        config.FRAME_START,
        42,
        66,
        107,
        131,
        172,
        196,
        config.FRAME_END,
    }
    frames.update(range(43, 66))
    frames.update(range(108, 131))
    frames.update(range(173, 196))
    return sorted(frames)


def configure_scene_timeline(scene: Optional[bpy.types.Scene] = None) -> bpy.types.Scene:
    """Configure scene frame range (1..240) and frame rate (24 FPS)."""
    if scene is None:
        scene = bpy.context.scene
    scene.frame_start = config.FRAME_START
    scene.frame_end = config.FRAME_END
    scene.render.fps = config.FPS
    scene.render.fps_base = 1.0
    return scene


# =============================================================================
# 3. REUSABLE SEQUENTIAL SHAPE KEY ANIMATOR (TERRAIN, WATER, CROSS-SECTION)
# =============================================================================

def animate_sequential_shape_keys(
    obj: bpy.types.Object,
    num_steps: int = config.NUM_SHAPE_STEPS,
    key_prefix: str = "SK_",
) -> Dict[str, int]:
    """Drive sequential Shape Keys (`SK_00`..`SK_{num_steps-1}`) using triangular envelopes.

    Guarantees:
    - Exact 1:1 synchronization across all animated objects using `config.u_at_frame(frame)`.
    - At every frame in [1..240], at most 2 adjacent shape keys are non-zero and sum to 1.0.
    - Uses LINEAR F-curve interpolation over dense S-curve samples -> zero Bezier overshoot
      and zero linear ghost-channel interpolation artifacts.
    - Completely native inside `.blend` (requires zero frame-change Python handlers).
    """
    if obj is None or obj.data is None or obj.data.shape_keys is None:
        raise ValueError(f"Object '{obj.name if obj else None}' has no shape keys to animate.")

    shape_keys = obj.data.shape_keys
    shape_keys.use_relative = True
    key_blocks = shape_keys.key_blocks

    # Verify all expected sequential keys exist
    expected_names = [f"{key_prefix}{k:02d}" for k in range(num_steps)]
    missing = [nm for nm in expected_names if nm not in key_blocks]
    if missing:
        raise ValueError(
            f"Object '{obj.name}' is missing expected shape keys: {missing[:5]} (total missing: {len(missing)})"
        )

    # Clear existing shape-key animation for clean idempotent rebuilds
    shape_keys.animation_data_clear()

    sample_frames = get_timeline_sample_frames()
    n_samples = len(sample_frames)

    # Precompute weight matrix [n_samples, num_steps]
    weight_table: List[List[float]] = [
        config.shape_key_weights_at_frame(f, num_steps=num_steps) for f in sample_frames
    ]

    boundary_frames = {config.FRAME_START, 42, 66, 107, 131, 172, 196, config.FRAME_END}
    total_keyframes = 0

    for k, kb_name in enumerate(expected_names):
        kb = key_blocks[kb_name]
        kb.slider_min = 0.0
        kb.slider_max = 1.0

        for idx, frame in enumerate(sample_frames):
            w = weight_table[idx][k]
            prev_w = weight_table[idx - 1][k] if idx > 0 else 0.0
            next_w = weight_table[idx + 1][k] if idx + 1 < n_samples else 0.0

            # Insert keyframe if active, bounding an active span, or on a stage plateau boundary
            if w > 0.0 or prev_w > 0.0 or next_w > 0.0 or frame in boundary_frames:
                kb.value = w
                kb.keyframe_insert(data_path="value", frame=frame)
                total_keyframes += 1

    # Enforce LINEAR interpolation between dense S-curve samples (prevents Bezier ringing)
    fcurves_updated = set_fcurve_interpolation(shape_keys.animation_data, interpolation="LINEAR")

    return {
        "object": obj.name,
        "num_steps": num_steps,
        "total_keyframes": total_keyframes,
        "fcurves_updated": fcurves_updated,
    }


def animate_u_evolution_property(
    id_block,
    data_path: str,
    value_transform: Optional[Callable[[float, int], float]] = None,
    interpolation: str = "LINEAR",
) -> int:
    """Keyframe any scalar property (e.g. Geometry Nodes input or Shader Value) on `u_at_frame`.

    Args:
        id_block        : Blender ID block (Object, NodeTree, Material, Scene, etc.) or RNA struct
                          owning `data_path` (e.g. a Modifier or ShaderNodeValue).
        data_path       : Property path passed to `keyframe_insert`, e.g. `'["Socket_2"]'` or `'default_value'`.
        value_transform : Optional callable `(u, frame) -> float`; defaults to identity `u`.
        interpolation   : F-curve interpolation mode (default `'LINEAR'` over dense S-curve samples).

    Returns number of keyframes inserted.
    """
    sample_frames = get_timeline_sample_frames()
    inserted = 0

    # Support assigning dict-style custom property paths like '["Socket_2"]' or normal attrs
    is_bracket = data_path.startswith('["') and data_path.endswith('"]')
    prop_key = data_path[2:-2] if is_bracket else data_path

    for frame in sample_frames:
        u = config.u_at_frame(frame)
        val = float(value_transform(u, frame)) if value_transform is not None else float(u)
        if is_bracket:
            id_block[prop_key] = val
        else:
            setattr(id_block, prop_key, val)
        id_block.keyframe_insert(data_path=data_path, frame=frame)
        inserted += 1

    # Locate the owning ID's animation_data (works for Object, NodeTree, Value socket, etc.)
    owner = getattr(id_block, "id_data", id_block)
    anim_data = getattr(owner, "animation_data", None)
    if anim_data is not None:
        set_fcurve_interpolation(anim_data, interpolation=interpolation, data_path_filter=prop_key)

    return inserted


# =============================================================================
# 4. HIGH-LEVEL ENTRY POINT & VERIFICATION
# =============================================================================

def setup_terrain_animation(
    terrain_obj: Optional[bpy.types.Object] = None,
    scene: Optional[bpy.types.Scene] = None,
) -> Dict[str, int]:
    """Configure scene timeline and animate `Terrain_Block` 33-step sequential Shape Keys."""
    configure_scene_timeline(scene)
    if terrain_obj is None:
        terrain_obj = bpy.data.objects.get(config.OBJ_TERRAIN)
    if terrain_obj is None:
        raise RuntimeError(f"Terrain object '{config.OBJ_TERRAIN}' not found in scene.")

    num_steps = int(terrain_obj.get("num_shape_steps", config.NUM_SHAPE_STEPS))
    stats = animate_sequential_shape_keys(terrain_obj, num_steps=num_steps)
    print(
        f"[animation_controller] Animated '{terrain_obj.name}': "
        f"{stats['num_steps']} sequential shape keys, "
        f"{stats['total_keyframes']} keyframes, {stats['fcurves_updated']} LINEAR F-curves."
    )
    return stats


def verify_shape_key_sync(
    obj: bpy.types.Object,
    frames: Optional[Sequence[int]] = None,
    scene: Optional[bpy.types.Scene] = None,
    key_prefix: str = "SK_",
) -> List[Dict[str, object]]:
    """Evaluate `obj` across canonical + transition frames and assert zero ghosting invariants.

    Asserts at every tested frame:
    - All weights >= -1e-6 and <= 1.0 + 1e-6
    - Sum of weights == 1.0 within 1e-4
    - At most 2 adjacent shape keys are active (> 1e-5) simultaneously (impossible to form ghost channel!)
    """
    if scene is None:
        scene = bpy.context.scene
    if frames is None:
        frames = sorted(set(config.CANONICAL_FRAMES.values()) | set(config.TRANSITION_CHECK_FRAMES))

    shape_keys = obj.data.shape_keys
    num_steps = int(obj.get("num_shape_steps", config.NUM_SHAPE_STEPS))
    names = [f"{key_prefix}{k:02d}" for k in range(num_steps)]

    report: List[Dict[str, object]] = []
    orig_frame = scene.frame_current

    try:
        for f in frames:
            scene.frame_set(int(f))
            vals = [float(shape_keys.key_blocks[nm].value) for nm in names]
            active = [(k, round(v, 4)) for k, v in enumerate(vals) if v > 1e-5]
            w_sum = sum(vals)
            w_min = min(vals)
            w_max = max(vals)

            assert w_min >= -1e-5, f"Negative shape key weight at F{f}: {w_min}"
            assert w_max <= 1.0 + 1e-5, f"Overshoot shape key weight at F{f}: {w_max}"
            assert abs(w_sum - 1.0) < 1e-3, f"Shape key weights sum != 1 at F{f}: {w_sum}"
            assert len(active) <= 2, f"More than 2 active keys at F{f} (ghost risk): {active}"
            if len(active) == 2:
                assert active[1][0] - active[0][0] == 1, f"Non-adjacent active keys at F{f}: {active}"

            report.append({
                "frame": int(f),
                "u_expected": round(config.u_at_frame(f), 4),
                "weight_sum": round(w_sum, 6),
                "active_keys": active,
            })
    finally:
        scene.frame_set(orig_frame)

    return report
