# PRD：场景日语化（Script `_ja` 字段 + 显示跟随语言）

## 背景

i18n（任务 A）已让 UI 外壳本地化，但**场景数据**（脚本的标题/目标/角色/节点意图）仍是后端来的中文。
面向日本用户，这些**用户可见的场景文字要日语**——但喂 LLM 的字段必须留中文（否则小梅的中文
角色扮演会被日语污染、退化）。同一脚本因此需双语：中文（喂 LLM + 中文界面）+ 日语（日语界面显示）。

## 需求 / 验收标准

1. Script / Beat 加 `_ja` 字段（用户可见字段）：`title_ja`、`goal_ja`、`goals_ja`（列表）、`roles_ja`、
   `Beat.intent_ja`。均可选、默认空。现有中文字段原样保留（继续喂 `build_script_system_prompt` + 中文界面显示）。
2. 内置 12 个脚本补齐全部 `_ja`（自然、面向日本学习者的日语）。
3. 自定义脚本生成 prompt 改为**同时产出**中文（LLM 用的 ai_prompt/expect/success 等）+ 日语
   （显示用的 title/goal/goals/roles/intent 的 `_ja`）。
4. 前端显示层**跟随 UI 语言**：locale=ja 且有 `_ja` → 显示日语；否则回退中文。覆盖所有场景文字露出点：
   ScriptCard（标题/目标/角色）、ScriptPicker 草稿预览（标题/目标/角色/节点 intent）、
   任务清单 ScriptGoals（goals）、通关庆祝 / 结算卡（goals + 标题）、StageView 场景名。
5. 老自定义脚本（DB 里 payload 无 `_ja`）→ 显示回退中文，不炸。
6. LLM prompt 一律仍用中文字段（小梅中文输出质量不受影响）。

## 边界

- LLM 侧（`build_script_system_prompt`、detect、目标判官）**只用中文字段**，不碰 `_ja`。
- 小梅台词/拼音/错题日语解释/译文不动。
- 不改 beat 状态机 / 目标判定逻辑。

## 非目标

- 不做脚本的中日之外语言。
- 不做 `_ja` 的运行时机器翻译（内置手写、自定义靠生成）。
- 不做已存 DB 自定义脚本的回填（缺 `_ja` 回退中文即可）。
