/**
 * shaders.js — Photorealistic Alpine Tectonic Bowl Terrain PBR, Stratified Cutaway Walls,
 * Procedural Diurnal Sky & Dual PMREM Environments, Architectural Urban Windows,
 * Red-White Smokestacks, Volumetric Basin Smog, and Translucent Thermal Inversion Cap.
 *
 * Compatible with Three.js r175 MeshStandardMaterial / MeshPhysicalMaterial onBeforeCompile.
 * Coordinate convention: Three.js Y-up (wx = gx, wy = gz, wz = -gy).
 */

import * as THREE from 'three';

// =============================================================================
// SHARED GLSL PROCEDURAL NOISE LIBRARY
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
// 1. PROCEDURAL DIURNAL ATMOSPHERIC PMREM ENVIRONMENTS & SKY BACKDROP
// =============================================================================

function buildSkyPmrem(pmremGenerator, { sunDir, zenith, midSky, horizon, warmHaze, groundHoriz, groundNadir, sunStrength }) {
  const envScene = new THREE.Scene();
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uSunDir: { value: sunDir.clone().normalize() },
      uZenith: { value: new THREE.Color(...zenith) },
      uMidSky: { value: new THREE.Color(...midSky) },
      uHorizon: { value: new THREE.Color(...horizon) },
      uWarmHaze: { value: new THREE.Color(...warmHaze) },
      uGroundH: { value: new THREE.Color(...groundHoriz) },
      uGroundN: { value: new THREE.Color(...groundNadir) },
      uSunStrength: { value: sunStrength },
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
      uniform vec3 uZenith;
      uniform vec3 uMidSky;
      uniform vec3 uHorizon;
      uniform vec3 uWarmHaze;
      uniform vec3 uGroundH;
      uniform vec3 uGroundN;
      uniform float uSunStrength;
      varying vec3 vDir;

      void main() {
        vec3 d = normalize(vDir);
        float elev = d.y;
        float sunDot = max(dot(d, uSunDir), 0.0);

        vec3 col;
        if (elev >= 0.0) {
          float tMid = pow(clamp(elev, 0.0, 1.0), 0.46);
          float tZen = pow(clamp(elev, 0.0, 1.0), 0.90);
          col = mix(uHorizon, uMidSky, tMid);
          col = mix(col, uZenith, tZen);
          col = mix(col, uWarmHaze, exp(-elev * 4.2) * pow(sunDot, 2.2) * 0.55);
        } else {
          col = mix(uGroundH, uGroundN, pow(clamp(-elev, 0.0, 1.0), 0.55));
        }

        float aureole = pow(sunDot, 16.0) * 0.65 + pow(sunDot, 110.0) * 2.8;
        float sunDisc = smoothstep(0.9980, 0.9994, sunDot) * 14.0;
        col += uWarmHaze * (aureole + sunDisc) * uSunStrength;

        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });

  const geo = new THREE.SphereGeometry(50, 40, 24);
  const mesh = new THREE.Mesh(geo, mat);
  envScene.add(mesh);
  const rt = pmremGenerator.fromScene(envScene, 0.015);
  geo.dispose();
  mat.dispose();
  return rt;
}

/**
 * Generates both crisp alpine daylight PMREM and chilly winter-dawn PMREM environments
 * once at startup so diurnal lighting transitions stay 60 FPS with zero shader stutter.
 */
export function createDiurnalEnvironments(renderer, daySunDir, dawnSunDir) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();

  const dayRt = buildSkyPmrem(pmrem, {
    sunDir: daySunDir,
    zenith: [0.14, 0.34, 0.70],
    midSky: [0.44, 0.66, 0.90],
    horizon: [0.84, 0.90, 0.96],
    warmHaze: [1.05, 0.95, 0.82],
    groundHoriz: [0.40, 0.42, 0.40],
    groundNadir: [0.16, 0.17, 0.16],
    sunStrength: 1.0,
  });

  const dawnRt = buildSkyPmrem(pmrem, {
    sunDir: dawnSunDir,
    zenith: [0.06, 0.12, 0.24],
    midSky: [0.18, 0.27, 0.42],
    horizon: [0.54, 0.48, 0.44],
    warmHaze: [0.95, 0.62, 0.36],
    groundHoriz: [0.22, 0.24, 0.28],
    groundNadir: [0.09, 0.10, 0.13],
    sunStrength: 0.65,
  });

  pmrem.dispose();

  return {
    dayEnvMap: dayRt.texture,
    dawnEnvMap: dawnRt.texture,
    dispose() {
      dayRt.dispose();
      dawnRt.dispose();
    },
  };
}

/**
 * Live diurnal sky dome smoothly shifting across:
 *   S1 Bright Noon Day -> S2 Golden-Blue Dusk -> S3 Luminous Winter-Dawn Smog -> S4 Clearing Morning.
 */
