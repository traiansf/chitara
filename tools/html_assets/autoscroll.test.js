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
                height = 2000, initialY = 0 } = {}) {
  const document = new Element(), window = new Element();
  const toggle = new Element(), slider = new Element(), output = new Element(), status = new Element();
  const controls = new Element(), sidebarToggle = new Element();
  controls.querySelector = s => ({ ".autoscroll-toggle": toggle, input: slider,
    output, ".autoscroll-status": status })[s];
  controls.hidden = true;
  document.querySelector = s => ({ "main[data-song-key]": { dataset: { songKey: key } },
    ".autoscroll-controls": controls, ".sidebar-toggle": sidebarToggle })[s];
  document.documentElement = { scrollHeight: height };
  document.body = { classList: { add() {} } };
  document.hidden = false;
  window.scrollY = initialY;
  window.scrollX = 0;
  window.innerHeight = 600;
  window.scrollTo = ({ top }) => { window.scrollY = Math.round(top); };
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
  return { document, window, toggle, slider, output, status, controls, sidebarToggle, callbacks, store,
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

test("scrolling advances from the current position and pauses without resetting it", () => {
  const p = page({ initialY: 100 });
  p.toggle.fire("click");
  p.advance(1010);
  assert.equal(p.window.scrollY, 120);
  p.toggle.fire("click");
  p.advance(1000);
  assert.equal(p.window.scrollY, 120);
  assert.equal(p.toggle.attributes["aria-pressed"], "false");
  p.toggle.fire("click");
  p.advance(1010);
  assert.equal(p.window.scrollY, 140);
});

test("fractional movement accumulates even at one pixel per second", () => {
  const p = page();
  p.speed(1);
  p.toggle.fire("click");
  p.advance(2010);
  assert.equal(p.window.scrollY, 2);
});

test("speed changes immediately while running, without a second animation loop", () => {
  const p = page();
  p.toggle.fire("click");
  p.advance(1010);
  p.speed(40);
  p.advance(1000);
  assert.equal(p.window.scrollY, 60);
  assert.equal(p.callbacks.size, 1);
});

test("stops at the bottom, and does not run on a page shorter than the viewport", () => {
  const p = page({ height: 610 });
  p.toggle.fire("click");
  p.advance(2000);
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
  assert.equal(p.window.scrollY, 30);
  assert.ok(p.status.textContent.length > 0);
  assert.equal(p.controls.hidden, false);
});
