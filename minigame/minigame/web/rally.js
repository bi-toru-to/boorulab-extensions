// Stop at the Edge: a rally against the loading bar.
//
// The look follows a painted design: a dark room ruled with a faint grid; the bar a
// long glass tube, round at its start and flat against its end-stop, its filled part
// lit from within and its hollow in shadow; the leading edge a white blade, cut on the
// slant; the ball a glowing comet that runs hotter with the combo; a hit a burst of
// arcs, darts and bits. The colours are the theme's. What does not move (the room, the
// tube, the ball's own picture, the glows) is painted once a size or theme and copied
// each frame.

import { LATE, START, rallySpeed, scored, timing } from "./logic.js";
import { STEP, TAU, counted, glow, numbers, popups, scatter, sharpness, sheet, shine, sparks, stage, text }
  from "./stage.js";

const TRAIL = 16;
const MOTES = scatter(24, 3);
const ARCS = 5, DARTS = 14, BITS = 5;  // a burst's parts

/** How tall a verdict's word is written, by the canvas's height; the labels under the
 * bar are half of it, so they keep their size against the tube. */
const wordSize = (view) => Math.max(18, Math.min(view.height * 0.055, 44));

/** The blade's height, by the bar's; a swing makes it a tenth taller. */
const BLADE = 3.2;

/** The sparks' colours, by place: dust, gold, red, the accent, green, white. */
const DUST = 0, GOLD = 1, GREEN = 4;
const CONFETTI = [1, 3, 4, 5];

/**
 * A ball flies from the bar's leading edge to the bar's end and back; tap as it meets
 * the edge to hit it back: Perfect, Good or Miss. Perfects in a row build a combo and
 * a faster, hotter ball, and the court -- what is left of the bar -- shrinks as the job
 * fills it, so the rally quickens to the end. A ball not stopped at the edge is lost
 * in the bar, and another is served.
 */
