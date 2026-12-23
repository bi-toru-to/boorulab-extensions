// The games themselves, played through with no browser: a stand-in gives them a canvas
// that draws nothing, a clock the test moves, and taps. The runner runs a whole job,
// stretch by stretch, to its finish line; the rally is played by a player who knows
// where the ball is.

import assert from "node:assert/strict";
import { test } from "node:test";

import { rallySpeed } from "../minigame/web/logic.js";

const FRAME = 1000 / 60;

/** The same numbers every time, where the games ask for chance. */
function seeded(seed) {
  let n = seed;
  return () => {
    n = (n * 1103515245 + 12345) % 2147483648;
    return n / 2147483648;
  };
}

/** What a game needs of a browser: a canvas whose drawing goes nowhere, the theme's
 * colours (none: the games' own), frames asked for, and a clock. */
function standIn({ width = 640, height = 360, calm = false } = {}) {
  const page = { now: 0, frame: null, listeners: {}, drawn: 0, removed: false, loads: new Set(), styled: 0 };
  const painted = { fillStyle: "", globalAlpha: 1 };
  const context = new Proxy(painted, {
    get(target, name) {
      if (name in target) return target[name];
      if (name === "getImageData") return () => ({ data: [70, 183, 199, 255] });
      if (name === "createLinearGradient" || name === "createRadialGradient") return () => ({ addColorStop() {} });
      return (...numbers) => {
        page.drawn += 1;
        for (const n of numbers) if (typeof n === "number") assert.ok(Number.isFinite(n), `${String(name)}(${numbers})`);
      };
    },
  });
  const canvas = () => ({ style: { setProperty() {} }, getContext: () => context, focus() {}, width: 0, height: 0,
    addEventListener(type, heard) { page.listeners[type] = heard; }, remove() { page.removed = true; } });
  class Watcher { observe() {} disconnect() {} }
  Object.assign(globalThis, {
    document: {
      createElement: canvas, documentElement: {},
      addEventListener(type, heard) { if (type === "load") page.loads.add(heard); },
      removeEventListener(type, heard) { if (type === "load") page.loads.delete(heard); },
    },
    window: { devicePixelRatio: 1, matchMedia: () => ({ matches: calm }) },
    getComputedStyle: () => { page.styled += 1; return { getPropertyValue: () => "" }; },
    ResizeObserver: Watcher, MutationObserver: Watcher,
    requestAnimationFrame: (loop) => { page.frame = loop; return 1; },
    cancelAnimationFrame: () => { page.frame = null; },
  });
  Object.defineProperty(globalThis, "performance", { value: { now: () => page.now }, configurable: true });
  page.box = { clientWidth: width, clientHeight: height, append() {} };
  page.tick = () => { page.now += FRAME; page.frame(page.now); };
  page.tap = () => page.listeners.pointerdown({ preventDefault() {} });
  return page;
}

const app = { t: (words, values = {}) => words.replace(/\{(\w+)\}/g, (_, name) => values[name]), settings: {} };

async function games() {
  const { builtInGames } = await import("../minigame/web/games.js");
  return Object.fromEntries(builtInGames(app).map((game) => [game.id, game]));
}

test("the runner runs a whole job: every stretch, rocks smashed by dives, the finish line", async () => {
  const chance = Math.random;
  Math.random = seeded(5);
  try {
    for (const calm of [false, true]) {
      const page = standIn({ calm });
      const seconds = 40;
      const results = [];
      const session = { app, finished: (result) => results.push(result),
        progress: () => ({ share: Math.min(1, page.now / 1000 / seconds), estimated: false, done: page.now / 1000 >= seconds }) };
      const game = (await games())["progress-runner"].start(page.box, session);
      // A player who jumps every 0.9 seconds and dives a third of a second into each jump.
      for (let frame = 0; frame < (seconds + 8) * 60; frame += 1) {
        if (frame % 54 === 0 || frame % 54 === 20) page.tap();
        page.tick();
      }
      assert.equal(results.length, 1, "the line is crossed once");
      const [{ coins, score, best }] = results;
      assert.ok(coins > 0 && best >= 1 && score >= 50 * best + 10 * coins, JSON.stringify(results));
      assert.ok(page.drawn > 1000);
      game.stop();
      assert.ok(page.removed && page.frame === null);
    }
  } finally {
    Math.random = chance;
  }
});

