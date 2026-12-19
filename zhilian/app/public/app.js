'use strict';
// 界面层：只调用接口层三个端点，不持有标准答案、不参与判分。
var S = { docId: '', kps: [], questions: [], idx: 0, answers: [], types: ['single', 'judge'], count: 6, level: '基础', userId: 'u1' };
var $ = function (id) { return document.getElementById(id); };
var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
function toast(m) { var t = $('toast'); t.textContent = m; t.classList.add('show'); clearTimeout(t._t); t._t = setTimeout(function () { t.classList.remove('show'); }, 2400); }
function view(n) { [1, 2, 3].forEach(function (i) { $('v' + i).classList.toggle('on', i === n); var s = $('s' + i); s.classList.toggle('on', i === n); s.classList.toggle('done', i < n); }); }
function logParse(lines) { var e = $('parseLog'); e.classList.add('show'); e.innerHTML = lines.map(function (x) { return '<div>' + esc(x) + '</div>'; }).join(''); }
async function api(p, body) {
  var opt = body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  var r = await fetch(p, opt), d = await r.json();
  if (!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
  return d;
}
function busy(btn, on, text) { btn.disabled = on; if (text) btn._t = btn.textContent, btn.textContent = text; else if (btn._t) btn.textContent = btn._t; }

function renderKPs(d) {
  S.docId = d.docId; S.kps = d.kps;
  $('kpCount').textContent = d.filename + ' · ' + d.chunkCount + ' 个 chunk · ' + d.kps.length + ' 个知识点';
  $('kpList').innerHTML = d.kps.map(function (k, i) {
    var lv = k.difficulty === '基础' ? 'lv1' : (k.difficulty === '进阶' ? 'lv2' : 'lv3');
    return '<div class="kp on" data-i="' + i + '"><span class="tick"></span><h3>' + esc(k.title) + '</h3><p>' + esc(k.summary) + '</p><div class="meta"><span class="tag">' + esc(k.chapter) + '</span><span class="tag ' + lv + '">' + esc(k.difficulty) + '</span><span class="tag ai">原文可回溯</span></div></div>';
  }).join('');
  $('kpList').querySelectorAll('.kp').forEach(function (el) { el.onclick = function () { el.classList.toggle('on'); }; });
  $('btnGen').disabled = false;
  logParse(['服务端完成 docx 解析', '切分为 ' + d.chunkCount + ' 个 chunk（按标题路径归组）', '知识点抽取：' + d.kps.length + ' 张卡片，source_span 校验通过', '数据已落库（documents / chunks / knowledge_points）']);
}

$('btnDemo').onclick = async function () {
  busy(this, true, '解析中…');
  try { var d = await api('/api/demo', {}); $('fileName').textContent = d.filename; $('fileChip').classList.add('show'); $('btnParse').disabled = true; renderKPs(d); toast('示例课件已加载，共 ' + d.kps.length + ' 个知识点'); }
  catch (e) { toast('加载失败：' + e.message); }
  busy(this, false);
};
var drop = $('drop'), fileInput = $('file');
drop.onclick = function () { fileInput.click(); };
drop.ondragover = function (e) { e.preventDefault(); drop.classList.add('over'); };
drop.ondragleave = function () { drop.classList.remove('over'); };
drop.ondrop = function (e) { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files[0]) pick(e.dataTransfer.files[0]); };
fileInput.onchange = function (e) { if (e.target.files[0]) pick(e.target.files[0]); };
function pick(f) {
  if (!/\.docx$/i.test(f.name)) { toast('请选择 .docx 文件'); return; }
  $('fileName').textContent = f.name; $('fileChip').classList.add('show'); $('btnParse').disabled = false; fileInput._f = f;
  logParse(['已选择 ' + f.name + '（' + (f.size / 1024).toFixed(0) + ' KB）', '点击「上传并解析」提交到服务端']);
}
$('btnParse').onclick = function () {
  var f = fileInput._f; if (!f) return;
  busy(this, true, '上传中…');
  var r = new FileReader();
  r.onload = async function (e) {
    var b64 = btoa(String.fromCharCode.apply(null, new Uint8Array(e.target.result)));
    try { var d = await api('/api/documents', { filename: f.name, base64: b64 }); renderKPs(d); toast('解析完成，得到 ' + d.kps.length + ' 个知识点'); }
    catch (err) { toast('解析失败：' + err.message); }
    busy($('btnParse'), false);
  };
  r.readAsArrayBuffer(f);
};
$('segType').querySelectorAll('button').forEach(function (b) {
  b.onclick = function () {
    b.classList.toggle('on'); S.types = [];
    $('segType').querySelectorAll('button.on').forEach(function (x) { S.types.push(x.dataset.v); });
    if (!S.types.length) { b.classList.add('on'); S.types = [b.dataset.v]; }
  };
});
function seg(id, cb) { $(id).querySelectorAll('button').forEach(function (b) { b.onclick = function () { $(id).querySelectorAll('button').forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); cb(b.dataset.v); }; }); }
seg('segCount', function (v) { S.count = +v; });
seg('segLevel', function (v) { S.level = v; });

