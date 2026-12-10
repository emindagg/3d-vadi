/**
 * overlays3d.js — Live Synchronized 3D Geomorphological Overlays,
 * Animated Flow Chevrons, Lateral Cut-Bank Erosion Arrows, Draped A–A' Section Ribbon,
 * 3D Discovery Feedback Rings, and 3D-to-2D Hotspot Projection.
 *
 * Coordinate convention:
 *   Geomorphic (sim_meta.json): X in [-10, +10] (flow -X -> +X), Y in [-7, +7], Z = elevation
 *   Three.js world (Y-up):      wx = gx, wy = gz, wz = -gy  (strictly right-handed, det = +1)
 */

import * as THREE from 'three';

export function geoToWorld(gx, gy, gz, target = new THREE.Vector3()) {
  return target.set(gx, gz, -gy);
}

export function worldToGeo(wx, wy, wz) {
  return { x: wx, y: -wz, z: wy };
}

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function smoothstep(edge0, edge1, x) {
  const t = clamp((x - edge0) / Math.max(edge1 - edge0, 1e-6), 0, 1);
  return t * t * (3 - 2 * t);
}

function lerpAngle(a, b, t) {
  let diff = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return a + diff * t;
}

// =============================================================================
// 1. PROCEDURAL 3D OVERLAY GEOMETRIES (Chevron, Erosion Vector Arrow, Badge)
// =============================================================================

/**
 * Sleek low-profile streamlined flow chevron pointing along local +X (Three.js Y-up).
 */
function buildChevronGeometry() {
  // 2D contour in XZ plane (pointing +X, Y up)
  const outline = [
    [0.24, 0.0],     // 0: nose tip
    [-0.13, -0.155], // 1: left outer wing (-Z = +gy)
    [-0.21, -0.115], // 2: left trailing corner
    [-0.01, 0.0],    // 3: inner V notch
    [-0.21, 0.115],  // 4: right trailing corner
    [-0.13, 0.155],  // 5: right outer wing (+Z = -gy)
  ];
  const yBot = 0.0;
  const yTop = 0.018;
  const yRidge = 0.028;

  const positions = [];
  const pushTri = (a, b, c) => {
    positions.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
  };
  const pushQuad = (a, b, c, d) => {
    pushTri(a, b, c);
    pushTri(a, c, d);
  };

  const bot = outline.map(([x, z]) => [x, yBot, z]);
  const top = outline.map(([x, z]) => [x, yTop, z]);
  const ridge = [0.11, yRidge, 0.0];

  // Beveled top facets (CCW viewed from +Y)
  pushTri(top[0], top[1], ridge);
  pushQuad(top[1], top[2], top[3], ridge);
  pushQuad(top[3], top[4], top[5], ridge);
  pushTri(top[5], top[0], ridge);

  // Side walls (outward horizontal)
  const n = outline.length;
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    pushQuad(bot[i], bot[j], top[j], top[i]);
  }

  // Bottom cap
  pushQuad(bot[0], bot[5], bot[3], bot[1]);
  pushTri(bot[1], bot[3], bot[2]);
  pushTri(bot[3], bot[5], bot[4]);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.computeVertexNormals();
  return geo;
}

/**
 * Crisp beveled 3D architectural lateral-erosion arrow pointing along local +X.
 * Unit length 1.0 BU (tail at X=0, tip at X=1.0), raised central spine ridge.
 */
function buildErosionArrowGeometry() {
  const outline = [
    [0.0, 0.070],   // 0: tail right
    [0.55, 0.084],  // 1: neck right
    [0.49, 0.220],  // 2: wing right
    [1.0, 0.0],     // 3: arrow tip
    [0.49, -0.220], // 4: wing left
    [0.55, -0.084], // 5: neck left
    [0.0, -0.070],  // 6: tail left
  ];
  const yBot = -0.032;
  const yTop = 0.032;
  const yRidge = 0.062;

  const positions = [];
  const pushTri = (a, b, c) => {
    positions.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
  };
  const pushQuad = (a, b, c, d) => {
    pushTri(a, b, c);
    pushTri(a, c, d);
  };

  const bot = outline.map(([x, z]) => [x, yBot, z]);
  const top = outline.map(([x, z]) => [x, yTop, z]);
  const tailMid = [0.03, yRidge, 0.0];
  const neckMid = [0.58, yRidge, 0.0];
  const tipTop = top[3];

  // Beveled faceted top (note: outline goes +Z -> +X -> -Z = CCW viewed from +Y!)
  pushTri(top[6], tailMid, top[0]);
  pushQuad(top[0], tailMid, neckMid, top[1]);
  pushQuad(top[6], top[5], neckMid, tailMid);
  pushQuad(top[1], neckMid, tipTop, top[2]);
  pushQuad(top[5], top[4], tipTop, neckMid);

  // Perimeter vertical walls
  const n = outline.length;
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    pushQuad(bot[i], bot[j], top[j], top[i]);
  }

  // Bottom underside
  pushQuad(bot[0], bot[1], bot[5], bot[6]);
  pushTri(bot[1], bot[2], bot[3]);
  pushTri(bot[1], bot[3], bot[5]);
  pushTri(bot[5], bot[3], bot[4]);

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.computeVertexNormals();
  return geo;
}

