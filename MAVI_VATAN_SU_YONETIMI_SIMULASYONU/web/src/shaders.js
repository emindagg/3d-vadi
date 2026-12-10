/**
 * shaders.js — Photorealistic Dual-Mode WebGL Shaders for
 * Mavi Vatan Maritime Jurisdiction & Transboundary River Basin + KKTC Subsea Water Transfer (COĞ.11.3.2).
 *
 * Includes:
 *  - Mediterranean Coastal Daylight Rayleigh/Mie PMREM Environment + Sky Backdrop + Soft Plinth Shadow
 *  - Mode 1: Coastal & Submarine Bathymetry Terrain PBR Shader (sunlit shelf caustics, incised canyon
 *            slope, abyssal plain, live glowing amber Kıta Sahanlığı seabed contour)
 *  - Mode 1: Crystal-Clear Depth-Absorbing Ocean Surface + Vertical Water-Column Cutaway + Maritime Curtains
 *  - Mode 2: Transboundary Watershed Terrain PBR Shader (snowy headwaters, live Salma/Damla irrigation
 *            plain moisture & crop vitality, live downstream wetland hydration, southern Mediterranean bay)
 *  - Mode 2: Animated Flowing River / Reservoir / Spillway / KKTC Subsea Bay Water + Stratified Crust Walls
 */

import * as THREE from 'three';

const GLSL_NOISE_LIB = /* glsl */ `
float hash21(vec2 p) {
  p = fract(p * vec2(234.34, 435.345));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}

vec3 vnoise2DGrad(vec2 x) {
  vec2 i = floor(x);
  vec2 f = fract(x);
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);

  float a = hash21(i + vec2(0.0, 0.0));
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));

  float k0 = a;
  float k1 = b - a;
  float k2 = c - a;
  float k3 = a - b - c + d;

  return vec3(k0 + k1 * u.x + k2 * u.y + k3 * u.x * u.y, du * vec2(k1 + k3 * u.y, k2 + k3 * u.x));
}

float vnoise2D(vec2 x) {
  vec2 i = floor(x);
  vec2 f = fract(x);
  vec2 u = f * f * (3.0 - 2.0 * f);
  float a = hash21(i + vec2(0.0, 0.0));
  float b = hash21(i + vec2(1.0, 0.0));
  float c = hash21(i + vec2(0.0, 1.0));
  float d = hash21(i + vec2(1.0, 1.0));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

vec3 fbm2DGrad(vec2 p) {
  const mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
  const mat2 rotT = mat2(0.80, 0.60, -0.60, 0.80);
  float val = 0.0;
  vec2 grad = vec2(0.0);
  float amp = 0.5;
  float freq = 1.0;
  mat2 m = mat2(1.0);
  for (int i = 0; i < 4; i++) {
    vec3 n = vnoise2DGrad(p * freq);
    val += amp * n.x;
    grad += amp * freq * (m * n.yz);
    p = rot * p;
    m = m * rotT;
    freq *= 2.07;
    amp *= 0.48;
  }
  return vec3(val, grad);
}

float fbm2D(vec2 p) {
  const mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
  float v = 0.0;
  float a = 0.5;
  for (int i = 0; i < 4; i++) {
    v += a * vnoise2D(p);
    p = rot * p * 2.04 + vec2(17.1, 31.7);
    a *= 0.48;
  }
  return v;
}

float ridgedFbm2D(vec2 p) {
  const mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
  float v = 0.0;
  float a = 0.52;
  float weight = 1.0;
  for (int i = 0; i < 4; i++) {
    float n = 1.0 - abs(vnoise2D(p) * 2.0 - 1.0);
    n = n * n * weight;
    weight = clamp(n * 1.6, 0.2, 1.0);
    v += n * a;
    p = rot * p * 2.12 + vec2(9.3, 19.4);
    a *= 0.48;
  }
  return v;
}
`;

// =============================================================================
// 1. MEDITERRANEAN COASTAL DAYLIGHT PMREM, SKY BACKDROP & PLINTH SHADOW
// =============================================================================

export function createMediterraneanEnvironment(renderer, sunDir) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();

  const envScene = new THREE.Scene();
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uSunDir: { value: sunDir.clone().normalize() },
    },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      varying vec3 vDir;

      void main() {
        vec3 d = normalize(vDir);
        float elev = d.y;
        float sunDot = max(dot(d, uSunDir), 0.0);

        vec3 zenith  = vec3(0.11, 0.34, 0.72);
        vec3 midSky  = vec3(0.38, 0.66, 0.92);
        vec3 horizon = vec3(0.84, 0.92, 0.98);
        vec3 warmSun = vec3(1.06, 0.96, 0.84);
        vec3 seaH    = vec3(0.20, 0.38, 0.52);
        vec3 seaN    = vec3(0.06, 0.14, 0.24);

        vec3 col;
        if (elev >= 0.0) {
          col = mix(horizon, midSky, pow(clamp(elev, 0.0, 1.0), 0.45));
          col = mix(col, zenith, pow(clamp(elev, 0.0, 1.0), 0.88));
          col = mix(col, warmSun, exp(-elev * 4.5) * pow(sunDot, 2.4) * 0.52);
        } else {
          col = mix(seaH, seaN, pow(clamp(-elev, 0.0, 1.0), 0.55));
        }

        float aureole = pow(sunDot, 16.0) * 0.85 + pow(sunDot, 130.0) * 3.8;
        float sunDisc = smoothstep(0.9980, 0.9994, sunDot) * 18.0;
        col += vec3(1.0, 0.95, 0.84) * (aureole + sunDisc);

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const domeGeo = new THREE.SphereGeometry(50, 44, 28);
  envScene.add(new THREE.Mesh(domeGeo, skyMat));
  const rt = pmrem.fromScene(envScene, 0.012);
  domeGeo.dispose();
  skyMat.dispose();
  pmrem.dispose();

  return {
    envMap: rt.texture,
    dispose() {
      rt.dispose();
    },
  };
}

