// Real Chromium + real marimo; use only a disposable document server project.
const path = require("node:path");
const fs = require("node:fs");
const { chromium, expect } = require(
  path.resolve(__dirname, "../web/node_modules/@playwright/test"),
);
const url = process.argv[2];
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url || "")) throw new Error("Pass a loopback server URL");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
    headless: true,
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const before = await (await page.request.get(url + "/api/document")).json();
    await page.goto(url + "/demo/");
    expect(await page.locator("html").getAttribute("lang")).toBe("en");
    await page.getByRole("link", { name: "Open Euler notebook →", exact: true }).click();
    await expect(page.locator("#connection")).toContainText("On-demand compute");
    const code = page.getByRole("textbox", { name: "Python implementation", exact: true });
    async function run(verify = true) {
      await page
        .getByRole("button", { name: verify ? "▶ Run & verify" : "▶ Run code", exact: true })
        .click();
      await expect(page.locator("#result-state")).toContainText(
        /Tests passed|Counterexample found|Execution failed|Run complete/,
        { timeout: 20000 },
      );
    }
    await run();
    await expect(page.locator("#euler-output")).toContainText("solve(1000) = 233168");
    await expect(page.locator("#euler-output")).toContainText("9/9 passed");
    await page.getByRole("button", { name: "Load buggy example", exact: true }).click();
    await expect(page.locator("#result-state")).toContainText("outdated");
    await run();
    await expect(page.locator("#result-state")).toContainText("Counterexample found");
    await expect(page.locator("#euler-output")).toContainText("N=16 · expected 60, got 45");
    await code.fill("def solve(limit):\n    return 1 / 0");
    await run();
    await expect(page.locator("#euler-output")).toContainText("ZeroDivisionError");
    await code.fill("def solve(limit):\n    raise AssertionError()");
    await run();
    await expect(page.locator("#euler-output")).toContainText("AssertionError");
    await code.fill("def solve(:");
    await run();
    await expect(page.locator("#euler-output")).toContainText("SyntaxError");
    // Regression: an unterminated debug print used to corrupt the stdout result marker.
    await code.fill(
      'def solve(limit):\n    print("debug: MATHNB_DEMO:", end="")\n    return sum(n for n in range(1, limit) if n % 3 == 0 or n % 5 == 0)',
    );
    await run(false);
    await expect(page.locator("#euler-output")).toContainText("solve(1000) = 233168");
    await expect(page.locator("#console-panel")).toBeVisible();
    await expect(page.locator("#console-output")).toContainText("debug: MATHNB_DEMO:");
    await run();
    await expect(page.locator("#euler-output")).toContainText("9/9 passed");
    await page.getByRole("button", { name: "Restore correct code", exact: true }).click();
    await page.locator("#limit").fill("16");
    await run();
    await expect(page.locator("#euler-output")).toContainText("solve(16) = 60");
    expect(await (await page.request.get(url + "/api/document")).json()).toEqual(before);
    expect(await page.locator("body").innerText()).not.toMatch(/[\p{Script=Han}]/u);
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    console.log(
      "PASS: English Euler UI; real correct/buggy/error/syntax/assertion runs; debug prints do not corrupt results; mobile layout; notebook unchanged",
    );
    await page.setViewportSize({ width: 1280, height: 1000 });
    await page.goto(url + "/demo/geometry.html");
    expect(await page.locator("html").getAttribute("lang")).toBe("en");
    const originalExists = fs.existsSync(
      path.resolve(__dirname, "../demo/assets/geometry-topology-q4.png"),
    );
    if (originalExists) await expect(page.locator("#proof-photo")).toBeVisible();
    else {
      await expect(page.locator("#photo-placeholder")).toBeVisible();
      await expect(page.locator("#photo-state")).toContainText("Awaiting original");
    }
    await page.getByRole("button", { name: "▶ Check manuscript steps", exact: true }).click();
    await expect(page.locator("#proof-verdict")).toContainText("Further argument needed");
    await expect(page.locator("#review-steps")).toBeVisible();
    await page.locator("#euler-class").fill("-2");
    await page.getByRole("button", { name: "Compute 3+m²", exact: true }).click();
    await expect(page.locator("#obstruction-output")).toContainText("3+m² = 7");
    await page.locator("#euler-class").fill("1.5");
    await page.getByRole("button", { name: "Compute 3+m²", exact: true }).click();
    await expect(page.locator("#obstruction-output")).toContainText("integer");
    await page
      .getByRole("textbox", { name: "Handwritten proof transcript", exact: true })
      .fill("A different proof needs another review.");
    await page.getByRole("button", { name: "▶ Check manuscript steps", exact: true }).click();
    await expect(page.locator("#proof-verdict")).toContainText("needs a new human review");
    await expect(page.locator("#review-steps")).toBeHidden();
    const downloading = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download transcript & review", exact: true }).click();
    const download = await downloading;
    const draft = JSON.parse(fs.readFileSync(await download.path(), "utf8"));
    expect(draft.transcription).toBe("A different proof needs another review.");
    expect(draft.reviewAppliesToOriginal).toBe(false);
    expect(await page.locator("body").innerText()).not.toMatch(/[\p{Script=Han}]/u);
    await page.setViewportSize({ width: 390, height: 844 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    expect(errors).toEqual([]);
    console.log(
      "PASS: English geometry UI/transcript; computed SW inverse; proof review; invalidation; JSON download; mobile layout",
    );
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
