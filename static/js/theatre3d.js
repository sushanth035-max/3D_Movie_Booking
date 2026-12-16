import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

// 70mm Silver Curved Screen center in glTF Y-up space (X=0, Y=5.68m, Z=-2.0m)
const SCREEN_CENTER = new THREE.Vector3(0, 5.68, -2.0);

function parseSeatMeshName(name) {
  const m = /^Seat_([A-Z])(\d{2})$/.exec(name);
  if (!m) return null;
  const row = m[1];
  const rowIndex = row.charCodeAt(0) - 65;
  const col = parseInt(m[2], 10);
  return {
    row,
    rowIndex,
    col,
    shortCode: `${row}${m[2]}`,
    key: `${row}(${rowIndex},${col})`,
  };
}

function keyToShortCode(seatKey) {
  const m = /^([A-Z])\(\d+,(\d+)\)$/.exec(seatKey);
  if (!m) return null;
  return `${m[1]}${m[2].padStart(2, "0")}`;
}

function getTierForRowIndex(rowIndex) {
  if (rowIndex <= 4) return "Second Class";
  if (rowIndex <= 18) return "First Class";
  return "Balcony";
}

document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("theatre-canvas-wrap");
  if (!container) return;

  const loaderEl = document.getElementById("canvas-loader");
  const hudEl = document.getElementById("hud-seat-label");
  const ceilingToggle = document.getElementById("toggle-ceiling");

  const mode = container.dataset.mode || "explore";
  const modelUrl = container.dataset.modelUrl || "/models/cinema.glb";

  // Renderer
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  container.appendChild(renderer.domElement);

  // Scene & Camera
  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#070506");
  scene.fog = new THREE.FogExp2("#0b0809", 0.011);

  const camera = new THREE.PerspectiveCamera(
    54,
    container.clientWidth / container.clientHeight,
    0.1,
    150
  );
  // Wide interior view from back of balcony looking toward 70mm screen
  camera.position.set(0, 10.6, -34.4);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.target.set(0, 4.4, -6.0);
  controls.minDistance = 1.0;
  controls.maxDistance = 36;
  controls.minPolarAngle = 0.15;
  controls.maxPolarAngle = Math.PI * 0.58;
  controls.panSpeed = 0.65;

  // Dramatic Pre-Show Indian Cinema Lighting
  // Soft indirect ceiling cove & warm-dark ground bounce
  const hemi = new THREE.HemisphereLight(0xfde68a, 0x1a0e0d, 0.72);
  scene.add(hemi);

  const amb = new THREE.AmbientLight(0xfff1e6, 0.35);
  scene.add(amb);

  // Cool silver screen spill balancing the warm hall lights
  const screenSpill = new THREE.PointLight("#bfdbfe", 42, 46, 1.45);
  screenSpill.position.set(0, 5.4, -5.0);
  scene.add(screenSpill);

  // Faint red accent light around proscenium arch
  const prosceniumRed = new THREE.PointLight("#dc2626", 14, 18, 1.8);
  prosceniumRed.position.set(0, 6.0, -2.5);
  scene.add(prosceniumRed);

  // Dim amber wall sconces along left & right walls
  for (const zPos of [-7.5, -15.5, -23.5, -31.5]) {
    for (const xPos of [10.8, -10.8]) {
      const sconce = new THREE.PointLight("#f59e0b", 9, 16, 1.85);
      sconce.position.set(xPos, 4.6, zPos);
      scene.add(sconce);
    }
  }

  // Soft under-balcony warm soffit light over First Class rear rows (R-S)
  for (const xPos of [-5.5, 5.5]) {
    const underBalcony = new THREE.PointLight("#fbbf24", 10, 14, 1.8);
    underBalcony.position.set(xPos, 5.1, -28.8);
    scene.add(underBalcony);
  }

  // Subtle projector light-beam haze from projection booth (0, 10.3, -35.2) to screen (0, 5.68, -2.0)
  const beamStart = new THREE.Vector3(0, 10.3, -35.1);
  const beamEnd = new THREE.Vector3(0, 5.68, -2.0);
  const beamLen = beamStart.distanceTo(beamEnd);
  const beamGeo = new THREE.CylinderGeometry(0.45, 9.6, beamLen, 28, 1, true);
  beamGeo.translate(0, -beamLen / 2, 0);
  beamGeo.rotateX(Math.PI / 2);
  const beamMat = new THREE.MeshBasicMaterial({
    color: "#dbeafe",
    transparent: true,
    opacity: 0.032,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
  const beamMesh = new THREE.Mesh(beamGeo, beamMat);
  beamMesh.position.copy(beamStart);
  beamMesh.lookAt(beamEnd);
  scene.add(beamMesh);

  // Realistic Indian Cinema Upholstery Materials per Class + Booking State
  const mats = {
    "Second Class": new THREE.MeshStandardMaterial({ color: "#3b4c6b", roughness: 0.82, metalness: 0.04 }),
    "First Class": new THREE.MeshStandardMaterial({ color: "#7f1d1d", roughness: 0.80, metalness: 0.04 }),
    Balcony: new THREE.MeshStandardMaterial({ color: "#9a3412", roughness: 0.74, metalness: 0.08 }),
    Selected: new THREE.MeshStandardMaterial({
      color: "#10b981",
      emissive: "#059669",
      emissiveIntensity: 0.6,
      roughness: 0.45,
    }),
    Preview: new THREE.MeshStandardMaterial({
      color: "#38bdf8",
      emissive: "#0284c7",
      emissiveIntensity: 0.55,
      roughness: 0.4,
    }),
    Booked: new THREE.MeshStandardMaterial({ color: "#1c1917", roughness: 0.9, metalness: 0.02 }),
    Hover: new THREE.MeshStandardMaterial({
      color: "#fbbf24",
      emissive: "#d97706",
      emissiveIntensity: 0.45,
      roughness: 0.4,
    }),
  };

  // State maps
  const seatMeshes = [];
  const seatByShort = new Map();
  const povNodeByShort = new Map();
  let ceilingMesh = null;

  let selectedSet = new Set();
  let bookedSet = new Set((window.BOOKING_CONFIG && window.BOOKING_CONFIG.bookedSeats) || []);
  let previewKey = null;
  let hoveredShort = null;

  function applySeatMaterial(mesh) {
    const meta = mesh.userData.seatMeta;
    if (!meta) return;
    if (bookedSet.has(meta.key)) {
      mesh.material = mats.Booked;
    } else if (selectedSet.has(meta.key)) {
      mesh.material = mats.Selected;
    } else if (previewKey === meta.key) {
      mesh.material = mats.Preview;
    } else if (hoveredShort === meta.shortCode) {
      mesh.material = mats.Hover;
    } else {
      mesh.material = mats[meta.tier];
    }
  }

  function refreshAllSeats() {
    for (const mesh of seatMeshes) {
      applySeatMaterial(mesh);
    }
  }

  // Smooth Camera Lerp & Interior Boundary Clamping
  let animTargetPos = null;
  let animTargetLook = null;
  let allowCutawayBounds = false;

  const INNER_MIN = new THREE.Vector3(-11.1, 1.1, -34.6);
  const INNER_MAX = new THREE.Vector3(11.1, 11.1, -2.5);
  const TARGET_MIN = new THREE.Vector3(-9.5, 1.2, -33.5);
  const TARGET_MAX = new THREE.Vector3(9.5, 9.5, -2.5);
  const CUTAWAY_MIN = new THREE.Vector3(-17.5, 2.0, -35.5);
  const CUTAWAY_MAX = new THREE.Vector3(17.5, 35.5, -1.5);

  function flyTo(pos, look) {
    animTargetPos = pos.clone();
    animTargetLook = look.clone();
  }

  function setCeilingVisible(visible) {
    if (ceilingMesh) ceilingMesh.visible = visible;
    if (ceilingToggle) ceilingToggle.checked = visible;
    beamMesh.visible = visible;
  }

  const PRESETS = {
    overview: { pos: new THREE.Vector3(0, 10.6, -34.4), look: new THREE.Vector3(0, 4.4, -6.0), ceiling: true, cutaway: false },
    front: { pos: new THREE.Vector3(0, 3.2, -5.2), look: new THREE.Vector3(0, 5.6, -29.0), ceiling: true, cutaway: false },
    topdown: { pos: new THREE.Vector3(0, 34.5, -20.5), look: new THREE.Vector3(0, 1.5, -20.5), ceiling: false, cutaway: true },
    isometric: { pos: new THREE.Vector3(16.0, 19.0, -26.5), look: new THREE.Vector3(0, 3.5, -18.5), ceiling: false, cutaway: true },
  };

  function jumpToSeatPov(seatKeyOrShort) {
    const shortCode = keyToShortCode(seatKeyOrShort) || seatKeyOrShort;
    const node = povNodeByShort.get(shortCode);
    const seatMesh = seatByShort.get(shortCode);
    if (!node && !seatMesh) return false;

    const pos = new THREE.Vector3();
    if (node) {
      node.getWorldPosition(pos);
    } else {
      seatMesh.getWorldPosition(pos);
      pos.y += 1.24;
    }

    allowCutawayBounds = false;
    setCeilingVisible(true);
    flyTo(pos, SCREEN_CENTER);
    if (hudEl && seatMesh) {
      const m = seatMesh.userData.seatMeta;
      hudEl.textContent = `Seat POV: ${m.key} • ${m.tier}`;
    }
    return true;
  }

  // Load cinema.glb
  const gltfLoader = new GLTFLoader();
  gltfLoader.load(
    modelUrl,
    (gltf) => {
      const root = gltf.scene;
      scene.add(root);

      root.traverse((obj) => {
        if (obj.name === "Ceiling") {
          ceilingMesh = obj;
          setCeilingVisible(true);
        }

        if (obj.name === "Curved_Screen" && obj.isMesh) {
          // Pure 70mm silver reflective screen surface with subtle cool pre-show glow (no text/poster overlays)
          obj.material = new THREE.MeshStandardMaterial({
            color: new THREE.Color("#cfd8e3"),
            emissive: new THREE.Color("#93c5fd"),
            emissiveIntensity: 0.16,
            roughness: 0.34,
            metalness: 0.28,
            side: THREE.DoubleSide,
          });
        }

        const seatMeta = parseSeatMeshName(obj.name);
        if (seatMeta && obj.isMesh) {
          seatMeta.tier = getTierForRowIndex(seatMeta.rowIndex);
          obj.userData.seatMeta = seatMeta;
          seatMeshes.push(obj);
          seatByShort.set(seatMeta.shortCode, obj);
        }

        const nodeMatch = /^Node_([A-Z]\d{2})$/.exec(obj.name);
        if (nodeMatch) {
          povNodeByShort.set(nodeMatch[1], obj);
        }
      });

      refreshAllSeats();
      if (loaderEl) loaderEl.classList.add("is-hidden");
    },
    undefined,
    (err) => {
      console.error("Failed to load cinema.glb:", err);
      if (loaderEl) {
        loaderEl.innerHTML = `<span style="color:#fecaca;">Could not load 3D model (${modelUrl}). Use 2D Seat Map.</span>`;
      }
    }
  );

  // Camera Preset Buttons
  const presetBtns = document.querySelectorAll("[data-cam-preset]");
  presetBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = PRESETS[btn.dataset.camPreset];
      if (!preset) return;
      if (window.TickSFX) window.TickSFX.play("camera");
      presetBtns.forEach((b) => b.classList.toggle("active", b === btn));
      allowCutawayBounds = Boolean(preset.cutaway);
      setCeilingVisible(preset.ceiling);
      flyTo(preset.pos, preset.look);
    });
  });

  if (ceilingToggle) {
    ceilingToggle.addEventListener("change", () => {
      if (window.TickSFX) window.TickSFX.play("tab");
      if (ceilingToggle.checked) allowCutawayBounds = false;
      if (ceilingMesh) ceilingMesh.visible = ceilingToggle.checked;
      beamMesh.visible = ceilingToggle.checked;
    });
  }

  // Explorer POV Dropdowns (theatre.html)
  const povRowSel = document.getElementById("pov-row");
  const povColSel = document.getElementById("pov-col");
  const jumpPovBtn = document.getElementById("btn-jump-pov");
  if (povRowSel && povColSel && jumpPovBtn) {
    for (let i = 0; i < 26; i++) {
      const letter = String.fromCharCode(65 + i);
      const opt = document.createElement("option");
      opt.value = letter;
      opt.textContent = `Row ${letter} (${i})`;
      if (letter === "M") opt.selected = true;
      povRowSel.appendChild(opt);
    }
    for (let c = 1; c <= 18; c++) {
      const opt = document.createElement("option");
      opt.value = String(c).padStart(2, "0");
      opt.textContent = `Seat ${c}`;
      if (c === 9) opt.selected = true;
      povColSel.appendChild(opt);
    }
    jumpPovBtn.addEventListener("click", () => {
      if (window.TickSFX) window.TickSFX.play("preview");
      const shortCode = `${povRowSel.value}${povColSel.value}`;
      jumpToSeatPov(shortCode);
    });
  }

  // Raycasting for hover & click
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let pointerDownPos = { x: 0, y: 0 };

  function updatePointer(ev) {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
  }

  renderer.domElement.addEventListener("pointerdown", (ev) => {
    pointerDownPos = { x: ev.clientX, y: ev.clientY };
    animTargetPos = null;
    animTargetLook = null;
  });

  renderer.domElement.addEventListener("pointermove", (ev) => {
    if (!seatMeshes.length) return;
    updatePointer(ev);
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(seatMeshes, false);
    const hitSeat = hits.length ? hits[0].object : null;
    const nextHover = hitSeat ? hitSeat.userData.seatMeta.shortCode : null;

    if (nextHover !== hoveredShort) {
      const prev = hoveredShort ? seatByShort.get(hoveredShort) : null;
      hoveredShort = nextHover;
      if (prev) applySeatMaterial(prev);
      if (hitSeat) applySeatMaterial(hitSeat);
    }

    renderer.domElement.style.cursor = hitSeat ? "pointer" : "grab";
    if (hudEl && hitSeat) {
      const m = hitSeat.userData.seatMeta;
      const status = bookedSet.has(m.key)
        ? "Booked"
        : selectedSet.has(m.key)
        ? "Selected"
        : "Available";
      hudEl.textContent = `${m.key} • ${m.tier} • ${status}`;
    }
  });

  renderer.domElement.addEventListener("pointerup", (ev) => {
    const dx = ev.clientX - pointerDownPos.x;
    const dy = ev.clientY - pointerDownPos.y;
    if (Math.hypot(dx, dy) > 6) return;

    updatePointer(ev);
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(seatMeshes, false);
    if (!hits.length) return;

    const meta = hits[0].object.userData.seatMeta;
    if (mode === "explore") {
      if (window.TickSFX) window.TickSFX.play("preview");
      selectedSet = new Set([meta.key]);
      refreshAllSeats();
      jumpToSeatPov(meta.shortCode);
    } else {
      window.dispatchEvent(
        new CustomEvent("cinema3d:seatclick", {
          detail: {
            seatKey: meta.key,
            shortCode: meta.shortCode,
          },
        })
      );
    }
  });

  // Resize handling & One-click Full Screen toggle
  function handleResize() {
    const w = container.clientWidth;
    const h = container.clientHeight;
    if (!w || !h) return;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }
  window.addEventListener("resize", handleResize);

  const fsBtn = document.getElementById("btn-fullscreen-3d");
  const fsRoot = document.getElementById("viewer-fullscreen-root") || container;
  if (fsBtn && fsRoot) {
    const updateFsUi = () => {
      const isFs = Boolean(document.fullscreenElement || document.webkitFullscreenElement);
      fsBtn.textContent = isFs ? "✕ Exit Full Screen" : "⛶ Full Screen";
      fsBtn.classList.toggle("active", isFs);
      setTimeout(handleResize, 60);
    };

    fsBtn.addEventListener("click", async () => {
      try {
        if (document.fullscreenElement || document.webkitFullscreenElement) {
          if (window.TickSFX) window.TickSFX.play("fullscreen_exit");
          if (document.exitFullscreen) await document.exitFullscreen();
          else if (document.webkitExitFullscreen) document.webkitExitFullscreen();
        } else {
          if (window.TickSFX) window.TickSFX.play("fullscreen");
          if (fsRoot.requestFullscreen) await fsRoot.requestFullscreen();
          else if (fsRoot.webkitRequestFullscreen) fsRoot.webkitRequestFullscreen();
        }
      } catch (err) {
        console.warn("Fullscreen toggle failed:", err);
      }
    });

    document.addEventListener("fullscreenchange", updateFsUi);
    document.addEventListener("webkitfullscreenchange", updateFsUi);
  }

  // Public API for seats.js
  window.Cinema3D = {
    syncSeats(nextSelectedSet, nextBookedSet, nextPreviewKey = null) {
      selectedSet = new Set(nextSelectedSet);
      if (nextBookedSet) bookedSet = new Set(nextBookedSet);
      previewKey = nextPreviewKey;
      refreshAllSeats();
    },
    jumpToSeatPov,
    resetOverview() {
      const preset = PRESETS.overview;
      allowCutawayBounds = false;
      setCeilingVisible(preset.ceiling);
      flyTo(preset.pos, preset.look);
    },
    resize: handleResize,
  };

  // Render Loop with real-time camera wind sound tracking
  const prevCamPos = camera.position.clone();
  const prevTargetPos = controls.target.clone();
  let smoothWind = 0;

  function animate() {
    requestAnimationFrame(animate);
    if (animTargetPos && animTargetLook) {
      camera.position.lerp(animTargetPos, 0.08);
      controls.target.lerp(animTargetLook, 0.08);
      if (
        camera.position.distanceTo(animTargetPos) < 0.05 &&
        controls.target.distanceTo(animTargetLook) < 0.05
      ) {
        animTargetPos = null;
        animTargetLook = null;
      }
    }
    controls.update();

    // Keep drag, pan, and zoom strictly inside theater bounds
    controls.target.clamp(TARGET_MIN, TARGET_MAX);
    if (!allowCutawayBounds || (ceilingMesh && ceilingMesh.visible)) {
      camera.position.clamp(INNER_MIN, INNER_MAX);
    } else {
      camera.position.clamp(CUTAWAY_MIN, CUTAWAY_MAX);
    }

    // Drive procedural wind rushing sound from camera + orbit velocity
    const camMove = camera.position.distanceTo(prevCamPos);
    const tgtMove = controls.target.distanceTo(prevTargetPos);
    prevCamPos.copy(camera.position);
    prevTargetPos.copy(controls.target);

    const rawSpeed = Math.min(1, (camMove + tgtMove * 0.65) / 0.55);
    smoothWind += (rawSpeed - smoothWind) * 0.18;
    if (window.TickSFX && window.TickSFX.setWindIntensity) {
      window.TickSFX.setWindIntensity(smoothWind < 0.015 ? 0 : smoothWind);
    }

    renderer.render(scene, camera);
  }
  animate();
});