test("the rally: a ball met at the edge every time is a combo that only grows", async () => {
  const page = standIn({ calm: true });  // no held breath on a hit, so the test's clock is the game's
  const edge = 0.5;
  const seconds = 20;
  const results = [];
  const session = { app, finished: (result) => results.push(result),
    progress: () => ({ share: page.now / 1000 >= seconds ? 1 : edge, estimated: false, done: page.now / 1000 >= seconds }) };
  const game = (await games())["stop-at-the-edge"].start(page.box, session);
  // The player's own picture of the ball, by the same rules: served from the bar's end
  // after a moment, there and back at the rally's speed, quicker with each Perfect.
  const ball = { x: 1, toward: -1, wait: 0.7 };
  let combo = 0;
  for (let frame = 0; frame < seconds * 60 - 30; frame += 1) {
    page.tick();
    const speed = rallySpeed(1 - edge, combo);
    if (ball.wait > 0) { ball.wait -= 1 / 60; continue; }
    ball.x += (ball.toward * speed) / 60;
    if (ball.x >= 1) Object.assign(ball, { x: 2 - ball.x, toward: -1 });
    if (ball.toward < 0 && ball.x <= edge) {
      page.tap();
      Object.assign(ball, { x: edge, toward: 1 });
      combo += 1;
    }
  }
  assert.ok(combo >= 15, `${combo} hits`);
  for (let frame = 0; frame < 120; frame += 1) page.tick();  // the job ends; the bar fills
  assert.equal(results.length, 1);
  let score = 0;
  for (let hit = 1; hit <= combo; hit += 1) score += 100 * hit;
  assert.deepEqual(results[0], { best: combo, score });
  game.stop();
});

test("the rally: a ball left alone is lost, and a swing at the air breaks the combo", async () => {
  const page = standIn();
  const results = [];
  const session = { app, finished: (result) => results.push(result),
    progress: () => ({ share: page.now >= 9000 ? 1 : 0.3, estimated: true, done: page.now >= 9000 }) };
  const game = (await games())["stop-at-the-edge"].start(page.box, session);
  for (let frame = 0; frame < 10 * 60; frame += 1) {
    if (frame === 60) page.tap();  // the ball is still far away
    page.tick();
  }
  assert.deepEqual(results, [{ best: 0, score: 0 }]);
  game.stop();
});

test("a game reads the theme's colours again once a stylesheet has loaded", async () => {
  // The app marks the new theme at once and its stylesheet arrives later.
  for (const id of ["progress-runner", "stop-at-the-edge"]) {
    const page = standIn();
    const session = { app, finished() {}, progress: () => ({ share: 0.3, estimated: false, done: false }) };
    const game = (await games())[id].start(page.box, session);
    page.tick();
    const [loaded] = page.loads;
    const before = page.styled;
    loaded({ target: { localName: "img" } });  // a picture: nothing to read
    assert.equal(page.styled, before, id);
    loaded({ target: { localName: "link" } });
    assert.equal(page.styled, before + 1, id);
    page.tick();  // and the game draws on with them
    game.stop();
    assert.equal(page.loads.size, 0, `${id} stops listening`);
  }
});

test("the fox: every frame is drawn, with numbers a canvas can take", async () => {
  const page = standIn();
  const { FRAMES, paintFox } = await import("../minigame/web/fox.js");
  const g = document.createElement("canvas").getContext("2d");
  for (const name of Object.keys(FRAMES)) {
    for (const beat of [0, 1, 40]) {
      const before = page.drawn;
      paintFox(g, 100, 200, 32, name, beat, beat === 1);
      assert.ok(page.drawn - before > 40, name);
    }
  }
});
