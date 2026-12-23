# Games while you wait

An extension for [BooruLab](https://github.com/bi-toru-to/boorulab): while a save or a fetch runs, the results
change to a game that follows the job's progress, and change back when it ends. To
start, [install it](#installing), then turn it on as [Using it](#using-it) says.

## The games

### Progress Runner

<img src="images/progress-runner.webp" align="right" width="48%" alt="Progress Runner in the late afternoon: a fox in a red scarf bounces up from a rock it has just smashed, +150 and ×3 beside it for the third in a row, and ahead an arc of coins over the next rock; the job's progress runs along the top, the score beside it">

For long jobs. A fox in a red scarf runs through mountains and pine woods for as long
as the job does.

- Tap, click or press Space to jump the rocks and catch the coins.
- Tap again in the air to dive. A dive onto a rock smashes it and bounces the fox up
  again, and each rock smashed before touching the ground is worth more than the last.
- Every quarter of the job is a new stretch, a little faster, at a new time of day:
  dawn, day, dusk, night.
- A hit is only a brief stumble, never the end. The finish line comes as the job ends.

<br clear="right">

### Stop at the Edge

<img src="images/stop-at-the-edge.webp" align="right" width="48%" alt="Stop at the Edge in the dark theme: a glowing ball flies off the white blade at the edge of a half-filled glass tube, with PERFECT ×5 above the hit and the score over it">

For short jobs. The loading bar is a glass tube filling with light, and a glowing ball
flies between its leading edge and its far end.

- Tap, click or press Space as the ball meets the edge to hit it back. Each swing is a
  Perfect, a Good or a Miss by its timing.
- Perfects in a row build a combo, and a faster ball.
- The room left for the ball shrinks as the job fills the bar, so the rally quickens
  to the end.
- A missed ball is lost in the bar and another is served. The best combo shows when
  the bar is full.

<br clear="right">

A job expected to take 20 seconds or more gets Progress Runner. Any other gets Stop
at the Edge, which loops, so it suits any wait. When the job's progress is only an estimate,
the game says so.

With "reduce motion" set in your system, the screen does not shake and nothing rushes
past. The games play the same.

## Using it

It works by itself. Start a save, and a moment later the results show a game. The
**Games** tab beside Grid, Table and Stats is always there. Open it to play, to pick
another game, or (with no job running) to practise. **Back to the games** returns to
the catalogue.

**Settings > Games > Switch to a game while a job runs** turns the automatic switch
off, and the tab stays.

## More games

Other extensions can add games to the catalogue from their own web part:

```js
app.register("games", { id: "my-game", label: app.t("My game"), help: "…", kind: "short",
  order: 30, start(box, session) { /* draw in box; session.progress() -> {share, estimated, done} */
    return { stop() { /* clean up */ } }; } });
```

A game can have settings of its own, such as a speed, a colour or sounds, in Settings > Games,
beside the switch above. Register them from the same web part, named after your
extension (a name another extension or the app has is refused), and read them when the
game starts:

```js
app.registerSetting({ id: "mygame_speed", type: "range", min: 1, max: 5, step: 1, default: 3,
  section: "games", label: app.t("My game's speed") });
// in start(box, session):
const speed = session.app.settings.mygame_speed ?? 3;
```

## Installing

See [the extensions' README](../README.md#installing-one).

## Languages

English, Japanese, Simplified Chinese and Russian. The translations were made by a
language model, as BooruLab's own were.

## Problems and questions

Report a problem, or ask a question, in the extensions'
[issue tracker](https://github.com/bi-toru-to/boorulab-extensions/issues). Say which
extension, what you did, what you expected, and what happened instead.

Checked against BooruLab 0.1.0 by bi-toru-to.
