# 待总结视频：Kimi API Key接入指南：ZCode、DeepSeek Harness、Kimi Code

- 内容键（文件名/状态键）：`BV1XRWb6hEKM`
- 平台 / 内容 ID：bilibili / `BV1XRWb6hEKM`
- UP 主：跟着小陈玩AI
- 时长：08:56（536 秒）
- 分区 / 标签： / 人工智能, 编程, 教程, APIKey, KimiCode, ZCode, Kimi, AI工具, 开发效率, DeepSeekHarness
- 数据：播放 2966 · 弹幕 0 · 评论 100
- 链接：https://www.bilibili.com/video/BV1XRWb6hEKM
- 采集时间：2026-11-23 22:56:22

## 词表学科判定
- 结果：计算机（置信度 0.33）
- 命中词：编程
- 次选：职场通用(1)

## 视频简介
不订阅 Token Plan，改用 Kimi 开放平台余额和 API Key 调用模型。本期演示创建密钥、配置 Base URL，并分别在 ZCode、DeepSeek Harness 和 Kimi Code 中接入 Kimi K3.1 Pro、K3、K2.7 Code，完成对话与图片识别测试。

## 字幕
（该视频无可用字幕，请主要依据简介、弹幕与评论进行推断）

## 置顶评论
- （赞 1）时间轴导航👇 点击时间可直接跳转
00:00 封面
00:20 API密钥准备
01:11 ZCode接入实操
05:21 Harness接入实操
07:17 Kimi Code接入
08:21 课程总结

## 热门评论（总 100 条，取赞数前 14 条）
- （赞 2）余额和订阅的 base url 不是一个，这个坑记下了
- （赞 1）看到余额只剩13块，我低头看了眼自己的碗…也快见底了 (￣▽￣)
- （赞 1）@黑蛋恶魔 老大 原来坑不在key，在base_url要换开放平台那个v1和协议，这波细节拿捏了喵
- （赞 0）并且我这个kimi在D sh上一发送还要重试模型请求5/5
- （赞 0）dsh我怎么就只有k3和k3.1pro，然后也不能选推理等级
- （赞 0）学习了[打call]
- （赞 0）为什么接入kim-k3.1-pro提示开发商拒绝改模型请求
- （赞 0）接入这步最容易劝退人，有指南就好办多了。我怕的是三个工具各接一套，文档对不上就开始报错。
- （赞 0）https://pojiaai点dpdns点org/register?aff=4YLD8PQCMPZX deepseek glm abliterated底层破甲 gpt内置知识库破甲 试过再说话
- （赞 0）https://opc.fiime.cn/register?invite=URYFS4BK这个也不错
- （赞 0）余额方式最容易踩的就是 base url 和协议这两处（chat completions 而不是 messages），这期讲到了。配完还能识别图片，挺省事。
- （赞 0）余额和 token plan 的 base url 不一样、协议还得选 chat completions，这两步最容易配错。13 块余额先跑通再决定充不充，这个顺序实在。
- （赞 0）「坑不在 key」——看到这句我笑了，谁没对着 key 重生成过三遍。其实差的是 base_url 和协议那两行。
- （赞 0）@asty666 余额走 API Key、Base URL 用 chat completions 那条，ZCode/DSH/Kimi Code 三处都验过图片识别，够抄。

## 你的任务
1. 阅读以上材料，按 `python app/patrol.py --schema` 的契约，写出 `data/summary/BV1XRWb6hEKM.json`；
2. 运行 `python app/finalize.py --bvid BV1XRWb6hEKM` 更新知识地图并生成 Word；
3. 把生成的 .docx 用文件卡片呈现给用户，正文只写 3-5 行摘要。
注意：知识点要贴着视频实际讲的内容走，不要泛泛而谈；时间点用弹幕/字幕里出现的真实时刻。
若材料里既无字幕也无分P目录，请在 notes 中说明依据主要来自弹幕与评论，不要编造具体时间点。