export function stopAtTheEdge(box, session) {
  const app = session.app;
  const number = numbers(app);
  const ball = { x: 1, toward: -1, live: true, fade: 1, squash: 0 };  // x: along the bar, 0 to 1
  const trail = new Float32Array(TRAIL * 2);
  const fx = sparks(72);
  const pops = popups();
  // The bar's left, its middle line, its size; the ball's radius; the glass's distance from the bar.
  const geo = { x: 0, y: 0, w: 1, h: 40, r: 8, gap: 5 };
  const flash = burst();
  const words = { perfect: app.t("Perfect").toLocaleUpperCase(), good: app.t("Good").toLocaleUpperCase(),
    miss: app.t("Miss").toLocaleUpperCase() };
  const pointWords = counted((n) => number(n));
  const timesWords = counted((n) => `×${n}`);
  const bestWords = counted((n) => app.t("Best combo: {n}", { n }));
  const shareWords = counted((n) => (n < 0 ? `${-n - 1}%  ${app.t("(progress estimated)")}` : `${n}%`));
  let state = { ...START };
  let progress = session.progress();
  let edge = progress.share;
  let ended = 0;
  let wait = 0.7;  // before a ball is served
  let rest = 0;  // a swing's recovery
  let swing = 0;
  let pulse = 0;
  let wall = 0;
  let shown = 0;
  let puff = 0;
  let head = 0;
  let stamp = -1;
  let look = null;
  let viewNow = null;  // the stage's view, once it has stepped

  const measure = (view) => {
    geo.w = Math.min(view.width - 72, Math.max(view.width * 0.8, 240), 1100);
    geo.h = Math.max(24, Math.min(view.height * 0.075, 56));
    geo.gap = Math.max(3, Math.round(geo.h * 0.13));
    geo.x = (view.width - geo.w) / 2;
    geo.y = Math.round(view.height * 0.56);
    geo.r = Math.max(9, Math.min(view.height * 0.04, 30));
  };
  const edgeX = () => geo.x + edge * geo.w;
  const ballX = () => geo.x + ball.x * geo.w;
  /** The ball flies in an arc over the court, and comes down to the edge and the end. */
  const ballY = () => {
    const court = 1 - edge;
    if (!ball.live || court <= 0) return geo.y;
    const along = Math.min(1, Math.max(0, (ball.x - edge) / court));
    return geo.y - Math.sin(Math.PI * along) * Math.min(geo.h * 2.6, court * geo.w * 0.45);
  };
  const heat = () => (state.combo >= 6 ? 2 : state.combo >= 3 ? 1 : 0);
  /** The ball's wake starts where the ball is: nothing trails in from elsewhere. */
  const gather = () => {
    for (let k = 0; k < TRAIL; k += 1) [trail[k * 2], trail[k * 2 + 1]] = [ballX(), ballY()];
  };
  const say = (said, extra = "") => {
    const c = viewNow.colours;
    const colour = said === "perfect" ? c.ok : said === "good" ? c.warn : c.danger;
    const size = wordSize(viewNow);
    pops.add(words[said] + extra, Math.max(geo.x + 90, Math.min(geo.x + geo.w - 90, edgeX() + geo.h * 0.6)),
      geo.y - geo.h * 2.3, colour, said === "perfect" ? size : size * 0.78);
  };
  const lose = (view) => {
    state = scored(state, "miss");
    say("miss");
    ball.live = false;
    ball.fade = 1;
    wait = 0.75;
    view.shake(3);
  };

  return stage(box, {
    tap() {
      if (ended || rest > 0 || !viewNow) return;
      swing = 1;
      rest = 0.16;
      if (!ball.live || wait > 0) return;  // nothing to hit yet: a practice swing
      const speed = rallySpeed(1 - edge, state.combo);
      const said = ball.toward < 0 ? timing((ball.x - edge) / speed) : "miss";
      state = scored(state, said);
      if (said === "miss") {  // a swing at the air
        say("miss");
        rest = 0.3;
        return;
      }
      ball.toward = 1;
      ball.x = Math.max(ball.x, edge);
      ball.squash = 1;
      const perfect = said === "perfect";
      say(said, perfect && state.combo > 1 ? ` ×${state.combo}` : "");
      fx.burst(edgeX(), geo.y, perfect ? 8 : 4, geo.h * (perfect ? 11 : 7), 0.5, perfect ? 5 : 4,
        perfect ? GREEN : GOLD, geo.h);
      fire(flash, perfect);
      if (perfect) {
        pulse = 1;
        viewNow.shake(3 + Math.min(state.combo, 6));
        viewNow.hold(0.035);
      }
    },
    step(dt, view) {
      viewNow = view;
      measure(view);
      const was = edge;
      progress = session.progress();
      edge = progress.share;
      fx.step(dt, geo.h * 14);
      pops.step(dt);
      shown += (state.score - shown) * Math.min(1, dt * 10);
      swing = Math.max(0, swing - dt * 7);
      rest = Math.max(0, rest - dt);
      flash.life = Math.max(0, flash.life - dt * 1.8);
      pulse = Math.max(0, pulse - dt * 3);
      wall = Math.max(0, wall - dt * 5);
      ball.squash = Math.max(0, ball.squash - dt * 6);
      if (ended) {  // the bar is full: sparks along it, for a moment
        ended += dt;
        puff -= dt;
        if (puff <= 0 && ended < 2.2) {
          puff = 0.18;
          fx.burst(geo.x + Math.random() * geo.w, geo.y, 8, geo.h * 8, 0.9, 5, CONFETTI[Math.floor(Math.random() * 4)], geo.h * 5);
        }
        return;
      }
      if (progress.done && edge >= 1) {
        ended = STEP;
        fx.burst(geo.x + geo.w, geo.y, 30, geo.h * 12, 1, 5, GREEN, geo.h * 6);
        view.shake(6);
        session.finished?.({ best: state.best, score: state.score });
        return;
      }
      const speed = rallySpeed(1 - edge, state.combo);
      if (!ball.live) {  // lost in the bar, fading; then another is served from the end
        ball.x -= speed * dt;
        ball.fade = Math.max(0, ball.fade - dt * 3);
        wait -= dt;
        if (wait <= 0) {
          Object.assign(ball, { x: 1, toward: -1, live: true, fade: 1 });
          gather();
        }
        return;
      }
      if (wait > 0) { wait -= dt; return; }
      ball.x += ball.toward * speed * dt;
      if (ball.toward > 0 && ball.x >= 1) {  // off the bar's end
        ball.x = 2 - ball.x;
        ball.toward = -1;
        ball.squash = 1;
        wall = 1;
        fx.burst(geo.x + geo.w, geo.y, 4, geo.h * 4, 0.3, 3, DUST);
      }
      if (ball.x < edge) {
        // The bar caught up with the ball (a leap of progress): knocked on, no score.
        if (ball.toward > 0 || edge - was > 0.01) Object.assign(ball, { x: edge, toward: 1 });
        else if ((edge - ball.x) / speed > LATE) lose(view);
      }
      trail[head * 2] = ballX();
      trail[head * 2 + 1] = ballY();
      head = (head + 1) % TRAIL;
    },
    draw(g, view) {
      measure(view);
      const { width, height, colours: c } = view;
      const { x, y, w, h, r, gap } = geo;
      if (stamp !== view.stamp) {
        stamp = view.stamp;
        look = rallyLook(g, view, geo);
        gather();
      }
      g.drawImage(look.room.canvas, -16, -16, look.room.w, look.room.h);
      const at = x + edge * w;
      const warm = heat();
      // The job's share of the bar: its light on the glass, its body, the light flowing
      // in it, and a glow just inside its skin.
      const filled = edge * w;
      if (filled > 1) {
        const round = Math.min(h / 2, filled);
        /** Its outline, `grow` pixels out from it; `open`: not across the edge. */
        const body = (grow, open) => {
          g.beginPath();
          g.moveTo(at, y - h / 2 - grow);
          g.lineTo(x + round, y - h / 2 - grow);
          g.ellipse(x + round, y, Math.max(0.5, round + grow), h / 2 + grow, 0, -Math.PI / 2, Math.PI / 2, true);
          g.lineTo(at, y + h / 2 + grow);
          if (!open) g.closePath();
        };
        if (filled > h) {
          g.globalAlpha = 0.3;
          g.drawImage(look.halo.canvas, x - h * 0.8, y - h * 1.5, filled + h * 1.2, h * 3);
          g.globalAlpha = 1;
        }
        g.fillStyle = look.fill;
        body(0);
        g.fill();
        if (filled > h * 1.2) {
          g.strokeStyle = look.wave;
          g.lineWidth = 1.5;
          for (let k = 0; k < 2; k += 1) {
            g.globalAlpha = 0.55 - k * 0.15;
            g.beginPath();
            for (let px = x + h * 0.45; px <= at - 6; px += 10) {
              g.lineTo(px, y + Math.sin(px * 0.022 + view.time * (2.2 + k) + k * 2.1) * h * 0.2 * (k ? -1 : 1));
            }
            g.stroke();
          }
          g.strokeStyle = look.rim;
          g.globalAlpha = 0.16;
          g.lineWidth = h * 0.2;
          body(-h * 0.1, true);
          g.stroke();
          g.globalAlpha = 0.34;
          g.lineWidth = h * 0.08;
          body(-h * 0.04, true);
          g.stroke();
          g.globalAlpha = 1;
        }
      }
      if (wall > 0) shine(g, look.white, x + w + gap + h * 0.13, y, h * 1.1, wall * 0.3);  // the bar's end, struck
      if (ended) {
        fx.draw(g, look.sparks);
        const size = Math.max(26, Math.min(height * 0.09, 52));
        text(g, app.t("Done"), width / 2, Math.max(size * 0.7 + 10, height * 0.2), { size, colour: c.ink, weight: "800", font: c.font });
        text(g, pointWords(state.score), width / 2, y - h * 2.2, { size: size * 0.7, colour: c.ink, weight: "800", font: c.font });
        text(g, bestWords(state.best), width / 2, y + h / 2 + gap + wordSize(view) * 1.1,
          { size: wordSize(view) * 0.52, colour: c.ink3, font: c.font });
        return;
      }
      if (flash.life > 0) drawBurst(g, flash, at, y, h, look.burst[flash.strong ? 0 : 1]);
      if (ball.live && wait <= 0) {  // its wake, a streak that narrows behind it; its shadow on the court
        /** The wake from the `from`th oldest place on: out along one side, back along the other. */
        const wake = (from) => {
          g.beginPath();
          for (let side = 1; side >= -1; side -= 2) {
            for (let n = from; n < TRAIL; n += 1) {
              const k = side > 0 ? n : TRAIL - 1 - (n - from);
              const [i, next, prev] = [k, Math.min(TRAIL - 1, k + 1), Math.max(0, k - 1)].map((at) => ((head + at) % TRAIL) * 2);
              const [dx, dy] = [trail[next] - trail[prev], trail[next + 1] - trail[prev + 1]];
              const half = (side * r * 0.85 * (k + 1 - from)) / (TRAIL - from) / (Math.hypot(dx, dy) || 1);
              g.lineTo(trail[i] - dy * half, trail[i + 1] + dx * half);
            }
          }
          g.fill();
        };
        g.fillStyle = look.trail[warm];
        g.globalAlpha = 0.22;
        wake(0);
        g.globalAlpha = 0.3;
        wake(TRAIL >> 1);
        g.globalAlpha = 0.14;
        g.fillStyle = c.ink;
        g.beginPath();
        g.arc(ballX(), y, Math.min(r * 0.7, h * 0.42), 0, TAU);
        g.fill();
        g.globalAlpha = 1;
      }
      if (wait <= 0 || !ball.live) {
        const [bx, by] = [ballX(), ballY()];
        const [rx, ry] = [r * (1 - 0.25 * ball.squash), r * (1 + 0.25 * ball.squash)];
        if (ball.live) shine(g, look.glows[warm], bx, by, r * (2.8 + warm * 0.4), 0.7);
        g.globalAlpha = ball.live ? 1 : ball.fade;
        g.drawImage(look.balls[warm].canvas, bx - rx, by - ry, rx * 2, ry * 2);
        g.globalAlpha = 1;
      }
      // The edge the player holds: a blade, flaring with a swing.
      const struck = swing > 0 && state.last !== "miss";  // a swing at the air only stirs it
      const flare = state.last === "perfect" ? look.green : look.gold;
      shine(g, struck ? flare : look.white, at, y, h * (1.1 + swing * (struck ? 1.6 : 0.3)), 0.2 + swing * (struck ? 0.6 : 0.12));
      g.fillStyle = c.metal;
      g.strokeStyle = c.metal;  // a thin line of its own colour rounds its corners
      g.lineJoin = "round";
      g.lineWidth = 2;
      blade(g, at, y, Math.max(6, h * 0.25) * (1 + swing * 0.35), h * BLADE * (1 + swing * 0.1));
      g.fill();
      g.stroke();
      fx.draw(g, look.sparks);
      pops.draw(g, c.font);
      // The score, large over the court; the combo under it, swelling with each Perfect.
      const size = Math.max(30, Math.min(height * 0.1, 60));
      const top = Math.max(size * 0.7 + 10, height * 0.16);
      text(g, pointWords(Math.round(shown)), width / 2, top, { size: size * (1 + pulse * 0.12), colour: c.ink, weight: "800", font: c.font });
      if (state.combo >= 2) {
        text(g, timesWords(state.combo), width / 2, top + size * 0.78, { size: size * (0.46 + pulse * 0.16),
          colour: look.trail[Math.max(1, warm)], weight: "800", font: c.font });
      }
      const small = wordSize(view) * 0.52;
      // Below the blade's reach: at either end of the bar it would cross them.
      const under = y + (h * BLADE * 1.1) / 2 + gap + small * 0.7;
      text(g, shareWords(progress.estimated ? -Math.floor(edge * 100) - 1 : Math.floor(edge * 100)), x, under,
        { size: small, colour: c.ink3, align: "left", font: c.font });
      text(g, bestWords(state.best), x + w, under, { size: small, colour: c.ink3, align: "right", font: c.font });
      if (state.score === 0) {
        text(g, app.t("Tap, or press Space, as the ball meets the bar's edge, to hit it back"), width / 2, height - 22,
          { size: Math.max(13, small * 0.85), colour: c.ink3, font: c.font });
      }
    },
  });
}

