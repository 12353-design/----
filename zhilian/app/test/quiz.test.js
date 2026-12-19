'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { generateQuestions, grade, buildReport, quota } = require('../lib/quiz');
const { extractKnowledge } = require('../lib/knowledge');
const { parseDocx } = require('../lib/docx');
const { minimalDocx, PARAS } = require('./fixtures.js');

const kps = extractKnowledge(parseDocx(minimalDocx(PARAS)));

test('出题配额：总数等于题量，每个知识点至少 1 题', () => {
  const a = quota(kps, 10);
  assert.equal(a.length, kps.length);
  assert.equal(a.reduce((s, x) => s + x, 0), 10);
  assert.ok(a.every(x => x >= 1));
});

test('出题：题量、知识点绑定、原文位置与答案有效性', () => {
  const qs = generateQuestions(kps, { types: ['single', 'judge', 'short'], count: 10, level: '基础' });
  assert.equal(qs.length, 10);
  assert.equal(new Set(qs.map(q => q.id)).size, 10);
  qs.forEach(q => {
    assert.ok(q.kpId && q.source && q.sourceSpan, '每题必须绑定知识点与原文位置');
    assert.ok(kps.some(k => k.id === q.kpId));
    if (q.type === 'single') {
      assert.equal(q.options.length, 4);
      assert.ok(q.options.some(o => o.k === q.answer), '正确答案必须在选项中');
      assert.equal(new Set(q.options.map(o => o.t)).size, 4, '选项不应重复');
    }
    if (q.type === 'judge') assert.ok(['正确', '错误'].includes(q.answer));
    if (q.type === 'short') assert.ok(q.rubric.length > 0);
  });
});

test('判分：客观题服务端比对，简答题按要点命中率', () => {
  const qs = generateQuestions(kps, { types: ['single', 'judge', 'short'], count: 6 });
  const single = qs.find(q => q.type === 'single');
  assert.equal(grade(single, single.answer).correct, true);
  assert.equal(grade(single, 'Z').correct, false);
  const judge = qs.find(q => q.type === 'judge');
  assert.equal(grade(judge, judge.answer).correct, true);
  assert.equal(grade(judge, judge.answer === '正确' ? '错误' : '正确').correct, false);
  const short = qs.find(q => q.type === 'short');
  const full = grade(short, short.rubric.join('、'));
  assert.equal(full.correct, true);
  assert.equal(full.score, 1);
  assert.equal(grade(short, '无关内容').correct, false);
});

test('成果报告：正确率、薄弱点排序与错题列表', () => {
  const qs = generateQuestions(kps, { types: ['single'], count: 4 });
  const attempts = qs.map((q, i) => ({
    questionId: q.id, kpId: q.kpId, kpTitle: q.kpTitle,
    correct: i < 2, score: i < 2 ? 1 : 0, chapter: q.chapter,
    given: '', answer: q.answer, explain: q.explain, source: q.source
  }));
  const r = buildReport(attempts, qs);
  assert.equal(r.total, 4);
  assert.equal(r.correct, 2);
  assert.equal(r.rate, 50);
  assert.equal(r.wrong.length, 2);
  assert.ok(r.byKp.every((x, i, a) => i === 0 || a[i - 1].rate <= x.rate), '掌握度应升序');
  assert.ok(r.weak.length <= 3);
});
