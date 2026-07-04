# M5 技术设计（分阶段）

## Part A：脚本库重构（本期）
### 模型
- Script 加 `hsk_level: int`（1~6，分组用）；`level_range: str` 保留作展示 → 每个设 `f"HSK {n}"`。
- 前端 types/index.ts Script 同步加 `hsk_level: number`。
### 12 个脚本（每级 2 个；id 方案见下，**d1 保留给 L1 便利店以少动测试**）
- L1: `d1` 便利店买水(daily) / `l1-hello` 打招呼·自我介绍(social)
- L2: `l2-order` 餐厅点菜(daily) / `l2-ask` 问路(travel)
- L3: `l3-weekend` 跟朋友约周末(social) / `l3-pharmacy` 药店买感冒药(daily)
- L4: `l4-hotel` 酒店入住(travel) / `l4-reschedule` 电话改约时间(social)
- L5: `l5-interview` 面试·自我介绍与经历(business) / `l5-movie` 跟朋友聊一部电影(interest)
- L6: `l6-meeting` 工作会议·协商方案(business) / `l6-topic` 就一个社会话题交换看法(interest)
- 每个填全字段，4 个左右 beats，质量对齐现有 d1/b1；target_points/interference_notes 贴日本学习者。
### category 扩两类
- ScriptCategory 加 `social` / `interest`；categories.ts 的 LABELS/EMOJI 补：social 🗣️、interest 💡。
### 前端分组改按等级
- ScriptPicker：`groups[s.hsk_level]`（1..6 升序），组标题「HSK n」；卡片保留 category emoji + level badge。
### 测试更新（保持绿）
- test_beat_state 的 `_D1_LEGACY_GOLDEN` 逐字黄金串会因 d1 内容改写而失配——**改成结构断言**更稳：
  None 形态输出「含全部 beats + 含『自己根据对话历史判断』段 + 不含『## 当前节点』」。d1 beats 保持 4 个 →
  「第 1/4 步」等断言不动。test_chat_review / test_vocab_review 用 d1 的地方确认仍解析得到。

## Part B：自定义脚本（下一阶段）
- 新表 `custom_scripts`（id/user_id/hsk_level/序列化 Script JSON/created_at）。
- `POST /scripts/generate {description, hsk_level?}` → complete_structured 出 Script 草稿（不落库）。
- `POST /scripts` 保存；`DELETE /scripts/{id}` 删自定义；`GET /scripts` = 内置 + 该用户自定义。
- 前端：ScriptPicker「自己编一个场景」→ 描述→生成预览→保存→入列表（可删）。

## Part C：水平测评（下一阶段）
- `POST /assess {messages}` → structured `{hsk_level, reason}`（几轮中文估档）。
- 前端 onboarding：没设过 HSK 时引导测评；⚙ 可主动重测；结果写 lib/hskLevel（同现有）。
