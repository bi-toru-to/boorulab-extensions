// What the games are drawn with: a canvas that keeps real time, the theme's colours,
// and the small pieces both games use -- texts, sparks, pop-ups, pictures painted once
// and drawn many times.
//
// Drawing is kept cheap: what does not change from frame to frame (a landscape, a
// glow, a ball) is painted once on a canvas of its own and only copied each frame;
// there are no shadows or blurs; sparks come from pools of fixed size; and a text is
// made anew only when its number changes.

/** The rules advance in steps of this many seconds, whatever the frame rate. */
export const STEP = 1 / 60;
export const TAU = Math.PI * 2;

let probe = null;

/** A colour as [red, green, blue], whatever way it is written. */
export function rgbOf(colour) {
  probe ??= Object.assign(document.createElement("canvas"), { width: 1, height: 1 })
    .getContext("2d", { willReadFrequently: true });
  probe.clearRect(0, 0, 1, 1);
  probe.fillStyle = "#000";
  probe.fillStyle = colour;
  probe.fillRect(0, 0, 1, 1);
  const [r, g, b] = probe.getImageData(0, 0, 1, 1).data;
  return [r, g, b];
}

/** The theme's colours, read when a game starts (and again if the theme changes);
 * `mix(a, b, share)` is a colour between two of them, by name, and `rgb[name]` one of
 * them as numbers. Two more are worked out, for what must be bright in any theme:
 * `light`, the lighter of the ink and the surface (a dark theme's ink, a light theme's
 * page), and `metal`, the same in a dark theme and a silver in a light one, where white
 * would be lost on the page. */
function palette() {
  const css = getComputedStyle(document.documentElement);
  const get = (name, fallback) => css.getPropertyValue(name).trim() || fallback;
  const colours = {
    bg: get("--surface", "#1d2330"), sunk: get("--surface-sunk", "#151a24"), ink: get("--ink", "#e8ecf3"),
    ink3: get("--ink-3", "#7d8798"), line: get("--line", "#2c3443"), accent: get("--accent", "#46b7c7"),
    accentSoft: get("--accent-soft", "#21414a"), ok: get("--ok", "#5bbf7a"), warn: get("--warn", "#e0a43a"),
    danger: get("--danger", "#e05d5d"), surface2: get("--surface-2", "#232a38"),
  };
  const rgb = {};
  for (const [name, value] of Object.entries(colours)) rgb[name] = rgbOf(value);
  const bright = ([r, g, b]) => r * 0.299 + g * 0.587 + b * 0.114;
  const dark = bright(rgb.ink) > bright(rgb.bg);  // a dark theme: its ink is its light
  rgb.light = dark ? rgb.ink : rgb.bg;
  rgb.metal = dark ? rgb.ink : rgb.bg.map((from, i) => Math.round(from + (rgb.ink3[i] - from) * 0.25));
  for (const name of ["light", "metal"]) colours[name] = `rgb(${rgb[name].join(", ")})`;
  colours.rgb = rgb;
  colours.font = get("--font-ui", "system-ui, sans-serif");
  colours.blend = (a, b, share) => rgb[a].map((from, i) => Math.round(from + (rgb[b][i] - from) * share));
  colours.mix = (a, b, share) => `rgb(${colours.blend(a, b, share).join(", ")})`;
  return colours;
}

/**
 * A canvas filling `box`, sharp at the screen's pixel ratio; `step(dt, view)` advances
 * the rules in fixed steps, so the game keeps real time on a slow computer, and
 * `draw(g, view)` draws once a frame; `tap()` is a tap, a click, Space, Enter or Up (a
 * key held down is one tap), and the rules are brought up to its moment first, so it
 * is judged for when it was made, not for the last frame drawn. Coming back to a hidden
 * tab does not leap ahead.
 *
 * `view` has the size, the colours, `time` (seconds, for what only moves to be looked
 * at), `stamp` (changes when the size or the theme does: time to paint pictures anew),
 * `shake(pixels)` and `hold(seconds)` -- a jolt and a held breath for a hit, both left
 * out for someone who asked their system for less motion (`view.reduced`). That is all
 * a game should leave out for them, with anything else that rushes across the whole
 * picture: the small things (sparks, a scarf, a glow) are the game.
 */