/** A box's outline, its left corners rounded by `left` and its right ones by `right`. */
function box(g, x, y, w, h, left, right) {
  g.beginPath();
  g.moveTo(x + left, y);
  g.arcTo(x + w, y, x + w, y + h, right);
  g.arcTo(x + w, y + h, x, y + h, right);
  g.arcTo(x, y + h, x, y, left);
  g.arcTo(x, y, x + w, y, left);
  g.closePath();
}

/** The blade about (x, y): its long side on the left, its short one on the right, the
 * slanted ends between them bowed out a little. */
function blade(g, x, y, wide, tall) {
  const [left, right, top, low] = [x - wide / 2, x + wide / 2, y - tall / 2, y + tall / 2];
  const slant = wide * 0.9;
  g.beginPath();
  g.moveTo(left, low);
  g.lineTo(left, top);
  g.quadraticCurveTo(x + wide * 0.25, top + slant * 0.1, right, top + slant);
  g.lineTo(right, low - slant);
  g.quadraticCurveTo(x + wide * 0.25, low - slant * 0.1, left, low);
  g.closePath();
}

/** A hit's burst: arcs along a circle, darts flying out from its middle, a few bits. */
function burst() {
  return { life: 0, strong: false, arcs: new Float32Array(ARCS * 3), darts: new Float32Array(DARTS * 4),
    bits: new Float32Array(BITS * 4) };
}

