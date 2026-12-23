// The runner's fox, animated the way a drawn character is: a few held poses, shown
// one at a time, with no blending between them.
//
// Twenty-two poses in all. The gallop is six, turned by the ground covered, so it
// slows when the fox does. In the air the pose follows how fast the fox is rising or
// falling, not a clock, so a short hop and a long leap both read right. Every way out
// of one action passes a pose that looks like the next action's first:
//
//   gallop (any) -> launch -> rise -> apex-up -> apex-over -> fall -> land -> settle -> gallop
//   in the air -> tuck -> dive -> flare -> land -> settle       (a dive to the ground)
//   dive -> rebound -> launch -> rise ...                       (a dive onto a rock)
//   anything -> trip -> sprawl -> scramble -> gallop
//   at the finish: cheer-up while rising, cheer-down otherwise
//
// Squash and stretch carry the weight. The fox is long and thin where it is fast
// (launch, fall, dive) and short and round where it gathers or lands (tuck, land,
// rebound); a landing presses it flat, then it springs up taller than itself (settle)
// before the gallop takes up at its push-off. What trails follows late: the tail and
// scarf stay up for a pose after the fox has come down, and flap between two places
// twelve times a second.

import { FLARE, FLOAT } from "./logic.js";

const TAU = Math.PI * 2;

export const FOX = { fur: "#dcb07f", shade: "#b98a5f", cream: "#f7ead3", paw: "#5b3a2b", ear: "#8b5341",
  scarf: "#de4b3f", scarfDark: "#b3362e", eye: "#2a1c1a", hurt: "#e8695d", mouth: "#7a2f2a" };

/** Units of track to one turn of the gallop's poses, and the turn it takes up at (its push-off). */
export const STRIDE = 2.8;
export const RESUME = 1 / 6;
/** Seconds a trailing thing holds one place. */
export const BEAT = 1 / 12;
/** Seconds the landing, settling and rebound poses are held. */
export const HELD = { land: 0.07, settle: 0.07, rebound: 0.07 };

/**
 * One pose. `tilt`: the body's lean, nose down positive. `stretch`: its length (its
 * depth gives way). `hop`: units the lowest paw is off the ground. Each leg is
 * [upper, lower]: how far forward of straight down each half points. `head`: its own
 * lean. `tail` and `scarf`: how far above straight back they stream. `ears`: 0 up, 1
 * laid back. `eyes`: "open", "shut", "happy", "wide" or "keen". `tall`: the whole
 * figure pressed down (under 1) or drawn up (over 1) from its paws. `mouth`: open.
 */
const pose = (tilt, stretch, hop, fore, foreFar, hind, hindFar, head, tail, ears, scarf,
  { eyes = "open", tall = 1, mouth = false } = {}) =>
  ({ tilt, stretch, hop, fore, foreFar, hind, hindFar, head, tail, ears, scarf, eyes, tall, mouth });

