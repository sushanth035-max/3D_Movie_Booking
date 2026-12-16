// TICK 3D Sound Effects Engine (Web Audio API — zero external assets)
(function () {
  const STORAGE_KEY = "tick_sfx_enabled";
  let audioCtx = null;
  let enabled = localStorage.getItem(STORAGE_KEY) !== "false";
  let userInteracted = false;
  let windNodes = null;

  const markInteracted = () => {
    userInteracted = true;
  };
  window.addEventListener("pointerdown", markInteracted, { passive: true });
  window.addEventListener("keydown", markInteracted, { passive: true });
  window.addEventListener("wheel", markInteracted, { passive: true });

  function ensureCtx() {
    if (!enabled) return null;
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
    return audioCtx;
  }

  function ensureWindNodes() {
    if (!enabled || !userInteracted) return null;
    const ctx = ensureCtx();
    if (!ctx) return null;
    if (windNodes) return windNodes;

    // 2-second seamless looping soft pink/brown noise buffer for natural cinema air rush
    const sampleRate = ctx.sampleRate;
    const length = sampleRate * 2;
    const buffer = ctx.createBuffer(1, length, sampleRate);
    const data = buffer.getChannelData(0);
    let lastOut = 0;
    for (let i = 0; i < length; i++) {
      const white = Math.random() * 2 - 1;
      lastOut = (lastOut + 0.04 * white) / 1.04;
      data[i] = lastOut * 3.2;
    }

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;

    const bandpass = ctx.createBiquadFilter();
    bandpass.type = "bandpass";
    bandpass.frequency.value = 220;
    bandpass.Q.value = 0.85;

    const lowpass = ctx.createBiquadFilter();
    lowpass.type = "lowpass";
    lowpass.frequency.value = 950;

    const gain = ctx.createGain();
    gain.gain.value = 0.0001;

    src.connect(bandpass);
    bandpass.connect(lowpass);
    lowpass.connect(gain);
    gain.connect(ctx.destination);
    src.start();

    windNodes = { ctx, bandpass, lowpass, gain };
    return windNodes;
  }

  function tone(ctx, { type = "sine", freq = 440, endFreq = null, start = 0, duration = 0.08, gain = 0.08 }) {
    const t0 = ctx.currentTime + start;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t0);
    if (endFreq !== null) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(endFreq, 20), t0 + duration);
    }
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.linearRampToValueAtTime(gain, t0 + Math.min(0.012, duration * 0.25));
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + duration);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + duration + 0.02);
  }

  const SFX = {
    isEnabled() {
      return enabled;
    },
    setEnabled(val) {
      enabled = Boolean(val);
      localStorage.setItem(STORAGE_KEY, enabled ? "true" : "false");
      if (!enabled && windNodes) {
        windNodes.gain.gain.setTargetAtTime(0.0001, windNodes.ctx.currentTime, 0.04);
      }
      if (enabled) this.play("nav");
    },
    setWindIntensity(intensity) {
      const clamped = Math.max(0, Math.min(1, intensity || 0));
      if (!enabled) {
        if (windNodes) {
          windNodes.gain.gain.setTargetAtTime(0.0001, windNodes.ctx.currentTime, 0.04);
        }
        return;
      }
      if (clamped < 0.01 && !windNodes) return;
      const nodes = ensureWindNodes();
      if (!nodes) return;
      const now = nodes.ctx.currentTime;
      const targetGain = clamped < 0.01 ? 0.0001 : 0.015 + clamped * 0.125;
      const targetFreq = 190 + clamped * 680;
      const targetLow = 650 + clamped * 950;
      nodes.gain.gain.setTargetAtTime(targetGain, now, 0.06);
      nodes.bandpass.frequency.setTargetAtTime(targetFreq, now, 0.07);
      nodes.lowpass.frequency.setTargetAtTime(targetLow, now, 0.07);
    },
    play(mode = "nav") {
      // Keep click/button SFX disabled on the seat selecting page only
      if (!enabled || document.querySelector(".seats-page")) return;
      const ctx = ensureCtx();
      if (!ctx) return;

      switch (mode) {
        case "preview":
          // Airy camera fly-in whoosh + glass shimmer for 3D Seat Preview
          tone(ctx, { type: "sine", freq: 310, endFreq: 620, duration: 0.16, gain: 0.07 });
          tone(ctx, { type: "triangle", freq: 930, endFreq: 1180, start: 0.04, duration: 0.12, gain: 0.03 });
          break;
        case "select":
          // Crisp locking two-tone chime when adding a seat
          tone(ctx, { type: "sine", freq: 523.25, duration: 0.08, gain: 0.09 });
          tone(ctx, { type: "triangle", freq: 783.99, start: 0.055, duration: 0.14, gain: 0.08 });
          break;
        case "deselect":
          // Soft descending release when removing or clearing seats
          tone(ctx, { type: "sine", freq: 440, endFreq: 277, duration: 0.11, gain: 0.07 });
          break;
        case "camera":
          // Mechanical cinema lens / camera angle click
          tone(ctx, { type: "triangle", freq: 240, endFreq: 95, duration: 0.065, gain: 0.09 });
          tone(ctx, { type: "sine", freq: 680, endFreq: 420, start: 0.01, duration: 0.045, gain: 0.03 });
          break;
        case "fullscreen":
          // Dramatic wide swell for entering / exiting Full Screen
          tone(ctx, { type: "sine", freq: 180, endFreq: 360, duration: 0.18, gain: 0.08 });
          tone(ctx, { type: "triangle", freq: 540, endFreq: 720, start: 0.05, duration: 0.15, gain: 0.04 });
          break;
        case "fullscreen_exit":
          tone(ctx, { type: "sine", freq: 360, endFreq: 180, duration: 0.15, gain: 0.07 });
          break;
        case "layout":
          // Dual-pulse mode switch (Split / Full 3D / 2D Map)
          tone(ctx, { type: "triangle", freq: 410, duration: 0.045, gain: 0.06 });
          tone(ctx, { type: "triangle", freq: 615, start: 0.045, duration: 0.06, gain: 0.06 });
          break;
        case "tab":
          // Tactile pop for payment tabs, carousel dots, and ceiling toggle
          tone(ctx, { type: "sine", freq: 560, endFreq: 420, duration: 0.055, gain: 0.055 });
          break;
        case "confirm":
          // Triumphant cinema chord arpeggio on booking / payment confirmation
          tone(ctx, { type: "triangle", freq: 523.25, start: 0.0, duration: 0.16, gain: 0.08 });
          tone(ctx, { type: "triangle", freq: 659.25, start: 0.06, duration: 0.16, gain: 0.08 });
          tone(ctx, { type: "triangle", freq: 783.99, start: 0.12, duration: 0.18, gain: 0.08 });
          tone(ctx, { type: "sine", freq: 1046.5, start: 0.18, duration: 0.28, gain: 0.07 });
          break;
        case "error":
          // Muted low double-buzz for blocked seats / max limit
          tone(ctx, { type: "sawtooth", freq: 145, endFreq: 110, duration: 0.07, gain: 0.05 });
          tone(ctx, { type: "sawtooth", freq: 130, endFreq: 95, start: 0.08, duration: 0.08, gain: 0.05 });
          break;
        case "nav":
        default:
          // Clean subtle UI tap
          tone(ctx, { type: "sine", freq: 480, endFreq: 380, duration: 0.035, gain: 0.045 });
          break;
      }
    },
  };

  window.TickSFX = SFX;
})();

