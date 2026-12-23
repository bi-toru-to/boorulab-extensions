// The games' rules, apart from any drawing, so they can be tested on their own: which
// kind of game a job gets, how far along it is, what the runner meets and how a dive
// scores, and how a swing at the bar's edge scores.

/** A job expected to take at least this long, in seconds, gets a long game. */
export const LONG_AFTER = 20;

/** Whether a job is still going. */
export const isRunning = (job) => job?.state === "running" || job?.state === "queued";

/**
 * How far along a job is, 0 to 1, and whether that is the server's measure or a guess:
 * the share of a whole run where the server knows it, else the step's own count, else
 * a guess from the time it has run that nears but never reaches the end.
 */
export function progressOf(job, elapsed) {
  if (!job) return { share: 0, estimated: true };
  if (!isRunning(job)) return { share: 1, estimated: false };
  const p = job.progress || {};
  if (p.overall && typeof p.fraction === "number") return { share: clamp(p.fraction), estimated: false };
  if (p.total) return { share: clamp(p.done / p.total), estimated: true };
  return { share: Math.min(0.95, 1 - Math.exp(-Math.max(0, elapsed) / 15)), estimated: true };
}

/** "long" or "short": a job whose time left is known and that will run past LONG_AFTER
 * seconds in all is long; one with no estimate yet is short (a short game loops, so it
 * suits any wait). */
export function kindFor(job, elapsed) {
  const eta = job?.progress?.eta;
  return typeof eta === "number" && elapsed + eta >= LONG_AFTER ? "long" : "short";
}

/** A random entry of `list` (rng returns 0 <= x < 1), or null for none. */
export function pick(list, rng = Math.random) {
  return list.length ? list[Math.min(list.length - 1, Math.floor(rng() * list.length))] : null;
}

// ----------------------------------------------------------------- Progress Runner
//
// The track is measured in units (a unit is about the runner's height) and seconds, so
// the game plays the same in a small panel and a large one.

/** The stretch of the journey, 0 to 3: a new one every quarter of real progress. */
export const stageOf = (share) => Math.min(3, Math.floor(clamp(share) * 4));

/** How fast the track goes by (units a second), how long between courses (seconds) and
 * the most rocks a garden has, by stage: a little tougher each quarter. */
export function pace(stage) {
  return { speed: 7 + stage, gap: [1.7, 1.5, 1.3, 1.15][stage], garden: 2 + Math.min(2, stage) };
}

/** The finish line shows from here on, so the runner meets it as the job ends. */
export const FINISH_AT = 0.97;

/** A leap's speed up and the pull down, in units a second (the pull a second more).
 * Near its top the pull eases: while the runner rises or falls slower than FLOAT, the
 * pull is FLOAT_PULL of itself, so a leap hangs a moment. */
export const JUMP = 16;
export const GRAVITY = 42;
export const FLOAT = 4.5;
export const FLOAT_PULL = 0.5;

/** A dive does not snap downward. It starts from no more than DIVE_FROM upward (what is
 * left of the leap is let go), gathers speed by DIVE_PULL a second up to DIVE, and
 * within FLARE units of the ground eases off to TOUCH as the paws come under. A rock
 * stands about that high, so it is met near full speed. BOUNCE: the speed up off a
 * smashed rock. */
export const DIVE = -28;
export const DIVE_PULL = 140;
export const DIVE_FROM = 1.5;
export const FLARE = 1.2;
export const TOUCH = -7;
export const BOUNCE = 15;

/** Seconds from one rock of a garden to the next: a bounce and a dive apart. */
export const HOP = 0.65;

/** `dt` seconds of flight for a body {y, vy, diving}: y units above the ground, vy
 * units a second upward. Changes the body. */
export function fly(body, dt) {
  if (body.diving) {
    const most = body.y < FLARE ? TOUCH + (DIVE - TOUCH) * (body.y / FLARE) : DIVE;
    body.vy = Math.max(most, body.vy - DIVE_PULL * dt);
  } else {
    body.vy -= GRAVITY * (Math.abs(body.vy) < FLOAT ? FLOAT_PULL : 1) * dt;
  }
  body.y = Math.max(0, body.y + body.vy * dt);
}

/** Turns a body in the air into a dive. */
export function dive(body) {
  body.diving = true;
  body.vy = Math.min(body.vy, DIVE_FROM);
}

/** A leap from the ground, sampled: its height every TICK seconds, to its landing. */
const TICK = 1 / 240;
const LEAP = (() => {
  const body = { y: 0, vy: JUMP, diving: false };
  const heights = [0];
  do {
    fly(body, TICK);
    heights.push(body.y);
  } while (body.y > 0);
  return heights;
})();

