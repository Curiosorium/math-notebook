// Run against a disposable copy of sample_a; this test edits its Markdown.
const path = require('node:path');
const { chromium, expect } = require(path.resolve(__dirname, '../upstream/frontend/node_modules/@playwright/test'));
const url = process.argv[2];
if (!url || !/^http:\/\/127\.0\.0\.1:\d+\/?$/.test(url)) {
  throw new Error('Pass the loopback URL of a fork server running a disposable sample_a copy.');
}
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', headless: true});
  try {
    const context = await browser.newContext();
    let page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url);
    const text = () => page.locator('[data-block-type=text]');
    const code = () => page.locator('[data-cell-name=mb_23af80cd1b69b7e431f6e93bd52479cf]');
    await expect(text().locator('h2')).toHaveText('求小于 1000 的正整数中 3 或 5 的倍数之和');
    await expect(text().locator('.katex').first()).toBeVisible();
    await expect(text().getByTestId('run-button')).toHaveCount(0);
    await code().hover();
    await code().getByTestId('run-button').first().click();
    await expect(page.getByText('233168', {exact:true})).toBeVisible({timeout:20000});
    console.log('PASS: rendered Markdown/LaTeX and real Python output 233168');
    await text().getByRole('button', {name:'Edit text', exact:true}).click();
    await page.getByRole('textbox', {name:'Markdown text'}).fill('## 浏览器保存验证\n\n$E=mc^2$');
    await text().getByRole('button', {name:'Preview text', exact:true}).click();
    await code().locator('.cm-content').first().fill('s = sum(n for n in range(1000) if n % 3 == 0 or n % 5 == 0)\ns + 1');
    const saved = page.waitForResponse(r => new URL(r.url()).pathname === '/api/kernel/save' && r.request().method()==='POST');
    await page.keyboard.press('Control+s');
    expect((await saved).status()).toBe(200);
    await page.close();
    page = await context.newPage();
    await page.goto(url);
    await expect(text().locator('h2')).toHaveText('浏览器保存验证');
    await expect(text().locator('.katex').first()).toBeVisible();
    await expect(code().locator('.cm-content').first()).toContainText('s + 1');
    await code().hover();
    await code().getByTestId('run-button').first().click();
    await expect(page.getByText('233169', {exact:true})).toBeVisible({timeout:20000});
    expect(errors).toEqual([]);
    console.log('PASS: edited text + code, saved, closed, reopened and executed edited code (233169)');
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
