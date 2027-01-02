// Real-time player for the Blender shots: same models, animation, camera moves, cuts and captions.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { RectAreaLightUniformsLib } from 'three/addons/lights/RectAreaLightUniformsLib.js';
import { exportVideo } from './export.js';
import * as sound from './sound.js';
import * as editor from './editor.js';
import { STYLES, captionState, drawCaption } from './captions.js';

const FPS = 24, DURATION = 20;
const RANGES = [[0, 60], [60, 89], [89, 126], [126, 180], [180, 209], [209, 235], [235, 264], [264, 311], [311, 355], [348, 379], [379, 419], [419, 480]];
const WHIP = { 56: 18, 57: 42, 58: 76, 59: 112, 60: 100, 61: 56, 62: 20 };
const PUNCH = [...[3.72, 5.24, 7.52, 8.70, 9.78, 11.02, 12.96, 15.80, 17.46].map(s => [s, 0.07, 0.30]),
  ...[3.02, 4.45, 12.30, 13.95, 15.22, 18.92].map(s => [s, 0.05, 0.40])];
const QUALITY = {
  ultra: { w: 1080, msaa: 4, shadow: 4096, dofTaps: 64 },
  high: { w: 1080, msaa: 4, shadow: 2048, dofTaps: 40 },
  smooth: { w: 720, msaa: 2, shadow: 1024, dofTaps: 24 },
};