export const FRAMES = {
  // The gallop: gathered on the hind paws, pushing off, stretched out in the air,
  // down on the fore paws, over them, gathered in the air.
  "run-0": pose(-0.10, 0.88, 0, [-0.55, -1.3], [-0.35, -1.1], [0.9, 0.5], [0.7, 0.3], 0.05, 0.5, 0.3, 0.15),
  "run-1": pose(-0.14, 1.00, 0, [0.7, -0.5], [0.9, -0.3], [0.1, -0.5], [-0.1, -0.7], 0.05, 0.25, 0.5, 0.05),
  "run-2": pose(-0.04, 1.14, 0.16, [1.1, 1.25], [0.95, 1.1], [-1.0, -1.2], [-0.85, -1.05], 0, 0, 0.9, 0),
  "run-3": pose(0.10, 1.04, 0, [0.6, 0.4], [0.8, 0.7], [-0.9, -0.4], [-0.75, -0.25], -0.05, 0.2, 0.7, 0.1),
  "run-4": pose(0.12, 0.96, 0, [-0.1, -0.2], [0.2, 0], [-0.3, 0.9], [-0.5, 0.7], -0.05, 0.4, 0.5, 0.2),
  "run-5": pose(0.02, 0.88, 0.1, [-0.6, -1.3], [-0.4, -1.1], [0.5, 1.0], [0.3, 0.8], 0, 0.55, 0.3, 0.25),
  // A leap: long off the hind paws, reaching; at the top, paws up and a grin, then a
  // look down; paws out and eyes wide for the ground.
  launch: pose(-0.45, 1.2, 0, [0.9, -0.2], [1.05, 0], [-0.5, -0.7], [-0.35, -0.55], 0.2, -0.4, 0.9, -0.5, { tall: 1.06 }),
  rise: pose(-0.25, 1.12, 0, [1.1, 0.9], [0.95, 0.75], [-0.9, -1.0], [-0.75, -0.85], 0.1, -0.15, 0.9, -0.2, { tall: 1.03 }),
  "apex-up": pose(-0.12, 0.92, 0, [1.3, 0.4], [1.5, 0.7], [-0.4, 0.7], [-0.55, 0.5], -0.15, 0.5, 0.1, 0.05,
    { eyes: "happy", mouth: true }),
  "apex-over": pose(0.06, 0.94, 0, [0.9, -0.3], [1.05, -0.1], [-0.2, 0.9], [-0.35, 0.7], 0.1, 0.75, 0, 0.35, { mouth: true }),
  fall: pose(0.22, 1.1, 0, [0.7, 0.5], [0.9, 0.7], [-0.8, -0.2], [-0.65, -0.05], -0.1, 0.95, 0.05, 0.75,
    { eyes: "wide", tall: 1.05 }),
  // Landing: pressed flat, ears and tail still on their way down; then sprung up tall.
  land: pose(0.12, 0.78, 0, [0.6, -0.7], [0.8, -0.5], [0.8, 1.0], [0.6, 0.8], 0.1, 0.95, 0.9, 0.8, { eyes: "shut", tall: 0.84 }),
  settle: pose(-0.1, 1.05, 0, [0.15, 0], [0.35, 0.2], [0.25, -0.1], [0.05, -0.3], -0.1, 0.25, 0, 0, { tall: 1.07 }),
  // A dive: curled up to gather it, then long and nose first, then paws thrown under
  // it for the ground; off a smashed rock, pressed against it.
  tuck: pose(0.2, 0.8, 0, [0.7, -0.8], [0.85, -0.6], [0.2, 1.1], [0.05, 0.9], 0.4, 1.5, 0.5, 0.4, { eyes: "keen", tall: 0.95 }),
  dive: pose(0.85, 1.25, 0, [0.8, 0.75], [0.6, 0.55], [-2.3, -2.4], [-2.1, -2.2], 0.3, 0.95, 1, 0.95, { eyes: "keen" }),
  flare: pose(0.3, 0.96, 0, [0.5, 0.3], [0.7, 0.5], [0.2, 0.6], [0, 0.4], -0.15, 1.2, 0.15, 1.1, { eyes: "wide" }),
  rebound: pose(-0.35, 0.78, 0, [0.6, -0.6], [0.75, -0.4], [-0.3, 0.9], [-0.45, 0.7], 0.15, 0.9, 0.4, 0.5,
    { eyes: "happy", tall: 0.88 }),
  // Running into a rock: pitched over it, flat out, up again.
  trip: pose(0.55, 0.95, 0.12, [-0.7, -1.2], [-0.5, -1.0], [-1.2, -1.5], [-1.0, -1.3], 0.2, 1.1, 0, 1.0, { eyes: "shut" }),
  sprawl: pose(0.18, 1.1, 0, [1.2, 1.4], [1.0, 1.2], [-1.25, -1.4], [-1.1, -1.25], 0.15, 0.3, 0.6, 0.3,
    { eyes: "shut", tall: 0.9 }),
  scramble: pose(-0.08, 0.90, 0, [0.3, -0.4], [0.5, -0.2], [0.7, 0.9], [0.5, 0.7], 0.05, 0.6, 0.2, 0.3, { eyes: "shut" }),
  // At the finish: paws up on the way up, tucked on the way down.
  "cheer-up": pose(-0.5, 1.08, 0, [1.3, 0.3], [1.5, 0.6], [0, -0.2], [0.2, 0], 0.3, 0.6, 0.1, 0.2,
    { eyes: "happy", mouth: true, tall: 1.05 }),
  "cheer-down": pose(-0.3, 0.94, 0, [0.9, -0.2], [1.1, 0], [0.3, 0.5], [0.5, 0.7], 0.2, 0.9, 0.1, 0.6,
    { eyes: "happy", mouth: true }),
};

export const RUN = ["run-0", "run-1", "run-2", "run-3", "run-4", "run-5"];

/** A dive is still gathering while it falls slower than this (units a second). */
const GATHERING = -9;

/**
 * Which pose shows. `y` and `vy`: units above the ground and units a second upward.
 * `stumble`: seconds of a stumble left, of 0.6. `landed`: seconds left of the landing
 * and settling poses. `rebound`: seconds left of that pose. `stride`: turns of the
 * gallop.
 */
