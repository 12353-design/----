'use strict';
// 能力层：出题配额、判分与成果报告。正式版对应 AI 工具 generate_questions（结构化 JSON）。
const { clip } = require('./knowledge');

const DIFF = { '基础': 0.5, '进阶': 0.75, '综合': 1.0 };
const TYPE_NAME = { single: '单选题', judge: '判断题', short: '简答题' };

function shuffle(a, seed) {
  const r = a.slice();
  let s = seed || 1;
  for (let i = r.length - 1; i > 0; i--) {
    s = (s * 9301 + 49297) % 233280;
    const j = s % (i + 1);
    const t = r[i]; r[i] = r[j]; r[j] = t;
  }
  return r;
}

// 出题配额：权重 = 难度 0.4 + 未掌握度 0.4 + chunk 长度占比 0.2，每个被选知识点至少 1 题。
function quota(kps, count, mastery) {
  const masteryMap = mastery || {};
  const totalLen = kps.reduce((s, k) => s + (k.source || '').length, 0) || 1;
  const w = kps.map(k => 0.4 * (DIFF[k.difficulty] || 0.6)
    + 0.4 * (1 - (masteryMap[k.id] || 0))
    + 0.2 * ((k.source || '').length / totalLen));
  const alloc = kps.map(() => 1);
  let left = Math.max(0, count - kps.length);
  const idx = w.map((_, i) => i).sort((a, b) => w[b] - w[a]);
  while (left > 0) { for (const i of idx) { if (left === 0) break; alloc[i]++; left--; } }
  return alloc;
}

function generateQuestions(kps, opts) {
  const types = (opts && opts.types && opts.types.length) ? opts.types : ['single', 'judge'];
  const count = Math.max(1, +(opts && opts.count) || 6);
  const level = (opts && opts.level) || '基础';
  let picked = kps.slice();
  if (picked.length > count) {
    const order = quota(picked, count);
    picked = picked.map((k, i) => ({ k, i })).sort((a, b) => order[b.i] - order[a.i]).slice(0, count).map(x => x.k);
  }
  const alloc = quota(picked, count);
  const qs = [];
  let n = 0;
  picked.forEach((k, ki) => {
    for (let j = 0; j < alloc[ki]; j++) {
      const t = types[n % types.length];
      const first = (k.sentences && k.sentences[0]) || k.summary;
      const others = kps.filter(x => x.id !== k.id);
      const q = {
        id: 'q' + (qs.length + 1), kpId: k.id, kpTitle: k.title,
        chapter: k.chapter, source: k.source, sourceSpan: k.sourceSpan,
        type: t, difficulty: level, typeName: TYPE_NAME[t]
      };
      if (t === 'single') {
        const distract = others.length
          ? others.map(x => clip((x.sentences && x.sentences[0]) || x.summary, 60))
          : ['该知识点在课件中未出现', '与课件表述相反的结论', '课件未讨论该结论'];
        const raw = shuffle([
          { t: clip(first, 64), ok: true },
          { t: distract[0] || '该知识点在课件中未出现', ok: false },
          { t: distract[1] || '与课件表述相反的结论', ok: false },
          { t: distract[2] || '只在特定条件下成立，课件未说明', ok: false }
        ], qs.length + 7).map((o, i) => ({ k: 'ABCD'[i], t: o.t, ok: o.ok }));
        q.stem = '关于「' + k.title + '」，下列哪项与课件内容一致？';
        q.options = raw.map(o => ({ k: o.k, t: o.t }));
        q.answer = raw.filter(o => o.ok)[0].k;
        q.explain = '正确项出自「' + k.chapter + '」原文；其余选项取自其他章节或为课件未提及的表述。';
      } else if (t === 'judge') {
        const wrong = (n % 2 === 1) && others.length > 0;
        const stat = wrong ? clip((others[0].sentences && others[0].sentences[0]) || others[0].summary, 70) : clip(first, 70);
        q.stem = '判断：根据课件「' + k.chapter + '」的内容，「' + stat + '」这一表述是否正确。';
        q.answer = wrong ? '错误' : '正确';
        q.explain = wrong
          ? '该句实际出自「' + others[0].chapter + '」，与本题章节不符，因此表述错误。'
          : '该句直接取自「' + k.chapter + '」原文，表述正确。';
      } else {
        q.stem = '简述课件中「' + k.title + '」的核心内容，并说明其适用条件或关键步骤。';
        q.rubric = k.keywords && k.keywords.length ? k.keywords : [k.title.slice(0, 4)];
        q.answer = q.rubric.join('、');
        q.explain = '评分按 rubric 要点命中数 / 总要点数判定（由服务端按要点规则判定）。';
      }
      qs.push(q);
      n++;
    }
  });
  return qs;
}

// 服务端判分：模型不参与客观题判定，简答题按要点命中率。
function grade(question, given) {
  if (!question) throw new Error('题目不存在');
  let correct = false, score = 0, hit = [];
  if (question.type === 'short') {
    const text = String(given || '');
    hit = (question.rubric || []).filter(w => text.indexOf(w) >= 0);
    score = question.rubric.length ? hit.length / question.rubric.length : 0;
    correct = score >= 0.5;
  } else {
    correct = String(given || '') === question.answer;
    score = correct ? 1 : 0;
  }
  return {
    correct, score, hit,
    answer: question.answer, explain: question.explain,
    source: question.source, chapter: question.chapter,
    kpId: question.kpId, kpTitle: question.kpTitle
  };
}

function buildReport(attempts, questions) {
  const n = attempts.length;
  const ok = attempts.filter(a => a.correct).length;
  const qMap = {};
  (questions || []).forEach(q => { qMap[q.id] = q; });
  const m = {};
  attempts.forEach(a => {
    if (!m[a.kpId]) m[a.kpId] = { title: a.kpTitle, n: 0, s: 0 };
    m[a.kpId].n++; m[a.kpId].s += a.score;
  });
  const byKp = Object.keys(m).map(k => ({ kpId: k, title: m[k].title, rate: Math.round(m[k].s / m[k].n * 100), n: m[k].n }))
    .sort((a, b) => a.rate - b.rate);
  return {
    total: n, correct: ok, rate: n ? Math.round(ok / n * 100) : 0,
    avgScore: n ? Math.round(attempts.reduce((s, a) => s + a.score, 0) / n * 100) : 0,
    weak: byKp.slice(0, 3), byKp,
    wrong: attempts.filter(a => !a.correct).map(a => ({
      stem: (qMap[a.questionId] || {}).stem || '', chapter: a.chapter,
      given: a.given, answer: a.answer, explain: a.explain, source: a.source
    }))
  };
}

module.exports = { generateQuestions, grade, buildReport, quota, TYPE_NAME };
