/**
 * Before-and-After Comparison Studio Controller
 * Supports interactive slider, side-by-side view, two-design variation comparison,
 * and full-resolution Canvas PNG download.
 */
(function () {
  const cfg = window.COMPARISON_CONFIG;
  if (!cfg) return;

  const sliderHandle = document.getElementById("baHandle");
  const afterWrap = document.getElementById("baAfterWrap");
  const baContainer = document.getElementById("baContainer");

  // Interactive draggable before-and-after slider
  if (sliderHandle && afterWrap && baContainer) {
    let dragging = false;
    function setSplit(clientX) {
      const rect = baContainer.getBoundingClientRect();
      const pct = Math.max(2, Math.min(98, ((clientX - rect.left) / rect.width) * 100));
      afterWrap.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
      sliderHandle.style.left = `${pct}%`;
    }
    // Init 50%
    afterWrap.style.clipPath = "inset(0 50% 0 0)";
    sliderHandle.style.left = "50%";

    sliderHandle.addEventListener("pointerdown", () => (dragging = true));
    baContainer.addEventListener("pointerdown", (e) => {
      dragging = true;
      setSplit(e.clientX);
    });
    window.addEventListener("pointermove", (e) => {
      if (dragging) setSplit(e.clientX);
    });
    window.addEventListener("pointerup", () => (dragging = false));
  }

  // Two-colour instant comparison canvases (Design A vs Design B)
  const canvasA = document.getElementById("compareCanvasA");
  const canvasB = document.getElementById("compareCanvasB");
  const selectA = document.getElementById("compareColorA");
  const selectB = document.getElementById("compareColorB");

  if (canvasA && canvasB && selectA && selectB) {
    const orig = new Image();
    orig.crossOrigin = "anonymous";
    let maskImg = null;

    function renderPair() {
      if (!orig.complete || !orig.naturalWidth) return;
      window.WallPaintEngine.renderToCanvas(canvasA, {
        origImg: orig,
        maskImg,
        colorHex: selectA.value,
        opacity: 0.88,
      });
      window.WallPaintEngine.renderToCanvas(canvasB, {
        origImg: orig,
        maskImg,
        colorHex: selectB.value,
        opacity: 0.88,
      });
    }

    orig.onload = () => {
      if (cfg.maskUrl) {
        const m = new Image();
        m.crossOrigin = "anonymous";
        m.onload = () => {
          maskImg = m;
          renderPair();
        };
        m.src = cfg.maskUrl;
      } else {
        renderPair();
      }
    };
    orig.src = cfg.originalUrl;

    selectA.addEventListener("change", renderPair);
    selectB.addEventListener("change", renderPair);

    document.getElementById("downloadCompareABtn")?.addEventListener("click", () => {
      window.WallPaintEngine.downloadCanvasPng(canvasA, `comparison-A-${selectA.value.replace("#", "")}.png`);
    });
    document.getElementById("downloadCompareBBtn")?.addEventListener("click", () => {
      window.WallPaintEngine.downloadCanvasPng(canvasB, `comparison-B-${selectB.value.replace("#", "")}.png`);
    });
  }

  // Export currently shown final image onto an offscreen canvas for clean PNG download
  document.getElementById("exportFinalPngBtn")?.addEventListener("click", () => {
    const afterImg = document.getElementById("baAfterImg");
    if (!afterImg || !afterImg.complete) return;
    const exportCanvas = document.createElement("canvas");
    exportCanvas.width = afterImg.naturalWidth;
    exportCanvas.height = afterImg.naturalHeight;
    exportCanvas.getContext("2d").drawImage(afterImg, 0, 0);
    window.WallPaintEngine.downloadCanvasPng(exportCanvas, `${cfg.projectSlug || "design"}-final.png`);
  });
})();
