# M5 自定义脚本 + 水平测评 + 脚本库重构

## Goal

`docs/prd-onboarding-and-polish.md` + 脚本 PRD §6。三部分（分阶段执行）：
A 脚本库重构（用户点名 + B 的前提）、B 自定义脚本、C 水平测评。别贪多，一段跑通再下一段。

## A. 脚本库重构（本期先做）

现有 6 个脚本（b1/b2/d1/d2/t1/t2）等级散乱（HSK 1-2 / 3 / 3-4 / 4-5 混着）、类型也不齐。重排成：
- **每个 HSK 等级（1~6）两个脚本 = 共 12 个**，难度阶梯清晰。类型由实现者定，覆盖 日常/社交/旅游/商务/兴趣。
- Script 模型加 `hsk_level: int`（1~6）字段用于分组；`level_range` 保留作展示（设 `HSK {n}`）。
- 前端 ScriptPicker 从「按 category 分组」改为「**按 HSK 等级分组**」（HSK1→2 个 … HSK6→2 个）；
  category 仍用于卡片类型徽章/emoji（需要新增 social/interest 两类）。
- 参考难度阶梯（实现者可微调，但要合理递增）：
  - L1：打招呼·自我介绍 / 便利店买水
  - L2：餐厅点菜 / 问路
  - L3：跟朋友约周末 / 药店买感冒药
  - L4：酒店入住 / 电话改约时间
  - L5：面试·自我介绍与经历 / 跟朋友聊一部电影
  - L6：工作会议·协商方案 / 就一个社会话题交换看法
- 每个脚本填全 Script 字段（goal/roles/target_points/interference_notes/4 个左右 beats/branches/success），
  质量对齐现有 d1/b1 的水准，target_points 和 interference_notes 要贴日本学习者。
- **保持测试绿**：现有测试/research 引用了 d1（test_beat_state 的黄金串、beat 数）——重构后更新这些引用
  （用新的等价脚本 id + 对应 beat 数），别让 evals/单测挂。

## B. 自定义脚本（下一阶段）

- 用户用自然语言描述想练的场景 → LLM **structured output 生成 Script** → 用户确认 → 存库（按 user_id）。
- 新表 `custom_scripts`（存序列化的 Script + user_id + hsk_level）；`GET /scripts` 返回 内置 + 该用户自定义。
- `POST /scripts/generate {description, hsk_level?}` → 返回生成的 Script 草稿（先不落库，用户确认）；
  `POST /scripts` 保存确认后的脚本；`DELETE /scripts/{id}` 删自定义（内置不可删）。
- 前端：ScriptPicker 加「自己编一个场景」入口 → 描述框 → 生成预览 → 保存；自定义脚本进列表（可删）。

## C. 水平测评（下一阶段）

- Onboarding：开场几轮轻量对话/问答估出用户 HSK 档位 → 写入（替代/初始化 M3.1 的自报 hskLevel）。
- 触发：首次进入（没设过 HSK）时引导「先测一下水平？」；也可从 ⚙ 主动重测。
- 估档用 structured output（给几轮用户中文 → 输出 hsk_level + 理由）；结果落 localStorage（同现有 hskLevel）。

## Constraints
- Script 模型改动要前后端同步、build_script_system_prompt 仍工作、旧测试更新。
- 自定义脚本走 structured output（复用 complete_structured）；custom_scripts 表按项目先例（SQLModel + 删库重建或新表 create_all）。
- 前端遵守 CLAUDE.md 原子 CSS；popover 两教训。后端教材级注释。
- 不引入新依赖（LLM 生成/测评都用现有栈）。

## Acceptance Criteria（分阶段勾）
- [x] A：12 个脚本（每 HSK 级 2 个），选择面板按等级分组；hsk_level 字段前后端通；build + pytest 绿（含更新后的 d1 相关测试）。
- [x] B：能用自然语言生成一个脚本、预览、保存、在列表里选它练；能删自定义脚本。
- [x] C：新用户几轮后被估出 HSK 档位并写入；能主动重测。
