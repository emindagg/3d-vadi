/**
 * shaders.js — Photorealistic Terrain PBR, Stratified Cutaway Walls,
 * Animated Flowing River / Stagnant Oxbow Water & Procedural Atmospheric Sky PMREM.
 *
 * Uses Three.js r175 MeshStandardMaterial / MeshPhysicalMaterial with verified
 * onBeforeCompile hooks so all surfaces natively receive:
 *  - PCFSoftShadowMap directional sunlight shadows (including V-valley cliffs casting onto water)
 *  - Procedural Rayleigh/Mie atmospheric sky dome + sun-disc PMREM IBL reflections
 *  - ACESFilmicToneMapping, SRGBColorSpace, and cohesive atmospheric haze
 */

import * as THREE from 'three';

// =============================================================================
// SHARED GLSL PROCEDURAL NOISE & BIOME MATH LIBRARY
// =============================================================================

const GLSL_NOISE_LIB = /* glsl */ `
float hash21(vec2 p) {
  p = fract(p * vec2(234.34, 435.345));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}

float hash31(vec3 p) {
  p = fract(p * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return fract((p.x + p.y) * p.z);
}

// Smooth value noise with analytical 2D gradient (returns vec3(value, dN/dx, dN/dy))
vec3 vnoise2DGrad(vec2 x) {
  vec2 i = floor(x);
  vec2 f = fract(x);
  // Quintic C2 interpolation for artifact-free derivatives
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

  float val = k0 + k1 * u.x + k2 * u.y + k3 * u.x * u.y;
  vec2 grad = du * vec2(k1 + k3 * u.y, k2 + k3 * u.x);
  return vec3(val, grad);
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

float vnoise3D(vec3 x) {
  vec3 i = floor(x);
  vec3 f = fract(x);
  vec3 u = f * f * (3.0 - 2.0 * f);

  float n000 = hash31(i + vec3(0.0, 0.0, 0.0));
  float n100 = hash31(i + vec3(1.0, 0.0, 0.0));
  float n010 = hash31(i + vec3(0.0, 1.0, 0.0));
  float n110 = hash31(i + vec3(1.0, 1.0, 0.0));
  float n001 = hash31(i + vec3(0.0, 0.0, 1.0));
  float n101 = hash31(i + vec3(1.0, 0.0, 1.0));
  float n011 = hash31(i + vec3(0.0, 1.0, 1.0));
  float n111 = hash31(i + vec3(1.0, 1.0, 1.0));

  float nx00 = mix(n000, n100, u.x);
  float nx10 = mix(n010, n110, u.x);
  float nx01 = mix(n001, n101, u.x);
  float nx11 = mix(n011, n111, u.x);

  float nxy0 = mix(nx00, nx10, u.y);
  float nxy1 = mix(nx01, nx11, u.y);
  return mix(nxy0, nxy1, u.z);
}

// 4-octave FBM with analytical gradient (rotation matrix eliminates axis alignment)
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
// 1. PROCEDURAL ATMOSPHERIC SKY DOME PMREM ENVIRONMENT MAP
// =============================================================================

/**
 * Generates an HDR-like procedural atmospheric mountain sky + sun disc PMREM
 * environment texture so water reflects authentic sky gradients and crisp sun glints,
 * while terrain cliffs and meadows receive realistic outdoor sky/ground IBL bounce.
 */
export function createAtmosphericEnvironment(renderer, sunDir) {
  const pmremGenerator = new THREE.PMREMGenerator(renderer);
  pmremGenerator.compileEquirectangularShader();

  const envScene = new THREE.Scene();
  const sunNorm = sunDir.clone().normalize();

  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uSunDir: { value: sunNorm },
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

        // Crisp daylight alpine sky palette (linear scene-referred values)
        vec3 zenithCol  = vec3(0.14, 0.34, 0.68);
        vec3 midSkyCol  = vec3(0.42, 0.64, 0.88);
        vec3 horizonCol = vec3(0.84, 0.90, 0.96);
        vec3 warmHaze   = vec3(1.05, 0.96, 0.84);

        // Ground hemisphere bounce (subtle warm olive-stone earth reflection)
        vec3 groundHoriz = vec3(0.42, 0.44, 0.40);
        vec3 groundNadir = vec3(0.16, 0.17, 0.14);

        float sunDot = max(dot(d, uSunDir), 0.0);

        vec3 col;
        if (elev >= 0.0) {
          float tMid = pow(clamp(elev, 0.0, 1.0), 0.45);
          float tZen = pow(clamp(elev, 0.0, 1.0), 0.88);
          col = mix(horizonCol, midSkyCol, tMid);
          col = mix(col, zenithCol, tZen);

          // Mie forward-scattering warm atmospheric glow around sun azimuth
          float horizonBand = exp(-elev * 4.5);
          col = mix(col, warmHaze, horizonBand * pow(sunDot, 2.5) * 0.55);

          // Soft cirrus cloud veil luminance boost in upper sky
          float cloudBand = smoothstep(0.08, 0.45, elev) * (1.0 - smoothstep(0.55, 0.92, elev));
          float wisps = 0.5 + 0.5 * sin(d.x * 7.5 + d.z * 5.2) * cos(d.z * 9.1 - d.x * 4.3);
          col += vec3(0.14, 0.15, 0.16) * cloudBand * smoothstep(0.55, 0.95, wisps);
        } else {
          float tG = pow(clamp(-elev, 0.0, 1.0), 0.55);
          col = mix(groundHoriz, groundNadir, tG);
        }

        // High-energy solar aureole + sharp sun disc for genuine water specular glints
        float aureole = pow(sunDot, 16.0) * 0.85 + pow(sunDot, 140.0) * 3.8;
        float sunDisc = smoothstep(0.9982, 0.9994, sunDot) * 18.0;
        col += vec3(1.0, 0.94, 0.82) * (aureole + sunDisc);

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const domeGeo = new THREE.SphereGeometry(50, 48, 32);
  const domeMesh = new THREE.Mesh(domeGeo, skyMat);
  envScene.add(domeMesh);

  const renderTarget = pmremGenerator.fromScene(envScene, 0.012);

  domeGeo.dispose();
  skyMat.dispose();
  pmremGenerator.dispose();

  return {
    envMap: renderTarget.texture,
    dispose() {
      renderTarget.dispose();
    },
  };
}

// =============================================================================
// 2. MUSEUM / SCIENTIFIC-ATLAS ATMOSPHERIC BACKDROP DOME & CONTACT SHADOW
// =============================================================================

/**
 * Subtle luminous daylight cartographic sky-mist backdrop sphere.
 * Keeps the 3D cutaway diorama bright, grounded, and readable behind floating HUD panels.
 */
export function createSkyBackdropMesh(sunDir) {
  const sunNorm = sunDir.clone().normalize();
  const geo = new THREE.SphereGeometry(165, 40, 28);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    depthTest: true,
    fog: false,
    uniforms: {
      uSunDir: { value: sunNorm },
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

        // Clean National Geographic / ArcGIS Earth alpine daylight backdrop (sRGB-calibrated)
        vec3 zenith  = vec3(0.62, 0.75, 0.87);
        vec3 horizon = vec3(0.87, 0.91, 0.95);
        vec3 lower   = vec3(0.79, 0.83, 0.88);
        vec3 warmSun = vec3(0.96, 0.93, 0.88);

        vec3 col = h >= 0.0
          ? mix(horizon, zenith, pow(clamp(h, 0.0, 1.0), 0.62))
          : mix(horizon, lower, pow(clamp(-h, 0.0, 1.0), 0.55));

        float sunGlow = pow(max(dot(d, uSunDir), 0.0), 5.0) * smoothstep(-0.15, 0.35, h);
        col = mix(col, warmSun, sunGlow * 0.28);

        // Convert gentle sRGB design colors into linear space so ACES output matches cleanly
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
  mesh.name = 'Sky_Backdrop';
  return mesh;
}

/**
 * Grounded soft ambient-occlusion plinth shadow directly underneath the 20 x 14 cutaway block.
 */
export function createGroundShadowPlane(blockBaseY = -1.8, domainX = 20.0, domainZ = 14.0) {
  const padX = domainX + 12.0;
  const padZ = domainZ + 12.0;
  const geo = new THREE.PlaneGeometry(padX, padZ);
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
        // Signed distance to the exact rectangular footprint of the stratigraphic block
        vec2 q = abs(vXZ - vec2(0.35, -0.25)) - uHalfExtents;
        float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);

        // Soft core contact shadow + broad diffuse bounce penumbra
        float coreShadow = 1.0 - smoothstep(-0.3, 1.35, dist);
        float softHalo   = 1.0 - smoothstep(0.0, 4.8, dist);
        float alpha = clamp(coreShadow * 0.34 + softHalo * 0.14, 0.0, 0.45);
        if (alpha < 0.004) discard;

        vec3 shadowCol = vec3(0.09, 0.12, 0.16);
        gl_FragColor = vec4(shadowCol, alpha);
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
// 3. PHOTOREALISTIC TERRAIN PBR SHADER (Natural DEM + Toggleable Highlight)
// =============================================================================

/**
 * Photorealistic alpine/fluvial DEM terrain material with smooth toggleable
 * Educational Erosion/Deposition Highlight mode (`uHighlight` 0..1).
 *
 * Expected vertex attributes on BufferGeometry:
 *   - position : Three.js Y-up (x = gx, y = gz, z = -gy)
 *   - normal   : smooth central-difference world normal
 *   - aMasks   : vec4(erosion, deposition, floodplain, wetness)
 *   - aExtra   : vec4(rockHint, oxbowMask, plugMask, terraceHint)
 */
export function createTerrainMaterial({ blockBaseY = -1.8, sunDir = new THREE.Vector3(0.6, 0.65, 0.45) } = {}) {
  const uniforms = {
    uHighlight: { value: 0.0 },
    uU: { value: 0.0 },
    uSunDir: { value: sunDir.clone().normalize() },
    uBlockBaseY: { value: blockBaseY },
    uHoverPos: { value: new THREE.Vector3(9999.0, 9999.0, 9999.0) },
    uHoverActive: { value: 0.0 },
    uTime: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.86,
    metalness: 0.0,
    envMapIntensity: 0.65,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    // --- VERTEX SHADER ---
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute vec4 aMasks;
        attribute vec4 aExtra;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vExtra;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
        vMasks = aMasks;
        vExtra = aExtra;
        `
      );

    // --- FRAGMENT SHADER ---
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uHighlight;
        uniform float uU;
        uniform vec3 uSunDir;
        uniform float uBlockBaseY;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;
        uniform float uTime;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vExtra;

        ${GLSL_NOISE_LIB}

        struct TerrainBiomeResult {
          vec3 albedo;
          float roughness;
          vec3 bumpGradW;
          float bumpStrength;
        };

        TerrainBiomeResult evaluateTerrainBiome(vec3 wp, vec3 wn, vec4 masks, vec4 extra) {
          TerrainBiomeResult res;

          vec2 xz = wp.xz;
          float elev = wp.y;

          // True geometric slope (0 = horizontal flat, 1 = vertical cliff)
          float ny = clamp(wn.y, 0.0, 1.0);
          float slope = 1.0 - ny;
          float slopeAngle = acos(ny); // radians

          // Sunlit vs shaded aspect (south/sun-facing dry scrub vs cool moist moss/conifer)
          vec2 hNorm = length(wn.xz) > 0.001 ? normalize(wn.xz) : vec2(0.0);
          float sunAspect = dot(hNorm, normalize(uSunDir.xz)) * clamp(slope * 3.5, 0.0, 1.0);

          // Multi-scale coherent procedural detail
          vec3 macroFbm  = fbm2DGrad(xz * 0.42 + vec2(3.1, -1.7));
          vec3 medFbm    = fbm2DGrad(xz * 1.65 + vec2(macroFbm.x * 0.55));
          vec3 fineFbm   = fbm2DGrad(xz * 6.80 + vec2(-2.4, 5.1));
          float microGr  = vnoise2D(xz * 26.0);
          float ultraGr  = vnoise2D(xz * 68.0);
          float ridgeRock = ridgedFbm2D(xz * 2.25 + vec2(elev * 1.4, -elev * 0.9));

          // Sedimentary strata bands on exposed steep cliff walls & dendritic gullies
          float strataCoord = elev * 10.5 + macroFbm.x * 1.35 + medFbm.x * 0.45;
          float strataBand = 0.5 + 0.5 * sin(strataCoord * 3.14159);
          float strataFine = 0.5 + 0.5 * sin(strataCoord * 11.0 + fineFbm.x * 2.4);

          // Unpack dynamic geomorphic masks
          float mErosion    = clamp(masks.x, 0.0, 1.0);
          float mDeposition = clamp(masks.y, 0.0, 1.0);
          float mFloodplain = clamp(masks.z, 0.0, 1.0);
          float mWetness    = clamp(masks.w, 0.0, 1.0);

          float mRockHint   = clamp(extra.x, 0.0, 1.0);
          float mOxbow      = clamp(extra.y, 0.0, 1.0);
          float mPlug       = clamp(extra.z, 0.0, 1.0);
          float mTerrace    = clamp(extra.w, 0.0, 1.0);

          // -------------------------------------------------------------------
          // LAYER 1: Upland Highland Forest, Conifer Canopy & Alpine Scrub
          // (Linearized earthy alpine tones — zero neon plastic green!)
          // -------------------------------------------------------------------
          vec3 coniferDeep   = vec3(0.042, 0.088, 0.032); // deep pine-olive shadow
          vec3 coniferMid    = vec3(0.082, 0.145, 0.052); // conifer highland foliage
          vec3 mossOlive     = vec3(0.118, 0.185, 0.068); // moist shaded moss slope
          vec3 dryRidgeGrass = vec3(0.205, 0.230, 0.095); // sunlit dry crest grass
          vec3 dryHeathSoil  = vec3(0.195, 0.160, 0.098); // exposed dry ridge soil

          // Canopy clumping texture simulates aerial forest micro-texture
          float canopyClump = smoothstep(0.22, 0.80, medFbm.x * 0.55 + fineFbm.x * 0.45);
          float microFoliage = mix(0.84, 1.16, smoothstep(0.18, 0.85, microGr * 0.65 + ultraGr * 0.35));
          vec3 uplandCol = mix(coniferDeep, coniferMid, canopyClump);

          // Cool shaded flanks lean mossy; high sunlit crests warm into golden-olive alpine meadow
          float elevHigh = smoothstep(1.35, 3.15, elev + (macroFbm.x - 0.5) * 0.45);
          float dryCrest = clamp(elevHigh * 0.65 + max(sunAspect, 0.0) * 0.55 + (macroFbm.x - 0.45) * 0.40, 0.0, 1.0);
          uplandCol = mix(uplandCol, mossOlive, smoothstep(-0.35, -0.05, sunAspect) * 0.45);
          uplandCol = mix(uplandCol, dryRidgeGrass, dryCrest * 0.72);
          uplandCol = mix(uplandCol, dryHeathSoil, smoothstep(0.68, 0.96, dryCrest) * 0.42);
          uplandCol *= microFoliage;

          // Subtle talus / colluvial soil on moderate valley flanks (16° - 26°)
          float soilSlopeMask = smoothstep(0.24, 0.48, slopeAngle + (medFbm.x - 0.5) * 0.12);
          vec3 colluvialSoil = mix(vec3(0.165, 0.128, 0.082), vec3(0.245, 0.192, 0.128), fineFbm.x);
          uplandCol = mix(uplandCol, colluvialSoil, soilSlopeMask * 0.62);

          // -------------------------------------------------------------------
          // LAYER 2: Weathered Granite / Limestone Cliff Rock Outcrops
          // (Steep V-valley walls, dendritic incised gullies, terrace risers!)
          // -------------------------------------------------------------------
          float cliffNoise = (medFbm.x - 0.5) * 0.14 + (ridgeRock - 0.5) * 0.10;
          float cliffFromSlope = smoothstep(0.42, 0.68, slopeAngle + cliffNoise);
          float rockFactor = clamp(max(cliffFromSlope, mRockHint * 0.88), 0.0, 1.0);
          // Protect flat floodplain from stray rock unless genuinely steep cut-bank/riser
          rockFactor *= (1.0 - mFloodplain * 0.85 * (1.0 - smoothstep(0.46, 0.66, slopeAngle)));

          vec3 rockDark   = vec3(0.088, 0.082, 0.074); // #55504A deep weathered granite
          vec3 rockMid    = vec3(0.155, 0.142, 0.126); // #6E6860 limestone/slate face
          vec3 rockLight  = vec3(0.235, 0.215, 0.188); // sunlit warm limestone ledge
          vec3 rockLichen = vec3(0.175, 0.185, 0.135); // subtle mineral/lichen patina

          vec3 rockCol = mix(rockDark, rockMid, smoothstep(0.20, 0.82, strataBand * 0.6 + ridgeRock * 0.4));
          rockCol = mix(rockCol, rockLight, smoothstep(0.55, 0.92, strataFine * 0.55 + fineFbm.x * 0.45) * 0.65);
          rockCol = mix(rockCol, rockLichen, smoothstep(0.58, 0.86, macroFbm.x) * 0.25);
          // Dark fractured crevices inside rock faces
          rockCol *= mix(0.74, 1.08, smoothstep(0.15, 0.85, ridgeRock * 0.6 + microGr * 0.4));

          vec3 col = mix(uplandCol, rockCol, rockFactor);
          float rough = mix(0.90, 0.82, rockFactor);

          // -------------------------------------------------------------------
          // LAYER 3: River Terrace Step Accent (Subtle dry meadow/gravel riser)
          // -------------------------------------------------------------------
          if (mTerrace > 0.01) {
            vec3 terraceSoil = mix(vec3(0.185, 0.165, 0.118), vec3(0.135, 0.175, 0.082), fineFbm.x);
            col = mix(col, terraceSoil, mTerrace * 0.45 * (1.0 - rockFactor * 0.6));
          }

          // -------------------------------------------------------------------
          // LAYER 4: Fertile Alluvial Floodplain Meadow + Scroll-Bar Swales
          // -------------------------------------------------------------------
          float fpFac = smoothstep(0.05, 0.85, mFloodplain);
          // Arcuate scroll-bar ridge & moist swale streaks fanning across the floodplain
          vec2 swaleWarp = xz * 0.55 + vec2(macroFbm.x * 1.4, medFbm.x * 1.1);
          float swaleWave = 0.5 + 0.5 * sin(swaleWarp.x * 2.8 + swaleWarp.y * 3.9 + medFbm.x * 2.5);
          float swaleMoisture = smoothstep(0.20, 0.82, swaleWave * 0.65 + macroFbm.x * 0.35);

          vec3 fpWetSwale = vec3(0.088, 0.152, 0.058); // damp rich marshy swale green
          vec3 fpMeadow   = vec3(0.158, 0.245, 0.088); // lush fertile alluvial meadow
          vec3 fpDryScroll = vec3(0.215, 0.275, 0.112); // slightly brighter scroll-bar crest

          vec3 fpCol = mix(fpWetSwale, fpMeadow, swaleMoisture);
          fpCol = mix(fpCol, fpDryScroll, smoothstep(0.62, 0.94, swaleWave) * 0.55);
          fpCol *= mix(0.88, 1.10, microGr * 0.55 + fineFbm.x * 0.45);

          // In highlight mode, gently calm floodplain saturation slightly so cut-bank/point-bar pop
          fpCol = mix(fpCol, fpCol * vec3(0.95, 1.03, 0.92), uHighlight * 0.4);

          col = mix(col, fpCol, fpFac * (1.0 - rockFactor * 0.65));
          rough = mix(rough, mix(0.84, 0.78, swaleMoisture), fpFac);

          // -------------------------------------------------------------------
          // LAYER 5: Inner Point-Bar Gravel & Sandbars + Stage-4 Cutoff Plugs
          // -------------------------------------------------------------------
          float depFac = smoothstep(0.04, 0.78, mDeposition);
          float plugFac = smoothstep(0.08, 0.82, mPlug);
          float barTotal = clamp(max(depFac, plugFac), 0.0, 1.0);

          // Natural layered pebble/gravel -> warm buff fluvial sandbar
          float pebbleTex = smoothstep(0.18, 0.84, microGr * 0.50 + ultraGr * 0.50);
          float sandRipple = 0.5 + 0.5 * sin((xz.x * 5.2 + xz.y * 4.4) + fineFbm.x * 3.8);

          vec3 natGravel = vec3(0.305, 0.262, 0.200); // washed river gravel / cobbles
          vec3 natBuff   = vec3(0.545, 0.458, 0.312); // natural warm buff fluvial sand
          vec3 natPlug   = vec3(0.605, 0.510, 0.352); // dry raised alluvial plug sand

          vec3 natDepCol = mix(natGravel, natBuff, smoothstep(0.12, 0.84, depFac * 0.65 + sandRipple * 0.35));
          natDepCol = mix(natDepCol, natPlug, plugFac * 0.68);
          natDepCol *= mix(0.86, 1.12, pebbleTex);

          // Educational highlight palette: warm sand gold (#E8C97A / #D6B15C linearized)
          vec3 eduSandDark = vec3(0.660, 0.445, 0.115);
          vec3 eduSandGold = vec3(0.810, 0.585, 0.185);
          vec3 eduDepCol = mix(eduSandDark, eduSandGold, 0.45 + 0.35 * sandRipple + 0.20 * plugFac);
          eduDepCol *= mix(0.90, 1.08, pebbleTex);

          vec3 depCol = mix(natDepCol, eduDepCol, uHighlight);
          // Slightly stronger coverage when Educational Highlight Mode is enabled
          float depBlend = clamp(barTotal * mix(0.92, 1.0, uHighlight), 0.0, 1.0);
          col = mix(col, depCol, depBlend);
          rough = mix(rough, mix(0.80, 0.72, sandRipple), depBlend);

          // -------------------------------------------------------------------
          // LAYER 6: Outer Cut-Bank Eroding Slumped Earth / Terracotta Scarp
          // -------------------------------------------------------------------
          float eroFac = smoothstep(0.05, 0.72, mErosion);
          // Vertical erosion rill & slump striations along steep undercut banks
          float rillStr = 0.5 + 0.5 * sin(xz.x * 16.0 - xz.y * 14.0 + fineFbm.x * 4.0);
          float slumpBand = 0.5 + 0.5 * sin(elev * 22.0 + medFbm.x * 3.0);

          // Natural raw iron-rich clay & slumped bank earth
          vec3 natClayDark  = vec3(0.168, 0.076, 0.036);
          vec3 natClayOchre = vec3(0.325, 0.146, 0.066);
          vec3 natEroCol = mix(natClayDark, natClayOchre, slumpBand * 0.55 + rillStr * 0.45);
          natEroCol *= mix(0.86, 1.12, microGr);

          // Educational highlight palette: vivid warm terracotta (#C8501A / #9B360B linearized)
          vec3 eduTerraDark  = vec3(0.355, 0.055, 0.012);
          vec3 eduTerraLight = vec3(0.585, 0.105, 0.018);
          vec3 eduEroCol = mix(eduTerraDark, eduTerraLight, slumpBand * 0.50 + rillStr * 0.50);
          eduEroCol *= mix(0.88, 1.10, microGr);

          vec3 eroCol = mix(natEroCol, eduEroCol, uHighlight);
          float eroBlend = clamp(eroFac * mix(0.88, 0.98, uHighlight), 0.0, 1.0);
          col = mix(col, eroCol, eroBlend);
          rough = mix(rough, 0.83, eroBlend);

          // -------------------------------------------------------------------
          // LAYER 7: Wet Riverbank Silt / Pebble Margin & Submerged Bed
          // -------------------------------------------------------------------
          float wetFac = smoothstep(0.06, 0.88, mWetness);
          vec3 wetPebbleCol = mix(vec3(0.048, 0.044, 0.036), vec3(0.088, 0.078, 0.062), pebbleTex);
          // In highlight mode keep wet darkening gentle so cut-bank/point-bar bands stay clear
          float wetStrength = wetFac * mix(0.68, 0.42, uHighlight);
          col = mix(col, wetPebbleCol, wetStrength);
          // Wet shoreline glisten (low roughness along damp pebble edge)
          rough = mix(rough, 0.28, wetFac * 0.78);

          // Subtle marshy wetland edge around detached Stage-4 oxbow basin
          float oxRim = smoothstep(0.08, 0.70, mOxbow) * (1.0 - smoothstep(0.70, 0.96, mOxbow));
          col = mix(col, vec3(0.065, 0.115, 0.068), oxRim * 0.42);

          // Subtle crevice / valley-bottom AO darkening for sculpted DEM depth
          float cavityAO = mix(0.86, 1.04, smoothstep(-0.35, 2.20, elev));
          col *= cavityAO;

          // -------------------------------------------------------------------
          // INTERACTIVE 3D TARGET HOVER RING (Görev Modu discovery cursor)
          // -------------------------------------------------------------------
          if (uHoverActive > 0.01) {
            float dH = length(wp.xz - uHoverPos.xz);
            float pulse = 0.58 + 0.07 * sin(uTime * 5.2);
            float ringOuter = smoothstep(pulse - 0.07, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
            float dotCenter = 1.0 - smoothstep(0.05, 0.13, dH);
            float hAlpha = clamp((ringOuter * 0.92 + dotCenter * 0.75) * uHoverActive, 0.0, 1.0);
            col = mix(col, vec3(0.18, 0.88, 0.76), hAlpha * 0.85);
          }

          // -------------------------------------------------------------------
          // ANALYTICAL WORLD-SPACE NORMAL PERTURBATION (Micro-Relief Detail)
          // -------------------------------------------------------------------
          // Combine fine terrain relief + rock strata/fracture + sand/gravel micro-grain
          vec2 gradFine = fineFbm.yz * 0.45 + medFbm.yz * 0.25;
          vec3 gradW = vec3(gradFine.x, 0.0, gradFine.y);

          // Add horizontal strata ledge gradient on steep cliff faces & cut banks
          float strataDeriv = cos(strataCoord * 3.14159) * 3.14159 * 0.35;
          gradW.y += strataDeriv * (rockFactor * 0.85 + eroFac * 0.45);

          // Biome-calibrated bump strength (strong crisp rock ledges, gentle meadow)
          float bumpStr = mix(0.11, 0.26, rockFactor);
          bumpStr = mix(bumpStr, 0.07, fpFac * (1.0 - barTotal));
          bumpStr = mix(bumpStr, 0.12, barTotal);
          bumpStr = mix(bumpStr, 0.20, eroFac);

          res.albedo = col;
          res.roughness = clamp(rough, 0.22, 0.96);
          res.bumpGradW = gradW;
          res.bumpStrength = bumpStr;
          return res;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        TerrainBiomeResult _biome = evaluateTerrainBiome(vWorldPos, normalize(vWorldNormal), vMasks, vExtra);
        diffuseColor.rgb *= _biome.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _biome.roughness;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          // Project procedural world gradient onto surface tangent plane -> zero UV seam, zero dFdx artifacts
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _biome.bumpGradW - nw * dot(_biome.bumpGradW, nw);
          vec3 nwPert = normalize(nw - _biome.bumpStrength * gT);
          vec3 nvPert = normalize((viewMatrix * vec4(nwPert, 0.0)).xyz);
          normal = normalize(mix(normal, nvPert, 0.92));
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'akarsu_terrain_pbr_v1';
  return { material, uniforms };
}

// =============================================================================
// 4. STRATIGRAPHIC CUTAWAY BLOCK WALLS SHADER (Bedrock Strata + Alluvial Lens)
// =============================================================================

/**
 * Geological stratigraphic cutaway walls shader.
 * Renders realistic layered sedimentary bedrock (sandstone / limestone / shale beds)
 * cleanly separated by a dark unconformity contact seam from the dynamically thickening
 * sandy-gravel alluvial valley-fill lens on all 4 vertical cutaway faces.
 *
 * Expected vertex attributes on cutaway walls BufferGeometry:
 *   - position  : Three.js Y-up
 *   - normal    : crisp flat outward wall normal
 *   - aWallData : vec3(bedrockY, topTerrainY, alluvThickness)
 */
export function createBlockWallsMaterial({ blockBaseY = -1.8 } = {}) {
  const uniforms = {
    uBlockBaseY: { value: blockBaseY },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.88,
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
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vWallData;

        ${GLSL_NOISE_LIB}

        struct WallStratResult {
          vec3 albedo;
          float roughness;
          float strataBump;
        };

        WallStratResult evaluateWallStratigraphy(vec3 wp, vec3 wn, vec3 wd) {
          WallStratResult outR;

          float bedrockY = wd.x;
          float topY = wd.y;
          float alluvThick = wd.z;

          // Horizontal coordinate along whichever vertical cutaway face we are on
          float wallU = abs(wn.x) > 0.5 ? wp.z : wp.x;
          float wallY = wp.y;

          // Gently undulating sedimentary dip (subtle natural geological folding)
          float fold = 0.08 * sin(wallU * 0.28 + 0.4) + 0.035 * cos(wallU * 0.65 - 0.9);
          float nMacro = fbm2D(vec2(wallU * 0.35, wallY * 0.65));
          float nFine  = fbm2D(vec2(wallU * 2.8, wallY * 5.2));
          float nGrain = vnoise2D(vec2(wallU * 18.0, wallY * 22.0));

          // -------------------------------------------------------------------
          // A. LAYERED SEDIMENTARY BEDROCK (limestone / sandstone / dark shale)
          // -------------------------------------------------------------------
          float zBed = (wallY + fold) * 4.6 + nMacro * 0.35;
          float majorBed = 0.5 + 0.5 * sin(zBed * 3.14159);
          float midBed   = 0.5 + 0.5 * sin(zBed * 7.4 + 1.2 + nFine * 0.8);
          float thinShale = smoothstep(0.76, 0.96, sin(zBed * 14.5 + 0.5));

          vec3 shaleDark    = vec3(0.048, 0.043, 0.038); // dark shale lamina
          vec3 limestoneMid = vec3(0.108, 0.098, 0.086); // weathered limestone grey-umber
          vec3 sandstoneWrm = vec3(0.168, 0.146, 0.118); // warm silty sandstone bed
          vec3 ironTint     = vec3(0.155, 0.112, 0.076); // oxidized iron mineral band

          vec3 bedCol = mix(limestoneMid, sandstoneWrm, smoothstep(0.25, 0.78, majorBed * 0.65 + midBed * 0.35));
          bedCol = mix(bedCol, ironTint, smoothstep(0.62, 0.88, sin(zBed * 2.1 + 2.4) * 0.5 + 0.5) * 0.45);
          bedCol = mix(bedCol, shaleDark, thinShale * 0.68);

          // Subtle natural fracture cleavage + fine sandstone grain (no harsh vertical stripes)
          float jointNoise = vnoise2D(vec2(wallU * 0.72 + nMacro * 0.45, wallY * 0.42));
          float jointLine = smoothstep(0.955, 0.995, 1.0 - abs(jointNoise * 2.0 - 1.0));
          bedCol *= mix(0.90, 1.07, nFine * 0.5 + nGrain * 0.5);
          bedCol *= (1.0 - jointLine * 0.11);

          // Subtle basal weight darkening near block base
          float baseDark = smoothstep(uBlockBaseY, uBlockBaseY + 0.55, wallY);
          bedCol *= mix(0.78, 1.0, baseDark);

          // -------------------------------------------------------------------
          // B. DYNAMICALLY THICKENING ALLUVIAL VALLEY-FILL LENS
          // -------------------------------------------------------------------
          float dz = wallY - bedrockY;
          float hasAlluv = smoothstep(0.035, 0.095, alluvThick);
          // Slight natural wavy gravel contact
          float dzPert = dz + (nFine - 0.5) * 0.022;
          float alluvFac = hasAlluv * smoothstep(0.002, 0.024, dzPert);

          // Natural organic fluvial sand/silt lenses & fine pebble clast texture (non-zebra)
          float lensWave = 0.5 + 0.5 * sin(wallY * 14.5 + nMacro * 5.2 + nFine * 2.4);
          float fineLamina = 0.5 + 0.5 * sin(wallY * 32.0 + nFine * 4.5);
          float gravelSpeck = smoothstep(0.64, 0.93, vnoise2D(vec2(wallU * 28.0, wallY * 34.0)));
          float pebbleCoarse = smoothstep(0.72, 0.95, vnoise2D(vec2(wallU * 14.0 + 3.1, wallY * 18.0)));

          vec3 alluvSilt   = vec3(0.365, 0.282, 0.168); // warm silty alluvial horizon
          vec3 alluvSand   = vec3(0.495, 0.402, 0.248); // natural buff fluvial sand fill
          vec3 alluvGravel = vec3(0.285, 0.252, 0.205); // basal river gravel clasts

          float lensMix = smoothstep(0.20, 0.82, lensWave * 0.52 + fineLamina * 0.23 + nFine * 0.25);
          vec3 alluvCol = mix(alluvSilt, alluvSand, lensMix);
          alluvCol *= mix(0.92, 1.07, nGrain);
          // Basal pebble lag concentrates subtly near the bedrock unconformity
          float basalZone = 1.0 - smoothstep(0.0, 0.42, dz);
          alluvCol = mix(alluvCol, alluvGravel, clamp((gravelSpeck * 0.35 + pebbleCoarse * 0.25) * (0.35 + 0.65 * basalZone), 0.0, 0.48));

          // Sharp dark unconformity contact seam between bedrock and overlying alluvium
          float seamDist = abs(dzPert - 0.008);
          float seamFac = hasAlluv * (1.0 - smoothstep(0.0, 0.028, seamDist)) * 0.52;

          vec3 col = mix(bedCol, alluvCol, alluvFac);
          col = mix(col, vec3(0.032, 0.026, 0.020), seamFac);

          // Subtle top-rim soil/turf overhang contact shadow right beneath terrain surface
          float topDist = max(topY - wallY, 0.0);
          float turfLip = 1.0 - smoothstep(0.0, 0.065, topDist);
          col *= mix(1.0, 0.72, turfLip);

          // Flat bottom cap stays deep dark slate bedrock
          if (wn.y < -0.5) {
            col = shaleDark * 0.85;
          }

          outR.albedo = col;
          outR.roughness = mix(0.90, 0.80, alluvFac);
          outR.strataBump = mix(
            cos(zBed * 3.14159) * 0.35 + cos(zBed * 7.4 + 1.2) * 0.22 + (nGrain - 0.5) * 0.18,
            cos(wallY * 26.0 + wallU * 2.2) * 0.20 + (nGrain - 0.5) * 0.24,
            alluvFac
          );
          return outR;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        WallStratResult _wstrat = evaluateWallStratigraphy(vWorldPos, normalize(vWorldNormal), vWallData);
        diffuseColor.rgb *= _wstrat.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _wstrat.roughness;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          // Subtle sedimentary horizontal ledge perturbation along Y
          vec3 gT = vec3(0.0, _wstrat.strataBump * 0.22, 0.0);
          gT = gT - nw * dot(gT, nw);
          vec3 nwPert = normalize(nw - gT);
          normal = normalize((viewMatrix * vec4(nwPert, 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'akarsu_block_walls_v1';
  return { material, uniforms };
}

// =============================================================================
// 5. PHOTOREALISTIC ANIMATED WATER SHADER (Active River + Stage-4 Oxbow Lake)
// =============================================================================

/**
 * Photorealistic water material using MeshPhysicalMaterial (IOR 1.333, clearcoat,
 * PMREM sky reflections, PCFSoftShadowMap shadow reception) + custom GLSL:
 *  - Dual/triple-layer scrolling procedural wave normal map strictly aligned with
 *    local channel tangent (`aFlowDir`, scrolling downstream along UV.x)
 *  - Beer-Lambert depth absorption (translucent olive-turquoise shallows -> deep thalweg)
 *  - Subtle whitewater micro-foam along fast outer cut-bank shear & steep Stage 1 rapids
 *  - Calm emerald-teal stagnant shader variant for Stage-4 Oxbow Lake (`isOxbow = true`)
 *
 * Expected vertex attributes on Water BufferGeometry:
 *   - position   : Three.js Y-up
 *   - normal     : smooth water surface normal (~0, 1, 0)
 *   - uv         : x = cumulative arc length (BU increasing downstream), y = 0..1 bank-to-bank
 *   - aFlowDir   : vec3 unit downstream tangent in Three.js world space
 *   - aWaterData : vec4(depthBU, absCurvature, outerShear, visibilityWeight)
 */
export function createWaterMaterial({ sunDir = new THREE.Vector3(0.6, 0.65, 0.45), isOxbow = false } = {}) {
  const uniforms = {
    uTime: { value: 0.0 },
    uU: { value: 0.0 },
    uSunDir: { value: sunDir.clone().normalize() },
    uIsOxbow: { value: isOxbow ? 1.0 : 0.0 },
  };

  const material = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: isOxbow ? 0.055 : 0.068,
    metalness: 0.0,
    ior: 1.333,
    reflectivity: isOxbow ? 0.78 : 0.90,
    clearcoat: isOxbow ? 0.58 : 0.68,
    clearcoatRoughness: isOxbow ? 0.045 : 0.05,
    envMapIntensity: isOxbow ? 1.02 : 1.32,
    transparent: false,
    side: THREE.FrontSide,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        attribute vec3 aFlowDir;
        attribute vec4 aWaterData;
        varying vec2 vWaterUv;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vFlowDir;
        varying vec4 vWaterData;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vWaterUv = uv;
        vWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);
        vFlowDir = normalize(mat3(modelMatrix) * aFlowDir);
        vWaterData = aWaterData;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uTime;
        uniform float uU;
        uniform vec3 uSunDir;
        uniform float uIsOxbow;

        varying vec2 vWaterUv;
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vFlowDir;
        varying vec4 vWaterData;

        ${GLSL_NOISE_LIB}

        struct WaterEvalResult {
          vec3 albedo;
          float roughness;
          vec3 perturbedWorldNormal;
          vec3 sunSparkle;
        };

        WaterEvalResult evaluateWaterSurface(vec2 uv, vec3 wp, vec3 wn, vec3 flowT, vec4 wData) {
          WaterEvalResult outW;

          float bankCoord = abs(uv.y * 2.0 - 1.0); // 0 = center, 1 = bank edge
          float bankProfile = clamp(1.0 - bankCoord * bankCoord, 0.0, 1.0);

          // Physical channel depth combining exported depth and cross-profile
          float depth = max(wData.x, 0.04) * (0.30 + 0.70 * bankProfile);
          float absCurv = clamp(wData.y, 0.0, 1.5);
          float outerShear = clamp(wData.z, 0.0, 1.0);

          // Construct orthonormal channel frame (T = downstream, B = cross-bank, N = up)
          vec3 N = normalize(wn);
          vec3 T = flowT - N * dot(flowT, N);
          T = length(T) > 0.001 ? normalize(T) : vec3(1.0, 0.0, 0.0);
          vec3 B = normalize(cross(N, T));

          // Downstream flow velocity decreases gently as river gradient flattens (Stage 1 -> 4)
          float flowSpeed = mix(1.85, 1.05, uU);

          vec2 waveGrad = vec2(0.0);
          float foamNoise = 0.0;

          if (uIsOxbow < 0.5) {
            // --- ACTIVE FLOWING RIVER: Dual-layer downstream waves + capillary shimmer ---
            // Subtracting speed * uTime from uv.x makes wave crests visibly travel DOWNSTREAM (+uv.x)
            vec2 pA = vec2(uv.x * 1.45 - uTime * flowSpeed * 1.15, uv.y * 5.8 + sin(uv.x * 0.9) * 0.25);
            vec2 pB = vec2(uv.x * 2.95 - uTime * flowSpeed * 0.82, uv.y * 10.5 - uTime * 0.14);
            vec2 pC = vec2(uv.x * 6.40 - uTime * flowSpeed * 1.55, uv.y * 16.0 + uTime * 0.22);

            vec3 nA = fbm2DGrad(pA);
            vec3 nB = vnoise2DGrad(pB);
            vec3 nC = vnoise2DGrad(pC);

            // Anisotropic wave slope (slightly steeper cross-stream streaks + fine downstream ripples)
            waveGrad = nA.yz * vec2(0.11, 0.16) + nB.yz * vec2(0.08, 0.12) + nC.yz * vec2(0.05, 0.06);
            // Slightly livelier water in steep Stage 1-2 reaches and outer shear zones
            float energy = mix(1.30, 0.85, uU) + outerShear * 0.35;
            waveGrad *= energy;

            foamNoise = nA.x * 0.45 + nB.x * 0.35 + nC.x * 0.20;
          } else {
            // --- STAGE-4 DETACHED OXBOW LAKE: Calm glassy stagnant wind ripples ---
            vec2 pCalm1 = wp.xz * 2.4 + vec2(uTime * 0.08, -uTime * 0.06);
            vec2 pCalm2 = wp.xz * 5.6 + vec2(-uTime * 0.05, uTime * 0.09);
            vec3 c1 = vnoise2DGrad(pCalm1);
            vec3 c2 = vnoise2DGrad(pCalm2);
            waveGrad = (c1.yz * 0.036 + c2.yz * 0.022);
          }

          vec3 pertN = normalize(N - (T * waveGrad.x + B * waveGrad.y));

          // -------------------------------------------------------------------
          // BEER-LAMBERT DEPTH COLOR ABSORPTION (Optical Water Physics)
          // -------------------------------------------------------------------
          // Subtle submerged river pebble/silt bed seen through shallow margins
          float bedTex = vnoise2D(wp.xz * 18.0) * 0.6 + vnoise2D(wp.xz * 42.0) * 0.4;
          vec3 shallowBedCol = mix(vec3(0.165, 0.155, 0.118), vec3(0.245, 0.220, 0.165), bedTex);

          vec3 waterCol;
          if (uIsOxbow < 0.5) {
            // Active alpine river: red absorbs rapidly, green medium, blue-teal deepest
            vec3 absorb = exp(-depth * vec3(4.8, 1.95, 1.32) * 2.15);
            vec3 deepRiverCol = vec3(0.009, 0.062, 0.112);   // rich deep thalweg alpine blue-teal
            vec3 midRiverCol  = vec3(0.028, 0.155, 0.212);   // crisp alpine turquoise-blue water column
            vec3 bodyCol = mix(deepRiverCol, midRiverCol, smoothstep(0.32, 0.06, depth));
            waterCol = mix(bodyCol, shallowBedCol * vec3(0.66, 0.90, 0.88), clamp(absorb.g * 0.58, 0.0, 0.68));
          } else {
            // Stagnant detached oxbow wetland lake: distinctly deeper calm emerald-jade teal
            vec3 absorb = exp(-depth * vec3(5.6, 1.55, 2.05) * 2.25);
            vec3 deepOxCol = vec3(0.008, 0.068, 0.064);      // calm deep wetland emerald-teal
            vec3 midOxCol  = vec3(0.022, 0.148, 0.130);      // organic oxbow emerald-jade
            vec3 bodyCol = mix(deepOxCol, midOxCol, smoothstep(0.28, 0.05, depth));
            // Subtle organic littoral silt/reed edge darkening near shorelines
            float shoreRim = smoothstep(0.76, 0.98, bankCoord);
            waterCol = mix(bodyCol, shallowBedCol * vec3(0.55, 0.78, 0.66), clamp(absorb.g * 0.45, 0.0, 0.52));
            waterCol = mix(waterCol, vec3(0.035, 0.075, 0.055), shoreRim * 0.35);
          }

          // -------------------------------------------------------------------
          // SUBTLE WHITEWATER MICRO-FOAM (Outer Cut-Bank Shear + Rapid Thalweg)
          // -------------------------------------------------------------------
          float foamMask = 0.0;
          if (uIsOxbow < 0.5) {
            // Delicate aerated current streaks in steep Stage 1-2 rapids
            float rapidFactor = (1.0 - smoothstep(0.0, 0.48, uU)) * bankProfile * 0.42;
            // Helical shear micro-foam hugging outer concave cut-bank edge
            float shearBand = outerShear * smoothstep(0.30, 0.85, bankCoord) * (1.0 - smoothstep(0.90, 0.99, bankCoord));
            // Faint shoreline meniscus along bank edge
            float shoreFoam = smoothstep(0.84, 0.96, bankCoord) * 0.18 * (0.4 + 0.6 * absCurv);
            float foamDrive = clamp(rapidFactor + shearBand * 0.52 + shoreFoam, 0.0, 1.0);
            foamMask = smoothstep(0.54, 0.84, foamNoise) * foamDrive;
            waterCol = mix(waterCol, vec3(0.68, 0.78, 0.82), foamMask * 0.55);
          }

          // Crisp sunlit sparkle accent (modulated cleanly with roughness + Fresnel)
          vec3 viewDirW = normalize(cameraPosition - wp);
          vec3 halfV = normalize(uSunDir + viewDirW);
          float specGlint = pow(max(dot(pertN, halfV), 0.0), uIsOxbow < 0.5 ? 240.0 : 340.0);
          float fresnel = pow(1.0 - max(dot(pertN, viewDirW), 0.0), 4.0);

          outW.albedo = waterCol;
          outW.roughness = clamp((uIsOxbow < 0.5 ? 0.06 : 0.04) + foamMask * 0.35, 0.035, 0.50);
          outW.perturbedWorldNormal = pertN;
          outW.sunSparkle = vec3(1.0, 0.95, 0.84) * specGlint * (0.45 + 0.55 * fresnel) * (1.0 - foamMask * 0.6);
          return outW;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        WaterEvalResult _wres = evaluateWaterSurface(vWaterUv, vWorldPos, vWorldNormal, vFlowDir, vWaterData);
        diffuseColor.rgb *= _wres.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _wres.roughness;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          normal = normalize((viewMatrix * vec4(_wres.perturbedWorldNormal, 0.0)).xyz);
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
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _wres.sunSparkle * 0.28;
        `
      );
  };

  material.customProgramCacheKey = () => (isOxbow ? 'akarsu_oxbow_water_v1' : 'akarsu_river_water_v1');
  return { material, uniforms };
}