const $ = id => document.getElementById(id);
const canvas = $('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.NoToneMapping;               // Blender rendered with the "Standard" view
RectAreaLightUniformsLib.init();

// ------------------------------------------------------------ loading
const texCache = new Map(), textureLoader = new THREE.TextureLoader(), hdrCache = new Map();
const pending = [];
function texture(name, color = false) {
  if (!name) return null;
  const key = name + color;
  if (!texCache.has(key)) {
    let done;
    pending.push(new Promise((ok, fail) => { done = textureLoader.load('assets/tex/' + name, ok, undefined, () => fail(new Error('missing ' + name))); }));
    done.flipY = false;
    done.wrapS = done.wrapT = THREE.RepeatWrapping;
    done.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    done.anisotropy = renderer.capabilities.getMaxAnisotropy();
    texCache.set(key, done);
  }
  return texCache.get(key);
}
const rgb = a => new THREE.Color().setRGB(a[0], a[1], a[2], THREE.LinearSRGBColorSpace);

// ------------------------------------------------------------ materials
function triplanar(d) {
  const m = new THREE.MeshStandardMaterial({ roughness: d.rough ?? 1, metalness: 0 });
  const u = {
    tDiff: { value: texture(d.maps.diff, true) }, tNor: { value: texture(d.maps.nor) }, tRough: { value: texture(d.maps.rough) },
    uTile: { value: d.tile }, uTint: { value: new THREE.Vector3(...(d.tint || [1, 1, 1])) }, uTinted: { value: d.tint ? 1 : 0 },
    uBump: { value: d.bump }, uRoughMap: { value: d.rough === null ? 1 : 0 },
  };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    // Blender is Z-up: convert object coordinates back so the texture lies exactly as in the .blend
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vBP; varying vec3 vBN; varying mat3 vNM;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvBP = vec3(position.x, -position.z, position.y); vBN = vec3(normal.x, -normal.z, normal.y); vNM = normalMatrix;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vBP; varying vec3 vBN; varying mat3 vNM;
      uniform sampler2D tDiff, tNor, tRough; uniform float uTile, uTinted, uBump, uRoughMap; uniform vec3 uTint;
      vec3 triW() { vec3 w = pow(abs(normalize(vBN)), vec3(6.0)); return w / (w.x + w.y + w.z); }
      vec3 tri(sampler2D t) { vec3 p = vBP / uTile, w = triW();
        return texture2D(t, p.yz).rgb * w.x + texture2D(t, p.xz).rgb * w.y + texture2D(t, p.xy).rgb * w.z; }`)
      .replace('#include <map_fragment>', 'vec3 tc = tri(tDiff); diffuseColor.rgb *= mix(tc, uTint * dot(tc, vec3(0.2126, 0.7152, 0.0722)), uTinted);')
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = roughness * mix(1.0, tri(tRough).g, uRoughMap);')
      .replace('#include <normal_fragment_maps>', `{
        vec3 p = vBP / uTile, w = triW(), n = normalize(vBN);
        vec3 x = texture2D(tNor, p.yz).xyz * 2.0 - 1.0, y = texture2D(tNor, p.xz).xyz * 2.0 - 1.0, z = texture2D(tNor, p.xy).xyz * 2.0 - 1.0;
        x.xy *= uBump; y.xy *= uBump; z.xy *= uBump;
        vec3 bn = normalize(vec3(x.xy + n.yz, n.x).zxy * w.x + vec3(y.xy + n.xz, n.y).xzy * w.y + vec3(z.xy + n.xy, n.z) * w.z);
        normal = normalize(vNM * vec3(bn.x, bn.z, -bn.y)) * (gl_FrontFacing ? 1.0 : -1.0);
      }`);
  };
  m.customProgramCacheKey = () => 'triplanar';
  return m;
}

function xrayWindow(m, d) {
  const u = { uAmount: { value: d.amount }, uLo: { value: d.lo }, uHi: { value: d.hi }, uGlow: { value: rgb(d.color) } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float _restz; varying float vRest;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRest = _restz;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRest; uniform float uAmount, uLo, uHi; uniform vec3 uGlow;')
      .replace('#include <opaque_fragment>', `#include <opaque_fragment>
        float amt = uAmount * smoothstep(uLo - 0.025, uLo + 0.025, vRest) * (1.0 - smoothstep(uHi - 0.025, uHi + 0.025, vRest));
        float rim = mix(0.08, 0.85, pow(1.0 - abs(dot(normal, normalize(vViewPosition))), 1.6));
        gl_FragColor = vec4(mix(gl_FragColor.rgb, uGlow, amt), gl_FragColor.a * mix(1.0, rim, amt));`);
  };
  m.customProgramCacheKey = () => 'xray';
  m.userData.window = u;
}

function material(d) {
  if (d.kind === 'triplanar') return triplanar(d);
  if (d.kind === 'flat') return new THREE.MeshBasicMaterial({ color: rgb(d.color), opacity: d.alpha, transparent: d.alpha < 1, depthWrite: d.alpha >= 1, side: THREE.DoubleSide });
  if (d.kind === 'sticker') return new THREE.MeshBasicMaterial({ map: texture(d.map, true), transparent: d.blend, depthWrite: !d.blend, side: THREE.DoubleSide });
  if (d.kind === 'xray') return new THREE.MeshBasicMaterial({ color: rgb(d.color), transparent: true, opacity: (d.base + d.rim) / 3, depthWrite: false });
  if (d.kind === 'portal') return new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    uniforms: { tPic: { value: texture(d.map, true) }, tMask: { value: texture(d.mask) }, uScale: { value: d.scale }, uOffset: { value: d.offset } },
    vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `uniform sampler2D tPic, tMask; uniform float uScale, uOffset; varying vec2 vUv;
      void main() { vec2 p = vec2(vUv.x * uScale + uOffset, 1.0 - ((1.0 - vUv.y) * uScale + uOffset));
        vec3 k = texture2D(tMask, vUv).rgb;
        gl_FragColor = vec4(mix(vec3(0.83, 0.93, 1.0), texture2D(tPic, clamp(p, 0.0, 1.0)).rgb, k.r), k.g); }`,
  });
  const p = {
    color: rgb(d.color), roughness: d.rough, metalness: d.metal, emissive: rgb(d.emissive), emissiveIntensity: d.emit,
    map: texture(d.map, true), normalMap: texture(d.normalMap), roughnessMap: texture(d.roughMap), metalnessMap: texture(d.metalMap),
    alphaMap: texture(d.alphaMap), aoMap: texture(d.ao), emissiveMap: texture(d.emissiveMap, true),
    side: d.doubleSided ? THREE.DoubleSide : THREE.FrontSide,
  };
  for (const k of Object.keys(p)) if (p[k] === null) delete p[k];
  const glass = d.alpha < 1;
  if (glass) p.roughness = Math.max(p.roughness, 0.28);
  const m = d.coat && !glass ? new THREE.MeshPhysicalMaterial({ ...p, clearcoat: d.coat }) : new THREE.MeshStandardMaterial(p);
  if (d.cutout || d.alphaMap) { m.alphaTest = 0.35; m.alphaToCoverage = true; m.side = THREE.DoubleSide; }
  if (d.alpha < 1) { m.transparent = true; m.opacity = d.alpha; m.depthWrite = false; }
  if (d.window) xrayWindow(m, d.window);
  return m;
}

// ------------------------------------------------------------ shots
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const pmrem = new THREE.PMREMGenerator(renderer);

async function environment(scene, sky) {
  if (sky.hdr) {
    if (!hdrCache.has(sky.hdr)) hdrCache.set(sky.hdr, new HDRLoader().loadAsync('assets/tex/' + sky.hdr).then(t => (t.mapping = THREE.EquirectangularReflectionMapping, t)));
    const t = await hdrCache.get(sky.hdr);
    scene.background = scene.environment = t;
    scene.backgroundIntensity = scene.environmentIntensity = sky.strength;
  } else {
    const room = new THREE.Scene();
    room.background = rgb(sky.color);
    scene.environment = pmrem.fromScene(room).texture;
    scene.environmentIntensity = sky.strength;
    scene.background = rgb(sky.color).multiplyScalar(sky.strength);
  }
}

// hundreds of identical plants become a few instanced draws
function instanceStatics(root) {
  root.updateMatrixWorld(true);
  const groups = new Map();
  for (const node of [...root.children]) {
    if (!/^inst/.test(node.userData.name || '')) continue;
    node.traverse(o => {
      if (!o.isMesh) return;
      const key = o.geometry.uuid + o.material.uuid;
      if (!groups.has(key)) groups.set(key, { geometry: o.geometry, material: o.material, matrices: [] });
      groups.get(key).matrices.push(o.matrixWorld.clone());
    });
    root.remove(node);
  }
  for (const g of groups.values()) {
    const mesh = new THREE.InstancedMesh(g.geometry, g.material, g.matrices.length);
    g.matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
    mesh.computeBoundingSphere();
    mesh.receiveShadow = true;
    root.add(mesh);
  }
}

async function loadShot(n) {
  const id = 's' + String(n).padStart(2, '0');
  const [info, model] = await Promise.all([fetch(`assets/${id}.json`).then(r => r.json()), gltf.loadAsync(`assets/${id}.glb`)]);
  const scene = new THREE.Scene();
  scene.add(model.scene);
  await environment(scene, info.sky);
  const mats = new Map(), nodes = new Map();
  model.scene.traverse(o => {
    if (o.userData.name) nodes.set(o.userData.name, o);
    if (!o.isMesh) return;
    const name = o.material.name, d = info.materials[name];
    if (!d) return;
    if (!mats.has(name)) { const m = material(d); m.name = name; mats.set(name, m); }
    o.material = mats.get(name);
    const lit = d.kind === 'std' || d.kind === 'triplanar';
    o.castShadow = lit && d.alpha !== 0 && !(d.alpha < 1);
    o.receiveShadow = lit;
    if (o.isSkinnedMesh) o.frustumCulled = false;
    if (!lit) o.renderOrder = 2;
  });
  instanceStatics(model.scene);
  const prepass = [], windows = [];
  model.scene.traverse(o => { if (o.isMesh && o.material.userData.window) windows.push(o); });
  for (const o of windows) {
    const depth = o.clone(false);
    depth.userData = {};
    depth.material = new THREE.MeshBasicMaterial({ colorWrite: false, transparent: true });
    if (o.isSkinnedMesh) depth.bind(o.skeleton, o.bindMatrix);
    depth.castShadow = depth.receiveShadow = false;
    depth.renderOrder = 1;
    o.renderOrder = 1.5;
    o.parent.add(depth);
    prepass.push([depth, o]);
  }
  const mixer = new THREE.AnimationMixer(model.scene);
  const actions = model.animations.map(c => { const a = mixer.clipAction(c); a.play(); return a; });

  const lights = info.lights.map(d => {
    let l;
    if (d.type === 'SUN') {
      l = new THREE.DirectionalLight(rgb(d.color), d.energy[0]);
      l.castShadow = d.shadow;
      Object.assign(l.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: 0.5, far: 24 });
      l.shadow.bias = -0.0002; l.shadow.normalBias = 0.025; l.shadow.radius = 3;
      scene.add(l.target);
    } else l = new THREE.RectAreaLight(rgb(d.color), 0, Math.max(d.size, 0.35), Math.max(d.size, 0.35));
    scene.add(l);
    return { l, d };
  });
  const camera = new THREE.PerspectiveCamera(45, 9 / 16, 0.03, 400);
  return { n, info, scene, camera, mixer, actions, lights, mats, nodes, prepass };
}

const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), focusPoint = new THREE.Vector3();
function pose(s, t) {
  const { info, camera } = s, count = info.last - info.first + 1;
  const x = THREE.MathUtils.clamp(t * FPS - info.first, 0, count - 1), i = Math.floor(x + 1e-4), j = Math.min(i + 1, count - 1), f = x - i;
  const mix = a => a[i] + (a[j] - a[i]) * f;
  const clipTime = (info.first + x) / FPS;
  for (const a of s.actions) a.time = Math.min(clipTime, a.getClip().duration);
  s.mixer.update(0);
  for (const name in info.hidden) { const o = s.nodes.get(name); if (o) o.visible = !info.hidden[name][i]; }
  const c = info.camera;
  camera.position.fromArray(c.pos[i]).lerp(v1.fromArray(c.pos[j]), f);
  camera.quaternion.copy(q1.fromArray(c.quat[i])).slerp(q2.fromArray(c.quat[j]), f);
  camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(18 / mix(c.lens)));      // 36 mm on the tall side
  camera.updateProjectionMatrix();
  s.focus = mix(c.focus);
  s.lens = mix(c.lens);
  focusPoint.set(0, 0, -1).applyQuaternion(camera.quaternion).multiplyScalar(info.fstop ? s.focus : 2.5).add(camera.position);
  for (const { l, d } of s.lights) {
    v1.fromArray(d.pos[i]); v2.fromArray(d.dir[i]).normalize();
    if (l.isDirectionalLight) {
      l.intensity = mix(d.energy);
      l.position.copy(focusPoint).addScaledVector(v2, -10);
      l.target.position.copy(focusPoint);
    } else {
      l.intensity = mix(d.energy) / (4 * l.width * l.height) * (d.size < 0.2 ? 0.35 : 1);   // watts -> radiance
      l.position.copy(v1);
      l.lookAt(v2.add(v1));
    }
  }
  for (const [name, m] of s.mats) {
    const a = info.materials[name].anim;
    if (!a) continue;
    if (a.emit) m.emissiveIntensity = mix(a.emit);
    if (a.scale) m.uniforms.uScale.value = mix(a.scale);
    if (a.offset) m.uniforms.uOffset.value = mix(a.offset);
    const w = m.userData.window;
    if (w) {
      for (const [k, u] of [['amount', 'uAmount'], ['lo', 'uLo'], ['hi', 'uHi']]) if (a[k]) w[u].value = mix(a[k]);
      const see = w.uAmount.value > 0.01;
      if (m.transparent !== see) { m.transparent = see; m.depthWrite = !see; m.side = see ? THREE.FrontSide : THREE.DoubleSide; m.needsUpdate = true; }
    }
  }
  for (const [depth, o] of s.prepass) depth.visible = o.visible && o.material.transparent;
}

// ------------------------------------------------------------ post processing
const vert = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const dofMat = taps => new THREE.ShaderMaterial({
  defines: { TAPS: taps }, vertexShader: vert, depthTest: false, depthWrite: false,
  uniforms: { tColor: { value: null }, tDepth: { value: null }, uFocus: { value: 1 }, uCoc: { value: 0 }, uNear: { value: 0.03 }, uFar: { value: 400 } },
  fragmentShader: `uniform sampler2D tColor, tDepth; uniform float uFocus, uCoc, uNear, uFar; varying vec2 vUv;
    float dist(vec2 uv) { float z = texture2D(tDepth, uv).x * 2.0 - 1.0; return 2.0 * uNear * uFar / (uFar + uNear - z * (uFar - uNear)); }
    float coc(float d) { return min(uCoc * abs(d - uFocus) / d, 0.022); }       // radius, fraction of the height
    void main() {
      float d0 = dist(vUv), r0 = coc(d0), r = max(r0, 0.012);
      vec3 sum = texture2D(tColor, vUv).rgb; float n = 1.0;
      for (int i = 1; i < TAPS; i++) {
        float a = float(i) * 2.39996, k = sqrt(float(i) / float(TAPS)) * r;
        vec2 uv = vUv + vec2(cos(a) * k * 16.0 / 9.0, sin(a) * k);
        float d = dist(uv), c = coc(d);
        if (d > d0) c = min(c, r0 * 1.5);                                       // sharp foreground keeps its edge
        float w = smoothstep(k - 0.002, k + 0.002, c);
        sum += mix(sum / n, texture2D(tColor, uv).rgb, w); n += 1.0;
      }
      gl_FragColor = vec4(sum / n, 1.0);
    }`,
});

const captionCanvas = document.createElement('canvas');
captionCanvas.width = 1080; captionCanvas.height = 1920;
const captionTex = new THREE.CanvasTexture(captionCanvas);
captionTex.generateMipmaps = false;
captionTex.minFilter = THREE.LinearFilter;

const finalMat = new THREE.ShaderMaterial({
  vertexShader: vert, depthTest: false, depthWrite: false,
  uniforms: {
    tA: { value: null }, tB: { value: null }, tCap: { value: captionTex }, uMix: { value: 0 }, uZoom: { value: 1 }, uWhip: { value: 0 },
    uGamma: { value: 1 }, uPx: { value: new THREE.Vector2() },
  },
  fragmentShader: `uniform sampler2D tA, tB, tCap; uniform float uMix, uZoom, uWhip, uGamma; uniform vec2 uPx; varying vec2 vUv;
    vec3 srgb(vec3 c) { c = clamp(c, 0.0, 1.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
    vec3 raw(vec2 uv) { return mix(texture2D(tA, uv).rgb, texture2D(tB, uv).rgb, uMix); }
    vec3 px(vec2 uv) {
      if (uWhip <= 0.0) return srgb(raw(uv));
      vec3 s = vec3(0.0);
      for (int i = 0; i < 48; i++) s += srgb(raw(uv + vec2((float(i) / 47.0 - 0.5) * uWhip, 0.0)));
      return s / 48.0;
    }
    void main() {
      float k = 1.0 - 1.0 / uZoom;
      vec2 uv = vec2(k * 0.5, k * 0.55) + vUv / uZoom;
      vec3 c = px(uv);
      if (uWhip <= 0.0) {
        vec3 blur = (px(uv + vec2(uPx.x, 0.0)) + px(uv - vec2(uPx.x, 0.0)) + px(uv + vec2(0.0, uPx.y)) + px(uv - vec2(0.0, uPx.y))) * 0.25;
        c = clamp(c + (c - blur) * 0.45, 0.0, 1.0);
      }
      c = pow(c, vec3(1.0 / uGamma));
      vec2 q = vUv - 0.5; c *= 1.0 - 0.16 * smoothstep(0.35, 0.75, length(q));
      vec4 cap = texture2D(tCap, vUv);
      gl_FragColor = vec4(mix(c, cap.rgb, cap.a), 1.0);
    }`,
});

let Q, targets, dof, bloom;
const quad = new FullScreenQuad();
function setQuality(name) {
  Q = QUALITY[name];
  const w = Q.w, h = w * 16 / 9;
  renderer.setSize(w, h, false);
  targets?.forEach(t => { t.raw.dispose(); t.out.dispose(); });
  targets = [0, 1].map(() => ({
    raw: new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: Q.msaa, depthTexture: new THREE.DepthTexture(w, h) }),
    out: new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType }),
  }));
  dof?.dispose(); bloom?.dispose();
  dof = dofMat(Q.dofTaps);
  bloom = new UnrealBloomPass(new THREE.Vector2(w, h), 0.08, 0.4, 1.35);
  finalMat.uniforms.uPx.value.set(1.5 / w, 1.5 / h);
  for (const s of shots) for (const { l } of s.lights) if (l.shadow) { l.shadow.mapSize.set(Q.shadow, Q.shadow); l.shadow.map?.dispose(); l.shadow.map = null; }
}

function renderShot(s, t, T) {
  pose(s, t);
  renderer.setRenderTarget(T.raw);
  renderer.render(s.scene, s.camera);
  const u = dof.uniforms;
  u.tColor.value = T.raw.texture; u.tDepth.value = T.raw.depthTexture; u.uFocus.value = s.focus;
  // thin lens: blur radius as a fraction of the 36 mm frame height
  const f = s.lens / 1000;
  u.uCoc.value = s.info.fstop ? (f * f) / (2 * s.info.fstop * Math.max(s.focus - f, 0.05) * 0.036) : 0;
  quad.material = dof;
  renderer.setRenderTarget(T.out);
  quad.render(renderer);
  bloom.render(renderer, null, T.out, 0, false);
  return T.out.texture;
}

// ------------------------------------------------------------ captions
let cues, captionKey = '';
function showCaption(t) {
  const style = sound.state.captions.on ? sound.state.captions.style : '';
  const now_ = captionState(cues, t, style);
  if (now_.key === captionKey) return;
  captionKey = now_.key;
  drawCaption(captionCanvas.getContext('2d'), now_, style);
  captionTex.needsUpdate = true;
}

// ------------------------------------------------------------ one frame
const shots = [];
export function renderFrame(t) {
  t = Math.min(t, DURATION - 1 / FPS);
  const frame = Math.floor(t * FPS + 1e-4);
  const live = shots.filter((_, i) => frame >= RANGES[i][0] && frame < RANGES[i][1]);
  const u = finalMat.uniforms;
  u.tA.value = renderShot(live[0], t, targets[0]);
  if (live.length === 2) {                                             // cross-dissolve 9 -> 10
    const [from, to] = [RANGES[live[0].n - 1], RANGES[live[1].n - 1]];
    u.tB.value = renderShot(live[1], t, targets[1]);
    u.uMix.value = THREE.MathUtils.clamp((t * FPS - to[0] + 1) / (from[1] - to[0] + 1), 0, 1);
  } else { u.tB.value = u.tA.value; u.uMix.value = 0; }
  u.uZoom.value = 1 + PUNCH.reduce((a, [s, z, d]) => a + (t >= s && t < s + d ? z * (1 - (t - s) / d) ** 2 : 0), 0);
  u.uWhip.value = (WHIP[frame] || 0) / 900;
  u.uGamma.value = t < 11.02 ? 1.12 : 1;
  showCaption(t);
  quad.material = finalMat;
  renderer.setRenderTarget(null);
  quad.render(renderer);
}

// ------------------------------------------------------------ playback + UI
const audio = new (window.AudioContext || window.webkitAudioContext)();
let halt = null, startedAt = 0, position = 0, exporting = false, dirty = true;
const now = () => halt ? Math.min(DURATION, audio.currentTime - startedAt) : position;

function stop() {
  if (!halt) return;
  position = now();
  halt(); halt = null;
  $('play').textContent = 'Play';
}
async function play() {
  await audio.resume();
  if (position >= DURATION - 0.05) position = 0;
  halt?.();
  halt = sound.start(audio, position);
  startedAt = audio.currentTime - position;
  $('play').textContent = 'Pause';
}
function seek(t) {
  const was = !!halt;
  stop(); position = t; dirty = true;
  if (was && t < DURATION - 0.05) play();
}
// after an edit: re-schedule the sound from where we are
function resound() {
  dirty = true;
  if (!halt) return;
  position = now();
  halt(); halt = sound.start(audio, position);
  startedAt = audio.currentTime - position;
}

function tick() {
  requestAnimationFrame(tick);
  if (exporting) return;
  const t = now();
  if (halt && t >= DURATION) { stop(); position = DURATION; }
  if (halt || dirty) {
    dirty = false;
    renderFrame(t);
    $('seek').value = t;
    $('playhead').style.left = `${t / DURATION * 100}%`;
    $('clock').textContent = `${t.toFixed(1)} / ${DURATION.toFixed(1)}`;
  }
}

function setupSettings() {
  const { captions, bed } = sound.state;
  const apply = () => { sound.save(); captionKey = ''; resound(); };
  $('capOn').checked = captions.on;
  $('capStyle').replaceChildren(...Object.entries(STYLES).map(([v, n]) => new Option(n, v, false, v === captions.style)));
  $('capOn').onchange = e => { captions.on = e.target.checked; apply(); };
  $('capStyle').onchange = e => { captions.style = e.target.value; apply(); };
  const fill = () => {
    const none = !sound.beds.length;
    $('bedName').replaceChildren(...(none ? [new Option('No vocal file yet', '')]
      : sound.beds.map(n => new Option(n, n, false, n === bed.name))));
    for (const id of ['bedOn', 'bedName', 'bedVolume']) $(id).disabled = none;
    $('bedOn').checked = !none && bed.on;
  };
  fill();
  $('bedVolume').value = bed.volume;
  $('bedOn').onchange = e => { bed.on = e.target.checked; apply(); };
  $('bedName').onchange = e => { bed.name = e.target.value; apply(); };
  $('bedVolume').onchange = e => { bed.volume = +e.target.value; apply(); };
  $('bedFile').onchange = async e => {
    for (const f of e.target.files) {
      try {
        const name = await sound.addFile(audio, f);
        if (!sound.beds.includes(name)) sound.beds.push(name);
        bed.name = name; bed.on = true;
      } catch { alert(`${f.name} could not be read as audio.`); }
    }
    e.target.value = '';
    fill(); apply(); editor.draw();
  };
}

async function main() {
  const progress = $('progress'), status = $('status');
  const [captions] = await Promise.all([
    fetch('assets/captions.json').then(r => r.json()), sound.load(audio), document.fonts.load('900 100px Cairo', 'مرحبا'),
  ]);
  cues = captions;
  let done = 0;
  const loaded = [];
  for (let n = 1; n <= 12; n += 3) {
    await Promise.all([n, n + 1, n + 2].map(async m => {
      loaded[m - 1] = await loadShot(m);
      progress.value = ++done / 14;
      status.textContent = `Loading scenes… ${done} / 12`;
    }));
  }
  shots.push(...loaded);
  await Promise.all(pending);
  status.textContent = 'Preparing shaders…';
  const asked = new URLSearchParams(location.search).get('quality');
  if (QUALITY[asked]) $('quality').value = asked;
  setQuality($('quality').value);
  for (const s of shots) {                               // compile and upload now, not in the middle of playback
    renderShot(s, RANGES[s.n - 1][0] / FPS, targets[0]);
    progress.value = (12 + 2 * s.n / 12) / 14;
    await new Promise(requestAnimationFrame);
  }
  $('overlay').hidden = true;
  for (const id of ['play', 'seek', 'quality', 'fps', 'download']) $(id).disabled = false;
  $('play').onclick = () => halt ? stop() : play();
  $('seek').oninput = e => seek(+e.target.value);
  $('quality').onchange = e => { setQuality(e.target.value); dirty = true; };
  $('full').onclick = () => $('stage').requestFullscreen?.();
  addEventListener('keydown', e => { if (e.code === 'Space' && !/INPUT|SELECT|BUTTON/.test(e.target.tagName)) { e.preventDefault(); halt ? stop() : play(); } });
  $('download').onclick = async () => {
    stop();
    exporting = true;
    const before = $('quality').value;
    for (const id of ['play', 'seek', 'quality', 'fps', 'download']) $(id).disabled = true;
    setQuality('ultra');
    try {
      await exportVideo({ canvas, audioBuffer: await sound.render(), renderFrame, fps: +$('fps').value, duration: DURATION,
        onProgress: p => { $('download').textContent = `Rendering ${Math.round(p * 100)}%`; } });
      $('download').textContent = 'Download video';
    } catch (err) {
      console.error(err);
      $('download').textContent = 'Export failed';
      alert('Video export failed: ' + err.message);
    }
    setQuality(before);
    for (const id of ['play', 'seek', 'quality', 'fps', 'download']) $(id).disabled = false;
    exporting = false; dirty = true;
  };
  setupSettings();
  editor.init({ ctx: audio, time: now, seek, changed: resound, shots: RANGES.map(r => r[0] / FPS) });
  $('panel').inert = false;
  window.player = { sound, renderFrame, seek, shots, renderer };
  tick();
}

main().catch(err => { console.error(err); $('status').textContent = 'Could not load: ' + err.message; });