/**
 * Crisp high-DPI canvas circular marker sprite for A and A' section line pins.
 */
function createSectionPinSprite(labelText) {
  const size = 192;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  ctx.clearRect(0, 0, size, size);

  // Subtle drop halo
  ctx.save();
  ctx.beginPath();
  ctx.arc(size / 2, size / 2 + 4, 72, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(15, 23, 34, 0.34)';
  ctx.fill();
  ctx.restore();

  // Crisp crimson badge body + clean white ring
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, 70, 0, Math.PI * 2);
  ctx.fillStyle = '#D62828';
  ctx.fill();
  ctx.lineWidth = 10;
  ctx.strokeStyle = '#F8FAFC';
  ctx.stroke();

  // Sharp Unicode typography
  ctx.fillStyle = '#FFFFFF';
  ctx.font = '700 84px "Segoe UI", system-ui, -apple-system, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(labelText, size / 2, size / 2 + 4);

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;

  const mat = new THREE.SpriteMaterial({
    map: tex,
    transparent: true,
    depthTest: true,
    depthWrite: false,
  });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(0.82, 0.82, 1.0);
  sprite.renderOrder = 25;
  return { sprite, texture: tex, material: mat };
}

/**
 * Animated 3D surface-draped target/discovery feedback ring (success / miss / hint).
 */