export function createDiurnalSkyBackdrop(sunDir) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uZenithCol: { value: new THREE.Color(0x638bc2) },
    uHorizonCol: { value: new THREE.Color(0xdce8f4) },
    uLowerCol: { value: new THREE.Color(0xc8d5e2) },
    uSunCol: { value: new THREE.Color(0xfff1d6) },
    uSmogHaze: { value: 0.0 },
  };

  const geo = new THREE.SphereGeometry(170, 40, 28);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    depthTest: true,
    fog: false,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      uniform vec3 uZenithCol;
      uniform vec3 uHorizonCol;
      uniform vec3 uLowerCol;
      uniform vec3 uSunCol;
      uniform float uSmogHaze;
      varying vec3 vDir;

      void main() {
        vec3 d = normalize(vDir);
        float h = d.y;

        vec3 col = h >= 0.0
          ? mix(uHorizonCol, uZenithCol, pow(clamp(h, 0.0, 1.0), 0.58))
          : mix(uHorizonCol, uLowerCol, pow(clamp(-h, 0.0, 1.0), 0.52));

        // Subtle warm twilight / sun azimuth glow
        float sunDot = max(dot(d, normalize(uSunDir)), 0.0);
        float sunGlow = pow(sunDot, 4.5) * smoothstep(-0.18, 0.42, h);
        col = mix(col, uSunCol, sunGlow * 0.34);

        // Subtle misty amber-grey horizon inversion veil during high-smog winter dawn
        float horizBand = exp(-abs(h) * 6.5);
        vec3 smogSky = vec3(0.46, 0.40, 0.34);
        col = mix(col, smogSky, horizBand * uSmogHaze * 0.38);

        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = -100;
  mesh.frustumCulled = false;
  mesh.name = 'Diurnal_Sky_Backdrop';
  return { mesh, uniforms };
}

/**
 * Grounded soft ambient-occlusion contact shadow beneath the 20 x 14 tectonic bowl block.
 */
