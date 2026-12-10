/**
 * shaders.js — Photorealistic 3-Regime Atmospheric Wind-Tunnel WebGL Shaders for
 * Yamaç–Cephe–Yükselim Yağışı ve Föhn Rüzgârı 3B Tüneli (COĞ.9.3.2).
 *
 * Includes:
 *  - Atmospheric Coastal/Steppe Daylight PMREM Environment + Sky Backdrop + Soft Plinth Shadow
 *  - Mode 1 (`orografik`): Live-Scalable Coastal Mountain PBR Terrain Shader (windward rainforest,
 *                          alpine granite, dynamic Föhn snow-melt receding on leeward slope, rain-shadow ochre)
 *  - Mode 1: Animated Coastal Sea Surface (with rising evaporation shimmer) & Sea Cutaway Walls
 *  - Mode 2 & 3 (`cephe` / `yukselim`): Anatolian Steppe Plateau PBR Shader (cold-front wet cooling,
 *                          sun-baked thermal heat shimmer, central Kırkikindi rain-shaft darkening)
 *  - Shared Stratified Geological Cutaway Walls
 *  - Volumetric Lit Cloud Puff Shader (bright sunlit tops, dark rain-laden flat base, Cb lightning core)
 *  - Translucent Arctic Cold-Air Wedge Shader & Dashed LCL Reference Plane Shader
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
// 1. ATMOSPHERIC DAYLIGHT PMREM ENVIRONMENT, SKY DOME & PLINTH CONTACT SHADOW
// =============================================================================

export function createAtmosphericEnvironment(renderer, sunDir) {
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

        vec3 zenith  = vec3(0.14, 0.37, 0.74);
        vec3 midSky  = vec3(0.42, 0.68, 0.93);
        vec3 horizon = vec3(0.86, 0.93, 0.98);
        vec3 warmSun = vec3(1.05, 0.96, 0.84);
        vec3 groundH = vec3(0.32, 0.40, 0.46);
        vec3 groundN = vec3(0.12, 0.16, 0.22);

        vec3 col;
        if (elev >= 0.0) {
          col = mix(horizon, midSky, pow(clamp(elev, 0.0, 1.0), 0.45));
          col = mix(col, zenith, pow(clamp(elev, 0.0, 1.0), 0.88));
          col = mix(col, warmSun, exp(-elev * 4.2) * pow(sunDot, 2.5) * 0.48);
        } else {
          col = mix(groundH, groundN, pow(clamp(-elev, 0.0, 1.0), 0.55));
        }
        float aureole = pow(sunDot, 16.0) * 0.78 + pow(sunDot, 128.0) * 3.4;
        float sunDisc = smoothstep(0.9980, 0.9994, sunDot) * 16.0;
        col += vec3(1.0, 0.95, 0.85) * (aureole + sunDisc);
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
  const geo = new THREE.SphereGeometry(190, 40, 28);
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
        vec3 zenith  = vec3(0.58, 0.75, 0.91);
        vec3 horizon = vec3(0.89, 0.94, 0.98);
        vec3 lower   = vec3(0.78, 0.84, 0.90);
        vec3 warmSun = vec3(0.98, 0.95, 0.89);

        vec3 col = h >= 0.0
          ? mix(horizon, zenith, pow(clamp(h, 0.0, 1.0), 0.58))
          : mix(horizon, lower, pow(clamp(-h, 0.0, 1.0), 0.55));
        float glow = pow(max(dot(d, uSunDir), 0.0), 5.0) * smoothstep(-0.15, 0.35, h);
        col = mix(col, warmSun, glow * 0.24);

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
  mesh.name = 'Atmospheric_Sky_Backdrop';
  return mesh;
}

export function createGroundShadowPlane(blockBaseY = -1.6, domainX = 24.0, domainZ = 14.0) {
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
        vec2 q = abs(vXZ - vec2(0.35, -0.22)) - uHalfExtents;
        float dist = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);
        float core = 1.0 - smoothstep(-0.3, 1.45, dist);
        float halo = 1.0 - smoothstep(0.0, 5.2, dist);
        float alpha = clamp(core * 0.32 + halo * 0.13, 0.0, 0.42);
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
// 2. MODE 1 (OROGRAFIK & FOHN): COASTAL MOUNTAIN PBR TERRAIN SHADER
// =============================================================================

/**
 * Expected vertex attributes:
 *  - aMasks : vec4(sea, windward_forest, cliff_rock, leeward_dry)
 *  - aAux   : vec4(alpine_crest, snow_potential, is_leeward, sed_thick)
 */
