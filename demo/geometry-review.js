/* Narrow arithmetic checks for this specific proof, not a general proof checker. */
(function (root) {
  "use strict";
  function multiplyMod2(left, right) {
    let result = 0;
    for (let i = 0; i < 3; i++)
      for (let j = 0; j + i < 3; j++) {
        if (left & (1 << i) && right & (1 << j)) result ^= 1 << (i + j);
      }
    return result;
  }
  function inverseMod2(value) {
    for (let candidate = 1; candidate < 8; candidate++) {
      if (multiplyMod2(value, candidate) === 1) return candidate;
    }
    throw new Error("This element has no inverse in F₂[a]/(a³)");
  }
  function obstruction(m) {
    if (!Number.isSafeInteger(m) || Math.abs(m) > 1000000)
      throw new Error("Enter an integer between −1000000 and 1000000");
    return 3 + m * m;
  }
  root.GeometryReview = { multiplyMod2, inverseMod2, obstruction };
  if (typeof module !== "undefined") module.exports = root.GeometryReview;
})(globalThis);