document.addEventListener("DOMContentLoaded", () => {
  // Animated Black / White / Yellow Cinema Motion Background
  initMotionBackground();

  // Animate corner badge (.brand-mark): cycle T -> I -> C -> K every 1.5s with alternating Black/White/Yellow colors
  const brandMarks = document.querySelectorAll(".brand-mark");
  if (brandMarks.length) {
    const badgeStates = [
      { letter: "T", color: "#050706", bg: "#a3e635", shadow: "rgba(163, 230, 53, 0.48)" },
      { letter: "I", color: "#050706", bg: "#f5f1e6", shadow: "rgba(245, 241, 230, 0.35)" },
      { letter: "C", color: "#a3e635", bg: "#050706", shadow: "rgba(163, 230, 53, 0.42)" },
      { letter: "K", color: "#f5f1e6", bg: "#050706", shadow: "rgba(245, 241, 230, 0.3)" },
      { letter: "T", color: "#050706", bg: "#bef264", shadow: "rgba(190, 242, 100, 0.48)" },
      { letter: "I", color: "#050706", bg: "#f5f1e6", shadow: "rgba(245, 241, 230, 0.4)" },
      { letter: "C", color: "#a3e635", bg: "#0e1310", shadow: "rgba(163, 230, 53, 0.35)" },
      { letter: "K", color: "#050706", bg: "#a3e635", shadow: "rgba(163, 230, 53, 0.48)" },
    ];
    let step = 0;

    const applyBadge = (idx, animate = false) => {
      const st = badgeStates[idx % badgeStates.length];
      brandMarks.forEach((bm) => {
        bm.textContent = st.letter;
        bm.style.color = st.color;
        bm.style.background = st.bg;
        bm.style.boxShadow = `0 6px 20px ${st.shadow}`;
        if (animate) {
          bm.classList.remove("is-popping");
          void bm.offsetWidth;
          bm.classList.add("is-popping");
        }
      });
    };

    applyBadge(0, false);
    setInterval(() => {
      step = (step + 1) % badgeStates.length;
      applyBadge(step, true);
    }, 1500);
  }

  // Animate TICK logo: keep 'T' fixed on left corner, 'I','C','K' jump in sequence
  document.querySelectorAll(".brand-strong, .brand-strong-lg").forEach((el) => {
    if (el.textContent.trim().toUpperCase() === "TICK") {
      el.innerHTML = ["T", "I", "C", "K"]
        .map((ch, idx) => `<span class="tick-char tick-char-${idx}">${ch}</span>`)
        .join("");
    }
  });

  // Inject Location tab + Sound Effects toggle button in navbar
  const navActions = document.querySelector(".nav-actions");
  if (navActions) {
    const LOC_KEY = "tick_user_location";
    const locWrap = document.createElement("div");
    locWrap.className = "loc-wrap";

    const locBtn = document.createElement("button");
    locBtn.type = "button";
    locBtn.className = "btn btn-ghost btn-sm loc-toggle-btn";

    const savedLoc = localStorage.getItem(LOC_KEY) || "Select Location";
    const setLocLabel = (txt) => {
      locBtn.textContent = `📍 ${txt}`;
      locBtn.title = `Location: ${txt} (click to change)`;
    };
    setLocLabel(savedLoc);

    const locMenu = document.createElement("div");
    locMenu.className = "loc-popover";
    locMenu.innerHTML = `
      <div class="loc-pop-head">Your Location</div>
      <button type="button" class="btn btn-primary btn-sm btn-block loc-detect-btn">Use Current Location</button>
      <div class="loc-cities">
        <button type="button" class="loc-city-chip" data-city="Hyderabad">Hyderabad</button>
        <button type="button" class="loc-city-chip" data-city="Vijayawada">Vijayawada</button>
        <button type="button" class="loc-city-chip" data-city="Visakhapatnam">Visakhapatnam</button>
        <button type="button" class="loc-city-chip" data-city="Guntur">Guntur</button>
        <button type="button" class="loc-city-chip" data-city="Tirupati">Tirupati</button>
        <button type="button" class="loc-city-chip" data-city="Bengaluru">Bengaluru</button>
      </div>
      <form class="loc-custom-form">
        <input type="text" class="loc-custom-input" placeholder="Enter city or area..." maxlength="28" />
        <button type="submit" class="btn btn-outline btn-sm">Set</button>
      </form>
    `;

    locWrap.append(locBtn, locMenu);

    const chooseLocation = (name) => {
      const clean = (name || "").trim();
      if (!clean) return;
      localStorage.setItem(LOC_KEY, clean);
      setLocLabel(clean);
      locMenu.classList.remove("is-open");
      if (window.TickSFX) window.TickSFX.play("select");
    };

    locBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      if (window.TickSFX) window.TickSFX.play("tab");
      locMenu.classList.toggle("is-open");
    });

    locMenu.addEventListener("click", (ev) => ev.stopPropagation());

    locMenu.querySelectorAll(".loc-city-chip").forEach((chip) => {
      chip.addEventListener("click", () => chooseLocation(chip.dataset.city));
    });

    locMenu.querySelector(".loc-custom-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const inp = locMenu.querySelector(".loc-custom-input");
      chooseLocation(inp.value);
      inp.value = "";
    });

    const detectBtn = locMenu.querySelector(".loc-detect-btn");
    detectBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        if (window.TickSFX) window.TickSFX.play("error");
        detectBtn.textContent = "GPS unavailable";
        return;
      }
      detectBtn.textContent = "Detecting...";
      detectBtn.disabled = true;
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const { latitude, longitude } = pos.coords;
          let label = `${latitude.toFixed(2)}°, ${longitude.toFixed(2)}°`;
          try {
            const resp = await fetch(
              `https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=${latitude}&lon=${longitude}`
            );
            if (resp.ok) {
              const data = await resp.json();
              const addr = data.address || {};
              label = addr.city || addr.town || addr.village || addr.state_district || label;
            }
          } catch (_) {}
          detectBtn.textContent = "Use Current Location";
          detectBtn.disabled = false;
          chooseLocation(label);
        },
        () => {
          if (window.TickSFX) window.TickSFX.play("error");
          detectBtn.textContent = "Permission denied";
          detectBtn.disabled = false;
        },
        { timeout: 8000 }
      );
    });

    document.addEventListener("click", () => locMenu.classList.remove("is-open"));
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") locMenu.classList.remove("is-open");
    });

    navActions.prepend(locWrap);
  }

  if (navActions && window.TickSFX) {
    const sfxBtn = document.createElement("button");
    sfxBtn.type = "button";
    sfxBtn.className = "btn btn-ghost btn-sm sfx-toggle-btn";
    const syncLabel = () => {
      const on = window.TickSFX.isEnabled();
      sfxBtn.textContent = on ? "🔊 SFX" : "🔇 Muted";
      sfxBtn.title = on ? "Mute UI & 3D sound effects" : "Enable UI & 3D sound effects";
      sfxBtn.classList.toggle("is-muted", !on);
    };
    syncLabel();
    sfxBtn.addEventListener("click", () => {
      window.TickSFX.setEnabled(!window.TickSFX.isEnabled());
      syncLabel();
    });
    navActions.prepend(sfxBtn);
  }

  // Global subtle click sound for general navigation & buttons not handled by specialized modes
  document.addEventListener("click", (ev) => {
    if (!window.TickSFX) return;
    const target = ev.target.closest("a, button");
    if (!target || target.disabled) return;
    if (
      target.classList.contains("seat-btn") ||
      target.classList.contains("sfx-toggle-btn") ||
      target.classList.contains("loc-toggle-btn") ||
      target.classList.contains("loc-city-chip") ||
      target.classList.contains("loc-detect-btn") ||
      target.classList.contains("hero-dot") ||
      target.classList.contains("pay-tab") ||
      target.hasAttribute("data-cam-preset") ||
      target.hasAttribute("data-layout-mode") ||
      target.id === "btn-toggle-select-preview" ||
      target.id === "btn-clear-seats" ||
      target.id === "btn-seat-pov" ||
      target.id === "btn-jump-pov" ||
      target.id === "btn-fullscreen-3d" ||
      target.classList.contains("pin-key") ||
      target.id === "btn-verify-pin"
    ) {
      return;
    }
    if (target.id === "btn-proceed-payment") {
      window.TickSFX.play("confirm");
    } else {
      window.TickSFX.play("nav");
    }
  });

  // 3D Liquid Glass on all tab bars + hero showcase card + subtle poster cursor effect
  initLiquidTabs();
  initLiquidHeroCard();
  initPosterCursorEffect();

  // Mobile nav toggle
  const navToggle = document.querySelector("[data-nav-toggle]");
  const navMenu = document.querySelector("[data-nav-menu]");
  if (navToggle && navMenu) {
    navToggle.addEventListener("click", () => {
      navMenu.classList.toggle("is-open");
    });
  }

  // Auto-dismiss flash alerts after 5s
  const flashes = document.querySelectorAll(".flash");
  if (flashes.length) {
    setTimeout(() => {
      flashes.forEach((el) => {
        el.style.opacity = "0";
        setTimeout(() => el.remove(), 350);
      });
    }, 5000);
  }

  // Payment method tabs & PIN Authorization Modal (payment.html)
  const payTabs = document.querySelectorAll("[data-pay-method]");
  const payPanels = document.querySelectorAll("[data-pay-panel]");
  const payInput = document.getElementById("payment_method_input");
  if (payTabs.length && payInput) {
    payTabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        if (window.TickSFX) window.TickSFX.play("tab");
        const method = tab.dataset.payMethod;
        payInput.value = method;
        payTabs.forEach((t) => t.classList.toggle("active", t === tab));
        payPanels.forEach((p) =>
          p.classList.toggle("active", p.dataset.payPanel === method)
        );
      });
    });
  }

  const checkoutForm = document.getElementById("payment-checkout-form");
  const openPinBtn = document.getElementById("btn-open-pin-modal");
  const pinModal = document.getElementById("pin-modal");
  if (checkoutForm && openPinBtn && pinModal) {
    const pinInputs = Array.from(pinModal.querySelectorAll(".pin-digit"));
    const pinHidden = document.getElementById("payment_pin_input");
    const pinError = document.getElementById("pin-error-msg");
    const pinBoxes = document.getElementById("pin-boxes");
    const pinMethodLabel = document.getElementById("pin-method-label");
    const verifyBtn = document.getElementById("btn-verify-pin");
    const cancelBtn = document.getElementById("btn-cancel-pin");

    const clearPin = () => {
      pinInputs.forEach((inp) => (inp.value = ""));
      pinError.textContent = "";
      pinInputs[0].focus();
    };

    const getPin = () => pinInputs.map((i) => i.value.trim()).join("");

    const submitWithPin = () => {
      const code = getPin();
      if (!/^\d{4}$/.test(code)) {
        if (window.TickSFX) window.TickSFX.play("error");
        pinError.textContent = "Please enter all 4 PIN digits.";
        pinBoxes.classList.remove("is-shake");
        void pinBoxes.offsetWidth;
        pinBoxes.classList.add("is-shake");
        return;
      }
      pinHidden.value = code;
      if (window.TickSFX) window.TickSFX.play("confirm");
      checkoutForm.submit();
    };

    openPinBtn.addEventListener("click", () => {
      if (!checkoutForm.reportValidity()) {
        if (window.TickSFX) window.TickSFX.play("error");
        return;
      }
      if (pinMethodLabel && payInput) {
        pinMethodLabel.textContent = payInput.value;
      }
      pinModal.classList.add("is-open");
      pinModal.setAttribute("aria-hidden", "false");
      clearPin();
    });

    const closePin = () => {
      pinModal.classList.remove("is-open");
      pinModal.setAttribute("aria-hidden", "true");
    };

    cancelBtn.addEventListener("click", closePin);
    pinModal.addEventListener("click", (ev) => {
      if (ev.target === pinModal) closePin();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && pinModal.classList.contains("is-open")) {
        closePin();
      }
    });

    pinInputs.forEach((inp, idx) => {
      inp.addEventListener("input", () => {
        inp.value = inp.value.replace(/\D/g, "").slice(0, 1);
        pinError.textContent = "";
        if (inp.value) {
          if (window.TickSFX) window.TickSFX.play("tab");
          if (idx < pinInputs.length - 1) pinInputs[idx + 1].focus();
        }
      });
      inp.addEventListener("keydown", (ev) => {
        if (ev.key === "Backspace" && !inp.value && idx > 0) {
          pinInputs[idx - 1].focus();
        } else if (ev.key === "Enter") {
          ev.preventDefault();
          submitWithPin();
        }
      });
    });

    pinModal.querySelectorAll("[data-pin-key]").forEach((keyBtn) => {
      keyBtn.addEventListener("click", () => {
        if (window.TickSFX) window.TickSFX.play("tab");
        pinError.textContent = "";
        const emptyIdx = pinInputs.findIndex((i) => !i.value);
        if (emptyIdx !== -1) {
          pinInputs[emptyIdx].value = keyBtn.dataset.pinKey;
          if (emptyIdx < pinInputs.length - 1) pinInputs[emptyIdx + 1].focus();
        }
      });
    });

    pinModal.querySelector("[data-pin-action='clear']").addEventListener("click", () => {
      if (window.TickSFX) window.TickSFX.play("deselect");
      clearPin();
    });

    pinModal.querySelector("[data-pin-action='back']").addEventListener("click", () => {
      if (window.TickSFX) window.TickSFX.play("deselect");
      for (let i = pinInputs.length - 1; i >= 0; i--) {
        if (pinInputs[i].value) {
          pinInputs[i].value = "";
          pinInputs[i].focus();
          break;
        }
      }
    });

    verifyBtn.addEventListener("click", submitWithPin);
  }

  // Deterministic scannable-style QR canvas for ticket.html
  const qrCanvas = document.getElementById("ticket-qr");
  if (qrCanvas) {
    drawDeterministicQR(qrCanvas, qrCanvas.dataset.qrText || "TICK-3D");
  }

  // Hero 5-second film showcase carousel (index.html)
  const carousel = document.querySelector("[data-hero-carousel]");
  if (carousel) {
    const slides = Array.from(carousel.querySelectorAll(".hero-slide"));
    const dots = Array.from(carousel.querySelectorAll(".hero-dot"));
    if (slides.length > 1) {
      let currentIdx = 0;
      let timerId = null;

      const showSlide = (idx) => {
        currentIdx = (idx + slides.length) % slides.length;
        slides.forEach((s, i) => s.classList.toggle("is-active", i === currentIdx));
        dots.forEach((d, i) => d.classList.toggle("is-active", i === currentIdx));
      };

      const startTimer = () => {
        if (timerId) clearInterval(timerId);
        timerId = setInterval(() => showSlide(currentIdx + 1), 5000);
      };

      dots.forEach((dot, idx) => {
        dot.addEventListener("click", () => {
          if (window.TickSFX) window.TickSFX.play("tab");
          showSlide(idx);
          startTimer();
        });
      });

      carousel.addEventListener("mouseenter", () => {
        if (timerId) clearInterval(timerId);
      });
      carousel.addEventListener("mouseleave", startTimer);

      startTimer();
    }
  }
});

