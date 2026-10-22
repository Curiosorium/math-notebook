const { test } = require("node:test");
const assert = require("node:assert/strict");
const { multiplyMod2, inverseMod2, obstruction } = require("./geometry-review.js");
test("SW calculation has no rank-2 obstruction: inverse is 1+a, without a²", () => {
  assert.equal(inverseMod2(0b111), 0b011);
  assert.equal(multiplyMod2(0b111, 0b011), 1);
});
test("cohomology truncates a³ and reduces coefficients mod 2", () => {
  assert.equal(multiplyMod2(0b100, 0b010), 0);
  assert.equal(multiplyMod2(0b011, 0b011), 0b101);
  assert.throws(() => inverseMod2(0b010), /no inverse/);
});
test("integer Euler-class candidates cannot cancel p1=3", () => {
  for (const m of [-1000000, -2, -1, 0, 1, 2, 1000000]) assert.ok(obstruction(m) >= 3);
  assert.equal(obstruction(-2), 7);
  for (const m of [0.5, NaN, Infinity, 1000001]) assert.throws(() => obstruction(m));
});
