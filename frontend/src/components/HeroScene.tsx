import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

/**
 * Chrome "lens" and starfield for the hero.
 *
 * Everything is generated at runtime (no textures, no external assets), the
 * render loop pauses off-screen, the device pixel ratio is capped and every
 * GL resource is disposed on unmount so hot reload / StrictMode remounts
 * cannot leak a context.
 */
function hasWebGL2(): boolean {
  try {
    const probe = document.createElement("canvas");
    return Boolean(probe.getContext("webgl2"));
  } catch {
    return false;
  }
}

export default function HeroScene() {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [supported] = useState(hasWebGL2);

  useEffect(() => {
    const host = hostRef.current;
    if (!host || !supported) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
      if (!renderer.getContext()) throw new Error("WebGL is unavailable");
    } catch {
      host.classList.add("hero-fallback");
      return;
    }

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const disposables: { dispose: () => void }[] = [];
    const track = <T extends { dispose: () => void }>(resource: T): T => {
      disposables.push(resource);
      return resource;
    };

    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;

    const canvas = renderer.domElement;
    canvas.style.display = "block";
    canvas.style.width = "100%";
    canvas.style.height = "100%";
    host.appendChild(canvas);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 80);
    camera.position.set(0, 0, 7);

    /* ------------------------------------------------------- environment */
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envCanvas = document.createElement("canvas");
    envCanvas.width = 1024;
    envCanvas.height = 512;
    const envCtx = envCanvas.getContext("2d");
    if (envCtx) {
      const base = envCtx.createLinearGradient(0, 0, 0, 512);
      base.addColorStop(0, "#020308");
      base.addColorStop(0.46, "#0a1122");
      base.addColorStop(0.56, "#050810");
      base.addColorStop(1, "#010205");
      envCtx.fillStyle = base;
      envCtx.fillRect(0, 0, 1024, 512);

      // Softboxes: the bright bands become the chrome highlights.
      const softbox = (x: number, y: number, w: number, h: number, color: string) => {
        const gradient = envCtx.createRadialGradient(x, y, 0, x, y, Math.max(w, h) / 2);
        gradient.addColorStop(0, color);
        gradient.addColorStop(1, "rgba(0,0,0,0)");
        envCtx.fillStyle = gradient;
        envCtx.save();
        envCtx.translate(x, y);
        envCtx.scale(w / Math.max(w, h), h / Math.max(w, h));
        envCtx.beginPath();
        envCtx.arc(0, 0, Math.max(w, h) / 2, 0, Math.PI * 2);
        envCtx.fill();
        envCtx.restore();
      };

      softbox(196, 132, 300, 220, "rgba(226,240,255,0.98)");
      softbox(812, 176, 340, 260, "rgba(104,148,255,0.72)");
      softbox(520, 420, 300, 150, "rgba(210,230,255,0.34)");
      softbox(92, 360, 210, 200, "rgba(64,104,190,0.55)");

      // Crisp vertical strip: a hard reflection that sells the metal.
      const strip = envCtx.createLinearGradient(596, 0, 664, 0);
      strip.addColorStop(0, "rgba(255,255,255,0)");
      strip.addColorStop(0.5, "rgba(244,250,255,0.95)");
      strip.addColorStop(1, "rgba(255,255,255,0)");
      envCtx.fillStyle = strip;
      envCtx.fillRect(596, 58, 68, 300);

      const warmStrip = envCtx.createLinearGradient(388, 0, 428, 0);
      warmStrip.addColorStop(0, "rgba(120,170,255,0)");
      warmStrip.addColorStop(0.5, "rgba(150,196,255,0.75)");
      warmStrip.addColorStop(1, "rgba(120,170,255,0)");
      envCtx.fillStyle = warmStrip;
      envCtx.fillRect(388, 120, 40, 250);
    }

    const envTexture = track(new THREE.CanvasTexture(envCanvas));
    envTexture.mapping = THREE.EquirectangularReflectionMapping;
    envTexture.colorSpace = THREE.SRGBColorSpace;
    const envTarget = track(pmrem.fromEquirectangular(envTexture));
    pmrem.dispose();
    scene.environment = envTarget.texture;

    /* ---------------------------------------------------------- the lens */
    const group = new THREE.Group();
    group.position.y = 0.06;
    scene.add(group);

    const ringGeometry = track(new THREE.TorusGeometry(1.02, 0.3, 96, 220));
    const ringMaterial = track(
      new THREE.MeshPhysicalMaterial({
        color: 0xd7e2f2,
        metalness: 1,
        roughness: 0.14,
        envMapIntensity: 1.85,
        clearcoat: 1,
        clearcoatRoughness: 0.08,
      }),
    );
    const ring = new THREE.Mesh(ringGeometry, ringMaterial);
    ring.scale.set(1, 1.42, 1);
    group.add(ring);

    // A hairline of light along the inner edge gives the form an edge.
    const edgeGeometry = track(new THREE.TorusGeometry(1.025, 0.006, 8, 220));
    const edgeMaterial = track(
      new THREE.MeshBasicMaterial({
        color: 0x9cccff,
        transparent: true,
        opacity: 0.75,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    const edge = new THREE.Mesh(edgeGeometry, edgeMaterial);
    edge.scale.set(1, 1.42, 1);
    edge.position.z = 0.02;
    group.add(edge);

    /* ------------------------------------------------------- inner depth */
    const discCanvas = document.createElement("canvas");
    discCanvas.width = 512;
    discCanvas.height = 512;
    const discCtx = discCanvas.getContext("2d");
    if (discCtx) {
      const disc = discCtx.createRadialGradient(256, 256, 0, 256, 256, 256);
      disc.addColorStop(0, "rgba(8,12,24,0.94)");
      disc.addColorStop(0.52, "rgba(6,9,18,0.9)");
      disc.addColorStop(0.78, "rgba(5,7,14,0.55)");
      disc.addColorStop(1, "rgba(5,7,14,0)");
      discCtx.fillStyle = disc;
      discCtx.fillRect(0, 0, 512, 512);
    }
    const discTexture = track(new THREE.CanvasTexture(discCanvas));
    discTexture.colorSpace = THREE.SRGBColorSpace;
    const discGeometry = track(new THREE.CircleGeometry(1.05, 96));
    const discMaterial = track(
      new THREE.MeshBasicMaterial({
        map: discTexture,
        transparent: true,
        depthWrite: false,
        opacity: 0.95,
      }),
    );
    const discMesh = new THREE.Mesh(discGeometry, discMaterial);
    discMesh.scale.set(1.02, 1.45, 1);
    discMesh.position.set(0, 0.12, -0.9);
    scene.add(discMesh);

    /* ------------------------------------------------------------- glint */
    const glintCanvas = document.createElement("canvas");
    glintCanvas.width = 256;
    glintCanvas.height = 256;
    const glintCtx = glintCanvas.getContext("2d");
    if (glintCtx) {
      const core = glintCtx.createRadialGradient(128, 128, 0, 128, 128, 126);
      core.addColorStop(0, "rgba(255,255,255,1)");
      core.addColorStop(0.08, "rgba(232,246,255,0.95)");
      core.addColorStop(0.32, "rgba(160,205,255,0.28)");
      core.addColorStop(1, "rgba(120,170,255,0)");
      glintCtx.fillStyle = core;
      glintCtx.fillRect(0, 0, 256, 256);

      const horizontal = glintCtx.createLinearGradient(0, 128, 256, 128);
      horizontal.addColorStop(0, "rgba(160,210,255,0)");
      horizontal.addColorStop(0.5, "rgba(255,255,255,0.9)");
      horizontal.addColorStop(1, "rgba(160,210,255,0)");
      glintCtx.strokeStyle = horizontal;
      glintCtx.lineWidth = 2;
      glintCtx.beginPath();
      glintCtx.moveTo(8, 128);
      glintCtx.lineTo(248, 128);
      glintCtx.stroke();

      const vertical = glintCtx.createLinearGradient(128, 0, 128, 256);
      vertical.addColorStop(0, "rgba(160,210,255,0)");
      vertical.addColorStop(0.5, "rgba(255,255,255,0.8)");
      vertical.addColorStop(1, "rgba(160,210,255,0)");
      glintCtx.strokeStyle = vertical;
      glintCtx.lineWidth = 1.6;
      glintCtx.beginPath();
      glintCtx.moveTo(128, 18);
      glintCtx.lineTo(128, 238);
      glintCtx.stroke();
    }
    const glintTexture = track(new THREE.CanvasTexture(glintCanvas));
    glintTexture.colorSpace = THREE.SRGBColorSpace;
    const glintMaterial = track(
      new THREE.SpriteMaterial({
        map: glintTexture,
        color: 0xe6f4ff,
        transparent: true,
        opacity: 0.9,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    );
    const glint = new THREE.Sprite(glintMaterial);
    glint.position.set(0.78, 1.22, 0.35);
    glint.scale.setScalar(1.15);
    group.add(glint);

    /* ------------------------------------------------------------ lights */
    scene.add(new THREE.AmbientLight(0x2a3b60, 1.1));
    const keyLight = new THREE.PointLight(0xbfd8ff, 22, 24, 2);
    keyLight.position.set(3.4, 3.2, 4.2);
    scene.add(keyLight);
    const rimLight = new THREE.PointLight(0x4f7cff, 16, 22, 2);
    rimLight.position.set(-4, -2.5, 2);
    scene.add(rimLight);

    /* -------------------------------------------------------- starfield */
    const starTexture = (() => {
      const size = 128;
      const c = document.createElement("canvas");
      c.width = c.height = size;
      const ctx = c.getContext("2d");
      if (ctx) {
        const gradient = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
        gradient.addColorStop(0, "rgba(255,255,255,1)");
        gradient.addColorStop(0.22, "rgba(220,238,255,0.65)");
        gradient.addColorStop(0.55, "rgba(150,195,255,0.16)");
        gradient.addColorStop(1, "rgba(120,170,255,0)");
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, size, size);
      }
      const texture = track(new THREE.CanvasTexture(c));
      texture.colorSpace = THREE.SRGBColorSpace;
      return texture;
    })();

    const stars = new THREE.Group();
    scene.add(stars);

    const starLayers: { size: number; count: number; opacity: number; color: number; spread: number }[] = [
      { size: 0.08, count: 620, opacity: 0.55, color: 0xdfe9ff, spread: 17 },
      { size: 0.17, count: 210, opacity: 0.5, color: 0xa9c8ff, spread: 14 },
      { size: 0.36, count: 64, opacity: 0.4, color: 0xc9e4ff, spread: 10 },
    ];

    for (const layer of starLayers) {
      const positions = new Float32Array(layer.count * 3);
      for (let i = 0; i < layer.count; i += 1) {
        positions[i * 3] = (Math.random() - 0.5) * layer.spread * 2;
        positions[i * 3 + 1] = (Math.random() - 0.5) * layer.spread * 1.3;
        positions[i * 3 + 2] = -2 - Math.random() * 22;
      }
      const geometry = track(new THREE.BufferGeometry());
      geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      const material = track(
        new THREE.PointsMaterial({
          size: layer.size,
          map: starTexture,
          color: layer.color,
          transparent: true,
          opacity: layer.opacity,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          sizeAttenuation: true,
        }),
      );
      stars.add(new THREE.Points(geometry, material));
    }

    /* --------------------------------------------------------- interaction */
    const pointer = new THREE.Vector2(0, 0);
    const target = new THREE.Vector2(0, 0);
    let spin = 0;
    let inView = true;

    const onPointerMove = (event: PointerEvent) => {
      target.x = (event.clientX / window.innerWidth) * 2 - 1;
      target.y = (event.clientY / window.innerHeight) * 2 - 1;
    };

    const resize = () => {
      const width = host.clientWidth;
      const height = host.clientHeight;
      if (!width || !height) return;
      const dpr = Math.min(window.devicePixelRatio || 1, width < 768 ? 1.6 : 1.85);
      renderer.setPixelRatio(dpr);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      const baseScale = width / height < 0.85 ? 0.82 : width < 640 ? 0.98 : 1.16;
      group.scale.setScalar(baseScale);
      if (reducedMotion) renderer.render(scene, camera);
    };

    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(host);
    resize();

    const intersectionObserver = new IntersectionObserver(
      (entries) => {
        inView = entries.some((entry) => entry.isIntersecting);
      },
      { rootMargin: "120px" },
    );
    intersectionObserver.observe(host);

    window.addEventListener("pointermove", onPointerMove, { passive: true });

    let frame = 0;
    const clock = new THREE.Clock();

    const onContextLost = (event: Event) => {
      event.preventDefault();
      cancelAnimationFrame(frame);
      canvas.style.display = "none";
      host.classList.add("hero-fallback");
    };
    canvas.addEventListener("webglcontextlost", onContextLost);

    const renderFrame = () => {
      frame = requestAnimationFrame(renderFrame);
      if (document.hidden) return;

      const delta = Math.min(clock.getDelta(), 0.05);
      const elapsed = clock.elapsedTime;

      const ease = Math.min(1, delta * 3.2);
      pointer.x += (target.x - pointer.x) * ease;
      pointer.y += (target.y - pointer.y) * ease;

      if (!reducedMotion) {
        spin += delta * 0.24;
        group.rotation.y = spin + pointer.x * 0.22;
        group.rotation.x = -0.06 + pointer.y * 0.12;
        stars.rotation.y = elapsed * 0.01;
        stars.rotation.x = Math.sin(elapsed * 0.06) * 0.02;
        stars.position.x = pointer.x * -0.45;
        stars.position.y = pointer.y * 0.3;
        glint.scale.setScalar(1.15 + Math.sin(elapsed * 0.9) * 0.05);
        glintMaterial.opacity = 0.82 + Math.sin(elapsed * 1.4) * 0.08;
        camera.position.x = pointer.x * 0.34;
        camera.position.y = -pointer.y * 0.22;
        camera.lookAt(0, 0.05, 0);
      }

      if (inView) renderer.render(scene, camera);
    };

    renderFrame();

    return () => {
      cancelAnimationFrame(frame);
      canvas.removeEventListener("webglcontextlost", onContextLost);
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      window.removeEventListener("pointermove", onPointerMove);
      scene.environment = null;
      scene.clear();
      for (const resource of disposables) resource.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      if (canvas.parentNode === host) host.removeChild(canvas);
    };
  }, [supported]);

  return (
    <div ref={hostRef} aria-hidden="true" className="pointer-events-none absolute inset-0">
      {!supported && <div className="hero-fallback absolute inset-0" />}
    </div>
  );
}
