'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parseDocx, decodeXml, headingLevel } = require('../lib/docx');
const { extractKnowledge, validateSource } = require('../lib/knowledge');
const { minimalDocx, PARAS } = require('./fixtures.js');

test('标题样式识别', () => {
  assert.equal(headingLevel('Heading1'), 1);
  assert.equal(headingLevel('Heading3'), 3);
  assert.equal(headingLevel('标题 2'), 2);
  assert.equal(headingLevel('Normal'), 0);
});

test('XML 实体解码', () => {
  assert.equal(decodeXml('A &amp; B &lt; C &gt; D'), 'A & B < C > D');
});

test('docx 按标题层级切分为 chunk，并保留 headingPath', () => {
  const chunks = parseDocx(minimalDocx(PARAS));
  assert.equal(chunks.length, 3);
  assert.equal(chunks[0].heading, '第 1 章 计算思维');
  assert.equal(chunks[1].heading, '1.1 抽象与分解');
  assert.equal(chunks[1].headingPath, '第 1 章 计算思维 / 1.1 抽象与分解');
  assert.equal(chunks[2].heading, '第 2 章 算法与复杂度');
  assert.equal(chunks[0].paras.length, 2);
  assert.ok(chunks[2].paras.join('').includes('A & B < C'));
});

test('知识点抽取、去重与原文回溯校验', () => {
  const chunks = parseDocx(minimalDocx(PARAS));
  const kps = extractKnowledge(chunks);
  assert.equal(kps.length, 3);
  assert.ok(kps[0].title.includes('计算思维'));
  assert.equal(kps[0].difficulty, '基础');
  assert.equal(kps[1].difficulty, '进阶');
  assert.ok(kps.every(k => validateSource(k, chunks)), '每张卡片都应命中原文');
  const bad = Object.assign({}, kps[0], { sourceSpan: { chunkIndex: 0, text: '文档中不存在的内容' } });
  assert.equal(validateSource(bad, chunks), false);
});

test('重复标题的知识点会被去重', () => {
  const dup = PARAS.concat([{ level: 1, text: '第 1 章 计算思维' }, { text: '重复章节的另一段正文，用于验证去重逻辑是否生效。' }]);
  const kps = extractKnowledge(parseDocx(minimalDocx(dup)));
  const titles = kps.map(k => k.title);
  assert.equal(new Set(titles).size, titles.length);
});
