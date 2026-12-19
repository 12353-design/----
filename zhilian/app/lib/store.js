'use strict';
// 数据层：JSON 文件落库，模拟方案中的 5 张核心表。
const fs = require('fs');
const path = require('path');
const FILE = path.join(__dirname, '..', 'data', 'store.json');

const TABLES = ['documents', 'chunks', 'knowledge_points', 'questions', 'attempts'];
function empty() { const d = {}; TABLES.forEach(t => { d[t] = []; }); return d; }
function load() {
  try { const d = JSON.parse(fs.readFileSync(FILE, 'utf8')); TABLES.forEach(t => { if (!Array.isArray(d[t])) d[t] = []; }); return d; }
  catch (e) { return empty(); }
}
function save(d) { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE, JSON.stringify(d, null, 2), 'utf8'); }
function reset() { const d = empty(); save(d); return d; }

module.exports = { load, save, reset, empty, FILE, TABLES };
