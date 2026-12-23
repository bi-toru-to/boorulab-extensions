// Progress Runner: a fox in a red scarf crosses a landscape while the job runs.
//
// The look follows a painted design: a sky for each stretch of the job (dawn, day, dusk,
// night) with the sun crossing it, mountains, wooded hills, a grassy path over a bank of
// earth, faceted rocks and thick gold coins. The landscape's layers are painted once a
// size and a stretch on canvases of their own and only copied each frame, each layer
// going by slower the farther it is; what moves on its own (the fox, the coins, the
// sparks) is drawn each frame from a few flat shapes. The fox's frames are in fox.js.

import { BEAT, HELD, RESUME, STRIDE, foxFrame, paintFox } from "./fox.js";
import { BOUNCE, FINISH_AT, JUMP, coinPoints, course, dive, fly, meeting, pace, smashPoints, stageOf }
  from "./logic.js";
import { STEP, TAU, backdrop, counted, glow, label, numbers, pill, popups, scatter, seeded, sharpness, sheet, shine,
  sparks, stage, strip } from "./stage.js";

/** What each stretch's scene is painted in: the sky from its top to the horizon, the
 * sun (the moon, at night) and its halo, clouds, mountains (lit edge, far, near),
 * hills and their trees, grass (its body, its light, its dark), the path, the earth
 * (its top, its seams, its depth), stones in it, the plants nearest the eye, and how
 * much of the stars shows. */
const SCENES = [
  { sky: ["#3b5580", "#8d82ab", "#eda58e", "#ffd9a3"], sun: "#fff3cc", halo: "#ffc890", cloud: "#d9b3c2",
    far: ["#a895b8", "#8583ad", "#6c6f9c"], mid: "#4c6e7c", midTree: "#3e5b6b", near: "#31525a", nearTree: "#26434c",
    grass: ["#57a258", "#83cb6c", "#39784a"], path: "#cfae80", earth: ["#6b4431", "#523123", "#38211a"],
    stone: "#8d7b6e", fore: "#152230", stars: 0 },
  { sky: ["#3d7cc0", "#6aaedd", "#a6d6ee", "#def1f3"], sun: "#fffce4", halo: "#fff2ae", cloud: "#ffffff",
    far: ["#b4c8de", "#8ea9c9", "#7693b8"], mid: "#4f8c7a", midTree: "#3f7566", near: "#356b5c", nearTree: "#29584c",
    grass: ["#5db254", "#8dd86c", "#3f8a48"], path: "#d8b888", earth: ["#774b31", "#593623", "#3e2519"],
    stone: "#9a8a7c", fore: "#17332f", stars: 0 },
  { sky: ["#262a52", "#57416f", "#a5576c", "#ea9250"], sun: "#ffe9ab", halo: "#ff9d55", cloud: "#6f517e",
    far: ["#8a6a8e", "#5e4d7d", "#4c4270"], mid: "#354b61", midTree: "#2a3e54", near: "#233c47", nearTree: "#1a2e3b",
    grass: ["#4b9448", "#7bc05a", "#2e6b3c"], path: "#c2976c", earth: ["#5c3727", "#46271a", "#2e1a14"],
    stone: "#7d6c64", fore: "#111827", stars: 0.5 },
  { sky: ["#0c1130", "#17204a", "#263260", "#3a4b7a"], sun: "#eaf0fd", halo: "#8fa9e2", cloud: "#2b3763",
    far: ["#46548a", "#2d3966", "#242e57"], mid: "#1c2d4a", midTree: "#16243d", near: "#13243b", nearTree: "#0e1b2f",
    grass: ["#2f6b54", "#4b9273", "#1f4b41"], path: "#86807c", earth: ["#3b2b2d", "#2c1f23", "#1c1418"],
    stone: "#5d5a66", fore: "#080d18", stars: 1 },
];

const ROCK = { body: "#9b5541", light: "#c67b59", top: "#dc9d75", dark: "#703b31", grass: "#4b9448" };
const COIN = { edge: "#b3740d", face: "#f2b320", light: "#ffd95c", shine: "#fff4bd" };
const INK = "#f4f1ea";

/** The sparks' colours, by place. */
const DUST = 0, GOLD = 1, CHIP = 2, EMBER = 3, GREEN = 4, WHITE = 5, CHIP_DARK = 6;
const SPARKS = ["#e6d5b0", "#ffd95c", ROCK.light, "#ffb347", "#7cd67a", "#ffffff", ROCK.dark];
const CONFETTI = [GOLD, EMBER, GREEN, WHITE];

const STARS = scatter(30, 7);
const CLOUDS = scatter(5, 9);

/**
 * A runner crosses the job's progress: tap to jump the rocks and catch the coins, tap
 * again in the air to dive. A dive onto a rock smashes it and bounces the runner on;
 * every rock smashed before touching the ground is worth more than the last. Each
 * quarter of real progress is a new stretch with a new sky, a little tougher, and the
 * sun crosses the sky as the job goes. A hit is only a stumble; the finish line comes
 * as the job ends.
 */