export function foxFrame({ y = 0, vy = 0, diving = false, stumble = 0, finished = false, landed = 0, rebound = 0,
  stride = 0 }) {
  if (finished) return y > 0 && vy > 0 ? "cheer-up" : "cheer-down";
  if (stumble > 0) return stumble > 0.45 ? "trip" : stumble > 0.22 ? "sprawl" : "scramble";
  if (diving) return vy > GATHERING ? "tuck" : y < FLARE * 0.7 ? "flare" : "dive";
  if (y > 0 || vy !== 0) {
    if (rebound > 0) return "rebound";
    return vy > 10 ? "launch" : vy > FLOAT ? "rise" : vy > 0 ? "apex-up" : vy >= -FLOAT ? "apex-over" : "fall";
  }
  if (landed > 0) return landed > HELD.settle ? "land" : "settle";
  return RUN[Math.floor((((stride % 1) + 1) % 1) * RUN.length)];
}

const HIND = [-0.26, 0.1];  // where the legs leave the body, from its middle
const FORE = [0.27, 0.11];
const UPPER = 0.2;
const LOWER = 0.19;

/**
 * The fox in the pose `name`, its lowest paw at (x, footY), `unit` pixels to its
 * height or so. `beat` counts the steps of what trails; `hurt` flashes its fur.
 */
