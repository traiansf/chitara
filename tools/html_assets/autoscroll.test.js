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

function page({ key = "Colind || Sursa, p. 1", store = new Map(), blocked = false,
                height = 2000, initialY = 0, paired = false,
                rowStyle = { lineHeight: "20px", fontSize: "16px", paddingTop: "0px", paddingBottom: "0px" } } = {}) {
  const document = new Element(), window = new Element();
  const toggle = new Element(), slider = new Element(), output = new Element(), status = new Element();
  const controls = new Element(), sidebarToggle = new Element();
  controls.querySelector = s => ({ ".autoscroll-toggle": toggle, input: slider,
    output, ".autoscroll-status": status })[s];
  controls.hidden = true;
  const row = { matches: () => paired };
  const song = { dataset: { songKey: key }, querySelector: () => row };
  document.querySelector = s => ({ "main[data-song-key]": song,
    ".autoscroll-controls": controls, ".sidebar-toggle": sidebarToggle })[s];
  document.documentElement = { scrollHeight: height };
  document.hidden = false;
  window.scrollY = initialY;
  window.scrollX = 0;
  window.innerHeight = 600;
  const scrolls = [];
  window.getComputedStyle = () => rowStyle;
  window.scrollTo = options => { scrolls.push(options); window.scrollY = Math.round(options.top); };
  const callbacks = new Map();
  let nextId = 0, time = 0;
  vm.runInNewContext(source, {
    document, window,
    localStorage: {
      getItem(k) { if (blocked) throw Error("storage disabled"); return store.get(k) ?? null; },
      setItem(k, v) { if (blocked) throw Error("storage disabled"); store.set(k, v); },
    },
    requestAnimationFrame(fn) { callbacks.set(++nextId, fn); return nextId; },
    cancelAnimationFrame(id) { callbacks.delete(id); },
  });
  document.fire("DOMContentLoaded");
  return { document, window, toggle, slider, output, status, controls, sidebarToggle, callbacks, store, scrolls,
    advance(ms, frameMs = 10) {
      for (let elapsed = 0; elapsed < ms; elapsed += frameMs) {
        time += frameMs;
        const batch = [...callbacks.values()];
        callbacks.clear();
        batch.forEach(fn => fn(time));
      }
    },
    speed(value) { slider.value = String(value); slider.fire("input"); },
  };
}

test("speed survives reload, is shared across lists, and is separate per song", () => {
  const store = new Map();
  const first = page({ store });
  first.speed(37);
  const reload = page({ store });
  assert.equal(reload.output.textContent, "37 px/s");
  assert.equal(reload.toggle.attributes["aria-pressed"], undefined);
  assert.equal(reload.callbacks.size, 0);
  assert.equal(page({ key: "Another song", store }).slider.value, "20");
});

test("invalid saved speeds fall back to a safe default", () => {
  for (const value of ["", "NaN", "Infinity", "-1", "0", "101", "broken"]) {
    const store = new Map([["chitara:autoscroll-speed:Colind || Sursa, p. 1", value]]);
    assert.equal(page({ store }).slider.value, "20");
  }
});

test("waits for a complete chord/lyric row, then jumps instantly from the current position", () => {
  const p = page({ initialY: 100 });
  p.toggle.fire("click");
  p.advance(1010);
  assert.equal(p.window.scrollY, 100);
  assert.equal(p.scrolls.length, 0);
  p.advance(1000);
  assert.equal(p.window.scrollY, 140);
  assert.equal(p.scrolls.length, 1);
  assert.equal(p.scrolls[0].behavior, "instant");
  p.advance(1000);
  assert.equal(p.window.scrollY, 140);
  p.toggle.fire("click");
  p.advance(5000);
  assert.equal(p.window.scrollY, 140);
  assert.equal(p.toggle.attributes["aria-pressed"], "false");
  p.toggle.fire("click");
  p.advance(1010);
  assert.equal(p.window.scrollY, 140);
  p.advance(1000);
  assert.equal(p.window.scrollY, 180);
});