export function createSkyBackdropMesh(sunDir) {
  const geo = new THREE.SphereGeometry(185, 40, 28);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    depthTest: true,
    fog: false,
    uniforms: {
      uSunDir: { value: sunDir.clone().normalize() },
    },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        float h = d.y;
        vec3 zenith  = vec3(0.56, 0.74, 0.90);
        vec3 horizon = vec3(0.87, 0.93, 0.97);
        vec3 lower   = vec3(0.76, 0.83, 0.89);
        vec3 warmSun = vec3(0.98, 0.95, 0.89);

        vec3 col = h >= 0.0
          ? mix(horizon, zenith, pow(clamp(h, 0.0, 1.0), 0.60))
          : mix(horizon, lower, pow(clamp(-h, 0.0, 1.0), 0.55));
        float glow = pow(max(dot(d, uSunDir), 0.0), 5.0) * smoothstep(-0.15, 0.35, h);
        col = mix(col, warmSun, glow * 0.25);

        col = pow(col, vec3(2.2));
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = -100;
  mesh.frustumCulled = false;
  mesh.name = 'Mediterranean_Sky_Backdrop';
  return mesh;
}

export function createGroundShadowPlane(blockBaseY = -2.6, domainX = 24.0, domainZ = 14.0) {
  const geo = new THREE.PlaneGeometry(domainX + 14.0, domainZ + 14.0);
  geo.rotateX(-Math.PI / 2);

  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      uHalfExtents: { value: new THREE.Vector2(domainX * 0.5, domainZ * 0.5) },
    },
    vertexShader: /* glsl */ `
      varying vec2 vXZ;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vXZ = wp.xz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec2 uHalfExtents;
      varying vec2 vXZ;
      void main() {
        vec2 q = abs(vXZ - vec2(0.35, -0.25)) - uHalfExtents;
        float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
        float core = 1.0 - smoothstep(-0.3, 1.45, dist);
        float halo = 1.0 - smoothstep(0.0, 5.2, dist);
        float alpha = clamp(core * 0.34 + halo * 0.14, 0.0, 0.45);
        if (alpha < 0.004) discard;
        gl_FragColor = vec4(vec3(0.06, 0.11, 0.17), alpha);
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.y = blockBaseY - 0.02;
  mesh.renderOrder = -10;
  mesh.name = 'Ground_Contact_Shadow';
  return mesh;
}

// =============================================================================
// 2. MODE 1: MAVI VATAN COASTAL & SUBMARINE BATHYMETRY TERRAIN PBR SHADER
// =============================================================================

/**
 * Expected vertex attributes:
 *   - position : Three.js Y-up (wx = gx, wy = gz, wz = -gy)
 *   - normal   : analytical central-difference world normal
 *   - aMasks   : vec4(land, cliff_rock, shelf, slope) directly from sim_data.vdem mv_masks_rgba_u8
 */
export function createMaviVatanTerrainMaterial({ sunDir = new THREE.Vector3(0.65, 0.6, -0.45) } = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uTime: { value: 0.0 },
    uShelfHighlight: { value: 1.0 }, // 0..1 Kıta Sahanlığı seabed glowing amber contour
    uBaselineX: { value: -5.6 },
    uShelfBreakX: { value: 1.8 },
    uShelfMaxX: { value: 6.0 },
    uHoverPos: { value: new THREE.Vector3(9999, 9999, 9999) },
    uHoverActive: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.84,
    metalness: 0.0,
    envMapIntensity: 0.68,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute vec4 aMasks;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
        vMasks = aMasks;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform vec3 uSunDir;
        uniform float uTime;
        uniform float uShelfHighlight;
        uniform float uBaselineX;
        uniform float uShelfBreakX;
        uniform float uShelfMaxX;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;

        ${GLSL_NOISE_LIB}

        struct MvBiomeRes {
          vec3 albedo;
          vec3 emissive;
          float roughness;
          vec3 bumpGradW;
          float bumpStrength;
        };

        MvBiomeRes evalMaviVatanTerrain(vec3 wp, vec3 wn, vec4 masks) {
          MvBiomeRes r;
          r.emissive = vec3(0.0);

          vec2 xz = wp.xz;
          float elev = wp.y;
          float ny = clamp(wn.y, 0.0, 1.0);
          float slopeAngle = acos(ny);

          vec3 macroF = fbm2DGrad(xz * 0.42 + vec2(1.7, -2.3));
          vec3 medF   = fbm2DGrad(xz * 1.75 + vec2(macroF.x * 0.5));
          vec3 fineF  = fbm2DGrad(xz * 6.80 + vec2(-2.9, 4.1));
          float microG = vnoise2D(xz * 26.0);
          float ridge  = ridgedFbm2D(xz * 2.25 + vec2(elev * 1.4, -elev * 0.9));

          float isSea = 1.0 - smoothstep(-0.015, 0.025, elev);
          float depth = max(-elev, 0.0);

          // --- A. MEDITERRANEAN ANATOLIAN COAST & ISLAND LAND ---
          vec3 pineDark   = vec3(0.036, 0.088, 0.038);
          vec3 maquisMid  = vec3(0.095, 0.165, 0.064);
          vec3 dryScrub   = vec3(0.245, 0.232, 0.128);
          vec3 cliffLime  = vec3(0.285, 0.265, 0.230);
          vec3 cliffDark  = vec3(0.145, 0.135, 0.122);
          vec3 beachSand  = vec3(0.560, 0.485, 0.345);

          float canopy = smoothstep(0.20, 0.82, medF.x * 0.55 + fineF.x * 0.45);
          vec3 landCol = mix(pineDark, maquisMid, canopy);
          landCol = mix(landCol, dryScrub, smoothstep(0.65, 1.75, elev + (macroF.x - 0.5) * 0.4) * 0.68);
          landCol *= mix(0.86, 1.14, microG);

          float cliffFac = max(clamp(masks.y, 0.0, 1.0) * 0.85, smoothstep(0.36, 0.64, slopeAngle + (ridge - 0.5) * 0.14));
          vec3 cliffCol = mix(cliffDark, cliffLime, smoothstep(0.20, 0.82, ridge * 0.55 + fineF.x * 0.45));
          landCol = mix(landCol, cliffCol, cliffFac);

          // Warm sandy coastal beach & rocky wet shoreline rim
          float beachBand = (1.0 - smoothstep(0.01, 0.14, elev)) * (1.0 - cliffFac * 0.72);
          landCol = mix(landCol, beachSand, beachBand * 0.85);

          // --- B. SUBMARINE BATHYMETRY (SHELF -> CANYON SLOPE -> ABYSSAL PLAIN) ---
          // Sunlit warm carbonate sand & seagrass shoals on continental shelf (0..-200m)
          float shelfZone = max(1.0 - smoothstep(0.24, 0.52, depth), clamp(masks.z, 0.0, 1.0) * 0.85);
          float slopeZone = max(smoothstep(0.24, 0.52, depth) * (1.0 - smoothstep(1.48, 1.78, depth)), clamp(masks.w, 0.0, 1.0) * 0.85);
          float abyssZone = smoothstep(1.52, 1.82, depth) * (1.0 - clamp(masks.w, 0.0, 1.0) * 0.5);

          vec3 shelfSand   = vec3(0.445, 0.410, 0.295);
          vec3 shelfTurq   = vec3(0.145, 0.305, 0.320);
          vec3 slopeRock   = vec3(0.072, 0.132, 0.178);
          vec3 slopeRidge  = vec3(0.145, 0.205, 0.245);
          vec3 abyssSilt   = vec3(0.026, 0.054, 0.090);

          vec3 seaCol = mix(shelfSand, shelfTurq, smoothstep(0.03, 0.38, depth + (macroF.x - 0.5) * 0.08));
          vec3 canyonCol = mix(slopeRock, slopeRidge, smoothstep(0.20, 0.82, ridge * 0.6 + fineF.x * 0.4));
          seaCol = mix(seaCol, canyonCol, smoothstep(0.28, 0.64, depth));
          seaCol = mix(seaCol, abyssSilt, abyssZone);
          seaCol *= mix(0.86, 1.12, fineF.x * 0.55 + microG * 0.45);

          // Animated sunlit underwater caustics shimmering across the shallow Continental Shelf!
          float c1 = sin(xz.x * 4.5 + uTime * 1.15 + medF.x * 4.2) * cos(xz.y * 4.8 - uTime * 0.95 + fineF.x * 3.0);
          float caustics = smoothstep(0.48, 0.94, abs(c1)) * shelfZone * (1.0 - smoothstep(0.0, 0.36, depth));
          seaCol += vec3(0.14, 0.22, 0.22) * caustics * 0.68;

          // --- C. GLOWING AMBER-GOLD KITA SAHANLIGI (CONTINENTAL SHELF) SEABED CONTOUR ---
          // Strictly hugs SEABED ONLY (isSea > 0.35) across shelf & continental slope up to uShelfMaxX!
          if (uShelfHighlight > 0.01 && isSea > 0.35) {
            float inShelfX = smoothstep(uBaselineX - 0.15, uBaselineX + 0.18, wp.x) *
                             (1.0 - smoothstep(uShelfMaxX - 0.25, uShelfMaxX + 0.18, wp.x));
            float shelfWeight = inShelfX * isSea * clamp(0.48 + 0.52 * max(shelfZone, slopeZone * 0.65), 0.0, 1.0);
            float isoLine = 1.0 - smoothstep(0.032, 0.095, abs(fract(depth * 7.5) - 0.5));
            float breakRim = (1.0 - smoothstep(0.05, 0.28, abs(wp.x - uShelfBreakX))) * isSea;
            float outerRim = (1.0 - smoothstep(0.05, 0.26, abs(wp.x - uShelfMaxX))) * isSea;
            vec3 amberGlow = vec3(0.98, 0.60, 0.09);
            seaCol = mix(seaCol, mix(seaCol, amberGlow * 0.68, 0.48), shelfWeight * uShelfHighlight);
            r.emissive += amberGlow * (shelfWeight * (0.16 + 0.30 * isoLine) + breakRim * 0.65 + outerRim * 0.72) * uShelfHighlight;
          }

          vec3 col = mix(landCol, seaCol, isSea);
          float rough = mix(mix(0.88, 0.76, cliffFac), mix(0.78, 0.88, abyssZone), isSea);

          // Interactive 3D target hover ring
          if (uHoverActive > 0.01) {
            float dH = length(wp.xz - uHoverPos.xz);
            float pulse = 0.68 + 0.08 * sin(uTime * 5.0);
            float ring = smoothstep(pulse - 0.08, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
            float hA = clamp(ring * uHoverActive, 0.0, 1.0);
            col = mix(col, vec3(0.14, 0.88, 0.80), hA * 0.85);
            r.emissive += vec3(0.12, 0.72, 0.64) * hA * 0.65;
          }

          vec2 gF = fineF.yz * 0.44 + medF.yz * 0.22;
          vec3 gradW = vec3(gF.x, 0.0, gF.y);
          gradW.y += cos(elev * 10.5 + macroF.x * 1.6) * 0.32 * (cliffFac + slopeZone * 0.7);

          r.albedo = col;
          r.roughness = clamp(rough, 0.30, 0.95);
          r.bumpGradW = gradW;
          r.bumpStrength = mix(0.12, 0.26, max(cliffFac, slopeZone * 0.8));
          return r;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        MvBiomeRes _mvb = evalMaviVatanTerrain(vWorldPos, normalize(vWorldNormal), vMasks);
        diffuseColor.rgb *= _mvb.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _mvb.roughness;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _mvb.emissive;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _mvb.bumpGradW - nw * dot(_mvb.bumpGradW, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - _mvb.bumpStrength * gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'mv_bathymetry_terrain_v1';
  return { material, uniforms };
}

// =============================================================================
// 3. MODE 1: CRYSTAL-CLEAR TRANSLUCENT OCEAN SURFACE & WATER-COLUMN CUTAWAY
// =============================================================================

export function createOceanSurfaceMaterial({ sunDir = new THREE.Vector3(0.65, 0.6, -0.45) } = {}) {
  const uniforms = {
    uTime: { value: 0.0 },
    uSunDir: { value: sunDir.clone().normalize() },
    uOpacityScale: { value: 1.0 },
    uBaselineX: { value: -5.6 },
    uTerritorialX: { value: -3.3 },
    uContiguousX: { value: 0.85 },
    uMebX: { value: 9.4 },
    uIslandCenterXZ: { value: new THREE.Vector2(-3.8, -2.6) },
    uIslandTerrRadius: { value: 1.45 },
    uShowIcSular: { value: 1.0 },
    uShowKaraSulari: { value: 1.0 },
    uShowBitisik: { value: 1.0 },
    uShowMeb: { value: 1.0 },
  };

  const material = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: 0.055,
    metalness: 0.0,
    ior: 1.333,
    reflectivity: 0.92,
    clearcoat: 0.72,
    clearcoatRoughness: 0.04,
    envMapIntensity: 1.35,
    transparent: true,
    opacity: 0.72,
    depthWrite: false,
    side: THREE.FrontSide,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute float aDepth;
        varying vec3 vWorldPos;
        varying float vDepth;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vDepth = aDepth;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uTime;
        uniform vec3 uSunDir;
        uniform float uOpacityScale;
        uniform float uBaselineX;
        uniform float uTerritorialX;
        uniform float uContiguousX;
        uniform float uMebX;
        uniform vec2 uIslandCenterXZ;
        uniform float uIslandTerrRadius;
        uniform float uShowIcSular;
        uniform float uShowKaraSulari;
        uniform float uShowBitisik;
        uniform float uShowMeb;

        varying vec3 vWorldPos;
        varying float vDepth;

        ${GLSL_NOISE_LIB}
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        if (vDepth <= 0.002) discard;

        vec2 xz = vWorldPos.xz;
        vec3 wA = fbm2DGrad(xz * 1.15 + vec2(uTime * 0.24, -uTime * 0.16));
        vec3 wB = vnoise2DGrad(xz * 3.40 + vec2(-uTime * 0.32, uTime * 0.22));
        vec2 _oceanWaveG = wA.yz * 0.055 + wB.yz * 0.032;

        // Beer-Lambert depth absorption: shallow shelf turquoise -> slope cobalt -> abyssal sapphire
        vec3 colShallow = vec3(0.065, 0.365, 0.425);
        vec3 colShelf   = vec3(0.032, 0.215, 0.345);
        vec3 colDeep    = vec3(0.012, 0.068, 0.175);

        vec3 seaCol = mix(colShallow, colShelf, smoothstep(0.04, 0.42, vDepth));
        seaCol = mix(seaCol, colDeep, smoothstep(0.42, 1.75, vDepth));

        // Subtle nautical jurisdiction tinting directly on the translucent sea surface
        float x = vWorldPos.x;
        float islandDist = length(xz - uIslandCenterXZ);
        bool inIslandTerr = (islandDist < uIslandTerrRadius) && (uShowKaraSulari > 0.5);
        if (x < uBaselineX && uShowIcSular > 0.5) {
          seaCol = mix(seaCol, vec3(0.06, 0.54, 0.54), 0.34);
        } else if (((x >= uBaselineX && x < uTerritorialX) || inIslandTerr) && uShowKaraSulari > 0.5) {
          seaCol = mix(seaCol, vec3(0.03, 0.38, 0.78), 0.32);
        } else if (x >= uTerritorialX && x < uContiguousX && uShowBitisik > 0.5) {
          seaCol = mix(seaCol, vec3(0.05, 0.44, 0.68), 0.20);
        } else if (x >= uBaselineX && x < uMebX && uShowMeb > 0.5) {
          seaCol = mix(seaCol, vec3(0.08, 0.24, 0.62), 0.18);
        }

        // Crisp luminous nautical zone stripes on the sea surface (ultra-legible from top/iso views)
        float baseLine  = (1.0 - smoothstep(0.03, 0.11, abs(x - uBaselineX))) * max(uShowIcSular, uShowKaraSulari);
        float terrLine  = (1.0 - smoothstep(0.03, 0.12, abs(x - uTerritorialX))) * uShowKaraSulari;
        float islRing   = (1.0 - smoothstep(0.03, 0.10, abs(islandDist - uIslandTerrRadius))) * uShowKaraSulari * step(uBaselineX, x);
        float contLine  = (1.0 - smoothstep(0.025, 0.09, abs(x - uContiguousX))) * uShowBitisik * step(0.15, abs(sin(xz.y * 5.0)));
        float mebLine   = (1.0 - smoothstep(0.03, 0.12, abs(x - uMebX))) * uShowMeb;

        seaCol = mix(seaCol, vec3(0.98, 0.82, 0.18), baseLine * 0.85);
        seaCol = mix(seaCol, vec3(0.24, 0.78, 1.00), max(terrLine, islRing * 0.85) * 0.85);
        seaCol = mix(seaCol, vec3(0.18, 0.84, 0.94), contLine * 0.72);
        seaCol = mix(seaCol, vec3(0.32, 0.56, 1.00), mebLine * 0.85);

        // Crisp delicate Mediterranean shoreline surf foam around coast & island
        float surfBand = 1.0 - smoothstep(0.008, 0.095, vDepth);
        float surfNoise = smoothstep(0.38, 0.78, wA.x * 0.6 + wB.x * 0.4 + 0.15 * sin(uTime * 2.2 - vDepth * 35.0));
        seaCol = mix(seaCol, vec3(0.86, 0.94, 0.98), surfBand * surfNoise * 0.72);

        // Crystal-clear transparency over shallow shelf so underwater bathymetry & amber shelf glow stay sharp!
        float lineBoost = max(max(baseLine, terrLine), max(mebLine, max(contLine * 0.6, islRing * 0.7)));
        float baseAlpha = mix(0.34, 0.72, smoothstep(0.04, 1.65, vDepth));
        baseAlpha = mix(baseAlpha, 0.85, surfBand * surfNoise * 0.55);
        baseAlpha = max(baseAlpha, lineBoost * 0.86);
        // Smooth shore feathering right at zero depth
        float shoreEdge = smoothstep(0.002, 0.025, vDepth);

        diffuseColor.rgb = seaCol;
        diffuseColor.a = clamp(baseAlpha * shoreEdge * uOpacityScale, 0.0, 0.90);
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nwPert = normalize(vec3(-_oceanWaveG.x, 1.0, -_oceanWaveG.y));
          normal = normalize((viewMatrix * vec4(nwPert, 0.0)).xyz);
        }
        `
      )
      .replace(
        '#include <clearcoat_normal_fragment_maps>',
        /* glsl */ `
        #include <clearcoat_normal_fragment_maps>
        #ifdef USE_CLEARCOAT
          clearcoatNormal = normal;
        #endif
        `
      );
  };

  material.customProgramCacheKey = () => 'mv_ocean_surface_v1';
  return { material, uniforms };
}