export function progressRunner(box, session) {
  const app = session.app;
  const number = numbers(app);
  // y: units above the ground. landed, rebound: seconds left of those poses; stride:
  // turns of the gallop.
  const runner = { y: 0, vy: 0, diving: false, stumble: 0, landed: 0, rebound: 0, stride: 0, finished: false };
  let anchor = 0;  // where along the track the gallop last took up
  const things = [];  // {kind: "rock" | "coin" | "finish", x (units along the track), y, h, hit, gone}
  const fx = sparks(96);
  const chips = sparks(24);  // a smashed rock's pieces
  const pops = popups();
  const ember = glow([255, 176, 84]);
  const blast = { x: 0, life: 0 };  // the flash where a rock was smashed
  const geo = { unit: 30, ground: 0, at: 0 };  // a unit in pixels, the ground's y, the runner's x
  const scoreWords = counted((n) => app.t("Score {n}", { n: number(n) }));
  const stretchWords = counted((n) => app.t("Stretch {n} of 4", { n }));
  const bestWords = counted((n) => app.t("Best combo: {n}", { n }));
  let distance = 0;
  let nextAt = null;  // where the next course starts
  let score = 0;
  let shown = 0;  // the score on screen, counting up to the real one
  let coins = 0;
  let chain = 0;  // rocks smashed since the ground was last touched
  let best = 0;
  let puff = 0;
  let finish = null;
  let finished = 0;
  let progress = session.progress();
  let stretch = stageOf(progress.share);
  let fade = 1;  // the new stretch's scene, fading in
  let banner = 0;
  let stamp = -1;
  let scene = null;  // this stretch's painted layers
  let last = null;  // the stretch before's, while it fades
  let lookFor = -1;
  let barFill = null;

  const measure = (view) => {
    geo.unit = Math.max(16, Math.min(view.height * 0.11, 44));
    geo.ground = Math.round(view.height * 0.76);
    geo.at = Math.max(geo.unit * 3, view.width * 0.24);
  };
  const screenX = (x) => geo.at + (x - distance) * geo.unit;
  const feetY = () => geo.ground - runner.y * geo.unit;

  const land = (view) => {
    const hard = runner.diving;
    runner.y = 0;
    runner.vy = 0;
    runner.diving = false;
    runner.landed = HELD.land + HELD.settle;
    chain = 0;
    if (hard) view.shake(3);
    fx.burst(geo.at, geo.ground, hard ? 10 : 4, geo.unit * (hard ? 5 : 3), 0.4, 4, DUST, geo.unit * 2);
  };

  return stage(box, {
    tap() {
      if (finished) return;
      if (runner.y === 0 && runner.vy === 0) {
        runner.vy = JUMP;
        fx.burst(geo.at, geo.ground, 4, geo.unit * 3, 0.35, 4, DUST, geo.unit);
      } else if (!runner.diving) {
        dive(runner);
      }
    },
    step(dt, view) {
      measure(view);
      const told = session.progress();
      if (!finish || told.share >= progress.share) progress = told;  // with the line in sight, the day does not start over
      const { unit, ground, at } = geo;
      fx.step(dt, unit * 26);
      chips.step(dt, unit * 30);
      pops.step(dt);
      shown += (score - shown) * Math.min(1, dt * 10);
      blast.life = Math.max(0, blast.life - dt * 3.5);
      banner = Math.max(0, banner - dt);
      fade = Math.min(1, fade + dt * 1.2);
      runner.landed = Math.max(0, runner.landed - dt);
      runner.rebound = Math.max(0, runner.rebound - dt);
      const now = stageOf(progress.share);
      if (now !== stretch && !finish) {
        [stretch, fade, banner] = [now, 0, 1.8];
      }
      if (finished) {  // the runner hops for joy, under falling confetti
        finished += dt;
        if (runner.y === 0 && runner.vy === 0) runner.vy = JUMP * 0.55;
        fly(runner, dt);
        if (runner.y === 0) runner.vy = 0;
        puff -= dt;
        if (puff <= 0 && finished < 2.5) {
          puff = 0.2;
          fx.burst(Math.random() * view.width, ground * 0.2, 6, unit * 5, 1.4, 5, CONFETTI[Math.floor(Math.random() * 4)]);
        }
        return;
      }
      const { speed, gap } = pace(stretch);
      const go = speed * (runner.stumble > 0 ? 0.45 : 1);
      distance += go * dt;
      runner.stumble = Math.max(0, runner.stumble - dt);
      const flying = runner.y > 0 || runner.vy !== 0;
      if (flying) {
        fly(runner, dt);  // a leap hangs at its top; a dive gathers, then eases off for the ground
      } else if ((puff -= dt) <= 0) {
        puff = 0.11;
        fx.emit(at - unit * 0.5, ground, -go * unit * 0.3, -unit * 1.5, 0.32, 3, DUST);
      }
      // What lies ahead: the next course, or the finish line once the job is nearly done.
      const ahead = distance + (view.width - at) / unit + 2;
      nextAt = Math.max(nextAt ?? 0, ahead);
      if ((progress.share >= FINISH_AT || progress.done) && !finish) {
        finish = { kind: "finish", x: ahead, y: 0, h: 0 };  // just off the screen; nothing lies past it
        for (const thing of things) if (thing.x > ahead) thing.gone = true;
        things.push(finish);
      } else if (!finish && nextAt <= ahead) {
        const made = course(stretch);
        for (const thing of made.things) things.push({ ...thing, x: nextAt + thing.x, shape: Math.random() });
        nextAt += made.length + gap * speed * (0.75 + Math.random() * 0.5);
      }
      // Meeting them: a dive onto a rock smashes it, running into one is a stumble, a
      // coin is caught, the line ends the run.
      for (const thing of things) {
        if (thing.hit) continue;
        const off = thing.x - distance;
        if (thing.kind === "rock") {
          const met = meeting(off, runner.y, runner.diving, thing.h);
          if (met === "smash") {
            thing.hit = thing.gone = true;
            chain += 1;
            best = Math.max(best, chain);
            const points = smashPoints(chain);
            score += points;
            runner.y = Math.max(runner.y, thing.h);
            runner.vy = BOUNCE;
            runner.diving = false;
            runner.rebound = HELD.rebound;
            const x = screenX(thing.x);
            blast.x = thing.x;
            blast.life = 1;
            chips.burst(x, ground - thing.h * unit * 0.5, 9, unit * 9, 0.7, unit * 0.2, CHIP, unit * 5);
            chips.burst(x, ground - thing.h * unit * 0.4, 5, unit * 7, 0.7, unit * 0.16, CHIP_DARK, unit * 4);
            fx.burst(x, ground - thing.h * unit * 0.4, 12, unit * 8, 0.45, 3, EMBER, unit * 3);
            // Beside the runner, who is over the rock: what it was worth, and the chain.
            pops.add(`+${number(points)}`, x + unit * 2.1, ground - unit * 2.3, INK, unit * 0.62);
            if (chain >= 2) pops.add(`×${chain}`, x + unit * 2.3, ground - unit * 1.2, INK, unit * (0.8 + Math.min(chain, 6) * 0.06));
            view.shake(3 + Math.min(chain, 5) * 1.5);
            view.hold(0.045);
          } else if (met === "stumble") {
            thing.hit = true;
            runner.stumble = 0.6;
            chain = 0;
            fx.burst(at, feetY() - unit * 0.6, 8, unit * 6, 0.4, 4, DUST, unit * 2);
            view.shake(5);
          }
        } else if (thing.kind === "coin") {
          if (Math.abs(off) < 0.75 && Math.abs(runner.y + 0.6 - thing.y) < 0.95) {
            thing.hit = thing.gone = true;
            coins += 1;
            score += coinPoints(chain);
            fx.burst(screenX(thing.x), ground - thing.y * unit, 6, unit * 4, 0.35, 3, GOLD, unit);
          }
        } else if (off <= 0) {
          finished = STEP;
          thing.hit = true;
          runner.diving = false;
          runner.stumble = 0;
          fx.burst(at, ground - unit * 2, 40, unit * 12, 1.4, 5, GOLD, unit * 8);
          fx.burst(at, ground - unit * 2, 30, unit * 10, 1.4, 5, GREEN, unit * 8);
          view.shake(6);
          session.finished?.({ coins, score, best });
        }
      }
      if (flying && runner.y === 0 && runner.vy <= 0) land(view);
      // Off its stride (in the air, landing, reeling), the gallop takes up at its push-off.
      if (runner.y > 0 || runner.vy !== 0 || runner.landed > 0 || runner.stumble > 0) anchor = distance - RESUME * STRIDE;
      runner.stride = (distance - anchor) / STRIDE;
      // Gone from the track: what was caught or smashed, and what is behind the screen.
      const behind = distance - at / unit - 2;
      let kept = 0;
      for (const thing of things) if (!thing.gone && thing.x > behind) things[kept++] = thing;
      things.length = kept;
    },
    draw(g, view) {
      measure(view);
      const { width, height, colours: c } = view;
      const { unit, ground, at } = geo;
      // The landscape of this stretch, painted when the size, the theme or the stretch
      // changes; the stretch before's is kept while this one fades in over it.
      if (stamp !== view.stamp) {
        [stamp, lookFor, last] = [view.stamp, stretch, null];
        scene = scenery(g, view, geo, SCENES[stretch]);
        barFill = g.createLinearGradient(16, 0, width - 16, 0);
        barFill.addColorStop(0, c.accent);
        barFill.addColorStop(1, c.warn);
      } else if (lookFor !== stretch) {
        [lookFor, last] = [stretch, scene];
        scene = scenery(g, view, geo, SCENES[stretch]);
      }
      if (fade >= 1) last = null;
      // One stretch's sky, or two while the new one fades in. They are laid part by
      // part, the old under the new, so that what is behind stays behind: the new
      // stretch's sun or moon never shows over the old one's hills and ground.
      const sets = last ? [[last, 1, 1 - fade], [scene, fade, fade]] : [[scene, 1, 1]];
      for (const [set, alpha] of sets) {
        g.globalAlpha = alpha;
        backdrop(g, set.sky, view);
      }
      g.fillStyle = INK;
      for (const [set, , share] of sets) {
        if (set.tones.stars <= 0) continue;
        for (let i = 0; i < STARS.length; i += 2) {
          g.globalAlpha = share * set.tones.stars * (0.5 + 0.35 * Math.sin(view.time * 2 + i * 1.7));
          g.fillRect(STARS[i] * width, STARS[i + 1] * ground * 0.7, 2, 2);
        }
      }
      for (const [set, alpha, share] of sets) light(g, view, geo, progress.share, set.tones, share, alpha);
      for (const [set, , share] of sets) {  // clouds, drifting slowly
        g.fillStyle = set.tones.cloud;
        g.globalAlpha = share * 0.4;
        g.beginPath();
        for (let i = 0; i < CLOUDS.length; i += 2) {
          const x = ((CLOUDS[i] * (width + 400) + view.time * 4) % (width + 400)) - 200;
          const y = ground * (0.12 + CLOUDS[i + 1] * 0.38);
          const wide = unit * (3 + (i % 3));
          for (const [dx, dy, rx] of [[0, 0, 1], [-0.7, 0.18, 0.7], [0.75, 0.14, 0.8]]) {
            g.moveTo(x + dx * wide + rx * wide, y + dy * unit);
            g.ellipse(x + dx * wide, y + dy * unit, rx * wide, unit * 0.38 * rx, 0, 0, TAU);
          }
        }
        g.fill();
      }
      for (let i = 0; i < scene.layers.length; i += 1) {
        for (const [set, alpha] of sets) {
          g.globalAlpha = alpha;
          strip(g, set.layers[i], distance * unit * set.layers[i].pace, set.layers[i].top, width);
        }
      }
      g.globalAlpha = 1;
      if (chain >= 2 && !view.reduced) {  // the air rushing past a chain
        g.fillStyle = INK;
        g.globalAlpha = 0.2;
        for (let i = 0; i < 6; i += 1) {
          g.fillRect(width - ((view.time * 1100 + i * 331) % (width + 160)), 60 + ((i * 97) % Math.max(1, ground - 90)), 80, 2);
        }
        g.globalAlpha = 1;
      }
      const base = ground + unit * 0.1;  // where things stand on the path
      if (blast.life > 0) shine(g, ember, screenX(blast.x), base - unit * 0.4, unit * (1.2 + (1 - blast.life) * 2.2), blast.life);
      for (const thing of things) {
        const x = screenX(thing.x);
        if (x < -unit * 2 || x > width + unit * 2) continue;
        if (thing.kind === "rock") drawRock(g, x, base, unit, thing);
        else if (thing.kind === "coin") drawCoin(g, x, ground - thing.y * unit, unit * 0.3, view.time * 4 + thing.x);
        else drawFinish(g, x, base, unit, view.time);
      }
      chips.draw(g, SPARKS, true);
      if (finished) {  // the scene dims behind the result
        g.globalAlpha = Math.min(0.5, finished);
        backdrop(g, "#0a0e1a", view);
        g.globalAlpha = 1;
      }
      if (runner.diving && runner.vy < -12) {  // the dive's wake, once it has gathered speed
        g.strokeStyle = INK;
        g.lineCap = "round";
        for (let k = 0; k < 3; k += 1) {
          g.globalAlpha = 0.34 - k * 0.09;
          g.lineWidth = unit * (0.1 - k * 0.02);
          g.beginPath();
          g.moveTo(at - unit * (0.5 + k * 0.22), feetY() - unit * (1.0 + k * 0.12));
          g.lineTo(at - unit * (1.5 + k * 0.5), feetY() - unit * (2.5 + k * 0.5));
          g.stroke();
        }
        g.globalAlpha = 1;
      }
      const beat = Math.floor(view.time / BEAT);
      runner.finished = finished > 0;
      paintFox(g, at, feetY() + unit * 0.08, unit, foxFrame(runner), beat, runner.stumble > 0.22 && beat % 2 === 0);
      fx.draw(g, SPARKS);
      strip(g, scene.fore, distance * unit * scene.fore.pace, scene.fore.top, width);
      pops.draw(g, c.font);
      // What the player reads: the job's bar, the stretch, the score.
      pill(g, 16, 12, width - 32, 12);
      g.fillStyle = "rgba(10, 14, 26, 0.6)";
      g.fill();
      g.strokeStyle = "rgba(244, 241, 234, 0.4)";
      g.lineWidth = 1.5;
      g.stroke();
      if (progress.share > 0) {
        pill(g, 18, 14, Math.max(8, (width - 36) * progress.share), 8);
        g.fillStyle = barFill;
        g.fill();
      }
      label(g, stretchWords(stretch + 1), 16, 40, { size: 14, colour: INK, align: "left", font: c.font });
      drawCoin(g, width - 24, 40, 8, 0.5);
      label(g, scoreWords(Math.round(shown)), width - 38, 40, { size: 14, colour: INK, align: "right", font: c.font });
      if (finished) {
        label(g, app.t("Finished!"), width / 2, height * 0.3, { size: 30, colour: INK, weight: "800", font: c.font });
        label(g, scoreWords(score), width / 2, height * 0.3 + 36, { size: 17, colour: INK, font: c.font });
        label(g, bestWords(best), width / 2, height * 0.3 + 60, { size: 14, colour: INK, font: c.font });
      } else if (banner > 0) {
        g.globalAlpha = Math.min(1, banner * 2);
        label(g, stretchWords(stretch + 1), width / 2, height * 0.26, { size: 26, colour: INK, weight: "800", font: c.font });
        g.globalAlpha = 1;
      } else if (view.time < 8) {
        label(g, app.t("Tap, or press Space, to jump; again in the air to dive onto a rock"), width / 2, height - 18,
          { size: 13, colour: INK, font: c.font });
      }
    },
  });
}