function drawDeterministicQR(canvas, text) {
  const ctx = canvas.getContext("2d");
  const size = canvas.width;
  const cells = 21;
  const cell = Math.floor(size / cells);
  const offset = Math.floor((size - cells * cell) / 2);

  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, size, size);

  const isFinder = (r, c) =>
    (r < 7 && c < 7) ||
    (r < 7 && c >= cells - 7) ||
    (r >= cells - 7 && c < 7);

  const drawFinder = (r0, c0) => {
    for (let r = 0; r < 7; r++) {
      for (let c = 0; c < 7; c++) {
        const border = r === 0 || r === 6 || c === 0 || c === 6;
        const inner = r >= 2 && r <= 4 && c >= 2 && c <= 4;
        ctx.fillStyle = border || inner ? "#090d16" : "#ffffff";
        ctx.fillRect(offset + (c0 + c) * cell, offset + (r0 + r) * cell, cell, cell);
      }
    }
  };

  drawFinder(0, 0);
  drawFinder(0, cells - 7);
  drawFinder(cells - 7, 0);

  let seed = 2166136261;
  for (let i = 0; i < text.length; i++) {
    seed ^= text.charCodeAt(i);
    seed = Math.imul(seed, 16777619);
  }

  ctx.fillStyle = "#090d16";
  for (let r = 0; r < cells; r++) {
    for (let c = 0; c < cells; c++) {
      if (isFinder(r, c)) continue;
      if (r === 6 || c === 6) {
        if ((r + c) % 2 === 0) {
          ctx.fillRect(offset + c * cell, offset + r * cell, cell, cell);
        }
        continue;
      }
      seed ^= seed << 13;
      seed ^= seed >>> 17;
      seed ^= seed << 5;
      if ((seed >>> 0) % 100 < 48) {
        ctx.fillRect(offset + c * cell, offset + r * cell, cell, cell);
      }
    }
  }
}

