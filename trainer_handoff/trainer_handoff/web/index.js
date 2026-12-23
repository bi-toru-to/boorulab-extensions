// Hand off to a trainer: "Hand off to a trainer…" on each folder's row in History writes
// the files training tools read into a folder saved before -- the same as the save step
// of that name does after a save. The settings are the step's own form, from the
// library's schema (app.ui.schemaForm), so the two can never differ.
//
// Made of what any extension has: a row's inline entry (app.registerContextItem with
// inline: true), app.ui, app.t and its own operation (handoff_folder).

function open(app, ctx) {
  const { h, openDialog, schemaForm, fill } = app.ui;
  const step = (app.catalog?.stages || []).find((s) => s.name === "trainer_handoff");
  const schema = step?.options_schema || { properties: {} };
  let values = {};
  // Never drawn again: a setting is taken as the next one is clicked, and a new form
  // would take the box from under the pointer, and with it what is typed next.
  const fields = schemaForm(schema, values, (next) => { values = next; });
  const said = h("div.stack");
  let dialog = null;
  const run = async (event) => {
    event.preventDefault();
    try {
      const r = await app.api.op("handoff_folder", { db: app.store.get("db"), name: ctx.name, run: ctx.run, options: values });
      dialog.close();
      const notes = [];
      if (!r.usable) notes.push(app.t("Nothing in the folder is for this model family: choose another, such as a video one for videos."));
      if (r.aside) notes.push(app.tn("{n} folder in it is left out: HANDOFF.md names it.", "{n} folders in it are left out: HANDOFF.md names them.", r.aside));
      if (r.uncaptioned) notes.push(app.tn("{n} file has no caption file.", "{n} files have no caption file.", r.uncaptioned));
      if (r.empty) notes.push(app.tn("{n} caption file is empty.", "{n} caption files are empty.", r.empty));
      if (r.not_utf8) notes.push(app.tn("{n} caption file is not UTF-8: HANDOFF.md names it.", "{n} caption files are not UTF-8: HANDOFF.md names them.", r.not_utf8));
      app.toast(`${app.t("Written into {folder}: {files}.", { folder: ctx.run, files: r.files.join(", ") })} ${notes.join(" ")}`.trim(),
        notes.length ? "info" : "ok");
    } catch (err) {
      // The setting by the name the form gives it, not its name in the library.
      const title = schema.properties[err.fieldPath[1]]?.title;
      fill(said, h("p.error", title && err.payload.errors ? `${title}: ${err.payload.errors[0].message}` : err.message));
    }
  };
  const form = h("form.stack", { onsubmit: run },
    h("p.muted", app.t("Writes the files training tools read into this folder, beside its pictures and their caption files, and HANDOFF.md saying which is for which tool. Nothing is trained or sent anywhere.")),
    fields, said,
    h("div.button-row", h("button.button.primary", { type: "submit" }, app.t("Write the files"))));
  dialog = openDialog({ title: app.t("Hand off {folder} to a trainer", { folder: ctx.run }), size: "m", body: form, id: "trainer-handoff" });
}

export default {
  name: "trainer_handoff",
  api: 1,
  setup(app) {
    app.registerContextItem({
      target: "ledger-run", id: "trainer-handoff", order: 7, inline: true,
      label: app.t("Hand off to a trainer…"),
      help: app.t("Write the files training tools read into this folder."),
      run: (ctx) => open(app, ctx),
    });
  },
};