export function createGroundShadowPlane(blockBaseY = -1.6, domainX = 20.0, domainZ = 14.0) {
  const geo = new THREE.PlaneGeometry(domainX + 12.0, domainZ + 12.0);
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
        vec2 q = abs(vXZ - vec2(0.3, -0.2)) - uHalfExtents;
        float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
        float core = 1.0 - smoothstep(-0.3, 1.4, dist);
        float halo = 1.0 - smoothstep(0.0, 5.0, dist);
        float alpha = clamp(core * 0.36 + halo * 0.14, 0.0, 0.48);
        if (alpha < 0.004) discard;
        gl_FragColor = vec4(vec3(0.07, 0.10, 0.14), alpha);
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
// 2. PHOTOREALISTIC ALPINE TECTONIC BOWL TERRAIN PBR SHADER
// =============================================================================

/**
 * Photorealistic alpine bowl-valley terrain shader with snow-dusted winter peaks,
 * exposed craggy rock outcrops, radial dendritic gullies, dark conifer foothills,
 * scree fans, agricultural/urban basin floor, warm city street glow during dusk/dawn,
 * and interactive 3D discovery target cursor ring.
 *
 * Expected vertex attributes:
 *   - position : Three.js Y-up (wx = gx, wy = gz, wz = -gy)
 *   - normal   : smooth central-difference world normal
 *   - aMasks   : vec4(rockSlope, snow, forest, urbanFloor)
 *   - aAux     : vec4(gully, scree, basinDepth, parkBuffer)
 */
export function createBasinTerrainMaterial({ sunDir = new THREE.Vector3(0.6, 0.65, -0.45) } = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uNightGlow: { value: 0.0 },
    uColdPool: { value: 0.0 },
    uSmogTint: { value: 0.0 },
    uHoverPos: { value: new THREE.Vector3(9999, 9999, 9999) },
    uHoverActive: { value: 0.0 },
    uTime: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.88,
    metalness: 0.0,
    envMapIntensity: 0.72,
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
        uniform float uNightGlow;
        uniform float uColdPool;
        uniform float uSmogTint;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;
        uniform float uTime;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vAux;

        ${GLSL_NOISE_LIB}

        struct BasinBiomeRes {
          vec3 albedo;
          vec3 emissive;
          float roughness;
          vec3 bumpGradW;
          float bumpStrength;
        };

        BasinBiomeRes evaluateBasinBiome(vec3 wp, vec3 wn, vec4 masks, vec4 aux) {
          BasinBiomeRes res;
          res.emissive = vec3(0.0);

          vec2 xz = wp.xz;
          float elev = wp.y;

          float ny = clamp(wn.y, 0.0, 1.0);
          float slopeAngle = acos(ny); // radians
          vec2 hNorm = length(wn.xz) > 0.001 ? normalize(wn.xz) : vec2(0.0);
          float sunAspect = dot(hNorm, normalize(uSunDir.xz)) * clamp((1.0 - ny) * 3.2, 0.0, 1.0);

          // Multi-scale coherent mountain micro-detail
          vec3 macroFbm = fbm2DGrad(xz * 0.45 + vec2(2.3, -1.9));
          vec3 medFbm   = fbm2DGrad(xz * 1.85 + vec2(macroFbm.x * 0.55));
          vec3 fineFbm  = fbm2DGrad(xz * 7.20 + vec2(-3.1, 4.7));
          float microGr = vnoise2D(xz * 28.0);
          float ultraGr = vnoise2D(xz * 70.0);
          float ridgeR  = ridgedFbm2D(xz * 2.35 + vec2(elev * 1.15, -elev * 0.75));

          float mRock   = clamp(masks.x, 0.0, 1.0);
          float mSnow   = clamp(masks.y, 0.0, 1.0);
          float mForest = clamp(masks.z, 0.0, 1.0);
          float mUrban  = clamp(masks.w, 0.0, 1.0);

          float mGully  = clamp(aux.x, 0.0, 1.0);
          float mScree  = clamp(aux.y, 0.0, 1.0);
          float mDepth  = clamp(aux.z, 0.0, 1.0);
          float mPark   = clamp(aux.w, 0.0, 1.0);

          // -------------------------------------------------------------------
          // 1. ALLUVIAL BASIN FLOOR (Winter pasture patchwork + foothills grass)
          // -------------------------------------------------------------------
          vec3 meadowCool = vec3(0.105, 0.148, 0.072);
          vec3 meadowWarm = vec3(0.185, 0.198, 0.102);
          vec3 dryField   = vec3(0.228, 0.195, 0.128);
          float fieldPatch = smoothstep(0.22, 0.78, vnoise2D(floor(xz * 1.15 + macroFbm.x * 0.25) * 3.7));
          vec3 col = mix(meadowCool, meadowWarm, macroFbm.x * 0.65 + medFbm.x * 0.35);
          col = mix(col, dryField, fieldPatch * 0.34 * smoothstep(0.15, 0.85, mDepth));
          col *= mix(0.88, 1.12, fineFbm.x * 0.6 + microGr * 0.4);
          float rough = 0.90;

          // -------------------------------------------------------------------
          // 2. DARK ALPINE CONIFER FOOTHILLS & DENDRITIC GULLY FOREST
          // -------------------------------------------------------------------
          float forestFac = smoothstep(0.06, 0.78, mForest);
          vec3 pineDeep  = vec3(0.028, 0.058, 0.026);
          vec3 pineMid   = vec3(0.056, 0.102, 0.044);
          vec3 pineRidge = vec3(0.105, 0.138, 0.058);
          float canopyClump = smoothstep(0.18, 0.82, medFbm.x * 0.50 + fineFbm.x * 0.50);
          vec3 forestCol = mix(pineDeep, pineMid, canopyClump);
          forestCol = mix(forestCol, pineRidge, clamp(sunAspect * 0.55 + macroFbm.x * 0.35, 0.0, 1.0) * 0.55);
          // Darker cool pine shadow inside incised mountain ravines
          forestCol *= mix(1.0, 0.72, mGully * 0.75);
          forestCol *= mix(0.84, 1.15, microGr * 0.6 + ultraGr * 0.4);

          col = mix(col, forestCol, forestFac);
          rough = mix(rough, 0.92, forestFac);

          // -------------------------------------------------------------------
          // 3. TALUS / COLLUVIAL SCREE APRONS ALONG MOUNTAIN-FLOOR FOOT
          // -------------------------------------------------------------------
          float screeFac = smoothstep(0.08, 0.80, mScree) * (1.0 - mUrban * 0.8);
          vec3 screeDark = vec3(0.125, 0.118, 0.105);
          vec3 screeLite = vec3(0.228, 0.212, 0.185);
          vec3 screeCol = mix(screeDark, screeLite, smoothstep(0.20, 0.82, fineFbm.x * 0.55 + ultraGr * 0.45));
          col = mix(col, screeCol, screeFac * 0.78);
          rough = mix(rough, 0.86, screeFac);

          // -------------------------------------------------------------------
          // 4. EXPOSED ALPINE GRANITE / LIMESTONE CLIFF ROCK OUTCROPS
          // -------------------------------------------------------------------
          float cliffNoise = (medFbm.x - 0.5) * 0.14 + (ridgeR - 0.5) * 0.12;
          float rockFac = clamp(max(mRock * 0.92, smoothstep(0.45, 0.72, slopeAngle + cliffNoise)), 0.0, 1.0);
          rockFac *= (1.0 - mUrban * 0.92);

          float strata = 0.5 + 0.5 * sin(elev * 9.5 + macroFbm.x * 1.8 + medFbm.x * 0.6);
          vec3 rockDark  = vec3(0.068, 0.065, 0.064); // weathered alpine granite
          vec3 rockMid   = vec3(0.148, 0.140, 0.132); // grey-brown limestone cliff
          vec3 rockLight = vec3(0.238, 0.222, 0.202); // sunlit mountain crag

          vec3 rockCol = mix(rockDark, rockMid, smoothstep(0.18, 0.82, strata * 0.55 + ridgeR * 0.45));
          rockCol = mix(rockCol, rockLight, smoothstep(0.55, 0.92, fineFbm.x * 0.5 + ridgeR * 0.5) * 0.62);
          rockCol *= mix(0.74, 1.08, ridgeR * 0.6 + microGr * 0.4);

          col = mix(col, rockCol, rockFac);
          rough = mix(rough, 0.82, rockFac);

          // -------------------------------------------------------------------
          // 5. WINTER SNOW-DUSTED ALPINE PEAKS (Breaks naturally on sheer cliffs!)
          // -------------------------------------------------------------------
          float sheerCliffBreak = 1.0 - smoothstep(0.62, 0.96, slopeAngle + (ridgeR - 0.5) * 0.18);
          float snowPatch = smoothstep(0.14, 0.76, mSnow + (macroFbm.x - 0.48) * 0.24 + (medFbm.x - 0.5) * 0.16);
          float snowFac = clamp(snowPatch * (0.28 + 0.72 * sheerCliffBreak), 0.0, 1.0);
          // Snow gathers slightly more inside cool gullies & north aspects at high elevation
          snowFac = clamp(snowFac + mSnow * mGully * 0.35, 0.0, 1.0);

          vec3 snowSun   = vec3(0.78, 0.84, 0.92); // bright crisp winter snow
          vec3 snowShade = vec3(0.46, 0.58, 0.74); // glacial alpine shadow tint
          vec3 snowCol = mix(snowShade, snowSun, smoothstep(-0.35, 0.45, sunAspect + 0.25));
          snowCol *= mix(0.94, 1.04, fineFbm.x);

          col = mix(col, snowCol, snowFac);
          rough = mix(rough, 0.62, snowFac);

          // -------------------------------------------------------------------
          // 6. URBAN / INDUSTRIAL BASIN FLOOR PAD & GREEN BUFFER BELT
          //    Strictly bounded to actual built-up footprint so outer basin
          //    meadow stays natural winter pasture (zero checkerboard lines!)
          // -------------------------------------------------------------------
          float builtX = smoothstep(-3.05, -2.70, wp.x) * (1.0 - smoothstep(3.35, 3.72, wp.x));
          float builtZ = 1.0 - smoothstep(1.55, 1.95, abs(wp.z));
          float urbanFac = clamp(smoothstep(0.25, 0.85, mUrban) * builtX * builtZ, 0.0, 1.0);

          vec3 asphaltDark = vec3(0.095, 0.100, 0.110);
          vec3 concretePad = vec3(0.155, 0.158, 0.162);
          vec3 urbanCol = mix(asphaltDark, concretePad, smoothstep(0.25, 0.78, fineFbm.x * 0.65 + microGr * 0.35));
          urbanCol *= mix(0.92, 1.08, microGr);

          col = mix(col, urbanCol, urbanFac);
          rough = mix(rough, 0.82, urbanFac);

          // Green urban park / tree buffer separating Industrial Zone and City
          float parkFac = smoothstep(0.15, 0.82, mPark);
          vec3 parkCol = mix(vec3(0.045, 0.098, 0.042), vec3(0.085, 0.155, 0.062), canopyClump);
          col = mix(col, parkCol, parkFac);
          rough = mix(rough, 0.88, parkFac);

          // Soft organic warm city-light bounce across the built-up core during dusk/dawn
          if (uNightGlow > 0.01 && urbanFac > 0.05) {
            float cityCore = exp(-dot(wp.xz - vec2(1.45, 0.0), wp.xz - vec2(1.45, 0.0)) * 0.28);
            float indCore  = exp(-dot(wp.xz - vec2(-1.65, 0.0), wp.xz - vec2(-1.65, 0.0)) * 0.42);
            float softPool = clamp(cityCore + indCore * 0.65, 0.0, 1.0) * urbanFac * (1.0 - parkFac * 0.8);
            vec3 warmBounce = vec3(0.95, 0.60, 0.24);
            res.emissive += warmBounce * softPool * 0.11 * uNightGlow;
          }

          // Subtle cold-air hoarfrost tint on non-urban peripheral valley floor during S2-S3
          float frostZone = smoothstep(0.25, 0.92, mDepth) * (1.0 - urbanFac) * (1.0 - rockFac) * uColdPool;
          col = mix(col, col * vec3(0.86, 0.94, 1.08) + vec3(0.04, 0.05, 0.07), frostZone * 0.35);

          // Interactive 3D target hover ring during Görev Modu click tasks
          if (uHoverActive > 0.01) {
            float dH = length(wp.xz - uHoverPos.xz);
            float pulse = 0.62 + 0.07 * sin(uTime * 5.2);
            float ring = smoothstep(pulse - 0.08, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
            float dotC = 1.0 - smoothstep(0.05, 0.14, dH);
            float hA = clamp((ring * 0.92 + dotC * 0.78) * uHoverActive, 0.0, 1.0);
            col = mix(col, vec3(0.16, 0.86, 0.78), hA * 0.85);
            res.emissive += vec3(0.10, 0.65, 0.58) * hA * 0.55;
          }

          // Analytical world-space tangent-plane micro-normal perturbation
          vec2 gF = fineFbm.yz * 0.45 + medFbm.yz * 0.25;
          vec3 gradW = vec3(gF.x, 0.0, gF.y);
          gradW.y += cos(elev * 9.5 + macroFbm.x * 1.8) * 0.42 * rockFac;

          float bStr = mix(0.08, 0.28, rockFac);
          bStr = mix(bStr, 0.15, forestFac * (1.0 - rockFac));
          bStr = mix(bStr, 0.12, snowFac);
          bStr = mix(bStr, 0.03, urbanFac);

          res.albedo = col;
          res.roughness = clamp(rough, 0.25, 0.96);
          res.bumpGradW = gradW;
          res.bumpStrength = bStr;
          return res;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        BasinBiomeRes _bb = evaluateBasinBiome(vWorldPos, normalize(vWorldNormal), vMasks, vAux);
        diffuseColor.rgb *= _bb.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _bb.roughness;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _bb.emissive;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _bb.bumpGradW - nw * dot(_bb.bumpGradW, nw);
          vec3 nwPert = normalize(nw - _bb.bumpStrength * gT);
          vec3 nvPert = normalize((viewMatrix * vec4(nwPert, 0.0)).xyz);
          normal = normalize(mix(normal, nvPert, 0.92));
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'canak_basin_terrain_pbr_v1';
  return { material, uniforms };
}

// =============================================================================
// 3. STRATIGRAPHIC TECTONIC BOWL CUTAWAY WALLS SHADER
// =============================================================================

export function createBasinWallsMaterial({ blockBaseY = -1.6 } = {}) {
  const uniforms = {
    uBlockBaseY: { value: blockBaseY },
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
        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec3 vWallData;

        ${GLSL_NOISE_LIB}

        struct BasinWallRes {
          vec3 albedo;
          float roughness;
          float strataBump;
        };

        BasinWallRes evalBasinWall(vec3 wp, vec3 wn, vec3 wd) {
          BasinWallRes r;
          float bedrockY = wd.x;
          float topY = wd.y;
          float alluvThick = wd.z;

          float wallU = abs(wn.x) > 0.5 ? wp.z : wp.x;
          float wallY = wp.y;

          // Subtle tectonic syncline dip bowing gently down toward the basin center
          float syncline = 0.22 * (1.0 - exp(-wallU * wallU * 0.018)) + 0.06 * sin(wallU * 0.34);
          float nMacro = fbm2D(vec2(wallU * 0.35, wallY * 0.65));
          float nFine  = fbm2D(vec2(wallU * 2.8, wallY * 5.0));
          float nGrain = vnoise2D(vec2(wallU * 20.0, wallY * 22.0));

          float zBed = (wallY - syncline) * 4.2 + nMacro * 0.38;
          float majorBed = 0.5 + 0.5 * sin(zBed * 3.14159);
          float midBed   = 0.5 + 0.5 * sin(zBed * 7.2 + 1.4 + nFine * 0.7);
          float shaleLam = smoothstep(0.76, 0.96, sin(zBed * 14.0 + 0.6));

          vec3 basementDark = vec3(0.044, 0.042, 0.040);
          vec3 limestoneMid = vec3(0.104, 0.098, 0.090);
          vec3 sandstoneWrm = vec3(0.165, 0.148, 0.125);
          vec3 ironBand     = vec3(0.148, 0.112, 0.080);

          vec3 bedCol = mix(limestoneMid, sandstoneWrm, smoothstep(0.24, 0.78, majorBed * 0.65 + midBed * 0.35));
          bedCol = mix(bedCol, ironBand, smoothstep(0.64, 0.90, sin(zBed * 2.2 + 2.1) * 0.5 + 0.5) * 0.42);
          bedCol = mix(bedCol, basementDark, shaleLam * 0.65);
          bedCol *= mix(0.90, 1.08, nFine * 0.5 + nGrain * 0.5);
          bedCol *= mix(0.78, 1.0, smoothstep(uBlockBaseY, uBlockBaseY + 0.55, wallY));

          // Basin alluvial fill lens (where present on saddle/basin cut edges)
          float dz = wallY - bedrockY;
          float hasAlluv = smoothstep(0.04, 0.12, alluvThick);
          float dzPert = dz + (nFine - 0.5) * 0.02;
          float alluvFac = hasAlluv * smoothstep(0.002, 0.025, dzPert);

          float lensWave = 0.5 + 0.5 * sin(wallY * 14.0 + nMacro * 4.8 + nFine * 2.2);
          vec3 alluvCol = mix(vec3(0.35, 0.27, 0.17), vec3(0.48, 0.39, 0.25), smoothstep(0.20, 0.82, lensWave * 0.6 + nFine * 0.4));
          alluvCol *= mix(0.92, 1.07, nGrain);

          float seamFac = hasAlluv * (1.0 - smoothstep(0.0, 0.03, abs(dzPert - 0.008))) * 0.52;
          vec3 col = mix(bedCol, alluvCol, alluvFac);
          col = mix(col, vec3(0.030, 0.026, 0.022), seamFac);

          // Top rim contact shadow
          float turfLip = 1.0 - smoothstep(0.0, 0.07, max(topY - wallY, 0.0));
          col *= mix(1.0, 0.74, turfLip);

          if (wn.y < -0.5) col = basementDark * 0.82;

          r.albedo = col;
          r.roughness = mix(0.90, 0.80, alluvFac);
          r.strataBump = cos(zBed * 3.14159) * 0.30 + (nGrain - 0.5) * 0.18;
          return r;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        BasinWallRes _bw = evalBasinWall(vWorldPos, normalize(vWorldNormal), vWallData);
        diffuseColor.rgb *= _bw.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _bw.roughness;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = vec3(0.0, _bw.strataBump * 0.20, 0.0);
          gT = gT - nw * dot(gT, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'canak_basin_walls_v1';
  return { material, uniforms };
}

// =============================================================================
// 4. ARCHITECTURAL URBAN CITY (DYNAMIC GLOWING WINDOWS) & SMOKESTACK SHADERS
// =============================================================================

/**
 * Instanced urban residential building material with crisp roofs and procedural
 * apartment windows that dynamically glow warm golden-amber during S2-S3 dusk/dawn.
 */
export function createUrbanBuildingMaterial() {
  const uniforms = {
    uNightGlow: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.78,
    metalness: 0.04,
    envMapIntensity: 0.65,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        varying vec3 vBldgWorldPos;
        varying vec3 vBldgWorldNorm;
        varying vec3 vBldgLocalPos;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        vBldgLocalPos = position;
        vec4 wp = vec4(transformed, 1.0);
        vec3 wn = objectNormal;
        #ifdef USE_INSTANCING
          wp = instanceMatrix * wp;
          wn = mat3(instanceMatrix) * wn;
        #endif
        wp = modelMatrix * wp;
        wn = normalize(mat3(modelMatrix) * wn);
        vBldgWorldPos = wp.xyz;
        vBldgWorldNorm = wn;
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uNightGlow;
        varying vec3 vBldgWorldPos;
        varying vec3 vBldgWorldNorm;
        varying vec3 vBldgLocalPos;

        ${GLSL_NOISE_LIB}
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        vec3 _bwn = normalize(vBldgWorldNorm);
        float _isRoof = smoothstep(0.60, 0.85, _bwn.y);
        // Subtle crisp concrete roof with darker parapet border
        vec3 _roofCol = vec3(0.145, 0.155, 0.168);
        float _edge = max(abs(vBldgLocalPos.x), abs(vBldgLocalPos.z));
        _roofCol *= mix(1.0, 0.72, smoothstep(0.42, 0.49, _edge));

        // Procedural facade window grid on vertical walls
        float _wallU = abs(_bwn.x) > 0.5 ? vBldgWorldPos.z : vBldgWorldPos.x;
        vec2 _winUV = vec2(_wallU * 9.5, vBldgWorldPos.y * 14.5);
        vec2 _cell = floor(_winUV);
        vec2 _f = fract(_winUV);
        float _inPane = step(0.18, _f.x) * step(_f.x, 0.82) * step(0.22, _f.y) * step(_f.y, 0.78);
        float _aboveGround = smoothstep(-0.44, -0.36, vBldgLocalPos.y) * (1.0 - smoothstep(0.38, 0.46, vBldgLocalPos.y));
        float _winMask = _inPane * _aboveGround * (1.0 - _isRoof);
        float _winRand = hash21(_cell + floor(vBldgWorldPos.xz * 2.0));
        float _litProb = step(0.30, _winRand);

        // Dark reflective glass during daytime; warm cozy amber/ivory when uNightGlow rises
        vec3 _glassDay = vec3(0.055, 0.082, 0.112);
        vec3 _facadeCol = mix(diffuseColor.rgb, _glassDay, _winMask * 0.78);
        diffuseColor.rgb = mix(_facadeCol, _roofCol, _isRoof);
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        if (uNightGlow > 0.01 && _winMask > 0.5) {
          vec3 warmA = vec3(1.00, 0.72, 0.30);
          vec3 warmB = vec3(0.98, 0.88, 0.62);
          vec3 winGlow = mix(warmA, warmB, fract(_winRand * 13.7));
          totalEmissiveRadiance += winGlow * _litProb * uNightGlow * 2.25;
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'canak_urban_bldg_v1';
  return { material, uniforms };
}

/**
 * Red-and-white aviation warning striped industrial smokestack material.
 */
export function createChimneyMaterial() {
  const uniforms = {
    uNightGlow: { value: 0.0 },
  };
  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.72,
    metalness: 0.08,
    envMapIntensity: 0.65,
  });

  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        varying float vNormH;
        `
      )
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        // Unit cylinder built on Y in [0, 1]
        vNormH = clamp(position.y, 0.0, 1.0);
        `
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `
        #include <common>
        uniform float uNightGlow;
        varying float vNormH;
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        vec3 concreteBase = vec3(0.28, 0.27, 0.26);
        vec3 bandRed      = vec3(0.58, 0.045, 0.030);
        vec3 bandWhite    = vec3(0.76, 0.78, 0.80);

        // Upper 52% carries 4 crisp aviation warning red/white bands
        float inZone = step(0.46, vNormH);
        float stripeIdx = floor((vNormH - 0.46) / 0.135);
        float isRed = mod(stripeIdx, 2.0);
        vec3 stripeCol = mix(bandRed, bandWhite, isRed);
        vec3 col = mix(concreteBase, stripeCol, inZone);
        // Subtle exhaust soot darkening right at stack rim
        col *= mix(1.0, 0.45, smoothstep(0.95, 1.0, vNormH));
        diffuseColor.rgb = col;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        // Aviation red warning beacon glow near chimney top during dusk/dawn inversion
        float beacon = smoothstep(0.93, 0.99, vNormH) * (1.0 - smoothstep(0.99, 1.0, vNormH));
        totalEmissiveRadiance += vec3(1.0, 0.12, 0.04) * beacon * uNightGlow * 2.0;
        `
      );
  };

  material.customProgramCacheKey = () => 'canak_chimney_v1';
  return { material, uniforms };
}

// =============================================================================
// 5. VOLUMETRIC BASIN SMOG LAYER & TRANSLUCENT THERMAL INVERSION CAP SHADERS
// =============================================================================

/**
 * Multi-layered soft organic translucent smog pool conforming smoothly inside the
 * elliptical tectonic bowl valley (ZERO harsh box boundaries, responds live to AQI/wind/filter).
 */
export function createBasinSmogMaterial() {
  const uniforms = {
    uTime: { value: 0.0 },
    uDensity: { value: 0.0 },     // 0..1 driven by live PM2.5 / AQI
    uWindDirX: { value: 1.0 },
    uWindSpeed: { value: 0.2 },
    uNightMix: { value: 0.0 },
    uRadiiXZ: { value: new THREE.Vector2(4.9, 3.35) },
  };

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec2 vLocalXZ;
      varying float vLayerNorm;
      void main() {
        vLocalXZ = position.xz;
        // Stack encodes normalized height in uv.y (0 = bottom floor, 1 = under inversion lid)
        vLayerNorm = uv.y;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uDensity;
      uniform float uWindDirX;
      uniform float uWindSpeed;
      uniform float uNightMix;
      uniform vec2 uRadiiXZ;

      varying vec2 vLocalXZ;
      varying float vLayerNorm;

      ${GLSL_NOISE_LIB}

      void main() {
        if (uDensity < 0.015) discard;

        // Organic elliptical distance inside the bowl basin
        vec2 ell = vLocalXZ / uRadiiXZ;
        float r2 = dot(ell, ell);
        if (r2 > 1.25) discard;

        // Gently drifting turbulent smog filaments advected by wind
        vec2 drift = vec2(-uTime * (0.09 + 0.28 * uWindSpeed) * uWindDirX, sin(uTime * 0.14) * 0.06);
        float n1 = fbm2D(vLocalXZ * 0.42 + drift + vec2(vLayerNorm * 2.1, 0.0));
        float n2 = fbm2D(vLocalXZ * 0.95 + drift * 1.4 - vec2(0.0, vLayerNorm * 3.3));
        float turb = n1 * 0.62 + n2 * 0.38;

        // Soft feathery bowl rim fade (melts seamlessly into surrounding mountain slopes)
        float edgeMask = 1.0 - smoothstep(0.32, 1.02 + (n1 - 0.5) * 0.25, sqrt(r2));

        // Slightly denser near industrial/urban core & top accumulation right under lid
        float coreWeight = mix(0.72, 1.08, 1.0 - smoothstep(0.0, 0.85, sqrt(r2)));
        float wisp = smoothstep(0.22, 0.86, turb);

        // Realistic winter industrial smog palette (warm amber-grey-brown haze, NOT cartoon neon)
        vec3 smogDay   = vec3(0.58, 0.51, 0.40);
        vec3 smogDawn  = vec3(0.42, 0.31, 0.21);
        vec3 smogCore  = vec3(0.50, 0.36, 0.22);
        vec3 col = mix(smogDay, smogDawn, uNightMix);
        col = mix(col, smogCore, smoothstep(0.45, 0.90, uDensity) * 0.55);
        // Subtle warm city light scattering from below into the smog blanket during dusk/dawn!
        float cityProximity = exp(-dot(vLocalXZ - vec2(1.4, 0.0), vLocalXZ - vec2(1.4, 0.0)) * 0.18);
        col += vec3(0.48, 0.28, 0.10) * cityProximity * uNightMix * (1.0 - vLayerNorm * 0.6) * 0.42;

        // Per-slice alpha calibrated for 6 stacked volumetric strata sheets
        float alpha = edgeMask * coreWeight * (0.42 + 0.58 * wisp) * uDensity * 0.24;
        alpha = clamp(alpha, 0.0, 0.42);
        if (alpha < 0.005) discard;

        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  return { material, uniforms };
}

/**
 * Translucent glowing warm-amber Thermal Inversion Lid ("Sıcaklık Terselmesi Kapağı")
 * spanning the tectonic bowl at live elevation `z_lid`, with crisp luminous perimeter contour
 * and subtle shimmering thermal wave bands.
 */
export function createInversionLidMaterial() {
  const uniforms = {
    uTime: { value: 0.0 },
    uStrength: { value: 0.0 }, // 0..1 driven by live inversion_strength
    uRadiiXZ: { value: new THREE.Vector2(5.45, 3.75) },
  };

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec2 vLocalXZ;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      void main() {
        vLocalXZ = position.xz;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uStrength;
      uniform vec2 uRadiiXZ;

      varying vec2 vLocalXZ;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      ${GLSL_NOISE_LIB}

      void main() {
        if (uStrength < 0.02) discard;

        vec2 ell = vLocalXZ / uRadiiXZ;
        float r = length(ell);
        if (r > 1.02) discard;

        // Subtle animated thermal wave contour lines across the warm ceiling
        float wave = 0.5 + 0.5 * sin(r * 20.0 - uTime * 1.35 + fbm2D(vLocalXZ * 0.60) * 2.6);
        float contour = smoothstep(0.86, 0.98, wave) * 0.22;

        // Refined crisp luminous thermal rim hugging the mountain flanks at z_lid
        float rimGlow = smoothstep(0.90, 0.975, r) * (1.0 - smoothstep(0.975, 1.015, r));
        float innerMask = 1.0 - smoothstep(0.95, 1.015, r);

        // Grazing Fresnel readability so looking from the side makes the lid unmistakable
        vec3 viewDir = normalize(cameraPosition - vWorldPos);
        float fresnel = pow(1.0 - abs(dot(normalize(vWorldNormal), viewDir)), 2.2);

        vec3 warmFill = vec3(0.95, 0.54, 0.12); // warm amber thermal membrane
        vec3 rimHot   = vec3(1.00, 0.72, 0.28); // refined golden-amber contour rim

        vec3 col = mix(warmFill, rimHot, clamp(rimGlow * 0.85 + contour + fresnel * 0.35, 0.0, 1.0));
        float baseAlpha = (0.12 + 0.16 * fresnel + contour * 0.30) * innerMask;
        float alpha = clamp((baseAlpha + rimGlow * 0.50) * smoothstep(0.02, 0.85, uStrength), 0.0, 0.66);
        if (alpha < 0.005) discard;

        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  return { material, uniforms };
}

/**
 * Procedural ultra-soft wispy billowy smoke puff texture (zero hard disc centers!).
 */
export function createSmokePuffTexture() {
  const size = 192;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const img = ctx.createImageData(size, size);
  const data = img.data;

  // Deterministic 2D value noise for organic billowing cloud edge breakup
  const h2 = (ix, iy) => {
    const s = Math.sin(ix * 127.1 + iy * 311.7) * 43758.5453123;
    return s - Math.floor(s);
  };
  const vNoise = (x, y) => {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = x - ix;
    const fy = y - iy;
    const ux = fx * fx * (3 - 2 * fx);
    const uy = fy * fy * (3 - 2 * fy);
    const a = h2(ix, iy);
    const b = h2(ix + 1, iy);
    const c = h2(ix, iy + 1);
    const d = h2(ix + 1, iy + 1);
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy;
  };
  const fbm = (x, y) =>
    0.52 * vNoise(x, y) +
    0.28 * vNoise(x * 2.08 + 5.1, y * 2.08 - 3.7) +
    0.14 * vNoise(x * 4.2 - 2.3, y * 4.2 + 8.4) +
    0.06 * vNoise(x * 8.1 + 1.4, y * 8.1 + 2.9);

  for (let y = 0; y < size; y++) {
    const ny = (y / (size - 1)) * 2 - 1;
    for (let x = 0; x < size; x++) {
      const nx = (x / (size - 1)) * 2 - 1;
      const r2 = nx * nx + ny * ny;
      if (r2 >= 1.0) continue;

      const n = fbm(nx * 2.2 + 4.3, ny * 2.2 + 2.7);
      // Ultra-soft Gaussian falloff modulated by wispy FBM edge breakup
      const gauss = Math.exp(-r2 * 4.2) * (1.0 - r2);
      const wisp = Math.max(0, Math.min(1, 0.55 + 0.72 * (n - 0.38)));
      const alpha = Math.min(1.0, gauss * wisp * 1.12);
      const shade = Math.round(218 + 37 * Math.max(0, Math.min(1, 0.52 - ny * 0.32 + (n - 0.5) * 0.35)));

      const idx = (y * size + x) * 4;
      data[idx + 0] = shade;
      data[idx + 1] = shade;
      data[idx + 2] = shade;
      data[idx + 3] = Math.round(alpha * 255);
    }
  }

  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}
