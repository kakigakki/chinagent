# 执行计划：场景日语化

## 后端
1. `app/schemas/script.py`：`Beat.intent_ja: str = ""`；`Script` 加 `title_ja/goal_ja/roles_ja: str = ""`
   + `goals_ja: list[str] = Field(default_factory=list)`。
2. `app/services/scripts.py`：12 脚本各补 `title_ja/goal_ja/goals_ja/roles_ja` + 每 beat `intent_ja`
   （自然日语；goals_ja 与 goals 同序同长；中文字段不动）。→ 可派 subagent 批量日译。
3. `app/prompts/custom_script.py`：要求生成额外产出 `_ja`（含 beat.intent_ja）自然日语 + 双语样例。
4. 冒烟：import 取内置脚本确认 `_ja` 非空；（可选）跑一次 generate 确认模型填了 `_ja`。

## 前端
5. `types/index.ts`：Beat + `intent_ja?`；Script + `title_ja?/goal_ja?/roles_ja?/goals_ja?`。
6. `lib/scriptDisplay.ts`（新）：`dispTitle/dispGoal/dispRoles/dispGoals/dispIntent`（读 locale，回退中文）。
7. 接 helper：ScriptCard、ScriptPicker（草稿预览 + beats intent）、StageView（场景名）。
8. `App.vue`：`onSelect`/`onSaveScript` → `startScript(id, dispGoals(s), dispTitle(s))`。
9. build 过。

## 验证
10. JA 下场景列表/草稿/任务清单/庆祝/舞台名全日语；切 ZH 全回中文；小梅对话仍中文；老数据回退不炸。

## 回滚点
- 后端 schema(1) 先落（默认空、无害），再补 12 脚本(2) 与 prompt(3)；前端(5-8)独立可回滚。
