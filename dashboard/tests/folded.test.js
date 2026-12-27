import assert from "node:assert/strict";
import test from "node:test";
import { parseFolded, selfSamples, summarizeSearch } from "../src/folded.js";

test("orders siblings by sample count and computes exclusive samples", () => {
  const profile = parseFolded("root;small 2\nroot;large;leaf 7\nroot;large 1");
  const root = profile.children[0];
  assert.deepEqual(root.children.map((child) => child.name), ["large", "small"]);
  assert.equal(selfSamples(root), 0);
  assert.equal(selfSamples(root.children[0]), 1);
  assert.equal(selfSamples(root.children[0].children[0]), 7);
});

test("search ignores case and counts nested matching samples once", () => {
  const profile = parseFolded("root;block;blocking_dependency 42\nroot;health 58");
  assert.deepEqual(summarizeSearch(profile, " BLOCK "), { frames: 2, samples: 42 });
  assert.deepEqual(summarizeSearch(profile, "missing"), { frames: 0, samples: 0 });
  assert.equal(summarizeSearch(profile, "  "), null);
});

test("rejects malformed folded input", () => {
  for (const input of ["", "root; 2", "root nope", "root 0"]) {
    assert.throws(() => parseFolded(input));
  }
});