export function createOrographicTerrainMaterial({ sunDir = new THREE.Vector3(0.6, 0.6, 0.5) } = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uTime: { value: 0.0 },
    uMountainHeightBu: { value: 3.0 },
    uLclZBu: { value: 0.47 },
    uFreezeZBu: { value: 3.53 },
    uFohnMelt: { value: 0.85 },        // 0 = full leeward snowpack, 1 = rapid Föhn melt receding snow!
    uSnowCoverEnabled: { value: 1.0 },
    uWindwardWetness: { value: 0.75 }, // rain-slicked windward forest darkening
    uFohnDryness: { value: 0.80 },     // sun-parched leeward rain-shadow golden ochre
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
        uniform float uMountainHeightBu;
        uniform float uLclZBu;
        uniform float uFreezeZBu;
        uniform float uFohnMelt;
        uniform float uSnowCoverEnabled;
        uniform float uWindwardWetness;
        uniform float uFohnDryness;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;
        varying vec4 vAux;

        ${GLSL_NOISE_LIB}

        struct OroBiome {
          vec3 albedo;
          vec3 emissive;
          float roughness;
          vec3 bumpGradW;
          float bumpStrength;
        };

        OroBiome evalOroTerrain(vec3 wp, vec3 wn, vec4 masks, vec4 aux) {
          OroBiome r;
          r.emissive = vec3(0.0);

          vec2 xz = wp.xz;
          float elev = wp.y;
          float ny = clamp(wn.y, 0.0, 1.0);
          float slopeAngle = acos(ny);

          vec3 macroF = fbm2DGrad(xz * 0.40 + vec2(2.1, -1.7));
          vec3 medF   = fbm2DGrad(xz * 1.65 + vec2(macroF.x * 0.5));
          vec3 fineF  = fbm2DGrad(xz * 6.40 + vec2(-2.4, 3.6));
          float microG = vnoise2D(xz * 26.0);
          float ridge  = ridgedFbm2D(xz * 2.1 + vec2(elev * 1.2, -elev * 0.8));

          float mSea      = clamp(masks.x, 0.0, 1.0);
          float mWindFor  = clamp(masks.y, 0.0, 1.0);
          float mCliff    = clamp(masks.z, 0.0, 1.0);
          float mLeeDry   = clamp(masks.w, 0.0, 1.0);

          float mCrest    = clamp(aux.x, 0.0, 1.0);
          float mSnowPot  = clamp(aux.y, 0.0, 1.0);
          float mIsLee    = clamp(aux.z, 0.0, 1.0);

          float isSubmerged = 1.0 - smoothstep(-0.02, 0.02, elev);

          // 1. Coastal windward lush Black Sea / Kaçkar rainforest vs leeward dry rain-shadow steppe!
          vec3 deepPine   = vec3(0.022, 0.072, 0.028);
          vec3 lushMoss   = vec3(0.068, 0.168, 0.055);
          vec3 highlandGr = vec3(0.125, 0.195, 0.072);

          vec3 windCol = mix(deepPine, lushMoss, smoothstep(0.22, 0.80, medF.x * 0.55 + fineF.x * 0.45));
          windCol = mix(windCol, highlandGr, smoothstep(0.45, 0.85, elev / max(uMountainHeightBu, 0.9)) * 0.55);
          // Rain-drenched windward foliage darkens subtly & gains damp sheen
          windCol *= mix(1.0, 0.78, uWindwardWetness * smoothstep(uLclZBu - 0.15, uLclZBu + 0.35, elev));

          vec3 leeOchre   = vec3(0.325, 0.248, 0.132);
          vec3 leeParched = vec3(0.435, 0.312, 0.148);
          vec3 leeOlive   = vec3(0.185, 0.210, 0.105);
          vec3 leeCol = mix(leeOlive, mix(leeOchre, leeParched, uFohnDryness), smoothstep(0.12, 0.78, mLeeDry + uFohnDryness * 0.32));
          // Subtle orchard / rural parcels on the interior leeward valley floor (x > 5.5)
          float valleyFlat = smoothstep(5.2, 6.4, wp.x) * (1.0 - smoothstep(0.35, 0.58, elev));
          vec2 pId = floor(xz * 0.85);
          float pVar = hash21(pId);
          vec3 orchard = mix(vec3(0.26, 0.25, 0.13), vec3(0.16, 0.23, 0.09), pVar);
          leeCol = mix(leeCol, orchard, valleyFlat * mix(0.65, 0.28, uFohnDryness));

          vec3 col = mix(windCol, leeCol, smoothstep(0.18, 0.78, mIsLee));
          col *= mix(0.88, 1.12, microG);
          float rough = mix(mix(0.86, 0.52, uWindwardWetness * 0.65), 0.90, mIsLee);

          // 2. Exposed alpine granite cliffs & ridges
          float cliffFac = clamp(max(mCliff * 0.88, smoothstep(0.44, 0.72, slopeAngle + (ridge - 0.5) * 0.16)), 0.0, 1.0);
          cliffFac = max(cliffFac, mCrest * 0.62);
          vec3 rockDark  = vec3(0.088, 0.085, 0.082);
          vec3 rockLight = vec3(0.245, 0.238, 0.228);
          vec3 rockCol = mix(rockDark, rockLight, smoothstep(0.20, 0.84, ridge * 0.58 + fineF.x * 0.42));
          col = mix(col, rockCol, cliffFac);
          rough = mix(rough, 0.80, cliffFac);

          // 3. DYNAMIC ALPINE SNOWPACK WITH LIVE FOHN MELT RECESSION ON LEEWARD SLOPE!
          // Windward snow clings cleanly at high altitude; leeward snow recedes dramatically as uFohnMelt -> 1!
          if (uSnowCoverEnabled > 0.5) {
            float elevNorm = elev / max(uMountainHeightBu, 0.9);
            // Windward snow threshold stays near summit/freezing line
            float windSnowBase = smoothstep(0.56, 0.86, elevNorm + (macroF.x - 0.5) * 0.18) *
                                 smoothstep(1.25, 2.15, uMountainHeightBu);
            // Leeward snow starts lower (mSnowPot) when Föhn is weak, and melts/retreats rapidly upward as uFohnMelt rises!
            float meltShift = uFohnMelt * 0.58;
            float leeSnowBase = smoothstep(0.28 + meltShift, 0.52 + meltShift * 1.15, elevNorm + (macroF.x - 0.5) * 0.16) *
                                max(mSnowPot, smoothstep(0.42, 0.78, elevNorm)) *
                                (1.0 - smoothstep(0.82, 1.0, uFohnMelt) * 0.72);

            float snowRaw = mix(windSnowBase, leeSnowBase, mIsLee);
            // Steep vertical cliffs shed snow naturally
            float snowFac = clamp(snowRaw * (1.0 - smoothstep(0.68, 0.98, slopeAngle) * 0.65), 0.0, 1.0);
            vec3 snowCol = mix(vec3(0.64, 0.74, 0.86), vec3(0.90, 0.94, 0.98), clamp(ny * 0.75 + 0.25, 0.0, 1.0));
            col = mix(col, snowCol, snowFac);
            rough = mix(rough, 0.55, snowFac);

            // Wet dark meltwater rock band just beneath receding leeward snow edge when Föhn melts snow!
            float meltEdge = mIsLee * smoothstep(0.20, 0.75, uFohnMelt) *
                             smoothstep(0.22 + meltShift - 0.14, 0.28 + meltShift, elevNorm) * (1.0 - snowFac);
            col = mix(col, rockDark * 0.65, meltEdge * 0.55);
            rough = mix(rough, 0.34, meltEdge * 0.75);
          }

          // 4. Sandy coastal beach & submerged seabed (X < -5.0)
          float beachBand = (1.0 - smoothstep(0.01, 0.13, elev)) * (1.0 - isSubmerged) * (1.0 - mIsLee);
          col = mix(col, vec3(0.55, 0.48, 0.34), beachBand * 0.86);

          vec3 seabedCol = mix(vec3(0.36, 0.35, 0.26), vec3(0.05, 0.16, 0.25), smoothstep(0.0, 0.72, max(-elev, 0.0)));
          col = mix(col, seabedCol, max(isSubmerged, mSea * isSubmerged));

          // 5. Interactive 3D target hover ring
          if (uHoverActive > 0.01) {
            float dH = length(wp.xz - uHoverPos.xz);
            float pulse = 0.65 + 0.08 * sin(uTime * 5.0);
            float ring = smoothstep(pulse - 0.08, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
            float hA = clamp(ring * uHoverActive, 0.0, 1.0);
            col = mix(col, vec3(0.14, 0.88, 0.80), hA * 0.85);
            r.emissive += vec3(0.12, 0.72, 0.64) * hA * 0.65;
          }

          vec2 gF = fineF.yz * 0.44 + medF.yz * 0.22;
          vec3 gradW = vec3(gF.x, 0.0, gF.y);
          gradW.y += cos(elev * 9.5 + macroF.x * 1.6) * 0.30 * cliffFac;

          r.albedo = col;
          r.roughness = clamp(rough, 0.28, 0.95);
          r.bumpGradW = gradW;
          r.bumpStrength = mix(0.10, 0.26, cliffFac);
          return r;
        }
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        OroBiome _ob = evalOroTerrain(vWorldPos, normalize(vWorldNormal), vMasks, vAux);
        diffuseColor.rgb *= _ob.albedo;
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _ob.roughness;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _ob.emissive;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _ob.bumpGradW - nw * dot(_ob.bumpGradW, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - _ob.bumpStrength * gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'yf_oro_terrain_v1';
  return { material, uniforms };
}

// =============================================================================
// 3. MODE 2 & 3 (CEPHE & YUKSELIM): ANATOLIAN STEPPE PLATEAU PBR SHADER
// =============================================================================

/**
 * Expected vertex attribute:
 *  - aMasks : vec4(steppe, hill_rock, agri_patch, town)
 */
export function createPlainTerrainMaterial({ sunDir = new THREE.Vector3(0.6, 0.6, 0.5) } = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uTime: { value: 0.0 },
    uRegimeMode: { value: 0.0 },     // 0 = cephe (frontal), 1 = yukselim (convective steppe)
    uFrontX: { value: 0.4 },
    uHeatIntensity: { value: 0.75 }, // Mode 3 sun-heated ground warmth
    uRainIntensity: { value: 0.70 }, // Wet ground darkening under rain shaft / frontal deck
    uHoverPos: { value: new THREE.Vector3(9999, 9999, 9999) },
    uHoverActive: { value: 0.0 },
  };

  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.88,
    metalness: 0.0,
    envMapIntensity: 0.62,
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
        uniform float uRegimeMode;
        uniform float uFrontX;
        uniform float uHeatIntensity;
        uniform float uRainIntensity;
        uniform vec3 uHoverPos;
        uniform float uHoverActive;

        varying vec3 vWorldPos;
        varying vec3 vWorldNormal;
        varying vec4 vMasks;

        ${GLSL_NOISE_LIB}
        `
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        vec2 xz = vWorldPos.xz;
        float elev = vWorldPos.y;
        vec3 wn = normalize(vWorldNormal);

        vec3 macroF = fbm2DGrad(xz * 0.42 + vec2(1.4, -2.2));
        vec3 medF   = fbm2DGrad(xz * 1.85 + vec2(macroF.x * 0.45));
        vec3 fineF  = fbm2DGrad(xz * 6.50 + vec2(-1.8, 3.4));
        float microG = vnoise2D(xz * 26.0);
        float ridge  = ridgedFbm2D(xz * 2.2);

        float mSteppe = clamp(vMasks.x, 0.0, 1.0);
        float mHill   = clamp(vMasks.y, 0.0, 1.0);
        float mAgri   = clamp(vMasks.z, 0.0, 1.0);
        float mTown   = clamp(vMasks.w, 0.0, 1.0);

        // Anatolian steppe agricultural patchwork (warm golden wheat + sage olive)
        vec2 pId = floor(xz * 0.72);
        float pVar = hash21(pId);
        vec2 pF = fract(xz * 0.72);
        float pEdge = 1.0 - smoothstep(0.02, 0.055, min(min(pF.x, 1.0 - pF.x), min(pF.y, 1.0 - pF.y)));

        vec3 goldWheat = vec3(0.41, 0.32, 0.15);
        vec3 sageCrop  = vec3(0.18, 0.24, 0.11);
        vec3 ochreSoil = vec3(0.32, 0.24, 0.14);
        vec3 hillRock  = mix(vec3(0.13, 0.12, 0.11), vec3(0.26, 0.24, 0.21), smoothstep(0.2, 0.85, ridge));

        vec3 col = mix(sageCrop, goldWheat, smoothstep(0.22, 0.80, pVar * 0.65 + mAgri * 0.35));
        col = mix(col, ochreSoil, smoothstep(0.55, 0.85, macroF.x) * 0.35);
        col = mix(col, vec3(0.22, 0.19, 0.14), pEdge * 0.34 * mSteppe);
        col = mix(col, hillRock, smoothstep(0.15, 0.78, mHill));
        col = mix(col, vec3(0.29, 0.28, 0.26), mTown * 0.65);
        col *= mix(0.88, 1.12, microG);

        float _plainRough = 0.88;
        vec3 _plainEmissive = vec3(0.0);

        if (uRegimeMode < 0.5) {
          // Mode 2 (Cephe): crisp cool-wet darkening behind advancing cold front (x < uFrontX)
          float coldSide = 1.0 - smoothstep(uFrontX - 0.6, uFrontX + 0.6, vWorldPos.x);
          float rainZone = smoothstep(uFrontX - 6.8, uFrontX - 4.0, vWorldPos.x) *
                           (1.0 - smoothstep(uFrontX - 0.2, uFrontX + 0.9, vWorldPos.x));
          col = mix(col, col * vec3(0.74, 0.84, 0.96), coldSide * 0.45);
          col *= mix(1.0, 0.68, rainZone * uRainIntensity * 0.85);
          _plainRough = mix(0.88, 0.36, rainZone * uRainIntensity * 0.78);
        } else {
          // Mode 3 (Yükselim / Kırkikindi): sun-heated warm steppe glow + dark wet rain shaft in center!
          float rCenter = length(xz);
          float heatRing = smoothstep(1.8, 7.5, rCenter);
          col = mix(col, col * vec3(1.16, 1.02, 0.80), uHeatIntensity * 0.55);
          // Subtle warm solar radiation shimmer on sun-baked ground
          float heatPulse = 0.5 + 0.5 * sin(xz.x * 2.2 + xz.y * 2.4 - uTime * 2.5);
          _plainEmissive += vec3(0.32, 0.14, 0.03) * uHeatIntensity * heatRing * (0.08 + 0.08 * heatPulse);
          // Rain-soaked dark ground directly under Kırkikindi Cb storm shaft
          float wetCore = (1.0 - smoothstep(1.4, 3.4, rCenter)) * uRainIntensity;
          col *= mix(1.0, 0.60, wetCore * 0.85);
          _plainRough = mix(0.88, 0.28, wetCore * 0.85);
        }

        if (uHoverActive > 0.01) {
          float dH = length(xz - uHoverPos.xz);
          float pulse = 0.65 + 0.08 * sin(uTime * 5.0);
          float ring = smoothstep(pulse - 0.08, pulse, dH) * (1.0 - smoothstep(pulse, pulse + 0.08, dH));
          float hA = clamp(ring * uHoverActive, 0.0, 1.0);
          col = mix(col, vec3(0.14, 0.88, 0.80), hA * 0.85);
          _plainEmissive += vec3(0.12, 0.72, 0.64) * hA * 0.65;
        }

        diffuseColor.rgb *= col;
        vec2 _pg = fineF.yz * 0.38 + medF.yz * 0.20;
        vec3 _pBumpW = vec3(_pg.x, 0.0, _pg.y);
        `
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `
        #include <roughnessmap_fragment>
        roughnessFactor = _plainRough;
        `
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        totalEmissiveRadiance += _plainEmissive;
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vWorldNormal);
          vec3 gT = _pBumpW - nw * dot(_pBumpW, nw);
          normal = normalize((viewMatrix * vec4(normalize(nw - 0.14 * gT), 0.0)).xyz);
        }
        `
      );
  };

  material.customProgramCacheKey = () => 'yf_plain_terrain_v1';
  return { material, uniforms };
}

// =============================================================================
// 4. SHARED STRATIFIED GEOLOGICAL CUTAWAY WALLS
// =============================================================================

export function createStratifiedWallsMaterial({ blockBaseY = -1.6 } = {}) {
  const uniforms = {
    uBlockBaseY: { value: blockBaseY },
  };
  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.90,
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
        float sedThick = vWallData.z;

        float nM = fbm2D(vec2(wallU * 0.35, wallY * 0.65));
        float nF = fbm2D(vec2(wallU * 2.8, wallY * 5.0));
        float nG = vnoise2D(vec2(wallU * 20.0, wallY * 22.0));

        float dip = 0.14 * sin(wallU * 0.24 + 0.5);
        float zB = (wallY - dip) * 4.4 + nM * 0.35;
        float bedA = 0.5 + 0.5 * sin(zB * 3.14159);
        float bedB = 0.5 + 0.5 * sin(zB * 8.2 + 1.1 + nF * 0.6);
        float shale = smoothstep(0.76, 0.96, sin(zB * 14.5));

        vec3 baseDark = vec3(0.052, 0.048, 0.044);
        vec3 midRock  = vec3(0.125, 0.115, 0.104);
        vec3 warmSand = vec3(0.205, 0.180, 0.148);

        vec3 bedCol = mix(midRock, warmSand, smoothstep(0.24, 0.78, bedA * 0.65 + bedB * 0.35));
        bedCol = mix(bedCol, baseDark, shale * 0.58);
        bedCol *= mix(0.90, 1.08, nF * 0.5 + nG * 0.5);
        bedCol *= mix(0.78, 1.0, smoothstep(uBlockBaseY, uBlockBaseY + 0.55, wallY));

        float dz = wallY - bedrockY;
        float hasCap = smoothstep(0.04, 0.12, sedThick);
        float capFac = hasCap * smoothstep(0.002, 0.030, dz + (nF - 0.5) * 0.02);
        vec3 capCol = mix(vec3(0.32, 0.26, 0.18), vec3(0.46, 0.38, 0.25), nF);
        float seam = hasCap * (1.0 - smoothstep(0.0, 0.03, abs(dz - 0.008))) * 0.45;

        vec3 finalCol = mix(bedCol, capCol, capFac);
        finalCol = mix(finalCol, vec3(0.03, 0.026, 0.022), seam);
        finalCol *= mix(1.0, 0.78, 1.0 - smoothstep(0.0, 0.06, max(topY - wallY, 0.0)));
        if (_wn.y < -0.5) finalCol = baseDark * 0.85;

        diffuseColor.rgb *= finalCol;
        float _wBump = cos(zB * 3.14159) * 0.24 + (nG - 0.5) * 0.15;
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

  material.customProgramCacheKey = () => 'yf_strat_walls_v1';
  return { material, uniforms };
}

// =============================================================================
// 5. MODE 1 COASTAL SEA SURFACE & CUTAWAY WATER-COLUMN WALLS
// =============================================================================

export function createCoastalSeaSurfaceMaterial({ sunDir = new THREE.Vector3(0.6, 0.6, 0.5) } = {}) {
  const uniforms = {
    uTime: { value: 0.0 },
    uSunDir: { value: sunDir.clone().normalize() },
    uEvapIntensity: { value: 0.65 },
  };

  const material = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    roughness: 0.055,
    metalness: 0.0,
    ior: 1.333,
    reflectivity: 0.92,
    clearcoat: 0.74,
    clearcoatRoughness: 0.04,
    envMapIntensity: 1.35,
    transparent: true,
    opacity: 0.80,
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
        uniform float uEvapIntensity;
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
        vec3 wA = fbm2DGrad(xz * 1.25 + vec2(-uTime * 0.35, uTime * 0.12));
        vec3 wB = vnoise2DGrad(xz * 3.80 + vec2(-uTime * 0.52, -uTime * 0.22));
        vec2 _seaG = wA.yz * 0.06 + wB.yz * 0.035;

        vec3 colShallow = vec3(0.065, 0.39, 0.46);
        vec3 colDeep    = vec3(0.018, 0.13, 0.26);
        vec3 seaCol = mix(colShallow, colDeep, smoothstep(0.05, 0.68, vDepth));

        // Coastal surf foam near shore
        float surfBand = 1.0 - smoothstep(0.008, 0.095, vDepth);
        float surfN = smoothstep(0.38, 0.76, wA.x * 0.6 + wB.x * 0.4 + 0.14 * sin(uTime * 2.4 - vDepth * 34.0));
        seaCol = mix(seaCol, vec3(0.88, 0.95, 0.98), surfBand * surfN * 0.72);

        // Delicate sunlit moisture mist sheen rising off warm sea
        float evapHaze = smoothstep(0.45, 0.85, wA.x) * uEvapIntensity * 0.18;
        seaCol = mix(seaCol, vec3(0.68, 0.88, 0.96), evapHaze);

        float alpha = mix(0.44, 0.78, smoothstep(0.04, 0.65, vDepth));
        alpha = max(alpha, surfBand * surfN * 0.82);
        diffuseColor.rgb = seaCol;
        diffuseColor.a = clamp(alpha * smoothstep(0.002, 0.025, vDepth), 0.0, 0.88);
        `
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec3 nw = normalize(vec3(-_seaG.x, 1.0, -_seaG.y));
          normal = normalize((viewMatrix * vec4(nw, 0.0)).xyz);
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

  material.customProgramCacheKey = () => 'yf_coastal_sea_v1';
  return { material, uniforms };
}

