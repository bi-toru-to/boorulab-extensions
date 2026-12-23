// Games while a job runs: a "Games" results view with a catalogue of games, long ones
// for long jobs and short ones for short. When a save or a fetch starts, the results
// change to a random game of the right kind, its progress the job's; when the job
// ends, they change back. Settings > Games turns the switching off; the Games tab is
// always there to play or to go back to the catalogue.
//
// The catalogue is a point other extensions add to: app.register("games", {id, label,
// help, kind: "long" | "short", order, start(box, session) -> {stop()}}) -- see games.js.

import { builtInGames } from "./games.js";
import { LONG_AFTER, isRunning, kindFor, pick, progressOf } from "./logic.js";

const VIEW = "games";
const SETTING = "games_switch";

/** What the extension keeps between renders of its view. */
const state = {
  playing: null,      // {game, jobId} asked for, or being played
  previousView: null, // the view to go back to after an automatic switch
  seen: new Map(),    // job id -> when it was first seen running (seconds)
  switchedFor: null,  // the job an automatic switch was made for
};

const now = () => performance.now() / 1000;

function newestRunning(app) {
  return (app.store.get("jobs") || []).find(isRunning) || null;
}

/** How a game sees the job: its progress, and whether it has ended. A game played with
 * no job running practises: half a minute, round and round. */
function session(app, jobId, onFinish) {
  const start = now();
  return {
    app,
    progress() {
      const job = jobId == null ? null : (app.store.get("jobs") || []).find((j) => j.id === jobId);
      if (!job) {
        const elapsed = now() - start;
        return jobId == null ? { share: (elapsed % 30) / 30, estimated: true, done: false }
          : { share: 1, estimated: false, done: true };
      }
      const since = state.seen.get(job.id) ?? start;
      return { ...progressOf(job, now() - since), done: !isRunning(job) };
    },
    finished: onFinish,
  };
}

function gameView(container, app) {
  const { h, fill } = app.ui;
  const games = () => app.points.has(VIEW) ? app.sorted(VIEW) : [];
  const head = h("div", { style: { display: "flex", gap: "var(--sp-2)", "align-items": "center", "flex-wrap": "wrap" } });
  const stage = h("div", { style: { flex: "1", "min-height": "260px", position: "relative" } });
  const root = h("div.stack", { style: { height: "100%", display: "flex", "flex-direction": "column",
    padding: "var(--sp-3)", "box-sizing": "border-box" } }, head, stage);
  container.append(root);
  let running = null;

  const stop = () => { try { running?.stop(); } catch (err) { console.error(err); } running = null; };

  const menu = () => {
    stop();
    state.playing = null;
    fill(head, h("h2.screen-title", app.t("Games")));
    const job = newestRunning(app);
    const card = (game) => h("li", { style: { "margin-bottom": "var(--sp-2)" } },
      h("button.button", { type: "button", onclick: () => play(game, job?.id ?? null) }, game.label),
      h("p.field-help", game.help || ""));
    const group = (kind, title) => {
      const list = games().filter((g) => (g.kind || "short") === kind);
      return list.length ? [h("h3.section-title", title), h("ul.plain", list.map(card))] : null;
    };
    fill(stage, h("div.stack",
      h("p.muted", job ? app.t("A job is running: a game follows its progress.")
        : app.t("No job is running: a game played now is practice.")),
      group("long", app.t("For long jobs (over {n} seconds)", { n: LONG_AFTER })),
      group("short", app.t("For short jobs"))));
  };

  const play = (game, jobId) => {
    stop();
    state.playing = { game: game.id, jobId };
    const job = (app.store.get("jobs") || []).find((j) => j.id === jobId);
    fill(head, h("button.button", { type: "button", onclick: menu }, app.t("Back to the games")),
      h("strong", game.label), job ? h("span.muted", job.title) : h("span.muted", app.t("Practice")));
    fill(stage);
    running = game.start(stage, session(app, jobId, () => {
      // An automatic switch goes back to the results a moment after the game ends.
      if (state.switchedFor === jobId && state.previousView) {
        const back = state.previousView;
        setTimeout(() => {
          if (app.store.get("view") === VIEW && state.playing?.jobId === jobId) {
            state.previousView = null;
            app.emit("use-view", back);
          }
        }, 2500);
      }
    }));
  };

  const asked = () => {
    const want = state.playing && games().find((g) => g.id === state.playing.game);
    // A game whose job has ended is over: the catalogue, rather than its last screen.
    const over = state.playing?.jobId != null
      && !isRunning((app.store.get("jobs") || []).find((j) => j.id === state.playing.jobId));
    if (want && !over) play(want, state.playing.jobId);
    else menu();
  };
  const off = app.on("minigame-play", asked);
  asked();
  return { destroy() { off(); stop(); } };
}

/** When a job starts: a game of its kind, if the setting allows -- after a moment, so
 * the job's first estimate of the time left can say which kind. */
function watchJobs(app) {
  app.store.on("jobs", () => {
    const job = newestRunning(app);
    if (!job) return;
    if (!state.seen.has(job.id)) state.seen.set(job.id, now());
    if (state.switchedFor === job.id || (app.settings?.[SETTING] ?? true) === false) return;
    state.switchedFor = job.id;
    setTimeout(() => {
      const current = (app.store.get("jobs") || []).find((j) => j.id === job.id);
      if (!isRunning(current) || app.store.get("screen") !== "workbench") return;
      const games = app.sorted(VIEW);
      const kind = kindFor(current, now() - state.seen.get(job.id));
      const game = pick(games.filter((g) => (g.kind || "short") === kind)) || pick(games);
      if (!game) return;
      state.playing = { game: game.id, jobId: job.id };
      if (app.store.get("view") === VIEW) {
        app.emit("minigame-play");
      } else {
        state.previousView = app.store.get("view");
        app.emit("use-view", VIEW);
      }
    }, 1500);
  });
}

export default {
  name: "minigame",
  api: 1,
  setup(app) {
    app.openPoint(VIEW, { label: app.t("games"), help: app.t("Games to play while a job runs.") });
    for (const game of builtInGames(app)) app.register(VIEW, game);
    app.registerView({ id: VIEW, label: app.t("Games"), order: 90,
      help: app.t("Games to play while a job runs, its progress theirs."), render: gameView });
    app.registerSetting({ id: SETTING, type: "bool", default: true, section: "games", sectionLabel: app.t("Games"),
      label: app.t("Switch to a game while a job runs"),
      help: app.t("When a save or a fetch starts, the results change to a game of its length, and change back when it ends.") });
    watchJobs(app);
  },
};
