const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "autoscroll.js"), "utf8");

class Element {
  constructor() { this.events = {}; this.attributes = {}; this.textContent = ""; }
  addEventListener(name, fn) { (this.events[name] ||= []).push(fn); }
  fire(name, event = {}) { for (const fn of this.events[name] || []) fn({ target: this, ...event }); }
  setAttribute(name, value) { this.attributes[name] = value; }
  closest() { return null; }
}

const songKey = "Colind || Sursa, p. 1";
const storageKey = "chitara:autoscroll-tempo:" + songKey;

function page({ key = songKey, store = new Map(), blocked = false, height = 2000, initialY = 0,
                lines = Array.from({ length: 20 }, (_, i) => ({ top: 332 + i * 40, beats: 4 })) } = {}) {
  const document = new Element(), window = new Element();
  const toggle = new Element(), selector = new Element(), status = new Element();
  const controls = new Element(), sidebarToggle = new Element();
  const bar = { getBoundingClientRect: () => ({ height: 60 }) };
  const options = [];
  selector.add = option => options.push(option);
  controls.querySelector = s => ({ ".autoscroll-toggle": toggle, select: selector,
    ".autoscroll-status": status })[s];
  controls.closest = () => bar;
  controls.hidden = true;
  const lyrics = lines.map(line => ({
    dataset: { beats: String(line.beats), repeatMarks: JSON.stringify(line.marks || []) },
    getBoundingClientRect: () => ({ top: line.top - window.scrollY }),
    previousElementSibling: line.chordTop === undefined ? null : {
      hasAttribute: name => name === "data-chord-row",
      getBoundingClientRect: () => ({ top: line.chordTop - window.scrollY }),
    },
  }));
  const song = { dataset: { songKey: key }, querySelectorAll: () => lyrics };
  document.querySelector = s => ({ "main[data-song-key]": song,
    ".autoscroll-controls": controls, ".sidebar-toggle": sidebarToggle })[s];
  document.documentElement = { scrollHeight: height };
  document.hidden = false;
  window.scrollY = initialY;
  window.scrollX = 0;
  window.innerHeight = 600;
  const scrolls = [];
  window.getComputedStyle = () => ({ top: "0px" });
  window.scrollTo = options => { scrolls.push(options); window.scrollY = Math.round(options.top); };
  const callbacks = new Map();
  let nextId = 0, time = 0;
  vm.runInNewContext(source, {
    document, window,
    Option: class { constructor(text, value) { this.text = text; this.value = String(value); } },
    localStorage: {
      getItem(k) { if (blocked) throw Error("storage disabled"); return store.get(k) ?? null; },
      setItem(k, v) { if (blocked) throw Error("storage disabled"); store.set(k, v); },
    },
    requestAnimationFrame(fn) { callbacks.set(++nextId, fn); return nextId; },
    cancelAnimationFrame(id) { callbacks.delete(id); },
  });
  document.fire("DOMContentLoaded");
  return { document, window, toggle, selector, options, status, controls, sidebarToggle, callbacks, scrolls,
    advance(ms, frameMs = 10) {
      for (let elapsed = 0; elapsed < ms; elapsed += frameMs) {
        time += Math.min(frameMs, ms - elapsed);
        const batch = [...callbacks.values()];
        callbacks.clear();
        batch.forEach(fn => fn(time));
      }
    },
    tempo(name) { selector.value = name; selector.fire("change"); },
  };
}

test("tempo survives reload, is shared across lists, and is separate per song", () => {
  const store = new Map();
  const first = page({ store });
  assert.deepEqual(first.options.map(option => option.text),
    ["Largo", "Adagio", "Andante", "Moderato", "Allegro", "Vivace", "Presto", "Prestissimo"]);
  assert.equal(first.selector.value, "Andante");
  first.tempo("Allegro");
  const reload = page({ store });
  assert.equal(reload.selector.value, "Allegro");
  assert.equal(reload.callbacks.size, 0);
  assert.equal(page({ key: "Another song", store }).selector.value, "Andante");
});

test("saved BPM maps to the nearest named tempo, while invalid data uses Andante", () => {
  const store = new Map([[storageKey, "150"]]);
  assert.equal(page({ store }).selector.value, "Vivace");
  for (const value of ["", "NaN", "Infinity", "-1", "0", "245", "101", "broken"]) {
    const store = new Map([[storageKey, value], ["chitara:autoscroll-speed:" + songKey, "40"]]);
    assert.equal(page({ store }).selector.value, "Andante");
  }
});

test("lines with more beats wait longer before moving to the next lyric", () => {
  const p = page({ lines: [{ top: 332, beats: 2 }, { top: 372, beats: 6 },
    { top: 413, beats: 4 }] });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(1000);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
  assert.equal(p.scrolls[0].behavior, "instant");
  p.advance(2990);
  assert.equal(p.scrolls.length, 1);
  p.advance(10);
  assert.equal(p.window.scrollY, 81);
});

test("the first screen stays put until reading passes the middle of the visible song", () => {
  const p = page({ lines: [64, 160, 260, 332, 372, 450].map(top => ({ top, beats: 2 })) });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(4000);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
  p.advance(1000);
  assert.equal(p.window.scrollY, 118);
});

test("a subdivided measure can advance in less than a beat", () => {
  const p = page({ lines: [{ top: 332, beats: 0.5 }, { top: 372, beats: 2 }] });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(250);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
});

