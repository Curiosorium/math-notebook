/* Demo UI uses textContent for all user content; no eval or simulated Python. */
(function () {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const page = document.body.dataset.demo;
  document.querySelectorAll('[data-run]').forEach(button => button.addEventListener('click', () => $(button.dataset.run).click()));
  document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault(); $(page === 'euler' ? 'verify-code' : 'review-proof').click();
    }
  });
  function output(id, message, kind = '') {$(id).textContent = message; $(id).dataset.kind = kind;}
  function download(name, value) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], {type:'application/json'}));
    const link = document.createElement('a'); link.href = url; link.download = name; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  if (page === 'euler') {
    const correct = $('code').value;
    const buggy = 'def solve(limit):\n    # Bug: excludes multiples of both 3 and 5\n    return sum(n for n in range(1, limit)\n               if (n % 3 == 0) ^ (n % 5 == 0))';
    let busy = false, version = 0;
    function dirty() {
      version++; $('code-state').textContent = '有未运行的修改'; $('result-state').textContent = '输出已过期';
      output('euler-output', '输入已更改。请重新运行；此前结果不代表当前代码。');
    }
    $('code').addEventListener('input', dirty); $('limit').addEventListener('input', dirty);
    $('bug-example').addEventListener('click', () => {$('code').value = buggy; dirty();});
    $('reset-code').addEventListener('click', () => {$('code').value = correct; dirty();});
    async function api(path, body) {
      const response = await fetch('/api/' + path, body ? {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {});
      let result;
      try {result = await response.json();} catch {throw new Error('没有可用的文档工作台 API。请按 demo/README.md 启动服务。');}
      if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
      return result;
    }
    if (location.protocol === 'file:') $('connection').textContent = '静态阅读 · 未连接 Python';
    else api('status').then(status => {
      $('connection').textContent = !status.authenticated ? '请先在工作台登录' : status.compute_enabled ? 'marimo · 按需计算' : '计算已关闭';
    }).catch(() => {$('connection').textContent = '未连接计算服务';});
    async function run(verify) {
      if (busy) return;
      const limit = Number($('limit').value);
      if (!Number.isInteger(limit) || limit < 1 || limit > 100000) {output('euler-output', 'N 必须是 1–100000 的整数。', 'error'); return;}
      if (location.protocol === 'file:') {output('euler-output', '请通过文档工作台的 /demo/euler.html 打开本页，才能真实执行 Python。启动方式见 demo/README.md。', 'error'); return;}
      busy = true; const started = performance.now(), runVersion = version;
      ['run-code','verify-code'].forEach(id => {$(id).disabled = true;});
      $('result-state').textContent = 'marimo 执行中'; output('euler-output', '正在创建按需计算进程…');
      const code = $('code').value;
      const execute = `import json as _json\n_demo_result = {"answer": repr(solve(${limit})), "tests": []}\n` + (verify ? `for _n, _expected in [(1,0),(3,0),(4,3),(6,8),(10,23),(16,60),(100,2318),(1000,233168)]:\n    _actual = solve(_n)\n    _demo_result["tests"].append({"n": _n, "expected": str(_expected), "actual": repr(_actual), "passed": _actual == _expected})\n_m3, _m5, _m15 = (${limit}-1)//3, (${limit}-1)//5, (${limit}-1)//15\n_reference = 3*_m3*(_m3+1)//2 + 5*_m5*(_m5+1)//2 - 15*_m15*(_m15+1)//2\n_actual_current = solve(${limit})\n_demo_result["tests"].append({"n": ${limit}, "expected": str(_reference), "actual": repr(_actual_current), "passed": _actual_current == _reference, "label": "当前参数容斥交叉核对"})\n` : '') + 'print("MATHNB_DEMO:" + _json.dumps(_demo_result))';
      try {
        const result = await api('run', {blocks:[
          {id:'d'.repeat(32),type:'code',body:code},
          {id:'e'.repeat(32),type:'code',body:execute}
        ]});
        if (runVersion !== version) {output('euler-output', '执行期间输入已改变，本次输出已过期，请重新运行。'); $('result-state').textContent='输出已过期'; return;}
        if (!result.succeeded) {
          const errors = Object.entries(result.cells).filter(([,cell]) => cell.error).map(([id,cell]) => `${id === 'd'.repeat(32) ? '实现' : '调用/验证'}单元格：${cell.error}`);
          throw new Error(errors.join('\n') || 'Python 执行失败。');
        }
        const line = result.stdout.split('\n').filter(line=>line.startsWith('MATHNB_DEMO:')).at(-1);
        if (!line) throw new Error('Python 没有返回可读取的结果，请检查 solve 是否有打印或提前退出。');
        const data = JSON.parse(line.slice('MATHNB_DEMO:'.length));
        const passed = data.tests.filter(t=>t.passed).length;
        output('euler-output', `solve(${limit}) = ${data.answer}\n` + (verify ? `验证：${passed}/${data.tests.length} 项通过\n\n` + data.tests.map(t=>`${t.passed ? '✓' : '✗'} ${t.label || `N=${t.n}`} · 期望 ${t.expected}，实际 ${t.actual}`).join('\n') : '代码已实际执行；尚未运行验证。'), verify && passed !== data.tests.length ? 'error' : 'success');
        $('code-state').textContent='已运行'; $('result-state').textContent=`${verify ? (passed === data.tests.length ? '测试通过' : '发现反例') : '运行完成'} · ${((performance.now()-started)/1000).toFixed(2)}s`;
      } catch (error) {output('euler-output', error.message, 'error'); $('result-state').textContent='执行未完成';}
      finally {busy=false; ['run-code','verify-code'].forEach(id=>{$(id).disabled=false;});}
    }
    $('run-code').addEventListener('click',()=>run(false)); $('verify-code').addEventListener('click',()=>run(true));
  }
  if (page === 'geometry') {
    const original = $('transcription').value;
    let selectedUrl = null;
    const image = $('proof-photo');
    function showPhoto(source) {
      image.onload=()=>{image.hidden=false; $('photo-placeholder').hidden=true; $('photo-state').textContent='原图已载入'; $('zoom-photo').disabled=false;};
      image.onerror=()=>{image.hidden=true; $('photo-placeholder').hidden=false; $('photo-state').textContent='等待原图文件'; $('zoom-photo').disabled=true;};
      image.src=source;
    }
    showPhoto('assets/geometry-topology-q4.png');
    $('photo-input').addEventListener('change',()=>{
      const file=$('photo-input').files[0]; if (!file) return;
      if (!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size>32*1024*1024) {output('photo-note','请选择不超过 32 MiB 的 PNG/JPEG/WebP 图片。','error'); return;}
      if (selectedUrl) URL.revokeObjectURL(selectedUrl);
      selectedUrl=URL.createObjectURL(file);showPhoto(selectedUrl);
      $('photo-note').textContent='已选择本机图片。没有上传或写入仓库；刷新后需重新选择。';
    });
    $('zoom-photo').addEventListener('click',()=>{const zoomed=image.classList.toggle('zoomed');$('zoom-photo').textContent=zoomed?'收起原图':'放大原图';});
    $('transcription').addEventListener('input',()=>{
      $('transcript-state').textContent='转写已修改';$('review-state').textContent='输出已过期';$('review-steps').hidden=true;
      output('proof-verdict','转写已修改。现有审阅只对应预置原稿，不能用于判定新证明。');
    });
    $('review-proof').addEventListener('click',()=>{
      if ($('transcription').value !== original) {output('proof-verdict','当前转写与预置原稿不同，需要重新人工审阅。本页不会给修改后的任意证明自动评分。','error');$('review-state').textContent='需要人工审阅';return;}
      const inverse=GeometryReview.inverseMod2(0b111), product=GeometryReview.multiplyMod2(0b111,inverse);
      if (inverse!==0b011 || product!==1) throw new Error('截断多项式核对失败');
      output('proof-verdict','需要补充论证。\n实际运算核对：(1+a+a²)(1+a) = 1，在 F₂[a]/(a³) 中。\n所以 w(ν)=1+a，而非具有非零 w₄ 的类。实秩 2 并不排除 w₂(ν)=a。','error');
      $('review-steps').hidden=false;$('review-state').textContent='已核对 · 存在缺口';
    });
    $('check-obstruction').addEventListener('click',()=>{
      try {const m=Number($('euler-class').value);if (!$('euler-class').value.trim()) throw new Error('请输入整数');const result=GeometryReview.obstruction(m);output('obstruction-output',`m = ${m}，3+m² = ${result} ≠ 0。\n对所有整数都有 m²≥0，因此 3+m²≥3；完整论证不依赖有限枚举。`,'success');}
      catch(error){output('obstruction-output',error.message,'error');}
    });
    $('save-transcript').addEventListener('click',()=>download('geometry-topology-review.json',{
      title:'用户提供：2025 丘成桐大学生数学竞赛几何与拓扑第四题',
      provenance:'根据对话图片整理的转写；非自动 OCR；题号未独立核实',
      transcription:$('transcription').value,review:$('proof-verdict').textContent,
      reviewAppliesToOriginal:$('transcription').value===original, imageIncluded:false
    }));
  }
})();
