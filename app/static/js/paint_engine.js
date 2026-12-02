/**
 * Realistic Canvas Wall Painting, Finish, Lighting & Wallpaper Engine
 * Preserves wall shadows, highlights, and plaster texture via luminance-aware compositing.
 */
window.WallPaintEngine = (function () {
  function hexToRgb(hex) {
    const clean = (hex || "#9CAF88").replace("#", "");
    if (clean.length !== 6) return [155, 175, 145];
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  }

  function clamp(v) {
    return v < 0 ? 0 : v > 255 ? 255 : v | 0;
  }

  /**
   * Build a full-resolution tiled pattern ImageData matching (width, height).
   */
  function buildPatternData(patternImg, width, height, scale = 1.0, rotationDeg = 0) {
    if (!patternImg) return null;
    const off = document.createElement("canvas");
    off.width = width;
    off.height = height;
    const ctx = off.getContext("2d");

    const tileCanvas = document.createElement("canvas");
    const tileSize = Math.max(48, Math.round(256 * scale));
    tileCanvas.width = tileSize;
    tileCanvas.height = tileSize;
    const tCtx = tileCanvas.getContext("2d");
    tCtx.drawImage(patternImg, 0, 0, tileSize, tileSize);

    const pat = ctx.createPattern(tileCanvas, "repeat");
    ctx.save();
    if (rotationDeg !== 0) {
      ctx.translate(width / 2, height / 2);
      ctx.rotate((rotationDeg * Math.PI) / 180);
      ctx.translate(-width / 2, -height / 2);
    }
    ctx.fillStyle = pat;
    ctx.fillRect(-width, -height, width * 3, height * 3);
    ctx.restore();

    return ctx.getImageData(0, 0, width, height).data;
  }

  /**
   * Render painted room onto targetCanvas at full image resolution.
   * Options:
   *  - origImg: HTMLImageElement (natural room photo)
   *  - maskImg: HTMLImageElement or null (mask PNG where R encodes region id & alpha > 0 is selected)
   *  - colorHex: primary HEX colour
   *  - regionColors: optional map { "1": "#HEX", "2": "#HEX" }
   *  - opacity: 0..1
   *  - brightness: -0.35..0.35
   *  - intensity: 0.4..1.5
   *  - finish: "Matte" | "Satin" | "Glossy"
   *  - lighting: "Natural Daylight" | "Warm Evening Light" | "Cool White Light" | "Soft Ambient Light"
   *  - patternImg: HTMLImageElement | null
   *  - patternScale: number
   *  - patternOpacity: 0..1
   *  - patternRotation: degrees
   */
  function renderToCanvas(targetCanvas, opts) {
    const {
      origImg,
      maskImg,
      colorHex = "#9CAF88",
      regionColors = {},
      opacity = 0.88,
      brightness = 0,
      intensity = 1.0,
      finish = "Matte",
      lighting = "Natural Daylight",
      patternImg = null,
      patternScale = 1.0,
      patternOpacity = 0.78,
      patternRotation = 0,
    } = opts;

    const w = origImg.naturalWidth || origImg.width;
    const h = origImg.naturalHeight || origImg.height;
    if (targetCanvas.width !== w || targetCanvas.height !== h) {
      targetCanvas.width = w;
      targetCanvas.height = h;
    }

    const ctx = targetCanvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(origImg, 0, 0, w, h);
    const frame = ctx.getImageData(0, 0, w, h);
    const px = frame.data;

    let maskData = null;
    if (maskImg) {
      const mCanvas = document.createElement("canvas");
      mCanvas.width = w;
      mCanvas.height = h;
      const mCtx = mCanvas.getContext("2d", { willReadFrequently: true });
      mCtx.drawImage(maskImg, 0, 0, w, h);
      maskData = mCtx.getImageData(0, 0, w, h).data;
    }

    const patData = patternImg ? buildPatternData(patternImg, w, h, patternScale, patternRotation) : null;
    const defaultRgb = hexToRgb(colorHex);
    const regionRgbCache = {};
    for (const [rid, rHex] of Object.entries(regionColors || {})) {
      if (rHex) regionRgbCache[rid] = hexToRgb(rHex);
    }

    // Lighting colour temperature multipliers
    let lightR = 1.0, lightG = 1.0, lightB = 1.0, lightMul = 1.0;
    if (lighting === "Warm Evening Light") {
      lightR = 1.09; lightG = 0.99; lightB = 0.83; lightMul = 0.97;
    } else if (lighting === "Cool White Light") {
      lightR = 0.92; lightG = 0.98; lightB = 1.08; lightMul = 1.02;
    } else if (lighting === "Soft Ambient Light") {
      lightR = 1.02; lightG = 0.98; lightB = 0.94; lightMul = 0.89;
    }

    // Compute average wall luminance across masked pixels so bright rooms & dark rooms both normalize naturally
    let lumSum = 0;
    let lumCount = 0;
    if (maskData) {
      for (let i = 0; i < px.length; i += 16) {
        if (maskData[i + 3] > 20) {
          lumSum += (0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]) / 255;
          lumCount++;
        }
      }
    }
    const avgWallLum = lumCount > 0 ? Math.max(0.35, Math.min(0.95, lumSum / lumCount)) : 0.82;

    for (let idx = 0, p = 0; idx < px.length; idx += 4, p++) {
      const maskAlpha = maskData ? maskData[idx + 3] / 255 : 0;
      const r0 = px[idx];
      const g0 = px[idx + 1];
      const b0 = px[idx + 2];

      let outR = r0;
      let outG = g0;
      let outB = b0;

      if (maskAlpha > 0.02) {
        const regId = String(maskData[idx]);
        const targetRgb = regionRgbCache[regId] || defaultRgb;

        // Relative luminance preserves realistic architectural shadows & corner AO
        const lum = (0.299 * r0 + 0.587 * g0 + 0.114 * b0) / 255;
        const relShadow = Math.max(0.18, Math.min(1.22, lum / avgWallLum));
        // Soften shadow contrast slightly for realistic interior paint coverage
        const shadowFactor = 0.25 + 0.75 * relShadow;

        // Intensity adjusts saturation & vividness of target paint
        const grayTarget = (targetRgb[0] + targetRgb[1] + targetRgb[2]) / 3;
        const pR = grayTarget + (targetRgb[0] - grayTarget) * intensity;
        const pG = grayTarget + (targetRgb[1] - grayTarget) * intensity;
        const pB = grayTarget + (targetRgb[2] - grayTarget) * intensity;

        let paintedR = pR * shadowFactor;
        let paintedG = pG * shadowFactor;
        let paintedB = pB * shadowFactor;

        // Apply seamless wallpaper texture if selected
        if (patData) {
          const texR = patData[idx] * shadowFactor;
          const texG = patData[idx + 1] * shadowFactor;
          const texB = patData[idx + 2] * shadowFactor;
          paintedR = paintedR * (1 - patternOpacity) + texR * patternOpacity;
          paintedG = paintedG * (1 - patternOpacity) + texG * patternOpacity;
          paintedB = paintedB * (1 - patternOpacity) + texB * patternOpacity;
        }

        // Paint Finish Simulation
        if (finish === "Satin") {
          const x = p % w;
          const sheen = Math.max(0, Math.sin((x / w) * Math.PI)) * 12 * relShadow;
          paintedR += sheen;
          paintedG += sheen;
          paintedB += sheen;
        } else if (finish === "Glossy") {
          const x = p % w;
          const y = (p / w) | 0;
          const diag = Math.exp(-Math.pow((x / w - 0.38) + (y / h - 0.32) * 0.5, 2) * 14);
          const specular = (diag * 34 + Math.max(0, relShadow - 0.92) * 45);
          paintedR = paintedR * 1.04 + specular;
          paintedG = paintedG * 1.04 + specular;
          paintedB = paintedB * 1.04 + specular;
        }

        // Brightness slider
        const bOffset = brightness * 90;
        paintedR += bOffset;
        paintedG += bOffset;
        paintedB += bOffset;

        const blend = opacity * maskAlpha;
        outR = r0 * (1 - blend) + paintedR * blend;
        outG = g0 * (1 - blend) + paintedG * blend;
        outB = b0 * (1 - blend) + paintedB * blend;
      }

      // Apply simulated room lighting temperature globally
      px[idx] = clamp(outR * lightR * lightMul);
      px[idx + 1] = clamp(outG * lightG * lightMul);
      px[idx + 2] = clamp(outB * lightB * lightMul);
    }

    ctx.putImageData(frame, 0, 0);
  }

  function downloadCanvasPng(canvas, filename = "smart-wall-design.png") {
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, "image/png");
  }

  return {
    renderToCanvas,
    downloadCanvasPng,
  };
})();
