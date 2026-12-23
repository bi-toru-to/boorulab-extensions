// The games' rules: which kind a job gets, how far along it is, the runner's
// stretches, courses and dives, which of the fox's frames shows, and how a swing at
// the bar's edge scores.

import assert from "node:assert/strict";
import { test } from "node:test";

import { ALOFT, BOUNCE, DIVE, DIVE_FROM, FINISH_AT, GRAVITY, HOP, JUMP, LATE, LONG_AFTER, ROUND, START, TOUCH, coinPoints,
  course, dive, fly, kindFor, leapHeight, meeting, pace, pick, progressOf, rallySpeed, scored, smashPoints, stageOf, timing }
  from "../minigame/web/logic.js";
import { FRAMES, HELD, RESUME, RUN, foxFrame } from "../minigame/web/fox.js";

const running = (progress) => ({ state: "running", progress });

/** A random source that gives the same numbers every time. */
function seeded(seed) {
  let n = seed;
  return () => {
    n = (n * 1103515245 + 12345) % 2147483648;
    return n / 2147483648;
  };
}

test("a job's progress: the whole run's, else the step's, else a guess that never ends", () => {
  assert.deepEqual(progressOf(running({ overall: true, fraction: 0.4, done: 3, total: 10 }), 5),
    { share: 0.4, estimated: false });
  assert.deepEqual(progressOf(running({ done: 3, total: 10 }), 5), { share: 0.3, estimated: true });
  const guess = progressOf(running(null), 1000);
  assert.ok(guess.estimated && guess.share <= 0.95 && guess.share > 0.9);
  assert.equal(progressOf(running(null), 0).share, 0);
  assert.deepEqual(progressOf({ state: "done" }, 3), { share: 1, estimated: false });
  assert.equal(progressOf(running({ overall: true, fraction: 7 }), 0).share, 1);
});

test("a job expected past the limit gets a long game; one with no estimate a short one", () => {
  assert.equal(kindFor(running({ eta: LONG_AFTER }), 0), "long");
  assert.equal(kindFor(running({ eta: 10 }), 15), "long");
  assert.equal(kindFor(running({ eta: 5 }), 2), "short");
  assert.equal(kindFor(running({}), 60), "short");
  assert.equal(pick([], () => 0.5), null);
  assert.equal(pick(["a", "b"], () => 0.99), "b");
});

test("every quarter of progress is a new, slightly tougher stretch", () => {
  assert.deepEqual([0, 0.24, 0.25, 0.5, 0.99, 1].map(stageOf), [0, 0, 1, 2, 3, 3]);
  assert.ok(pace(3).speed > pace(0).speed && pace(3).gap < pace(0).gap && pace(3).garden > pace(0).garden);
  assert.ok(FINISH_AT < 1);
});

test("a dive onto a rock smashes it; running or falling into one is a stumble", () => {
  assert.equal(meeting(0, 0.9, true, 1), "smash");
  assert.equal(meeting(0.9, 0, true, 1), "smash", "a dive is forgiven a near miss");
  assert.equal(meeting(0, 2, true, 1), null, "still above it");
  assert.equal(meeting(1.2, 0, true, 1), null, "landed short of it");
  assert.equal(meeting(0, 0, false, 1), "stumble");
  assert.equal(meeting(0.3, 0.5, false, 1), "stumble", "a fall onto it, without a dive");
  assert.equal(meeting(0.9, 0, false, 1), null, "not there yet");
  assert.equal(meeting(0, 1.5, false, 1), null, "jumped clear");
  assert.deepEqual([1, 2, 3].map(smashPoints), [50, 100, 150]);
  assert.deepEqual([0, 1, 3].map(coinPoints), [10, 20, 40]);
});

/** A body flown at sixty frames a second until `done`, or two seconds: the seconds it took. */
function flown(body, done, each = () => {}) {
  let seconds = 0;
  while (!done(body, seconds) && seconds < 2) {
    each(body, seconds);
    fly(body, 1 / 60);
    seconds += 1 / 60;
  }
  return seconds;
}

