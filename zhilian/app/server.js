'use strict';
// 接口层：三个端点 documents / quiz / attempts + 报告与调试端点。
// 判定、计分、落库全部在服务端；前端拿不到标准答案与模型密钥。
const http = require('http');
const fs = require('fs');
const path = require('path');
const { parseDocx } = require('./lib/docx');
const { extractKnowledge, validateSource } = require('./lib/knowledge');
const { generateQuestions, grade, buildReport } = require('./lib/quiz');
const store = require('./lib/store');
const { DEMO } = require('./lib/demo');

const PUBLIC = path.join(__dirname, 'public');
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml' };

let state = store.load();
const persist = () => store.save(state);
const now = () => new Date().toISOString();
const uid = p => p + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);

class HttpError extends Error { constructor(code, msg) { super(msg); this.code = code; } }
const bad = msg => { throw new HttpError(400, msg); };

function readBody(req) {
  return new Promise((resolve, reject) => {
    const parts = []; let size = 0;
    req.on('data', c => { size += c.length; if (size > 20 * 1024 * 1024) { reject(new HttpError(413, '请求体过大')); req.destroy(); } parts.push(c); });
    req.on('end', () => { try { resolve(parts.length ? JSON.parse(Buffer.concat(parts).toString('utf8')) : {}); } catch (e) { reject(new HttpError(400, 'JSON 格式错误')); } });
    req.on('error', reject);
  });
}
function send(res, code, data) {
  const body = JSON.stringify(data);
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}
function serveStatic(res, pathname) {
  let rel = pathname === '/' ? 'index.html' : pathname.replace(/^\/+/, '');
  const full = path.resolve(PUBLIC, rel);
  if (!full.startsWith(PUBLIC)) { send(res, 403, { error: '禁止访问' }); return; }
  fs.readFile(full, (err, buf) => {
    if (err) { send(res, 404, { error: '页面不存在: ' + pathname }); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(full).toLowerCase()] || 'application/octet-stream' });
    res.end(buf);
  });
}

function ingest(chunks, filename) {
  if (!chunks.length) bad('文档中没有可抽取的正文');
  const docId = uid('doc');
  const kps = extractKnowledge(chunks).filter(k => validateSource(k, chunks));
  if (!kps.length) bad('知识点抽取结果未通过原文回溯校验');
  state.documents.push({ id: docId, ownerId: 'local', filename, status: 'ready', createdAt: now() });
  chunks.forEach((c, i) => state.chunks.push({
    id: uid('ck'), docId, chunkIndex: i, heading: c.heading,
    headingPath: c.headingPath, ordinal: c.ordinal, text: c.paras.join(' '), tokenCount: c.paras.join('').length
  }));
  kps.forEach(k => state.knowledge_points.push(Object.assign({}, k, { docId })));
  persist();
  return { docId, filename, chunkCount: chunks.length, kps };
}
function publicQuestion(q) {
  const o = Object.assign({}, q);
  delete o.answer; delete o.explain;
  return o;
}

async function api(req, res, u) {
  const p = u.pathname, method = req.method;
  if (p === '/api/state' && method === 'GET') {
    const counts = {}; store.TABLES.forEach(t => { counts[t] = state[t].length; });
    return send(res, 200, { counts, storeFile: store.FILE });
  }
  if (p === '/api/reset' && method === 'POST') { state = store.reset(); return send(res, 200, { ok: true }); }
  if (p === '/api/demo' && method === 'POST') {
    const chunks = DEMO.map(d => ({ heading: d.heading, headingPath: d.headingPath, ordinal: d.ordinal, paras: d.paras.slice() }));
    return send(res, 200, ingest(chunks, '示例课件·计算与人工智能基础A复习要点.docx'));
  }
  if (p === '/api/documents' && method === 'POST') {
    const b = await readBody(req);
    if (!b.base64) bad('缺少 base64 文件内容');
    if (!/\.docx$/i.test(b.filename || '')) bad('仅支持 .docx 文件');
    let chunks;
    try { chunks = parseDocx(Buffer.from(b.base64, 'base64')); }
    catch (e) { throw new HttpError(422, 'DOCX 解析失败: ' + e.message); }
    return send(res, 200, ingest(chunks, b.filename));
  }
  if (p === '/api/quiz' && method === 'POST') {
    const b = await readBody(req);
    const ids = Array.isArray(b.kpIds) ? b.kpIds : [];
    const kps = state.knowledge_points.filter(k => ids.indexOf(k.id) >= 0);
    if (!kps.length) bad('请至少选择一个已存在的知识点');
    const qs = generateQuestions(kps, { types: b.types, count: b.count, level: b.level });
    qs.forEach(q => state.questions.push(q));
    persist();
    return send(res, 200, { questions: qs.map(publicQuestion) });
  }
  if (p === '/api/attempts' && method === 'POST') {
    const b = await readBody(req);
    const q = state.questions.find(x => x.id === b.questionId);
    if (!q) throw new HttpError(404, '题目不存在');
    const r = grade(q, b.answer);
    const rec = {
      id: uid('at'), questionId: q.id, userId: b.userId || 'u1',
      given: String(b.answer || ''), correct: r.correct, score: r.score,
      kpId: r.kpId, kpTitle: r.kpTitle, chapter: r.chapter,
      answer: r.answer, explain: r.explain, source: r.source, createdAt: now()
    };
    state.attempts.push(rec); persist();
    return send(res, 200, Object.assign({ attemptId: rec.id }, r));
  }
  if (p === '/api/report' && method === 'GET') {
    const userId = u.searchParams.get('userId') || 'u1';
    const attempts = state.attempts.filter(a => a.userId === userId); // 行级权限：只看自己的作答
    return send(res, 200, buildReport(attempts, state.questions));
  }
  throw new HttpError(404, '未知接口: ' + p);
}

function createApp() {
  return http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    if (!u.pathname.startsWith('/api/')) {
      if (req.method !== 'GET') { send(res, 405, { error: '仅支持 GET 静态资源' }); return; }
      return serveStatic(res, u.pathname);
    }
    Promise.resolve(api(req, res, u)).catch(e => {
      const code = e instanceof HttpError ? e.code : 500;
      if (code === 500) console.error('[server]', e);
      send(res, code, { error: e.message || '服务端异常' });
    });
  });
}

if (require.main === module) {
  const port = +process.env.PORT || 3000;
  createApp().listen(port, () => {
    console.log('知练已启动: http://127.0.0.1:' + port);
    console.log('运行测试: npm test');
  });
}
module.exports = { createApp };