function initLiquidTabs() {
  const groups = document.querySelectorAll(
    ".nav-links, .nav-actions, .camera-presets, .view-mode-switch, .payment-tabs, .theatre-switcher"
  );

  groups.forEach((group) => {
    const items = group.classList.contains("nav-actions")
      ? Array.from(group.querySelectorAll(":scope > a, :scope > button, :scope > .loc-wrap > .loc-toggle-btn"))
      : Array.from(group.querySelectorAll("a, button"));
    if (items.length < 2) return;

    group.classList.add("liquid-tab-bar");
    const blob = document.createElement("span");
    blob.className = "liquid-blob";
    group.prepend(blob);

    let hoveredItem = null;
    let hasSnapped = false;

    const getActiveItem = () =>
      items.find(
        (el) =>
          el.classList.contains("active") ||
          el.classList.contains("btn-primary")
      ) || items[0];

    // Measure untransformed layout offsets inside group so 3D hover tilt never jitters the blob
    const getLayoutBox = (el) => {
      let x = 0;
      let y = 0;
      let cur = el;
      let valid = true;
      while (cur && cur !== group) {
        x += cur.offsetLeft;
        y += cur.offsetTop;
        cur = cur.offsetParent;
        if (!cur || (cur !== group && !group.contains(cur))) {
          valid = false;
          break;
        }
      }
      if (valid && cur === group) {
        return { x, y, w: el.offsetWidth, h: el.offsetHeight };
      }
      const rect = el.getBoundingClientRect();
      const parentRect = group.getBoundingClientRect();
      return {
        x: rect.left - parentRect.left,
        y: rect.top - parentRect.top,
        w: rect.width,
        h: rect.height,
      };
    };

    const moveBlobTo = (el, animate = true) => {
      if (!el || getComputedStyle(group).flexDirection === "column") {
        blob.style.opacity = "0";
        return;
      }
      const box = getLayoutBox(el);
      if (!box.w || !box.h) {
        blob.style.opacity = "0";
        return;
      }

      const radius = getComputedStyle(el).borderRadius || "999px";
      if (!animate || !hasSnapped) {
        blob.style.transition = "none";
      }

      blob.style.opacity = "1";
      blob.style.transform = `translate3d(${box.x.toFixed(1)}px, ${box.y.toFixed(1)}px, 0)`;
      blob.style.width = `${box.w.toFixed(1)}px`;
      blob.style.height = `${box.h.toFixed(1)}px`;
      blob.style.borderRadius = radius;

      if (!animate || !hasSnapped) {
        void blob.offsetWidth;
        blob.style.transition = "";
        hasSnapped = true;
      }
    };

    items.forEach((item) => {
      item.classList.add("liquid-tab");

      item.addEventListener("mouseenter", () => {
        if (item.disabled) return;
        hoveredItem = item;
        item.classList.add("is-tilting");
        moveBlobTo(item, true);
      });

      item.addEventListener("mousemove", (ev) => {
        const r = item.getBoundingClientRect();
        const px = Math.max(0, Math.min(1, (ev.clientX - r.left) / Math.max(r.width, 1)));
        const py = Math.max(0, Math.min(1, (ev.clientY - r.top) / Math.max(r.height, 1)));
        const rx = ((0.5 - py) * 7).toFixed(2);
        const ry = ((px - 0.5) * 9).toFixed(2);
        item.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
        item.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
        item.style.setProperty("--rx", `${rx}deg`);
        item.style.setProperty("--ry", `${ry}deg`);
      });

      item.addEventListener("mouseleave", () => {
        item.classList.remove("is-tilting");
        item.style.setProperty("--rx", "0deg");
        item.style.setProperty("--ry", "0deg");
        if (hoveredItem === item) hoveredItem = null;
      });

      item.addEventListener("click", (ev) => {
        if (item.disabled) return;
        const r = item.getBoundingClientRect();
        const rip = document.createElement("span");
        rip.className = "liquid-ripple";
        rip.style.left = `${ev.clientX - r.left}px`;
        rip.style.top = `${ev.clientY - r.top}px`;
        item.appendChild(rip);
        setTimeout(() => rip.remove(), 650);
        requestAnimationFrame(() => moveBlobTo(hoveredItem || getActiveItem(), true));
      });
    });

    group.addEventListener("mouseleave", () => {
      hoveredItem = null;
      moveBlobTo(getActiveItem(), true);
    });

    const obs = new MutationObserver(() => {
      if (!hoveredItem) moveBlobTo(getActiveItem(), true);
    });
    items.forEach((it) => obs.observe(it, { attributes: true, attributeFilter: ["class"] }));

    if (window.ResizeObserver) {
      const ro = new ResizeObserver(() => moveBlobTo(hoveredItem || getActiveItem(), false));
      ro.observe(group);
      items.forEach((it) => ro.observe(it));
    }

    window.addEventListener("resize", () => moveBlobTo(hoveredItem || getActiveItem(), false));
    requestAnimationFrame(() => moveBlobTo(getActiveItem(), false));
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => moveBlobTo(hoveredItem || getActiveItem(), false));
    }
  });
}