test("changing tempo preserves elapsed beats in the current line", () => {
  const p = page();
  p.tempo("Moderato");
  p.toggle.fire("click");
  p.advance(610);
  p.tempo("Allegro");
  p.advance(1490);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
  assert.equal(p.callbacks.size, 1);
});

test("jumps to the chord row when chords sit on a separate line", () => {
  const p = page({ lines: [{ top: 350, chordTop: 332, beats: 4 },
    { top: 422, chordTop: 404, beats: 4 }] });
  p.toggle.fire("click");
  p.advance(3010);
  assert.equal(p.window.scrollY, 72);
});

test("measures each lyric position including gaps and fractional row heights", () => {
  const p = page({ lines: [{ top: 332, beats: 4 }, { top: 372.8, beats: 4 },
    { top: 458.6, beats: 4 }, { top: 499.4, beats: 4 }] });
  p.toggle.fire("click");
  p.advance(9010);
  assert.deepEqual(p.scrolls.map(s => Number(s.top.toFixed(1))), [40.8, 126.6, 167.4]);
});

test("resuming from the current scroll position measures the latest layout", () => {
  const lines = [{ top: 332, beats: 2 }, { top: 650, beats: 2 },
    { top: 690, beats: 2 }];
  const p = page({ lines, initialY: 320 });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(410);
  p.window.fire("resize");
  lines[2].top = 712;
  p.toggle.fire("click");
  p.advance(1010);
  assert.equal(p.window.scrollY, 380);
});

test("centres the first lyric when it starts below the screen", () => {
  const p = page({ lines: [{ top: 700, beats: 4 }, { top: 744, beats: 4 }] });
  p.toggle.fire("click");
  assert.equal(p.window.scrollY, 368);
  p.advance(3010);
  assert.equal(p.window.scrollY, 412);
});

test("stops at the bottom, and does not run on a short page or a song without lyrics", () => {
  const p = page({ height: 610, lines: [{ top: 332, beats: 4 }, { top: 372, beats: 4 }] });
  p.toggle.fire("click");
  p.advance(6010);
  assert.equal(p.window.scrollY, 10);
  assert.equal(p.callbacks.size, 0);
  assert.equal(p.toggle.attributes["aria-pressed"], "false");
  const short = page({ height: 400 });
  short.toggle.fire("click");
  assert.equal(short.callbacks.size, 0);
  assert.equal(page({ lines: [] }).controls.hidden, true);
});

test("leaves the last line at the reading point when there is content below it", () => {
  const p = page({ lines: [{ top: 332, beats: 4 }, { top: 372, beats: 4 }] });
  p.toggle.fire("click");
  p.advance(6010);
  assert.deepEqual(p.scrolls.map(s => s.top), [40]);
  assert.equal(p.callbacks.size, 0);
});

test("pause, manual scroll, touch, Escape, sidebar and hidden tabs stop the animation", () => {
  for (const stop of [p => p.toggle.fire("click"), p => p.document.fire("wheel"), p => p.document.fire("touchmove"),
    p => p.document.fire("keydown", { key: "Escape" }), p => p.sidebarToggle.fire("click"),
    p => { p.document.hidden = true; p.document.fire("visibilitychange"); },
    p => p.window.fire("pagehide"), p => p.window.fire("resize"),
    p => { p.window.scrollY = 300; p.advance(10); }]) {
    const p = page();
    p.toggle.fire("click");
    stop(p);
    assert.equal(p.callbacks.size, 0);
    assert.equal(p.toggle.attributes["aria-pressed"], "false");
  }
});

test("using the tempo selector works while playing and with storage disabled", () => {
  const p = page({ blocked: true });
  p.toggle.fire("click");
  p.tempo("Allegro");
  p.document.fire("keydown", { key: "ArrowUp", target: { closest() { return p.selector; } } });
  p.advance(2000);
  assert.equal(p.window.scrollY, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
  assert.ok(p.status.textContent.length > 0);
  assert.equal(p.controls.hidden, false);
});

test("holds the page for a repeated stanza and resumes the same pass after pause", () => {
  const p = page({ lines: [{ top: 332, beats: 2, marks: [[0, 0]] },
    { top: 372, beats: 2, marks: [[2, 2]] }, { top: 412, beats: 2 }] });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(2010);
  assert.deepEqual(p.scrolls.map(s => s.top), [40]);
  p.advance(400);
  p.toggle.fire("click");
  p.advance(5000);
  p.toggle.fire("click");
  p.advance(610);
  assert.equal(p.window.scrollY, 40);
  p.advance(1000);
  assert.deepEqual(p.scrolls.map(s => s.top), [40, 80]);
});

test("a repeat that starts mid-line adds time only for the marked beats", () => {
  const p = page({ lines: [{ top: 332, beats: 4, marks: [[2, 0], [4, 3]] },
    { top: 372, beats: 2 }] });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(4000);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
});

test("the inner repeat is played on each pass through the outer repeat", () => {
  const p = page({ lines: [{ top: 332, beats: 4, marks: [[0, 0], [2, 0], [4, 2], [4, 2]] },
    { top: 372, beats: 2 }] });
  p.tempo("Allegro");
  p.toggle.fire("click");
  p.advance(6000);
  assert.equal(p.scrolls.length, 0);
  p.advance(10);
  assert.equal(p.window.scrollY, 40);
});