/** A leap's seconds in the air, and its height `seconds` after leaving the ground. */
export const ALOFT = (LEAP.length - 1) * TICK;
export function leapHeight(seconds) {
  const at = Math.min(LEAP.length - 1, Math.max(0, seconds / TICK));
  const from = Math.floor(at);
  return LEAP[from] + ((LEAP[Math.min(LEAP.length - 1, from + 1)] - LEAP[from]) * (at - from));
}

/**
 * What meeting a rock does: "smash" for a dive that comes down on it, "stumble" for
 * running or falling into it, null for clear of it. `off` is how far the rock's middle
 * is from the runner and `height` the runner's feet above the ground, in units; `rock`
 * is the rock's height. A dive is forgiven a little more width than a stumble takes.
 */
export function meeting(off, height, diving, rock = 1) {
  if (diving) return Math.abs(off) <= 0.95 && height <= rock ? "smash" : null;
  return Math.abs(off) <= 0.7 && height < rock * 0.85 ? "stumble" : null;
}

/** A smash's points: the chain counts the rocks smashed since the runner last touched
 * the ground, this one included, and each is worth more than the last. */
export const smashPoints = (chain) => 50 * Math.max(1, chain);

/** A coin's points: more while a chain is on. */
export const coinPoints = (chain) => 10 * (1 + Math.max(0, chain));

/**
 * The next course of the track: {things: [{kind: "rock" | "coin", x, y, h}], length},
 * x in units from where the course starts, y the height of a coin's middle, h a rock's
 * height. One of three: coins along a jump's arc; a rock with coins over it; a garden
 * of rocks a bounce apart, a coin over each, to smash in one chain.
 */
export function course(stage, rng = Math.random) {
  const { speed, garden } = pace(stage);
  const aloft = ALOFT;
  const things = [];
  const coinAt = (seconds) => things.push({ kind: "coin", x: speed * seconds, y: leapHeight(seconds) + 0.6 });
  const rock = (x) => things.push({ kind: "rock", x, y: 0, h: 0.8 + 0.4 * rng() });
  const roll = rng();
  if (roll < 0.25) {
    for (let k = 1; k <= 5; k += 1) coinAt((aloft * k) / 6);
    return { things, length: speed * aloft };
  }
  if (roll < 0.55) {
    rock((speed * aloft) / 2);
    for (const k of [1.5, 3, 4.5]) coinAt((aloft * k) / 6);
    return { things, length: speed * aloft };
  }
  const rocks = 2 + Math.min(garden - 2, Math.floor(rng() * (garden - 1)));
  for (let i = 0; i < rocks; i += 1) {
    rock(i * speed * HOP);
    things.push({ kind: "coin", x: i * speed * HOP, y: 2.3 });
  }
  return { things, length: (rocks - 1) * speed * HOP };
}

// --------------------------------------------------------------- Stop at the Edge
//
// The bar is 0 to 1; its leading edge is the job's progress, and the court is what is
// left of the bar past the edge. A ball flies from the edge to the bar's end and back.

/** A swing later than this many seconds after the ball met the edge has lost it. */
export const LATE = 0.12;

/** How a swing scores: how far off in time, in seconds, the ball is from the edge. */
export function timing(seconds) {
  const off = Math.abs(seconds);
  return off <= 0.05 ? "perfect" : off <= LATE ? "good" : "miss";
}

/** The shortest a trip to the bar's end and back may take, in seconds. */
export const ROUND = 0.6;

/** The ball's speed, in bars a second: faster with each Perfect in a row (`heat`), but
 * never so fast that the trip there and back takes under ROUND seconds, so the rally
 * quickens as the court shrinks and stays playable to the end. */
export function rallySpeed(court, heat) {
  const want = 0.9 * (1 + 0.12 * Math.min(8, Math.max(0, heat)));
  return Math.max(0.05, Math.min(want, (2 * clamp(court)) / ROUND));
}

/** The score after a swing: Perfects in a row build the combo, anything else ends it;
 * the best combo is kept. */
export function scored(state, said) {
  const combo = said === "perfect" ? state.combo + 1 : 0;
  const points = said === "perfect" ? 100 * Math.max(1, combo) : said === "good" ? 40 : 0;
  return { combo, best: Math.max(state.best, combo), score: state.score + points, last: said };
}

export const START = Object.freeze({ combo: 0, best: 0, score: 0, last: null });

function clamp(x) {
  return Number.isFinite(x) ? Math.min(1, Math.max(0, x)) : 0;
}