// ------------------------------------------------------------------- the landscape

/** A stretch's scene: its sky, and its layers from the farthest to the ground, each a
 * strip painted once that meets itself at the ends, with where it goes (`top`) and how
 * fast it passes beside the ground's own pace; `fore` is the plants nearest the eye. */
function scenery(g, view, geo, tones) {
  const { unit, ground } = geo;
  const { width, height } = view;
  const sharp = sharpness();
  const wide = Math.max(480, Math.ceil(width / 120) * 120);
  const lift = Math.round(unit * 0.6);  // the grass's tips above the ground's line
  const sky = g.createLinearGradient(0, 0, 0, ground);
  tones.sky.forEach((colour, i) => sky.addColorStop([0, 0.42, 0.8, 1][i], colour));
  const far = Math.round(height * 0.42);
  const [midRoom, nearRoom] = [Math.round(unit * 2), Math.round(unit * 4.2)];  // room over the hills for their trees
  const mid = Math.round(height * 0.25) + midRoom;
  const near = Math.round(height * 0.16) + nearRoom;
  const below = height - ground + lift + 16;
  const fore = Math.round(unit * 1.8);
  const made = (h, top, pace, paint) => ({ ...sheet(wide, h, sharp, (to) => paint(to, wide, h, unit, tones)), top, pace });
  return {
    tones, sky,
    layers: [
      made(far + 2, ground - far, 0.05, paintMountains),
      made(mid + 2, ground - mid, 0.16, (to, w, h, u, tones) => paintHills(to, w, h, u, tones, midRoom)),
      made(near + 2, ground - near, 0.36, (to, w, h, u, tones) => paintWoods(to, w, h, u, tones, nearRoom)),
      made(below, ground - lift, 1, (to, w, h, u, tones) => paintGround(to, w, h, u, tones, lift)),
    ],
    fore: made(fore + 16, height - fore, 1.4, paintFore),
  };
}

