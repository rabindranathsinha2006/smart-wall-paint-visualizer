/**
 * Interactive Wall Selection Studio (HTML5 Canvas)
 * Supports: Brush, Polygon, Eraser, Multi-Region Walls, Undo, Redo, Clear, Zoom In/Out, Reset.
 */
(function () {
  const cfg = window.WALL_EDITOR_CONFIG;
  if (!cfg) return;

  const baseCanvas = document.getElementById("baseCanvas");
  const overlayCanvas = document.getElementById("overlayCanvas");
  const baseCtx = baseCanvas.getContext("2d");
  const overlayCtx = overlayCanvas.getContext("2d");

  // Offscreen mask canvas kept at exact natural image resolution
  const maskCanvas = document.createElement("canvas");
  const maskCtx = maskCanvas.getContext("2d");

  const stageEl = document.getElementById("canvasStage");
  const brushSizeInput = document.getElementById("brushSizeRange");
  const brushSizeVal = document.getElementById("brushSizeValue");
  const opacityInput = document.getElementById("selectionOpacityRange");
  const opacityVal = document.getElementById("selectionOpacityValue");
  const regionListEl = document.getElementById("regionList");
  const polyListEl = document.getElementById("polygonList");
  const zoomBadgeEl = document.getElementById("zoomBadge");
  const regionCountEl = document.getElementById("wallRegionCount");
  const finishPolyBtn = document.getElementById("finishPolygonBtn");

  const REGION_COLORS = [
    { name: "Sage Highlight", rgba: [155, 175, 145], hex: "#9BAF91" },
    { name: "Terracotta Highlight", rgba: [199, 123, 90], hex: "#C77B5A" },
    { name: "Ocean Highlight", rgba: [135, 206, 235], hex: "#87CEEB" },
    { name: "Gold Highlight", rgba: [195, 166, 107], hex: "#C3A66B" },
  ];

  const state = {
    tool: "brush", // brush | polygon | eraser
    brushSize: Number(brushSizeInput?.value || 28),
    overlayOpacity: Number(opacityInput?.value || 48) / 100,
    zoom: 1.0,
    baseScale: 1.0,
    naturalW: 1000,
    naturalH: 700,
    isDrawing: false,
    currentStroke: null,
    activePolygonPoints: [],
    mousePos: null,
    activeRegionId: 1,
    // Serializable geometry state
    regions: [
      { id: 1, name: "Main Wall", colorIdx: 0, strokes: [], polygons: [] },
    ],
    undoStack: [],
    redoStack: [],
  };

  const roomImg = new Image();
  roomImg.crossOrigin = "anonymous";
  roomImg.src = cfg.imageUrl;

  function cloneRegions(regions) {
    return JSON.parse(JSON.stringify(regions));
  }

  function pushHistory() {
    state.undoStack.push({
      regions: cloneRegions(state.regions),
      activeRegionId: state.activeRegionId,
    });
    if (state.undoStack.length > 40) state.undoStack.shift();
    state.redoStack = [];
    updateHistoryButtons();
  }

  function updateHistoryButtons() {
    const undoBtn = document.getElementById("toolUndo");
    const redoBtn = document.getElementById("toolRedo");
    if (undoBtn) undoBtn.disabled = state.undoStack.length === 0;
    if (redoBtn) redoBtn.disabled = state.redoStack.length === 0;
  }

  function getActiveRegion() {
    let reg = state.regions.find((r) => r.id === state.activeRegionId);
    if (!reg) {
      reg = state.regions[0];
      state.activeRegionId = reg.id;
    }
    return reg;
  }

  function computeBaseScale() {
    const maxW = Math.max(320, stageEl.clientWidth - 48);
    const maxH = Math.max(320, window.innerHeight - 230);
    const scaleW = maxW / state.naturalW;
    const scaleH = maxH / state.naturalH;
    state.baseScale = Math.min(1, scaleW, scaleH);
  }

  function applyCanvasDisplaySize() {
    const displayW = Math.round(state.naturalW * state.baseScale * state.zoom);
    const displayH = Math.round(state.naturalH * state.baseScale * state.zoom);
    baseCanvas.style.width = `${displayW}px`;
    baseCanvas.style.height = `${displayH}px`;
    overlayCanvas.style.width = `${displayW}px`;
    overlayCanvas.style.height = `${displayH}px`;
    if (zoomBadgeEl) {
      zoomBadgeEl.textContent = `${Math.round(state.zoom * 100)}%`;
    }
  }

  function getCanvasCoords(evt) {
    const rect = overlayCanvas.getBoundingClientRect();
    const scaleX = overlayCanvas.width / rect.width;
    const scaleY = overlayCanvas.height / rect.height;
    return {
      x: Math.max(0, Math.min(overlayCanvas.width, (evt.clientX - rect.left) * scaleX)),
      y: Math.max(0, Math.min(overlayCanvas.height, (evt.clientY - rect.top) * scaleY)),
    };
  }

  function renderRegionToContext(ctx, region, fillStyle, strokeMode = false) {
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    // Draw polygons
    for (const poly of region.polygons) {
      if (poly.points.length < 3) continue;
      ctx.beginPath();
      ctx.moveTo(poly.points[0].x, poly.points[0].y);
      for (let i = 1; i < poly.points.length; i++) {
        ctx.lineTo(poly.points[i].x, poly.points[i].y);
      }
      ctx.closePath();
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = fillStyle;
      ctx.fill();
      if (strokeMode) {
        ctx.lineWidth = 2.5;
        ctx.strokeStyle = "#252525";
        ctx.stroke();
      }
    }

    // Draw brush & eraser strokes
    for (const stroke of region.strokes) {
      if (!stroke.points.length) continue;
      ctx.beginPath();
      ctx.moveTo(stroke.points[0].x, stroke.points[0].y);
      for (let i = 1; i < stroke.points.length; i++) {
        ctx.lineTo(stroke.points[i].x, stroke.points[i].y);
      }
      if (stroke.points.length === 1) {
        ctx.lineTo(stroke.points[0].x + 0.1, stroke.points[0].y + 0.1);
      }
      ctx.lineWidth = stroke.size;
      if (stroke.mode === "erase") {
        ctx.globalCompositeOperation = "destination-out";
        ctx.strokeStyle = "rgba(0,0,0,1)";
      } else {
        ctx.globalCompositeOperation = "source-over";
        ctx.strokeStyle = fillStyle;
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function renderOverlay() {
    overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);

    // Render each region onto temporary canvas so overlapping brush strokes have uniform opacity
    const temp = document.createElement("canvas");
    temp.width = overlayCanvas.width;
    temp.height = overlayCanvas.height;
    const tCtx = temp.getContext("2d");

    for (const region of state.regions) {
      const col = REGION_COLORS[region.colorIdx % REGION_COLORS.length];
      tCtx.clearRect(0, 0, temp.width, temp.height);
      renderRegionToContext(tCtx, region, col.hex, false);

      overlayCtx.save();
      overlayCtx.globalAlpha = state.overlayOpacity;
      overlayCtx.drawImage(temp, 0, 0);
      overlayCtx.restore();

      // Draw crisp polygon outlines
      overlayCtx.save();
      overlayCtx.lineWidth = 2;
      overlayCtx.strokeStyle = region.id === state.activeRegionId ? "#252525" : "rgba(37,37,37,0.5)";
      for (const poly of region.polygons) {
        if (poly.points.length < 3) continue;
        overlayCtx.beginPath();
        overlayCtx.moveTo(poly.points[0].x, poly.points[0].y);
        for (let i = 1; i < poly.points.length; i++) {
          overlayCtx.lineTo(poly.points[i].x, poly.points[i].y);
        }
        overlayCtx.closePath();
        overlayCtx.stroke();
      }
      overlayCtx.restore();
    }

    // Draw in-progress polygon
    if (state.tool === "polygon" && state.activePolygonPoints.length > 0) {
      overlayCtx.save();
      overlayCtx.beginPath();
      overlayCtx.moveTo(state.activePolygonPoints[0].x, state.activePolygonPoints[0].y);
      for (let i = 1; i < state.activePolygonPoints.length; i++) {
        overlayCtx.lineTo(state.activePolygonPoints[i].x, state.activePolygonPoints[i].y);
      }
      if (state.mousePos) {
        overlayCtx.lineTo(state.mousePos.x, state.mousePos.y);
      }
      overlayCtx.strokeStyle = "#C77B5A";
      overlayCtx.lineWidth = 2.5;
      overlayCtx.setLineDash([6, 4]);
      overlayCtx.stroke();
      overlayCtx.setLineDash([]);

      state.activePolygonPoints.forEach((pt, idx) => {
        overlayCtx.beginPath();
        overlayCtx.arc(pt.x, pt.y, idx === 0 ? 7 : 5, 0, Math.PI * 2);
        overlayCtx.fillStyle = idx === 0 ? "#C77B5A" : "#FFFFFF";
        overlayCtx.fill();
        overlayCtx.lineWidth = 2;
        overlayCtx.strokeStyle = "#252525";
        overlayCtx.stroke();
      });
      overlayCtx.restore();
    }

    // Draw brush/eraser cursor preview
    if ((state.tool === "brush" || state.tool === "eraser") && state.mousePos) {
      overlayCtx.save();
      overlayCtx.beginPath();
      overlayCtx.arc(state.mousePos.x, state.mousePos.y, state.brushSize / 2, 0, Math.PI * 2);
      overlayCtx.strokeStyle = state.tool === "eraser" ? "#dc3545" : "#252525";
      overlayCtx.lineWidth = 1.5;
      overlayCtx.stroke();
      overlayCtx.restore();
    }
  }

  function buildCombinedMaskDataUrl() {
    maskCtx.clearRect(0, 0, maskCanvas.width, maskCanvas.height);
    const temp = document.createElement("canvas");
    temp.width = maskCanvas.width;
    temp.height = maskCanvas.height;
    const tCtx = temp.getContext("2d");

    // Encode region index into RGB (R=region.id, G=255, B=255) and alpha=255 so both unified & per-region masking work
    for (const region of state.regions) {
      tCtx.clearRect(0, 0, temp.width, temp.height);
      const rVal = Math.min(254, Math.max(1, region.id));
      renderRegionToContext(tCtx, region, `rgb(${rVal}, 255, 255)`, false);
      maskCtx.drawImage(temp, 0, 0);
    }
    return maskCanvas.toDataURL("image/png");
  }

  function renderSideLists() {
    if (regionCountEl) {
      regionCountEl.textContent = String(state.regions.length);
    }

    if (regionListEl) {
      regionListEl.innerHTML = "";
      state.regions.forEach((reg) => {
        const col = REGION_COLORS[reg.colorIdx % REGION_COLORS.length];
        const isActive = reg.id === state.activeRegionId;
        const item = document.createElement("div");
        item.className = `d-flex align-items-center justify-content-between p-2 rounded-3 mb-2 border ${
          isActive ? "border-dark bg-light" : "border-light-subtle"
        }`;
        item.innerHTML = `
          <div class="d-flex align-items-center gap-2 flex-grow-1" style="cursor:pointer">
            <span class="rounded-circle d-inline-block" style="width:14px;height:14px;background:${col.hex};border:1px solid #252525;"></span>
            <div>
              <div class="small fw-semibold">${reg.name}</div>
              <div class="text-muted" style="font-size:0.72rem">${reg.polygons.length} polygon(s), ${reg.strokes.length} stroke(s)</div>
            </div>
          </div>
          <div class="d-flex gap-1">
            ${
              state.regions.length > 1
                ? `<button type="button" class="btn btn-sm btn-outline-danger py-0 px-1" title="Delete region"><i class="bi bi-trash"></i></button>`
                : ""
            }
          </div>`;
        item.querySelector(".flex-grow-1").addEventListener("click", () => {
          state.activeRegionId = reg.id;
          renderSideLists();
          renderOverlay();
        });
        const delBtn = item.querySelector("button");
        if (delBtn) {
          delBtn.addEventListener("click", () => {
            pushHistory();
            state.regions = state.regions.filter((r) => r.id !== reg.id);
            if (state.activeRegionId === reg.id) {
              state.activeRegionId = state.regions[0].id;
            }
            renderSideLists();
            renderOverlay();
          });
        }
        regionListEl.appendChild(item);
      });
    }

    if (polyListEl) {
      const reg = getActiveRegion();
      polyListEl.innerHTML = "";
      if (!reg.polygons.length) {
        polyListEl.innerHTML = `<div class="text-muted small">No polygons on ${reg.name} yet.</div>`;
      } else {
        reg.polygons.forEach((poly, idx) => {
          const row = document.createElement("div");
          row.className = "d-flex align-items-center justify-content-between py-1 px-2 border rounded-2 mb-1 small";
          row.innerHTML = `
            <span>Polygon #${idx + 1} (${poly.points.length} pts)</span>
            <button type="button" class="btn btn-sm btn-link text-danger p-0">Remove</button>`;
          row.querySelector("button").addEventListener("click", () => {
            pushHistory();
            reg.polygons.splice(idx, 1);
            renderSideLists();
            renderOverlay();
          });
          polyListEl.appendChild(row);
        });
      }
    }
  }

  function completeActivePolygon() {
    if (state.activePolygonPoints.length < 3) {
      state.activePolygonPoints = [];
      if (finishPolyBtn) finishPolyBtn.classList.add("d-none");
      renderOverlay();
      return;
    }
    pushHistory();
    const reg = getActiveRegion();
    reg.polygons.push({ points: [...state.activePolygonPoints] });
    state.activePolygonPoints = [];
    if (finishPolyBtn) finishPolyBtn.classList.add("d-none");
    renderSideLists();
    renderOverlay();
  }

  function setTool(toolName) {
    if (state.tool === "polygon" && toolName !== "polygon" && state.activePolygonPoints.length >= 3) {
      completeActivePolygon();
    } else if (toolName !== "polygon") {
      state.activePolygonPoints = [];
      if (finishPolyBtn) finishPolyBtn.classList.add("d-none");
    }
    state.tool = toolName;
    document.querySelectorAll("[data-tool]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-tool") === toolName);
    });
    renderOverlay();
  }

  // Event bindings
  overlayCanvas.addEventListener("pointerdown", (evt) => {
    const pt = getCanvasCoords(evt);
    if (state.tool === "polygon") {
      // Snap close if clicking near starting point
      if (state.activePolygonPoints.length >= 3) {
        const first = state.activePolygonPoints[0];
        const dist = Math.hypot(pt.x - first.x, pt.y - first.y);
        if (dist <= 16) {
          completeActivePolygon();
          return;
        }
      }
      state.activePolygonPoints.push(pt);
      if (finishPolyBtn) {
        finishPolyBtn.classList.toggle("d-none", state.activePolygonPoints.length < 3);
      }
      renderOverlay();
      return;
    }

    pushHistory();
    state.isDrawing = true;
    const reg = getActiveRegion();
    state.currentStroke = {
      mode: state.tool === "eraser" ? "erase" : "draw",
      size: state.brushSize,
      points: [pt],
    };
    reg.strokes.push(state.currentStroke);
    renderOverlay();
  });

  overlayCanvas.addEventListener("pointermove", (evt) => {
    const pt = getCanvasCoords(evt);
    state.mousePos = pt;
    if (state.isDrawing && state.currentStroke) {
      const last = state.currentStroke.points[state.currentStroke.points.length - 1];
      if (!last || Math.hypot(pt.x - last.x, pt.y - last.y) >= 2) {
        state.currentStroke.points.push(pt);
      }
    }
    renderOverlay();
  });

  window.addEventListener("pointerup", () => {
    if (state.isDrawing) {
      state.isDrawing = false;
      state.currentStroke = null;
      renderSideLists();
    }
  });

  overlayCanvas.addEventListener("dblclick", () => {
    if (state.tool === "polygon" && state.activePolygonPoints.length >= 3) {
      completeActivePolygon();
    }
  });

  overlayCanvas.addEventListener("mouseleave", () => {
    state.mousePos = null;
    renderOverlay();
  });

  // Toolbar controls
  document.querySelectorAll("[data-tool]").forEach((btn) => {
    btn.addEventListener("click", () => setTool(btn.getAttribute("data-tool")));
  });

  document.getElementById("toolUndo")?.addEventListener("click", () => {
    if (!state.undoStack.length) return;
    state.redoStack.push({
      regions: cloneRegions(state.regions),
      activeRegionId: state.activeRegionId,
    });
    const prev = state.undoStack.pop();
    state.regions = prev.regions;
    state.activeRegionId = prev.activeRegionId;
    updateHistoryButtons();
    renderSideLists();
    renderOverlay();
  });

  document.getElementById("toolRedo")?.addEventListener("click", () => {
    if (!state.redoStack.length) return;
    state.undoStack.push({
      regions: cloneRegions(state.regions),
      activeRegionId: state.activeRegionId,
    });
    const next = state.redoStack.pop();
    state.regions = next.regions;
    state.activeRegionId = next.activeRegionId;
    updateHistoryButtons();
    renderSideLists();
    renderOverlay();
  });

  document.getElementById("toolClear")?.addEventListener("click", () => {
    pushHistory();
    state.regions.forEach((r) => {
      r.strokes = [];
      r.polygons = [];
    });
    state.activePolygonPoints = [];
    if (finishPolyBtn) finishPolyBtn.classList.add("d-none");
    renderSideLists();
    renderOverlay();
    window.VisualizerApp.showToast("Wall selections cleared.", "info");
  });

  document.getElementById("toolZoomIn")?.addEventListener("click", () => {
    state.zoom = Math.min(2.5, +(state.zoom + 0.2).toFixed(2));
    applyCanvasDisplaySize();
  });

  document.getElementById("toolZoomOut")?.addEventListener("click", () => {
    state.zoom = Math.max(0.5, +(state.zoom - 0.2).toFixed(2));
    applyCanvasDisplaySize();
  });

  document.getElementById("toolReset")?.addEventListener("click", () => {
    state.zoom = 1.0;
    computeBaseScale();
    applyCanvasDisplaySize();
  });

  finishPolyBtn?.addEventListener("click", completeActivePolygon);

  document.getElementById("addWallRegionBtn")?.addEventListener("click", () => {
    pushHistory();
    const nextId = state.regions.reduce((m, r) => Math.max(m, r.id), 0) + 1;
    state.regions.push({
      id: nextId,
      name: `Wall Region ${nextId}`,
      colorIdx: (nextId - 1) % REGION_COLORS.length,
      strokes: [],
      polygons: [],
    });
    state.activeRegionId = nextId;
    renderSideLists();
    renderOverlay();
  });

  brushSizeInput?.addEventListener("input", () => {
    state.brushSize = Number(brushSizeInput.value);
    if (brushSizeVal) brushSizeVal.textContent = `${state.brushSize}px`;
  });

  opacityInput?.addEventListener("input", () => {
    const pct = Number(opacityInput.value);
    state.overlayOpacity = pct / 100;
    if (opacityVal) opacityVal.textContent = `${pct}%`;
    renderOverlay();
  });

  async function saveSelection(redirectAfter = false) {
    if (state.activePolygonPoints.length >= 3) {
      completeActivePolygon();
    }
    const totalSelections = state.regions.reduce(
      (acc, r) => acc + r.strokes.length + r.polygons.length,
      0
    );
    if (totalSelections === 0) {
      window.VisualizerApp.showToast(
        "Please paint or outline at least one wall area before continuing.",
        "warning"
      );
      return;
    }

    const maskDataUrl = buildCombinedMaskDataUrl();
    const saveBtn = document.getElementById("saveSelectionBtn");
    const contBtn = document.getElementById("continueStudioBtn");
    if (saveBtn) saveBtn.disabled = true;
    if (contBtn) contBtn.disabled = true;

    try {
      const res = await fetch(cfg.saveUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": window.VisualizerApp.getCsrfToken(),
        },
        body: JSON.stringify({
          selection: {
            imageWidth: state.naturalW,
            imageHeight: state.naturalH,
            regions: state.regions,
          },
          mask_data_url: maskDataUrl,
        }),
      });
      const data = await res.json();
      if (!data.ok) {
        window.VisualizerApp.showToast(data.error || "Could not save selection.", "danger");
        return;
      }
      window.VisualizerApp.showToast("Wall selection saved cleanly!", "success");
      if (redirectAfter && data.next_url) {
        window.location.href = data.next_url;
      }
    } catch (err) {
      window.VisualizerApp.showToast("Network error while saving selection.", "danger");
    } finally {
      if (saveBtn) saveBtn.disabled = false;
      if (contBtn) contBtn.disabled = false;
    }
  }

  document.getElementById("saveSelectionBtn")?.addEventListener("click", () => saveSelection(false));
  document.getElementById("continueStudioBtn")?.addEventListener("click", () => saveSelection(true));

  roomImg.onload = () => {
    state.naturalW = roomImg.naturalWidth;
    state.naturalH = roomImg.naturalHeight;

    [baseCanvas, overlayCanvas, maskCanvas].forEach((c) => {
      c.width = state.naturalW;
      c.height = state.naturalH;
    });

    baseCtx.drawImage(roomImg, 0, 0);

    // Load previously saved regions if editing an existing project
    if (cfg.initialSelection && Array.isArray(cfg.initialSelection.regions) && cfg.initialSelection.regions.length > 0) {
      state.regions = cfg.initialSelection.regions;
      state.activeRegionId = state.regions[0].id;
    }

    computeBaseScale();
    applyCanvasDisplaySize();
    updateHistoryButtons();
    renderSideLists();
    renderOverlay();
  };

  window.addEventListener("resize", () => {
    computeBaseScale();
    applyCanvasDisplaySize();
  });
})();