/** Sets a burst off, its parts placed afresh: `strong` for a Perfect. */
function fire(flash, strong) {
  flash.life = 1;
  flash.strong = strong;
  const from = Math.random() * TAU;
  for (let k = 0; k < ARCS; k += 1) {  // where it starts, how far round it goes, how thick
    flash.arcs[k * 3] = from + (k + (Math.random() - 0.5) * 0.4) * (TAU / ARCS);
    flash.arcs[k * 3 + 1] = (TAU / ARCS) * (0.5 + Math.random() * 0.4);
    flash.arcs[k * 3 + 2] = 0.6 + Math.random() * 0.4;
  }
  for (let k = 0; k < DARTS; k += 1) {  // its way, how far out its tail starts, how long, how thick
    flash.darts[k * 4] = (k + Math.random() * 0.8) * (TAU / DARTS);
    flash.darts[k * 4 + 1] = 0.4 + Math.random() * 0.9;
    flash.darts[k * 4 + 2] = 0.5 + Math.random() * 1.1;
    flash.darts[k * 4 + 3] = 0.6 + Math.random() * 0.4;
  }
  for (let k = 0; k < BITS; k += 1) {  // its way, how far out, how big, how it is turned
    flash.bits[k * 4] = Math.random() * TAU;
    flash.bits[k * 4 + 1] = 0.9 + Math.random() * 0.8;
    flash.bits[k * 4 + 2] = 0.6 + Math.random() * 0.4;
    flash.bits[k * 4 + 3] = Math.random() * TAU;
  }
}

