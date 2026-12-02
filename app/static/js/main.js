/**
 * Global Utilities for Smart Wall Paint Visualizer
 */
(function () {
  window.VisualizerApp = {
    getCsrfToken() {
      const meta = document.querySelector('meta[name="csrf-token"]');
      return meta ? meta.getAttribute("content") : "";
    },

    showToast(message, type = "dark") {
      const container = document.getElementById("toastContainer");
      if (!container) return;
      const el = document.createElement("div");
      const bgMap = {
        success: "bg-success text-white",
        danger: "bg-danger text-white",
        warning: "bg-warning text-dark",
        info: "bg-dark text-white",
        dark: "bg-dark text-white",
      };
      el.className = `toast align-items-center border-0 ${bgMap[type] || "bg-dark text-white"}`;
      el.setAttribute("role", "alert");
      el.innerHTML = `
        <div class="d-flex">
          <div class="toast-body small fw-medium">${message}</div>
          <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>`;
      container.appendChild(el);
      const toast = new bootstrap.Toast(el, { delay: 3200 });
      toast.show();
      el.addEventListener("hidden.bs.toast", () => el.remove());
    },

    async toggleFavorite(payload, btnEl) {
      try {
        const res = await fetch("/api/favorites/toggle", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": this.getCsrfToken(),
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!data.ok) {
          this.showToast(data.error || "Please sign in to save favourites.", "warning");
          return;
        }
        if (btnEl) {
          const icon = btnEl.querySelector("i");
          if (data.favorited) {
            btnEl.classList.add("active");
            if (icon) {
              icon.classList.remove("bi-heart");
              icon.classList.add("bi-heart-fill", "text-danger");
            }
          } else {
            btnEl.classList.remove("active");
            if (icon) {
              icon.classList.remove("bi-heart-fill", "text-danger");
              icon.classList.add("bi-heart");
            }
          }
        }
        this.showToast(
          data.favorited
            ? `Saved "${data.label}" to favourites.`
            : `Removed "${data.label}" from favourites.`,
          "info"
        );
      } catch (err) {
        this.showToast("Could not update favourites.", "danger");
      }
    },
  };

  // Delegate favorite toggle buttons across pages
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-fav-color], [data-fav-pattern]");
    if (!btn) return;
    e.preventDefault();
    const colorId = btn.getAttribute("data-fav-color");
    const patternId = btn.getAttribute("data-fav-pattern");
    const payload = colorId ? { color_id: Number(colorId) } : { pattern_id: Number(patternId) };
    window.VisualizerApp.toggleFavorite(payload, btn);
  });
})();
