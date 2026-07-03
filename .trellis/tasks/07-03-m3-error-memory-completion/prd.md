# M3 收尾：SRS 接线 + 检索回灌 + 弱点仪表盘

## Goal

补齐错误记忆引擎的"最后一公里"，让「小梅记得你的错」从空头支票变成真实体验：
换一个新会话，小梅能主动制造场景再考你上次犯过的错；答对间隔拉长、再犯间隔缩短；
仪表盘能看到弱点和掌握进度。对应 `docs/prd-error-memory-engine.md` FR6-8（复现/强化）+ FR11（可视化）。

## Requirements

### R1. 检索回灌（FR6/FR7，"记得你"的核心体验）
- 每次 `/chat/stream` 请求时，取该用户**到期该复习**的错误点（`next_review_at <= now`，
  按到期时间升序，最多 3 条），拼进系统提示词一个「薄弱点复现」小节。
- 复现要求**自然嵌入**：让小梅在对话/场景里自然制造机会诱导用户再用这个点，
  **不明说**"我们来复习上次的错误"（FR7：不能像测验弹窗）。
- 自由聊天和场景模式都要注入（场景版拼在场景提示词之后）。
- 没有到期项时零注入、零额外 token。

### R2. 答对/答错判定 + SRS 状态更新（FR8）
- **再犯**（同一 dedup_key 的错误又被识别到）：`save_errors` 的复犯路径调用
  `srs.schedule(correct=False)` 更新四个 SRS 字段（间隔缩到半天、系数下调、退回待复习）。
- **答对**：`/detect` 的识别调用带上该用户的到期错误清单（同 R1 的检索），让 LLM 顺带判定
  「这条消息里用户是否正确使用了清单上的点」；判定为正确使用 → `srs.schedule(correct=True)`
  （间隔拉长、掌握度前进）。
- 判定为"没有涉及该点" → 不动 SRS 状态（不奖不罚）。
- 同一轮里"既判定答对又识别出同点错误"的矛盾情况：**以错误识别为准**（correct=False）。
- 清单为空时，detect 走原有的纯 ErrorList 路径，不加判定负担（识别模型是 nano，别白白增加任务）。

### R3. 弱点仪表盘（FR11，比 PRD §8 的"文字概览"多一步、比完整弱点地图少一步）
- `GET /errors` 响应扩展为带 SRS 字段的完整形状：type / original / correction / explanation /
  occurrence_count / mastery_state / interval_days / next_review_at / last_seen_at。
- 前端新增「弱点」面板（从顶部栏进入，与场景选择面板同级切换）：
  - 排序：待复习 → 巩固中 → 已掌握；同状态内按 occurrence_count 降序。
  - 每行：类型徽章、original → correction、×N 次、掌握状态、下次复习时间（相对表述即可）。
  - 空状态文案（还没有记录时）。

## Constraints

- 遵守项目风格：教材级逐行注释 + PYTHON_NOTES.md 手册引用；前端与既有组件风格一致（tailwind + components/ 拆分）。
- 不引入新依赖。
- beat 状态机、用户水平档位**不在本期**（M3.1）；纠错强度配置（FR10）不在本期。
- srs.py 保持纯函数，不碰数据库——落库转换放 error_store。
- 回灌控制成本：最多 3 条、每条一行以内（PRD §10 的 A7 风险）。

## Acceptance Criteria

- [x] `uv run pytest` 全绿（24 passed，新增 12 个覆盖 due 检索/复犯降级/答对升级/chat 注入/判定回写/越界防御）；
      `uv run ruff check .` 通过；前端 `npm run build` 通过。
- [x] 实测「记得你」体验（research/loop-transcript.md）：会话A 犯「手纸」错 → 新会话B 小梅**第一句**
      就自然聊到写信（「你最近有收到过朋友的信吗？」）。※初版回灌措辞铺垫太弱+nano 判定漏判，
      按"最多迭代一轮"原则改了 review.py 措辞和 detect 判定 few-shot，一轮达标。
      ※另发现 nano 对「一个书」量词错偶发漏检（M2 已知精度问题，M4 evals 度量）。
- [x] 实测 SRS 闭环：答对后 interval=1.0/learning/next≈明天；再犯后 interval=0.5/to_review/count=2。
      另外「同轮既报 used_correctly 又识别出同点错误」的矛盾在实测中真实出现，"识别为准"防御生效。
- [x] 弱点面板：顶部栏「我的弱点」入口、状态分组+次数排序、空状态。npm build 通过（浏览器手动确认留给下次起 dev server 时顺手做）。
- [x] 到期项为空时逐字一致：test_chat_review 有「有记录但未到期 → system == TUTOR_SYSTEM_PROMPT」的精确断言。