/**
 * A burst around (x, y), for a bar `h` tall, in two fills: `body` for its arcs, half
 * its darts and its bits, `light` for the other darts. An arc is a band along the
 * circle that comes to a point at each end, some with a barb standing off them; a dart
 * has a round head leading and a tail thinning to nothing behind it; a bit is a small
 * square. All of it spreads fast, then settles and thins away.
 */
function drawBurst(g, flash, x, y, h, [body, light]) {
  const gone = 1 - flash.life;
  const out = 1 - flash.life ** 3;
  const size = flash.strong ? 1 : 0.7;
  const each = flash.strong ? 1 : 2;  // a lesser hit shows every other part
  const radius = h * size * (0.95 + 0.55 * out);
  const dart = (k) => {
    const way = flash.darts[k * 4];
    const [ax, ay] = [Math.cos(way), Math.sin(way)];
    const tail = radius * flash.darts[k * 4 + 1] + out * h * 0.45;
    const head = tail + h * size * flash.darts[k * 4 + 2] * (1 - gone * 0.4);
    const wide = h * 0.075 * flash.darts[k * 4 + 3] * (1 - gone * 0.5);
    const [hx, hy] = [x + ax * head, y + ay * head];
    g.moveTo(x + ax * tail, y + ay * tail);
    g.lineTo(hx - ay * wide, hy + ax * wide);
    g.arc(hx, hy, wide, way + Math.PI / 2, way - Math.PI / 2, true);
    g.closePath();
  };
  g.globalAlpha = Math.min(1, flash.life * 3);
  g.fillStyle = body;
  g.beginPath();
  for (let k = 0; k < ARCS; k += each) {
    const start = flash.arcs[k * 3] + out * 0.4;
    const span = flash.arcs[k * 3 + 1] * (1 - gone * 0.4);
    const half = h * 0.09 * flash.arcs[k * 3 + 2] * (1 - gone * 0.5);
    const lip = Math.min(0.06, span / 3);
    g.moveTo(x + Math.cos(start) * radius, y + Math.sin(start) * radius);
    g.arc(x, y, radius + half, start + lip, start + span - lip);
    g.lineTo(x + Math.cos(start + span) * radius, y + Math.sin(start + span) * radius);
    g.arc(x, y, radius - half, start + span - lip, start + lip, true);
    g.closePath();
    if (k % 3 === 0) {
      const at = start + span * 0.5;
      const [from, tip] = [radius + half * 0.5, radius + half + h * 0.2 * (1 - gone)];
      g.moveTo(x + Math.cos(at - 0.07) * from, y + Math.sin(at - 0.07) * from);
      g.lineTo(x + Math.cos(at) * tip, y + Math.sin(at) * tip);
      g.lineTo(x + Math.cos(at + 0.07) * from, y + Math.sin(at + 0.07) * from);
      g.closePath();
    }
  }
  for (let k = 1; k < DARTS; k += 2 * each) dart(k);
  for (let k = 0; k < BITS; k += each) {
    const way = flash.bits[k * 4];
    const far = radius * flash.bits[k * 4 + 1] + out * h * 0.4;
    const [cx, cy] = [x + Math.cos(way) * far, y + Math.sin(way) * far];
    const turn = flash.bits[k * 4 + 3] + gone * 2;
    const reach = h * 0.1 * flash.bits[k * 4 + 2] * (1 - gone * 0.4);
    const [ux, uy] = [Math.cos(turn) * reach, Math.sin(turn) * reach];
    g.moveTo(cx + ux, cy + uy);
    g.lineTo(cx - uy, cy + ux);
    g.lineTo(cx - ux, cy - uy);
    g.lineTo(cx + uy, cy - ux);
    g.closePath();
  }
  g.fill();
  g.fillStyle = light;
  g.beginPath();
  for (let k = 0; k < DARTS; k += 2 * each) dart(k);
  g.fill();
  g.globalAlpha = 1;
}

