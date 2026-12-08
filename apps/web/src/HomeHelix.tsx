import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

export function HomeRnaHairpin() {
  const hostRef = useRef<HTMLDivElement>(null);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
    } catch {
      setFallback(true);
      return;
    }

    setFallback(false);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.96;
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 50);
    camera.position.set(0, 0.12, 9.8);
    scene.add(new THREE.HemisphereLight(0xf9f7ff, 0x676680, 1.3));
    const keyLight = new THREE.DirectionalLight(0xfffbff, 1.75);
    keyLight.position.set(-3.8, 4.5, 6);
    scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight(0xbac9ec, 1.05);
    fillLight.position.set(4, 0.5, -4);
    scene.add(fillLight);
    const rimLight = new THREE.DirectionalLight(0xe4b7cf, 0.42);
    rimLight.position.set(-2.5, -2, -3.5);
    scene.add(rimLight);

    const fold = new THREE.Group();
    fold.rotation.x = 0.18;
    fold.rotation.y = 0.28;
    fold.rotation.z = -0.055;
    // Give the hairpin room around its loop while keeping a readable hero silhouette.
    fold.scale.set(1.2, 0.82, 1);
    fold.position.y = -0.08;
    scene.add(fold);

    const left: THREE.Vector3[] = [];
    const right: THREE.Vector3[] = [];
    for (let index = 0; index < 5; index += 1) {
      const angle = index * 0.66;
      const bulge = index === 2 ? -0.28 : 0;
      left.push(new THREE.Vector3(-0.92 + bulge + Math.sin(angle) * 0.08, -2.35 + index * 1.16, Math.cos(angle) * 0.22));
      right.push(new THREE.Vector3(0.92 - Math.sin(angle) * 0.08, -2.35 + index * 1.16, -Math.cos(angle) * 0.22));
    }
    const loop = [
      new THREE.Vector3(-0.72, 2.66, 0.18),
      new THREE.Vector3(-0.27, 3.12, 0.34),
      new THREE.Vector3(0.27, 3.12, 0.32),
      new THREE.Vector3(0.72, 2.66, 0.14),
    ];
    const backbonePoints = [...left, ...loop, ...right.slice().reverse()];
    const backbone = new THREE.CatmullRomCurve3(backbonePoints, false, 'centripetal');
    const backboneGeometry = new THREE.TubeGeometry(backbone, 420, 0.105, 18, false);
    const position = backboneGeometry.getAttribute('position');
    const colors = new Float32Array(position.count * 3);
    const lavender = new THREE.Color('#7968c5');
    const rose = new THREE.Color('#d194ae');
    const slateBlue = new THREE.Color('#6686b5');
    const ringSize = 19;
    for (let vertex = 0; vertex < position.count; vertex += 1) {
      const progress = Math.floor(vertex / ringSize) / 420;
      const color = progress < 0.34
        ? lavender.clone().lerp(rose, Math.max(0, (progress - 0.27) / 0.07))
        : progress < 0.68
          ? rose.clone().lerp(slateBlue, Math.max(0, (progress - 0.58) / 0.10))
          : slateBlue.clone().lerp(lavender, Math.max(0, (progress - 0.91) / 0.09));
      color.toArray(colors, vertex * 3);
    }
    backboneGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    const backboneMaterial = new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.27, metalness: 0.06, clearcoat: 0.32, clearcoatRoughness: 0.38 });
    fold.add(new THREE.Mesh(backboneGeometry, backboneMaterial));

    const rungMaterials = [
      new THREE.MeshPhysicalMaterial({ color: '#b8a8e0', roughness: 0.34, metalness: 0.04, clearcoat: 0.24 }),
      new THREE.MeshPhysicalMaterial({ color: '#d5a0b1', roughness: 0.36, metalness: 0.03, clearcoat: 0.2 }),
    ];
    const rungGeometries: THREE.BufferGeometry[] = [];
    for (const index of [0, 1, 3, 4]) {
      const start = left[index];
      const end = right[index];
      const middle = start.clone().add(end).multiplyScalar(0.5);
      middle.y += index % 2 === 0 ? 0.055 : -0.04;
      middle.z += 0.24;
      const bridge = new THREE.CatmullRomCurve3([start, middle, end]);
      const geometry = new THREE.TubeGeometry(bridge, 20, 0.032, 8, false);
      rungGeometries.push(geometry);
      fold.add(new THREE.Mesh(geometry, rungMaterials[index % 2]));
    }

    const bulgePoints = [left[2], new THREE.Vector3(-1.47, 0.18, 0.36), new THREE.Vector3(-1.54, -0.12, 0.3)];
    const bulge = new THREE.CatmullRomCurve3(bulgePoints);
    const bulgeGeometry = new THREE.TubeGeometry(bulge, 26, 0.045, 10, false);
    const bulgeMaterial = new THREE.MeshPhysicalMaterial({ color: '#d18fa7', roughness: 0.32, metalness: 0.04, clearcoat: 0.24 });
    fold.add(new THREE.Mesh(bulgeGeometry, bulgeMaterial));

    const resize = () => {
      const width = Math.max(1, host.clientWidth);
      const height = Math.max(1, host.clientHeight);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.position.z = width < 520 ? 11.4 : 9.8;
      camera.updateProjectionMatrix();
    };
    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(host);
    resize();

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let visible = true;
    let dragging = false;
    let lastFrame = 0;
    let lastPointerX = 0;
    let lastPointerY = 0;
    let pointerId: number | null = null;
    const visibilityObserver = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
    visibilityObserver.observe(host);
    const onPointerDown = (event: PointerEvent) => {
      if (event.pointerType === 'mouse' && event.button !== 0) return;
      dragging = true;
      pointerId = event.pointerId;
      lastPointerX = event.clientX;
      lastPointerY = event.clientY;
      host.setPointerCapture(event.pointerId);
      host.classList.add('is-dragging');
    };
    const onPointerMove = (event: PointerEvent) => {
      if (!dragging || pointerId !== event.pointerId) return;
      fold.rotation.y += (event.clientX - lastPointerX) * 0.008;
      fold.rotation.x = THREE.MathUtils.clamp(fold.rotation.x + (event.clientY - lastPointerY) * 0.006, -0.9, 0.9);
      lastPointerX = event.clientX;
      lastPointerY = event.clientY;
    };
    const onPointerUp = (event: PointerEvent) => {
      if (pointerId !== event.pointerId) return;
      dragging = false;
      pointerId = null;
      host.classList.remove('is-dragging');
    };
    const reset = () => { fold.rotation.set(0.18, 0.28, -0.055); };
    host.addEventListener('pointerdown', onPointerDown);
    host.addEventListener('pointermove', onPointerMove);
    host.addEventListener('pointerup', onPointerUp);
    host.addEventListener('pointercancel', onPointerUp);
    host.addEventListener('lostpointercapture', onPointerUp);
    host.addEventListener('dblclick', reset);

    renderer.setAnimationLoop((time) => {
      if (!visible || time - lastFrame < 32) return;
      const delta = lastFrame ? Math.min((time - lastFrame) / 1000, 0.06) : 0;
      lastFrame = time;
      if (!dragging && !reducedMotion.matches) fold.rotation.y += delta * 0.09;
      renderer.render(scene, camera);
    });

    return () => {
      renderer.setAnimationLoop(null);
      resizeObserver.disconnect();
      visibilityObserver.disconnect();
      host.removeEventListener('pointerdown', onPointerDown);
      host.removeEventListener('pointermove', onPointerMove);
      host.removeEventListener('pointerup', onPointerUp);
      host.removeEventListener('pointercancel', onPointerUp);
      host.removeEventListener('lostpointercapture', onPointerUp);
      host.removeEventListener('dblclick', reset);
      backboneGeometry.dispose();
      rungGeometries.forEach((geometry) => geometry.dispose());
      rungMaterials.forEach((material) => material.dispose());
      backboneMaterial.dispose();
      bulgeGeometry.dispose();
      bulgeMaterial.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);

  return <div ref={hostRef} className={`home-helix home-rna-hairpin${fallback ? ' home-helix-fallback' : ''}`} role="img" aria-label="RNA 发卡结构的三维示意，不对应实验结构；可拖动旋转">
    {fallback && <svg viewBox="0 0 380 410" aria-hidden="true">
      <defs><linearGradient id="hairpin-backbone" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#8877cf"/><stop offset=".5" stopColor="#c08b9d"/><stop offset="1" stopColor="#7189b2"/></linearGradient></defs>
      <path d="M126 356 C116 313 124 277 126 245 C128 213 125 188 139 163 C152 139 177 143 188 120 C203 87 169 62 146 77 C117 95 139 140 176 146 C220 153 243 120 250 91 C257 65 292 75 282 108 C271 139 244 159 246 190 C248 225 250 276 254 310 C256 332 257 347 253 362" fill="none" stroke="url(#hairpin-backbone)" strokeWidth="15" strokeLinecap="round"/>
      <path d="M133 220 Q184 207 240 220 M130 250 Q184 238 244 250 M128 280 Q184 270 248 280 M127 310 Q184 302 252 310" fill="none" stroke="#b4a8d5" strokeWidth="4" strokeLinecap="round" opacity=".82"/>
      <path d="M125 245 Q105 234 101 216" fill="none" stroke="#c08b9d" strokeWidth="6" strokeLinecap="round"/>
    </svg>}
  </div>;
}