export function paintFox(g, x, footY, unit, name, beat = 0, hurt = false) {
  const p = FRAMES[name] ?? FRAMES["run-0"];
  const [cos, sin] = [Math.cos(p.tilt), Math.sin(p.tilt)];
  const long = p.stretch;
  /** A place on the body, leaning with it: from the body's middle. */
  const on = (bx, by) => [bx * long * cos - by * sin, bx * long * sin + by * cos];
  /** A leg's knee and paw. */
  const reach = ([hx, hy], [upper, lower], shift) => {
    const [x0, y0] = on(hx + shift, hy);
    const [x1, y1] = [x0 + Math.sin(upper) * UPPER, y0 + Math.cos(upper) * UPPER];
    return [x0, y0, x1, y1, x1 + Math.sin(lower) * LOWER, y1 + Math.cos(lower) * LOWER];
  };
  const legs = [reach(HIND, p.hindFar, 0.06), reach(FORE, p.foreFar, 0.05), reach(HIND, p.hind, 0), reach(FORE, p.fore, 0)];
  const lowest = Math.max(legs[0][5], legs[1][5], legs[2][5], legs[3][5]) + 0.06;
  const fur = hurt ? FOX.hurt : FOX.fur;
  const flap = beat % 2 ? 1 : -1;
  g.save();
  g.translate(x, footY - p.hop * unit);
  g.scale(unit / Math.sqrt(p.tall), unit * p.tall);  // pressed down or drawn up from its paws
  g.translate(0, -lowest);
  g.lineCap = "round";
  g.lineJoin = "round";
  const leg = ([x0, y0, x1, y1, x2, y2], colour) => {
    g.strokeStyle = colour;
    g.lineWidth = 0.14;
    g.beginPath();
    g.moveTo(x0, y0);
    g.lineTo(x1, y1);
    g.stroke();
    g.strokeStyle = FOX.paw;  // dark from the knee down
    g.lineWidth = 0.115;
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x2, y2);
    g.stroke();
  };
  // The tail: a leaf streaming back, its tip cream.
  const [tx, ty] = on(-0.36, -0.04);
  const up = p.tail + flap * 0.06;
  const [dx, dy] = [-Math.cos(up), -Math.sin(up)];  // along it
  const [nx, ny] = [-dy, dx];  // across it
  const along = (far, wide) => [tx + dx * far + nx * wide, ty + dy * far + ny * wide];
  const curve = (via, to) => g.quadraticCurveTo(via[0], via[1], to[0], to[1]);
  g.fillStyle = fur;
  g.beginPath();
  g.moveTo(...along(0, -0.1));
  curve(along(0.4, -0.26), along(0.76, 0));
  curve(along(0.4, 0.26), along(0, 0.1));
  g.fill();
  g.fillStyle = FOX.cream;
  g.beginPath();
  g.moveTo(...along(0.48, -0.13));
  curve(along(0.63, -0.09), along(0.76, 0));
  curve(along(0.63, 0.09), along(0.48, 0.13));
  curve(along(0.56, 0), along(0.48, -0.13));
  g.fill();
  leg(legs[0], FOX.shade);  // the far legs
  leg(legs[1], FOX.shade);
  g.fillStyle = fur;  // the body, its chest, its cream underside
  g.beginPath();
  g.ellipse(0, 0, 0.46 * long, 0.25 / long, p.tilt, 0, TAU);
  g.fill();
  const [chestX, chestY] = on(0.3, -0.1);
  g.beginPath();
  g.arc(chestX, chestY, 0.2, 0, TAU);
  g.fill();
  const [bellyX, bellyY] = on(0.05, 0.1);
  g.fillStyle = FOX.cream;
  g.beginPath();
  g.ellipse(bellyX, bellyY, 0.3 * long, 0.12 / long, p.tilt, 0, TAU);
  g.fill();
  // The scarf's two ends, streaming back from the neck.
  const [knotX, knotY] = on(0.2, -0.2);
  const ribbon = (drop, count, colour, wide, turn) => {
    g.strokeStyle = colour;
    g.lineWidth = wide;
    g.beginPath();
    let [rx, ry] = [knotX, knotY + drop];
    g.moveTo(rx, ry);
    for (let k = 1; k <= count; k += 1) {
      const way = p.scarf + turn + (k % 2 ? flap : -flap) * 0.09 * k;
      [rx, ry] = [rx - Math.cos(way) * 0.21, ry - Math.sin(way) * 0.21];
      g.lineTo(rx, ry);
    }
    g.stroke();
  };
  ribbon(0.1, 3, FOX.scarfDark, 0.1, -0.12);
  ribbon(0, 4, FOX.cream, 0.11, 0.05);
  ribbon(0, 3, FOX.scarf, 0.11, 0.05);
  leg(legs[2], fur);  // the near legs
  leg(legs[3], fur);
  const [neckX, neckY] = on(0.27, -0.1);  // the scarf around the neck
  g.fillStyle = FOX.scarf;
  g.beginPath();
  g.ellipse(neckX, neckY, 0.11, 0.24, p.tilt - 0.5, 0, TAU);
  g.fill();
  // The head keeps more level than the body: ears, face, muzzle, mouth, nose, eye.
  const [headX, headY] = on(0.47, -0.29);
  g.translate(headX, headY);
  g.rotate(p.tilt * 0.5 + p.head);
  const back = p.ears;
  const ear = (fromX, toX, tipX, tipY, colour) => {
    g.fillStyle = colour;
    g.beginPath();
    g.moveTo(fromX, -0.12);
    g.lineTo(tipX - back * 0.3, tipY + back * 0.2);
    g.lineTo(toX, -0.14);
    g.fill();
  };
  ear(0.02, 0.24, 0.16, -0.52, FOX.shade);
  ear(-0.24, 0.02, -0.18, -0.52, fur);
  ear(-0.17, -0.03, -0.15, -0.42, FOX.ear);
  g.fillStyle = fur;
  g.beginPath();
  g.ellipse(0, 0, 0.3, 0.26, 0, 0, TAU);
  g.fill();
  g.fillStyle = FOX.cream;
  g.beginPath();
  g.ellipse(0.12, 0.1, 0.19, 0.13, 0.1, 0, TAU);
  g.fill();
  if (p.mouth) {
    g.fillStyle = FOX.mouth;
    g.beginPath();
    g.ellipse(0.19, 0.17, 0.06, 0.042, 0.25, 0, TAU);
    g.fill();
  }
  g.fillStyle = FOX.eye;
  g.beginPath();
  g.arc(0.29, 0.05, 0.04, 0, TAU);
  g.fill();
  const eyes = p.eyes === "open" && beat % 40 === 0 ? "shut" : p.eyes;  // a blink, now and then
  if (eyes === "shut" || eyes === "happy") {
    g.strokeStyle = FOX.eye;
    g.lineWidth = 0.035;
    g.beginPath();
    if (eyes === "happy") g.arc(0.08, -0.04, 0.05, Math.PI, TAU);
    else {
      g.moveTo(0.03, -0.05);
      g.lineTo(0.13, -0.05);
    }
    g.stroke();
  } else {
    const big = eyes === "wide" ? 1.35 : 1;
    g.beginPath();
    g.ellipse(0.08, -0.06, 0.045 * big, 0.062 * big, 0, 0, TAU);
    g.fill();
    g.fillStyle = "#ffffff";
    g.beginPath();
    g.arc(0.095, -0.08, 0.018 * big, 0, TAU);
    g.fill();
    if (eyes === "keen") {  // a brow drawn down over it
      g.strokeStyle = FOX.eye;
      g.lineWidth = 0.04;
      g.beginPath();
      g.moveTo(0, -0.17);
      g.lineTo(0.15, -0.115);
      g.stroke();
    }
  }
  g.restore();
}
