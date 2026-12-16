document.addEventListener("DOMContentLoaded", () => {
  const cfg = window.BOOKING_CONFIG;
  if (!cfg) return;

  const selectedMap = new Map(); // seatKey -> { code, tier, price }
  const bookedSet = new Set(cfg.bookedSeats || []);
  let previewKey = null;

  const seatButtons = new Map();
  document.querySelectorAll(".seat-btn[data-seat-code]").forEach((btn) => {
    seatButtons.set(btn.dataset.seatCode, btn);
  });

  const countEl = document.getElementById("selected-count");
  const badgesEl = document.getElementById("selected-badges");
  const subtotalEl = document.getElementById("subtotal-amount");
  const feeEl = document.getElementById("fee-amount");
  const totalEl = document.getElementById("total-amount");
  const hiddenInput = document.getElementById("selected-seats-input");
  const clearBtn = document.getElementById("btn-clear-seats");
  const proceedBtn = document.getElementById("btn-proceed-payment");
  const seatPovBtn = document.getElementById("btn-seat-pov");
  const previewTextEl = document.getElementById("preview-seat-text");
  const toggleSelectPreviewBtn = document.getElementById("btn-toggle-select-preview");

  function renderPreviewBar() {
    if (!previewTextEl || !toggleSelectPreviewBtn) return;

    if (!previewKey || !seatButtons.has(previewKey)) {
      previewTextEl.textContent = "Click any seat in the 2D map to preview its 3D view";
      previewTextEl.classList.add("muted");
      toggleSelectPreviewBtn.textContent = "Select This Seat";
      toggleSelectPreviewBtn.classList.remove("btn-outline");
      toggleSelectPreviewBtn.classList.add("btn-primary");
      toggleSelectPreviewBtn.disabled = true;
      return;
    }

    const btn = seatButtons.get(previewKey);
    const tier = btn.dataset.tier || "Second Class";
    const price = parseFloat(btn.dataset.price || "0");
    const isSelected = selectedMap.has(previewKey);

    previewTextEl.innerHTML = `<strong class="mono">${previewKey}</strong> • ${tier} • <strong>₹${price.toFixed(2)}</strong>`;
    previewTextEl.classList.remove("muted");
    toggleSelectPreviewBtn.disabled = false;

    if (isSelected) {
      toggleSelectPreviewBtn.textContent = `✓ Selected — Deselect ${previewKey}`;
      toggleSelectPreviewBtn.classList.remove("btn-primary");
      toggleSelectPreviewBtn.classList.add("btn-outline");
    } else {
      toggleSelectPreviewBtn.textContent = `+ Select Seat ${previewKey} (₹${price.toFixed(0)})`;
      toggleSelectPreviewBtn.classList.remove("btn-outline");
      toggleSelectPreviewBtn.classList.add("btn-primary");
    }
  }

  function renderSummary() {
    const items = Array.from(selectedMap.values());
    const count = items.length;
    const subtotal = items.reduce((sum, s) => sum + s.price, 0);
    const fee = count * cfg.feePerSeat;
    const total = subtotal + fee;

    countEl.textContent = String(count);
    subtotalEl.textContent = `₹${subtotal.toFixed(2)}`;
    feeEl.textContent = `₹${fee.toFixed(2)}`;
    totalEl.textContent = `₹${total.toFixed(2)}`;
    hiddenInput.value = items.map((s) => s.code).join("|");

    clearBtn.disabled = count === 0;
    proceedBtn.disabled = count === 0;
    if (seatPovBtn) {
      seatPovBtn.disabled = !previewKey;
    }

    if (count === 0) {
      badgesEl.innerHTML = `<span class="muted">None selected yet — preview a seat, then click "Select This Seat"</span>`;
    } else {
      badgesEl.innerHTML = items
        .map((s) => `<span class="seat-chip mono" title="${s.tier} • ₹${s.price.toFixed(2)}">${s.code}</span>`)
        .join("");
    }

    renderPreviewBar();

    if (window.Cinema3D) {
      window.Cinema3D.syncSeats(new Set(selectedMap.keys()), bookedSet, previewKey);
    }
  }

  function previewSeat(seatKey) {
    if (bookedSet.has(seatKey)) {
      if (window.TickSFX) window.TickSFX.play("error");
      return;
    }
    if (!seatButtons.has(seatKey)) return;

    seatButtons.forEach((b) => b.classList.remove("is-previewing"));
    previewKey = seatKey;
    seatButtons.get(seatKey).classList.add("is-previewing");

    if (window.TickSFX) window.TickSFX.play("preview");
    renderSummary();
    if (window.Cinema3D) {
      window.Cinema3D.jumpToSeatPov(seatKey);
    }
  }

  function toggleSeatSelection(seatKey) {
    if (!seatKey || bookedSet.has(seatKey)) return;
    const btn = seatButtons.get(seatKey);
    if (!btn) return;

    if (selectedMap.has(seatKey)) {
      selectedMap.delete(seatKey);
      btn.classList.remove("is-selected");
      if (window.TickSFX) window.TickSFX.play("deselect");
    } else {
      if (selectedMap.size >= cfg.maxSeats) {
        if (window.TickSFX) window.TickSFX.play("error");
        alert(`You can select up to ${cfg.maxSeats} seats per booking.`);
        return;
      }
      const price = parseFloat(btn.dataset.price || "0");
      const tier = btn.dataset.tier || "Second Class";
      selectedMap.set(seatKey, { code: seatKey, tier, price });
      btn.classList.add("is-selected");
      if (window.TickSFX) window.TickSFX.play("select");
    }
    renderSummary();
  }

  // Clicking a 2D seat ONLY previews its 3D view (does not add/select yet)
  seatButtons.forEach((btn, seatKey) => {
    btn.addEventListener("click", () => previewSeat(seatKey));
  });

  // Explicit "Select This Seat" / "Deselect" button
  if (toggleSelectPreviewBtn) {
    toggleSelectPreviewBtn.addEventListener("click", () => {
      if (previewKey) {
        toggleSeatSelection(previewKey);
      }
    });
  }

  // Clicking a 3D seat also previews it so user can choose "Select This Seat"
  window.addEventListener("cinema3d:seatclick", (ev) => {
    if (ev.detail && ev.detail.seatKey) {
      previewSeat(ev.detail.seatKey);
    }
  });

  // Re-center POV button
  if (seatPovBtn) {
    seatPovBtn.addEventListener("click", () => {
      if (previewKey && window.Cinema3D) {
        if (window.TickSFX) window.TickSFX.play("camera");
        window.Cinema3D.jumpToSeatPov(previewKey);
      }
    });
  }

  // Clear Selection
  clearBtn.addEventListener("click", () => {
    if (window.TickSFX) window.TickSFX.play("deselect");
    selectedMap.clear();
    previewKey = null;
    seatButtons.forEach((btn) => {
      btn.classList.remove("is-selected");
      btn.classList.remove("is-previewing");
    });
    renderSummary();
    if (window.Cinema3D && window.Cinema3D.resetOverview) {
      window.Cinema3D.resetOverview();
    }
  });

  // Layout Mode Switcher (Split / Full 3D / 2D Map)
  const workspace = document.getElementById("booking-workspace");
  const modeButtons = document.querySelectorAll("[data-layout-mode]");
  modeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (window.TickSFX) window.TickSFX.play("layout");
      const mode = btn.dataset.layoutMode;
      workspace.dataset.layout = mode;
      modeButtons.forEach((b) => {
        b.classList.toggle("btn-primary", b === btn);
        b.classList.toggle("btn-outline", b !== btn);
      });
      if (window.Cinema3D) {
        setTimeout(() => window.Cinema3D.resize(), 40);
      }
    });
  });

  renderSummary();
});