test("fractional movement accumulates even at one pixel per second", () => {
  const p = page();
  p.speed(1);
  p.toggle.fire("click");
  p.advance(39910);
  assert.equal(p.window.scrollY, 0);
  assert.equal(p.scrolls.length, 0);
  p.advance(100);
  assert.equal(p.window.scrollY, 40);
  assert.equal(p.scrolls.length, 1);
});

test("speed changes immediately while running, without a second animation loop", () => {
  const p = page();
  p.toggle.fire("click");
  p.advance(1010);
  p.speed(40);
  p.advance(1000);
  assert.equal(p.window.scrollY, 40);
  p.advance(500);
  assert.equal(p.window.scrollY, 80);
  assert.equal(p.callbacks.size, 1);
});

test("measures separate lines and floating chord rows using their rendered styles", () => {
  for (const [paired, rowStyle, distance] of [
    [false, { lineHeight: "24px", fontSize: "16px", paddingTop: "0px", paddingBottom: "0px" }, 48],
    [true, { lineHeight: "22px", fontSize: "16px", paddingTop: "20px", paddingBottom: "2px" }, 44],
    [false, { lineHeight: "normal", fontSize: "20px", paddingTop: "0px", paddingBottom: "0px" }, 54],
  ]) {
    const p = page({ paired, rowStyle });
    p.speed(20);
    p.toggle.fire("click");
    p.advance(distance * 50);
    assert.equal(p.window.scrollY, 0);
    p.advance(10);
    assert.equal(p.window.scrollY, distance);
  }
});

test("fractional row heights keep their average speed across repeated jumps", () => {
  const p = page({ paired: true,
    rowStyle: { lineHeight: "20.8px", fontSize: "16px", paddingTop: "20px", paddingBottom: "0px" } });
  p.speed(100);
  p.toggle.fire("click");
  p.advance(10010);
  assert.equal(p.scrolls.length, 24);
  assert.equal(p.window.scrollY, 979);
});

test("resuming after a resize measures the new row height", () => {
  const rowStyle = { lineHeight: "20px", fontSize: "16px", paddingTop: "0px", paddingBottom: "0px" };
  const p = page({ rowStyle });
  p.toggle.fire("click");
  p.advance(1010);
  p.window.fire("resize");
  rowStyle.lineHeight = "30px";
  p.toggle.fire("click");
  p.advance(2010);
  assert.equal(p.window.scrollY, 0);
  p.advance(1000);
  assert.equal(p.window.scrollY, 60);
});

test("stops at the bottom, and does not run on a page shorter than the viewport", () => {
  const p = page({ height: 610 });
  p.toggle.fire("click");
  p.advance(410);
  assert.equal(p.window.scrollY, 0);
  p.advance(100);
  assert.equal(p.window.scrollY, 10);
  assert.equal(p.callbacks.size, 0);
  assert.equal(p.toggle.attributes["aria-pressed"], "false");
  const short = page({ height: 400 });
  short.toggle.fire("click");
  assert.equal(short.callbacks.size, 0);
});

test("manual scroll, touch, Escape, sidebar and hidden tabs pause the animation", () => {
  for (const stop of [p => p.document.fire("wheel"), p => p.document.fire("touchmove"),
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

test("using the speed slider does not pause, and denied storage does not break scrolling", () => {
  const p = page({ blocked: true });
  p.toggle.fire("click");
  p.speed(30);
  p.document.fire("keydown", { key: "ArrowUp", target: { closest() { return p.slider; } } });
  p.advance(1010);
  assert.equal(p.window.scrollY, 0);
  p.advance(500);
  assert.equal(p.window.scrollY, 40);
  assert.ok(p.status.textContent.length > 0);
  assert.equal(p.controls.hidden, false);
});