/** The sun on its way across the sky as the job goes: up at dawn, down at dusk, and
 * the moon after it; each with rings of light around it. `alpha` is the rings' share of
 * a fade between two stretches, `solid` the disc's (the old one whole, under the new). */
function light(g, view, geo, share, tones, alpha, solid = alpha) {
  const { width, height } = view;
  const { unit, ground } = geo;
  const day = share < 0.75;
  const along = day ? share / 0.75 : (share - 0.75) / 0.25;
  const x = width * (day ? 0.12 + 0.76 * along : 0.2 + 0.45 * along);
  const y = ground - height * (0.04 + 0.5 * Math.sin((day ? Math.PI : Math.PI / 2) * along));
  g.fillStyle = tones.halo;
  for (const [reach, strength] of [[3.6, 0.1], [2.7, 0.12], [1.9, 0.16]]) {
    g.globalAlpha = alpha * strength;
    g.beginPath();
    g.arc(x, y, unit * reach, 0, TAU);
    g.fill();
  }
  g.globalAlpha = solid;
  g.fillStyle = tones.sun;
  g.beginPath();
  g.arc(x, y, unit * 1.15, 0, TAU);
  g.fill();
}

/** A sawtooth of peaks that meets itself at the strip's ends. */
function ridge(g, wide, floor, base, reach, peaks, phase, colour) {
  const tooth = (along, count, shift) => 1 - Math.abs((((along * count + shift) % 1) + 1) % 1 * 2 - 1);
  g.fillStyle = colour;
  g.beginPath();
  g.moveTo(0, floor);
  for (let x = 0; x <= wide; x += 6) {
    const along = x / wide;
    g.lineTo(x, base - reach * (0.62 * tooth(along, peaks, phase) + 0.38 * tooth(along, peaks * 2 + 1, phase * 1.7)));
  }
  g.lineTo(wide, floor);
  g.fill();
}