test("a leap hangs at its top and clears a rock at every stretch's speed", () => {
  // The same leap under the full pull all the way would be shorter in the air.
  assert.ok(ALOFT > (2 * JUMP) / GRAVITY + 0.15, `${ALOFT.toFixed(2)} s in the air`);
  assert.ok(Math.abs(flown({ y: 0, vy: JUMP, diving: false }, (body, t) => t > 0 && body.y === 0) - ALOFT) < 0.03);
  // Most of what was added is spent near the top: more than a third of the leap is within half a unit of it.
  let [top, near, clear] = [0, 0, 0];
  for (let t = 0; t <= ALOFT; t += 1 / 240) top = Math.max(top, leapHeight(t));
  for (let t = 0; t <= ALOFT; t += 1 / 240) {
    if (leapHeight(t) > top - 0.5) near += 1 / 240;
    if (leapHeight(t) > 1.2) clear += 1 / 240;
  }
  assert.ok(top > 3 && top < 3.6, `${top.toFixed(2)} units high`);
  assert.ok(near > ALOFT / 3, `${near.toFixed(2)} s near the top`);
  // In the air above a rock's reach for as long as the rock takes to pass under.
  for (const stage of [0, 1, 2, 3]) assert.ok(clear > 1.4 / pace(stage).speed + 0.2, `stage ${stage}`);
  assert.equal(leapHeight(0), 0);
  assert.equal(leapHeight(ALOFT + 1), 0);
  // From one rock of a garden, a bounce is still in the air when the next comes under.
  assert.ok(flown({ y: 1, vy: BOUNCE, diving: false }, (body) => body.y === 0) > HOP);
});

test("a dive eases in and out: it gathers speed, is faster than a fall, and slows for the ground", () => {
  const body = { y: 3.2, vy: 9, diving: false };
  dive(body);
  assert.ok(body.diving && body.vy <= DIVE_FROM, "what is left of the leap is let go");
  const speeds = [];
  const seconds = flown(body, (it) => it.y === 0, (it) => speeds.push(it.vy));
  // It does not snap to its speed: the first frames are slow, each faster than the last.
  assert.ok(speeds[1] > DIVE / 4 && speeds[2] < speeds[1] && speeds[3] < speeds[2]);
  assert.ok(Math.min(...speeds) < DIVE * 0.8, "from a leap's height it comes near its full speed");
  // Near the ground it eases off, and touches down far slower than it fell.
  assert.ok(speeds.at(-1) > DIVE / 2 && speeds.at(-1) <= TOUCH + 4, `${speeds.at(-1)}`);
  for (const speed of speeds) assert.ok(speed >= DIVE);
  // Still much quicker down than falling, so it is worth the tap.
  const falling = flown({ y: 3.2, vy: 0, diving: false }, (it) => it.y === 0);
  assert.ok(seconds < falling * 0.6, `${seconds.toFixed(2)} s against ${falling.toFixed(2)} s`);
  // A rock is met before the easing off has taken much: at more than three quarters of full speed.
  const onto = { y: 3.2, vy: 0, diving: false };
  dive(onto);
  flown(onto, (it) => it.y <= 1);
  assert.ok(onto.vy < DIVE * 0.75, `${onto.vy}`);
});

test("a garden can be smashed in one chain at every stretch: there is time to dive onto the next rock", () => {
  for (const stage of [0, 1, 2, 3]) {
    const { speed } = pace(stage);
    let window = 0;  // the seconds, after a smash, in which a dive begun lands on the next rock
    for (let diveAt = 0; diveAt < 1; diveAt += 1 / 60) {
      const body = { y: 1, vy: BOUNCE, diving: false };
      let smashed = false;
      flown(body, (it, t) => {
        smashed ||= t > 0 && meeting(speed * (HOP - t), it.y, it.diving, 1) === "smash";
        return smashed || (t > 0 && it.y === 0);
      }, (it, t) => { if (!it.diving && t >= diveAt) dive(it); });
      if (smashed) window += 1 / 60;
    }
    assert.ok(window >= 0.15, `stage ${stage}: ${window.toFixed(2)} s`);
    assert.ok(window <= 0.45, `stage ${stage}: ${window.toFixed(2)} s is no test of timing`);
  }
});

test("a course is coins on a jump's arc, a rock under coins, or a garden to chain", () => {
  const rng = seeded(11);
  const seen = new Set();
  for (let i = 0; i < 300; i += 1) {
    const stage = i % 4;
    const made = course(stage, rng);
    const rocks = made.things.filter((thing) => thing.kind === "rock");
    const coins = made.things.filter((thing) => thing.kind === "coin");
    seen.add(rocks.length > 1 ? "garden" : rocks.length ? "rock" : "coins");
    assert.ok(made.length > 0 && coins.length > 0);
    assert.ok(rocks.length <= pace(stage).garden);
    for (const rock of rocks) assert.ok(rock.h >= 0.8 && rock.h <= 1.2 && rock.x >= 0 && rock.x <= made.length);
    for (const coin of coins) assert.ok(coin.y > 0.6 && coin.y < 4 && coin.x >= 0 && coin.x <= made.length);
    // A garden's rocks are a bounce apart, whatever the speed.
    for (let k = 1; k < rocks.length; k += 1) {
      assert.ok(Math.abs(rocks[k].x - rocks[k - 1].x - pace(stage).speed * HOP) < 1e-9);
    }
  }
  assert.deepEqual([...seen].sort(), ["coins", "garden", "rock"]);
  assert.equal(course(0, () => 0.99).things.filter((thing) => thing.kind === "rock").length, 2);
  assert.equal(course(3, () => 0.99).things.filter((thing) => thing.kind === "rock").length, 4);
});

