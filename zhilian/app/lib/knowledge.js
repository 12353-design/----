'use strict';
// 能力层：知识点抽取。正式版对应 AI 工具 extract_knowledge（结构化 JSON 输出）。
function sentences(t) {
  return String(t || '').split(/(?<=[。；！？])/).map(x => x.trim()).filter(x => x.length > 6);
}
function clip(s, n) {
  s = String(s || '').replace(/\s+/g, ' ');
  return s.length > n ? s.slice(0, n) + '…' : s;
}
function keywords(k) {
  const out = [], seen = {};
  (k.sentences || []).slice(0, 4).forEach(s => {
    const w = s.replace(/[，。；：、（）()「」\s]/g, '').slice(0, 5);
    if (w.length >= 3 && !seen[w]) { seen[w] = 1; out.push(w); }
  });
  return out.slice(0, 4);
}

function extractKnowledge(chunks) {
  const kps = [], seen = {};
  chunks.forEach((c, i) => {
    const body = c.paras.join(' ');
    if (!body.trim()) return;
    const ss = sentences(body);
    const title = c.heading.replace(/^第\s*[0-9一二三四五六七八九十]+\s*[章节]\s*/, '').trim() || c.heading;
    const dedupKey = title.replace(/[\s，。、：]/g, '').toLowerCase();
    if (seen[dedupKey]) return; // 去重：标题归一化后相同则合并，保留最早 source_span
    seen[dedupKey] = 1;
    kps.push({
      id: 'kp' + (kps.length + 1),
      chunkIndex: i,
      title,
      summary: clip(ss.slice(0, 2).join(''), 110),
      chapter: c.heading,
      headingPath: c.headingPath,
      source: clip(body, 180),
      sourceSpan: { chunkIndex: i, text: clip(body, 180) },
      difficulty: i % 3 === 0 ? '基础' : (i % 3 === 1 ? '进阶' : '综合'),
      sentences: ss,
      keywords: keywords({ sentences: ss }),
      dedupKey
    });
  });
  return kps;
}

// 服务端校验：题目/知识点的 source_span 必须命中原文，避免模型编造文档外的考点。
function validateSource(kp, chunks) {
  if (!kp || !kp.sourceSpan) return false;
  const c = chunks[kp.sourceSpan.chunkIndex];
  if (!c) return false;
  const orig = c.paras.join('').replace(/\s+/g, '');
  const probe = String(kp.sourceSpan.text).replace(/…$/, '').replace(/\s+/g, '');
  return probe.length > 0 && orig.indexOf(probe.slice(0, 12)) >= 0;
}

module.exports = { extractKnowledge, validateSource, sentences, clip, keywords };
