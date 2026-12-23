// Export as: File > Export as… -- what (the search's posts, or the whole database), in
// which format (SQLite, and any another extension adds), where; a job writes the file
// and says where it went.
//
// Made of what any extension has: a menu entry placed by a stable command's order
// (app.registerMenuItem, app.registerCommand), app.ui.folderField and the rest of
// app.ui, app.t, and this extension's operations (export_formats, export_as).

async function open(app) {
  const { h, openDialog } = app.ui;
  const db = app.store.get("db");
  let formats;
  try {
    formats = await app.api.op("export_formats", { db });
  } catch (err) {
    app.toast(err.message, "error");
    return;
  }
  const radio = (value, label, checked) => h("label.check", h("input", { type: "radio", name: "export-what", value, checked }), ` ${label}`);
  const what = h("div.stack",
    radio("search", app.t("The posts the search selects"), true),
    radio("everything", app.t("The whole database"), false));
  const format = h("select.select", { "aria-label": app.t("Format") },
    formats.map((f) => h("option", { value: f.name, "data-tip": f.help }, f.label)));
  const help = h("p.field-help", formats[0]?.help || "");
  format.addEventListener("change", () => { help.textContent = formats.find((f) => f.name === format.value)?.help || ""; });
  const folder = app.ui.folderField({ label: app.t("Folder"), placeholder: "D:/exports" }); // i18n: code
  const name = h("input.input", { value: `${db || "boorulab"}-export`, required: true, spellcheck: false,
    "aria-label": app.t("File name") });
  let dialog = null;
  const start = async (event) => {
    event.preventDefault();
    const everything = what.querySelector("input:checked")?.value === "everything";
    try {
      const job = await app.api.op("export_as", { db, query: everything ? {} : app.store.get("query") || {},
        everything, format: format.value, folder: folder.input.value.trim(), file_name: name.value.trim() });
      dialog.close();
      app.toast(app.t("Exporting into {folder}. Progress shows in Jobs.", { folder: folder.input.value.trim() }), "ok");
      app.emit("job-started", job);
      follow(app, job.id);
    } catch (err) {
      app.toast(err.message, "error");
    }
  };
  const form = h("form.stack", { onsubmit: start },
    h("div.field", h("label.field-label", app.t("Export")), what),
    h("div.field", h("label.field-label", app.t("Format")), format, help),
    folder.element,
    h("div.field", h("label.field-label", app.t("File name")), name,
      h("p.field-help", app.t("The format's ending is added if the name lacks it."))),
    h("div.button-row", h("button.button.primary", { type: "submit" }, app.t("Export"))));
  dialog = openDialog({ title: app.t("Export as"), size: "s", body: form, id: "export-as" });
}

/** When the job ends: where the file went, and how much it holds. */
function follow(app, id) {
  const off = app.store.on("jobs", (state) => {
    const job = (state.jobs || []).find((j) => j.id === id);
    if (!job || job.state === "running" || job.state === "queued") return;
    off();
    if (job.state !== "done" || !job.result) return;
    const r = job.result;
    app.toast(app.tn("{n} post exported to {file} ({size}).", "{n} posts exported to {file} ({size}).", r.posts,
      { file: r.path, size: app.ui.bytes(r.bytes) }), "ok",
    { label: app.t("Open the folder"), run: () => app.api.op("reveal", { job: id }) });
  });
}

export default {
  name: "export-as",
  api: 1,
  setup(app) {
    app.registerCommand({ id: "file.export-as", label: app.t("Export as…"), run: open,
      help: app.t("Export the posts the search selects, or the whole database, as an SQLite file or another format.") });
    // Right after File > Fetch from a site…: placed by that command's entry, whose id stays.
    const fetch = app.sorted("menuItems").find((i) => i.menu === "file" && i.command === "file.fetch");
    app.registerMenuItem({ menu: "file", id: "file.export-as", command: "file.export-as",
      label: app.t("Export as…"), order: (fetch?.order ?? 50) + 0.5 });
  },
};
