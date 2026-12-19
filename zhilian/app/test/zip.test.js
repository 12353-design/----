'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { makeZip, readZip, crc32 } = require('../lib/zip');

test('crc32 与已知值一致', () => {
  assert.equal(crc32(Buffer.from('123456789')), 0xcbf43926);
});

test('ZIP 构造与读取往返（含中文内容）', () => {
  const files = [
    { name: 'word/document.xml', data: '<a>中文内容 &amp; 符号</a>' },
    { name: '[Content_Types].xml', data: '<Types/>' }
  ];
  const zip = makeZip(files);
  const out = readZip(zip);
  assert.equal(out['word/document.xml'].toString('utf8'), files[0].data);
  assert.equal(out['[Content_Types].xml'].toString('utf8'), files[1].data);
});

test('损坏文件被拒绝', () => {
  assert.throws(() => readZip(Buffer.from('not a zip')), /不是有效的 ZIP\/DOCX|未找到 ZIP/);
  assert.throws(() => readZip(Buffer.alloc(10)), /不是有效的 ZIP\/DOCX/);
});