function createFeedbackRingObject() {
  const geo = new THREE.PlaneGeometry(3.2, 3.2);
  geo.rotateX(-Math.PI / 2);

  const uniforms = {
    uProgress: { value: 1.0 },
    uColor: { value: new THREE.Color(0x10b981) },
    uActive: { value: 0.0 },
  };

  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    depthTest: false,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uProgress;
      uniform vec3 uColor;
      uniform float uActive;
      varying vec2 vUv;

      void main() {
        if (uActive < 0.01) discard;
        vec2 p = vUv * 2.0 - 1.0;
        float r = length(p);
        if (r > 1.0) discard;

        // Primary expanding wave ring + steady inner anchor ring
        float expandR = mix(0.14, 0.92, 1.0 - pow(1.0 - uProgress, 2.4));
        float ring1 = smoothstep(expandR - 0.085, expandR, r) * (1.0 - smoothstep(expandR, expandR + 0.075, r));
        float ring2 = smoothstep(0.22, 0.28, r) * (1.0 - smoothstep(0.28, 0.35, r));
        float coreGlow = exp(-r * r * 14.0) * 0.55;

        float fadeOut = 1.0 - smoothstep(0.55, 1.0, uProgress);
        float alpha = clamp((ring1 * 0.95 + ring2 * 0.65 + coreGlow) * fadeOut * uActive, 0.0, 1.0);
        if (alpha < 0.008) discard;

        vec3 col = mix(uColor, vec3(1.0), ring1 * 0.25);
        gl_FragColor = vec4(col, alpha);
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.visible = false;
  mesh.renderOrder = 40;
  mesh.name = 'Discovery_Feedback_Ring';
  return { mesh, uniforms, geo, mat };
}

// =============================================================================
// 2. OVERLAYS MANAGER (Flow, Erosion Arrows, A-A' Ribbon, Hotspots, Feedback)
// =============================================================================

export function createOverlaysManager({ scene, meta, sampleTerrainAtGeo }) {
  const rootGroup = new THREE.Group();
  rootGroup.name = 'Overlays3D';
  scene.add(rootGroup);

  const numSteps = meta.grid.numSteps;
  const xSection = meta.bounds.xSection ?? 0.8;
  const xMin = meta.bounds.xMin ?? -10.0;
  const xMax = meta.bounds.xMax ?? 10.0;
  const yMin = meta.bounds.yMin ?? -7.0;
  const yMax = meta.bounds.yMax ?? 7.0;

  const layers = {
    highlight: false,
    erosionArrows: true,
    flowArrows: true,
    sectionLine: true,
    labels: true,
  };

  let currentU = 0.0;
  let flowPhase = 0.0;
  let elapsedSec = 0.0;

  // ---------------------------------------------------------------------------
  // A. ANIMATED 3D FLOW CHEVRONS
  // ---------------------------------------------------------------------------
  const flowGroup = new THREE.Group();
  flowGroup.name = 'Flow_Chevrons';
  rootGroup.add(flowGroup);

  const NUM_FLOW_CHEVRONS = 11;
  const chevronGeo = buildChevronGeometry();
  const chevronMat = new THREE.MeshStandardMaterial({
    color: 0xdcf6ff,
    emissive: 0x62ccf0,
    emissiveIntensity: 0.42,
    roughness: 0.26,
    metalness: 0.05,
  });

  const flowChevrons = [];
  for (let i = 0; i < NUM_FLOW_CHEVRONS; i++) {
    const m = new THREE.Mesh(chevronGeo, chevronMat);
    m.castShadow = false;
    m.receiveShadow = false;
    m.renderOrder = 8;
    flowGroup.add(m);
    flowChevrons.push(m);
  }

  // Reusable interpolated active centerline buffers (96 points x [x, y, z, theta, s])
  const nFlowPts = meta.flowCenterlines[0].length;
  const liveFlowX = new Float32Array(nFlowPts);
  const liveFlowY = new Float32Array(nFlowPts);
  const liveFlowZ = new Float32Array(nFlowPts);
  const liveFlowTh = new Float32Array(nFlowPts);
  const liveFlowS = new Float32Array(nFlowPts);
  let liveFlowTotalLen = 20.0;

  function updateFlowCenterlineCache(k0, k1, frac) {
    const c0 = meta.flowCenterlines[k0];
    const c1 = meta.flowCenterlines[k1];
    // Avoid ghost-sweeping chevrons across the abandoned meander core during the single cutoff switch step
    const p0 = meta.telemetry[k0]?.plug_alpha ?? 0;
    const p1 = meta.telemetry[k1]?.plug_alpha ?? 0;
    const isCutoffSwitch = (p0 <= 0.5 && p1 > 0.5) || (p1 <= 0.5 && p0 > 0.5);

    if (isCutoffSwitch || k0 === k1) {
      const src = frac >= 0.5 ? c1 : c0;
      for (let i = 0; i < nFlowPts; i++) {
        const pt = src[i];
        liveFlowX[i] = pt[0];
        liveFlowY[i] = pt[1];
        liveFlowZ[i] = pt[2];
        liveFlowTh[i] = pt[3];
        liveFlowS[i] = pt[4];
      }
    } else {
      for (let i = 0; i < nFlowPts; i++) {
        const a = c0[i];
        const b = c1[i];
        liveFlowX[i] = a[0] + (b[0] - a[0]) * frac;
        liveFlowY[i] = a[1] + (b[1] - a[1]) * frac;
        liveFlowZ[i] = a[2] + (b[2] - a[2]) * frac;
        liveFlowTh[i] = lerpAngle(a[3], b[3], frac);
        liveFlowS[i] = a[4] + (b[4] - a[4]) * frac;
      }
    }
    liveFlowTotalLen = Math.max(liveFlowS[nFlowPts - 1] - liveFlowS[0], 1.0);
  }

  function updateFlowChevronTransforms(dt) {
    flowGroup.visible = layers.flowArrows;
    if (!layers.flowArrows) return;

    // Downstream speed slightly faster in steep Stage 1 rapids, calmer in broad Stage 4 meanders
    const speedBU = 2.65 - 0.95 * currentU;
    flowPhase = (flowPhase + (dt * speedBU) / liveFlowTotalLen) % 1.0;

    const sStart = liveFlowS[0];
    const padX = 0.42;

    for (let idx = 0; idx < NUM_FLOW_CHEVRONS; idx++) {
      const t = (idx / NUM_FLOW_CHEVRONS + flowPhase) % 1.0;
      const sTarget = sStart + t * liveFlowTotalLen;

      // Binary search segment in liveFlowS
      let lo = 0;
      let hi = nFlowPts - 1;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (liveFlowS[mid] <= sTarget) lo = mid;
        else hi = mid;
      }
      const ds = Math.max(liveFlowS[hi] - liveFlowS[lo], 1e-6);
      const a = clamp((sTarget - liveFlowS[lo]) / ds, 0, 1);

      const gx = liveFlowX[lo] + (liveFlowX[hi] - liveFlowX[lo]) * a;
      const gy = liveFlowY[lo] + (liveFlowY[hi] - liveFlowY[lo]) * a;
      const gz = liveFlowZ[lo] + (liveFlowZ[hi] - liveFlowZ[lo]) * a;
      const th = lerpAngle(liveFlowTh[lo], liveFlowTh[hi], a);

      // Smooth fade-in at upstream entry & fade-out at downstream exit
      const edgeFade =
        smoothstep(xMin + padX, xMin + padX + 0.9, gx) *
        (1.0 - smoothstep(xMax - padX - 0.9, xMax - padX, gx));

      const mesh = flowChevrons[idx];
      if (edgeFade < 0.02) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;

      // Longitudinal pitch along sloped active river surface
      const segDx = liveFlowX[hi] - liveFlowX[lo];
      const segDy = liveFlowY[hi] - liveFlowY[lo];
      const segDz = liveFlowZ[hi] - liveFlowZ[lo];
      const horizLen = Math.max(Math.hypot(segDx, segDy), 1e-5);
      const pitchZ = Math.atan2(segDz, horizLen); // negative going downhill

      // Geo angle `th` (CCW in geo XY: tx=cos(th), ty=sin(th))
      // In Three.js world (wx=gx, wz=-gy), direction is (cos(th), 0, -sin(th)) -> rotY = +th!
      // Verification: Ry(+th) * (1, 0, 0) = (cos(th), 0, -sin(th))!
      mesh.position.set(gx, gz + 0.036, -gy);
      mesh.rotation.order = 'YXZ';
      mesh.rotation.set(0, th, pitchZ);
      const sc = 0.96 * edgeFade;
      mesh.scale.set(sc, sc, sc);
    }
  }

  // ---------------------------------------------------------------------------
  // B. 3D OUTER CUT-BANK LATERAL EROSION ARROWS
  // ---------------------------------------------------------------------------
  const erosionGroup = new THREE.Group();
  erosionGroup.name = 'Erosion_Arrows';
  rootGroup.add(erosionGroup);

  const erosionGeo = buildErosionArrowGeometry();
  const erosionMat = new THREE.MeshStandardMaterial({
    color: 0xe24d1b,
    emissive: 0xa82e08,
    emissiveIntensity: 0.24,
    roughness: 0.42,
    metalness: 0.04,
  });

  const maxBends = Math.max(4, ...meta.erosionArrows.map((arr) => arr.length));
  const erosionArrows = [];
  const erosionState = [];
  for (let i = 0; i < maxBends; i++) {
    const m = new THREE.Mesh(erosionGeo, erosionMat);
    m.castShadow = true;
    m.receiveShadow = false;
    m.renderOrder = 10;
    erosionGroup.add(m);
    erosionArrows.push(m);
    erosionState.push({
      active: false,
      x: 0,
      y: 0,
      z: 0,
      nx: 1,
      ny: 0,
      yaw: 0,
      scale: 0,
    });
  }

  function updateErosionArrowStates(k0, k1, frac) {
    const list0 = meta.erosionArrows[k0] || [];
    const list1 = meta.erosionArrows[k1] || [];

    // Index by bendId for stable interpolation
    const map0 = new Map();
    const map1 = new Map();
    for (const s of list0) map0.set(s.bendId, s);
    for (const s of list1) map1.set(s.bendId, s);

    for (let i = 0; i < maxBends; i++) {
      const a = map0.get(i);
      const b = map1.get(i);
      const st = erosionState[i];

      if (!a && !b) {
        st.active = false;
        st.scale = 0;
        continue;
      }

      const s0 = a || b;
      const s1 = b || a;
      const gx = s0.x + (s1.x - s0.x) * frac;
      const gy = s0.y + (s1.y - s0.y) * frac;
      const nxRaw = s0.nx + (s1.nx - s0.nx) * frac;
      const nyRaw = s0.ny + (s1.ny - s0.ny) * frac;
      const nLen = Math.max(Math.hypot(nxRaw, nyRaw), 1e-6);
      const nx = nxRaw / nLen;
      const ny = nyRaw / nLen;
      const strength = s0.strength + (s1.strength - s0.strength) * frac;

      if (strength <= 0.02) {
        st.active = false;
        st.scale = 0;
        continue;
      }

      const vis = smoothstep(0.02, 0.22, strength);
      const sc = vis * (0.76 + 0.46 * strength);
      const span = Math.max(sc, 0.65);

      // Sample terrain elevation along arrow shaft & arrowhead wings so arrow NEVER clips into slopes
      const tailX = gx + 0.05 * nx;
      const tailY = gy + 0.05 * ny;
      const perpX = -ny;
      const perpY = nx;

      let maxGroundZ = s0.z + (s1.z - s0.z) * frac;
      const probePts = [
        [tailX, tailY],
        [tailX + 0.35 * span * nx, tailY + 0.35 * span * ny],
        [tailX + 0.68 * span * nx, tailY + 0.68 * span * ny],
        [tailX + 1.0 * span * nx, tailY + 1.0 * span * ny],
        [tailX + 0.52 * span * nx + 0.24 * span * perpX, tailY + 0.52 * span * ny + 0.24 * span * perpY],
        [tailX + 0.52 * span * nx - 0.24 * span * perpX, tailY + 0.52 * span * ny - 0.24 * span * perpY],
      ];
      for (const [px, py] of probePts) {
        const samp = sampleTerrainAtGeo(clamp(px, xMin + 0.08, xMax - 0.08), clamp(py, yMin + 0.08, yMax - 0.08));
        if (samp && samp.z > maxGroundZ) maxGroundZ = samp.z;
      }

      st.active = true;
      st.x = tailX;
      st.y = tailY;
      st.z = maxGroundZ + 0.20;
      st.nx = nx;
      st.ny = ny;
      st.yaw = Math.atan2(ny, nx);
      st.scale = sc;
    }
  }

  function updateErosionArrowTransforms() {
    erosionGroup.visible = layers.erosionArrows;
    if (!layers.erosionArrows) return;

    for (let i = 0; i < maxBends; i++) {
      const st = erosionState[i];
      const mesh = erosionArrows[i];
      if (!st.active || st.scale < 0.01) {
        mesh.visible = false;
        continue;
      }
      mesh.visible = true;

      // Subtle living outward lateral-erosion pulse
      const pulse = 0.055 * Math.sin(elapsedSec * 2.8 + i * 1.4);
      const px = st.x + st.nx * pulse;
      const py = st.y + st.ny * pulse;

      mesh.position.set(px, st.z, -py);
      mesh.rotation.set(0, st.yaw, 0);
      mesh.scale.set(st.scale, st.scale, st.scale);
    }
  }

  // ---------------------------------------------------------------------------
  // C. DRAPED 3D A–A' SECTION RIBBON + A / A' ARCHITECTURAL PINS
  // ---------------------------------------------------------------------------
  const sectionGroup = new THREE.Group();
  sectionGroup.name = 'Section_AA_Overlay';
  rootGroup.add(sectionGroup);

  const secYs = meta.crossSectionAA.ys;
  const secStartIdx = secYs.findIndex((y) => y >= yMin + 0.25);
  let secEndIdx = secYs.length - 1;
  while (secEndIdx > secStartIdx && secYs[secEndIdx] > yMax - 0.25) secEndIdx--;
  const nSecPts = secEndIdx - secStartIdx + 1;

  // 4 vertices per station: [0]=left-bot, [1]=right-bot, [2]=right-top, [3]=left-top
  const secPositions = new Float32Array(nSecPts * 4 * 3);
  const secIndices = [];
  for (let i = 0; i < nSecPts - 1; i++) {
    const a = i * 4;
    const b = (i + 1) * 4;
    // Top face (3, 2, b+2, b+3) -> outward +Y (note gy increases -> wz decreases!)
    secIndices.push(a + 3, a + 2, b + 2, a + 3, b + 2, b + 3);
    // Right (+X) bevel wall (1, b+1, b+2, 2) -> outward +X
    secIndices.push(a + 1, b + 1, b + 2, a + 1, b + 2, a + 2);
    // Left (-X) bevel wall (0, 3, b+3, b+0) -> outward -X
    secIndices.push(a + 0, a + 3, b + 3, a + 0, b + 3, b + 0);
  }
  const secGeo = new THREE.BufferGeometry();
  secGeo.setAttribute('position', new THREE.BufferAttribute(secPositions, 3));
  secGeo.setIndex(secIndices);

  const secMat = new THREE.MeshStandardMaterial({
    color: 0xd62828,
    emissive: 0x8f1414,
    emissiveIntensity: 0.28,
    roughness: 0.38,
    metalness: 0.04,
  });
  const secRibbonMesh = new THREE.Mesh(secGeo, secMat);
  secRibbonMesh.castShadow = false;
  secRibbonMesh.receiveShadow = false;
  secRibbonMesh.renderOrder = 12;
  sectionGroup.add(secRibbonMesh);

  // Architectural end pin stems + A / A' circular badges
  const stemGeo = new THREE.CylinderGeometry(0.032, 0.045, 0.92, 12);
  stemGeo.translate(0, 0.46, 0);
  const stemMat = new THREE.MeshStandardMaterial({
    color: 0xd62828,
    roughness: 0.35,
    metalness: 0.15,
  });
  const stemA = new THREE.Mesh(stemGeo, stemMat);
  const stemAp = new THREE.Mesh(stemGeo, stemMat);
  const pinA = createSectionPinSprite('A');
  const pinAp = createSectionPinSprite("A'");
  sectionGroup.add(stemA, stemAp, pinA.sprite, pinAp.sprite);

  function updateSectionLine(k0, k1, frac) {
    const cs0 = meta.crossSectionAA.steps[k0];
    const cs1 = meta.crossSectionAA.steps[k1];
    const hwBot = 0.055;
    const hwTop = 0.038;
    const ribbonH = 0.048;
    const hoverZ = 0.028;

    const zWater = cs0.zWater + (cs1.zWater - cs0.zWater) * frac;
    const zOxbow = cs0.zOxbowWater + (cs1.zOxbowWater - cs0.zOxbowWater) * frac;
    const oxAlpha = cs0.oxbowAlpha + (cs1.oxbowAlpha - cs0.oxbowAlpha) * frac;

    let zStartPin = 0;
    let zEndPin = 0;

    for (let i = 0; i < nSecPts; i++) {
      const si = secStartIdx + i;
      const gy = secYs[si];
      const zt = cs0.zTerrain[si] + (cs1.zTerrain[si] - cs0.zTerrain[si]) * frac;

      // Drape cleanly above BOTH terrain AND active river / Stage-4 oxbow lake water
      let zSurf = zt;
      if (Math.abs(gy) < 4.8) {
        if (oxAlpha > 0.35 && gy > 0.8 && zOxbow > zt + 0.004) {
          zSurf = Math.max(zSurf, zOxbow);
        } else if (zWater > zt + 0.004) {
          zSurf = Math.max(zSurf, zWater);
        }
      }

      const zBase = zSurf + hoverZ;
      const zTop = zBase + ribbonH;
      const wzPos = -gy;

      if (i === 0) zStartPin = zBase;
      if (i === nSecPts - 1) zEndPin = zBase;

      const baseIdx = i * 12;
      // 0: left-bot (-X)
      secPositions[baseIdx + 0] = xSection - hwBot;
      secPositions[baseIdx + 1] = zBase;
      secPositions[baseIdx + 2] = wzPos;
      // 1: right-bot (+X)
      secPositions[baseIdx + 3] = xSection + hwBot;
      secPositions[baseIdx + 4] = zBase;
      secPositions[baseIdx + 5] = wzPos;
      // 2: right-top (+X)
      secPositions[baseIdx + 6] = xSection + hwTop;
      secPositions[baseIdx + 7] = zTop;
      secPositions[baseIdx + 8] = wzPos;
      // 3: left-top (-X)
      secPositions[baseIdx + 9] = xSection - hwTop;
      secPositions[baseIdx + 10] = zTop;
      secPositions[baseIdx + 11] = wzPos;
    }

    secGeo.attributes.position.needsUpdate = true;
    secGeo.computeVertexNormals();
    secGeo.computeBoundingSphere();

    const yA = secYs[secStartIdx];
    const yAp = secYs[secEndIdx];

    stemA.position.set(xSection, zStartPin - 0.04, -yA);
    pinA.sprite.position.set(xSection, zStartPin + 1.08, -yA);

    stemAp.position.set(xSection, zEndPin - 0.04, -yAp);
    pinAp.sprite.position.set(xSection, zEndPin + 1.08, -yAp);
  }

  // ---------------------------------------------------------------------------
  // D. 3D DISCOVERY FEEDBACK RING (Success / Miss / Hint)
  // ---------------------------------------------------------------------------
  const feedback = createFeedbackRingObject();
  rootGroup.add(feedback.mesh);

  let fbActive = false;
  let fbElapsed = 0;
  let fbDuration = 1.45;

  function showFeedbackRing(gx, gy, gz, status = 'success') {
    let colHex = 0x10b981; // emerald success
    let dur = 1.45;
    if (status === 'miss') {
      colHex = 0xf97316; // warm amber-coral
      dur = 1.05;
    } else if (status === 'hint') {
      colHex = 0x38bdf8; // sky cyan guidance beacon
      dur = 2.1;
    }
    feedback.uniforms.uColor.value.setHex(colHex);
    feedback.uniforms.uProgress.value = 0.0;
    feedback.uniforms.uActive.value = 1.0;
    feedback.mesh.position.set(gx, gz + 0.10, -gy);
    feedback.mesh.visible = true;
    fbActive = true;
    fbElapsed = 0;
    fbDuration = dur;
  }

  function updateFeedbackRing(dt) {
    if (!fbActive) return;
    fbElapsed += dt;
    const p = fbElapsed / fbDuration;
    if (p >= 1.0) {
      fbActive = false;
      feedback.mesh.visible = false;
      feedback.uniforms.uActive.value = 0.0;
    } else {
      feedback.uniforms.uProgress.value = p;
    }
  }

  // ---------------------------------------------------------------------------
  // E. 3D-TO-2D HOTSPOT PROJECTION
  // ---------------------------------------------------------------------------
  const hotspotDefs = meta.hotspots?.definitions || [];
  const hotspotPositionsPerStep = meta.hotspots?.positionsPerStep || [];
  const liveHotspotGeo = new Map();
  const tmpProjVec = new THREE.Vector3();

  function stageFromU(u) {
    if (u < 0.17) return 1;
    if (u < 0.50) return 2;
    if (u < 0.83) return 3;
    return 4;
  }

  function updateHotspotCache(k0, k1, frac) {
    const p0 = hotspotPositionsPerStep[k0] || {};
    const p1 = hotspotPositionsPerStep[k1] || {};
    for (const def of hotspotDefs) {
      const a = p0[def.id];
      const b = p1[def.id];
      if (!a && !b) continue;
      const v0 = a || b;
      const v1 = b || a;
      liveHotspotGeo.set(def.id, [
        v0[0] + (v1[0] - v0[0]) * frac,
        v0[1] + (v1[1] - v0[1]) * frac,
        v0[2] + (v1[2] - v0[2]) * frac,
      ]);
    }
  }

  function projectGeoPoint(camera, width, height, gx, gy, gz) {
    geoToWorld(gx, gy, gz, tmpProjVec);
    tmpProjVec.project(camera);
    const inFront = tmpProjVec.z >= -1.0 && tmpProjVec.z <= 1.0;
    const x = (tmpProjVec.x * 0.5 + 0.5) * width;
    const y = (-tmpProjVec.y * 0.5 + 0.5) * height;
    const inBounds = x >= -40 && x <= width + 40 && y >= -40 && y <= height + 40;
    return {
      x,
      y,
      visible: inFront && inBounds,
      inFront,
      ndcX: tmpProjVec.x,
      ndcY: tmpProjVec.y,
      ndcZ: tmpProjVec.z,
    };
  }

  function getProjectedHotspots(camera, width, height) {
    const activeStage = stageFromU(currentU);
    const posStep = clamp(currentU * (numSteps - 1), 0, numSteps - 1);
    const k0 = Math.floor(posStep);
    const k1 = Math.min(k0 + 1, numSteps - 1);
    const frac = posStep - k0;
    const oxA =
      (meta.telemetry[k0]?.oxbow_alpha ?? 0) * (1 - frac) +
      (meta.telemetry[k1]?.oxbow_alpha ?? 0) * frac;

    const results = [];
    for (const def of hotspotDefs) {
      const geoArr = liveHotspotGeo.get(def.id);
      if (!geoArr) continue;

      const [gx, gy, gz] = geoArr;
      // Gently separate cut_bank vs point_bar vertically in Stage 3 so pills never collide
      let zLift = 0.16;
      if (def.id === 'cut_bank') zLift = 0.52;
      else if (def.id === 'point_bar') zLift = 0.08;
      else if (def.id === 'oxbow_lake') zLift = 0.14;

      const proj = projectGeoPoint(camera, width, height, gx, gy, gz + zLift);

      let stageMatch = Array.isArray(def.stages)
        ? def.stages.includes(activeStage)
        : def.primaryStage === activeStage;

      // In Stage 4 the central meander loop detaches into the oxbow lake, so retire the
      // central cut_bank/point_bar pins cleanly to avoid overlapping the Menderes Gölü badge
      if (activeStage === 4 && (def.id === 'cut_bank' || def.id === 'point_bar')) {
        stageMatch = false;
      }

      // Extra scientific guard: only show Oxbow Lake hotspot once the detached lake has genuinely emerged
      const oxbowReady = def.id !== 'oxbow_lake' || oxA > 0.45;
      const isVisible = layers.labels && stageMatch && oxbowReady && proj.visible;

      results.push({
        id: def.id,
        label: def.label,
        shortDesc: def.shortDesc || '',
        stage: def.primaryStage ?? (def.stages ? def.stages[0] : 1),
        stages: def.stages || [def.primaryStage ?? 1],
        x: proj.x,
        y: proj.y,
        screenX: proj.x,
        screenY: proj.y,
        visible: isVisible,
        inFront: proj.inFront,
        ndcX: proj.ndcX,
        ndcY: proj.ndcY,
        ndcZ: proj.ndcZ,
        geoPos: [gx, gy, gz],
        geo: { x: gx, y: gy, z: gz },
      });
    }
    return results;
  }

  // ---------------------------------------------------------------------------
  // PUBLIC UPDATE & LIFECYCLE API
  // ---------------------------------------------------------------------------
  function setU(u) {
    currentU = clamp(u, 0, 1);
    const pos = currentU * (numSteps - 1);
    const k0 = Math.floor(pos);
    const k1 = Math.min(k0 + 1, numSteps - 1);
    const frac = pos - k0;

    updateFlowCenterlineCache(k0, k1, frac);
    updateErosionArrowStates(k0, k1, frac);
    updateSectionLine(k0, k1, frac);
    updateHotspotCache(k0, k1, frac);
  }

  function setLayerVisibility(partial = {}) {
    if (typeof partial.highlight === 'boolean') layers.highlight = partial.highlight;
    if (typeof partial.erosionArrows === 'boolean') layers.erosionArrows = partial.erosionArrows;
    if (typeof partial.flowArrows === 'boolean') layers.flowArrows = partial.flowArrows;
    if (typeof partial.sectionLine === 'boolean') layers.sectionLine = partial.sectionLine;
    if (typeof partial.labels === 'boolean') layers.labels = partial.labels;

    flowGroup.visible = layers.flowArrows;
    erosionGroup.visible = layers.erosionArrows;
    sectionGroup.visible = layers.sectionLine;
  }

  function getLayerVisibility() {
    return { ...layers };
  }

  function update(dt) {
    const safeDt = Math.min(Math.max(dt, 0), 0.1);
    elapsedSec += safeDt;
    updateFlowChevronTransforms(safeDt);
    updateErosionArrowTransforms();
    updateFeedbackRing(safeDt);
  }

  function dispose() {
    scene.remove(rootGroup);
    chevronGeo.dispose();
    chevronMat.dispose();
    erosionGeo.dispose();
    erosionMat.dispose();
    secGeo.dispose();
    secMat.dispose();
    stemGeo.dispose();
    stemMat.dispose();
    pinA.texture.dispose();
    pinA.material.dispose();
    pinAp.texture.dispose();
    pinAp.material.dispose();
    feedback.geo.dispose();
    feedback.mat.dispose();
  }

  // Initialize to u = 0
  setU(0);

  return {
    setU,
    setLayerVisibility,
    getLayerVisibility,
    update,
    showFeedbackRing,
    projectGeoPoint,
    getProjectedHotspots,
    dispose,
  };
}