function paintMountains(g, wide, h, unit, tones) {
  const peaks = Math.max(2, Math.round(wide / (unit * 13)));
  const [lit, back, front] = tones.far;
  ridge(g, wide, h, h, h * 0.9, peaks, 0.13, lit);  // the lit edge, then the range a little along from it
  ridge(g, wide, h, h, h * 0.9, peaks, 0.16, back);
  ridge(g, wide, h, h, h * 0.6, peaks + 1, 0.58, back);
  ridge(g, wide, h, h, h * 0.6, peaks + 1, 0.62, front);
  const haze = g.createLinearGradient(0, h * 0.45, 0, h);  // the air between here and there
  haze.addColorStop(0, hexAlpha(tones.sky[3], 0));
  haze.addColorStop(1, hexAlpha(tones.sky[3], 0.4));
  g.fillStyle = haze;
  g.fillRect(0, 0, wide, h);
}

/** A rolling line that meets itself at the strip's ends: y at `along` (0 to 1), in a
 * band `h` tall that starts `room` down the strip. */
const rolling = (h, middle, swing, a, b, shift, room = 0) => (along) => room
  + h * (middle - swing * (0.65 * Math.sin(TAU * (a * along + shift)) + 0.35 * Math.sin(TAU * (b * along + shift * 2.3))));

