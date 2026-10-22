// Real Chromium + real marimo; use only a disposable document server project.
const path=require('node:path');
const fs=require('node:fs');
const {chromium,expect}=require(path.resolve(__dirname,'../web/node_modules/@playwright/test'));
const url=process.argv[2];
if(!/^http:\/\/127\.0\.0\.1:\d+$/.test(url||''))throw new Error('Pass a loopback server URL');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1280,height:1000}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  const before=await (await page.request.get(url+'/api/document')).json();
  await page.goto(url+'/demo/');
  await page.getByRole('link',{name:'打开 Euler 工作台 →',exact:true}).click();
  await expect(page.locator('#connection')).toContainText('按需计算');
  async function verify(){await page.getByRole('button',{name:'▶ 运行代码并验证',exact:true}).click();await expect(page.locator('#result-state')).toContainText(/测试通过|发现反例|执行未完成/,{timeout:20000});}
  await verify();await expect(page.locator('#euler-output')).toContainText('solve(1000) = 233168');await expect(page.locator('#euler-output')).toContainText('9/9 项通过');
  await page.getByRole('button',{name:'载入有缺陷的实现',exact:true}).click();await expect(page.locator('#result-state')).toContainText('过期');await verify();await expect(page.locator('#result-state')).toContainText('发现反例');await expect(page.locator('#euler-output')).toContainText('N=16 · 期望 60，实际 45');
  await page.getByRole('textbox',{name:'Python 实现',exact:true}).fill('def solve(limit):\n    return 1 / 0');await verify();await expect(page.locator('#euler-output')).toContainText('division by zero');
  await page.getByRole('button',{name:'恢复正确实现',exact:true}).click();await page.locator('#limit').fill('16');await verify();await expect(page.locator('#euler-output')).toContainText('solve(16) = 60');
  const after=await (await page.request.get(url+'/api/document')).json();expect(after).toEqual(before);
  console.log('PASS: editable Python truly runs through marimo; correct/broken/error cases, changed N, stale outputs; demo does not save over notebook');
  await page.goto(url+'/demo/geometry.html');
  const originalExists=fs.existsSync(path.resolve(__dirname,'../demo/assets/geometry-topology-q4.png'));
  if(originalExists) await expect(page.locator('#proof-photo')).toBeVisible();
  else {await expect(page.locator('#photo-placeholder')).toBeVisible();await expect(page.locator('#photo-state')).toContainText('等待原图');}
  await page.getByRole('button',{name:'▶ 核对原稿关键步骤',exact:true}).click();await expect(page.locator('#proof-verdict')).toContainText('需要补充论证');await expect(page.locator('#review-steps')).toBeVisible();
  await page.locator('#euler-class').fill('-2');await page.getByRole('button',{name:'计算 3+m²',exact:true}).click();await expect(page.locator('#obstruction-output')).toContainText('3+m² = 7');
  await page.locator('#euler-class').fill('1.5');await page.getByRole('button',{name:'计算 3+m²',exact:true}).click();await expect(page.locator('#obstruction-output')).toContainText('整数');
  await page.getByRole('textbox',{name:'手写证明转写',exact:true}).fill('新的证明，需要重新审阅');await page.getByRole('button',{name:'▶ 核对原稿关键步骤',exact:true}).click();await expect(page.locator('#proof-verdict')).toContainText('需要重新人工审阅');await expect(page.locator('#review-steps')).toBeHidden();
  const downloading=page.waitForEvent('download');await page.getByRole('button',{name:'下载转写与审阅草稿',exact:true}).click();const download=await downloading;const file=await download.path();const draft=JSON.parse(fs.readFileSync(file,'utf8'));expect(draft.transcription).toBe('新的证明，需要重新审阅');expect(draft.reviewAppliesToOriginal).toBe(false);
  await page.setViewportSize({width:390,height:844});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  expect(errors).toEqual([]);
  console.log('PASS: geometry source status, computed SW inverse, proof-gap review, integral obstruction, edited-transcript invalidation, real JSON download and mobile layout');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
