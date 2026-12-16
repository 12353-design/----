# 课程助手巡检 — 执行记录

## 2026-11-23 23:43
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 浏览器中无正在播放的 B 站课程视频窗口，按约定保持静默：未读取简报、未生成 summary/finalize、未产出文件。
- 结论：巡检链路正常，静默分支工作符合预期。

## 2026-11-24 13:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 无新播放的视频窗口，按静默分支处理：未生成 summary/finalize，未产出文件。

## 2026-11-24 20:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 同样走静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-24 21:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 连续第四次静默：浏览器无 B 站课程视频播放窗口，未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-25 13:01
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 走静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-25 21:47
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-25 22:48
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-26 12:09
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-26 16:12
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-26 17:13
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-26 18:14 — 首次命中 new 分支
- patrol 返回 status=new：BV1XZ4y1S7e1#p32（翁恺 C 语言 P32，循环开篇，12:53）。
- 该片 subtitle 为 null（0 条字幕），依据 493 条弹幕时间戳 + 2325 条评论还原讲解脉络，overview 已注明依据来源。
- 产出 data/summary/BV1XZ4y1S7e1_p32.json：学科「计算机」（已有，is_new_subject=false），10 个知识点，分支为「从判断到循环」「while 循环」「边界与陷阱」。
- finalize 成功，docx 落在 output/笔记/计算机/ 下；知识地图累计 4 视频 / 31 知识点。
- 经验：多 P 视频的 summary.bvid 要填内容键（含 _p32），否则不同分 P 会互相覆盖去重键。

## 2026-11-27 10:15
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-27 21:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-27 22:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-29 00:46
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-29 14:50
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-29 15:51
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-11-30 22:30
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-01 21:39
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-01 22:40
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-01 23:41
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "too_short", "content_id": "BV1Zj1uzHEe3"}`。
- 检测到 BV1Zj1uzHEe3 播放时长过短，未达分析门槛，按静默分支处理：未生成 summary/finalize，未产出文件。

## 2026-12-02 10:14
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-02 00:42 — new 分支但内容非课程，判定误判并跳过
- patrol 返回 status=new：BV1XeaP67EDw（2:25:43，48 首假期歌单，UP 星痴_Daily_），subject=英语（conf 0.58）、is_new_subject=true。
- 核对原始数据：tags 全为音乐类（听歌/歌单/playlist/R&B），desc 是曲目时间轴，tname 为空，0 字幕——确认是音乐合集，非课程；「英语」来自评论里「翻译」「写作」等词命中的词表误判。
- 处置：未生成 summary、未执行 finalize、未产出 docx（避免编造知识点并给知识地图凭空建出「英语」学科手册）；将 state 记录标为 `status=skipped / reason=not_course` 并写 skip_note，后续巡检自然走 already_done 静默。
- 待用户决策：若希望音乐类内容也入库（例如做「歌单卡」而非课程笔记），需先改 patrol 的分类/过滤逻辑（涉及 app/，需用户确认后再动）。

## 2026-12-02 11:15
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-02 12:16
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-02 13:16
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-02 16:02
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-02 22:20
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-03 10:15
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。

## 2026-12-03 11:16
- 执行 `python app/patrol.py`，返回 `{"status": "silent", "reason": "no_video_window"}`。
- 静默分支：未读取简报、未生成 summary、未执行 finalize、未产出文件。
