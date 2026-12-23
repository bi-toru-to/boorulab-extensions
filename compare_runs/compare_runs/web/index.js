// Compare runs: "Compare runs…" on each folder's row in History opens every run into
// that folder -- what each chose, saved, found already there, failed, missed -- and,
// for any two, what they differ by, each part a post list in one click.
//
// Made only of what any extension has: a right-click entry shown inline on the row
// (app.registerContextItem, inline: true), app.ui to build it, app.t for its words,
// and this extension's own operations (runs_of_folder, runs_compare, runs_list).

/** Each part of a comparison, in the order shown, with what it is called. */
const PARTS = [
  ["only_b", (app, a, b) => app.t("Chosen only by run {b}", { b })],
  ["only_a", (app, a) => app.t("Chosen only by run {a}", { a })],
  ["both", (app) => app.t("Chosen by both")],
  ["recovered", (app, a, b) => app.t("Landed in run {b} after not landing in run {a}", { a, b })],
  ["still_missing", (app) => app.t("Landed in neither")],
];

/** A post list's name from the record's: letters, digits, _ and - only. */
const slug = (text) => String(text).replace(/[^\w-]+/g, "_").slice(0, 40);

function runsTable(app, runs) {
  const { h, num } = app.ui;
  const heads = [app.t("[runs] Run"), app.t("Started"), app.t("Chose"), app.t("Saved"), app.t("Already there"),
    app.t("Failed"), app.t("Missing from the site"), app.t("Never landed")];
  return h("table.table",
    // Every column is a number but the start: their headings sit over them, right.
    h("thead", h("tr", heads.map((label, i) => h(i === 1 ? "th" : "th.num", { scope: "col" }, label)))),
    h("tbody", runs.map((run) => h("tr",
      h("td.num", String(run.number)), h("td", app.ui.date(run.started)),
      [run.wanted, run.saved, run.already_there, run.failed, run.missing, run.never_landed]
        .map((n) => h("td.num", num(n)))))));
}

function picker(app, runs, label, chosen) {
  const { h } = app.ui;
  const select = h("select.select", { "aria-label": label }, runs.map((run) => h("option",
    { value: String(run.number), selected: run.number === chosen },
    app.t("Run {number}, {when}", { number: run.number, when: app.ui.date(run.started) }))));
  return [h("div.field", h("label.field-label", label), select), select];
}

async function open(app, ctx) {
  const { h, fill, num, openDialog } = app.ui;
  const db = app.store.get("db");
  const body = h("div.stack", h("p.muted", app.t("Loading…")));
  const dialog = openDialog({ title: app.t("Runs into {folder}", { folder: ctx.run }), size: "l", body, id: "compare-runs" });
  let runs;
  try {
    runs = await app.api.op("runs_of_folder", { db, name: ctx.name, run: ctx.run });
  } catch (err) {
    fill(body, h("p.error", err.message));
    return;
  }
  const intro = h("p.muted", app.t("Each time a save into this folder chose posts. A run that found nothing new left no record."));
  if (runs.length < 2) {
    fill(body, intro, runsTable(app, runs),
      h("p", app.t("Only one run so far: comparing needs two. The next save into this folder that finds posts adds one.")));
    return;
  }
  const [earlierField, earlier] = picker(app, runs, app.t("Earlier run"), runs.length - 1);
  const [laterField, later] = picker(app, runs, app.t("Later run"), runs.length);
  const result = h("div.stack");
  const compare = async () => {
    const a = Number(earlier.value);
    const b = Number(later.value);
    fill(result, h("p.muted", app.t("Comparing…")));
    try {
      const answer = await app.api.op("runs_compare", { db, name: ctx.name, run: ctx.run, a, b });
      fill(result, h("table.table", h("tbody", PARTS.map(([part, label]) => h("tr",
        h("td", label(app, a, b)), h("td.num", num(answer.parts[part])),
        h("td.row-actions", answer.parts[part] ? h("button.link-button", { type: "button",
          "data-tip": app.t("Put these posts in a post list and search it in the Workbench."),
          onclick: () => search(app, ctx, a, b, part, dialog) }, app.t("Search them")) : null))))));
    } catch (err) {
      fill(result, h("p.error", err.message));
    }
  };
  earlier.addEventListener("change", compare);
  later.addEventListener("change", compare);
  fill(body, intro, runsTable(app, runs), h("div.field-row", earlierField, laterField), result);
  compare();
}

async function search(app, ctx, a, b, part, dialog) {
  const list = `${slug(ctx.name)}-runs-${a}-${b}-${part}`;
  try {
    const answer = await app.api.op("runs_list", { db: app.store.get("db"), name: ctx.name, run: ctx.run,
      a, b, part, list });
    dialog.close();
    app.emit("lists-changed");
    app.toast(app.tn("{n} post in {list}.", "{n} posts in {list}.", answer.added, { list }), "ok");
    app.qc.setText(`list:${list}`, { now: true });
    app.emit("show-screen", "workbench");
  } catch (err) {
    app.toast(err.message, "error");
  }
}

export default {
  name: "compare-runs",
  api: 1,
  setup(app) {
    app.registerContextItem({
      target: "ledger-run", id: "compare-runs", order: 5, inline: true,
      label: app.t("Compare runs…"),
      help: app.t("Every run into this folder, and what two of them differ by."),
      run: (ctx) => open(app, ctx),
    });
  },
};