function initLiquidHeroCard() {
  const cards = document.querySelectorAll(".hero-feature-card");
  cards.forEach((card) => {
    card.addEventListener("mousemove", (ev) => {
      const r = card.getBoundingClientRect();
      const px = (ev.clientX - r.left) / Math.max(r.width, 1);
      const py = (ev.clientY - r.top) / Math.max(r.height, 1);
      const rx = ((0.5 - py) * 10).toFixed(2);
      const ry = ((px - 0.5) * 12).toFixed(2);
      card.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
      card.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
      card.style.setProperty("--rx", `${rx}deg`);
      card.style.setProperty("--ry", `${ry}deg`);
    });

    card.addEventListener("mouseleave", () => {
      card.style.setProperty("--rx", "0deg");
      card.style.setProperty("--ry", "0deg");
      card.style.setProperty("--mx", "28%");
      card.style.setProperty("--my", "22%");
    });
  });
}

function initPosterCursorEffect() {
  const posters = document.querySelectorAll(
    ".movie-poster-wrap, .catalog-poster, .ticket-poster, .hero-poster"
  );
  posters.forEach((el) => {
    el.classList.add("poster-cursor-fx");
    el.addEventListener("mousemove", (ev) => {
      const r = el.getBoundingClientRect();
      const px = (ev.clientX - r.left) / Math.max(r.width, 1);
      const py = (ev.clientY - r.top) / Math.max(r.height, 1);
      const rx = ((0.5 - py) * 8).toFixed(2);
      const ry = ((px - 0.5) * 10).toFixed(2);
      el.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
      el.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
      el.style.setProperty("--rx", `${rx}deg`);
      el.style.setProperty("--ry", `${ry}deg`);
    });

    el.addEventListener("mouseleave", () => {
      el.style.setProperty("--rx", "0deg");
      el.style.setProperty("--ry", "0deg");
    });
  });
}