/**
 * What the rally is painted with, made once a size or theme: the room (its grid, its
 * dark corners, the tube with its tenths and its end), the fill's own light, a picture
 * of the ball for each heat (cool, warm, hot), and the glows.
 */
function rallyLook(g, view, geo) {
  const c = view.colours;
  const { width, height } = view;
  const { x, y, w, h, gap } = geo;
  const sharp = sharpness();
  const frame = c.mix("line", "ink3", 0.55);
  const floor = c.blend("sunk", "bg", 0.3);
  const room = sheet(width + 32, height + 32, sharp, (to) => {
    to.translate(16, 16);
    to.fillStyle = `rgb(${floor.join(", ")})`;
    to.fillRect(-16, -16, width + 32, height + 32);
    const cell = Math.max(36, Math.min(90, width / 16));  // the grid, ruled from the bar's middle
    to.fillStyle = c.line;
    to.globalAlpha = 0.4;
    for (let gx = (width / 2) % cell; gx < width + 16; gx += cell) to.fillRect(Math.round(gx), -16, 1, height + 32);
    for (let gy = y % cell; gy < height + 16; gy += cell) to.fillRect(-16, Math.round(gy), width + 32, 1);
    to.fillStyle = c.ink3;
    for (let i = 0; i < MOTES.length; i += 2) to.fillRect(MOTES[i] * width, MOTES[i + 1] * height, 2, 2);
    to.globalAlpha = 1;
    const dark = floor.map((part) => Math.round(part * 0.45)).join(", ");  // the corners fall away
    const corners = to.createRadialGradient(width / 2, y, Math.min(width, height) * 0.3, width / 2, y, Math.max(width, height) * 0.75);
    corners.addColorStop(0, `rgba(${dark}, 0)`);
    corners.addColorStop(1, `rgba(${dark}, 0.6)`);
    to.fillStyle = corners;
    to.fillRect(-16, -16, width + 32, height + 32);
    // The tube: glass around a hollow, round at its start and flat against its end-stop.
    // The hollow lies in shadow under its top and against its end; a mark every twentieth.
    const glass = Math.max(3, h * 0.12);
    const [left, top, long, deep] = [x - gap, y - h / 2 - gap, w + gap * 2, h + gap * 2];
    box(to, left, top, long, deep, deep / 2, 2);
    to.fillStyle = c.mix("bg", "line", 0.06);
    to.fill();
    to.save();
    to.clip();
    const shadow = floor.map((part) => Math.round(part * 0.5)).join(", ");
    const shaded = (fromX, fromY, toX, toY) => {
      const dim = to.createLinearGradient(fromX, fromY, toX, toY);
      dim.addColorStop(0, `rgba(${shadow}, 0.85)`);
      dim.addColorStop(0.6, `rgba(${shadow}, 0.55)`);
      dim.addColorStop(1, `rgba(${shadow}, 0)`);
      to.fillStyle = dim;
    };
    shaded(0, top, 0, top + deep * 0.45);
    to.fillRect(left, top, long, deep * 0.45);
    shaded(left + long, 0, left + long - deep * 0.6, 0);
    to.fillRect(left + long - deep * 0.6, top, deep * 0.6, deep);
    to.restore();
    to.fillStyle = frame;
    to.globalAlpha = 0.75;
    for (let mark = 1; mark < 20; mark += 1) {
      const tall = h * (mark % 2 ? 0.2 : 0.34);
      to.fillRect(Math.round(x + (w * mark) / 20) - 1, y - tall / 2, 2, tall);
    }
    to.globalAlpha = 1;
    box(to, left - glass / 2, top - glass / 2, long + glass / 2, deep + glass, (deep + glass) / 2, 1);
    to.strokeStyle = frame;
    to.lineWidth = glass;
    to.stroke();
    const stop = Math.max(8, h * 0.27);
    box(to, left + long, y - h * 0.9, stop, h * 1.8, stop * 0.3, stop * 0.3);
    to.fillStyle = frame;
    to.fill();
  });
  const fill = g.createLinearGradient(0, y - h / 2, 0, y + h / 2);
  fill.addColorStop(0, c.mix("accent", "light", 0.32));  // lighter above its middle, deeper below
  fill.addColorStop(0.5, c.mix("accent", "light", 0.12));
  fill.addColorStop(0.5, c.mix("accent", "sunk", 0.1));
  fill.addColorStop(1, c.mix("accent", "sunk", 0.24));
  /** A ball lit from the upper left: its light, its body, its dark side. */
  const sphere = (light, body, dark) => sheet(48, 48, sharp, (to) => {
    const round = to.createRadialGradient(17, 16, 2, 24, 24, 24);
    round.addColorStop(0, light);
    round.addColorStop(0.45, body);
    round.addColorStop(1, dark);
    to.fillStyle = round;
    to.beginPath();
    to.arc(24, 24, 23.5, 0, TAU);
    to.fill();
  });
  const cool = c.blend("light", "accent", 0.45);
  const hot = c.blend("danger", "warn", 0.3);
  return {
    room, fill,
    wave: c.mix("accent", "metal", 0.7),
    rim: c.mix("accent", "light", 0.75),
    halo: glow(c.rgb.accent),
    burst: [[c.ok, c.mix("ok", "light", 0.6)], [c.warn, c.mix("warn", "light", 0.6)]],
    balls: [
      sphere(c.light, `rgb(${cool.join(", ")})`, c.mix("accent", "sunk", 0.3)),
      sphere(c.mix("warn", "light", 0.75), c.warn, c.mix("warn", "danger", 0.7)),
      sphere(c.mix("warn", "light", 0.6), `rgb(${hot.join(", ")})`, c.mix("danger", "sunk", 0.4)),
    ],
    glows: [glow(cool), glow(c.rgb.warn), glow(hot)],
    trail: [`rgb(${cool.join(", ")})`, c.warn, `rgb(${hot.join(", ")})`],
    green: glow(c.rgb.ok), gold: glow(c.rgb.warn), white: glow(c.rgb.metal),
    sparks: [c.ink3, c.warn, c.danger, c.accent, c.ok, c.ink],
  };
}