function hillside(g, wide, h, line, colour) {
  g.fillStyle = colour;
  g.beginPath();
  g.moveTo(0, h);
  for (let x = 0; x <= wide; x += 8) g.lineTo(x, line(x / wide));
  g.lineTo(wide, h);
  g.fill();
}

/** A pine: tiers of boughs on a short trunk, lit on one side. */
function pine(g, x, foot, h, colour, lit) {
  g.fillStyle = colour;
  g.fillRect(x - h * 0.03, foot - h * 0.14, h * 0.06, h * 0.16);
  const tier = (i) => [foot - h * (0.1 + i * 0.2), Math.max(foot - h, foot - h * (0.46 + i * 0.2)), h * 0.28 * (1 - i * 0.2)];
  g.beginPath();
  for (let i = 0; i < 4; i += 1) {
    const [low, high, half] = tier(i);
    g.moveTo(x - half, low);
    g.lineTo(x, high);
    g.lineTo(x + half, low);
  }
  g.fill();
  g.fillStyle = lit;
  g.beginPath();
  for (let i = 0; i < 4; i += 1) {
    const [low, high, half] = tier(i);
    g.moveTo(x - half, low);
    g.lineTo(x, high);
    g.lineTo(x - half * 0.3, low);
  }
  g.fill();
}

function paintHills(g, wide, h, unit, tones, room) {
  const line = rolling(h - room, 0.56, 0.26, 2, 5, 0.1, room);
  const chance = seeded(23);
  const count = Math.max(4, Math.round(wide / (unit * 2.4)));
  for (let i = 0; i < count; i += 1) {  // pines along the ridge, behind the hill's own line
    const x = ((i + 0.2 + 0.6 * chance()) * wide) / count;
    pine(g, x, line(x / wide) + 4, unit * (0.9 + 0.9 * chance()), tones.midTree, shade(tones.midTree, 0.12));
  }
  hillside(g, wide, h, line, tones.mid);
  hillside(g, wide, h, rolling(h - room, 0.86, 0.1, 3, 7, 0.4, room), shade(tones.mid, -0.12));
}

function paintWoods(g, wide, h, unit, tones, room) {
  const line = rolling(h - room, 0.62, 0.2, 1, 3, 0.4, room);
  const chance = seeded(41);
  const count = Math.max(2, Math.round(wide / (unit * 7)));
  for (let i = 0; i < count; i += 1) {
    const x = ((i + 0.25 + 0.5 * chance()) * wide) / count;
    pine(g, x, line(x / wide) + 6, unit * (2.4 + 1.6 * chance()), tones.nearTree, shade(tones.nearTree, 0.1));
  }
  hillside(g, wide, h, line, tones.near);
}

/** The ground the runner is on, from the grass's tips down: grass behind the path, the
 * path, grass before it hanging over a bank of earth with its seams and stones. */
