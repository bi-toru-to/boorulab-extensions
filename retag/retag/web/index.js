// Rewrite tag files: "Rewrite tag files…" on each folder's row in History opens the
// Save dialog's tag-file options, set as that dialog was last, with the first posts' tag
// files as they are and as they would be; "Rewrite" starts a job writing that folder's
// tag files again, and says what it did when it ends.
//
// Made of what any extension has: a row's inline entry (app.registerContextItem with
// inline: true), app.ui.tagFiles for the options, app.ui for the rest, app.t for its
// words, and its own job operation (retag_folder), which the Jobs panel follows.

function open(app, ctx) {
  const { h, fill, openDialog } = app.ui;
  // A copy: the form edits it in place, and the Save dialog's own choices stay.
  const options = JSON.parse(JSON.stringify(app.settings.save_options?.tag_options || {}));
  const args = () => ({ db: app.store.get("db"), name: ctx.name, run: ctx.run, tag_options: options });
  let dialog = null;
  const preview = h("div.save-preview", { "aria-live": "polite" });
  let asked = 0, timer = null;
  const show = async () => {
    const mine = ++asked;
    try {
      const { posts } = await app.api.op("retag_preview", args());
      if (mine === asked) fill(preview, posts.length ? h("h4.subsection-title", app.t("The first posts' tag files, now and after")) : null,
        posts.map((p) => h("div.stack", h("code", String(p.id)),
          p.now == null ? null : h("p.preview-tags.muted", p.now || app.t("(empty)")),
          h("p.preview-tags", p.after || app.t("(empty)")))));
    } catch (err) {
      if (mine === asked) fill(preview, h("p.error", err.message));
    }
  };
  const changed = () => { clearTimeout(timer); timer = setTimeout(show, 300); };
  const start = async (event) => {
    event.preventDefault();
    try {
      const job = await app.api.op("retag_folder", args());
      dialog.close();
      app.toast(app.t("Rewriting the tag files in {folder}. Progress shows in Jobs.", { folder: ctx.run }), "ok");
      app.emit("job-started", job);
      follow(app, job.id);
    } catch (err) {
      app.toast(err.message, "error");
    }
  };
  const form = h("form.stack", { onsubmit: start },
    h("p.muted", app.t("Each post saved into this folder gets its tag file written again, as set here; tag files already so are left alone. No picture is touched, and nothing is fetched.")),
    h("p.field-help", app.t("It starts as the Save dialog was last set.")),
    app.ui.tagFiles(options, changed), preview,
    h("div.button-row", h("button.button.primary", { type: "submit" }, app.t("Rewrite"))));
  dialog = openDialog({ title: app.t("Rewrite the tag files in {folder}", { folder: ctx.run }), size: "m",
    body: form, id: "retag" });
  show();
}

/** When the job ends, what it did. */
function follow(app, id) {
  const off = app.store.on("jobs", (state) => {
    const job = (state.jobs || []).find((j) => j.id === id);
    if (!job || job.state === "running" || job.state === "queued") return;
    off();
    const r = job.result;
    if (job.state !== "done" || !r) return;
    const said = app.tn("{n} tag file written, {unchanged} already so.", "{n} tag files written, {unchanged} already so.",
      r.written, { unchanged: r.unchanged });
    const left = r.unmatched ? ` ${app.tn("{n} file in the folder is no post it knows, such as {example}.",
      "{n} files in the folder are no post it knows, such as {example}.", r.unmatched,
      { example: r.unmatched_examples[0] })}` : "";
    const stale = (r.stale || []).map((file) =>
      ` ${app.t("{file} still has the old tags: hand the folder off again with {file} ticked to renew it.", { file })}`).join("");
    app.toast(said + left + stale, left || stale ? "info" : "ok",
      { label: app.t("Open the folder"), run: () => app.api.op("reveal", { job: id }) });
  });
}

export default {
  name: "retag",
  api: 1,
  setup(app) {
    app.registerContextItem({
      target: "ledger-run", id: "retag", order: 6, inline: true,
      label: app.t("Rewrite tag files…"),
      help: app.t("Write this folder's tag files again, another way, without fetching anything."),
      run: (ctx) => open(app, ctx),
    });
  },
};
