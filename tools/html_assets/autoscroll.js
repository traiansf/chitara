// Each song keeps its own speed, shared by the main site and every list.
(function () {
  "use strict";
  document.addEventListener("DOMContentLoaded", () => {
    const song = document.querySelector("main[data-song-key]");
    const controls = document.querySelector(".autoscroll-controls");
    if (!song || !controls) return;
    const toggle = controls.querySelector(".autoscroll-toggle");
    const slider = controls.querySelector("input");
    const output = controls.querySelector("output");
    const status = controls.querySelector(".autoscroll-status");
    const storageKey = "chitara:autoscroll-speed:" + song.dataset.songKey;
    let speed = 20;
    try {
      const saved = Number(localStorage.getItem(storageKey));
      if (Number.isFinite(saved) && saved >= 1 && saved <= 100) speed = Math.round(saved);
    } catch (_) { /* The controls also work with browser storage disabled. */ }
    let running = false, frame = null, lastTime = null, position = 0, lastWritten = 0;

    const showSpeed = () => {
      slider.value = String(speed);
      output.textContent = speed + " px/s";
      slider.setAttribute("aria-valuetext", speed + " pixeli pe secundă");
    };
    const stop = () => {
      running = false;
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null;
      lastTime = null;
      toggle.textContent = "▶ Derulare automată";
      toggle.setAttribute("aria-pressed", "false");
    };
    const bottom = () => Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const tick = (time) => {
      if (!running) return;
      // Stop if the reader moves the scrollbar manually between frames.
      if (Math.abs(window.scrollY - lastWritten) > 2) { stop(); return; }
      if (lastTime !== null) position += speed * Math.min(time - lastTime, 100) / 1000;
      lastTime = time;
      position = Math.min(position, bottom());
      window.scrollTo({ top: position, left: window.scrollX, behavior: "instant" });
      lastWritten = window.scrollY;
      if (position >= bottom()) { stop(); return; }
      frame = requestAnimationFrame(tick);
    };
    toggle.addEventListener("click", () => {
      if (running) { stop(); return; }
      if (window.scrollY >= bottom()) return;
      running = true;
      position = lastWritten = window.scrollY;
      lastTime = null;
      toggle.textContent = "⏸ Pauză";
      toggle.setAttribute("aria-pressed", "true");
      frame = requestAnimationFrame(tick);
    });
    slider.addEventListener("input", () => {
      const value = Number(slider.value);
      if (!Number.isFinite(value)) return;
      speed = Math.max(1, Math.min(100, Math.round(value)));
      showSpeed();
      try {
        localStorage.setItem(storageKey, String(speed));
        status.textContent = "";
      } catch (_) {
        status.textContent = "Viteza nu poate fi salvată în acest browser.";
      }
    });
    for (const event of ["wheel", "touchmove"]) {
      document.addEventListener(event, (e) => {
        if (!e.target.closest(".autoscroll-controls, .sidebar")) stop();
      }, { passive: true });
    }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" || (!e.target.closest("input, button, select, textarea") &&
          [" ", "ArrowDown", "ArrowUp", "PageDown", "PageUp", "Home", "End"].includes(e.key))) stop();
    });
    document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
    const sidebarToggle = document.querySelector(".sidebar-toggle");
    if (sidebarToggle) sidebarToggle.addEventListener("click", stop);
    window.addEventListener("pagehide", stop);
    window.addEventListener("resize", stop);
    showSpeed();
    controls.hidden = false;
    document.body.classList.add("has-autoscroll");
  });
}());