test("a swing scores by how far off in time the ball is from the edge", () => {
  assert.deepEqual([0, 0.05, -0.05, 0.08, -LATE, 0.2, Infinity].map(timing),
    ["perfect", "perfect", "perfect", "good", "good", "miss", "miss"]);
  let state = START;
  for (const said of ["perfect", "perfect", "good", "perfect"]) state = scored(state, said);
  assert.deepEqual(state, { combo: 1, best: 2, score: 100 + 200 + 40 + 100, last: "perfect" });
  assert.equal(scored(state, "miss").combo, 0);
});

test("the ball quickens with Perfects in a row, and the rally with the shrinking court", () => {
  assert.ok(rallySpeed(1, 4) > rallySpeed(1, 0));
  assert.equal(rallySpeed(1, 8), rallySpeed(1, 50), "the heat has a top");
  // The trip to the bar's end and back gets shorter as the bar fills, but never under ROUND.
  const trip = (court, heat) => (2 * court) / rallySpeed(court, heat);
  assert.ok(trip(0.5, 0) < trip(1, 0));
  for (const court of [1, 0.5, 0.2, 0.05]) {
    for (const heat of [0, 4, 8]) assert.ok(trip(court, heat) >= ROUND - 1e-9, `${court} ${heat}`);
  }
  // A window to hit the ball is always shorter than its trip, so it cannot be hit by chance.
  assert.ok(2 * LATE < ROUND);
  assert.ok(rallySpeed(0, 3) > 0, "a full bar leaves the ball a speed, not a division by nothing");
});

test("the fox's poses: each action passes into the next by a pose of its own", () => {
  const shown = new Set();
  const held = {};
  const order = [];
  const show = (state) => {
    const name = foxFrame(state);
    assert.ok(FRAMES[name], name);
    shown.add(name);
    held[name] = (held[name] ?? 0) + 1;
    if (order.at(-1) !== name) order.push(name);
    return name;
  };
  // The gallop turns through its six poses with the ground covered, wherever it is counted from.
  assert.deepEqual([0, 1, 2, 3, 4, 5].map((k) => show({ stride: 7 + (k + 0.5) / 6 })), RUN);
  assert.equal(foxFrame({ stride: -0.01 }), "run-5");
  // A leap, sixty frames a second: off the ground, up, over the top, down, pressed flat, sprung up, and on.
  order.length = 0;
  const fox = { y: 0, vy: JUMP, diving: false, stumble: 0, landed: 0, rebound: 0, stride: 0.7 };
  show({ ...fox, vy: 0 });
  flown(fox, (it, t) => t > 0 && it.y === 0, show);
  show({ landed: HELD.land + HELD.settle });
  show({ landed: HELD.settle });
  show({ stride: RESUME });
  assert.deepEqual(order, ["run-4", "launch", "rise", "apex-up", "apex-over", "fall", "land", "settle", "run-1"]);
  for (const name of ["launch", "rise", "apex-up", "apex-over", "fall"]) {
    assert.ok(held[name] >= 4, `${name} is held long enough to be seen: ${held[name]}`);
  }
  // A dive to the ground: curled while it gathers, long and nose first, paws under it at the last.
  order.length = 0;
  const diver = { y: 3.2, vy: 6, diving: false };
  dive(diver);
  flown(diver, (it) => it.y === 0, show);
  assert.deepEqual(order, ["tuck", "dive", "flare"]);
  for (const name of order) assert.ok(held[name] >= 3, `${name}: ${held[name]}`);
  // Onto a rock it is still nose first; off it, pressed, then up again.
  assert.equal(show({ y: 1, vy: DIVE * 0.85, diving: true }), "dive");
  assert.equal(show({ y: 1, vy: BOUNCE, rebound: HELD.rebound }), "rebound");
  assert.equal(show({ y: 1, vy: BOUNCE }), "launch");
  // A stumble, on the ground or in the air, is told through before anything else.
  assert.deepEqual([0.6, 0.46, 0.45, 0.23, 0.22, 0.01].map((stumble) => show({ stumble, y: 1, vy: 3, diving: true })),
    ["trip", "trip", "sprawl", "sprawl", "scramble", "scramble"]);
  assert.equal(show({ stumble: 0, stride: RESUME }), "run-1");
  // At the finish it only cheers.
  assert.equal(show({ finished: true, y: 0.5, vy: 4, stumble: 0.3 }), "cheer-up");
  assert.equal(show({ finished: true }), "cheer-down");
  assert.deepEqual([...shown].sort(), Object.keys(FRAMES).sort(), "no pose is drawn for nothing, none is missing");
});
