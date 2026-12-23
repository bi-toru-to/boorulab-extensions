// The two games this extension brings, each drawn on a canvas: Progress Runner
// (runner.js) and Stop at the Edge (rally.js), on what stage.js gives them both.
//
// A game is an entry of the "games" point: {id, label, help, kind: "long" | "short",
// order, start(box, session) -> {stop()}}. `session.progress()` says how far the job
// is ({share, estimated, done}); `session.app` has t() and the rest. Any extension can
// add one the same way: app.register("games", {...}). A game's own settings are its
// extension's: app.registerSetting({id: "<extension>_<name>", section: "games", ...})
// puts them in Settings > Games, and start() reads session.app.settings[id].

import { stopAtTheEdge } from "./rally.js";
import { progressRunner } from "./runner.js";

/** The games this extension adds to the point, in the app's language. */
export function builtInGames(app) {
  return [
    { id: "progress-runner", order: 10, kind: "long", label: app.t("Progress Runner"),
      help: app.t("Jump the rocks and catch the coins while the job runs. Tap again in the air to dive: a dive onto a rock smashes it and bounces you on, and each rock smashed before you land is worth more. Every quarter of the job's progress is a new stretch, and the finish line comes as it ends."),
      start: progressRunner },
    { id: "stop-at-the-edge", order: 20, kind: "short", label: app.t("Stop at the Edge"),
      help: app.t("A ball flies between the loading bar's edge and its end. Tap as it meets the edge to hit it back: Perfect, Good or Miss. Perfects in a row build a combo and a faster ball, and the court shrinks as the bar fills."),
      start: stopAtTheEdge },
  ];
}
