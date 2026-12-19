# 知练 · 课程助手

![Node.js](https://img.shields.io/badge/Node.js-%3E%3D18-339933?logo=node.js&logoColor=white)
![zero dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![tests](https://img.shields.io/badge/tests-16%20passing-success)
![platform](https://img.shields.io/badge/platform-Web-blue)

> 把课程 Word 课件变成可以练的题：导入 `.docx` → 按标题层级切分 → 抽取知识点卡片 → 按知识点出题 → 作答判分 → 成果报告与错题回顾。

**它不是"上传文档 → 调大模型 → 返回一段长文"的聊天套壳**：文档先被切分成带标题路径的片段，知识点与题目都产出为结构化对象，每道题绑定知识点 ID 并回溯原文位置，判定、计分、去重、落库全部留在服务端。模型只在「抽取知识点」和「生成题目」两处介入，且输出受 schema 约束。

## 目录

- [功能特性](#功能特性)
- [快速开始](#快速开始)
- [使用流程](#使用流程)
- [目录结构](#目录结构)
- [数据模型](#数据模型)
- [API 一览](#api-一览)
- [运行测试](#运行测试)
- [分享给别人用](#分享给别人用)
- [设计边界与正式版规划](#设计边界与正式版规划)
- [常见问题](#常见问题)
- [仓库说明](#仓库说明)

## 功能特性

| 能力 | 说明 |
| --- | --- |
| 文档解析 | 用 Node 内置 `zlib` 解 `.docx`，按标题样式构造 `headingPath` 并切分 chunk |
| 知识点抽取 | 标题归一化后去重，保留 `source_span` 回溯原文；服务端校验其命中原文 |
| 自动出题 | 单选 / 判断 / 简答三种题型，按知识点配额分配，可选题量（6 / 10 / 15）与难度 |
| 服务端判分 | 客观题精确比对；简答题按 rubric 要点命中率给分（≥ 0.5 判对） |
| 即时反馈 | 对错、解析、以及「查看原文片段」 |
| 成果报告 | 正确率、平均得分率、薄弱知识点 Top3、各知识点掌握度、错题回顾、再练一次 |
| 数据落库 | 5 张表写入 JSON 文件，报告按 `userId` 行级过滤 |
| 零依赖 | 只用 Node 内置模块，**不需要 `npm install`** |

三个界面：文档与知识点 → 作答练习 → 成果报告，前端只调接口。另有单文件界面原型 `prototype/index.html`，不启动服务端也能看交互。

## 快速开始

环境：Node.js >= 18。无需安装任何第三方包。

```bash
cd app
npm start          # 等价于 node server.js
```

浏览器打开 http://127.0.0.1:3000 ，看到终端输出「知练已启动」即成功。

- 改端口：`PORT=4000 node server.js`（PowerShell 用 `$env:PORT=4000; node server.js`）
- `npm` 不在 PATH 时直接用 `node server.js`，跑测试用 `node --test test/*.test.js`
- 清空数据：`POST /api/reset`，或删除 `app/data/store.json`（运行时会自动重建）

## 使用流程

1. 点「示例课件」加载内置复习要点，或上传自己的 `.docx`；
2. 勾选要练习的知识点卡片；
3. 选题型（单选 / 判断 / 简答）、题量（6 / 10 / 15）、难度 → 生成题目；
4. 逐题作答，即时显示对错、解析与「查看原文片段」；
5. 全部答完查看成果报告；
6. 「再练一次」重来。

```mermaid
flowchart LR
    A["上传 .docx / 示例课件"] --> B["按标题层级切分 chunk"]
    B --> C["抽取知识点卡片<br/>source_span 回溯原文"]
    C --> D["按知识点出题<br/>单选 / 判断 / 简答"]
    D --> E["作答 + 服务端判分"]
    E --> F["成果报告与错题回顾"]
    F -. "再练一次" .-> D
    subgraph SERVER["服务端：解析、校验、判定、落库"]
        B
        C
        D
        E
        F
    end
```

> 当前 B、C、D 由服务端规则生成（保证本地可跑可测）；正式版由 `extract_knowledge` 与 `generate_questions` 两个工具产出结构化 JSON，**模型不参与判分**。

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

## 数据模型

5 张表：`documents`、`chunks`、`knowledge_points`、`questions`、`attempts`。

```mermaid
erDiagram
    DOCUMENTS ||--o{ CHUNKS : "切分为"
    CHUNKS ||--o{ KNOWLEDGE_POINTS : "抽取出"
    KNOWLEDGE_POINTS ||--o{ QUESTIONS : "生成"
    QUESTIONS ||--o{ ATTEMPTS : "产生作答"
```

| 表 | 关键字段 | 作用 |
| --- | --- | --- |
| `documents` | `id`, `filename`, `createdAt` | 记录导入的课件 |
| `chunks` | `heading`, `headingPath`, `ordinal`, `paras` | 按标题层级切分的原文片段，是注入上下文的基本单位 |
| `knowledge_points` | `id`(`kp1`…), `title`, `chapter`, `summary`, `sentences`, `keywords`, `source`, `sourceSpan` | 去重后的知识点卡片 |
| `questions` | `id`(`q1`…), `kpId`, `type`, `difficulty`, `stem`, `options`, `answer`, `rubric`, `sourceSpan` | 绑定知识点、可追溯原文的题目 |
| `attempts` | `id`, `questionId`, `userId`, `given`, `correct`, `score`, `kpId`, `createdAt` | 作答记录，成果报告的数据来源 |

`server.js` 的 `publicQuestion` 会把 `answer` / `explain` 从返回给前端的题目里剥掉 —— **前端拿不到标准答案**。

## API 一览

| 方法 | 路径 | 请求体 / 参数 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/state` | — | 返回各表行数与存储文件路径 |
| POST | `/api/reset` | — | 清空数据 |
| POST | `/api/demo` | — | 载入内置示例课件，返回 chunk 与知识点 |
| POST | `/api/documents` | `{ filename, base64 }` | 上传 `.docx`，解析并抽取知识点 |
| POST | `/api/quiz` | `{ kpIds, types, count, level }` | 生成题目（返回题目已剥离答案） |
| POST | `/api/attempts` | `{ questionId, answer, userId? }` | 提交作答，服务端判分 |
| GET | `/api/report` | `?userId=u1` | 成果报告（按 userId 行级过滤） |

一个最小调用链：

```bash
# 1. 载入示例课件
curl -X POST http://127.0.0.1:3000/api/demo

# 2. 按知识点 kp1 出 6 道题（单选 + 判断）
curl -X POST http://127.0.0.1:3000/api/quiz \
  -H "Content-Type: application/json" \
  -d '{"kpIds":["kp1"],"types":["single","judge"],"count":6,"level":"基础"}'

# 3. 提交作答（answer 按实际题目选项填写）
curl -X POST http://127.0.0.1:3000/api/attempts \
  -H "Content-Type: application/json" \
  -d '{"questionId":"q1","answer":"A","userId":"u1"}'

# 4. 查看成果报告
curl "http://127.0.0.1:3000/api/report?userId=u1"
```

`/api/attempts` 返回 `{ attemptId, correct, score, hit, answer, explain, source, chapter, kpId, kpTitle }`。非 `.docx` 文件返回 400，DOCX 解析失败返回 422，题目不存在返回 404。

## 运行测试

```bash
cd app
npm test
```

16 个用例全部通过，基于 Node 内置 `node:test`，无需额外装包。覆盖 ZIP/DOCX 解析、标题层级切分、知识点去重与原文回溯校验、出题配额与选项有效性、判分、成果报告、端到端 API 链路、异常分支（非 docx / 坏文件 / 空选题 / 不存在的题）以及用户隔离。

| 测试文件 | 关注点 |
| --- | --- |
| `test/zip.test.js` | ZIP 结构、CRC32、构造最小 docx 夹具 |
| `test/docx.test.js` | 标题样式识别、headingPath、XML 实体 |
| `test/quiz.test.js` | 出题配额、选项有效性、判分与报告 |
| `test/api.test.js` | 端到端接口链路与异常分支 |

## 分享给别人用

| 方式 | 做法 | 适用 |
| --- | --- | --- |
| 同一 WiFi 直连 | 启动后把 `http://<你的局域网IP>:3000` 发给对方；服务默认监听所有网卡 | 课堂上最快，零改动 |
| 在线演示链接 | https://zhilian-course-helper.app.workbuddy.host/?sharecode=QF4CPRHN2N | 异地、手机、答辩演示，无需装 Node |
| 发目录自跑 | 把 `app/` 整个目录发给对方，对方自备 Node >= 18 后 `node server.js` | 数据彼此独立 |

⚠️ **多人共用的限制**：`public/app.js` 写死 `userId: 'u1'`，所有访客共用同一份成果报告和错题；`lib/store.js` 每次全量覆写 JSON、无并发锁；没有登录且 `/api/reset` 无鉴权；云端沙箱重启时 JSON 数据可能丢失。所以上面三种方式适合**轮流体验与演示**，不是正式多人服务，也**不要上传敏感课件**。

## 设计边界与正式版规划

| 维度 | 当前可跑可测雏形 | 正式版规划 |
| --- | --- | --- |
| 知识点 / 题目 | 服务端规则生成 | `extract_knowledge` / `generate_questions` 结构化 JSON 输出 |
| 上下文 | 按标题层级切分，只注入相关 chunk + 标题路径 + schema | 加入掌握度与难度自适应策略 |
| 判定与计分 | 服务端比对 / rubric 命中率 | 保持服务端，模型不参与计分 |
| 存储 | 单 JSON 文件全量覆写 | PostgreSQL + 行级权限 |
| 用户 | 写死 `u1` | 用户认证与数据隔离 |
| 文档 | 单文档 | 多文档合并 |

核心边界不变：**题目必须绑定知识点 ID 并能回溯原文位置**，避免生成课件里不存在的考点；AI 的角色、注入的上下文、工具调用与判定落库各自分明。

## 常见问题

- **`npm` 找不到**：直接用 `node server.js` 启动、`node --test test/*.test.js` 跑测试，两者与 `npm start` / `npm test` 完全等价。
- **端口被占用**：`PORT=4000 node server.js`（PowerShell：`$env:PORT=4000; node server.js`）。
- **上传失败**：仅支持 `.docx`；`.doc` 请先用 Word/WPS 另存为 `.docx`。非 docx 返回 400，解析失败返回 422。
- **想清空所有数据**：`POST /api/reset` 或删掉 `app/data/store.json`，下次写入会自动重建。
- **前端为什么看不到答案**：这是设计如此，标准答案与解析只存在于服务端，提交作答后才返回。

## 仓库说明

本仓库根目录下还有一个独立的 Python 项目；「知练」位于 `zhilian/` 子目录，两者互不影响。课程文档、模板、报告与运行数据均未纳入版本控制。