function paintGround(g, wide, h, unit, tones, lift) {
  const [grass, light, dark] = tones.grass;
  const [earth, seam, deep] = tones.earth;
  const chance = seeded(57);
  const bank = lift + unit * 0.78;
  const soil = g.createLinearGradient(0, bank, 0, h);
  soil.addColorStop(0, earth);
  soil.addColorStop(1, deep);
  g.fillStyle = soil;
  g.fillRect(0, bank - 2, wide, h - bank + 2);
  g.fillStyle = seam;  // seams in the earth
  for (const [depth, swing, waves] of [[0.3, 0.05, 3], [0.62, 0.07, 2]]) {
    const y = (x) => bank + (h - bank) * (depth + swing * Math.sin(TAU * waves * (x / wide)));
    g.beginPath();
    g.moveTo(0, y(0));
    for (let x = 0; x <= wide; x += 10) g.lineTo(x, y(x));
    for (let x = wide; x >= 0; x -= 10) g.lineTo(x, y(x) + unit * (0.16 + 0.08 * Math.sin(TAU * 5 * (x / wide))));
    g.fill();
  }
  const stones = Math.round(wide / 46);
  for (let i = 0; i < stones; i += 1) {  // stones, kept clear of the strip's ends
    const x = ((i + 0.25 + 0.5 * chance()) * wide) / stones;
    const y = bank + (h - bank) * (0.15 + 0.7 * chance());
    const size = unit * (0.07 + 0.12 * chance());
    g.fillStyle = chance() < 0.5 ? tones.stone : shade(tones.stone, -0.2);
    g.beginPath();
    g.ellipse(x, y, size * 1.3, size, chance(), 0, TAU);
    g.fill();
  }
  // Grass behind the path, with its tips; the path; grass before it, hanging over.
  g.fillStyle = dark;
  g.beginPath();
  const tips = Math.round(wide / 7);
  for (let i = 0; i < tips; i += 1) {
    const x = (i * wide) / tips;
    g.moveTo(x - 4, lift);
    g.lineTo(x + (chance() - 0.5) * 5, lift - unit * (0.1 + 0.42 * chance()));
    g.lineTo(x + 4, lift);
  }
  g.fill();
  g.fillStyle = grass;
  g.fillRect(0, lift - unit * 0.12, wide, unit * 0.5);
  g.fillStyle = tones.path;
  g.fillRect(0, lift - unit * 0.02, wide, unit * 0.42);
  g.fillStyle = shade(tones.path, -0.14);
  for (let i = 0; i < Math.round(wide / 30); i += 1) {  // the path's grit
    g.fillRect(4 + chance() * (wide - 12), lift + unit * (0.04 + 0.3 * chance()), 2 + chance() * 5, 2);
  }
  g.fillStyle = "rgba(0, 0, 0, 0.22)";  // the shade under the overhang
  g.fillRect(0, bank, wide, unit * 0.2);
  g.fillStyle = grass;
  g.fillRect(0, lift + unit * 0.38, wide, unit * 0.34);
  const drips = Math.max(8, Math.round(wide / (unit * 0.3)));
  g.beginPath();
  for (let i = 0; i < drips; i += 1) {
    const x = ((i + 0.5) * wide) / drips;
    const hang = unit * (0.1 + 0.12 * ((i * 7) % 5) / 4);
    g.moveTo(x + wide / drips / 2, lift + unit * 0.7);
    g.ellipse(x, lift + unit * 0.7, wide / drips / 2 + 0.5, hang, 0, 0, Math.PI);
  }
  g.fill();
  g.fillStyle = light;  // the near grass's lit edge and its blades
  g.fillRect(0, lift + unit * 0.36, wide, 3);
  g.beginPath();
  const blades = Math.round(wide / 11);
  for (let i = 0; i < blades; i += 1) {
    const x = (i * wide) / blades + 3;
    g.moveTo(x - 3, lift + unit * 0.42);
    g.lineTo(x + (chance() - 0.5) * 6, lift + unit * (0.42 - 0.12 - 0.26 * chance()));
    g.lineTo(x + 3, lift + unit * 0.42);
  }
  g.fill();
}

/** The plants nearest the eye, dark against the scene: sprays of long leaves. */
function paintFore(g, wide, h, unit, tones) {
  const chance = seeded(71);
  const sprays = Math.max(2, Math.round(wide / (unit * 10)));
  g.fillStyle = tones.fore;
  g.beginPath();
  for (let i = 0; i < sprays; i += 1) {
    const middle = ((i + 0.3 + 0.4 * chance()) * wide) / sprays;
    for (let leaf = 0; leaf < 7; leaf += 1) {
      const lean = (leaf - 3) * unit * (0.34 + 0.1 * chance());
      const long = (h - 16) * (0.55 + 0.45 * chance()) * (1 - Math.abs(leaf - 3) * 0.12);
      const foot = middle + lean * 0.25;
      g.moveTo(foot - unit * 0.09, h);
      g.quadraticCurveTo(foot + lean * 0.3, h - long * 0.7, foot + lean, h - long);
      g.quadraticCurveTo(foot + lean * 0.45 + unit * 0.1, h - long * 0.55, foot + unit * 0.09, h);
    }
  }
  g.fill();
  hillside(g, wide, h, rolling(h, 0.93, 0.05, 2, 5, 0.3), tones.fore);
}

