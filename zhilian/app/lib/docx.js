'use strict';
// .docx 解析：按标题层级构造 headingPath，把段落归组为 chunk。
const { readZip } = require('./zip');

function decodeXml(s) {
  return String(s || '')
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"').replace(/&apos;/g, "'")
    .replace(/&#(\d+);/g, (_, d) => String.fromCharCode(+d))
    .replace(/&amp;/g, '&');
}

function headingLevel(style) {
  if (!style) return 0;
  const m = /^Heading\s*([1-6])$/i.exec(style) || /^([1-6])$/.exec(style) || /^标题\s*([1-6])$/.exec(style);
  return m ? +m[1] : 0;
}

function parseDocx(input) {
  const zip = readZip(input);
  const xml = zip['word/document.xml'];
  if (!xml) throw new Error('DOCX 缺少 word/document.xml');
  const s = xml.toString('utf8');
  const blocks = s.split(/<w:p[\s>]/).slice(1);
  const chunks = [];
  const path = [];
  let cur = null;
  for (const b of blocks) {
    const body = b.split('</w:p>')[0];
    const styleM = /<w:pStyle[^>]*w:val="([^"]+)"/.exec(body);
    const lv = headingLevel(styleM && styleM[1]);
    const texts = [];
    const re = /<w:t[^>]*>([\s\S]*?)<\/w:t>/g;
    let m;
    while ((m = re.exec(body))) texts.push(decodeXml(m[1]));
    const text = texts.join('').trim();
    if (!text) continue;
    if (lv > 0) {
      path.length = lv - 1;
      path[lv - 1] = text;
      cur = { heading: text, headingPath: path.filter(Boolean).join(' / '), ordinal: chunks.length, paras: [] };
      chunks.push(cur);
    } else {
      if (!cur) {
        cur = { heading: '文档开头', headingPath: '文档开头', ordinal: 0, paras: [] };
        chunks.push(cur);
      }
      cur.paras.push(text);
    }
  }
  return chunks.filter(c => c.paras.length > 0);
}

module.exports = { parseDocx, decodeXml, headingLevel };
