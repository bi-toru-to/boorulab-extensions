// Similar pictures: on a post, "Find similar saved pictures" searches for the saved posts
// that look like it; Search > "Find posts like a picture…" does so for a file from
// anywhere; on a database in Sources, "Hash saved pictures" starts the job that makes
// both possible. The search itself is the library's filters, similar_to and
// similar_within, so it composes with every other term and lives in the address.
//
// Made of what any extension has: context items and a command (app.registerContextItem,
// app.registerCommand, app.registerMenuItem), app.ui, app.t, and its own operations.

function search(app, value) {
  app.qc.setText(`similar_to:${value}`, { now: true });
}

// The database a right-clicked post is from, in a search of several: its key there is
// "database:id". In a search of one, nothing.
export function databaseOf(ctx) {
  const key = String(ctx.key ?? "");
  const id = `:${ctx.id}`;
  return key.endsWith(id) ? key.slice(0, -id.length) : null;
}

// In a search of several databases a post id names the home database's post, so a row
// of any of them is searched for by its own picture's hash.
async function similarTo(app, ctx) {
  const db = databaseOf(ctx);
  if (!db) return search(app, ctx.id);
  try {
    const { value } = await app.api.op("similar_hash_post", { db, id: Number(ctx.id) });
    search(app, value);
  } catch (err) {
    app.toast(err.message, "error");
  }
}

async function hash(app, db) {
  try {
    const job = await app.api.op("similar_index", { db });
    app.toast(app.t("Hashing the saved pictures. Progress shows in Jobs."), "ok");
    app.emit("job-started", job);
    const off = app.store.on("jobs", (state) => {
      const done = (state.jobs || []).find((j) => j.id === job.id);
      if (!done || done.state === "running" || done.state === "queued") return;
      off();
      const r = done.result;
      if (done.state !== "done" || !r) return;
      const said = app.tn("{n} saved picture hashed, of {posts} posts, in {folders} folders.",
        "{n} saved pictures hashed, of {posts} posts, in {folders} folders.", r.pictures,
        { posts: app.ui.num(r.posts), folders: app.ui.num(r.folders) });
      const failed = r.failed ? ` ${app.tn("{n} could not be read, such as {example}.",
        "{n} could not be read, such as {example}.", r.failed, { example: r.failed_examples[0] })}` : "";
      app.toast(said + failed, r.failed ? "info" : "ok");
    });
  } catch (err) {
    app.toast(err.message, "error");
  }
}

function likeAPicture(app) {
  const { h, openDialog } = app.ui;
  const db = app.store.get("db");
  const path = h("input.input", { required: true, spellcheck: false, "aria-label": app.t("Picture file"),
    placeholder: app.t("e.g. C:\\Pictures\\found.jpg") });
  const said = h("p.muted");
  let dialog = null;
  const find = async (event) => {
    event.preventDefault();
    try {
      const { value } = await app.api.op("similar_hash_file", { db, path: path.value });
      dialog.close();
      search(app, value);
    } catch (err) {
      said.textContent = err.message;
      said.className = "error";
    }
  };
  const body = h("form.stack", { onsubmit: find },
    h("p.muted", app.t("The saved posts whose pictures look like this one, a file from anywhere. Only saved pictures that were hashed are searched.")),
    h("div.field", h("label.field-label", app.t("Picture file")), path), said,
    h("div.button-row", h("button.button.primary", { type: "submit" }, app.t("Find"))));
  dialog = openDialog({ title: app.t("Find posts like a picture"), size: "m", body, id: "similar-file" });
  app.api.op("similar_status", { db }).then((s) => {
    if (!s.pictures) said.textContent = app.t("No saved pictures are hashed yet: in Sources, right-click the database and choose Hash saved pictures.");
  }).catch(() => {});
  path.focus();
}

export default {
  name: "similar_images",
  api: 1,
  setup(app) {
    app.registerContextItem({
      target: "post", id: "similar-pictures", order: 40,
      label: app.t("Find similar saved pictures"),
      run: (ctx) => similarTo(app, ctx),
    });
    app.registerContextItem({
      target: "database", id: "similar-hash", order: 40,
      label: app.t("Hash saved pictures"),
      help: app.t("Read every picture this database's saves put in their folders, so a search can ask what looks like one."),
      run: (ctx) => hash(app, ctx.name),
    });
    app.registerCommand({ id: "search.like-a-picture", label: app.t("Find posts like a picture…"), run: () => likeAPicture(app),
      help: app.t("The saved posts whose pictures look like a file from anywhere.") });
    app.registerMenuItem({ menu: "search", id: "search.like-a-picture", command: "search.like-a-picture",
      label: app.t("Find posts like a picture…"), order: 80 });
  },
};