/**
 * Vertical ocean water-column cutaway walls showing epipelagic-to-abyssal depth gradient + isobath lines.
 */
export function createOceanCutawayMaterial() {
  const uniforms = {
    uOpacityScale: { value: 1.0 },
    uTime: { value: 0.0 },
  };
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uOpacityScale;
      uniform float uTime;
      varying vec3 vWorldPos;

      void main() {
        float depth = max(-vWorldPos.y, 0.0);
        vec3 colTop  = vec3(0.08, 0.44, 0.58);
        vec3 colMid  = vec3(0.03, 0.20, 0.42);
        vec3 colDeep = vec3(0.01, 0.07, 0.20);

        vec3 col = mix(colTop, colMid, smoothstep(0.0, 0.65, depth));
        col = mix(col, colDeep, smoothstep(0.65, 1.95, depth));

        // Subtle scientific bathymetry ticks (-200m shelf break ~ 0.32, -1000m ~ 0.85, -2000m ~ 1.40)
        float shelfLine = 1.0 - smoothstep(0.008, 0.022, abs(depth - 0.32));
        float midLine   = 1.0 - smoothstep(0.008, 0.022, abs(depth - 1.05));
        col += vec3(0.32, 0.68, 0.82) * (shelfLine * 0.32 + midLine * 0.16);

        // Crisp waterline top meniscus
        float topEdge = 1.0 - smoothstep(0.0, 0.035, depth);
        col = mix(col, vec3(0.65, 0.90, 0.98), topEdge * 0.55);

        float alpha = clamp((0.36 + 0.18 * smoothstep(0.0, 1.8, depth) + topEdge * 0.22) * uOpacityScale, 0.0, 0.68);
        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  return { material, uniforms };
}

/**
 * Translucent vertical glowing curtain material for Maritime Jurisdiction Boundaries
 * (Esas Hat, Kara Suları, Bitişik Bölge, MEB 200 NM).
 */
export function createZoneCurtainMaterial(hexColor, opacity = 0.36) {
  const uniforms = {
    uColor: { value: new THREE.Color(hexColor) },
    uOpacity: { value: opacity },
    uTime: { value: 0.0 },
  };
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      varying vec3 vWorldPos;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uOpacity;
      uniform float uTime;
      varying vec2 vUv;
      varying vec3 vWorldPos;

      void main() {
        // Crisp bright top rim + soft translucent vertical curtain + delicate animated pulse lines
        float topRim = smoothstep(0.90, 1.0, vUv.y);
        float botRim = 1.0 - smoothstep(0.0, 0.07, vUv.y);
        float pulse = 0.5 + 0.5 * sin(vUv.y * 18.0 - uTime * 1.6);
        float alpha = uOpacity * (0.42 + 0.38 * vUv.y + 0.14 * pulse) + topRim * 0.48 + botRim * 0.18;
        vec3 col = mix(uColor, vec3(1.0), topRim * 0.45);
        gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.85));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  return { material, uniforms };
}