export function stage(box, { step, draw, tap }) {
  const canvas = document.createElement("canvas");
  canvas.tabIndex = 0;
  for (const [name, value] of [["width", "100%"], ["height", "100%"], ["display", "block"],
    ["touch-action", "manipulation"], ["outline-offset", "-2px"]]) canvas.style.setProperty(name, value);
  box.append(canvas);
  const g = canvas.getContext("2d");
  const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)");
  let shaking = 0;
  let held = 0;
  const view = {
    width: 1, height: 1, colours: palette(), time: 0, stamp: 0,
    get reduced() { return Boolean(calm?.matches); },
    shake(pixels) { if (!calm?.matches) shaking = Math.max(shaking, pixels); },
    hold(seconds) { if (!calm?.matches) held = Math.max(held, seconds); },
  };
  const fit = () => {
    const ratio = window.devicePixelRatio || 1;
    view.width = Math.max(1, box.clientWidth);
    view.height = Math.max(1, box.clientHeight);
    canvas.width = Math.round(view.width * ratio);
    canvas.height = Math.round(view.height * ratio);
    g.setTransform(ratio, 0, 0, ratio, 0, 0);
    view.stamp += 1;
  };
  const watch = new ResizeObserver(fit);
  watch.observe(box);
  fit();
  const repaint = () => { view.colours = palette(); view.stamp += 1; };
  const themed = new MutationObserver(repaint);
  themed.observe(document.documentElement, { attributes: true });
  // A theme is a stylesheet swapped in, and the page is told of the new theme before
  // the sheet has loaded: its colours are read again once a sheet has.
  const loaded = (event) => { if (event.target?.localName === "link") repaint(); };
  document.addEventListener("load", loaded, true);
  let last = performance.now();
  let owed = 0;
  /** The rules, brought up to `now`; the seconds that passed. */
  const advance = (now) => {
    const gap = Math.max(0, (now - last) / 1000);
    const passed = gap > 1 ? 0 : gap;
    last = Math.max(last, now);
    view.time += passed;
    if (held > 0) held -= passed;
    else owed += passed;
    for (let n = 0; owed >= STEP && n < 90; n += 1) {
      step(STEP, view);
      owed -= STEP;
    }
    owed = Math.min(owed, STEP);
    return passed;
  };
  const onKey = (event) => {
    if (![" ", "Enter", "ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    if (event.repeat) return;
    advance(performance.now());
    tap();
  };
  const onPointer = (event) => {
    event.preventDefault();
    canvas.focus();
    advance(performance.now());
    tap();
  };
  canvas.addEventListener("keydown", onKey);
  canvas.addEventListener("pointerdown", onPointer);
  let raf = requestAnimationFrame(function loop(now) {
    const passed = advance(now);
    shaking = shaking > 0.4 ? shaking * Math.exp(-passed * 12) : 0;
    g.save();
    if (shaking) g.translate((Math.random() - 0.5) * 2 * shaking, (Math.random() - 0.5) * 2 * shaking);
    draw(g, view);
    g.restore();
    raf = requestAnimationFrame(loop);
  });
  canvas.focus({ preventScroll: true });
  return {
    stop() {
      cancelAnimationFrame(raf);
      watch.disconnect();
      themed.disconnect();
      document.removeEventListener("load", loaded, true);
      canvas.remove();
    },
  };
}

export function text(g, words, x, y, { size = 14, colour, align = "center", weight = "600", font }) {
  g.font = `${weight} ${size}px ${font}`;
  g.textAlign = align;
  g.textBaseline = "middle";
  g.fillStyle = colour;
  g.fillText(words, x, y);
}

/** A text over a picture: its own dark copy under it, so it reads on any sky. */
export function label(g, words, x, y, options) {
  const drop = Math.max(1, (options.size ?? 14) * 0.07);
  const alpha = g.globalAlpha;
  g.globalAlpha = alpha * 0.55;
  text(g, words, x, y + drop, { ...options, colour: "#0a0e1a" });
  g.globalAlpha = alpha;
  text(g, words, x, y, options);
}

/** The whole canvas in one colour or gradient, with room to spare for a shake. */
export function backdrop(g, fill, { width, height }) {
  g.fillStyle = fill;
  g.fillRect(-16, -16, width + 32, height + 32);
}

/** The path of a box with ends as round as they can be: a pill, lying or standing. */
export function pill(g, x, y, w, h) {
  const r = Math.min(w, h) / 2;
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}

/** A text of one number, made anew only when the number changes. */
export function counted(make) {
  let at = null;
  let words = "";
  return (n) => {
    if (n !== at) { at = n; words = make(n); }
    return words;
  };
}

/** A number as the app's language writes it (1,240), where the app says how. */
export function numbers(app) {
  return (n) => {
    try { return app.ui.format("number").format(n); } catch { return String(n); }
  };
}

/** The same numbers every time, 0 up to 1: for a picture that should not change. */
export function seeded(seed) {
  let n = seed;
  return () => {
    n = (n * 1103515245 + 12345) % 2147483648;
    return n / 2147483648;
  };
}

/** The same scatter of places every time, as shares of a width and a height. */
export function scatter(count, seed) {
  const chance = seeded(seed);
  return Float32Array.from({ length: count * 2 }, chance);
}

/**
 * A picture painted once and drawn many times: a canvas of its own, `width` by
 * `height` in the game's pixels, sharp to `scale`. `paint(g)` draws it.
 */
export function sheet(width, height, scale, paint) {
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(width * scale));
  canvas.height = Math.max(1, Math.round(height * scale));
  const g = canvas.getContext("2d");
  g.scale(scale, scale);
  paint(g);
  return { canvas, w: width, h: height };
}

/** How sharp the painted pictures are: the screen's ratio, but no finer than one and a
 * half, which keeps them light on a dense screen. */
export const sharpness = () => Math.min(1.5, Math.max(1, window.devicePixelRatio || 1));