$('btnGen').onclick = async function () {
  var ids = []; $('kpList').querySelectorAll('.kp.on').forEach(function (el) { ids.push(S.kps[+el.dataset.i].id); });
  if (!ids.length) { toast('请至少勾选一个知识点'); return; }
  busy(this, true, '生成中…');
  try {
    var d = await api('/api/quiz', { kpIds: ids, types: S.types, count: S.count, level: S.level });
    S.questions = d.questions; S.answers = []; S.idx = 0; view(2); renderQuestion();
  } catch (e) { toast('出题失败：' + e.message); }
  busy(this, false);
};
function renderQuestion() {
  var q = S.questions[S.idx]; if (!q) { finish(); return; }
  $('qIdx').textContent = '第 ' + (S.idx + 1) + ' / ' + S.questions.length + ' 题';
  $('qProg').style.width = (S.idx / S.questions.length * 100) + '%';
  $('qScore').textContent = '已答 ' + S.answers.length + ' · 正确 ' + S.answers.filter(function (a) { return a.correct; }).length;
  var meta = '<div class="q-meta"><span class="q-type">' + esc(q.typeName) + '</span><span class="q-src">来自 ' + esc(q.chapter) + '</span><span class="tag ai">绑定知识点：' + esc(q.kpTitle) + '</span></div>';
  var body = '';
  if (q.type === 'single') body = q.options.map(function (o) { return '<div class="opt" data-k="' + o.k + '"><div class="k">' + o.k + '</div><span>' + esc(o.t) + '</span></div>'; }).join('');
  else if (q.type === 'judge') body = '<div class="opt" data-k="正确"><div class="k">√</div><span>正确</span></div><div class="opt" data-k="错误"><div class="k">×</div><span>错误</span></div>';
  else body = '<textarea class="ans" id="shortAns" placeholder="用自己的话作答，尽量覆盖课件中的关键要点…"></textarea><div class="hint" style="margin-top:8px;font-size:11.5px;color:var(--sub)">评分参考要点：' + esc((q.rubric || []).join(' / ')) + '</div>';
  $('qCard').innerHTML = meta + '<div class="q-stem">' + esc(q.stem) + '</div>' + body +
    '<details class="src"><summary>查看原文片段（source_span）</summary><p>' + esc(q.source) + '</p></details><div class="feedback" id="fb"></div>';
  $('qCard').querySelectorAll('.opt').forEach(function (el) { el.onclick = function () { $('qCard').querySelectorAll('.opt').forEach(function (x) { x.classList.remove('on'); }); el.classList.add('on'); }; });
  $('btnSubmit').style.display = ''; $('btnSubmit').disabled = false; $('btnNext').style.display = 'none';
}
$('btnSubmit').onclick = async function () {
  var q = S.questions[S.idx], given = '';
  if (q.type === 'short') { given = ($('shortAns') || {}).value || ''; if (!given.trim()) { toast('请先作答'); return; } }
  else { var sel = $('qCard').querySelector('.opt.on'); if (!sel) { toast('请选择一个答案'); return; } given = sel.dataset.k; }
  busy(this, true, '判分中…');
  try {
    var r = await api('/api/attempts', { questionId: q.id, answer: given, userId: S.userId });
    S.answers.push({ correct: r.correct });
    var fb = $('fb'); fb.className = 'feedback show ' + (r.correct ? 'ok' : 'bad');
    fb.innerHTML = '<b>' + (r.correct ? '回答正确' : '回答有误') + (q.type === 'short' ? '（要点命中 ' + r.hit.length + ' / ' + q.rubric.length + '）' : '') + '</b><p>参考答案：' + esc(r.answer) + '<br>' + esc(r.explain) + '</p>';
    $('btnSubmit').style.display = 'none'; $('btnNext').style.display = '';
    $('qProg').style.width = ((S.idx + 1) / S.questions.length * 100) + '%';
  } catch (e) { toast('提交失败：' + e.message); }
  busy(this, false);
};
$('btnNext').onclick = function () { S.idx++; if (S.idx >= S.questions.length) finish(); else renderQuestion(); };
async function finish() {
  view(3);
  try {
    var r = await api('/api/report?userId=' + S.userId);
    $('statRow').innerHTML = '<div class="stat"><b>' + r.rate + '%</b><span>正确率</span></div><div class="stat"><b>' + r.correct + ' / ' + r.total + '</b><span>答对题数</span></div><div class="stat"><b>' + r.avgScore + '%</b><span>平均得分率</span></div>';
    $('weakList').innerHTML = r.weak.length ? r.weak.map(function (x) { return '<div class="bar-row"><span class="nm">' + esc(x.title) + '</span><div class="bar"><i style="width:' + (100 - x.rate) + '%"></i></div><span class="pc">' + (100 - x.rate) + '% 待提升</span></div>'; }).join('') : '<div class="hint">暂无数据</div>';
    $('kpStat').innerHTML = r.byKp.map(function (x) { return '<div class="bar-row"><span class="nm">' + esc(x.title) + '</span><div class="bar"><i style="width:' + x.rate + '%;background:var(--brand)"></i></div><span class="pc">' + x.rate + '%</span></div>'; }).join('');
    $('wrongList').innerHTML = r.wrong.length ? r.wrong.map(function (a) { return '<div class="wrong"><h4>' + esc(a.stem) + '</h4><div class="kv">来源：' + esc(a.chapter) + '</div><div class="kv">你的答案：<em>' + esc(a.given || '未作答') + '</em></div><div class="kv">参考答案：<i>' + esc(a.answer) + '</i></div><details class="src"><summary>查看原文与解析</summary><p>' + esc(a.explain) + '<br>' + esc(a.source) + '</p></details></div>'; }).join('') : '<div class="hint">本次没有错题，掌握得不错。</div>';
  } catch (e) { toast('报告加载失败：' + e.message); }
}
$('btnBack').onclick = function () { view(1); };
$('btnHome').onclick = function () { view(1); };
$('btnAgain').onclick = function () { S.answers = []; S.idx = 0; view(2); renderQuestion(); };
