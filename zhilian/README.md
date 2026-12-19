# 知练 · 课程助手

把课程 Word 课件变成可以练的题：导入 `.docx` → 按标题层级切分 → 抽取知识点卡片 → 按知识点出题 → 作答判分 → 成果报告与错题回顾。

## 快速开始

零依赖，只需要 Node.js >= 18，**不需要 `npm install`**：

```bash
cd app
npm start          # 等价于 node server.js
```

浏览器打开 http://127.0.0.1:3000 。也可通过 `PORT` 环境变量改端口（`server.js` 读取 `process.env.PORT`）。若 `npm` 不在 PATH，直接执行 `node server.js` 即可。

## 使用流程

1. 点「示例课件」加载内置复习要点，或上传自己的 `.docx`；
2. 勾选要练习的知识点卡片；
3. 选题型（单选 / 判断 / 简答）、题量（6 / 10 / 15）、难度 → 生成题目；
4. 逐题作答，即时显示对错、解析与「查看原文片段」；
5. 全部答完查看成果报告：正确率、平均得分率、薄弱知识点 Top3、各知识点掌握度、错题回顾；
6. 「再练一次」重来。

## 运行测试

```bash
cd app
npm test
```

16 个用例全部通过，基于 Node 内置 `node:test`，无需额外装包。覆盖 ZIP/DOCX 解析、标题层级切分、知识点去重与原文回溯校验、出题配额与选项有效性、判分、成果报告、端到端 API 链路、异常分支（非 docx / 坏文件 / 空选题 / 不存在的题）以及用户隔离。

## 目录结构

```
zhilian/
├─ README.md
├─ app/
│  ├─ server.js           # HTTP 服务与 API 路由；判定与落库都在服务端
│  ├─ lib/zip.js          # 用内置 zlib 解 .docx
│  ├─ lib/docx.js         # 按标题层级构造 headingPath、切分 chunk
│  ├─ lib/knowledge.js    # 抽知识点并校验 source_span 命中原文
│  ├─ lib/quiz.js         # 出题配额、判分、成果报告
│  ├─ lib/store.js        # 5 张表落到 data/store.json
│  ├─ lib/demo.js         # 内置示例课件
│  ├─ public/             # 三个界面，只调接口
│  └─ test/               # 自动化测试（4 个文件）
└─ prototype/index.html   # 单文件界面原型，无需服务端
```

## API 一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/state` | 各表行数 |
| POST | `/api/reset` | 清空数据 |
| POST | `/api/demo` | 载入内置示例课件 |
| POST | `/api/documents` | 上传 `.docx`，解析并抽取知识点 |
| POST | `/api/quiz` | 生成题目（`kpIds` / `types` / `count` / `level`） |
| POST | `/api/attempts` | 提交作答，服务端判分 |
| GET | `/api/report` | 成果报告 |

## 设计要点

- **判定在服务端**：`server.js` 的 `publicQuestion` 会剥掉 `answer` / `explain`，前端拿不到标准答案；判分、校验、落库全部在服务端完成。
- **题目可追溯**：每道题绑定知识点 ID，并带 `source_span` 回溯原文位置，避免生成文档里不存在的考点。
- **上下文受控**：文档按标题层级切分后，只把相关片段 + 标题路径 + 输出 schema 注入提示词，不把整篇文档塞进去。
- **数据模型**：documents / chunks / knowledge_points / questions / attempts 共 5 张表。
- **AI 边界**：当前知识点与题目由服务端规则生成（保证本地可跑、可测），正式版由 `extract_knowledge` 与 `generate_questions` 两个工具产出结构化 JSON；判定与计分始终留在服务端。

## 当前限制（演示 / 测试雏形）

- `public/app.js` 写死 `userId: 'u1'`，多人共用同一份成果报告和错题记录；
- `lib/store.js` 每次全量覆写 JSON、无并发锁，不适合并发写入；
- 没有登录，`/api/reset` 无鉴权；
- 运行数据存于 `app/data/store.json`，已加入 `.gitignore`，运行时自动生成，不进版本库。

正式版规划：PostgreSQL + 用户认证 + 行级权限，以及大模型结构化出题。

> 说明：本仓库根目录下还有一个独立的 Python 项目；「知练」位于 `zhilian/` 子目录，两者互不影响。
