// "Find similar saved pictures" on a post: in a search of one database it searches for
// the post by its id; in a search of several, where an id names the home database's
// post, it asks for the hash of the clicked row's own picture and searches for that.

import assert from "node:assert/strict";
import { test } from "node:test";

import extension, { databaseOf } from "../similar_images/web/index.js";

function fakeApp(answer) {
  const app = {
    asked: [], searched: [], toasts: [], items: [],
    t: (text) => text,
    api: { op: async (name, args) => { app.asked.push([name, args]); return answer(name, args); } },
    qc: { setText: (text, how) => app.searched.push([text, how]) },
    toast: (text, kind) => app.toasts.push([text, kind]),
    registerContextItem: (item) => app.items.push(item),
    registerCommand: () => {},
    registerMenuItem: () => {},
  };
  extension.setup(app);
  return app;
}

const entry = (app) => app.items.find((item) => item.id === "similar-pictures");

test("the database a row is from, read from its key", () => {
  assert.equal(databaseOf({ id: "3", key: "3" }), null); // a search of one database
  assert.equal(databaseOf({ id: "3" }), null);
  assert.equal(databaseOf({ id: "3", key: "two:3" }), "two");
  assert.equal(databaseOf({ id: "3", key: "my: e621:3" }), "my: e621"); // a name with a colon
  assert.equal(databaseOf({ id: "3", key: "two:13" }), null); // not this post's key
});

test("in a search of one database the post is searched for by its id", async () => {
  const app = fakeApp(() => { throw new Error("nothing is asked"); });
  await entry(app).run({ id: "12345", key: "12345" });
  assert.deepEqual(app.searched, [["similar_to:12345", { now: true }]]);
  assert.deepEqual(app.asked, []);
});

test("in a search of several, a row is searched for by its own picture's hash", async () => {
  const app = fakeApp(() => ({ value: "hash:0f1e2d3c4b5a6978" }));
  await entry(app).run({ id: "3", key: "two:3" });
  assert.deepEqual(app.asked, [["similar_hash_post", { db: "two", id: 3 }]]);
  assert.deepEqual(app.searched, [["similar_to:hash:0f1e2d3c4b5a6978", { now: true }]]);
});

test("a row whose picture is not hashed says so and searches for nothing", async () => {
  const app = fakeApp(() => { throw new Error("post 3 has no saved picture that is hashed"); });
  await entry(app).run({ id: "3", key: "two:3" });
  assert.deepEqual(app.searched, []);
  assert.deepEqual(app.toasts, [["post 3 has no saved picture that is hashed", "error"]]);
});