export function createSeaCutawayMaterial() {
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      varying vec3 vWorldPos;
      void main() {
        float depth = max(-vWorldPos.y, 0.0);
        vec3 colTop = vec3(0.08, 0.45, 0.58);
        vec3 colBot = vec3(0.02, 0.14, 0.30);
        vec3 col = mix(colTop, colBot, smoothstep(0.0, 0.75, depth));
        float topEdge = 1.0 - smoothstep(0.0, 0.03, depth);
        col = mix(col, vec3(0.70, 0.92, 0.98), topEdge * 0.55);
        gl_FragColor = vec4(col, clamp(0.42 + 0.18 * smoothstep(0.0, 0.75, depth) + topEdge * 0.2, 0.0, 0.72));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  return { material };
}

// =============================================================================
// 6. VOLUMETRIC LIT CLOUD PUFF SHADER, COLD WEDGE & LCL REFERENCE PLANE
// =============================================================================

export function createVolumetricCloudMaterial({
  sunDir = new THREE.Vector3(0.6, 0.6, 0.5),
  opacity = 0.92,
} = {}) {
  const uniforms = {
    uSunDir: { value: sunDir.clone().normalize() },
    uTime: { value: 0.0 },
    uTopColor: { value: new THREE.Color(0xf8fbff) },
    uMidColor: { value: new THREE.Color(0xcbd5e1) },
    uBaseColor: { value: new THREE.Color(0x526174) },
    uStormFactor: { value: 0.0 },    // 0 = bright cumulus, 1 = dark rain-heavy Cb storm base
    uLightningFlash: { value: 0.0 }, // 0..1 golden internal cloud flash for Mode 3 Cb core
    uOpacity: { value: opacity },
  };

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: true,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vWorldNormal;
      varying vec3 vLocalNormal;
      varying vec3 vWorldPos;
      varying vec3 vInstCenter;
      void main() {
        #ifdef USE_INSTANCING
          vec4 localP = instanceMatrix * vec4(position, 1.0);
          vec3 instN = mat3(instanceMatrix) * normal;
          vInstCenter = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
        #else
          vec4 localP = vec4(position, 1.0);
          vec3 instN = normal;
          vInstCenter = (modelMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
        #endif
        vec4 wp = modelMatrix * localP;
        vWorldPos = wp.xyz;
        vLocalNormal = normalize(normal);
        vWorldNormal = normalize(mat3(modelMatrix) * instN);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uSunDir;
      uniform float uTime;
      uniform vec3 uTopColor;
      uniform vec3 uMidColor;
      uniform vec3 uBaseColor;
      uniform float uStormFactor;
      uniform float uLightningFlash;
      uniform float uOpacity;

      varying vec3 vWorldNormal;
      varying vec3 vLocalNormal;
      varying vec3 vWorldPos;
      varying vec3 vInstCenter;

      ${GLSL_NOISE_LIB}

      void main() {
        vec3 n = normalize(vWorldNormal);
        vec3 v = normalize(cameraPosition - vWorldPos);
        float ndl = dot(n, uSunDir) * 0.5 + 0.5;
        float upGrad = clamp(n.y * 0.55 + 0.45, 0.0, 1.0);
        float fNoise = fbm2D(vWorldPos.xz * 0.95 + vec2(vWorldPos.y * 0.85, uTime * 0.08));

        vec3 darkBase = mix(uBaseColor, vec3(0.20, 0.25, 0.33), uStormFactor);
        vec3 litTop   = mix(uTopColor, vec3(0.86, 0.90, 0.95), uStormFactor * 0.35);

        // Soft volumetric powder scattering: bright silver-white sunlit top, cool slate rain base
        vec3 col = mix(darkBase, uMidColor, smoothstep(0.18, 0.62, upGrad * 0.72 + ndl * 0.28 + (fNoise - 0.5) * 0.18));
        col = mix(col, litTop, smoothstep(0.55, 0.95, ndl * 0.62 + upGrad * 0.48 + (fNoise - 0.5) * 0.14));

        // Subtle sunlit forward/rim silver lining
        float rim = pow(1.0 - max(dot(n, v), 0.0), 2.4);
        col += vec3(0.24, 0.27, 0.31) * rim * (0.45 + 0.55 * ndl);

        // Internal warm lightning flash pulsing inside Cb core
        if (uLightningFlash > 0.01) {
          float coreDist = length(vWorldPos.xz);
          float flashMask = (1.0 - smoothstep(0.5, 4.2, coreDist)) * (1.0 - smoothstep(0.3, 0.9, upGrad));
          col += vec3(1.1, 0.95, 0.42) * uLightningFlash * flashMask * 0.95;
        }

        // Convert rough sRGB-tuned colors to linear before ACES tonemapping
        col = pow(max(col, vec3(0.0)), vec3(1.45));
        float softEdge = smoothstep(0.02, 0.38, max(dot(n, v), 0.0));
        float alpha = clamp(uOpacity * mix(0.68, 1.0, softEdge), 0.0, 0.96);

        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });

  return { material, uniforms };
}

export function createAirMassWedgeMaterial() {
  const uniforms = {
    uTime: { value: 0.0 },
    uColdColor: { value: new THREE.Color(0x1d4ed8) },
    uEdgeColor: { value: new THREE.Color(0x60a5fa) },
    uOpacity: { value: 0.34 },
  };

  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms,
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      varying vec2 vUv;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform vec3 uColdColor;
      uniform vec3 uEdgeColor;
      uniform float uOpacity;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      varying vec2 vUv;

      void main() {
        vec3 n = normalize(vWorldNormal);
        vec3 v = normalize(cameraPosition - vWorldPos);
        float fres = pow(1.0 - abs(dot(n, v)), 1.9);
        float flowBand = 0.5 + 0.5 * sin(vWorldPos.x * 2.2 - uTime * 2.4);
        vec3 col = mix(uColdColor, uEdgeColor, clamp(fres * 0.8 + flowBand * 0.18, 0.0, 1.0));
        float alpha = clamp(uOpacity * (0.55 + 0.65 * fres + 0.12 * flowBand), 0.0, 0.68);
        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  return { material, uniforms };
}

export function createLclPlaneMaterial() {
  const uniforms = {
    uColor: { value: new THREE.Color(0x0284c7) },
    uTime: { value: 0.0 },
    uOpacityScale: { value: 1.0 },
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
      uniform vec3 uColor;
      uniform float uTime;
      uniform float uOpacityScale;
      varying vec3 vWorldPos;
      void main() {
        // Subtle scientific dashed condensation-level contour sheet
        float gridX = 1.0 - smoothstep(0.03, 0.08, abs(fract(vWorldPos.x * 0.65) - 0.5));
        float gridZ = 1.0 - smoothstep(0.03, 0.08, abs(fract(vWorldPos.z * 0.65) - 0.5));
        float rim = smoothstep(5.8, 6.8, abs(vWorldPos.z));
        float alpha = (0.07 + max(gridX, gridZ) * 0.14 + rim * 0.22) * uOpacityScale;
        if (alpha < 0.004) discard;
        vec3 col = mix(uColor, vec3(0.75, 0.92, 1.0), max(gridX, gridZ) * 0.55 + rim * 0.5);
        gl_FragColor = vec4(col, clamp(alpha, 0.0, 0.52));
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  return { material, uniforms };
}