function initMotionBackground() {
  if (document.getElementById("bg-motion-canvas")) return;

  const layer = document.createElement("div");
  layer.className = "bg-motion-layer no-print";
  layer.innerHTML = `
    <div class="bg-orb bg-orb-yellow"></div>
    <div class="bg-orb bg-orb-white"></div>
    <div class="bg-orb bg-orb-beam"></div>
  `;
  document.body.prepend(layer);

  const canvas = document.createElement("canvas");
  canvas.id = "bg-motion-canvas";
  canvas.className = "no-print";
  document.body.prepend(canvas);

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let width = 0;
  let height = 0;
  let mouseX = 0.5;
  let mouseY = 0.5;

  const resize = () => {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  };
  resize();
  window.addEventListener("resize", resize);

  window.addEventListener("mousemove", (ev) => {
    mouseX = ev.clientX / Math.max(width, 1);
    mouseY = ev.clientY / Math.max(height, 1);
  });

  const COUNT = 95;
  const particles = Array.from({ length: COUNT }, (_, i) => ({
    x: Math.random() * width,
    y: Math.random() * height,
    r: 1.2 + Math.random() * 3.0,
    vx: (Math.random() - 0.5) * 1.15,
    vy: -0.65 - Math.random() * 1.35,
    alpha: 0.35 + Math.random() * 0.6,
    phase: Math.random() * Math.PI * 2,
    swirl: (Math.random() - 0.5) * 0.035,
    isYellow: i % 2 === 0,
  }));

  const streaks = Array.from({ length: 6 }, (_, i) => ({
    x: Math.random() * width,
    y: Math.random() * height,
    len: 90 + Math.random() * 140,
    speed: 4.5 + Math.random() * 5.0,
    angle: (Math.PI / 5) + (Math.random() - 0.5) * 0.3,
    isYellow: i % 2 === 0,
    alpha: 0.25 + Math.random() * 0.35,
  }));

  let time = 0;

  function frame() {
    ctx.clearRect(0, 0, width, height);
    time += 0.022;

    const driftX = (mouseX - 0.5) * 1.4;
    const driftY = (mouseY - 0.5) * 0.9;

    // 1. Dual sweeping premiere searchlight beams (Yellow + Pure White)
    const sweep1 = Math.sin(time * 0.85) * width * 0.34;
    const sweep2 = Math.cos(time * 0.68) * width * 0.34;

    const drawBeam = (ox, tx, colorTop) => {
      const grad = ctx.createLinearGradient(ox, 0, tx, height);
      grad.addColorStop(0, colorTop);
      grad.addColorStop(0.6, "rgba(255, 255, 255, 0.03)");
      grad.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(ox - 32, 0);
      ctx.lineTo(ox + 32, 0);
      ctx.lineTo(tx + width * 0.18, height);
      ctx.lineTo(tx - width * 0.18, height);
      ctx.closePath();
      ctx.fill();
    };
    drawBeam(width * 0.25, width * 0.5 + sweep1 + driftX * 60, "rgba(163, 230, 53, 0.13)");
    drawBeam(width * 0.75, width * 0.5 + sweep2 - driftX * 60, "rgba(245, 241, 230, 0.08)");

    // 2. Flowing dynamic wave ribbons across background
    for (let w = 0; w < 3; w++) {
      ctx.beginPath();
      const baseY = height * (0.32 + w * 0.22);
      for (let x = 0; x <= width; x += 24) {
        const y =
          baseY +
          Math.sin(x * 0.0045 + time * (1.2 + w * 0.35) + w * 1.7) * (36 + w * 12) +
          Math.cos(x * 0.002 - time * 0.9) * 20;
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle =
        w % 2 === 0 ? "rgba(163, 230, 53, 0.18)" : "rgba(245, 241, 230, 0.11)";
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }

    // 3. Fast diagonal shooting light streaks
    for (const s of streaks) {
      if (!reduced) {
        s.x += Math.cos(s.angle) * s.speed;
        s.y += Math.sin(s.angle) * s.speed;
        if (s.x > width + 200 || s.y > height + 200) {
          s.x = -120 + Math.random() * width * 0.5;
          s.y = -80;
        }
      }
      const ex = s.x - Math.cos(s.angle) * s.len;
      const ey = s.y - Math.sin(s.angle) * s.len;
      const sg = ctx.createLinearGradient(s.x, s.y, ex, ey);
      sg.addColorStop(0, s.isYellow ? `rgba(163, 230, 53, ${s.alpha})` : `rgba(245, 241, 230, ${s.alpha})`);
      sg.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.strokeStyle = sg;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(s.x, s.y);
      ctx.lineTo(ex, ey);
      ctx.stroke();
    }

    // 4. High-motion swirling neon lime & soft-ivory bokeh particles
    for (const p of particles) {
      if (!reduced) {
        p.phase += 0.045;
        p.x += p.vx + Math.sin(p.phase) * 0.85 + driftX * 0.9;
        p.y += p.vy + driftY * 0.6;
      }

      if (p.y < -15) {
        p.y = height + 15;
        p.x = Math.random() * width;
      }
      if (p.x < -15) p.x = width + 15;
      if (p.x > width + 15) p.x = -15;

      const twinkle = 0.6 + 0.4 * Math.sin(p.phase * 1.4);
      const a = p.alpha * twinkle;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = p.isYellow
        ? `rgba(163, 230, 53, ${a.toFixed(3)})`
        : `rgba(245, 241, 230, ${(a * 0.9).toFixed(3)})`;
      ctx.fill();
    }

    if (!reduced) {
      requestAnimationFrame(frame);
    }
  }

  frame();
}
