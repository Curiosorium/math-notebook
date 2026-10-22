// Real pointer events against a disposable document project, with compute disabled.
const path = require('node:path');
const {chromium, expect} = require(path.resolve(__dirname, '../web/node_modules/@playwright/test'));
const url = process.argv[2];
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(url || '')) throw new Error('Pass a loopback document server URL');
(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1200,height:1000}});
    const errors=[]; page.on('pageerror', e=>errors.push(e.message));
    await page.goto(url);
    await expect(page.getByRole('status')).toContainText('已读取');
    await page.getByRole('button',{name:'＋ 图形',exact:true}).click();
    let block = page.locator('[data-block-type=diagram]').last();
    const blockId = await block.getAttribute('data-block-id');
    let svg = block.getByRole('img',{name:'图形画布'});
    async function point(x,y) {
      await svg.scrollIntoViewIfNeeded();
      const b=await svg.boundingBox(); return {x:b.x+x*b.width/600,y:b.y+y*b.height/400};
    }
    async function click(x,y) {const p=await point(x,y);await page.mouse.click(p.x,p.y);}
    async function drag(x,y,xx,yy) {
      const p=await point(x,y), q=await point(xx,yy);
      await page.mouse.move(p.x,p.y);await page.mouse.down();await page.mouse.move(q.x,q.y,{steps:10});await page.mouse.up();
    }
    await block.getByLabel('图形标签',{exact:true}).fill('A');
    await block.getByRole('button',{name:'标签',exact:true}).click();await click(100,100);
    await block.getByLabel('图形标签',{exact:true}).fill('B');await click(400,200);
    await block.getByRole('button',{name:'箭头',exact:true}).click();await drag(100,100,400,200);
    await block.getByRole('button',{name:'选择/移动',exact:true}).click();
    // Text is hit above its baseline; preserve the pointer offset when moving.
    await drag(105,94,155,124);
    await expect(block.locator('line')).toHaveAttribute('x1','150');
    expect(Number(await block.locator('line').getAttribute('y1'))).toBeCloseTo(130, 3);
    await block.getByLabel('图形标签',{exact:true}).fill('A edited');
    await block.getByRole('button',{name:'更新所选标签',exact:true}).click();
    async function save() {
      const response=page.waitForResponse(r=>r.url().endsWith('/api/document') && r.request().method()==='POST');
      await page.getByRole('button',{name:'保存文档',exact:true}).click();expect((await response).status()).toBe(200);
    }
    await save();
    const saved=await (await page.request.get(url+'/api/document')).json();
    const [a,b,edge]=saved.assets[blockId].objects;
    expect(edge.source).toBe(a.id);expect(edge.target).toBe(b.id);expect(a.text).toBe('A edited');
    await page.reload();await expect(page.getByRole('status')).toContainText('已读取');
    block=page.locator(`[data-block-id="${blockId}"]`);svg=block.getByRole('img',{name:'图形画布'});
    await expect(block.locator('line')).toHaveAttribute('x1','150');
    await block.getByRole('button',{name:'选择/移动',exact:true}).click();await click(155,124);
    await block.getByRole('button',{name:'删除图形对象',exact:true}).click();
    await expect(block.locator('line')).toHaveAttribute('x1','150');await save();
    const after=await (await page.request.get(url+'/api/document')).json();
    const remaining=after.assets[blockId].objects;
    expect(remaining).toHaveLength(2);expect(remaining[1].source).toBeUndefined();expect(remaining[1].target).toBe(b.id);
    expect(remaining[1].x1).toBe(150);expect(errors).toEqual([]);
    console.log('PASS: pointer-created bound arrow follows moved label; label editing and bindings survive save/reload; deletion preserves edge geometry');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
