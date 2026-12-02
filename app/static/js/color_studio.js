/**
 * Smart Colour Studio Controller
 */
(function () {
  const cfg = window.COLOR_STUDIO_CONFIG;
  if (!cfg) return;

  const canvas = document.getElementById("studioCanvas");
  const activeHexBadge = document.getElementById("activeHexBadge");
  const activeNameLabel = document.getElementById("activeColorName");
  const activeDescLabel = document.getElementById("activeColorDesc");
  const activePreviewChip = document.getElementById("activeColorChip");
  const activeRegionSelect = document.getElementById("targetRegionSelect");

  const opacitySlider = document.getElementById("paintOpacityRange");
  const brightnessSlider = document.getElementById("paintBrightnessRange");
  const intensitySlider = document.getElementById("paintIntensityRange");

  const patternScaleSlider = document.getElementById("patternScaleRange");
  const patternOpacitySlider = document.getElementById("patternOpacityRange");
  const patternRotationSlider = document.getElementById("patternRotationRange");

  const state = {
    colorHex: cfg.initialState?.colorHex || "#9CAF88",
    colorName: cfg.initialState?.colorName || "Sage Green",
    regionColors: cfg.initialState?.regionColors || {},
    opacity: Number(opacitySlider?.value || 88) / 100,
    brightness: Number(brightnessSlider?.value || 0) / 100,
    intensity: Number(intensitySlider?.value || 100) / 100,
    finish: cfg.initialState?.finish || "Matte",
    lighting: cfg.initialState?.lighting || "Natural Daylight",
    patternId: cfg.initialState?.patternId || null,
    patternName: cfg.initialState?.patternName || null,
    patternUrl: null,
    patternScale: Number(patternScaleSlider?.value || 100) / 100,
    patternOpacity: Number(patternOpacitySlider?.value || 78) / 100,
    patternRotation: Number(patternRotationSlider?.value || 0),
    origImg: null,
    maskImg: null,
    patternImg: null,
  };

  // Apply theme multi-wall colours if launched with theme_id
  if (Array.isArray(cfg.initialState?.themeColors) && cfg.initialState.themeColors.length > 0 && Array.isArray(cfg.regions)) {
    cfg.regions.forEach((reg, idx) => {
      const tCol = cfg.initialState.themeColors[idx % cfg.initialState.themeColors.length];
      state.regionColors[String(reg.id)] = tCol.hex;
    });
  }

  let renderQueued = false;
  function scheduleRender() {
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => {
      renderQueued = false;
      if (!state.origImg) return;
      window.WallPaintEngine.renderToCanvas(canvas, {
        origImg: state.origImg,
        maskImg: state.maskImg,
        colorHex: state.colorHex,
        regionColors: state.regionColors,
        opacity: state.opacity,
        brightness: state.brightness,
        intensity: state.intensity,
        finish: state.finish,
        lighting: state.lighting,
        patternImg: state.patternImg,
        patternScale: state.patternScale,
        patternOpacity: state.patternOpacity,
        patternRotation: state.patternRotation,
      });
    });
  }

  function updateColorMetaUI(name, hex, desc = "") {
    if (activeHexBadge) activeHexBadge.textContent = hex;
    if (activeNameLabel) activeNameLabel.textContent = name;
    if (activeDescLabel && desc) activeDescLabel.textContent = desc;
    if (activePreviewChip) activePreviewChip.style.backgroundColor = hex;

    document.querySelectorAll(".studio-swatch-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.hex?.toUpperCase() === hex.toUpperCase());
    });
  }

  function applySelectedColor(name, hex, desc = "", applyAll = false) {
    state.colorName = name;
    state.colorHex = hex;

    const targetRegion = activeRegionSelect ? activeRegionSelect.value : "all";
    if (applyAll || targetRegion === "all") {
      state.regionColors = {};
    } else {
      state.regionColors[String(targetRegion)] = hex;
    }

    updateColorMetaUI(name, hex, desc);
    loadHarmony(hex);
    scheduleRender();
  }

  // Swatch clicks
  document.querySelectorAll(".studio-swatch-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      applySelectedColor(btn.dataset.name, btn.dataset.hex, btn.dataset.desc || "");
    });
  });

  // Category filter in Colour Studio
  const catFilter = document.getElementById("studioCategoryFilter");
  const searchInput = document.getElementById("studioColorSearch");
  function filterSwatches() {
    const cat = catFilter ? catFilter.value : "All";
    const q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    document.querySelectorAll(".studio-swatch-item").forEach((item) => {
      const matchCat = cat === "All" || item.dataset.category === cat;
      const matchQ = !q || item.dataset.name.toLowerCase().includes(q) || item.dataset.hex.toLowerCase().includes(q);
      item.classList.toggle("d-none", !(matchCat && matchQ));
    });
  }
  catFilter?.addEventListener("change", filterSwatches);
  searchInput?.addEventListener("input", filterSwatches);

  // Sliders
  opacitySlider?.addEventListener("input", () => {
    state.opacity = Number(opacitySlider.value) / 100;
    document.getElementById("paintOpacityVal").textContent = `${opacitySlider.value}%`;
    scheduleRender();
  });
  brightnessSlider?.addEventListener("input", () => {
    state.brightness = Number(brightnessSlider.value) / 100;
    document.getElementById("paintBrightnessVal").textContent = `${brightnessSlider.value}%`;
    scheduleRender();
  });
  intensitySlider?.addEventListener("input", () => {
    state.intensity = Number(intensitySlider.value) / 100;
    document.getElementById("paintIntensityVal").textContent = `${intensitySlider.value}%`;
    scheduleRender();
  });

  // Finish buttons
  const FINISH_INFO = {
    Matte: "Matte: Non-reflective velvety finish that conceals minor surface imperfections.",
    Satin: "Satin: Gentle pearl sheen balancing subtle light bounce and easy wipeability.",
    Glossy: "Glossy: High-sheen reflective finish amplifying depth and architectural highlights.",
  };
  document.querySelectorAll("[data-finish]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.finish = btn.dataset.finish;
      document.querySelectorAll("[data-finish]").forEach((b) => b.classList.toggle("active", b === btn));
      const infoEl = document.getElementById("finishDescription");
      if (infoEl) infoEl.textContent = FINISH_INFO[state.finish] || "";
      scheduleRender();
    });
  });

  // Lighting buttons
  document.querySelectorAll("[data-lighting]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.lighting = btn.dataset.lighting;
      document.querySelectorAll("[data-lighting]").forEach((b) => b.classList.toggle("active", b === btn));
      scheduleRender();
    });
  });

  // Patterns / Wallpapers
  function selectPattern(patternId, patternName, patternUrl) {
    state.patternId = patternId;
    state.patternName = patternName;
    state.patternUrl = patternUrl;
    if (!patternUrl) {
      state.patternImg = null;
      scheduleRender();
      return;
    }
    const pImg = new Image();
    pImg.crossOrigin = "anonymous";
    pImg.onload = () => {
      state.patternImg = pImg;
      scheduleRender();
    };
    pImg.src = patternUrl;
  }

  document.querySelectorAll("[data-pattern-btn]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-pattern-btn]").forEach((b) => b.classList.remove("border-dark", "bg-light"));
      btn.classList.add("border-dark", "bg-light");
      selectPattern(Number(btn.dataset.patternId), btn.dataset.patternName, btn.dataset.patternUrl);
    });
  });

  document.getElementById("removePatternBtn")?.addEventListener("click", () => {
    document.querySelectorAll("[data-pattern-btn]").forEach((b) => b.classList.remove("border-dark", "bg-light"));
    selectPattern(null, null, null);
    window.VisualizerApp.showToast("Wallpaper pattern removed.", "info");
  });

  patternScaleSlider?.addEventListener("input", () => {
    state.patternScale = Number(patternScaleSlider.value) / 100;
    document.getElementById("patternScaleVal").textContent = `${state.patternScale.toFixed(2)}x`;
    scheduleRender();
  });
  patternOpacitySlider?.addEventListener("input", () => {
    state.patternOpacity = Number(patternOpacitySlider.value) / 100;
    document.getElementById("patternOpacityVal").textContent = `${patternOpacitySlider.value}%`;
    scheduleRender();
  });
  patternRotationSlider?.addEventListener("input", () => {
    state.patternRotation = Number(patternRotationSlider.value);
    document.getElementById("patternRotationVal").textContent = `${state.patternRotation}°`;
    scheduleRender();
  });

  // Colour Harmony Engine
  async function loadHarmony(hex) {
    const container = document.getElementById("harmonyContainer");
    if (!container) return;
    try {
      const res = await fetch(`${cfg.harmonyApiUrl}?hex=${encodeURIComponent(hex)}`);
      const data = await res.json();
      if (!data.ok) return;

      const groups = [
        ["Complementary", data.complementary],
        ["Analogous", data.analogous],
        ["Monochromatic", data.monochromatic],
        ["Triadic", data.triadic],
      ];

      container.innerHTML = groups
        .map(
          ([label, swatches], gIdx) => `
        <div class="border rounded-3 p-2 mb-2">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <span class="small fw-semibold">${label}</span>
            <button type="button" class="btn btn-sm btn-outline-dark py-0 px-2 apply-harmony-btn" data-group="${gIdx}" style="font-size:0.72rem;">
              Apply Combo
            </button>
          </div>
          <div class="d-flex gap-2">
            ${swatches
              .map(
                (s) => `
              <div class="flex-fill text-center">
                <div class="rounded-2 border mb-1 harmony-chip" data-hex="${s.nearest_hex}" data-name="${s.nearest_name}"
                     style="height:34px;background:${s.nearest_hex};cursor:pointer;" title="${s.nearest_name} (${s.nearest_hex})"></div>
                <div class="text-truncate" style="font-size:0.68rem;">${s.nearest_name}</div>
              </div>`
              )
              .join("")}
          </div>
        </div>`
        )
        .join("");

      container.querySelectorAll(".harmony-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          applySelectedColor(chip.dataset.name, chip.dataset.hex, `${chip.dataset.name} from Colour Harmony`);
        });
      });

      container.querySelectorAll(".apply-harmony-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const idx = Number(btn.dataset.group);
          const swatches = groups[idx][1];
          if (Array.isArray(cfg.regions) && cfg.regions.length > 1) {
            cfg.regions.forEach((reg, rIdx) => {
              const s = swatches[rIdx % swatches.length];
              state.regionColors[String(reg.id)] = s.nearest_hex;
            });
            state.colorName = swatches[0].nearest_name;
            state.colorHex = swatches[0].nearest_hex;
            updateColorMetaUI(state.colorName, state.colorHex, `Applied ${groups[idx][0]} harmony across wall regions.`);
            scheduleRender();
          } else {
            applySelectedColor(swatches[1]?.nearest_name || swatches[0].nearest_name, swatches[1]?.nearest_hex || swatches[0].nearest_hex);
          }
          window.VisualizerApp.showToast(`Applied ${groups[idx][0]} colour combination!`, "success");
        });
      });
    } catch (e) {
      // ignore transient error
    }
  }

  // Inline Smart Recommendations
  document.getElementById("inlineRecommendForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const payload = {
      room_type: form.room_type.value,
      style: form.style.value,
      mood: form.mood.value,
      preference: form.preference.value,
    };
    const res = await fetch(cfg.recommendApiUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": window.VisualizerApp.getCsrfToken(),
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    const outEl = document.getElementById("inlineRecommendResults");
    if (!data.ok || !outEl) return;

    outEl.innerHTML = `
      <p class="small text-muted mb-2">${data.rationale}</p>
      <div class="d-flex flex-column gap-2">
        ${data.recommended_colors
          .map(
            (c) => `
          <div class="d-flex align-items-center justify-content-between p-2 border rounded-3">
            <div class="d-flex align-items-center gap-2">
              <span class="rounded-2 border" style="width:28px;height:28px;background:${c.hex_code};display:inline-block;"></span>
              <div>
                <div class="small fw-semibold">${c.name}</div>
                <div class="text-muted" style="font-size:0.7rem;">${c.hex_code}</div>
              </div>
            </div>
            <button type="button" class="btn btn-sm btn-luxury-primary py-1 px-2 apply-rec-color" data-name="${c.name}" data-hex="${c.hex_code}" data-desc="${c.description}" style="font-size:0.72rem;">Apply</button>
          </div>`
          )
          .join("")}
      </div>`;

    outEl.querySelectorAll(".apply-rec-color").forEach((btn) => {
      btn.addEventListener("click", () => {
        applySelectedColor(btn.dataset.name, btn.dataset.hex, btn.dataset.desc, true);
        window.VisualizerApp.showToast(`Applied recommended shade ${btn.dataset.name}`, "success");
      });
    });
  });

  // Apply Themes inline
  document.querySelectorAll("[data-apply-theme-colors]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cols = JSON.parse(btn.dataset.applyThemeColors);
      if (!cols.length) return;
      if (Array.isArray(cfg.regions) && cfg.regions.length > 1) {
        cfg.regions.forEach((reg, idx) => {
          state.regionColors[String(reg.id)] = cols[idx % cols.length].hex;
        });
        state.colorHex = cols[0].hex;
        state.colorName = cols[0].name;
        updateColorMetaUI(state.colorName, state.colorHex, `Theme: ${btn.dataset.themeName}`);
        scheduleRender();
      } else {
        applySelectedColor(cols[0].name, cols[0].hex, `Theme: ${btn.dataset.themeName}`, true);
      }
      window.VisualizerApp.showToast(`Applied "${btn.dataset.themeName}" theme!`, "success");
    });
  });

  // Save Design & Create Version
  async function saveCurrentDesign(goComparison = false) {
    if (!state.origImg) return;
    const designNameInput = document.getElementById("designNameInput");
    const designName = (designNameInput?.value || "").trim() || `${state.colorName} (${state.finish})`;
    const saveBtn = document.getElementById("saveDesignBtn");
    if (saveBtn) saveBtn.disabled = true;

    try {
      const dataUrl = canvas.toDataURL("image/png");
      const res = await fetch(cfg.saveDesignUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.VisualizerApp.getCsrfToken(),
        },
        body: JSON.stringify({
          design_name: designName,
          render_data_url: dataUrl,
          color_settings: {
            colorHex: state.colorHex,
            colorName: state.colorName,
            regionColors: state.regionColors,
            opacity: state.opacity,
            brightness: state.brightness,
            intensity: state.intensity,
            finish: state.finish,
            patternId: state.patternId,
            patternName: state.patternName,
            patternScale: state.patternScale,
            patternOpacity: state.patternOpacity,
            patternRotation: state.patternRotation,
          },
          lighting_settings: {
            lighting: state.lighting,
          },
        }),
      });
      const data = await res.json();
      if (!data.ok) {
        window.VisualizerApp.showToast(data.error || "Could not save design.", "danger");
        return;
      }
      window.VisualizerApp.showToast(`Saved design "${designName}"!`, "success");
      if (goComparison && data.comparison_url) {
        window.location.href = data.comparison_url;
      }
    } catch (err) {
      window.VisualizerApp.showToast("Failed to save design.", "danger");
    } finally {
      if (saveBtn) saveBtn.disabled = false;
    }
  }

  document.getElementById("saveDesignBtn")?.addEventListener("click", () => saveCurrentDesign(false));
  document.getElementById("saveAndCompareBtn")?.addEventListener("click", () => saveCurrentDesign(true));
  document.getElementById("downloadPngBtn")?.addEventListener("click", () => {
    window.WallPaintEngine.downloadCanvasPng(canvas, `${cfg.projectSlug || "room"}-${state.colorName.replace(/\s+/g, "_")}.png`);
  });

  // Boot image & mask loading
  const orig = new Image();
  orig.crossOrigin = "anonymous";
  orig.onload = () => {
    state.origImg = orig;
    if (cfg.maskUrl) {
      const m = new Image();
      m.crossOrigin = "anonymous";
      m.onload = () => {
        state.maskImg = m;
        scheduleRender();
      };
      m.onerror = () => scheduleRender();
      m.src = cfg.maskUrl;
    } else {
      scheduleRender();
    }
    if (state.patternId && cfg.patternUrlMap?.[state.patternId]) {
      selectPattern(state.patternId, "", cfg.patternUrlMap[state.patternId]);
    }
  };
  orig.src = cfg.originalUrl;

  updateColorMetaUI(state.colorName, state.colorHex);
  loadHarmony(state.colorHex);
})();