// =============================================================================
// 4. MODE 2: TRANSBOUNDARY WATERSHED & KKTC BAY TERRAIN PBR SHADER
// =============================================================================

/**
 * Expected vertex attributes:
 *   - aMasks : vec4(snowMask, plainMask, wetlandMask, rockSlopeMask)
 *   - aAux   : vec4(forestMask, coastalBayMask, riverBedMask, borderMask)
 */
export function createBasinWaterTerrainMaterial({ sunDir = new THREE.Vector3(0.65, 0.6, -0.45) } = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uTime: { value: 0.0 },
    uPlainHydration: { value: 0.7 }, // 0 = dry drought ochre, 1 = lush irrigated emerald
    uDripMode: { value: 1.0 },       // 0 = Salma flood excess/runoff, 1 = Damla neat precision green
    uWetlandHealth: { value: 0.75 }, // 0 = dry cracked mudflats, 1 = thriving lush delta marsh
    uHoverPos: { value: new THREE.Vector3(9999, 9999, 9999) },
    uHoverActive: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.86,
    metalness: 0.0,
    envMapIntensity: 0.68,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute vec4 aMasks;
        attribute vec4 aAux;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vAux;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
        vMasks = aMasks;
        vAux = aAux;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform vec3 uSunDir;
        uniform float uTime;
        uniform float uPlainHydration;
        uniform float uDripMode;
        uniform float uWetlandHealth;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vAux;

        ${GLSL_NOISE_LIB}

        struct HavzaBiomeRes {
          vec3 albedo;
          vec3 emissive;
          float roughness;
          vec3 bumpGradW;
          float bumpStrength;
        };

        HavzaBiomeRes evalHavzaTerrain(vec3 wp, vec3 wn, vec4 masks, vec4 aux) {
          HavzaBiomeRes r;
          r.emissive = vec3(0.0);

          vec2 xz = wp.xz;
          float elev = wp.y;
          float ny = clamp(wn.y, 0.0, 1.0);
          float slopeAngle = acos(ny);

          vec3 macroF = fbm2DGrad(xz * 0.42 + vec2(3.2, -1.5));
          vec3 medF   = fbm2DGrad(xz * 1.75 + vec2(macroF.x * 0.5));
          vec3 fineF  = fbm2DGrad(xz * 6.80 + vec2(-2.1, 3.8));
          float microG = vnoise2D(xz * 26.0);
          float ridge  = ridgedFbm2D(xz * 2.2 + vec2(elev * 1.2, -elev * 0.8));

          float mSnow    = clamp(masks.x, 0.0, 1.0);
          float mPlain   = clamp(masks.y, 0.0, 1.0);
          float mWetland = clamp(masks.z, 0.0, 1.0);
          float mRock    = clamp(masks.w, 0.0, 1.0);

          float mForest  = clamp(aux.x, 0.0, 1.0);
          float mBaySea  = clamp(aux.y, 0.0, 1.0);
          float mRiver   = clamp(aux.z, 0.0, 1.0);
          float mKktc    = clamp(aux.w, 0.0, 1.0);

          // 1. Upland Anatolian foothills & mountain conifer slopes
          vec3 pineDeep  = vec3(0.036, 0.078, 0.032);
          vec3 hillOlive = vec3(0.115, 0.168, 0.068);
          vec3 drySteppe = vec3(0.265, 0.228, 0.140);
          vec3 col = mix(hillOlive, drySteppe, smoothstep(0.25, 0.80, macroF.x * 0.6 + medF.x * 0.4) * 0.65);
          col = mix(col, mix(pineDeep, hillOlive, fineF.x), smoothstep(0.08, 0.78, mForest));
          col *= mix(0.88, 1.12, microG);
          float rough = 0.88;

          // 2. Exposed alpine gorge & mountain rock cliffs
          float cliffFac = clamp(max(mRock * 0.88, smoothstep(0.42, 0.68, slopeAngle + (ridge - 0.5) * 0.14)), 0.0, 1.0);
          cliffFac *= (1.0 - mPlain * 0.85);
          vec3 rockCol = mix(vec3(0.095, 0.090, 0.082), vec3(0.235, 0.218, 0.195), smoothstep(0.2, 0.82, ridge * 0.55 + fineF.x * 0.45));
          col = mix(col, rockCol, cliffFac);
          rough = mix(rough, 0.82, cliffFac);

          // 3. Snow-capped Yukarı Çığır mountain headwaters
          float snowFac = smoothstep(0.16, 0.78, mSnow + (macroF.x - 0.5) * 0.20) * (1.0 - smoothstep(0.66, 0.95, slopeAngle) * 0.55);
          vec3 snowCol = mix(vec3(0.56, 0.68, 0.82), vec3(0.84, 0.89, 0.95), clamp(ny * 0.7 + 0.3, 0.0, 1.0));
          col = mix(col, snowCol, snowFac);
          rough = mix(rough, 0.60, snowFac);

          // 4. LIVE IRRIGATED AGRICULTURAL PLAIN (Orta Çığır Sulama Ovası)
          // Responds smoothly to uPlainHydration (drought/withdrawal) & uDripMode (Salma vs Damla)!
          float plainFac = smoothstep(0.08, 0.82, mPlain);
          vec2 parcelId = floor(xz * 0.88);
          float parcelVar = hash21(parcelId);
          vec2 parcelF = fract(xz * 0.88);
          float furrow = 0.5 + 0.5 * sin((parcelVar > 0.5 ? xz.x : xz.y) * 26.0);
          float parcelBorder = 1.0 - smoothstep(0.02, 0.055, min(min(parcelF.x, 1.0 - parcelF.x), min(parcelF.y, 1.0 - parcelF.y)));

          vec3 parchedOchre = vec3(0.465, 0.335, 0.155);
          vec3 salmaMud     = vec3(0.375, 0.295, 0.145); // waterlogged / salinized alkali runoff patches in Salma
          vec3 lushCropA    = vec3(0.075, 0.245, 0.062);
          vec3 lushCropB    = vec3(0.145, 0.310, 0.082);

          vec3 lushCrop = mix(lushCropA, lushCropB, parcelVar) * mix(0.90, 1.08, furrow);
          vec3 dryCrop  = mix(parchedOchre, salmaMud, (1.0 - uDripMode) * smoothstep(0.32, 0.78, macroF.x));
          // In Salma mode, evaporation & salinization stress visibly dulls crop vigor compared to precision Damla!
          float effHyd = clamp(uPlainHydration * mix(0.54, 1.05, uDripMode), 0.0, 1.0);
          vec3 plainCol = mix(dryCrop, lushCrop, smoothstep(0.12, 0.85, effHyd));
          // In Salma mode add patchy pale alkali/evaporation loss sheen on bare field margins
          float salmaWaste = (1.0 - uDripMode) * smoothstep(0.48, 0.84, medF.x) * 0.38;
          plainCol = mix(plainCol, vec3(0.52, 0.46, 0.32), salmaWaste);
          plainCol = mix(plainCol, vec3(0.21, 0.18, 0.13), parcelBorder * 0.42);

          col = mix(col, plainCol, plainFac);
          rough = mix(rough, mix(0.82, 0.52, (1.0 - uDripMode) * 0.35), plainFac);

          // 5. LIVE DOWNSTREAM DELTA WETLAND (Aşağı Çığır Sulak Alanı)
          float wetFac = smoothstep(0.08, 0.82, mWetland);
          vec3 dryDeltaMud = vec3(0.455, 0.345, 0.195);
          vec3 lushMarsh   = mix(vec3(0.038, 0.195, 0.105), vec3(0.085, 0.265, 0.125), fineF.x);
          vec3 deltaCol = mix(dryDeltaMud, lushMarsh, smoothstep(0.14, 0.82, uWetlandHealth));
          // Also warm-dry the downstream riverbank country east of border (x > 2.8) when wetland health collapses!
          float downDry = smoothstep(2.8, 5.2, wp.x) * (1.0 - smoothstep(0.15, 0.72, uWetlandHealth)) * (1.0 - mBaySea);
          col = mix(col, vec3(0.38, 0.30, 0.18), downDry * 0.48);
          // Cracked mud relief darkening when severely dried out
          deltaCol *= mix(mix(0.80, 1.14, ridge), 1.0, uWetlandHealth);
          col = mix(col, deltaCol, wetFac);
          rough = mix(rough, mix(0.90, 0.35, uWetlandHealth), wetFac);

          // 6. WET RIVER CHANNEL BED, KKTC MEDITERRANEAN COAST & SOUTHERN BAY SEABED
          float kktcLand = smoothstep(0.15, 0.75, mKktc) * smoothstep(-0.02, 0.05, elev);
          vec3 kktcCol = mix(vec3(0.24, 0.25, 0.14), vec3(0.11, 0.19, 0.08), fineF.x);
          kktcCol = mix(kktcCol, vec3(0.54, 0.47, 0.34), (1.0 - smoothstep(0.01, 0.12, elev)) * 0.75);
          col = mix(col, kktcCol, kktcLand * 0.82);

          float isSubmergedBay = smoothstep(0.02, -0.04, elev) * smoothstep(0.15, 0.65, mBaySea);
          vec3 baySand = mix(vec3(0.42, 0.39, 0.29), vec3(0.06, 0.19, 0.30), smoothstep(0.0, 0.85, max(-elev, 0.0)));
          col = mix(col, baySand, isSubmergedBay);
          // Damp dark pebble bed along active transboundary river channel
          col = mix(col, vec3(0.065, 0.062, 0.052), smoothstep(0.15, 0.85, mRiver) * 0.62);
          rough = mix(rough, 0.32, smoothstep(0.15, 0.85, mRiver) * 0.72);

          // Interactive 3D target hover ring
          if (uHoverActive > 0.01) {
            float dH = length(wp.xz - uHoverPos.xz);
            float pulse = 0.68 + 0.08 * sin(uTime * 5.0);
            float ring = smoothstep(pulse - 0.08, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
            float hA = clamp(ring * uHoverActive, 0.0, 1.0);
            col = mix(col, vec3(0.14, 0.88, 0.80), hA * 0.85);
            r.emissive += vec3(0.12, 0.72, 0.64) * hA * 0.65;
          }

          vec2 gF = fineF.yz * 0.42 + medF.yz * 0.22;
          vec3 gradW = vec3(gF.x, 0.0, gF.y);
          gradW.y += cos(elev * 9.5 + macroF.x * 1.5) * 0.32 * cliffFac;

          r.albedo = col;
          r.roughness = clamp(rough, 0.28, 0.95);
          r.bumpGradW = gradW;
          r.bumpStrength = mix(0.08, 0.25, cliffFac);
          return r;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        HavzaBiomeRes _hb = evalHavzaTerrain(vWorldPos, normalize(vWorldNormal), vMasks, vAux);
        diffuseColor.rgb *= _hb.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _hb.roughness;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _hb.emissive;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _hb.bumpGradW - nw * dot(_hb.bumpGradW, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - _hb.bumpStrength * gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'mv_havza_terrain_v1';
  return { material, uniforms };
}

// =============================================================================
// 5. SHARED STRATIFIED CRUST / BEDROCK CUTAWAY WALLS & FLOWING RIVER WATER
// =============================================================================

export function createStratifiedWallsMaterial({ blockBaseY = -2.6, isMarine = true } = {}) {
  const uniforms = {
    uBlockBaseY: { value: blockBaseY },
    uIsMarine: { value: isMarine ? 1.0 : 0.0 },
  };
  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.89,
    metalness: 0.0,
    envMapIntensity: 0.45,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute vec3 aWallData;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vWallData;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
        vWallData = aWallData;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uBlockBaseY;
        uniform float uIsMarine;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vWallData;

        ${GLSL_NOISE_LIB}
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        vec3 _wn = normalize(vWorldNormal);
        float wallU = abs(_wn.x) > 0.5 ? vWorldPos.z : vWorldPos.x;
        float wallY = vWorldPos.y;
        float bedrockY = vWallData.x;
        float topY = vWallData.y;
        float alluvThick = vWallData.z;

        float nM = fbm2D(vec2(wallU * 0.35, wallY * 0.65));
        float nF = fbm2D(vec2(wallU * 2.8, wallY * 5.2));
        float nG = vnoise2D(vec2(wallU * 20.0, wallY * 22.0));

        float dip = 0.14 * sin(wallU * 0.25 + 0.5) + (uIsMarine > 0.5 ? -0.05 * max(wallU + 4.0, 0.0) : 0.0);
        float zB = (wallY - dip) * 4.2 + nM * 0.36;
        float bedA = 0.5 + 0.5 * sin(zB * 3.14159);
        float bedB = 0.5 + 0.5 * sin(zB * 7.8 + 1.1 + nF * 0.6);
        float shale = smoothstep(0.76, 0.96, sin(zB * 14.2));

        // Continental crust -> denser dark basaltic oceanic crust transitions seaward in Mavi Vatan mode!
        float oceanicCrust = uIsMarine * smoothstep(2.0, 8.5, vWorldPos.x);
        vec3 baseDark  = mix(vec3(0.048, 0.044, 0.040), vec3(0.028, 0.036, 0.048), oceanicCrust);
        vec3 midRock   = mix(vec3(0.115, 0.106, 0.094), vec3(0.062, 0.075, 0.095), oceanicCrust);
        vec3 warmSand  = mix(vec3(0.185, 0.162, 0.132), vec3(0.105, 0.118, 0.138), oceanicCrust);

        vec3 bedCol = mix(midRock, warmSand, smoothstep(0.24, 0.78, bedA * 0.65 + bedB * 0.35));
        bedCol = mix(bedCol, baseDark, shale * 0.62);
        bedCol *= mix(0.90, 1.08, nF * 0.5 + nG * 0.5);
        bedCol *= mix(0.76, 1.0, smoothstep(uBlockBaseY, uBlockBaseY + 0.65, wallY));

        // Sedimentary shelf/alluvial cap layer
        float dz = wallY - bedrockY;
        float hasCap = smoothstep(0.04, 0.12, alluvThick);
        float capFac = hasCap * smoothstep(0.002, 0.028, dz + (nF - 0.5) * 0.02);
        vec3 capCol = mix(vec3(0.33, 0.27, 0.18), vec3(0.47, 0.40, 0.26), smoothstep(0.2, 0.82, 0.5 + 0.5 * sin(wallY * 14.0 + nM * 4.0)));
        capCol *= mix(0.92, 1.07, nG);
        float seam = hasCap * (1.0 - smoothstep(0.0, 0.03, abs(dz - 0.008))) * 0.50;

        vec3 finalCol = mix(bedCol, capCol, capFac);
        finalCol = mix(finalCol, vec3(0.030, 0.026, 0.022), seam);
        finalCol *= mix(1.0, 0.76, 1.0 - smoothstep(0.0, 0.07, max(topY - wallY, 0.0)));
        if (_wn.y < -0.5) finalCol = baseDark * 0.82;

        diffuseColor.rgb *= finalCol;
        float _wBump = cos(zB * 3.14159) * 0.26 + (nG - 0.5) * 0.16;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = vec3(0.0, _wBump * 0.18, 0.0);
          gT = gT - nw * dot(gT, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => (isMarine ? 'mv_crust_walls_marine_v1' : 'mv_crust_walls_basin_v1');
  return { material, uniforms };
}

/**
 * Animated reflective flowing water material for Transboundary River, Reservoir & KKTC Bay.
 */
export function createFlowingWaterMaterial({ isReservoir = false, opacity = 0.88 } = {}) {
  const uniforms = {
    uTime: { value: 0.0 },
    uFlowSpeed: { value: isReservoir ? 0.15 : 1.4 },
    uShallowCol: { value: new THREE.Color(isReservoir ? 0x16809c : 0x1e8ba6) },
    uDeepCol: { value: new THREE.Color(isReservoir ? 0x0b435e : 0x0e4d6a) },
  };

  const material = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: 0.06,
    metalness: 0.0,
    ior: 1.333,
    reflectivity: 0.90,
    clearcoat: 0.70,
    clearcoatRoughness: 0.045,
    envMapIntensity: 1.35,
    transparent: opacity < 0.99,
    opacity,
    depthWrite: opacity >= 0.95,
    side: THREE.FrontSide,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        varying vec2 vWuv;
        varying vec3 vWorldPos;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWuv = uv;
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uTime;
        uniform float uFlowSpeed;
        uniform vec3 uShallowCol;
        uniform vec3 uDeepCol;
        varying vec2 vWuv;
        varying vec3 vWorldPos;

        ${GLSL_NOISE_LIB}
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        float bankC = abs(vWuv.y * 2.0 - 1.0);
        float cProf = clamp(1.0 - bankC * bankC, 0.0, 1.0);
        vec3 nA = fbm2DGrad(vec2(vWuv.x * 2.6 - uTime * uFlowSpeed, vWuv.y * 5.2));
        vec3 nB = vnoise2DGrad(vec2(vWuv.x * 5.5 - uTime * uFlowSpeed * 1.35, vWuv.y * 9.0));
        vec2 _rwGrad = nA.yz * 0.08 + nB.yz * 0.045;

        vec3 wCol = mix(uShallowCol, uDeepCol, cProf * 0.85);
        float shimmer = smoothstep(0.55, 0.88, nA.x * 0.6 + nB.x * 0.4) * clamp(uFlowSpeed * 0.35, 0.0, 0.55);
        wCol = mix(wCol, vec3(0.76, 0.90, 0.96), shimmer * 0.35);
        diffuseColor.rgb = wCol;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nwP = normalize(vec3(-_rwGrad.x, 1.0, -_rwGrad.y));
          normal = normalize((viewMatrix * vec4(nwP, 0.0)).xyz);
        }
        `
      )
      .replace(
        '#include <clearcoat_normal_fragment_maps>',
        /* glsl */ `
        #include <clearcoat_normal_fragment_maps>
        #ifdef USE_CLEARCOAT
          clearcoatNormal = normal;
        #endif
        `
      );
  };

  material.customProgramCacheKey = () => (isReservoir ? 'mv_reservoir_water_v1' : 'mv_river_water_v1');
  return { material, uniforms };
}
