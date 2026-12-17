// Each song keeps its tempo, shared by the main site and every list.
(function () {
  "use strict";
  const TEMPOS = {
    Largo: 50, Adagio: 65, Andante: 80, Moderato: 100,
    Allegro: 120, Vivace: 155, Presto: 185, Prestissimo: 210,
  };
  const tempoNames = Object.keys(TEMPOS);

  function restoredTempo(saved) {
    if (tempoNames.includes(saved)) return saved;
    const bpm = Number(saved);
    if (bpm < 40 || bpm > 240 || bpm % 5 !== 0) return "Andante";
    return tempoNames.reduce((nearest, name) =>
      Math.abs(TEMPOS[name] - bpm) < Math.abs(TEMPOS[nearest] - bpm) ? name : nearest);
  }

  function playbackOrder(rows) {
    const order = [], starts = [];
    for (const [index, line] of rows.entries()) {
      const rowBeats = Number(line.dataset.beats || 0);
      const marks = JSON.parse(line.dataset.repeatMarks || "[]");
      let played = 0;
      const addPart = (end) => {
        if (end > played) order.push({ line, index, beats: end - played });
        played = end;
      };
      for (const [offset, count] of marks) {
        addPart(offset);
        if (count === 0) {
          starts.push(order.length);
        } else if (starts.length) {
          const passage = order.slice(starts.pop());
          if (!passage.length) continue;
          for (let pass = 1; pass < count; pass++) order.push(...passage);
        }
      }
      addPart(rowBeats);
    }
    return order;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const song = document.querySelector("main[data-song-key]");
    const controls = document.querySelector(".autoscroll-controls");
    if (!song || !controls) return;
    const rows = [...song.querySelectorAll(".song-body [data-beats], .song-body [data-repeat-marks]")];
    const timedLines = rows.filter(line => Number(line.dataset.beats) > 0);
    if (!timedLines.length) return;
    const order = playbackOrder(rows);
    const toggle = controls.querySelector(".autoscroll-toggle");
    const selector = controls.querySelector("select");
    const status = controls.querySelector(".autoscroll-status");
    const bar = controls.closest(".song-controls");
    const storageKey = "chitara:autoscroll-tempo:" + song.dataset.songKey;
    for (const name of tempoNames) selector.add(new Option(name, name));
    let tempo = "Andante";
    try {
      tempo = restoredTempo(localStorage.getItem(storageKey));
    } catch (_) { /* The controls also work with browser storage disabled. */ }
    let running = false, paused = false, frame = null, lastTime = null, lastWritten = 0;
    let cursor = 0, beats = 0, farthestLine = 0;

    const stop = () => {
      running = false;
      paused = false;
      if (frame !== null) cancelAnimationFrame(frame);
      frame = null;
      lastTime = null;
      toggle.textContent = "▶ Derulare automată";
      toggle.setAttribute("aria-pressed", "false");
    };
    const bottom = () => Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const clearance = () => (parseFloat(window.getComputedStyle(bar).top) || 0) +
      bar.getBoundingClientRect().height + 4;
    const readingPoint = () => (Math.min(clearance(), window.innerHeight) + window.innerHeight) / 2;
    const lineTop = (line) => {
      const chords = line.previousElementSibling;
      const start = chords?.hasAttribute("data-chord-row") ? chords : line;
      return window.scrollY + start.getBoundingClientRect().top;
    };
    const moveForward = (line) => {
      const top = Math.min(bottom(), lineTop(line) - readingPoint());
      if (top <= window.scrollY) return;
      window.scrollTo({ top, left: window.scrollX, behavior: "instant" });
      lastWritten = window.scrollY;
    };
    const tick = (time) => {
      if (!running) return;
      // Stop if the reader moves the scrollbar manually between frames.
      if (Math.abs(window.scrollY - lastWritten) > 2) { stop(); return; }
      if (lastTime !== null) beats += TEMPOS[tempo] * Math.min(time - lastTime, 100) / 60000;
      lastTime = time;
      const current = order[cursor];
      if (beats + 1e-6 >= current.beats) {
        beats = Math.max(0, beats - current.beats);
        const next = order[++cursor];
        if (!next) { stop(); return; }
        // Repeated lines consume their beats without repositioning the page.
        if (next.index > farthestLine) {
          farthestLine = next.index;
          moveForward(next.line);
        }
      }
      frame = requestAnimationFrame(tick);
    };
    toggle.addEventListener("click", () => {
      if (running) {
        stop();
        paused = true;
        return;
      }
      const resume = paused && Math.abs(window.scrollY - lastWritten) <= 2;
      if (!resume && window.scrollY >= bottom()) return;
      running = true;
      if (!resume) {
        const first = timedLines[0];
        const firstOffset = lineTop(first) - window.scrollY;
        const line = firstOffset >= clearance() ? first :
          (timedLines.findLast(row => lineTop(row) <= window.scrollY + readingPoint()) || first);
        cursor = order.findIndex(part => part.line === line);
        farthestLine = order[cursor].index;
        beats = 0;
        if (firstOffset >= window.innerHeight) moveForward(first);
        lastWritten = window.scrollY;
      }
      lastTime = null;
      toggle.textContent = "⏸ Pauză";
      toggle.setAttribute("aria-pressed", "true");
      frame = requestAnimationFrame(tick);
    });
    selector.addEventListener("change", () => {
      if (!tempoNames.includes(selector.value)) return;
      tempo = selector.value;
      try {
        localStorage.setItem(storageKey, tempo);
        status.textContent = "";
      } catch (_) {
        status.textContent = "Tempo-ul nu poate fi salvat în acest browser.";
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
    selector.value = tempo;
    controls.hidden = false;
  });
}());
