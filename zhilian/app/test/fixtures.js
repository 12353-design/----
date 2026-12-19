'use strict';
// 测试夹具：用内置 zlib 构造最小 .docx，避免依赖外部样本文件。
const { makeZip } = require('../lib/zip');

function docXml(paragraphs) {
  return '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="x"><w:body>' +
    paragraphs.map(p => {
      const style = p.level ? '<w:pPr><w:pStyle w:val="Heading' + p.level + '"/></w:pPr>' : '';
      const runs = (Array.isArray(p.text) ? p.text : [p.text])
        .map(t => '<w:r><w:t>' + t + '</w:t></w:r>').join('');
      return '<w:p>' + style + runs + '</w:p>';
    }).join('') + '</w:body></w:document>';
}
function minimalDocx(paragraphs) {
  return makeZip([
    { name: '[Content_Types].xml', data: '<?xml version="1.0"?><Types/>' },
    { name: 'word/document.xml', data: docXml(paragraphs) }
  ]);
}
const PARAS = [
  { level: 1, text: '第 1 章 计算思维' },
  { text: ['计算思维是把复杂问题分解为可机械执行步骤的思考方式，核心环节包括抽象与分解。'] },
  { text: ['抽象要求忽略无关细节，只保留影响结果的关键属性。'] },
  { level: 2, text: '1.1 抽象与分解' },
  { text: '把统计成绩表中不及格人数抽象为遍历、判断、计数三步，就是一次典型的抽象过程。' },
  { level: 1, text: '第 2 章 算法与复杂度' },
  { text: '大 O 记号描述时间复杂度，刻画输入规模增大时运行时间的增长量级。' },
  { text: 'XML 实体：A &amp; B &lt; C' }
];
module.exports = { minimalDocx, docXml, PARAS };