/** "#rrggbb" as numbers. */
const hex = (colour) => [1, 3, 5].map((at) => parseInt(colour.slice(at, at + 2), 16));

/** A colour of the scene, with a share of see-through. */
const hexAlpha = (colour, alpha) => `rgba(${hex(colour).join(", ")}, ${alpha})`;

/** A colour of the scene, lighter (a share above 0) or darker (below). */
function shade(colour, share) {
  const toward = share > 0 ? 255 : 0;
  return `rgb(${hex(colour).map((part) => Math.round(part + (toward - part) * Math.abs(share))).join(", ")})`;
}

// ---------------------------------------------------------- what is on the track

/** A rock: a boulder of flat faces, the light on its left and its top, a tuft of
 * grass at its foot; dulled once it has been run into. */
function drawRock(g, x, base, unit, rock) {
  const h = rock.h * unit * 1.1;
  const flip = rock.shape > 0.5 ? -1 : 1;
  const lean = (rock.shape - 0.5) * 0.3;
  const at = (dx, dy) => [x + flip * dx * unit, base - dy * h];
  const [a, b, top, d, e, f] = [at(-0.6, 0), at(-0.48, 0.52), at(-0.14 + lean, 1), at(0.24 + lean, 0.92), at(0.52, 0.48), at(0.62, 0)];
  const [m, n] = [at(0.02 + lean * 0.5, 0.56), at(0.1, 0)];
  const face = (colour, ...points) => {
    g.fillStyle = colour;
    g.beginPath();
    for (const [px, py] of points) g.lineTo(px, py);
    g.fill();
  };
  if (rock.hit) g.globalAlpha = 0.6;
  face(ROCK.body, a, b, top, d, e, f);
  face(flip > 0 ? ROCK.light : ROCK.dark, a, b, top, m, n);
  face(flip > 0 ? ROCK.dark : ROCK.light, m, e, f, n);
  face(ROCK.top, b, top, d, m);
  g.fillStyle = ROCK.grass;
  g.beginPath();
  for (const [dx, tall] of [[-0.62, 0.3], [-0.5, 0.42], [0.5, 0.34], [0.64, 0.24]]) {
    g.moveTo(x + (dx - 0.07) * unit, base + 1);
    g.lineTo(x + (dx + (dx < 0 ? -0.05 : 0.05)) * unit, base - tall * unit);
    g.lineTo(x + (dx + 0.07) * unit, base + 1);
  }
  g.fill();
  g.globalAlpha = 1;
}

/** A coin, turning: its thick edge, its face, the ring struck in it, a glint. */
function drawCoin(g, x, y, r, turn) {
  const facing = Math.cos(turn);
  const wide = Math.max(0.14, Math.abs(facing)) * r;
  const edge = r * 0.2 * (1 - Math.abs(facing)) + r * 0.08;
  const up = y + Math.sin(turn * 0.8) * r * 0.2;
  g.fillStyle = COIN.edge;
  g.beginPath();
  g.ellipse(x + (facing < 0 ? -edge : edge), up, wide, r, 0, 0, TAU);
  g.fill();
  g.fillStyle = COIN.face;
  g.beginPath();
  g.ellipse(x, up, wide, r, 0, 0, TAU);
  g.fill();
  g.fillStyle = COIN.light;
  g.beginPath();
  g.ellipse(x, up, wide * 0.68, r * 0.68, 0, 0, TAU);
  g.fill();
  g.fillStyle = COIN.shine;
  g.beginPath();
  g.ellipse(x - wide * 0.3, up - r * 0.3, wide * 0.2, r * 0.22, 0, 0, TAU);
  g.fill();
}

/** The finish line: a pole and a chequered flag in the wind. */
function drawFinish(g, x, base, unit, time) {
  g.fillStyle = "#6b4a36";
  g.fillRect(x - 2.5, base - unit * 3.4, 5, unit * 3.4);
  g.fillStyle = COIN.face;
  g.beginPath();
  g.arc(x, base - unit * 3.4, 5, 0, TAU);
  g.fill();
  const square = unit * 0.34;
  for (let col = 0; col < 4; col += 1) {
    const wave = Math.sin(time * 6 - col * 0.9) * unit * 0.07 * (col + 1) * 0.5;
    for (let row = 0; row < 3; row += 1) {
      g.fillStyle = (row + col) % 2 ? "#23252e" : "#f4f1ea";
      g.fillRect(x + 2.5 + col * square, base - unit * 3.3 + row * square + wave, square + 0.5, square + 0.5);
    }
  }
}