/** A soft round light of one colour ([red, green, blue]), fading to nothing. */
export function glow([r, g, b]) {
  return sheet(64, 64, 1, (to) => {
    const fill = to.createRadialGradient(32, 32, 0, 32, 32, 32);
    fill.addColorStop(0, `rgba(${r}, ${g}, ${b}, 0.9)`);
    fill.addColorStop(0.35, `rgba(${r}, ${g}, ${b}, 0.35)`);
    fill.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
    to.fillStyle = fill;
    to.fillRect(0, 0, 64, 64);
  });
}

/** A glow at a place, `radius` wide each way, as strong as `alpha`. */
export function shine(g, light, x, y, radius, alpha) {
  if (alpha <= 0 || radius <= 0) return;
  g.globalAlpha = Math.min(1, alpha);
  g.drawImage(light.canvas, x - radius, y - radius, radius * 2, radius * 2);
  g.globalAlpha = 1;
}

/** A long strip drawn end to end across the canvas, `shift` pixels along: a painted
 * layer of a landscape going by. Its picture meets itself at the ends, and each copy
 * laps a pixel over the next, so no gap shows between them on any screen. */
export function strip(g, layer, shift, top, width) {
  const first = -Math.ceil((((shift % layer.w) + layer.w) % layer.w)) - 16;
  for (let x = first; x < width + 16; x += layer.w) g.drawImage(layer.canvas, x, top, layer.w + 1, layer.h);
}

/**
 * Sparks: little squares that fly, fall and fade. A pool of `max`, the oldest reused,
 * so a game makes no litter however long it runs. `kind` is an index into the colours
 * given to draw().
 */
export function sparks(max) {
  const x = new Float32Array(max);
  const y = new Float32Array(max);
  const vx = new Float32Array(max);
  const vy = new Float32Array(max);
  const life = new Float32Array(max);
  const span = new Float32Array(max);
  const size = new Float32Array(max);
  const kind = new Uint8Array(max);
  let next = 0;
  const emit = (px, py, pvx, pvy, seconds, pixels, which) => {
    x[next] = px; y[next] = py; vx[next] = pvx; vy[next] = pvy;
    life[next] = seconds; span[next] = seconds; size[next] = pixels; kind[next] = which;
    next = (next + 1) % max;
  };
  return {
    emit,
    /** `count` sparks from one place, every way; `lift` throws them upward as well. */
    burst(px, py, count, speed, seconds, pixels, which, lift = 0) {
      for (let i = 0; i < count; i += 1) {
        const angle = Math.random() * TAU;
        const fast = speed * (0.35 + Math.random() * 0.65);
        emit(px, py, Math.cos(angle) * fast, Math.sin(angle) * fast - lift, seconds * (0.6 + Math.random() * 0.4),
          pixels * (0.6 + Math.random() * 0.6), which);
      }
    },
    step(dt, pull) {
      for (let i = 0; i < max; i += 1) {
        if (life[i] <= 0) continue;
        life[i] -= dt;
        vy[i] += pull * dt;
        x[i] += vx[i] * dt;
        y[i] += vy[i] * dt;
      }
    },
    /** Squares; or, with `turning`, three-cornered chips that tumble as they fly. */
    draw(g, colours, turning = false) {
      for (let i = 0; i < max; i += 1) {
        if (life[i] <= 0) continue;
        g.globalAlpha = Math.min(1, (life[i] / span[i]) * 1.6);
        g.fillStyle = colours[kind[i]];
        if (!turning) {
          g.fillRect(x[i] - size[i] / 2, y[i] - size[i] / 2, size[i], size[i]);
          continue;
        }
        const turn = life[i] * 9 + i;
        g.beginPath();
        for (let corner = 0; corner < 3; corner += 1) {
          const reach = size[i] * (corner === 1 ? 1.2 : 0.8);
          g.lineTo(x[i] + Math.cos(turn + corner * 2.2) * reach, y[i] + Math.sin(turn + corner * 2.2) * reach);
        }
        g.fill();
      }
      g.globalAlpha = 1;
    },
  };
}

/** Words that pop up where something scored, rise and fade: a few at a time. */
export function popups(max = 6) {
  const list = Array.from({ length: max }, () => ({ words: "", x: 0, y: 0, life: 0, colour: "", size: 15 }));
  let next = 0;
  return {
    add(words, x, y, colour, size = 15) {
      Object.assign(list[next], { words, x, y, colour, size, life: 0.9 });
      next = (next + 1) % max;
    },
    step(dt) {
      for (const pop of list) {
        if (pop.life <= 0) continue;
        pop.life -= dt;
        pop.y -= 40 * dt;
      }
    },
    draw(g, font) {
      for (const pop of list) {
        if (pop.life <= 0) continue;
        g.globalAlpha = Math.min(1, pop.life * 3);
        const swell = pop.life > 0.75 ? (pop.life - 0.75) * pop.size * 2.4 : 0;  // lands large, settles
        label(g, pop.words, pop.x, pop.y, { size: pop.size + swell, colour: pop.colour, weight: "800", font });
      }
      g.globalAlpha = 1;
    },
  };
}
