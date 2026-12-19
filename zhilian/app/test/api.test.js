'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { createApp } = require('../server');
const { generateQuestions } = require('../lib/quiz');
const { minimalDocx, PARAS } = require('./fixtures.js');

let server, base;
async function post(p, b) {
  const r = await fetch(base + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) });
  return { status: r.status, data: await r.json() };
}
async function get(p) { const r = await fetch(base + p); return { status: r.status, data: await r.json() }; }

test.before(async () => {
  server = createApp();
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  base = 'http://127.0.0.1:' + server.address().port;
});
test.after(() => new Promise(resolve => server.close(resolve)));

test('端到端：导入 → 出题 → 作答判分 → 成果报告 → 落库，且答案不下发前端', async () => {
  assert.equal((await post('/api/reset')).data.ok, true);
  const demo = await post('/api/demo', {});
  assert.equal(demo.status, 200);
  assert.equal(demo.data.kps.length, 5);
  assert.equal(demo.data.chunkCount, 5);

  const opts = { types: ['single', 'judge'], count: 6, level: '基础' };
  const quiz = await post('/api/quiz', { kpIds: demo.data.kps.map(k => k.id), ...opts });
  assert.equal(quiz.status, 200);
  const qs = quiz.data.questions;
  assert.equal(qs.length, 6);
  assert.ok(qs.every(q => q.answer === undefined && q.explain === undefined), '标准答案不能下发给前端');

  // 测试内部复现同一批题目，按 id 提交正确答案，验证服务端判分链路
  const withAnswers = generateQuestions(demo.data.kps, opts);
  for (const q of qs) {
    const real = withAnswers.find(x => x.id === q.id);
    const r = await post('/api/attempts', { questionId: q.id, answer: real.answer, userId: 'u1' });
    assert.equal(r.status, 200);
    assert.equal(r.data.correct, true, '第 ' + q.id + ' 题应判为正确');
    assert.equal(r.data.answer, real.answer);
  }
  const report = await get('/api/report?userId=u1');
  assert.equal(report.data.total, 6);
  assert.equal(report.data.rate, 100);
  assert.equal(report.data.wrong.length, 0);

  const st = await get('/api/state');
  assert.equal(st.data.counts.documents, 1);
  assert.equal(st.data.counts.chunks, 5);
  assert.equal(st.data.counts.knowledge_points, 5);
  assert.equal(st.data.counts.questions, 6);
  assert.equal(st.data.counts.attempts, 6);
});

test('上传真实 .docx：服务端解析并校验原文回溯', async () => {
  const b64 = minimalDocx(PARAS).toString('base64');
  const r = await post('/api/documents', { filename: '测试课件.docx', base64: b64 });
  assert.equal(r.status, 200);
  assert.equal(r.data.chunkCount, 3);
  assert.equal(r.data.kps.length, 3);
  assert.ok(r.data.kps.every(k => k.sourceSpan && k.chapter));
});

test('异常分支：参数与文件类型校验', async () => {
  assert.equal((await post('/api/documents', { filename: 'a.pdf', base64: 'AA==' })).status, 400);
  assert.equal((await post('/api/documents', { filename: 'a.docx' })).status, 400);
  assert.equal((await post('/api/documents', { filename: '坏文件.docx', base64: 'bm90IGEgemlw' })).status, 422);
  assert.equal((await post('/api/quiz', { kpIds: [] })).status, 400);
  assert.equal((await post('/api/attempts', { questionId: '不存在' })).status, 404);
  assert.equal((await get('/api/nope')).status, 404);
});

test('行级权限概念：报告只统计该用户的作答', async () => {
  const r = await get('/api/report?userId=other');
  assert.equal(r.data.total, 0);
  assert.equal(r.data.rate, 0);
});
